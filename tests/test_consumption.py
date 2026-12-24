"""Consumption, meter readings, costs and report inside Home Assistant."""

from datetime import timedelta

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from .test_frontend import setup_component
from .test_integration import BUERO, eid, room, set_room, settle, setup_entry


async def run(hass, freezer, minutes: int) -> None:
    for _ in range(minutes // 5):
        await settle(hass, freezer, 300)


def state(hass, platform, entry, key):
    return hass.states.get(eid(hass, platform, entry, key)).state


async def test_consumption_cost_and_meter(hass: HomeAssistant, freezer):
    freezer.move_to("2026-01-15 10:00:00+00:00")
    set_room(hass, BUERO, "heizung_buro", action="heating", open_deg=50)
    entry = await setup_entry(hass, rooms=[room(BUERO, "Büro", "heizung_buro", power_w=2000)], options={"price_ct": 10})
    number = eid(hass, "number", entry, "meter_reading")

    await hass.services.async_call("number", "set_value", {"entity_id": number, "value": 100}, blocking=True)
    await run(hass, freezer, 120)  # 2 h at 50 % of 2000 W = 2 units
    assert float(state(hass, "sensor", entry, "energy_today")) == pytest.approx(1.0, rel=0.02)  # rough factor
    await hass.services.async_call("number", "set_value", {"entity_id": number, "value": 108}, blocking=True)
    await hass.async_block_till_done()

    assert float(state(hass, "sensor", entry, "energy_today")) == pytest.approx(8, rel=0.02)
    assert float(state(hass, "sensor", entry, "heizung_buro_thermostat_energy_today")) == pytest.approx(8, rel=0.02)
    assert float(state(hass, "sensor", entry, "cost_month")) == pytest.approx(0.8, rel=0.02)
    assert state(hass, "number", entry, "meter_reading") == "108.0"

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("number", "set_value", {"entity_id": number, "value": 50}, blocking=True)

    await hass.services.async_call(
        "button", "press", {"entity_id": eid(hass, "button", entry, "delete_reading")}, blocking=True
    )
    await hass.async_block_till_done()
    assert state(hass, "number", entry, "meter_reading") == "100.0"


async def test_meter_sensor_is_read_once_a_day(hass: HomeAssistant, freezer):
    freezer.move_to("2026-01-15 10:00:00+00:00")
    set_room(hass, BUERO, "heizung_buro", action="heating")
    hass.states.async_set("sensor.meter", "5", {"unit_of_measurement": "MWh"})
    entry = await setup_entry(hass, options={"meter_entity": "sensor.meter"})
    hass.states.async_set("sensor.meter", "5.01", {"unit_of_measurement": "MWh"})
    await run(hass, freezer, 30)
    assert [r["kwh"] for r in entry.runtime_data.ledger.readings] == [5000]
    freezer.tick(timedelta(days=1))
    await run(hass, freezer, 10)
    assert [r["kwh"] for r in entry.runtime_data.ledger.readings] == [5000, 5010]


async def test_usage_survives_reload(hass: HomeAssistant, freezer):
    freezer.move_to("2026-01-15 10:00:00+00:00")
    set_room(hass, BUERO, "heizung_buro", action="heating", open_deg=100)
    hass.states.async_set("sensor.outside", "41", {"unit_of_measurement": "°F"})
    entry = await setup_entry(hass, options={"outdoor_entity": "sensor.outside"})
    await run(hass, freezer, 60)
    before = entry.runtime_data.usage()
    assert before["periods"]["day"]["kwh"] == pytest.approx(0.5, rel=0.02)
    assert before["chart"][-1]["temp"] == 5.0
    assert before["periods"]["day"]["cost"] is None

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.usage()["periods"]["day"]["kwh"] == pytest.approx(0.5, rel=0.02)


async def test_usage_is_served_to_the_card(hass: HomeAssistant, hass_ws_client):
    await setup_component(hass)  # http and the websocket commands
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "valve_watch/usage"})
    served = (await client.receive_json())["result"]
    assert served["periods"]["day"]["kwh"] == 0
    assert served["rooms"] == [{"key": "heizung_buro_thermostat", "name": "Büro", "sized": False}]
    assert served["reading_entity"] == eid(hass, "number", entry, "meter_reading")


async def test_weekly_report_is_sent(hass: HomeAssistant, freezer):
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to("2026-01-18 17:58:00+00:00")  # Sunday
    calls = async_mock_service(hass, "notify", "handy")
    set_room(hass, BUERO, "heizung_buro", action="heating")
    await setup_entry(hass, options={"report_notify": "notify.handy"})

    freezer.move_to("2026-01-18 18:00:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(calls) == 1 and "kWh" in calls[0].data["message"]

    freezer.tick(timedelta(days=1))  # Monday: nothing
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(calls) == 1


@pytest.mark.parametrize(("language", "title"), [("de", "deine Heizwoche"), ("en", "your heating week"), ("auto", "your heating week")])
async def test_weekly_report_language(hass: HomeAssistant, freezer, language, title):
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to("2026-01-18 17:58:00+00:00")  # Sunday
    calls = async_mock_service(hass, "notify", "handy")
    set_room(hass, BUERO, "heizung_buro")
    await setup_entry(hass, options={"report_notify": "notify.handy", "language": language})
    freezer.move_to("2026-01-18 18:00:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert title in calls[0].data["title"]


async def test_options_sizes_costs_report(hass: HomeAssistant):
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass)
    flow = hass.config_entries.options

    async def open_step(step):
        result = await flow.async_init(entry.entry_id)
        return await flow.async_configure(result["flow_id"], {"next_step_id": step})

    result = await open_step("sizes")
    assert result["step_id"] == "size"
    result = await flow.async_configure(result["flow_id"], {"width_cm": 100, "height_cm": 60, "radiator_type": "22"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.runtime_data.rooms[0].watts == 1800

    # choosing the rooms again keeps the size
    result = await open_step("rooms_select")
    result = await flow.async_configure(result["flow_id"], {"climates": [BUERO]})
    result = await flow.async_configure(
        result["flow_id"],
        {
            "name": "Büro",
            "open_entity": "number.heizung_buro_ventiloffnungswinkel",
            "close_entity": "number.heizung_buro_ventilschliesswinkel",
        },
    )
    await hass.async_block_till_done()
    assert entry.options["rooms"][0]["width_cm"] == 100

    result = await open_step("costs")
    await flow.async_configure(result["flow_id"], {"price_ct": 12.5})
    await hass.async_block_till_done()
    assert entry.runtime_data.price == 0.125
    result = await open_step("costs")
    await flow.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()
    assert "price_ct" not in entry.options and entry.runtime_data.price is None

    result = await open_step("notifications")
    assert result["step_id"] == "notifications"
    await flow.async_configure(result["flow_id"], {"report_notify": "notify.handy"})
    await hass.async_block_till_done()
    assert entry.options["report_day"] == "sun"
