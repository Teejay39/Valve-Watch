"""Meter reminder, photos of the meters and prices that change on a date."""

from datetime import date

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from custom_components.valve_watch.forecast import average, heating_share, price_on
from custom_components.valve_watch.photos import photo_extension

from .test_frontend import FakeUrls
from .test_integration import BUERO, eid, set_room, setup_entry

JPEG = b"\xff\xd8\xff\xe0" + b"meter" * 20


def test_price_changes_from_their_day_on():
    base = {"price_ct": 10, "fixed_per_year": 100}
    changes = [{"valid_from": "2027-01-01", "price_ct": 12}]
    assert price_on(base, changes, "price_ct", date(2026, 12, 31)) == 10
    assert price_on(base, changes, "price_ct", date(2027, 1, 1)) == 12
    assert price_on(base, changes, "fixed_per_year", date(2027, 1, 1)) == 100   # not changed
    assert price_on({}, changes, "price_ct", date(2026, 6, 1)) is None

    value = lambda day: price_on(base, changes, "price_ct", day)
    assert average(date(2026, 12, 30), date(2027, 1, 1), value, heating=False) == pytest.approx(11)
    assert average(date(2025, 12, 31), date(2026, 12, 31), value, heating=True) == pytest.approx(10)
    assert average(date(2026, 1, 1), date(2026, 2, 1), lambda day: None, heating=False) is None


async def test_costs_keep_the_old_price_for_old_days(hass: HomeAssistant, freezer):
    freezer.move_to("2027-01-02 12:00:00+00:00")
    set_room(hass, BUERO, "heizung_buro")
    options = {"price_ct": 10, "price_changes": [{"valid_from": "2027-01-02", "price_ct": 20}]}
    entry = await setup_entry(hass, options=options)
    coordinator = entry.runtime_data
    key = coordinator.rooms[0].key
    for day in ("2027-01-01", "2027-01-02"):
        coordinator.ledger.days[day] = {"rooms": {key: [3600.0, 2.0, 0.0]}, "temp_sum": 0.0, "temp_n": 0}  # 1 kWh
    month = coordinator.usage()["periods"]["month"]
    assert month["kwh"] == pytest.approx(2)
    assert month["cost"] == pytest.approx(0.10 + 0.20)
    assert month["rooms"][key]["cost"] == pytest.approx(0.30)
    assert coordinator.month_cost() == pytest.approx(0.30)
    assert coordinator.price == pytest.approx(0.20)


async def test_forecast_uses_the_prices_of_its_year(hass: HomeAssistant, freezer):
    freezer.move_to("2027-07-01 12:00:00+00:00")
    set_room(hass, BUERO, "heizung_buro")
    options = {
        "price_ct": 10, "fixed_per_year": 100, "advance_monthly": 100, "bill_date": "2026-12-31", "bill_heat": 1000,
        "price_changes": [{"valid_from": "2027-07-01", "price_ct": 20}],
    }
    entry = await setup_entry(hass, options=options)
    await hass.services.async_call(
        "number", "set_value", {"entity_id": eid(hass, "number", entry, "meter_reading"), "value": 4000}, blocking=True
    )
    year = 3000 / heating_share(date(2026, 12, 31), date(2027, 7, 1))
    first_half = heating_share(date(2026, 12, 31), date(2027, 6, 30))
    expected = year * (first_half * 0.10 + (1 - first_half) * 0.20) + 100
    assert entry.runtime_data.year_forecast()["parts"]["heat"]["cost"] == pytest.approx(expected)


async def test_options_flow_new_prices(hass: HomeAssistant):
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass, options={"price_ct": 10})

    async def submit(values):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "prices"})
        result = await hass.config_entries.options.async_configure(result["flow_id"], values)
        await hass.async_block_till_done()
        return result

    assert (await submit({"valid_from": "2027-01-01"}))["errors"] == {"base": "no_prices"}
    assert (await submit({"price_ct": 12}))["errors"] == {"base": "no_date"}
    assert (await submit({}))["type"] is FlowResultType.MENU and "price_changes" not in entry.options
    assert (await submit({"valid_from": "2027-01-01", "price_ct": 12}))["type"] is FlowResultType.MENU
    await submit({"valid_from": "2027-01-01", "price_ct": 13, "fixed_per_year": 0})
    assert entry.options["price_changes"] == [{"valid_from": "2027-01-01", "price_ct": 13, "fixed_per_year": 0}]
    assert entry.options["price_ct"] == 10 and entry.options["rooms"][0]["name"] == "Büro"
    await submit({"valid_from": "2027-01-01"})
    assert entry.options["price_changes"] == []


async def test_reminder_once_a_month_and_on_new_years_eve(hass: HomeAssistant, freezer):
    hass.config.language = "de"
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to("2026-11-30 12:00:00+00:00")
    sent = async_mock_service(hass, "notify", "phone")
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass, options={"reminder_notify": "notify.phone"})

    async def at(when: str) -> int:
        freezer.move_to(when)
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
        return len(sent)

    assert await at("2026-11-30 18:00:00+00:00") == 0
    assert await at("2026-12-01 18:00:00+00:00") == 1
    assert "monatlichen" in sent[0].data["message"] and "Wärmezähler" in sent[0].data["message"]

    freezer.move_to("2026-12-30 09:00:00+00:00")
    await hass.services.async_call(
        "number", "set_value", {"entity_id": eid(hass, "number", entry, "meter_reading"), "value": 4000.5}, blocking=True
    )
    # a reading of yesterday does not stand in for the one at the end of the year
    assert await at("2026-12-31 18:00:00+00:00") == 2
    assert "Jahresende" in sent[1].data["message"] and "zuletzt 4000,5 kWh" in sent[1].data["message"]

    await hass.services.async_call(
        "number", "set_value", {"entity_id": eid(hass, "number", entry, "meter_reading"), "value": 4001}, blocking=True
    )
    assert await at("2027-01-01 18:00:00+00:00") == 2   # just read, nothing to ask for


async def test_reminder_speaks_the_chosen_language(hass: HomeAssistant, freezer):
    hass.config.language = "de"
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to("2026-12-31 12:00:00+00:00")
    sent = async_mock_service(hass, "notify", "phone")
    set_room(hass, BUERO, "heizung_buro")
    await setup_entry(hass, options={"reminder_notify": "notify.phone", "language": "en"})
    freezer.move_to("2026-12-31 18:00:00+00:00")
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert sent[0].data["title"] == "Valve Watch: read your meters"


async def test_no_reminder_without_target(hass: HomeAssistant, freezer):
    freezer.move_to("2026-12-31 12:00:00+00:00")
    sent = async_mock_service(hass, "notify", "phone")
    set_room(hass, BUERO, "heizung_buro")
    await setup_entry(hass)
    freezer.move_to("2026-12-31 18:00:00+00:00")
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert not sent


def test_only_photos_are_accepted():
    assert photo_extension(JPEG) == "jpg"
    assert photo_extension(b"\x89PNG\r\n\x1a\n...") == "png"
    assert photo_extension(b"RIFF....WEBPVP8 ") == "webp"
    assert photo_extension(b"\x00\x00\x00\x18ftypheic") == "heic"
    assert photo_extension(b"<svg onload=alert(1)>") is None


async def test_photo_of_a_reading(hass: HomeAssistant, hass_client, hass_client_no_auth):
    hass.data.setdefault("frontend_extra_module_url", FakeUrls())
    assert await async_setup_component(hass, "http", {})
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass)
    await hass.services.async_call(
        "number", "set_value", {"entity_id": eid(hass, "number", entry, "meter_reading"), "value": 2000}, blocking=True
    )
    ts = entry.runtime_data.reading_log()[0]["ts"]
    client = await hass_client()
    query = {"meter": "heat", "ts": ts}

    assert (await client.post("/api/valve_watch/photos", params=query, data=b"hello")).status == 415
    assert (await client.post("/api/valve_watch/photos", params={"meter": "heat", "ts": "x"}, data=JPEG)).status == 404
    response = await client.post("/api/valve_watch/photos", params=query, data=JPEG)
    assert response.status == 200
    record = await response.json()
    name = record["file"]
    stored = entry.runtime_data.photo_dir / name
    assert stored.read_bytes() == JPEG and "www" not in stored.parts
    assert entry.runtime_data.reading_log()[0]["photos"] == [record]

    got = await client.get(f"/api/valve_watch/photos/{name}")
    assert got.status == 200 and await got.read() == JPEG and got.content_type == "image/jpeg"
    assert (await client.get("/api/valve_watch/photos/..%2Fsecrets.yaml")).status in (400, 404)

    # photos are private
    stranger = await hass_client_no_auth()
    assert (await stranger.get(f"/api/valve_watch/photos/{name}")).status == 401
    assert (await stranger.post("/api/valve_watch/photos", params=query, data=JPEG)).status == 401

    # kept over a restart, and a deleted reading keeps its photo
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await hass.services.async_call(
        "button", "press", {"entity_id": eid(hass, "button", entry, "delete_reading")}, blocking=True
    )
    row = entry.runtime_data.reading_log()[0]
    assert row["deleted"] and row["photos"] == [record]


async def test_rooms_stay_linked_to_the_overview_device(hass: HomeAssistant):
    set_room(hass, BUERO, "heizung_buro")
    entry = await setup_entry(hass)
    devices, entities = dr.async_get(hass), er.async_get(hass)

    def device(platform: str, key: str):
        return devices.async_get(entities.async_get(eid(hass, platform, entry, key)).device_id)

    hub = device("sensor", "heating_rooms")
    assert device("sensor", "heizung_buro_thermostat_valve").via_device_id == hub.id
