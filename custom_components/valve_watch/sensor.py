"""Sensors of Valve Watch."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CURRENCY_EURO, PERCENTAGE, UnitOfEnergy, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DEFAULT_CARD_DESIGN, DEFAULT_LANGUAGE, OPT_CARD_DESIGN, OPT_LANGUAGE
from .coordinator import ValveWatchCoordinator
from .engine import RoomResult
from .entity import HubEntity, RoomEntity


@dataclass(frozen=True, kw_only=True)
class HeatSensorDescription(SensorEntityDescription):
    """Description of a per-room sensor."""

    value_fn: Callable[[RoomResult], float | None]


def _minutes(seconds: float) -> float:
    return round(seconds / 60, 1)


ROOM_SENSORS: tuple[HeatSensorDescription, ...] = (
    HeatSensorDescription(
        key="valve",
        translation_key="valve",
        icon="mdi:pipe-valve",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda r: None if r.pct is None else round(r.pct),
    ),
    HeatSensorDescription(
        key="heating_today",
        translation_key="heating_today",
        icon="mdi:radiator",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=0,
        value_fn=lambda r: _minutes(r.heat_seconds.get("day", 0.0)),
    ),
    HeatSensorDescription(
        key="heating_week",
        translation_key="heating_week",
        icon="mdi:radiator",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=0,
        value_fn=lambda r: _minutes(r.heat_seconds.get("week", 0.0)),
    ),
    HeatSensorDescription(
        key="heating_month",
        translation_key="heating_month",
        icon="mdi:radiator",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=0,
        value_fn=lambda r: _minutes(r.heat_seconds.get("month", 0.0)),
    ),
    HeatSensorDescription(
        key="hidden_today",
        translation_key="hidden_today",
        icon="mdi:eye-off-outline",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=0,
        value_fn=lambda r: _minutes(r.hidden_seconds.get("day", 0.0)),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the sensors."""
    coordinator: ValveWatchCoordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        RoomSensor(coordinator, room, description)
        for room in coordinator.rooms
        for description in ROOM_SENSORS
    ]
    entities.extend(RoomEnergySensor(coordinator, room) for room in coordinator.rooms)
    entities.append(EnergyTodaySensor(coordinator))
    entities.append(EnergyMonthSensor(coordinator))
    entities.append(EnergyTotalSensor(coordinator))
    entities.append(CostMonthSensor(coordinator))
    if coordinator.forecast_enabled:
        entities.append(YearBalanceSensor(coordinator))
    entities.append(HeatingRoomsSensor(coordinator))
    entities.append(WarningsSensor(coordinator))
    async_add_entities(entities)


class RoomSensor(RoomEntity, SensorEntity):
    """A numeric value of one room."""

    entity_description: HeatSensorDescription

    def __init__(self, coordinator: ValveWatchCoordinator, room, description: HeatSensorDescription) -> None:
        super().__init__(coordinator, room, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        """Return the value."""
        result = self.result
        return None if result is None else self.entity_description.value_fn(result)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Explain how the valve value came about."""
        result = self.result
        if result is None or self.entity_description.key != "valve":
            return None
        return {
            "source": result.source,
            "thermostat_action": result.action,
            "thermostat_mode": result.mode,
            "opening_degree": result.open_deg,
            "closing_degree": result.close_deg,
            "setpoint": result.setpoint,
            "current_temperature": result.current,
        }


class HeatingRoomsSensor(HubEntity, SensorEntity):
    """Number of rooms whose valve is really open. Also feeds the dashboard card."""

    _attr_translation_key = "heating_rooms"
    _attr_icon = "mdi:radiator"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"rooms", "valve_watch", "card_design", "language", "features", "view", "meters_due"})

    def __init__(self, coordinator: ValveWatchCoordinator) -> None:
        super().__init__(coordinator, "heating_rooms")

    @property
    def native_value(self) -> int:
        """Rooms that are really heating."""
        return sum(1 for r in (self.coordinator.data or {}).values() if r.heating)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Per-room details for the card."""
        data = self.coordinator.data or {}
        return {
            "valve_watch": True,
            "card_design": self.coordinator.config_entry.options.get(OPT_CARD_DESIGN, DEFAULT_CARD_DESIGN),
            "language": self.coordinator.config_entry.options.get(OPT_LANGUAGE, DEFAULT_LANGUAGE),
            "features": [
                name
                for name, on in (("water", self.coordinator.water_enabled), ("year", self.coordinator.forecast_enabled))
                if on
            ],
            "view": self.coordinator.card_view,
            "meters_due": [meter for meter, _ in self.coordinator.meters_to_read(dt_util.now())],
            "total_rooms": len(self.coordinator.rooms),
            "hidden_rooms": sum(1 for r in data.values() if r.hidden),
            "rooms": self.coordinator.overview(),
        }


class WarningsSensor(HubEntity, SensorEntity):
    """Number of active warnings."""

    _attr_translation_key = "warnings"
    _attr_icon = "mdi:alert-outline"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: ValveWatchCoordinator) -> None:
        super().__init__(coordinator, "warnings")

    @property
    def native_value(self) -> int:
        """Total number of warnings over all rooms."""
        return sum(len(r.warnings) for r in (self.coordinator.data or {}).values())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Which room has which warning."""
        return {
            room.name: self.coordinator.data[room.key].warnings
            for room in self.coordinator.rooms
            if self.coordinator.data and self.coordinator.data[room.key].warnings
        }


class RoomEnergySensor(RoomEntity, SensorEntity):
    """Estimated energy of one room today. Recalculated after every meter reading."""

    _attr_translation_key = "energy_today"
    _attr_icon = "mdi:lightning-bolt"
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator: ValveWatchCoordinator, room) -> None:
        super().__init__(coordinator, room, "energy_today")

    @property
    def native_value(self) -> float:
        return round(self.coordinator.today_kwh(self.room.key), 3)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"calibrated": self.coordinator.ledger.calibrated}


class EnergyTodaySensor(HubEntity, SensorEntity):
    """Estimated energy of all rooms today."""

    _attr_translation_key = "energy_today"
    _attr_icon = "mdi:lightning-bolt"
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator: ValveWatchCoordinator) -> None:
        super().__init__(coordinator, "energy_today")

    @property
    def native_value(self) -> float:
        return round(self.coordinator.today_kwh(), 3)


class EnergyMonthSensor(EnergyTodaySensor):
    """Estimated energy of all rooms this month."""

    _attr_translation_key = "energy_month"

    def __init__(self, coordinator: ValveWatchCoordinator) -> None:
        HubEntity.__init__(self, coordinator, "energy_month")

    @property
    def native_value(self) -> float:
        return round(self.coordinator.month_kwh(), 3)


class EnergyTotalSensor(HubEntity, SensorEntity):
    """Running estimate that only goes up, for the energy dashboard and statistics."""

    _attr_translation_key = "energy_total"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator: ValveWatchCoordinator) -> None:
        super().__init__(coordinator, "energy_total")

    @property
    def native_value(self) -> float:
        return round(self.coordinator.ledger.energy_total, 3)


class CostMonthSensor(HubEntity, SensorEntity):
    """Usage cost of this month, without fixed costs. Unknown until a price is entered."""

    _attr_translation_key = "cost_month"
    _attr_icon = "mdi:currency-eur"
    _attr_native_unit_of_measurement = CURRENCY_EURO
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator: ValveWatchCoordinator) -> None:
        super().__init__(coordinator, "cost_month")

    @property
    def native_value(self) -> float | None:
        cost = self.coordinator.month_cost()
        return None if cost is None else round(cost, 2)


class YearBalanceSensor(HubEntity, SensorEntity):
    """Expected additional payment of the yearly bill, negative for a credit."""

    _attr_translation_key = "year_balance"
    _attr_icon = "mdi:scale-balance"
    _attr_native_unit_of_measurement = CURRENCY_EURO
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator: ValveWatchCoordinator) -> None:
        super().__init__(coordinator, "year_balance")

    @property
    def native_value(self) -> float | None:
        data = self.coordinator.year_forecast()
        return None if not data or data["balance"] is None else round(data["balance"], 2)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.year_forecast() or {}
        return {key: data.get(key) for key in ("year", "total", "advances", "monthly_needed", "missing")}
