"""Texts of the notifications in all languages, and a failure in one of them never stops the others."""

from datetime import date, timedelta
import json
from pathlib import Path
import re
from string import Formatter

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed, async_mock_service

from custom_components import valve_watch
from custom_components.valve_watch.const import CARD_DESIGNS, DOMAIN, LANGUAGES, WEEKDAYS
from custom_components.valve_watch.config_flow import RADIATOR_TYPES
from custom_components.valve_watch.report import REMINDER, TEXT, build_reminder, build_report, forecast_due, short_names

from .test_integration import BUERO, set_room, setup_entry

COMPONENT = Path(__file__).parent.parent / "custom_components" / DOMAIN


@pytest.mark.parametrize("texts", [TEXT, REMINDER])
def test_same_texts_in_all_languages(texts):
    """Same keys and placeholders, otherwise a notification fails in one language only."""

    def fields(text):
        return {name for _, name, _, _ in Formatter().parse(text) if name}

    assert {k: fields(v) for k, v in texts["de"].items()} == {k: fields(v) for k, v in texts["en"].items()}


@pytest.mark.parametrize("lang", ["de", "en"])
def test_every_option_has_a_text(lang):
    selector = json.loads((COMPONENT / "translations" / f"{lang}.json").read_text(encoding="utf-8"))["selector"]
    options = {"language": LANGUAGES, "card_design": CARD_DESIGNS, "radiator_type": RADIATOR_TYPES, "report_day": WEEKDAYS}
    assert set(selector) == set(options)
    for key, values in options.items():
        assert set(selector[key]["options"]) == set(values) and all(selector[key]["options"].values())


def usage(change=None, weather=None, cost=None, tips=(), balance=None, calibrated=True):
    week = {"kwh": 42.5, "cost": cost, "change": change, "change_weather": weather, "rooms": {"a": {"kwh": 30.0}, "b": {"kwh": 0.0}}}
    return {
        "periods": {"week": week},
        "calibrated": calibrated,
        "rooms": [{"key": "a", "name": "Büro"}, {"key": "b", "name": "Flur"}],
        "tips": list(tips),
        "year": None if balance is None else {"year": 2026, "balance": balance},
    }


TIPS = [{"code": "top", "room": "a", "percent": 70}, {"code": "more", "percent": 20}]


def test_all_hints_are_covered():
    source = (COMPONENT / "usage.py").read_text(encoding="utf-8")
    assert set(re.findall(r'"code": "(\w+)"', source)) == {tip["code"] for tip in TIPS}


@pytest.mark.parametrize("lang", ["de", "en"])
def test_every_kind_of_report_can_be_built(lang):
    cases = [
        usage(),
        usage(calibrated=False),
        usage(change=12, weather=-3, cost=4.2, tips=TIPS, balance=120.0),
        usage(change=-12, balance=-80.0),
        usage(change=0),
    ]
    for case in cases:
        for rich in (False, True):
            title, message = build_report(case, lang, rich)
            assert title and ("42" in title if case["calibrated"] else "Büro 71 %" in message)
            assert not re.search(r"[{}]|None", title + message), message
            assert ("<b>" in message) == rich and ("\n" in message) != rich


def test_report_is_short_and_repeats_nothing():
    case = usage(cost=0.62, balance=120.0)
    case["rooms"] = [{"key": "a", "name": "Heizung Küche"}, {"key": "b", "name": "Heizung <Flur>"}]
    case["periods"]["week"]["rooms"]["b"]["kwh"] = 12.5
    title, message = build_report(case, "de", rich=True)
    assert title == "Heizwoche: 42,5 kWh · ca. 0,62 €"
    assert "&lt;Flur&gt;" in message
    assert "Heizung " not in message and "Küche" in message and message.count("<br><br>") == 1


@pytest.mark.parametrize("lang", ["de", "en"])
def test_target_held_names_only_the_weak_rooms(lang):
    case = usage()
    case["comfort"] = {"a": {"held": 82, "cold": 2.1, "warm": 0.0}, "b": {"held": 100, "cold": 0.0, "warm": 0.0}}
    message = build_report(case, lang)[1]
    assert "82 %  Büro" in message and "Flur" not in message and ("2,1" if lang == "de" else "2.1") in message
    assert TEXT[lang]["others"].format(p=90) in message
    case["comfort"]["a"]["held"] = 95
    assert TEXT[lang]["all"].format(p=90) in build_report(case, lang)[1]


def test_forecast_only_every_fourth_week():
    sundays = [date(2027, 1, 3) + timedelta(weeks=i) for i in range(52)]
    due = [day for day in sundays if forecast_due(day)]
    assert due[:3] == [date(2027, 1, 24), date(2027, 2, 21), date(2027, 3, 21)]
    assert len(due) == 13
    case = usage(balance=120.0)
    assert "2026" in build_report(case, "de")[1]
    assert "2026" not in build_report(case, "de", forecast=False)[1]


def test_names_stay_when_shortening_would_mix_them_up():
    assert short_names([{"key": "a", "name": "Heizung Bad"}, {"key": "b", "name": "Thermostat Bad"}]) == {"a": "Heizung Bad", "b": "Thermostat Bad"}


@pytest.mark.parametrize(("os_name", "rich"), [("Android", True), ("iOS", False)])
async def test_html_only_for_the_android_app(hass: HomeAssistant, freezer, os_name, rich):
    MockConfigEntry(domain="mobile_app", data={"device_name": "Pixel von Till", "os_name": os_name}).add_to_hass(hass)
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to("2026-02-01 17:58:00+00:00")
    sent = async_mock_service(hass, "notify", "mobile_app_pixel_von_till")
    set_room(hass, BUERO, "heizung_buro")
    await setup_entry(hass, options={"report_notify": "notify.mobile_app_pixel_von_till"})
    freezer.move_to("2026-02-01 18:00:00+00:00")
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert ("data" in sent[0].data) == rich
    assert ("<small>" in sent[0].data["message"]) == rich


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("year_end", [True, False])
def test_every_kind_of_reminder_can_be_built(lang, year_end):
    title, message = build_reminder([("heat", 4000.5), ("warm", 12.0), ("cold", None)], year_end, lang)
    assert title and len(message.splitlines()) == 5
    assert not re.search(r"[{}]|None", title + message)


@pytest.mark.parametrize("broken", ["build_report", "build_reminder"])
async def test_one_broken_notification_does_not_stop_the_other(hass: HomeAssistant, freezer, monkeypatch, caplog, broken):
    def fail(*args):
        raise KeyError("broken")

    monkeypatch.setattr(valve_watch, broken, fail)
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to("2026-02-01 17:58:00+00:00")  # a Sunday and the first of the month: both are due
    sent = async_mock_service(hass, "notify", "phone")
    set_room(hass, BUERO, "heizung_buro")
    await setup_entry(hass, options={"report_notify": "notify.phone", "reminder_notify": "notify.phone"})
    freezer.move_to("2026-02-01 18:00:00+00:00")
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    expected = "read your meters" if broken == "build_report" else "Your heating week"
    assert [expected in call.data["title"] for call in sent] == [True]
    assert "could not be sent" in caplog.text
    caplog.clear()  # the one logged error belongs to this test
