"""Water meters and the yearly forecast, without Home Assistant."""

from datetime import date, datetime, timezone

import pytest

from custom_components.valve_watch import forecast
from custom_components.valve_watch.usage import Ledger, ReadingTooLow

NOW = datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc)


def test_degree_days_make_a_whole_year():
    assert sum(forecast.DEGREE_PER_MILLE) == pytest.approx(1000)
    assert forecast.heating_share(date(2025, 12, 31), date(2026, 12, 31)) == pytest.approx(1)
    assert forecast.heating_share(date(2025, 12, 31), date(2026, 1, 31)) == pytest.approx(0.17)


def test_heating_is_scaled_by_the_season_not_by_days():
    measured = forecast.span([(date(2025, 12, 31), 1000.0), (date(2026, 3, 31), 3700.0)])
    # January to March carry 45 % of a heating year
    assert forecast.per_year(measured, heating=True) == pytest.approx(6000)


def test_summer_alone_says_nothing_about_heating():
    measured = forecast.span([(date(2026, 6, 1), 1000.0), (date(2026, 8, 31), 1010.0)])
    assert forecast.per_year(measured, heating=True) is None
    assert forecast.per_year(measured, heating=False) == pytest.approx(10 * 365 / 91)


def test_bill_reading_counts_as_first_reading():
    readings = [{"ts": "2026-07-01T10:00:00+00:00", "m3": 60.0}, {"ts": "2026-07-01T18:00:00+00:00", "m3": 60.5}]
    values = forecast.points(readings, "m3", date(2025, 12, 31), 50)
    assert values == [(date(2025, 12, 31), 50.0), (date(2026, 7, 1), 60.5)]
    assert forecast.span(values)["amount"] == pytest.approx(10.5)


def test_old_readings_drop_out_and_a_lower_meter_gives_nothing():
    values = [(date(2024, 1, 1), 1.0), (date(2025, 12, 31), 50.0), (date(2026, 7, 1), 60.0)]
    assert forecast.span(values)["from"] == date(2025, 12, 31)
    assert forecast.span([(date(2026, 1, 1), 50.0), (date(2026, 7, 1), 5.0)]) is None
    assert forecast.span([(date(2026, 1, 1), 50.0)]) is None


def test_advances_with_a_change_during_the_year():
    assert forecast.advances(2026, 200, 340, date(2026, 11, 1)) == 2000 + 680
    assert forecast.advances(2026, 200, 340, date(2027, 1, 1)) == 2400
    assert forecast.advances(2027, 200, 340, date(2026, 11, 1)) == 4080
    assert forecast.advances(2026, 200, None, None) == 2400


def test_year_forecast():
    part = {"cost": 1000.0, "from": date(2026, 1, 1), "to": date(2026, 6, 30)}
    result = forecast.year_forecast(2026, {"heat": part}, 1800, 200)
    assert result["total"] == 2800 and result["balance"] == 400
    assert result["monthly_needed"] == pytest.approx(2800 / 12)
    # without the heating there is no total, it would look far too good
    open_ = forecast.year_forecast(2026, {"heat": None}, 1800, 200)
    assert open_["total"] is None and open_["balance"] is None and open_["missing"] == ["heat"]


def test_water_readings_are_kept_and_cannot_run_backwards():
    ledger = Ledger()
    ledger.add_water_reading(NOW, "warm", 10)
    with pytest.raises(ReadingTooLow):
        ledger.add_water_reading(NOW, "warm", 9)
    ledger.add_water_reading(NOW, "cold", 5)
    other = Ledger()
    other.restore(ledger.to_dict())
    assert [r["m3"] for r in other.water["warm"]] == [10] and [r["m3"] for r in other.water["cold"]] == [5]
    other.delete_last_water_reading(NOW, "cold")
    assert other.water["cold"] == []


def test_log_keeps_every_reading_also_deleted_ones():
    ledger = Ledger()
    ledger.add_reading(NOW, 100)
    ledger.add_water_reading(NOW, "warm", 5, "sensor")
    ledger.delete_last_reading(NOW)
    assert [(e["meter"], e["value"], e["source"], "deleted" in e) for e in ledger.log] == [
        ("heat", 100, "manual", True),
        ("warm", 5, "sensor", False),
    ]
    # readings saved by 0.3.x move into the log
    old = Ledger()
    old.restore({"readings": [{"ts": NOW.isoformat(), "kwh": 7, "units": {}}]})
    assert old.log == [{"ts": NOW.isoformat(), "meter": "heat", "value": 7, "source": None}]


def test_doubt_about_a_typed_reading():
    last = (date(2026, 12, 23), 232.679)
    today = date(2027, 1, 1)
    assert forecast.doubt("cold", 233.984, last, today) is None
    assert forecast.doubt("cold", 233984, last, today)["suggestion"] == 233.984
    assert forecast.doubt("cold", 900, last, today)["suggestion"] is None
    assert forecast.doubt("cold", 233984, None, today) is None
    heat = (date(2026, 12, 23), 33115.0)
    assert forecast.doubt("heat", 33420, heat, today) is None
    assert forecast.doubt("heat", 334205, heat, today)["suggestion"] == 33420.5
