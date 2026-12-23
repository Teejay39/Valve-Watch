"""Base entities for Valve Watch."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ValveWatchCoordinator, RoomConfig
from .engine import RoomResult


# Newer versions of Home Assistant link devices by id and drop the old way in 2027.8
HAS_VIA_DEVICE_ID = "via_device_id" in getattr(DeviceInfo, "__annotations__", {})


def hub_fields(entry_id: str) -> dict[str, Any]:
    """The device that holds the overview entities."""
    return {
        "identifiers": {(DOMAIN, f"{entry_id}_hub")},
        "name": "Valve Watch",
        "manufacturer": "Valve Watch",
        "entry_type": DeviceEntryType.SERVICE,
    }


def hub_device(entry_id: str) -> DeviceInfo:
    return DeviceInfo(**hub_fields(entry_id))


class HubEntity(CoordinatorEntity[ValveWatchCoordinator]):
    """Entity that belongs to the overview device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ValveWatchCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_device_info = hub_device(entry_id)


class RoomEntity(CoordinatorEntity[ValveWatchCoordinator]):
    """Entity that belongs to one room."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ValveWatchCoordinator, room: RoomConfig, key: str) -> None:
        super().__init__(coordinator)
        self.room = room
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_{room.key}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry_id}_{room.key}")},
            name=room.name,
            manufacturer="Valve Watch",
            **(
                {"via_device_id": coordinator.hub_device_id}
                if HAS_VIA_DEVICE_ID
                else {"via_device": (DOMAIN, f"{entry_id}_hub")}
            ),
        )

    @property
    def result(self) -> RoomResult | None:
        """Latest computed state of this room."""
        return (self.coordinator.data or {}).get(self.room.key)
