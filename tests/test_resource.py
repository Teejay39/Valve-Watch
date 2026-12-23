"""The dashboard resource that brings the card to pages loaded during a start of Home Assistant."""

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.valve_watch.resource import MARKER, RESOURCE_URL

from .test_frontend import FakeUrls
from .test_integration import setup_entry


async def setup_lovelace(hass: HomeAssistant, config: dict | None = None) -> None:
    hass.data.setdefault(DATA_EXTRA_MODULE_URL, FakeUrls())  # the frontend is not installed in the tests
    assert await async_setup_component(hass, "lovelace", config or {})


def urls(hass: HomeAssistant) -> list[str]:
    return [item["url"] for item in hass.data[LOVELACE_DATA].resources.async_items()]


async def test_resource_added_once_and_removed(hass: HomeAssistant):
    await setup_lovelace(hass)
    other = {"res_type": "module", "url": "/local/other-card.js"}
    await hass.data[LOVELACE_DATA].resources.async_create_item(other)

    entry = await setup_entry(hass)
    assert urls(hass) == ["/local/other-card.js", RESOURCE_URL]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert urls(hass) == ["/local/other-card.js", RESOURCE_URL]

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert urls(hass) == ["/local/other-card.js"]


async def test_older_loader_is_replaced(hass: HomeAssistant):
    await setup_lovelace(hass)
    old = {"res_type": "module", "url": f"data:text/javascript,/*%20{MARKER}%20*/"}
    await hass.data[LOVELACE_DATA].resources.async_create_item(old)
    await setup_entry(hass)
    assert urls(hass) == [RESOURCE_URL]


async def test_yaml_resources_are_left_alone(hass: HomeAssistant):
    await setup_lovelace(hass, {"lovelace": {"resource_mode": "yaml"}})
    await setup_entry(hass)
    assert urls(hass) == []
