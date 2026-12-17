"""Valve Watch - shows how much your radiators really heat."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, FRONTEND_URL, VERSION
from .coordinator import ValveWatchCoordinator
from .entity import hub_device

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["sensor", "binary_sensor"]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type ValveWatchConfigEntry = ConfigEntry[ValveWatchCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the dashboard card and load it into the frontend."""
    http = getattr(hass, "http", None)
    if http is None:
        _LOGGER.debug("HTTP not available, dashboard card not registered")
        return True

    from homeassistant.components.frontend import add_extra_js_url
    from homeassistant.components.http import StaticPathConfig

    card = Path(__file__).parent / "frontend" / "valve-watch-card.js"
    await http.async_register_static_paths([StaticPathConfig(FRONTEND_URL, str(card), False)])
    add_extra_js_url(hass, f"{FRONTEND_URL}?v={VERSION}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> bool:
    """Set up Valve Watch from a config entry."""
    coordinator = ValveWatchCoordinator(hass, entry)
    await coordinator.async_start()
    entry.runtime_data = coordinator

    # The overview device must exist before the room devices can point at it.
    dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, **hub_device(entry.entry_id))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_shutdown()
    return unloaded


async def _async_reload(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> None:
    """Reload after the options changed."""
    await hass.config_entries.async_reload(entry.entry_id)
