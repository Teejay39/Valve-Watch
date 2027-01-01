"""Integration tests: setup, entities, persistence, config flow."""

from datetime import date, timedelta

import pytest

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.valve_watch.config_flow import default_room_name, detect_entities
from custom_components.valve_watch.const import DEFAULT_OPTIONS, DOMAIN
from custom_components.valve_watch.forecast import heating_share

BUERO = "climate.heizung_buro_thermostat"
COUCH = "climate.heizung_couch_thermostat"


def room(climate, name, base, **extra):
    return {
        "climate": climate,
        "name": name,
        "open_entity": f"number.{base}_ventiloffnungswinkel",
        "close_entity": f"number.{base}_ventilschliesswinkel",
        **extra,
    }


def set_room(hass, climate, base, *, mode="heat", action="idle", setpoint=21.0, current=19.5, open_deg=30, close_deg=85):
    hass.states.async_set(climate, mode, {"hvac_action": action, "temperature": setpoint, "current_temperature": current})
    hass.states.async_set(f"number.{base}_ventiloffnungswinkel", str(open_deg))
    hass.states.async_set(f"number.{base}_ventilschliesswinkel", str(close_deg))


async def setup_entry(hass: HomeAssistant, rooms=None, options=None) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Valve Watch",
        options={**DEFAULT_OPTIONS, "rooms": rooms or [room(BUERO, "Büro", "heizung_buro")], **(options or {})},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def settle(hass: HomeAssistant, freezer, seconds: int = 3) -> None:
    """Let the 2 s debounce of the coordinator run out."""
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def eid(hass, platform, entry, key):
    registry = er.async_get(hass)
    found = registry.async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}_{key}")
    assert found, f"{platform} {key} not registered"
    return found


async def test_hidden_heating_is_detected(hass: HomeAssistant):
    set_room(hass, BUERO, "heizung_buro")                       # thermostat idle, closing 85 -> 15 % open
    entry = await setup_entry(hass)

    assert hass.states.get(eid(hass, "sensor", entry, "heizung_buro_thermostat_valve")).state == "15"
    assert hass.states.get(eid(hass, "binary_sensor", entry, "heizung_buro_thermostat_heating")).state == "on"
    assert hass.states.get(eid(hass, "binary_sensor", entry, "heizung_buro_thermostat_hidden")).state == "on"

    valve = hass.states.get(eid(hass, "sensor", entry, "heizung_buro_thermostat_valve"))
    assert valve.attributes["source"] == "idle"
    assert valve.attributes["closing_degree"] == 85

    overview = hass.states.get(eid(hass, "sensor", entry, "heating_rooms"))
    assert overview.state == "1"
    assert overview.attributes["valve_watch"] is True
    assert overview.attributes["hidden_rooms"] == 1
    r = overview.attributes["rooms"][0]
    assert r["name"] == "Büro" and r["pct"] == 15 and r["hidden"] is True
    assert r["valve_entity"] == eid(hass, "sensor", entry, "heizung_buro_thermostat_valve")


async def test_states_follow_the_thermostat(hass: HomeAssistant, freezer):
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass)
    valve = eid(hass, "sensor", entry, "heizung_buro_thermostat_valve")
    hidden = eid(hass, "binary_sensor", entry, "heizung_buro_thermostat_hidden")

    set_room(hass, BUERO, "heizung_buro", action="heating", open_deg=40)
    await settle(hass, freezer)
    assert hass.states.get(valve).state == "40"
    assert hass.states.get(hidden).state == "off"

    set_room(hass, BUERO, "heizung_buro", action="idle", open_deg=0, close_deg=100, current=21.5)
    await settle(hass, freezer)
    assert hass.states.get(valve).state == "0"
    heating = hass.states.get(eid(hass, "binary_sensor", entry, "heizung_buro_thermostat_heating"))
    assert heating.state == "off"
    assert hass.states.get(eid(hass, "sensor", entry, "heating_rooms")).state == "0"


async def test_thermostat_off_means_closed(hass: HomeAssistant):
    set_room(hass, BUERO, "heizung_buro", mode="off", action="off", open_deg=40, close_deg=85)   # stale numbers
    entry = await setup_entry(hass)
    assert hass.states.get(eid(hass, "sensor", entry, "heizung_buro_thermostat_valve")).state == "0"


async def test_unavailable_thermostat(hass: HomeAssistant, freezer):
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass)
    hass.states.async_set(BUERO, "unavailable")
    await settle(hass, freezer)
    problem = hass.states.get(eid(hass, "binary_sensor", entry, "heizung_buro_thermostat_problem"))
    assert problem.state == "on" and problem.attributes["reasons"] == ["offline"]
    assert hass.states.get(eid(hass, "sensor", entry, "warnings")).state == "1"


async def test_heating_time_is_counted(hass: HomeAssistant, freezer):
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass)
    today = eid(hass, "sensor", entry, "heizung_buro_thermostat_heating_today")
    hidden = eid(hass, "sensor", entry, "heizung_buro_thermostat_hidden_today")

    for _ in range(10):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    assert float(hass.states.get(today).state) == 10.0
    assert float(hass.states.get(hidden).state) == 10.0


async def test_counters_survive_restart(hass: HomeAssistant, freezer):
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass)
    for _ in range(5):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    today = eid(hass, "sensor", entry, "heizung_buro_thermostat_heating_today")
    assert float(hass.states.get(today).state) == 5.0


async def test_two_rooms_and_optional_sensors(hass: HomeAssistant):
    set_room(hass, BUERO, "heizung_buro", action="heating", open_deg=40, current=18.0)
    set_room(hass, COUCH, "heizung_couch", open_deg=0, close_deg=100, current=21.5)
    hass.states.async_set("binary_sensor.fenster_buro", "on")
    hass.states.async_set("sensor.buro_batterie", "12")
    entry = await setup_entry(
        hass,
        rooms=[
            room(BUERO, "Büro", "heizung_buro", window_entity="binary_sensor.fenster_buro", battery_entity="sensor.buro_batterie"),
            room(COUCH, "Couch", "heizung_couch"),
        ],
        options={"window_minutes": 0},
    )
    assert hass.states.get(eid(hass, "sensor", entry, "heating_rooms")).state == "1"
    problem = hass.states.get(eid(hass, "binary_sensor", entry, "heizung_buro_thermostat_problem"))
    assert problem.state == "on"
    assert set(problem.attributes["reasons"]) == {"window_open", "battery_low"}
    couch = hass.states.get(eid(hass, "binary_sensor", entry, "heizung_couch_thermostat_problem"))
    assert couch.state == "off"


# ---------------------------------------------------------------- config flow
def make_device(hass: HomeAssistant, entry: MockConfigEntry):
    """A device that looks like a TRVZB in ZHA (English entity names)."""
    zha = MockConfigEntry(domain="zha", title="ZHA")
    zha.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=zha.entry_id, identifiers={("zha", "trv1")}, name="Heizung Büro"
    )
    registry = er.async_get(hass)
    registry.async_get_or_create("climate", "zha", "c1", suggested_object_id="heizung_buro_thermostat", device_id=device.id, config_entry=zha)
    registry.async_get_or_create("number", "zha", "n1", suggested_object_id="heizung_buro_valve_opening_degree", device_id=device.id, config_entry=zha, original_name="Valve opening degree")
    registry.async_get_or_create("number", "zha", "n2", suggested_object_id="heizung_buro_valve_closing_degree", device_id=device.id, config_entry=zha, original_name="Valve closing degree")
    registry.async_get_or_create("number", "zha", "n3", suggested_object_id="heizung_buro_local_temperature_calibration", device_id=device.id, config_entry=zha, original_name="Local temperature calibration")
    registry.async_get_or_create("sensor", "zha", "s1", suggested_object_id="heizung_buro_battery", device_id=device.id, config_entry=zha, original_device_class="battery")


async def test_detect_entities_via_device(hass: HomeAssistant):
    make_device(hass, None)
    found = detect_entities(hass, BUERO)
    assert found == {
        "open_entity": "number.heizung_buro_valve_opening_degree",
        "close_entity": "number.heizung_buro_valve_closing_degree",
        "battery_entity": "sensor.heizung_buro_battery",
    }


async def test_detect_entities_german_names_by_convention(hass: HomeAssistant):
    set_room(hass, COUCH, "heizung_couch")        # no registry entries, only states
    found = detect_entities(hass, COUCH)
    assert found["open_entity"] == "number.heizung_couch_ventiloffnungswinkel"
    assert found["close_entity"] == "number.heizung_couch_ventilschliesswinkel"


async def test_detect_entities_german_registry_names(hass: HomeAssistant):
    zha = MockConfigEntry(domain="zha", title="ZHA")
    zha.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(config_entry_id=zha.entry_id, identifiers={("zha", "x")}, name="Heizung Flur")
    registry = er.async_get(hass)
    registry.async_get_or_create("climate", "zha", "c", suggested_object_id="heizung_flur_thermostat", device_id=device.id, config_entry=zha)
    registry.async_get_or_create("number", "zha", "o", suggested_object_id="x1", device_id=device.id, config_entry=zha, original_name="Ventilöffnungswinkel")
    registry.async_get_or_create("number", "zha", "c2", suggested_object_id="x2", device_id=device.id, config_entry=zha, original_name="Ventilschließwinkel")
    found = detect_entities(hass, "climate.heizung_flur_thermostat")
    assert found["open_entity"] == "number.x1" and found["close_entity"] == "number.x2"


async def test_default_room_name(hass: HomeAssistant):
    hass.states.async_set(BUERO, "heat", {"friendly_name": "Heizung Büro Thermostat"})
    assert default_room_name(hass, BUERO) == "Heizung Büro"
    assert default_room_name(hass, "climate.flur_thermostat") == "flur"


async def test_config_flow_creates_entry(hass: HomeAssistant):
    make_device(hass, None)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"language": "en", "card_design": "modern"})
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "rooms_select"

    empty = await hass.config_entries.flow.async_configure(result["flow_id"], {"climates": []})
    assert empty["errors"] == {"base": "no_rooms"}

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"climates": [BUERO, COUCH]})
    assert result["step_id"] == "room" and result["description_placeholders"]["progress"] == "1/2"

    same = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Büro", "open_entity": "number.a", "close_entity": "number.a"},
    )
    assert same["errors"] == {"base": "same_entity"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Büro",
            "open_entity": "number.heizung_buro_valve_opening_degree",
            "close_entity": "number.heizung_buro_valve_closing_degree",
            "battery_entity": "sensor.heizung_buro_battery",
        },
    )
    assert result["step_id"] == "room" and result["description_placeholders"]["progress"] == "2/2"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Couch", "open_entity": "number.heizung_couch_ventiloffnungswinkel", "close_entity": "number.heizung_couch_ventilschliesswinkel"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    rooms = result["options"]["rooms"]
    assert [r["name"] for r in rooms] == ["Büro", "Couch"]
    assert rooms[0]["battery_entity"] == "sensor.heizung_buro_battery"
    assert "window_entity" not in rooms[0]
    assert result["options"]["language"] == "en" and result["options"]["card_design"] == "modern"
    assert result["options"]["window_minutes"] == DEFAULT_OPTIONS["window_minutes"]


async def test_config_flow_single_instance(hass: HomeAssistant):
    set_room(hass, BUERO, "heizung_buro")
    await setup_entry(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "single_instance_allowed"


async def test_options_flow_warning_limits(hass: HomeAssistant):
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "warnings"})
    assert result["step_id"] == "warnings"
    values = {**DEFAULT_OPTIONS, "battery_low": 35, "min_pct": 10}
    result = await hass.config_entries.options.async_configure(result["flow_id"], values)
    assert result["type"] is FlowResultType.MENU
    await hass.async_block_till_done()
    assert entry.options["battery_low"] == 35
    assert entry.options["rooms"][0]["name"] == "Büro"          # rooms are kept
    # min_pct 10 % -> the 15 % valve still counts
    assert hass.states.get(eid(hass, "binary_sensor", entry, "heizung_buro_thermostat_heating")).state == "on"


async def test_options_flow_change_rooms(hass: HomeAssistant):
    set_room(hass, BUERO, "heizung_buro")
    set_room(hass, COUCH, "heizung_couch")
    entry = await setup_entry(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "rooms_select"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"climates": [BUERO, COUCH]})
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"name": "Büro neu", "open_entity": "number.heizung_buro_ventiloffnungswinkel", "close_entity": "number.heizung_buro_ventilschliesswinkel"},
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"name": "Couch", "open_entity": "number.heizung_couch_ventiloffnungswinkel", "close_entity": "number.heizung_couch_ventilschliesswinkel"},
    )
    assert result["type"] is FlowResultType.MENU
    await hass.async_block_till_done()
    assert [r["name"] for r in entry.options["rooms"]] == ["Büro neu", "Couch"]
    assert hass.states.get(eid(hass, "sensor", entry, "heating_rooms")).attributes["total_rooms"] == 2


async def test_card_is_served_and_loaded(hass: HomeAssistant):
    from unittest.mock import AsyncMock, MagicMock, patch

    hass.http = MagicMock()
    hass.http.async_register_static_paths = AsyncMock()
    set_room(hass, BUERO, "heizung_buro")
    with patch("homeassistant.components.frontend.add_extra_js_url") as add_js:
        await setup_entry(hass)
    hass.http.async_register_static_paths.assert_awaited_once()
    config = hass.http.async_register_static_paths.await_args.args[0][0]
    assert config.url_path == "/valve_watch_static/valve-watch-card.js"
    from pathlib import Path
    assert Path(config.path).is_file()
    add_js.assert_called_once()
    assert add_js.call_args.args[1] == "/api/valve_watch/card.js"


async def test_options_flow_general(hass: HomeAssistant):
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass)
    overview = eid(hass, "sensor", entry, "heating_rooms")
    assert hass.states.get(overview).attributes["card_design"] == "classic"      # default stays
    assert hass.states.get(overview).attributes["language"] == "auto"

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "general"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"language": "de", "card_design": "modern"})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.MENU
    assert entry.options["rooms"][0]["name"] == "Büro"          # rooms are kept
    assert hass.states.get(overview).attributes["card_design"] == "modern"
    assert hass.states.get(overview).attributes["language"] == "de"


async def test_water_and_year_are_off_until_set_up(hass: HomeAssistant):
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass)
    assert hass.states.get(eid(hass, "sensor", entry, "heating_rooms")).attributes["features"] == []
    assert not er.async_get(hass).async_get_entity_id("number", DOMAIN, f"{entry.entry_id}_water_warm_reading")
    data = entry.runtime_data.usage()
    assert data["water"] is None and data["year"] is None


async def test_water_readings_and_year_forecast(hass: HomeAssistant, freezer):
    freezer.move_to("2026-07-01 12:00:00+00:00")
    set_room(hass, BUERO, "heizung_buro")
    hass.states.async_set("sensor.cold_water", "70000", {"unit_of_measurement": "L"})
    options = {
        "water": True, "water_price": 10, "warming_price": 12, "water_cold_entity": "sensor.cold_water",
        "price_ct": 10, "fixed_per_year": 100,
        "advance_monthly": 100, "other_costs_per_year": 500,
        "bill_date": "2025-12-31", "bill_heat": 1000, "bill_warm": 20, "bill_cold": 50,
    }
    entry = await setup_entry(hass, options=options)
    assert hass.states.get(eid(hass, "sensor", entry, "heating_rooms")).attributes["features"] == ["water", "year"]

    for key, value in (("water_warm_reading", 30), ("meter_reading", 4000)):
        await hass.services.async_call(
            "number", "set_value", {"entity_id": eid(hass, "number", entry, key), "value": value}, blocking=True
        )
    data = entry.runtime_data.usage()
    warm, cold = data["water"]["meters"]["warm"], data["water"]["meters"]["cold"]
    assert warm["amount"] == pytest.approx(10) and warm["cost"] == pytest.approx(220)
    assert cold["amount"] == pytest.approx(20) and cold["cost"] == pytest.approx(200)  # litres from the sensor

    year = data["year"]
    assert year["missing"] == [] and year["advances"] == 1200
    heat = 3000 / heating_share(date(2025, 12, 31), date(2026, 7, 1)) * 0.10 + 100
    water = (10 * 22 + 20 * 10) * 365 / 182
    assert year["balance"] == pytest.approx(heat + water + 500 - 1200)
    balance = hass.states.get(eid(hass, "sensor", entry, "year_balance"))
    assert float(balance.state) == pytest.approx(year["balance"], abs=0.01)

    await hass.services.async_call(
        "button", "press", {"entity_id": eid(hass, "button", entry, "delete_water_warm_reading")}, blocking=True
    )
    assert entry.runtime_data.usage()["water"]["meters"]["warm"]["reading"] is None


async def test_options_flow_water_and_forecast(hass: HomeAssistant):
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass)
    for step, values in (
        ("water", {"water": True, "water_price": 10.5}),
        ("forecast", {"advance_monthly": 200, "advance_new": 250, "advance_new_from": "2026-11-01"}),
    ):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": step})
        result = await hass.config_entries.options.async_configure(result["flow_id"], values)
        assert result["type"] is FlowResultType.MENU
        await hass.async_block_till_done()
    assert entry.options["water"] is True and entry.options["advance_new_from"] == "2026-11-01"
    assert entry.options["rooms"][0]["name"] == "Büro"
    assert hass.states.get(eid(hass, "sensor", entry, "heating_rooms")).attributes["features"] == ["water", "year"]

    # switching water off again removes the tab
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "water"})
    await hass.config_entries.options.async_configure(result["flow_id"], {"water": False})
    await hass.async_block_till_done()
    assert hass.states.get(eid(hass, "sensor", entry, "heating_rooms")).attributes["features"] == ["year"]


async def test_reading_log_over_websocket(hass: HomeAssistant, hass_ws_client):
    hass.data.setdefault(DATA_EXTRA_MODULE_URL, set())
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "websocket_api", {})
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass, options={"bill_date": "2025-12-31", "bill_heat": 1000})
    number = eid(hass, "number", entry, "meter_reading")
    await hass.services.async_call("number", "set_value", {"entity_id": number, "value": 2000}, blocking=True)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/readings"})
    rows = (await client.receive_json())["result"]["readings"]
    assert [(r["value"], r["source"]) for r in rows] == [(2000, "manual"), (1000, "bill")]


async def test_card_view_is_kept_for_all_devices(hass: HomeAssistant, hass_ws_client):
    """The order chosen in the card comes with the areas, over the websocket, and survives a reload."""
    hass.data.setdefault(DATA_EXTRA_MODULE_URL, set())
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "websocket_api", {})
    area = ar.async_get(hass).async_create("Büro")
    thermostat = er.async_get(hass).async_get_or_create("climate", "test", "buero", suggested_object_id="heizung_buro_thermostat")
    er.async_get(hass).async_update_entity(thermostat.entity_id, area_id=area.id)
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass)
    overview = eid(hass, "sensor", entry, "heating_rooms")
    attributes = hass.states.get(overview).attributes
    assert attributes["rooms"][0]["area"] == "Büro"
    assert attributes["view"] == {"sort": "room", "order": []}
    assert attributes["meters_due"] == ["heat"]

    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/set_view", "sort": "manual", "order": ["b", "a", "b"]})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    assert hass.states.get(overview).attributes["view"] == {"sort": "manual", "order": ["b", "a"]}
    await client.send_json_auto_id({"type": f"{DOMAIN}/set_view", "sort": "colour"})
    assert not (await client.receive_json())["success"]

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(overview).attributes["view"] == {"sort": "manual", "order": ["b", "a"]}

    number = eid(hass, "number", entry, "meter_reading")
    await hass.services.async_call("number", "set_value", {"entity_id": number, "value": 2000}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(overview).attributes["meters_due"] == []


async def test_doubtful_reading_needs_a_confirmation(hass: HomeAssistant, hass_ws_client):
    hass.data.setdefault(DATA_EXTRA_MODULE_URL, set())
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, "websocket_api", {})
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass, options={"water": True})
    number = eid(hass, "number", entry, "water_cold_reading")
    await hass.services.async_call("number", "set_value", {"entity_id": number, "value": 232.679}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("number", "set_value", {"entity_id": number, "value": 233984}, blocking=True)

    client = await hass_ws_client(hass)

    async def save(**data):
        await client.send_json_auto_id({"type": f"{DOMAIN}/save_reading", "meter": "cold", **data})
        return await client.receive_json()

    answer = (await save(value=233984))["result"]
    assert answer["saved"] is False and answer["doubt"]["suggestion"] == 233.984
    assert float(hass.states.get(number).state) == 232.679
    assert (await save(value=233.984))["result"] == {"saved": True}
    assert float(hass.states.get(number).state) == 233.984
    assert (await save(value=233984, confirmed=True))["result"] == {"saved": True}
    assert float(hass.states.get(number).state) == 233984
    assert not (await save(value=1))["success"]  # lower than the last one
