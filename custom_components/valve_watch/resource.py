"""Dashboard resource that brings the card to pages loaded while Home Assistant is still starting.

The start page only lists the card once Valve Watch is set up. A page loaded before that never learns about it
and shows "Configuration error" until it is reloaded. Dashboard resources are stored by Home Assistant and are
there right from the start, so a tiny loader is kept there. It lives in the address itself (a data: URL), because
nothing of Valve Watch is served that early, and it asks for the card until that works.
"""

from __future__ import annotations

import logging
from urllib.parse import quote

from homeassistant.core import HomeAssistant

from .const import LOADER_URL

_LOGGER = logging.getLogger(__name__)

MARKER = "valve-watch-loader"

# A failed import is remembered by the browser for its address, so every try gets its own. Gives up after 10 minutes.
_SCRIPT = f"""/* {MARKER} */
const load = (n) => import(location.origin + "{LOADER_URL}" + (n ? "?try=" + n : ""))
  .catch(() => n < 200 && setTimeout(() => load(n + 1), 3000));
load(0);
"""
RESOURCE_URL = "data:text/javascript," + quote(_SCRIPT, safe="")


async def _resources(hass: HomeAssistant):
    """The stored dashboard resources, or None if they are kept in YAML (then there is nothing to manage)."""
    try:
        from homeassistant.components.lovelace.const import LOVELACE_DATA
        from homeassistant.components.lovelace.resources import ResourceStorageCollection
    except ImportError:
        return None
    data = hass.data.get(LOVELACE_DATA)
    if data is None or not isinstance(data.resources, ResourceStorageCollection):
        return None
    await data.resources.async_get_info()  # loads them, so that nothing is overwritten
    return data.resources


def _ours(resources) -> list[dict]:
    return [item for item in resources.async_items() if MARKER in item.get("url", "")]


async def async_add_resource(hass: HomeAssistant) -> None:
    """Add the loader once, or bring an older one up to date."""
    try:
        if (resources := await _resources(hass)) is None:
            return
        if not (items := _ours(resources)):
            await resources.async_create_item({"res_type": "module", "url": RESOURCE_URL})
        elif items[0]["url"] != RESOURCE_URL:
            await resources.async_update_item(items[0]["id"], {"url": RESOURCE_URL})
    except Exception:  # noqa: BLE001 - the card still works without it
        _LOGGER.warning("Could not add the dashboard resource of the card", exc_info=True)


async def async_remove_resource(hass: HomeAssistant) -> None:
    """Remove the loader together with the integration."""
    try:
        if (resources := await _resources(hass)) is None:
            return
        for item in _ours(resources):
            await resources.async_delete_item(item["id"])
    except Exception:  # noqa: BLE001
        _LOGGER.warning("Could not remove the dashboard resource of the card", exc_info=True)
