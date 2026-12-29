"""The consumption ledger, without Home Assistant."""

from datetime import date, datetime, timedelta, timezone

import pytest

from custom_components.valve_watch.report import build_report
from custom_components.valve_watch.usage import (
    ROUGH_FACTOR,
    Ledger,
    ReadingTooLow,
    period_dates,
    radiator_watts,
)

# a Thursday
NOW = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)
ROOMS = ["a", "b"]


def book(ledger, days_ago, room="a", hours=2.0, opening=0.5, watts=1000, hidden=0.0):
    seconds = hours * 3600
    ledger.add(NOW - timedelta(days=days_ago), room, seconds, seconds * opening, hidden * 3600, watts)


def test_units_weigh_opening_power_and_time():
    ledger = Ledger()
    book(ledger, 0, "a", hours=2, opening=0.5, watts=1000)  # 1 unit
    book(ledger, 0, "b", hours=2, opening=0.5, watts=3000)  # 3 units
    totals = ledger.totals_for([NOW.date()], ROOMS)
    assert totals["rooms"]["a"]["kwh"] == pytest.approx(1 * ROUGH_FACTOR)
    assert totals["rooms"]["b"]["kwh"] == pytest.approx(3 * ROUGH_FACTOR)
    assert totals["heat_min"] == 240


def test_meter_readings_calibrate_past_and_present():
    ledger = Ledger()
    ledger.add_reading(NOW - timedelta(days=5), 1000)
    book(ledger, 4, "a", hours=10, opening=1)  # 10 units
    book(ledger, 4, "b", hours=30, opening=1)  # 30 units
    assert not ledger.calibrated
    ledger.add_reading(NOW - timedelta(days=3), 1100)  # 100 kWh for 40 units
    assert ledger.calibrated and ledger.current_factor == pytest.approx(2.5)
    totals = ledger.totals_for([(NOW - timedelta(days=4)).date()], ROOMS)
    assert totals["rooms"]["a"]["kwh"] == pytest.approx(25)
    assert totals["rooms"]["b"]["kwh"] == pytest.approx(75)
    # later days use the latest factor
    book(ledger, 0, "a", hours=1, opening=1)
    assert ledger.totals_for([NOW.date()], ROOMS)["kwh"] == pytest.approx(2.5)


def test_readings_close_together_are_joined():
    ledger = Ledger()
    ledger.add_reading(NOW - timedelta(days=3), 1000)
    book(ledger, 2, hours=0.5, opening=1)  # too little to say anything
    ledger.add_reading(NOW - timedelta(days=2), 1001)
    assert not ledger.calibrated
    book(ledger, 1, hours=9.5, opening=1)
    ledger.add_reading(NOW - timedelta(days=1), 1020)
    assert ledger.current_factor == pytest.approx(2.0)


def test_meter_cannot_run_backwards_and_typos_can_be_removed():
    ledger = Ledger()
    ledger.add_reading(NOW, 500)
    with pytest.raises(ReadingTooLow):
        ledger.add_reading(NOW, 499)
    ledger.add_reading(NOW, 9000)
    ledger.delete_last_reading(NOW)
    assert [r["kwh"] for r in ledger.readings] == [500]


def test_running_total_never_goes_down():
    ledger = Ledger()
    ledger.add_reading(NOW, 0)
    book(ledger, 0, hours=10, opening=1)
    before = ledger.energy_total
    ledger.add_reading(NOW, 1)  # far less than estimated
    assert ledger.energy_total == before


def test_periods():
    today = date(2026, 3, 31)  # Tuesday
    assert period_dates(today, "week") == [date(2026, 3, 30), today]
    assert period_dates(today, "week", previous=True) == [date(2026, 3, 23), date(2026, 3, 24)]
    assert len(period_dates(today, "month")) == 31
    assert period_dates(today, "month", previous=True)[-1] == date(2026, 2, 28)


def test_comparison_uses_finished_days_and_weather():
    ledger = Ledger()
    for ago in range(1, 11):  # Monday to yesterday (3 days) and last week
        book(ledger, ago, hours=4 if ago <= 3 else 2, opening=1)
        ledger.add_temperature(NOW - timedelta(days=ago), 0 if ago <= 3 else 10)
    book(ledger, 0, hours=1, opening=1)
    week = ledger.period(NOW.date(), "week", ROOMS)
    assert week["kwh"] == pytest.approx(13 * ROUGH_FACTOR)  # today counts in the total
    assert week["change"] == 100  # but not in the comparison
    assert week["change_weather"] == 0  # twice as cold, twice as much


def test_no_comparison_with_missing_days():
    ledger = Ledger()
    book(ledger, 0)
    book(ledger, 1)
    week = ledger.period(NOW.date(), "week", ROOMS)
    assert week["change"] is None and week["previous_kwh"] is None
    assert ledger.period(NOW.date(), "day", ROOMS)["previous_kwh"] == pytest.approx(0.5)


def test_tips():
    ledger = Ledger()
    book(ledger, 0, "a", hours=3, hidden=2)
    book(ledger, 0, "b", hours=0.5)
    codes = {(t["code"], t["room"]) for t in ledger.tips(NOW.date(), ROOMS)}
    assert codes == {("top", "a")}  # heating while idle can be wanted, no hint for it


def test_radiator_watts():
    assert radiator_watts(100, 60, "22") == 1800
    assert radiator_watts(100, 60, "22", power_w=750) == 750
    assert radiator_watts(100, None, "22") is None


def test_old_days_are_dropped():
    ledger = Ledger()
    book(ledger, 900)
    book(ledger, 0)
    assert list(ledger.days) == [NOW.date().isoformat()]


@pytest.mark.parametrize(("language", "word"), [("de", "Büro 100 %"), ("en", "Büro 100 %")])
def test_report(language, word):
    ledger = Ledger()
    book(ledger, 0, hours=2, opening=1, hidden=2)
    usage = {
        "periods": {"week": {**ledger.period(NOW.date(), "week", ["a"]), "cost": 0.12}},
        "calibrated": False,
        "rooms": [{"key": "a", "name": "Büro"}],
        "tips": ledger.tips(NOW.date(), ["a"]),
    }
    title, message = build_report(usage, language)
    assert title in ("Deine Heizwoche", "Your heating week")
    assert word in message and "kWh" not in message.split("\n\n")[0]


def test_comfort_needs_enough_time_and_keeps_the_largest_miss():
    ledger = Ledger()
    ledger.add_comfort(NOW, "a", 3600, 3600, 0, 0)
    assert ledger.comfort(NOW.date(), ["a"]) == {}
    ledger.add_comfort(NOW - timedelta(days=1), "a", 6 * 3600, 3 * 3600, 2.14, 0)
    ledger.add_comfort(NOW - timedelta(days=8), "a", 6 * 3600, 0, 5.0, 0)  # too old
    assert ledger.comfort(NOW.date(), ["a", "b"]) == {"a": {"held": 57, "cold": 2.1, "warm": 0}}
