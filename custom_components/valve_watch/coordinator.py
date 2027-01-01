"""Coordinator for Valve Watch: reads the states and feeds the engine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
import hashlib
import logging
from pathlib import Path
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON, STATE_OFF, STATE_UNAVAILABLE, STATE_UNKNOWN, UnitOfEnergy, UnitOfTemperature, UnitOfVolume
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.helpers.debounce import Debouncer
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import EnergyConverter, VolumeConverter

from .const import (
    CONF_BATTERY,
    CONF_CLIMATE,
    CONF_CLOSE,
    CONF_NAME,
    CONF_HEIGHT,
    CONF_OPEN,
    CONF_POWER,
    CONF_ROOMS,
    CONF_TYPE,
    CONF_WIDTH,
    CONF_WINDOW,
    DEFAULT_CARD_SORT,
    DOMAIN,
    MAX_PHOTOS_PER_READING,
    OPT_ADVANCE,
    OPT_ADVANCE_FROM,
    OPT_ADVANCE_NEW,
    OPT_BILL_COLD,
    OPT_BILL_DATE,
    OPT_BILL_HEAT,
    OPT_BILL_WARM,
    OPT_COLD_ENTITY,
    OPT_FIXED,
    OPT_METER,
    OPT_OTHER_COSTS,
    OPT_WARM_ENTITY,
    OPT_WARMING_PRICE,
    OPT_WATER,
    OPT_WATER_FIXED,
    OPT_WATER_PRICE,
    OPT_OUTDOOR,
    OPT_PRICE,
    OPT_PRICE_CHANGES,
    PHOTO_DIR,
    PRICE_KEYS,
    REMINDER_DONE_DAYS,
)
from . import forecast
from .photos import PhotoError, photo_extension
from .engine import RoomResult, RoomTracker, Snapshot, Thresholds
from .usage import DEFAULT_WATTS, PERIODS, Ledger, ReadingTooLow, period_dates, radiator_watts

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1


@dataclass(frozen=True)
class RoomConfig:
    """Static configuration of one room."""

    key: str
    name: str
    climate: str
    open_entity: str
    close_entity: str
    window_entity: str | None = None
    battery_entity: str | None = None
    watts: float | None = None  # nominal power of the radiator, None = size not entered

    @property
    def entity_ids(self) -> list[str]:
        """All entities this room depends on."""
        ids = [self.climate, self.open_entity, self.close_entity]
        ids += [e for e in (self.window_entity, self.battery_entity) if e]
        return ids


def room_key(climate_entity_id: str) -> str:
    """Stable key of a room: the object id of its thermostat."""
    return climate_entity_id.split(".", 1)[1]


def rooms_from_options(options: dict[str, Any]) -> list[RoomConfig]:
    """Build room configs from config entry options."""
    rooms: list[RoomConfig] = []
    for raw in options.get(CONF_ROOMS, []):
        rooms.append(
            RoomConfig(
                key=room_key(raw[CONF_CLIMATE]),
                name=raw[CONF_NAME],
                climate=raw[CONF_CLIMATE],
                open_entity=raw[CONF_OPEN],
                close_entity=raw[CONF_CLOSE],
                window_entity=raw.get(CONF_WINDOW) or None,
                battery_entity=raw.get(CONF_BATTERY) or None,
                watts=radiator_watts(
                    raw.get(CONF_WIDTH), raw.get(CONF_HEIGHT), raw.get(CONF_TYPE), raw.get(CONF_POWER)
                ),
            )
        )
    return rooms


def _number(state: State | None) -> float | None:
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN, "", None):
        return None
    try:
        return float(state.state)
    except (TypeError, ValueError):
        return None


def _attr_number(value: Any) -> float | None:
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


class ValveWatchCoordinator(DataUpdateCoordinator[dict[str, RoomResult]]):
    """Computes the real heating state of all rooms."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(minutes=1),
            request_refresh_debouncer=Debouncer(hass, _LOGGER, cooldown=2, immediate=True),
        )
        self.rooms: list[RoomConfig] = rooms_from_options(entry.options)
        thresholds = Thresholds.from_options(entry.options)
        self.trackers: dict[str, RoomTracker] = {r.key: RoomTracker(thresholds) for r in self.rooms}
        self._store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self.ledger = Ledger()
        self._usage_store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}.usage")
        self._temperature_at: str | None = None
        # How the card sorts the radiators. Kept here, so that every device shows the same.
        self.card_view: dict[str, Any] = {"sort": DEFAULT_CARD_SORT, "order": []}
        self._view_store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}.view")
        self.hub_device_id: str | None = None
        self.photo_dir = Path(hass.config.path(PHOTO_DIR))

    # ------------------------------------------------------------------ lifecycle
    async def async_start(self) -> None:
        """Load counters, compute the first state and start listening."""
        stored = await self._store.async_load() or {}
        now = dt_util.now()
        for room in self.rooms:
            self.trackers[room.key].restore(stored.get(room.key), now)
        self.ledger.restore(await self._usage_store.async_load())
        self.card_view.update(await self._view_store.async_load() or {})
        await self.async_refresh()

        ids = sorted({e for room in self.rooms for e in room.entity_ids})
        self.config_entry.async_on_unload(
            async_track_state_change_event(self.hass, ids, self._handle_state_event)
        )

    async def async_shutdown(self) -> None:
        """Persist counters and stop."""
        await self._store.async_save(self._data_to_save())
        await self._usage_store.async_save(self.ledger.to_dict())
        await super().async_shutdown()

    @callback
    def _handle_state_event(self, event: Event) -> None:
        self.hass.async_create_task(self.async_request_refresh())

    def _data_to_save(self) -> dict[str, Any]:
        return {key: tracker.to_dict() for key, tracker in self.trackers.items()}

    # ------------------------------------------------------------------ computing
    def snapshot(self, room: RoomConfig) -> Snapshot:
        """Read all raw values of a room from the state machine."""
        states = self.hass.states
        climate = states.get(room.climate)
        available = climate is not None and climate.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)
        window_open: bool | None = None
        if room.window_entity:
            window = states.get(room.window_entity)
            if window is not None and window.state in (STATE_ON, STATE_OFF):
                window_open = window.state == STATE_ON
        return Snapshot(
            available=available,
            mode=climate.state if available else None,
            action=climate.attributes.get("hvac_action") if available else None,
            setpoint=_attr_number(climate.attributes.get("temperature")) if available else None,
            current=_attr_number(climate.attributes.get("current_temperature")) if available else None,
            open_deg=_number(states.get(room.open_entity)),
            close_deg=_number(states.get(room.close_entity)),
            window_open=window_open,
            battery=_number(states.get(room.battery_entity)) if room.battery_entity else None,
        )

    async def _async_update_data(self) -> dict[str, RoomResult]:
        now = dt_util.now()
        results = {room.key: self.trackers[room.key].update(now, self.snapshot(room)) for room in self.rooms}
        self._book(now, results)
        self._store.async_delay_save(self._data_to_save, 60)
        self._usage_store.async_delay_save(self.ledger.to_dict, 60)
        return results

    def _book(self, now, results: dict[str, RoomResult]) -> None:
        """Write what happened since the last update into the consumption ledger."""
        for room in self.rooms:
            self.ledger.add(now, room.key, *self.trackers[room.key].step, room.watts or DEFAULT_WATTS)
            self.ledger.add_comfort(now, room.key, *self.trackers[room.key].comfort_step)
        # one outdoor sample per 10 minutes, so that busy hours do not weigh more
        slot = now.strftime("%Y-%m-%d %H:") + str(now.minute // 10)
        temperature = self._outdoor_temperature()
        if temperature is not None and slot != self._temperature_at:
            self._temperature_at = slot
            self.ledger.add_temperature(now, temperature)
        self._read_meter(now)
        self._read_water(now)

    def _read_water(self, now) -> None:
        """Take over the readings of water meter sensors once a day."""
        if not self.water_enabled:
            return
        for meter, option in (("warm", OPT_WARM_ENTITY), ("cold", OPT_COLD_ENTITY)):
            entity_id = self.config_entry.options.get(option)
            state = self.hass.states.get(entity_id) if entity_id else None
            value = _number(state)
            if value is None or value <= 0:
                continue
            unit = state.attributes.get("unit_of_measurement")
            if unit not in VolumeConverter.VALID_UNITS:
                continue
            value = VolumeConverter.convert(value, unit, UnitOfVolume.CUBIC_METERS)
            readings = self.ledger.water[meter]
            if readings and (readings[-1]["ts"][:10] >= now.date().isoformat() or value < readings[-1]["m3"]):
                continue
            self.ledger.add_water_reading(now, meter, value, "sensor")

    def _read_meter(self, now) -> None:
        """Take over the reading of a meter sensor once a day."""
        entity_id = self.config_entry.options.get(OPT_METER)
        state = self.hass.states.get(entity_id) if entity_id else None
        value = _number(state)
        if value is None or value <= 0:
            return
        unit = state.attributes.get("unit_of_measurement")
        if unit not in EnergyConverter.VALID_UNITS:
            return
        value = EnergyConverter.convert(value, unit, UnitOfEnergy.KILO_WATT_HOUR)
        last = self.ledger.readings[-1] if self.ledger.readings else None
        if last and (last["ts"][:10] >= now.date().isoformat() or value < last["kwh"]):
            return
        self.ledger.add_reading(now, value, "sensor")

    def _outdoor_temperature(self) -> float | None:
        entity_id = self.config_entry.options.get(OPT_OUTDOOR)
        state = self.hass.states.get(entity_id) if entity_id else None
        if state is None:
            return None
        if state.domain == "weather":
            value = _attr_number(state.attributes.get("temperature"))
            unit = state.attributes.get("temperature_unit")
        else:
            value = _number(state)
            unit = state.attributes.get("unit_of_measurement")
        if value is not None and unit == UnitOfTemperature.FAHRENHEIT:
            value = (value - 32) / 1.8
        return value

    # ------------------------------------------------------------------ meter and consumption
    def reading_doubt(self, meter: str, value: float) -> dict[str, Any] | None:
        """Why a typed reading looks wrong, compared with the newest known one."""
        values = self._points(self.ledger.readings, "kwh", OPT_BILL_HEAT) if meter == "heat" else self._water_points(meter)
        return forecast.doubt(meter, value, values[-1] if values else None, dt_util.now().date())

    def _refuse_doubtful(self, meter: str, value: float) -> None:
        if self.reading_doubt(meter, value):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="reading_implausible")

    async def async_add_reading(self, kwh: float, confirmed: bool = False) -> None:
        if not confirmed:
            self._refuse_doubtful("heat", kwh)
        await self.async_refresh()  # book everything up to now first
        try:
            self.ledger.add_reading(dt_util.now(), kwh)
        except ReadingTooLow as err:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="reading_too_low") from err
        await self._usage_store.async_save(self.ledger.to_dict())
        self.async_update_listeners()

    async def async_delete_reading(self) -> None:
        self.ledger.delete_last_reading(dt_util.now())
        await self._usage_store.async_save(self.ledger.to_dict())
        self.async_update_listeners()

    async def async_add_water_reading(self, meter: str, m3: float, confirmed: bool = False) -> None:
        if not confirmed:
            self._refuse_doubtful(meter, m3)
        try:
            self.ledger.add_water_reading(dt_util.now(), meter, m3)
        except ReadingTooLow as err:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="reading_too_low") from err
        await self._usage_store.async_save(self.ledger.to_dict())
        self.async_update_listeners()

    async def async_delete_water_reading(self, meter: str) -> None:
        self.ledger.delete_last_water_reading(dt_util.now(), meter)
        await self._usage_store.async_save(self.ledger.to_dict())
        self.async_update_listeners()

    def reading_log(self) -> list[dict[str, Any]]:
        """Every reading with its time, newest first, plus the readings from the last bill."""
        rows = [dict(entry) for entry in self.ledger.log]
        bill_date = self._date_option(OPT_BILL_DATE)
        if bill_date:
            for meter, key in (("heat", OPT_BILL_HEAT), ("warm", OPT_BILL_WARM), ("cold", OPT_BILL_COLD)):
                value = self.config_entry.options.get(key)
                if value:
                    rows.append({"ts": bill_date.isoformat(), "meter": meter, "value": value, "source": "bill"})
        return sorted(rows, key=lambda row: row["ts"], reverse=True)

    # ------------------------------------------------------------------ photos and reminder
    async def async_add_photo(self, meter: str, ts: str, data: bytes) -> dict[str, str]:
        """Keep a photo of the meter with one entry of the reading log, unchanged."""
        entry = self.ledger.log_entry(meter, ts)
        if entry is None:
            raise PhotoError("no_reading", 404)
        if len(entry.get("photos", [])) >= MAX_PHOTOS_PER_READING:
            raise PhotoError("too_many", 409)
        extension = photo_extension(data)
        if extension is None:
            raise PhotoError("not_a_photo", 415)
        digest = hashlib.sha256(data).hexdigest()
        taken = dt_util.parse_datetime(ts)
        name = f"{taken:%Y-%m-%d_%H%M%S}_{meter}_{digest[:8]}.{extension}"

        def write() -> None:
            self.photo_dir.mkdir(exist_ok=True)
            (self.photo_dir / name).write_bytes(data)

        await self.hass.async_add_executor_job(write)
        record = {"file": name, "added": dt_util.now().isoformat(), "sha256": digest}
        entry["photos"] = [p for p in entry.get("photos", []) if p["file"] != name] + [record]
        await self._usage_store.async_save(self.ledger.to_dict())
        return record

    def meters_to_read(self, now: datetime) -> list[tuple[str, float | None]]:
        """Meters without a recent reading, with their last value. On 31 December only today counts."""
        days = 1 if (now.month, now.day) == (12, 31) else REMINDER_DONE_DAYS
        since = (now.date() - timedelta(days=days - 1)).isoformat()
        meters = [("heat", self.ledger.readings, "kwh")]
        if self.water_enabled:
            meters += [(meter, self.ledger.water[meter], "m3") for meter in forecast.WATER_METERS]
        return [
            (meter, readings[-1][key] if readings else None)
            for meter, readings, key in meters
            if not readings or readings[-1]["ts"][:10] < since
        ]

    # ------------------------------------------------------------------ water and yearly bill
    @property
    def water_enabled(self) -> bool:
        return bool(self.config_entry.options.get(OPT_WATER))

    @property
    def forecast_enabled(self) -> bool:
        return bool(self.config_entry.options.get(OPT_ADVANCE))

    def _date_option(self, key: str) -> date | None:
        return dt_util.parse_date(self.config_entry.options.get(key) or "")

    def _points(self, readings: list[dict[str, Any]], key: str, bill_key: str) -> list[forecast.Point]:
        return forecast.points(readings, key, self._date_option(OPT_BILL_DATE), self.config_entry.options.get(bill_key))

    def _water_points(self, meter: str) -> list[forecast.Point]:
        bill_key = OPT_BILL_WARM if meter == "warm" else OPT_BILL_COLD
        return self._points(self.ledger.water[meter], "m3", bill_key)

    def price_option(self, key: str, day: date | None = None) -> float | None:
        """A price as it applies on a day, today if none is given."""
        options = self.config_entry.options
        base = {k: options.get(k) for k in PRICE_KEYS}
        return forecast.price_on(base, options.get(OPT_PRICE_CHANGES, []), key, day or dt_util.now().date())

    def water_price(self, meter: str, day: date | None = None) -> float | None:
        """EUR per cubic metre. Warm water costs the water itself plus heating it."""
        price = self.price_option(OPT_WATER_PRICE, day)
        if not price:
            return None
        warming = self.price_option(OPT_WARMING_PRICE, day) or 0 if meter == "warm" else 0
        return price + warming

    def water(self) -> dict[str, Any] | None:
        if not self.water_enabled:
            return None
        meters: dict[str, Any] = {}
        for meter in forecast.WATER_METERS:
            readings = self.ledger.water[meter]
            key = f"{self.config_entry.entry_id}_water_{meter}_reading"
            values = self._water_points(meter)
            measured = forecast.span(values)
            past = measured and forecast.average(
                measured["from"], measured["to"], lambda day, meter=meter: self.water_price(meter, day), heating=False
            )
            meters[meter] = {
                **forecast.water_meter(values, self.water_price(meter), past),
                "price": self.water_price(meter),
                "reading": {"m3": readings[-1]["m3"], "ts": readings[-1]["ts"]} if readings else None,
                "reading_entity": self.entity_id_for("number", key),
            }
        return {"meters": meters, "fixed_per_year": self.price_option(OPT_WATER_FIXED) or None}

    def year_forecast(self) -> dict[str, Any] | None:
        """Expected utility bill of the running year against the advance payments."""
        if not self.forecast_enabled:
            return None
        options = self.config_entry.options

        year = dt_util.now().year
        start, end = date(year - 1, 12, 31), date(year, 12, 31)

        def over_year(value_on, heating: bool = False) -> float | None:
            return forecast.average(start, end, value_on, heating)

        def fixed_costs(key: str) -> float:
            return over_year(lambda day: self.price_option(key, day) or 0)

        def part(measured, amount: float | None, price: float | None, fixed: float) -> dict[str, Any] | None:
            if amount is None or price is None:
                return None
            return {"cost": amount * price + fixed, "from": measured["from"], "to": measured["to"]}

        heat = forecast.span(self._points(self.ledger.readings, "kwh", OPT_BILL_HEAT))
        heat_price = over_year(self.price_on, heating=True)
        parts = {"heat": part(heat, forecast.per_year(heat, heating=True), heat_price, fixed_costs(OPT_FIXED))}
        if self.water_enabled:
            for meter in forecast.WATER_METERS:
                measured = forecast.span(self._water_points(meter))
                # the base costs of water stand with the cold water
                fixed = fixed_costs(OPT_WATER_FIXED) if meter == "cold" else 0
                price = over_year(lambda day, meter=meter: self.water_price(meter, day))
                parts[meter] = part(measured, forecast.per_year(measured, heating=False), price, fixed)
        return forecast.year_forecast(
            year,
            parts,
            options.get(OPT_OTHER_COSTS) or 0,
            options[OPT_ADVANCE],
            options.get(OPT_ADVANCE_NEW),
            self._date_option(OPT_ADVANCE_FROM),
        )

    def price_on(self, day: date) -> float | None:
        """Price in EUR per kWh on a day, None if not entered."""
        cents = self.price_option(OPT_PRICE, day)
        return cents / 100 if cents else None

    @property
    def price(self) -> float | None:
        """Price that applies today."""
        return self.price_on(dt_util.now().date())

    def _costs(self, days: list[date], keys: list[str]) -> tuple[float | None, dict[str, float | None]]:
        """Cost of some days, every day with its own price. None if a day with heating has no price."""
        total = 0.0
        rooms = {key: 0.0 for key in keys}
        priced = False
        for day in days:
            data = self.ledger.totals_for([day], keys)
            price = self.price_on(day)
            if price is None:
                if data["kwh"] > 0:
                    return None, {key: None for key in keys}
                continue
            priced = True
            total += data["kwh"] * price
            for key in keys:
                rooms[key] += data["rooms"][key]["kwh"] * price
        if not priced and self.price is None:
            return None, {key: None for key in keys}
        return total, rooms

    def month_cost(self) -> float | None:
        days = period_dates(dt_util.now().date(), "month")
        return self._costs(days, [room.key for room in self.rooms])[0]

    def usage(self) -> dict[str, Any]:
        """Everything about consumption, for the card and the weekly report."""
        today = dt_util.now().date()
        keys = [room.key for room in self.rooms]
        price = self.price
        periods: dict[str, Any] = {}
        for period in PERIODS:
            data = self.ledger.period(today, period, keys)
            data["cost"], costs = self._costs(period_dates(today, period), keys)
            for key, values in data["rooms"].items():
                values["cost"] = costs[key]
            periods[period] = data
        readings = self.ledger.readings
        return {
            "periods": periods,
            "chart": self.ledger.chart(today, keys),
            "tips": self.ledger.tips(today, keys),
            "comfort": self.ledger.comfort(today, keys),
            "rooms": [{"key": r.key, "name": r.name, "sized": r.watts is not None} for r in self.rooms],
            "calibrated": self.ledger.calibrated,
            "price": price,
            "fixed_per_year": self.price_option(OPT_FIXED) or None,
            "reading": {"kwh": readings[-1]["kwh"], "ts": readings[-1]["ts"]} if readings else None,
            "reading_entity": self.entity_id_for("number", f"{self.config_entry.entry_id}_meter_reading"),
            "water": self.water(),
            "year": self.year_forecast(),
        }

    def today_kwh(self, room: str | None = None) -> float:
        return self._kwh("day", room)

    def month_kwh(self) -> float:
        return self._kwh("month", None)

    def _kwh(self, period: str, room: str | None) -> float:
        today = dt_util.now().date()
        keys = [room] if room else [r.key for r in self.rooms]
        return self.ledger.totals_for(period_dates(today, period), keys)["kwh"]

    # ------------------------------------------------------------------ helpers for entities
    async def async_set_card_view(self, sort: str | None = None, order: list[str] | None = None) -> None:
        """Keep the order of the radiators that was chosen in the card."""
        view = dict(self.card_view)
        if sort is not None:
            view["sort"] = sort
        if order is not None:
            view["order"] = list(dict.fromkeys(order))
        self.card_view = view
        await self._view_store.async_save(view)
        self.async_update_listeners()

    def _area_name(self, entity_id: str) -> str | None:
        """Area of the thermostat: its own, otherwise the one of its device."""
        entry = er.async_get(self.hass).async_get(entity_id)
        if entry is None:
            return None
        area_id = entry.area_id
        if area_id is None and entry.device_id:
            device = dr.async_get(self.hass).async_get(entry.device_id)
            area_id = device.area_id if device else None
        area = ar.async_get(self.hass).async_get_area(area_id) if area_id else None
        return area.name if area else None

    def entity_id_for(self, platform: str, unique_id: str) -> str | None:
        """Look up the entity id of one of our own entities."""
        return er.async_get(self.hass).async_get_entity_id(platform, DOMAIN, unique_id)

    def overview(self) -> list[dict[str, Any]]:
        """Compact description of all rooms for the dashboard card."""
        entry_id = self.config_entry.entry_id
        rooms: list[dict[str, Any]] = []
        for room in self.rooms:
            result = (self.data or {}).get(room.key)
            if result is None:
                continue
            rooms.append(
                {
                    "key": room.key,
                    "name": room.name,
                    "climate": room.climate,
                    "area": self._area_name(room.climate),
                    "valve_entity": self.entity_id_for("sensor", f"{entry_id}_{room.key}_valve"),
                    "hidden_entity": self.entity_id_for("binary_sensor", f"{entry_id}_{room.key}_hidden"),
                    "available": result.available,
                    "mode": result.mode,
                    "action": result.action,
                    "source": result.source,
                    "setpoint": result.setpoint,
                    "current": result.current,
                    "pct": None if result.pct is None else round(result.pct),
                    "open_deg": result.open_deg,
                    "close_deg": result.close_deg,
                    "heating": result.heating,
                    "hidden": result.hidden,
                    "window_open": result.window_open,
                    "battery": result.battery,
                    "heat_min": {k: round(v / 60, 1) for k, v in result.heat_seconds.items()},
                    "hidden_min": {k: round(v / 60, 1) for k, v in result.hidden_seconds.items()},
                    "warnings": result.warnings,
                    "warning_since": result.warning_since,
                }
            )
        return rooms
