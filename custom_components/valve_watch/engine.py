"""Pure logic of Valve Watch.

No Home Assistant imports in here, so everything can be unit-tested with plain
datetimes.

The core idea: a Sonoff TRVZB has two valve positions.

* ``valve_opening_degree``  - how far the valve is open while the thermostat is
  *calling for heat* (``hvac_action == heating``).
* ``valve_closing_degree``  - how far the valve is *closed* while the thermostat
  is *idle* (100 = fully closed, 85 = still 15 % open).

If an own controller keeps the closing degree below 100, the radiator is warm
while the thermostat reports "idle". The real valve position is therefore

* ``opening``            while heating,
* ``100 - closing``      while idle,
* ``0``                  while the thermostat is switched off.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from .const import (
    DEFAULT_OPTIONS,
    OPT_BATTERY_LOW,
    OPT_MIN_PCT,
    OPT_NO_RISE_DELTA,
    OPT_NO_RISE_HOURS,
    OPT_STUCK_MINUTES,
    OPT_WINDOW_MINUTES,
    WARN_BATTERY,
    WARN_NO_RISE,
    WARN_OFFLINE,
    WARN_STUCK,
    WARN_WINDOW,
)

IDLE_ACTIONS = ("idle", "off")
# Longest gap that is still counted as heating time. After a restart or an
# outage nothing is guessed.
MAX_GAP = timedelta(minutes=15)
# A "heating run" survives short pauses.
RUN_BREAK = timedelta(minutes=15)
# "Target held": how far below and above the target still counts as fine.
COLD_MARGIN = 0.5
WARM_MARGIN = 1.0
# A raised target or an aired room gets this long to warm up before being cold counts.
WARM_UP = timedelta(hours=3)
AFTER_WINDOW = timedelta(hours=1)
# A room is too warm because of its radiator only if that heated up to the target this shortly before.
HEAT_AFTERGLOW = timedelta(hours=1)

WARNING_ORDER = (WARN_OFFLINE, WARN_WINDOW, WARN_STUCK, WARN_NO_RISE, WARN_BATTERY)


@dataclass
class Thresholds:
    """Limits used for heating detection and warnings."""

    min_pct: float = DEFAULT_OPTIONS[OPT_MIN_PCT]
    window_minutes: float = DEFAULT_OPTIONS[OPT_WINDOW_MINUTES]
    stuck_minutes: float = DEFAULT_OPTIONS[OPT_STUCK_MINUTES]
    no_rise_hours: float = DEFAULT_OPTIONS[OPT_NO_RISE_HOURS]
    no_rise_delta: float = DEFAULT_OPTIONS[OPT_NO_RISE_DELTA]
    battery_low: float = DEFAULT_OPTIONS[OPT_BATTERY_LOW]

    @classmethod
    def from_options(cls, options: dict[str, Any]) -> Thresholds:
        """Build thresholds from config entry options (missing keys = default)."""
        merged = {**DEFAULT_OPTIONS, **{k: v for k, v in options.items() if k in DEFAULT_OPTIONS}}
        return cls(
            min_pct=float(merged[OPT_MIN_PCT]),
            window_minutes=float(merged[OPT_WINDOW_MINUTES]),
            stuck_minutes=float(merged[OPT_STUCK_MINUTES]),
            no_rise_hours=float(merged[OPT_NO_RISE_HOURS]),
            no_rise_delta=float(merged[OPT_NO_RISE_DELTA]),
            battery_low=float(merged[OPT_BATTERY_LOW]),
        )


@dataclass
class Snapshot:
    """Raw values of one room at one point in time."""

    available: bool = True
    mode: str | None = None  # hvac mode: heat / off / auto
    action: str | None = None  # hvac_action: heating / idle / off
    setpoint: float | None = None
    current: float | None = None
    open_deg: float | None = None
    close_deg: float | None = None
    window_open: bool | None = None
    battery: float | None = None


@dataclass
class RoomResult:
    """Computed state of one room."""

    available: bool
    mode: str | None
    action: str | None
    setpoint: float | None
    current: float | None
    open_deg: float | None
    close_deg: float | None
    window_open: bool | None
    battery: float | None
    pct: float | None  # real valve opening in %
    source: str  # heating / idle / off / unknown
    thermostat_heating: bool | None
    heating: bool  # valve really open
    hidden: bool  # valve open although the thermostat says idle
    warnings: list[str] = field(default_factory=list)
    warning_since: dict[str, str] = field(default_factory=dict)
    heat_seconds: dict[str, float] = field(default_factory=dict)
    hidden_seconds: dict[str, float] = field(default_factory=dict)


def _clamp(value: float) -> float:
    return max(0.0, min(100.0, float(value)))


def effective_valve(
    mode: str | None,
    action: str | None,
    open_deg: float | None,
    close_deg: float | None,
) -> tuple[float | None, str]:
    """Return (real valve opening in %, source)."""
    if open_deg is None or close_deg is None:
        return None, "unknown"
    if mode == "off":
        return 0.0, "off"
    if action == "heating":
        return _clamp(open_deg), "heating"
    if action in IDLE_ACTIONS:
        return _clamp(100 - close_deg), "idle"
    # Unknown action: be pessimistic and assume the more open of both positions.
    return _clamp(max(open_deg, 100 - close_deg)), "unknown"


def _period_keys(now: datetime) -> dict[str, Any]:
    iso = now.isocalendar()
    return {
        "day": now.date().isoformat(),
        "week": f"{iso[0]}-W{iso[1]:02d}",
        "month": f"{now.year}-{now.month:02d}",
    }


class RoomTracker:
    """Keeps counters and warning timers of one room."""

    def __init__(self, thresholds: Thresholds) -> None:
        self.t = thresholds
        self.heat: dict[str, float] = {"day": 0.0, "week": 0.0, "month": 0.0}
        self.hidden: dict[str, float] = {"day": 0.0, "week": 0.0, "month": 0.0}
        self._keys: dict[str, str] | None = None
        self._last: datetime | None = None
        self._was_heating = False
        self._was_hidden = False
        self._was_pct = 0.0
        # booked by the last update: heating seconds, seconds x valve opening, hidden seconds
        self.step: tuple[float, float, float] = (0.0, 0.0, 0.0)
        self._since: dict[str, datetime] = {}
        # booked by the last update: judged seconds, seconds on target, largest miss below and above
        self.comfort_step: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
        self._verdict: tuple[float, float] | None = None  # degrees too cold, too warm; None = not judged
        self._setpoint: float | None = None
        self._grace_until: datetime | None = None
        self._heated_at: datetime | None = None
        self._overshoot = False
        self._run_start: datetime | None = None
        self._run_temp: float | None = None
        self._run_idle_since: datetime | None = None

    # ------------------------------------------------------------------ persistence
    def to_dict(self) -> dict[str, Any]:
        """Return what must survive a restart."""
        return {"keys": self._keys, "heat": self.heat, "hidden": self.hidden}

    def restore(self, data: dict[str, Any] | None, now: datetime) -> None:
        """Restore counters; drop periods that have ended in the meantime."""
        if not data:
            return
        keys = data.get("keys") or {}
        current = _period_keys(now)
        for period in ("day", "week", "month"):
            if keys.get(period) == current[period]:
                self.heat[period] = float(data.get("heat", {}).get(period, 0.0))
                self.hidden[period] = float(data.get("hidden", {}).get(period, 0.0))
        self._keys = current

    # ------------------------------------------------------------------ internals
    def _accumulate(self, now: datetime) -> None:
        self.step = (0.0, 0.0, 0.0)
        self.comfort_step = (0.0, 0.0, 0.0, 0.0)
        if self._last is not None and now > self._last:
            gap = now - self._last
            if gap <= MAX_GAP:
                seconds = gap.total_seconds()
                self.step = (
                    seconds if self._was_heating else 0.0,
                    seconds * self._was_pct / 100 if self._was_heating else 0.0,
                    seconds if self._was_hidden else 0.0,
                )
                if self._verdict is not None:
                    cold, warm = self._verdict
                    self.comfort_step = (seconds, 0.0 if cold or warm else seconds, cold, warm)
                if self._was_heating:
                    for period in self.heat:
                        self.heat[period] += seconds
                if self._was_hidden:
                    for period in self.hidden:
                        self.hidden[period] += seconds
        self._last = now

    def _rollover(self, now: datetime) -> None:
        current = _period_keys(now)
        if self._keys is None:
            self._keys = current
            return
        for period in ("day", "week", "month"):
            if self._keys.get(period) != current[period]:
                self.heat[period] = 0.0
                self.hidden[period] = 0.0
        self._keys = current

    def _timer(self, name: str, active: bool, now: datetime) -> timedelta:
        """Return how long ``name`` has been continuously active."""
        if not active:
            self._since.pop(name, None)
            return timedelta(0)
        since = self._since.setdefault(name, now)
        return now - since

    # ------------------------------------------------------------------ main entry
    def update(self, now: datetime, snap: Snapshot) -> RoomResult:
        """Feed a new snapshot, return the computed room state."""
        self._accumulate(now)
        self._rollover(now)

        pct, source = (None, "unknown")
        if snap.available:
            pct, source = effective_valve(snap.mode, snap.action, snap.open_deg, snap.close_deg)

        heating = pct is not None and pct >= self.t.min_pct
        thermostat_heating: bool | None
        if snap.action is None or not snap.available:
            thermostat_heating = None
        else:
            thermostat_heating = snap.action == "heating"
        hidden = bool(heating and snap.action in IDLE_ACTIONS)

        warnings: dict[str, datetime] = {}

        if not snap.available:
            warnings[WARN_OFFLINE] = self._since.setdefault(WARN_OFFLINE, now)
        else:
            self._since.pop(WARN_OFFLINE, None)

        # Window open while the valve is open.
        elapsed = self._timer(WARN_WINDOW, bool(snap.window_open) and heating, now)
        if elapsed >= timedelta(minutes=self.t.window_minutes) and WARN_WINDOW in self._since:
            warnings[WARN_WINDOW] = self._since[WARN_WINDOW]

        # Target reached but the valve is still open: the controller does not react.
        reached = (
            snap.mode == "heat"
            and snap.setpoint is not None
            and snap.current is not None
            and snap.current >= snap.setpoint
        )
        elapsed = self._timer(WARN_STUCK, reached and heating, now)
        if elapsed >= timedelta(minutes=self.t.stuck_minutes) and WARN_STUCK in self._since:
            warnings[WARN_STUCK] = self._since[WARN_STUCK]

        # Long heating run without a temperature rise.
        self._track_run(now, heating, snap)
        if self._run_start is not None and self._run_temp is not None:
            long_run = now - self._run_start >= timedelta(hours=self.t.no_rise_hours)
            if (
                long_run
                and snap.current is not None
                and snap.setpoint is not None
                and snap.current < snap.setpoint
                and snap.current - self._run_temp < self.t.no_rise_delta
            ):
                warnings[WARN_NO_RISE] = self._run_start

        # Battery.
        if snap.battery is not None and snap.battery <= self.t.battery_low:
            warnings[WARN_BATTERY] = self._since.setdefault(WARN_BATTERY, now)
        else:
            self._since.pop(WARN_BATTERY, None)

        self._verdict = self._judge(now, heating, snap)
        self._was_heating = heating
        self._was_hidden = hidden
        self._was_pct = pct or 0.0

        ordered = [code for code in WARNING_ORDER if code in warnings]
        return RoomResult(
            available=snap.available,
            mode=snap.mode,
            action=snap.action,
            setpoint=snap.setpoint,
            current=snap.current,
            open_deg=snap.open_deg,
            close_deg=snap.close_deg,
            window_open=snap.window_open,
            battery=snap.battery,
            pct=pct,
            source=source,
            thermostat_heating=thermostat_heating,
            heating=heating,
            hidden=hidden,
            warnings=ordered,
            warning_since={code: warnings[code].isoformat() for code in ordered},
            heat_seconds=dict(self.heat),
            hidden_seconds=dict(self.hidden),
        )

    def _judge(self, now: datetime, heating: bool, snap: Snapshot) -> tuple[float, float] | None:
        """How far the room misses its target, as far as the regulation is to blame.

        Not judged: thermostat off, window open, and a room still warming up after the target was
        raised or the window closed. A warm room counts only if its radiator heated it there.
        """
        if not snap.available or snap.mode not in ("heat", "auto") or snap.setpoint is None or snap.current is None:
            self._setpoint = self._heated_at = self._grace_until = None
            self._overshoot = False
            return None
        if self._setpoint is not None and snap.setpoint != self._setpoint:
            if snap.setpoint > self._setpoint:
                self._grace_until = now + WARM_UP
            self._heated_at = None
            self._overshoot = False
        self._setpoint = snap.setpoint
        if snap.window_open:
            self._grace_until = max(self._grace_until or now, now + AFTER_WINDOW)
            self._heated_at = None
            return None
        miss = round(snap.current - snap.setpoint, 2)
        if heating and miss <= 0:
            self._heated_at = now
        if miss <= WARM_MARGIN:
            self._overshoot = False
        elif self._heated_at is not None and now - self._heated_at <= HEAT_AFTERGLOW:
            self._overshoot = True
        if miss >= -COLD_MARGIN:
            self._grace_until = None
        elif self._grace_until is not None and now < self._grace_until:
            return None
        cold = -miss if miss < -COLD_MARGIN else 0.0
        return cold, miss if self._overshoot else 0.0

    def _track_run(self, now: datetime, heating: bool, snap: Snapshot) -> None:
        if heating:
            self._run_idle_since = None
            if self._run_start is None:
                self._run_start = now
                self._run_temp = snap.current
            elif self._run_temp is None and snap.current is not None:
                self._run_temp = snap.current
        elif self._run_start is not None:
            if self._run_idle_since is None:
                self._run_idle_since = now
            elif now - self._run_idle_since > RUN_BREAK:
                self._run_start = None
                self._run_temp = None
                self._run_idle_since = None
