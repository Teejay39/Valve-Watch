"""Button to take back a mistyped meter reading."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ValveWatchCoordinator
from .entity import HubEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([DeleteReading(entry.runtime_data)])


class DeleteReading(HubEntity, ButtonEntity):
    """Delete the last meter reading."""

    _attr_translation_key = "delete_reading"
    _attr_icon = "mdi:undo"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: ValveWatchCoordinator) -> None:
        super().__init__(coordinator, "delete_reading")

    async def async_press(self) -> None:
        await self.coordinator.async_delete_reading()
