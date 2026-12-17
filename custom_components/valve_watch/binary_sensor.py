"""Binary sensors of Valve Watch."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ValveWatchCoordinator, RoomConfig
from .engine import RoomResult
from .entity import RoomEntity


@dataclass(frozen=True, kw_only=True)
class HeatBinaryDescription(BinarySensorEntityDescription):
    """Description of a per-room binary sensor."""

    value_fn: Callable[[RoomResult], bool]


ROOM_BINARY_SENSORS: tuple[HeatBinaryDescription, ...] = (
    HeatBinaryDescription(
        key="heating",
        translation_key="heating",
        device_class=BinarySensorDeviceClass.HEAT,
        value_fn=lambda r: r.heating,
    ),
    HeatBinaryDescription(
        key="hidden",
        translation_key="hidden",
        icon="mdi:eye-off-outline",
        value_fn=lambda r: r.hidden,
    ),
    HeatBinaryDescription(
        key="problem",
        translation_key="problem",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda r: bool(r.warnings),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the binary sensors."""
    coordinator: ValveWatchCoordinator = entry.runtime_data
    async_add_entities(
        RoomBinarySensor(coordinator, room, description)
        for room in coordinator.rooms
        for description in ROOM_BINARY_SENSORS
    )


class RoomBinarySensor(RoomEntity, BinarySensorEntity):
    """A yes/no value of one room."""

    entity_description: HeatBinaryDescription

    def __init__(
        self, coordinator: ValveWatchCoordinator, room: RoomConfig, description: HeatBinaryDescription
    ) -> None:
        super().__init__(coordinator, room, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return the state."""
        result = self.result
        return None if result is None else self.entity_description.value_fn(result)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """List the active warnings on the problem sensor."""
        result = self.result
        if result is None or self.entity_description.key != "problem":
            return None
        return {"reasons": result.warnings, "since": result.warning_since}
