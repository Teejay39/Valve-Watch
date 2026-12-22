"""Delivery of the card: after an update the browser must load the new file by itself."""

import json
from pathlib import Path
import re

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.valve_watch.const import DOMAIN, FRONTEND_URL, LOADER_URL, VERSION

COMPONENT = Path(__file__).parent.parent / "custom_components" / DOMAIN


async def setup_component(hass: HomeAssistant) -> None:
    hass.data.setdefault(DATA_EXTRA_MODULE_URL, FakeUrls())
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()


class FakeUrls:
    """Stands in for the frontend, which is not installed in the tests."""

    def __init__(self) -> None:
        self.urls: list[str] = []

    def add(self, url: str) -> None:
        self.urls.append(url)


def test_versions_match():
    card = (COMPONENT / "frontend" / "valve-watch-card.js").read_text(encoding="utf-8")
    assert re.search(r'const FALLBACK_VERSION = "([^"]+)"', card)[1] == VERSION
    assert json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))["version"] == VERSION


async def test_loader_points_to_current_card(hass: HomeAssistant, hass_client_no_auth):
    await setup_component(hass)

    # The start page may be cached, so it must only contain the fixed address, never a version
    assert hass.data[DATA_EXTRA_MODULE_URL].urls == [LOADER_URL]

    client = await hass_client_no_auth()
    response = await client.get(LOADER_URL)
    assert response.status == 200
    assert response.content_type == "text/javascript"
    assert response.headers["Cache-Control"] == "no-store"
    card_url = re.fullmatch(r'import "([^"]+)";\n', await response.text())[1]
    assert card_url.startswith(f"{FRONTEND_URL}?v={VERSION}-")
    assert (await client.get(card_url)).status == 200


async def test_version_command(hass: HomeAssistant, hass_ws_client):
    await setup_component(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/version"})
    assert (await client.receive_json())["result"] == {"version": VERSION}
