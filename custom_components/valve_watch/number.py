"""Number entity to type in the reading of the heat meter."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfEnergy, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ValveWatchCoordinator
from .entity import HubEntity
from .forecast import WATER_METERS


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: ValveWatchCoordinator = entry.runtime_data
    entities: list[NumberEntity] = [MeterReading(coordinator)]
    if coordinator.water_enabled:
        entities.extend(WaterReading(coordinator, meter) for meter in WATER_METERS)
    async_add_entities(entities)


class MeterReading(HubEntity, NumberEntity):
    """The last reading; setting a value records a new one."""

    _attr_translation_key = "meter_reading"
    _attr_icon = "mdi:counter"
    _attr_native_min_value = 0
    _attr_native_max_value = 10_000_000
    _attr_native_step = 0.001
    _attr_mode = NumberMode.BOX
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR

    def __init__(self, coordinator: ValveWatchCoordinator) -> None:
        super().__init__(coordinator, "meter_reading")

    @property
    def native_value(self) -> float | None:
        readings = self.coordinator.ledger.readings
        return readings[-1]["kwh"] if readings else None

    @property
    def extra_state_attributes(self):
        readings = self.coordinator.ledger.readings
        return {"read_at": readings[-1]["ts"] if readings else None, "readings": len(readings)}

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_add_reading(value)


class WaterReading(HubEntity, NumberEntity):
    """The last reading of a water meter; setting a value records a new one."""

    _attr_icon = "mdi:water"
    _attr_native_min_value = 0
    _attr_native_max_value = 1_000_000
    _attr_native_step = 0.001
    _attr_mode = NumberMode.BOX
    _attr_native_unit_of_measurement = UnitOfVolume.CUBIC_METERS

    def __init__(self, coordinator: ValveWatchCoordinator, meter: str) -> None:
        super().__init__(coordinator, f"water_{meter}_reading")
        self._meter = meter
        self._attr_translation_key = f"water_{meter}_reading"

    @property
    def native_value(self) -> float | None:
        readings = self.coordinator.ledger.water[self._meter]
        return readings[-1]["m3"] if readings else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_add_water_reading(self._meter, value)
