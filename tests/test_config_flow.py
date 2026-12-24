"""Settings menu: order, nothing gets lost, every field has a text."""

import json
from pathlib import Path

import pytest

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.valve_watch.const import DOMAIN

from .test_integration import BUERO, COUCH, room, set_room

CATEGORIES = ["general", "notifications", "rooms_select", "sizes", "warnings", "costs", "prices", "water", "forecast"]
MENU = [*CATEGORIES, "finish"]
OPTIONS = {
    "language": "de",
    "card_design": "modern",
    "report_notify": "notify.mobile_app_a",
    "report_day": "mon",
    "report_time": "07:30:00",
    "reminder_notify": "notify.mobile_app_a",
    "reminder_day": 15,
    "reminder_time": "19:00:00",
    "price_changes": [{"valid_from": "2027-01-01", "price_ct": 14}],
    "rooms": [
        room(BUERO, "Büro", "heizung_buro", window_entity="binary_sensor.fenster", width_cm=100, height_cm=60, radiator_type="22"),
        room(COUCH, "Couch", "heizung_couch", battery_entity="sensor.batterie", power_w=900),
    ],
    "min_pct": 2,
    "window_minutes": 6,
    "stuck_minutes": 25,
    "no_rise_hours": 4,
    "no_rise_delta": 0.5,
    "battery_low": 25,
    "price_ct": 12.5,
    "fixed_per_year": 100,
    "meter_entity": "sensor.waerme",
    "outdoor_entity": "sensor.aussen",
    "water": True,
    "water_price": 5.5,
    "warming_price": 9,
    "water_fixed_per_year": 50,
    "water_warm_entity": "sensor.warm",
    "water_cold_entity": "sensor.kalt",
    "advance_monthly": 200,
    "advance_new": 250,
    "advance_new_from": "2026-11-01",
    "other_costs_per_year": 500,
    "bill_date": "2025-12-31",
    "bill_heat": 1000,
    "bill_warm": 20,
    "bill_cold": 50,
}


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    set_room(hass, BUERO, "heizung_buro")
    set_room(hass, COUCH, "heizung_couch")
    entry = MockConfigEntry(domain=DOMAIN, title="Valve Watch", options=OPTIONS)
    entry.add_to_hass(hass)
    return entry


async def open_step(hass: HomeAssistant, entry: MockConfigEntry, step: str):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert list(result["menu_options"]) == MENU
    return await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": step})


def shown(result) -> dict:
    """Values filled into the form. Home Assistant does not send empty fields."""
    values = {}
    for key in result["data_schema"].schema:
        value = (key.description or {}).get("suggested_value")
        if value is None and callable(key.default):
            value = key.default()
        if value is not None:
            values[str(key)] = value
    return values


@pytest.mark.parametrize("step", CATEGORIES)
async def test_saving_unchanged_keeps_every_setting(hass: HomeAssistant, entry, step: str):
    result = await open_step(hass, entry, step)
    for _ in range(4):  # rooms and sizes ask one room after the other
        if result["type"] is not FlowResultType.FORM:
            break
        assert not result["errors"]
        result = await hass.config_entries.options.async_configure(result["flow_id"], shown(result))
    assert result["type"] is FlowResultType.MENU
    assert dict(entry.options) == OPTIONS


async def test_emptied_report_target_is_removed(hass: HomeAssistant, entry):
    result = await open_step(hass, entry, "notifications")
    values = shown(result)
    del values["report_notify"]
    await hass.config_entries.options.async_configure(result["flow_id"], values)
    assert dict(entry.options) == {k: v for k, v in OPTIONS.items() if k != "report_notify"}


async def test_phones_come_first(hass: HomeAssistant, entry):
    for name in ("alexa", "mobile_app_b", "persistent_notification", "send_message"):
        hass.services.async_register("notify", name, lambda call: None)
    result = await open_step(hass, entry, "notifications")
    selector = next(v for k, v in result["data_schema"].schema.items() if k == "report_notify")
    assert selector.config["options"] == ["notify.mobile_app_b", "notify.alexa"]


@pytest.mark.parametrize("language", ["de", "en"])
async def test_every_field_has_a_text(hass: HomeAssistant, entry, language: str):
    path = Path(__file__).parent.parent / "custom_components" / DOMAIN / "translations" / f"{language}.json"
    texts = json.loads(path.read_text(encoding="utf-8"))
    steps = texts["options"]["step"]
    assert list(steps["init"]["menu_options"]) == MENU
    for step in CATEGORIES:
        result = await open_step(hass, entry, step)
        assert {str(k) for k in result["data_schema"].schema} == set(steps[result["step_id"]]["data"])
        assert steps[result["step_id"]]["title"] == steps["init"]["menu_options"][step]
    assert set(texts["config"]["step"]["user"]["data"]) == {"language", "card_design"}
    assert texts["config"]["create_entry"]["default"]


async def test_several_categories_in_one_dialog(hass: HomeAssistant, entry):
    """Back to the menu after every category, each one is stored although Valve Watch reloads meanwhile."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    configure = hass.config_entries.options.async_configure
    flow_id = (await open_step(hass, entry, "general"))["flow_id"]
    expected = dict(OPTIONS)

    async def check(result):
        assert result["type"] is FlowResultType.MENU and list(result["menu_options"]) == MENU
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        assert dict(entry.options) == expected  # also if the dialog is closed with the X now

    expected.update(language="en", card_design="classic")
    await check(await configure(flow_id, {"language": "en", "card_design": "classic"}))

    # rooms: only the office is left, its size stays
    await configure(flow_id, {"next_step_id": "rooms_select"})
    result = await configure(flow_id, {"climates": [BUERO]})
    expected["rooms"] = [OPTIONS["rooms"][0]]
    await check(await configure(flow_id, shown(result)))

    # the sizes start with the rooms just stored, twice in a row
    for width in (120, 140):
        result = await configure(flow_id, {"next_step_id": "sizes"})
        assert result["description_placeholders"] == {"room": "Büro", "progress": "1/1"}
        expected["rooms"] = [{**OPTIONS["rooms"][0], "width_cm": width}]
        await check(await configure(flow_id, {**shown(result), "width_cm": width}))

    result = await configure(flow_id, {"next_step_id": "finish"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert dict(entry.options) == expected
    assert entry.state is ConfigEntryState.LOADED
