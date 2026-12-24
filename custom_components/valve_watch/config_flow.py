"""Config flow for Valve Watch."""

from __future__ import annotations

from collections.abc import Mapping
import re
import unicodedata
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    BooleanSelector,
    DateSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TimeSelector,
)

from .const import (
    CARD_DESIGNS,
    CONF_BATTERY,
    CONF_CLIMATE,
    CONF_CLIMATES,
    CONF_CLOSE,
    CONF_HEIGHT,
    CONF_NAME,
    CONF_OPEN,
    CONF_POWER,
    CONF_ROOMS,
    CONF_TYPE,
    CONF_VALID_FROM,
    CONF_WIDTH,
    CONF_WINDOW,
    DEFAULT_CARD_DESIGN,
    DEFAULT_LANGUAGE,
    DEFAULT_OPTIONS,
    DEFAULT_REMINDER_DAY,
    DEFAULT_REMINDER_TIME,
    DEFAULT_REPORT_DAY,
    DEFAULT_REPORT_TIME,
    DOMAIN,
    LANGUAGES,
    OPT_ADVANCE,
    OPT_ADVANCE_FROM,
    OPT_ADVANCE_NEW,
    OPT_BILL_COLD,
    OPT_BILL_DATE,
    OPT_BILL_HEAT,
    OPT_BILL_WARM,
    OPT_COLD_ENTITY,
    OPT_OTHER_COSTS,
    OPT_WARM_ENTITY,
    OPT_WARMING_PRICE,
    OPT_WATER,
    OPT_WATER_FIXED,
    OPT_WATER_PRICE,
    OPT_BATTERY_LOW,
    OPT_CARD_DESIGN,
    OPT_FIXED,
    OPT_LANGUAGE,
    OPT_METER,
    OPT_MIN_PCT,
    OPT_NO_RISE_DELTA,
    OPT_NO_RISE_HOURS,
    OPT_OUTDOOR,
    OPT_PRICE,
    OPT_PRICE_CHANGES,
    OPT_REMINDER_DAY,
    OPT_REMINDER_TARGET,
    OPT_REMINDER_TIME,
    OPT_REPORT_DAY,
    OPT_REPORT_TARGET,
    OPT_REPORT_TIME,
    OPT_STUCK_MINUTES,
    OPT_WINDOW_MINUTES,
    PRICE_KEYS,
    SIZE_KEYS,
    WEEKDAYS,
)
from .usage import RADIATOR_TYPES

# Words that identify the two valve entities of a Sonoff TRVZB (ZHA and Zigbee2MQTT,
# English and German names). Compared after removing accents.
OPEN_HINTS = ("valve_opening_degree", "opening_degree", "ventiloffnungswinkel", "offnungswinkel")
CLOSE_HINTS = ("valve_closing_degree", "closing_degree", "ventilschliesswinkel", "schliesswinkel")

# Order of the settings menu
MENU = ("general", "notifications", "rooms_select", "sizes", "warnings", "costs", "prices", "water", "forecast", "finish")

# Notify actions that cannot take the weekly report or are no phone
HIDDEN_NOTIFY = ("send_message", "persistent_notification")


def _plain(text: str | None) -> str:
    """Lower-case text without accents, ß -> ss."""
    if not text:
        return ""
    text = text.lower().replace("ß", "ss")
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def detect_entities(hass: HomeAssistant, climate_id: str) -> dict[str, str]:
    """Find the valve numbers and the battery sensor that belong to a thermostat."""
    registry = er.async_get(hass)
    found: dict[str, str] = {}

    entry = registry.async_get(climate_id)
    if entry is not None and entry.device_id:
        for other in er.async_entries_for_device(registry, entry.device_id):
            if other.domain == "number":
                text = " ".join(
                    _plain(part) for part in (other.entity_id, other.translation_key, other.original_name)
                )
                if CONF_OPEN not in found and any(h in text for h in OPEN_HINTS):
                    found[CONF_OPEN] = other.entity_id
                elif CONF_CLOSE not in found and any(h in text for h in CLOSE_HINTS):
                    found[CONF_CLOSE] = other.entity_id
            elif other.domain == "sensor" and CONF_BATTERY not in found:
                if (other.device_class or other.original_device_class) == "battery":
                    found[CONF_BATTERY] = other.entity_id

    # Fallback: naming convention number.<room>_<name>
    base = climate_id.split(".", 1)[1].removesuffix("_thermostat")
    for conf, suffixes in (
        (CONF_OPEN, ("ventiloffnungswinkel", "valve_opening_degree")),
        (CONF_CLOSE, ("ventilschliesswinkel", "valve_closing_degree")),
    ):
        if conf in found:
            continue
        for suffix in suffixes:
            candidate = f"number.{base}_{suffix}"
            if registry.async_get(candidate) is not None or hass.states.get(candidate) is not None:
                found[conf] = candidate
                break
    return found


def default_room_name(hass: HomeAssistant, climate_id: str) -> str:
    """Friendly room name derived from the thermostat name."""
    state = hass.states.get(climate_id)
    name = (state.attributes.get("friendly_name") if state else None) or climate_id.split(".", 1)[1]
    name = re.sub(r"[\s_]*thermostat[\s_]*$", "", name, flags=re.IGNORECASE).strip()
    return name or climate_id


def _number_box(high: float, unit: str) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(min=0, max=high, step=0.001, unit_of_measurement=unit, mode=NumberSelectorMode.BOX)
    )


def _general_schema(options: Mapping[str, Any]) -> vol.Schema:
    """Language and design: the same fields during setup and under "General"."""

    def select(key: str, values: tuple[str, ...], default: str) -> dict[Any, Any]:
        selector = SelectSelector(
            SelectSelectorConfig(options=list(values), translation_key=key, mode=SelectSelectorMode.DROPDOWN)
        )
        return {vol.Required(key, default=options.get(key, default)): selector}

    return vol.Schema(
        {
            **select(OPT_LANGUAGE, LANGUAGES, DEFAULT_LANGUAGE),
            **select(OPT_CARD_DESIGN, CARD_DESIGNS, DEFAULT_CARD_DESIGN),
        }
    )


class _RoomsFlowMixin:
    """Steps shared by the config flow and the options flow: pick the rooms."""

    hass: HomeAssistant
    _rooms: list[dict[str, Any]]
    _climates: list[str]
    _index: int
    _existing: dict[str, dict[str, Any]]

    def _init_rooms(self, existing: list[dict[str, Any]] | None = None) -> None:
        self._rooms = []
        self._climates = []
        self._index = 0
        self._existing = {r[CONF_CLIMATE]: r for r in (existing or [])}

    async def _async_rooms_done(self) -> ConfigFlowResult:  # pragma: no cover - abstract
        raise NotImplementedError

    async def async_step_rooms_select(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose the thermostats."""
        errors: dict[str, str] = {}
        if user_input is not None:
            climates = list(user_input.get(CONF_CLIMATES) or [])
            if not climates:
                errors["base"] = "no_rooms"
            else:
                self._climates = climates
                self._rooms = []
                self._index = 0
                return await self.async_step_room()
        suggested = list(self._existing)
        return self.async_show_form(  # type: ignore[attr-defined]
            step_id="rooms_select",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_CLIMATES, description={"suggested_value": suggested}): EntitySelector(
                        EntitySelectorConfig(domain="climate", multiple=True)
                    )
                }
            ),
            errors=errors,
        )

    async def async_step_room(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Details of one room."""
        climate_id = self._climates[self._index]
        errors: dict[str, str] = {}

        if user_input is not None:
            if user_input[CONF_OPEN] == user_input[CONF_CLOSE]:
                errors["base"] = "same_entity"
            else:
                room = {
                    CONF_CLIMATE: climate_id,
                    CONF_NAME: user_input[CONF_NAME].strip() or default_room_name(self.hass, climate_id),
                    CONF_OPEN: user_input[CONF_OPEN],
                    CONF_CLOSE: user_input[CONF_CLOSE],
                }
                if user_input.get(CONF_WINDOW):
                    room[CONF_WINDOW] = user_input[CONF_WINDOW]
                if user_input.get(CONF_BATTERY):
                    room[CONF_BATTERY] = user_input[CONF_BATTERY]
                # the radiator size is entered in its own step, keep it
                previous = self._existing.get(climate_id, {})
                room.update({k: previous[k] for k in SIZE_KEYS if k in previous})
                self._rooms.append(room)
                self._index += 1
                if self._index >= len(self._climates):
                    return await self._async_rooms_done()
                return await self.async_step_room()

        previous = self._existing.get(climate_id, {})
        detected = detect_entities(self.hass, climate_id)
        values = user_input or {
            CONF_NAME: previous.get(CONF_NAME) or default_room_name(self.hass, climate_id),
            CONF_OPEN: previous.get(CONF_OPEN) or detected.get(CONF_OPEN),
            CONF_CLOSE: previous.get(CONF_CLOSE) or detected.get(CONF_CLOSE),
            CONF_WINDOW: previous.get(CONF_WINDOW),
            CONF_BATTERY: previous.get(CONF_BATTERY) or detected.get(CONF_BATTERY),
        }

        def suggest(key: str) -> dict[str, Any]:
            value = values.get(key)
            return {"suggested_value": value} if value else {}

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, description=suggest(CONF_NAME)): TextSelector(),
                vol.Required(CONF_OPEN, description=suggest(CONF_OPEN)): EntitySelector(
                    EntitySelectorConfig(domain="number")
                ),
                vol.Required(CONF_CLOSE, description=suggest(CONF_CLOSE)): EntitySelector(
                    EntitySelectorConfig(domain="number")
                ),
                vol.Optional(CONF_WINDOW, description=suggest(CONF_WINDOW)): EntitySelector(
                    EntitySelectorConfig(domain="binary_sensor")
                ),
                vol.Optional(CONF_BATTERY, description=suggest(CONF_BATTERY)): EntitySelector(
                    EntitySelectorConfig(domain="sensor", device_class="battery")
                ),
            }
        )
        return self.async_show_form(  # type: ignore[attr-defined]
            step_id="room",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "climate": climate_id,
                "progress": f"{self._index + 1}/{len(self._climates)}",
            },
        )


class ValveWatchConfigFlow(_RoomsFlowMixin, ConfigFlow, domain=DOMAIN):
    """Set up Valve Watch."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Start with language and design. Only one instance makes sense."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if user_input is None:
            return self.async_show_form(step_id="user", data_schema=_general_schema({}))
        self._general = user_input
        self._init_rooms()
        return await self.async_step_rooms_select()

    async def _async_rooms_done(self) -> ConfigFlowResult:
        return self.async_create_entry(
            title="Valve Watch",
            data={},
            options={**DEFAULT_OPTIONS, **self._general, CONF_ROOMS: self._rooms},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> ValveWatchOptionsFlow:
        """Return the options flow."""
        return ValveWatchOptionsFlow()


class ValveWatchOptionsFlow(_RoomsFlowMixin, OptionsFlow):
    """Menu with categories: General and Notifications first (as in all my integrations), then the rest."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the menu, also after every category. Starts the room steps over with the stored rooms."""
        self._init_rooms(self.config_entry.options.get(CONF_ROOMS))
        return self.async_show_menu(step_id="init", menu_options=list(MENU))

    async def _save(self, options: dict[str, Any]) -> ConfigFlowResult:
        """Store right away and go back to the menu. The update listener reloads the integration."""
        self.hass.config_entries.async_update_entry(self.config_entry, options=options)
        return await self.async_step_init()

    async def async_step_finish(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Close the dialog. Everything is stored already, also if it is closed with the X instead."""
        return self.async_create_entry(data=dict(self.config_entry.options))

    async def _async_rooms_done(self) -> ConfigFlowResult:
        return await self._save({**self.config_entry.options, CONF_ROOMS: self._rooms})

    async def async_step_general(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Language and look of the dashboard card."""
        if user_input is not None:
            return await self._save({**self.config_entry.options, **user_input})
        return self.async_show_form(step_id="general", data_schema=_general_schema(self.config_entry.options))

    async def async_step_warnings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Limits for heating detection and warnings."""
        current = {**DEFAULT_OPTIONS, **self.config_entry.options}
        if user_input is not None:
            return await self._save({**self.config_entry.options, **user_input})

        def number(key: str, low: float, high: float, step: float, unit: str) -> Any:
            return vol.Required(key, default=current[key]), NumberSelector(
                NumberSelectorConfig(
                    min=low, max=high, step=step, unit_of_measurement=unit, mode=NumberSelectorMode.BOX
                )
            )

        fields = [
            number(OPT_MIN_PCT, 1, 100, 1, "%"),
            number(OPT_WINDOW_MINUTES, 1, 120, 1, "min"),
            number(OPT_STUCK_MINUTES, 5, 240, 5, "min"),
            number(OPT_NO_RISE_HOURS, 1, 24, 1, "h"),
            number(OPT_NO_RISE_DELTA, 0.1, 3, 0.1, "°C"),
            number(OPT_BATTERY_LOW, 5, 60, 5, "%"),
        ]
        return self.async_show_form(step_id="warnings", data_schema=vol.Schema(dict(fields)))

    # ------------------------------------------------------------------ consumption and costs
    async def async_step_sizes(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Radiator size, one room after the other."""
        self._size_rooms = [dict(r) for r in self.config_entry.options.get(CONF_ROOMS, [])]
        self._size_index = 0
        return await self.async_step_size()

    async def async_step_size(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        room = self._size_rooms[self._size_index]
        if user_input is not None:
            for key in SIZE_KEYS:
                room.pop(key, None)
                if user_input.get(key):
                    room[key] = user_input[key]
            self._size_index += 1
            if self._size_index >= len(self._size_rooms):
                return await self._save({**self.config_entry.options, CONF_ROOMS: self._size_rooms})
            return await self.async_step_size()
        room = self._size_rooms[self._size_index]

        def number(high: float, unit: str) -> NumberSelector:
            return NumberSelector(
                NumberSelectorConfig(min=0, max=high, step=1, unit_of_measurement=unit, mode=NumberSelectorMode.BOX)
            )

        def field(key: str) -> Any:
            return vol.Optional(key, description={"suggested_value": room.get(key)})

        types = SelectSelector(SelectSelectorConfig(options=list(RADIATOR_TYPES), translation_key=CONF_TYPE))
        return self.async_show_form(
            step_id="size",
            data_schema=vol.Schema(
                {
                    field(CONF_WIDTH): number(600, "cm"),
                    field(CONF_HEIGHT): number(300, "cm"),
                    field(CONF_TYPE): types,
                    field(CONF_POWER): number(10000, "W"),
                }
            ),
            description_placeholders={
                "room": room[CONF_NAME],
                "progress": f"{self._size_index + 1}/{len(self._size_rooms)}",
            },
        )

    async def _save_optional(self, keys: tuple[str, ...], user_input: dict[str, Any]) -> ConfigFlowResult:
        """Store a form in which an emptied field removes the option."""
        options = {k: v for k, v in self.config_entry.options.items() if k not in keys}
        options.update({k: v for k, v in user_input.items() if v not in (None, "", 0)})
        return await self._save(options)

    async def async_step_costs(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Price per kWh, fixed costs and outdoor temperature."""
        keys = (OPT_PRICE, OPT_FIXED, OPT_METER, OPT_OUTDOOR)
        if user_input is not None:
            return await self._save_optional(keys, user_input)

        def field(key: str) -> Any:
            return vol.Optional(key, description={"suggested_value": self.config_entry.options.get(key)})

        def number(high: float, step: float, unit: str) -> NumberSelector:
            return NumberSelector(
                NumberSelectorConfig(min=0, max=high, step=step, unit_of_measurement=unit, mode=NumberSelectorMode.BOX)
            )

        return self.async_show_form(
            step_id="costs",
            data_schema=vol.Schema(
                {
                    field(OPT_PRICE): number(200, 0.01, "ct/kWh"),
                    field(OPT_FIXED): number(10000, 0.01, "€"),
                    field(OPT_METER): EntitySelector(EntitySelectorConfig(domain="sensor", device_class="energy")),
                    field(OPT_OUTDOOR): EntitySelector(EntitySelectorConfig(domain=["sensor", "weather"])),
                }
            ),
        )

    def _optional_form(self, step_id: str, fields: dict[str, Any]) -> ConfigFlowResult:
        """A form in which every field may stay empty, filled with the current values."""
        options = self.config_entry.options
        schema = {vol.Optional(k, description={"suggested_value": options.get(k)}): v for k, v in fields.items()}
        return self.async_show_form(step_id=step_id, data_schema=vol.Schema(schema))

    async def async_step_prices(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """New prices from a date on. A date without any price removes that change."""
        changes = list(self.config_entry.options.get(OPT_PRICE_CHANGES, []))
        errors: dict[str, str] = {}
        if user_input is not None:
            day = user_input.get(CONF_VALID_FROM)
            prices = {k: user_input[k] for k in PRICE_KEYS if user_input.get(k) is not None}
            if not day and not prices:
                return await self._save(dict(self.config_entry.options))
            others = [c for c in changes if c[CONF_VALID_FROM] != day]
            if day and prices:
                others.append({CONF_VALID_FROM: day, **prices})
            if day and (prices or len(others) < len(changes)):
                others.sort(key=lambda c: c[CONF_VALID_FROM])
                return await self._save({**self.config_entry.options, OPT_PRICE_CHANGES: others})
            errors["base"] = "no_prices" if day else "no_date"

        units = dict(zip(PRICE_KEYS, ("ct/kWh", "€", "€/m³", "€/m³", "€")))
        schema: dict[Any, Any] = {vol.Optional(CONF_VALID_FROM): DateSelector()}
        schema.update({vol.Optional(k): _number_box(10000, unit) for k, unit in units.items()})
        stored = [
            f"- {c[CONF_VALID_FROM]}: " + ", ".join(f"{c[k]:g} {units[k]}" for k in PRICE_KEYS if k in c)
            for c in changes
        ]
        return self.async_show_form(
            step_id="prices",
            data_schema=vol.Schema(schema),
            errors=errors,
            description_placeholders={"changes": "\n".join(stored) or "–"},
        )

    async def async_step_water(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Water meters and water prices."""
        sensor = EntitySelector(EntitySelectorConfig(domain="sensor", device_class="water"))
        fields = {
            OPT_WATER: BooleanSelector(),
            OPT_WATER_PRICE: _number_box(100, "€/m³"),
            OPT_WARMING_PRICE: _number_box(100, "€/m³"),
            OPT_WATER_FIXED: _number_box(10000, "€"),
            OPT_WARM_ENTITY: sensor,
            OPT_COLD_ENTITY: sensor,
        }
        if user_input is not None:
            return await self._save_optional(tuple(fields), user_input)
        return self._optional_form("water", fields)

    async def async_step_forecast(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Advance payments and the readings from the last bill."""
        fields = {
            OPT_ADVANCE: _number_box(10000, "€"),
            OPT_ADVANCE_NEW: _number_box(10000, "€"),
            OPT_ADVANCE_FROM: DateSelector(),
            OPT_OTHER_COSTS: _number_box(100000, "€"),
            OPT_BILL_DATE: DateSelector(),
            OPT_BILL_HEAT: _number_box(10_000_000, "kWh"),
            OPT_BILL_WARM: _number_box(1_000_000, "m³"),
            OPT_BILL_COLD: _number_box(1_000_000, "m³"),
        }
        if user_input is not None:
            return await self._save_optional(tuple(fields), user_input)
        return self._optional_form("forecast", fields)

    def _notify_selector(self) -> SelectSelector:
        names = [n for n in self.hass.services.async_services_for_domain("notify") if n not in HIDDEN_NOTIFY]
        names.sort(key=lambda n: (not n.startswith("mobile_app_"), n))  # phones first
        targets = [f"notify.{name}" for name in names]
        return SelectSelector(SelectSelectorConfig(options=targets, custom_value=True, mode=SelectSelectorMode.DROPDOWN))

    async def async_step_notifications(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Weekly report and meter reminder."""
        keys = (OPT_REPORT_TARGET, OPT_REPORT_DAY, OPT_REPORT_TIME, OPT_REMINDER_TARGET, OPT_REMINDER_DAY, OPT_REMINDER_TIME)
        if user_input is not None:
            return await self._save_optional(keys, user_input)
        options = self.config_entry.options

        def target(key: str) -> Any:
            return vol.Optional(key, description={"suggested_value": options.get(key)})

        def required(key: str, default: Any) -> Any:
            return vol.Required(key, default=options.get(key, default))

        return self.async_show_form(
            step_id="notifications",
            data_schema=vol.Schema(
                {
                    target(OPT_REPORT_TARGET): self._notify_selector(),
                    required(OPT_REPORT_DAY, DEFAULT_REPORT_DAY): SelectSelector(
                        SelectSelectorConfig(options=list(WEEKDAYS), translation_key=OPT_REPORT_DAY)
                    ),
                    required(OPT_REPORT_TIME, DEFAULT_REPORT_TIME): TimeSelector(),
                    target(OPT_REMINDER_TARGET): self._notify_selector(),
                    required(OPT_REMINDER_DAY, DEFAULT_REMINDER_DAY): NumberSelector(
                        NumberSelectorConfig(min=1, max=28, step=1, mode=NumberSelectorMode.BOX)
                    ),
                    required(OPT_REMINDER_TIME, DEFAULT_REMINDER_TIME): TimeSelector(),
                }
            ),
        )
