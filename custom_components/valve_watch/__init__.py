"""Valve Watch - shows how much your radiators really heat."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

from aiohttp import web
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, FRONTEND_URL, LOADER_URL, VERSION
from .coordinator import ValveWatchCoordinator
from .entity import hub_device
from .resource import async_add_resource, async_remove_resource

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["sensor", "binary_sensor"]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type ValveWatchConfigEntry = ConfigEntry[ValveWatchCoordinator]


def _file_hash(path: Path) -> str:
    """Short content hash, so that every change of the card gets a new address."""
    return hashlib.md5(path.read_bytes(), usedforsecurity=False).hexdigest()[:8]


class CardLoaderView(HomeAssistantView):
    """Tiny script with a fixed address that always loads the current card.

    Browsers may keep the start page of Home Assistant, including the script addresses in it.
    With the versioned card address in there, the old card would come back after an update.
    """

    url = LOADER_URL
    name = f"api:{DOMAIN}:card"
    requires_auth = False  # browsers load scripts without a login, like the card itself

    def __init__(self, card_url: str) -> None:
        """Remember the script that imports the card."""
        self._body = f'import "{card_url}";\n'

    async def get(self, request: web.Request) -> web.Response:
        """Return the loader, never to be cached."""
        return web.Response(text=self._body, content_type="text/javascript", headers={"Cache-Control": "no-store"})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/version"})
@callback
def ws_version(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Tell an open page which card version belongs to the running integration."""
    connection.send_result(msg["id"], {"version": VERSION})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the dashboard card and load it into the frontend."""
    http = getattr(hass, "http", None)
    if http is None:
        _LOGGER.debug("HTTP not available, dashboard card not registered")
        return True

    from homeassistant.components.frontend import add_extra_js_url

    card = Path(__file__).parent / "frontend" / "valve-watch-card.js"
    await http.async_register_static_paths([StaticPathConfig(FRONTEND_URL, str(card), False)])
    digest = await hass.async_add_executor_job(_file_hash, card)
    http.register_view(CardLoaderView(f"{FRONTEND_URL}?v={VERSION}-{digest}"))
    add_extra_js_url(hass, LOADER_URL)
    websocket_api.async_register_command(hass, ws_version)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> bool:
    """Set up Valve Watch from a config entry."""
    coordinator = ValveWatchCoordinator(hass, entry)
    await coordinator.async_start()
    entry.runtime_data = coordinator

    # The overview device must exist before the room devices can point at it.
    dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, **hub_device(entry.entry_id))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await async_add_resource(hass)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_shutdown()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> None:
    """The integration was deleted."""
    await async_remove_resource(hass)


async def _async_reload(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> None:
    """Reload after the options changed."""
    await hass.config_entries.async_reload(entry.entry_id)
