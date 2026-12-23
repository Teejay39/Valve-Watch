"""Number entity to type in the reading of the heat meter."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ValveWatchCoordinator
from .entity import HubEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([MeterReading(entry.runtime_data)])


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
