"""Tests for the pure logic."""

from datetime import datetime, timedelta

import pytest

from custom_components.valve_watch.engine import (
    RoomTracker,
    Snapshot,
    Thresholds,
    effective_valve,
)

T0 = datetime(2026, 12, 17, 10, 0, 0)


def snap(**kw):
    base = dict(
        available=True, mode="heat", action="idle", setpoint=21.0, current=19.5,
        open_deg=30, close_deg=85,
    )
    base.update(kw)
    return Snapshot(**base)


# ---------------------------------------------------------------- effective valve
@pytest.mark.parametrize(
    ("mode", "action", "open_deg", "close_deg", "expected"),
    [
        ("heat", "heating", 40, 85, (40.0, "heating")),
        ("heat", "idle", 40, 85, (15.0, "idle")),          # the case this integration exists for
        ("heat", "idle", 0, 100, (0.0, "idle")),
        ("heat", "off", 40, 90, (10.0, "idle")),
        ("off", "off", 40, 85, (0.0, "off")),
        ("heat", None, 40, 85, (40.0, "unknown")),         # unknown action: the more open value
        ("heat", "heating", None, 85, (None, "unknown")),
        ("heat", "idle", 40, None, (None, "unknown")),
        ("heat", "heating", 150, 85, (100.0, "heating")),  # clamped
        ("heat", "idle", 40, -20, (100.0, "idle")),
    ],
)
def test_effective_valve(mode, action, open_deg, close_deg, expected):
    assert effective_valve(mode, action, open_deg, close_deg) == expected


# ---------------------------------------------------------------- result flags
def test_hidden_heating_flag():
    tracker = RoomTracker(Thresholds())
    result = tracker.update(T0, snap(action="idle", close_deg=85))
    assert result.heating and result.hidden
    assert result.thermostat_heating is False
    assert result.pct == 15


def test_normal_heating_is_not_hidden():
    result = RoomTracker(Thresholds()).update(T0, snap(action="heating", open_deg=40))
    assert result.heating and not result.hidden
    assert result.thermostat_heating is True


def test_closed_valve_is_not_heating():
    result = RoomTracker(Thresholds()).update(T0, snap(open_deg=0, close_deg=100, current=21.5))
    assert not result.heating and not result.hidden and result.pct == 0


def test_min_pct_threshold():
    tracker = RoomTracker(Thresholds(min_pct=20))
    assert not tracker.update(T0, snap(action="idle", close_deg=85)).heating  # 15 % < 20 %


def test_offline_room():
    result = RoomTracker(Thresholds()).update(T0, Snapshot(available=False))
    assert not result.heating and result.pct is None
    assert result.warnings == ["offline"]


# ---------------------------------------------------------------- counters
def test_counts_heating_and_hidden_time():
    tracker = RoomTracker(Thresholds())
    tracker.update(T0, snap(action="idle"))                      # hidden heating starts
    tracker.update(T0 + timedelta(minutes=10), snap(action="heating", open_deg=40))
    result = tracker.update(T0 + timedelta(minutes=14), snap(open_deg=0, close_deg=100))
    assert result.heat_seconds["day"] == 14 * 60
    assert result.hidden_seconds["day"] == 10 * 60                # only the first 10 min were hidden


def test_nothing_counted_while_closed():
    tracker = RoomTracker(Thresholds())
    tracker.update(T0, snap(open_deg=0, close_deg=100))
    result = tracker.update(T0 + timedelta(minutes=5), snap(open_deg=0, close_deg=100))
    assert result.heat_seconds["day"] == 0


def test_long_gap_is_not_counted():
    tracker = RoomTracker(Thresholds())
    tracker.update(T0, snap())
    result = tracker.update(T0 + timedelta(hours=3), snap())      # e.g. HA was down
    assert result.heat_seconds["day"] == 0


def test_period_rollover():
    tracker = RoomTracker(Thresholds())
    friday = datetime(2026, 12, 18, 23, 58)
    tracker.update(friday, snap())
    tracker.update(friday + timedelta(minutes=1), snap())
    # next day (Saturday): day resets, week and month continue
    r = tracker.update(datetime(2026, 12, 19, 0, 1), snap())
    assert r.heat_seconds["day"] == 0
    assert r.heat_seconds["week"] == 180          # 1 min before + 2 min over midnight
    # Monday: week resets, month stays
    mon = datetime(2026, 12, 21, 0, 5)
    tracker.update(mon - timedelta(minutes=1), snap())
    r = tracker.update(mon, snap())
    assert r.heat_seconds["week"] == 60
    assert r.heat_seconds["month"] == 240
    # January: month resets
    jan = datetime(2027, 1, 1, 0, 5)
    tracker.update(jan - timedelta(minutes=1), snap())
    r = tracker.update(jan, snap())
    assert r.heat_seconds["month"] == 60


def test_persistence_roundtrip_same_day():
    tracker = RoomTracker(Thresholds())
    tracker.update(T0, snap())
    tracker.update(T0 + timedelta(minutes=5), snap())
    saved = tracker.to_dict()

    fresh = RoomTracker(Thresholds())
    fresh.restore(saved, T0 + timedelta(hours=1))
    assert fresh.heat["day"] == 300 and fresh.hidden["day"] == 300


def test_restore_drops_old_periods():
    tracker = RoomTracker(Thresholds())
    tracker.update(T0, snap())
    tracker.update(T0 + timedelta(minutes=5), snap())
    saved = tracker.to_dict()

    fresh = RoomTracker(Thresholds())
    fresh.restore(saved, T0 + timedelta(days=1))                  # Friday -> Saturday
    assert fresh.heat["day"] == 0
    assert fresh.heat["week"] == 300 and fresh.heat["month"] == 300


# ---------------------------------------------------------------- warnings
def test_window_warning_after_delay():
    tracker = RoomTracker(Thresholds(window_minutes=5))
    tracker.update(T0, snap(action="heating", window_open=True))
    assert "window_open" not in tracker.update(T0 + timedelta(minutes=4), snap(action="heating", window_open=True)).warnings
    r = tracker.update(T0 + timedelta(minutes=5), snap(action="heating", window_open=True))
    assert "window_open" in r.warnings
    r = tracker.update(T0 + timedelta(minutes=6), snap(action="heating", window_open=False))
    assert "window_open" not in r.warnings


def test_window_open_with_closed_valve_is_fine():
    tracker = RoomTracker(Thresholds(window_minutes=1))
    tracker.update(T0, snap(open_deg=0, close_deg=100, window_open=True))
    r = tracker.update(T0 + timedelta(minutes=30), snap(open_deg=0, close_deg=100, window_open=True))
    assert r.warnings == []


def test_controller_stuck_warning():
    tracker = RoomTracker(Thresholds(stuck_minutes=20))
    kw = dict(action="idle", close_deg=85, current=21.2, setpoint=21.0)   # target reached, valve still 15 %
    tracker.update(T0, snap(**kw))
    assert "controller_stuck" not in tracker.update(T0 + timedelta(minutes=19), snap(**kw)).warnings
    assert "controller_stuck" in tracker.update(T0 + timedelta(minutes=21), snap(**kw)).warnings


def test_no_rise_warning():
    tracker = RoomTracker(Thresholds(no_rise_hours=3, no_rise_delta=0.3))
    t = T0
    for _ in range(0, 4 * 60, 5):
        r = tracker.update(t, snap(action="heating", open_deg=50, current=19.0))
        t += timedelta(minutes=5)
    assert "no_rise" in r.warnings


def test_no_rise_not_triggered_when_temperature_rises():
    tracker = RoomTracker(Thresholds(no_rise_hours=3, no_rise_delta=0.3))
    t, temp = T0, 18.0
    for _ in range(0, 4 * 60, 5):
        r = tracker.update(t, snap(action="heating", open_deg=50, current=temp))
        t += timedelta(minutes=5)
        temp = min(temp + 0.05, 20.5)
    assert "no_rise" not in r.warnings


def test_no_rise_run_survives_short_pause_but_not_long_one():
    tracker = RoomTracker(Thresholds(no_rise_hours=1))
    tracker.update(T0, snap(action="heating", open_deg=50, current=19.0))
    tracker.update(T0 + timedelta(minutes=10), snap(open_deg=0, close_deg=100, current=19.0))   # short pause
    r = tracker.update(T0 + timedelta(minutes=65), snap(action="heating", open_deg=50, current=19.0))
    assert "no_rise" in r.warnings
    # long pause resets the run
    tracker.update(T0 + timedelta(minutes=70), snap(open_deg=0, close_deg=100, current=19.0))
    tracker.update(T0 + timedelta(minutes=100), snap(open_deg=0, close_deg=100, current=19.0))
    r = tracker.update(T0 + timedelta(minutes=101), snap(action="heating", open_deg=50, current=19.0))
    assert "no_rise" not in r.warnings


def test_battery_warning():
    tracker = RoomTracker(Thresholds(battery_low=20))
    assert tracker.update(T0, snap(battery=55)).warnings == []
    assert "battery_low" in tracker.update(T0 + timedelta(minutes=1), snap(battery=15)).warnings


def test_thresholds_from_options_ignores_unknown_keys():
    t = Thresholds.from_options({"min_pct": 5, "rooms": [], "foo": 1})
    assert t.min_pct == 5 and t.window_minutes == 5


# ---------------------------------------------------------------- the user's own P controller
def p_controller(soll, ist, band=2, min_flow=15, max_flow=50):
    """Same maths as the 'Heizung P-Regler' automation."""
    e = soll - ist
    opening = 0 if e <= 0 else round(min_flow + (max_flow - min_flow) * min(e / band, 1))
    closing = 100 if e <= 0 else 100 - min_flow
    return opening, closing


@pytest.mark.parametrize(
    ("ist", "action", "expected_pct", "hidden"),
    [
        (19.0, "heating", 50, False),    # e = 2.0 -> full max_flow while the thermostat heats
        (20.0, "heating", 32, False),    # e = 1.0
        (20.0, "idle", 15, True),        # thermostat satisfied, but the controller keeps 15 % open
        (20.9, "idle", 15, True),
        (21.0, "idle", 0, False),        # target reached -> fully closed
        (22.0, "idle", 0, False),
    ],
)
def test_users_p_controller(ist, action, expected_pct, hidden):
    opening, closing = p_controller(21.0, ist)
    result = RoomTracker(Thresholds()).update(T0, snap(action=action, current=ist, setpoint=21.0, open_deg=opening, close_deg=closing))
    assert result.pct == expected_pct
    assert result.hidden is hidden


# ---------------------------------------------------------------- target held
def run(tracker, start, minutes, **kw):
    """Feed the same values minute by minute; return (judged, held) seconds booked for them."""
    judged = held = 0.0
    for i in range(minutes + 1):
        tracker.update(start + timedelta(minutes=i), snap(**kw))
        if i:
            judged += tracker.comfort_step[0]
            held += tracker.comfort_step[1]
    return judged, held


CLOSED = dict(action="idle", close_deg=100)


def test_warm_room_with_closed_valve_is_fine():
    judged, held = run(RoomTracker(Thresholds()), T0, 60, setpoint=18.0, current=21.1, **CLOSED)
    assert judged == held == 3600


def test_lowered_target_leaves_no_blame():
    tracker = RoomTracker(Thresholds())
    run(tracker, T0, 30, setpoint=21.0, current=20.8, action="heating")
    # the controller needs a few minutes to close, the room stays warm for long
    run(tracker, T0 + timedelta(minutes=31), 5, setpoint=18.0, current=20.9, action="heating")
    judged, held = run(tracker, T0 + timedelta(minutes=37), 60, setpoint=18.0, current=20.9, **CLOSED)
    assert judged == held > 0


def test_overshoot_from_the_radiator_counts():
    tracker = RoomTracker(Thresholds())
    run(tracker, T0, 30, setpoint=21.0, current=20.8, action="heating")
    judged, held = run(tracker, T0 + timedelta(minutes=31), 120, setpoint=21.0, current=22.5, **CLOSED)
    assert judged > 0 and held < 120  # also long after the valve closed
    assert tracker.comfort_step[3] == 1.5


def test_warming_up_after_a_raised_target_is_not_cold():
    tracker = RoomTracker(Thresholds())
    run(tracker, T0, 10, setpoint=18.0, current=18.0, **CLOSED)
    judged, _ = run(tracker, T0 + timedelta(minutes=11), 120, setpoint=21.0, current=19.0, action="heating")
    assert judged <= 60  # at most the minute before the change
    judged, held = run(tracker, T0 + timedelta(minutes=200), 10, setpoint=21.0, current=19.0, action="heating")
    assert judged > 0 and held == 0  # still cold after three hours


def test_open_window_is_not_cold():
    tracker = RoomTracker(Thresholds())
    run(tracker, T0, 10, current=21.0, **CLOSED)
    judged, _ = run(tracker, T0 + timedelta(minutes=11), 30, current=17.0, window_open=True, **CLOSED)
    assert judged <= 60
    judged, _ = run(tracker, T0 + timedelta(minutes=42), 40, current=19.0, window_open=False, action="heating")
    assert judged == 0  # warming up again


def test_cold_room_counts_and_off_does_not():
    assert run(RoomTracker(Thresholds()), T0, 30, current=19.0, **CLOSED) == (1800, 0)
    assert run(RoomTracker(Thresholds()), T0, 30, current=19.0, mode="off", **CLOSED) == (0, 0)
