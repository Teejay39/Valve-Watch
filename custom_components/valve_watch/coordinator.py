"""Coordinator for Valve Watch: reads the states and feeds the engine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON, STATE_OFF, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.helpers.debounce import Debouncer
from homeassistant.util import dt as dt_util

from .const import (
    CONF_BATTERY,
    CONF_CLIMATE,
    CONF_CLOSE,
    CONF_NAME,
    CONF_OPEN,
    CONF_ROOMS,
    CONF_WINDOW,
    DOMAIN,
)
from .engine import RoomResult, RoomTracker, Snapshot, Thresholds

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

    # ------------------------------------------------------------------ lifecycle
    async def async_start(self) -> None:
        """Load counters, compute the first state and start listening."""
        stored = await self._store.async_load() or {}
        now = dt_util.now()
        for room in self.rooms:
            self.trackers[room.key].restore(stored.get(room.key), now)
        await self.async_refresh()

        ids = sorted({e for room in self.rooms for e in room.entity_ids})
        self.config_entry.async_on_unload(
            async_track_state_change_event(self.hass, ids, self._handle_state_event)
        )

    async def async_shutdown(self) -> None:
        """Persist counters and stop."""
        await self._store.async_save(self._data_to_save())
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
        self._store.async_delay_save(self._data_to_save, 60)
        return results

    # ------------------------------------------------------------------ helpers for entities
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
