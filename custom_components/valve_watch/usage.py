"""Consumption ledger of Valve Watch.

No Home Assistant imports in here, like engine.py.

A *heat unit* is one kWh that a radiator would give off at its nominal power: valve opening x
radiator power x time. Units say how the heating splits between rooms and days. What a unit is worth
in real kWh comes from two readings of the heat meter; until then a rough factor is used.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

# Nominal power at 75/65/20 °C per metre of a 60 cm high panel radiator. Rough, but only the
# proportion between the rooms matters once the meter readings are there.
RADIATOR_TYPES = {"11": 1000, "21": 1400, "22": 1800, "33": 2600}
DEFAULT_WATTS = 1000.0
# Real kWh per unit before the first calibration (radiators usually run far below nominal power).
ROUGH_FACTOR = 0.5
MIN_UNITS = 1.0  # fewer units between two readings say nothing about the factor
HISTORY_DAYS = 800
MAX_READINGS = 500
MAX_LOG = 10000  # entries of the reading log, years even with three daily meter sensors
# Degree days (VDI 3807): only days below the heating limit count.
ROOM_TEMPERATURE = 20.0
HEATING_LIMIT = 15.0
CHART_DAYS = 14
MIN_COMFORT_S = 6 * 3600  # less than this says nothing about how well a room is regulated

PERIODS = ("day", "week", "month")


class ReadingTooLow(ValueError):
    """A meter cannot run backwards."""


def radiator_watts(
    width_cm: float | None = None,
    height_cm: float | None = None,
    radiator_type: str | None = None,
    power_w: float | None = None,
) -> float | None:
    """Nominal power of a radiator, from the data sheet value or from its size."""
    if power_w:
        return float(power_w)
    if width_cm and height_cm and radiator_type in RADIATOR_TYPES:
        return round(RADIATOR_TYPES[radiator_type] * (width_cm / 100) * (height_cm / 60) ** 0.8)
    return None


def period_dates(today: date, period: str, previous: bool = False) -> list[date]:
    """Days of the running day/week/month, or the same stretch of the one before."""
    if period == "day":
        start, length = today, 1
    elif period == "week":
        start, length = today - timedelta(days=today.weekday()), today.weekday() + 1
    else:
        start, length = today.replace(day=1), today.day
    if previous:
        if period == "day":
            start -= timedelta(days=1)
        elif period == "week":
            start -= timedelta(days=7)
        else:
            last = start - timedelta(days=1)
            start = last.replace(day=1)
            length = min(length, last.day)
    return [start + timedelta(days=i) for i in range(length)]


def _change(now: float, before: float) -> int | None:
    return None if before <= 0 else round((now / before - 1) * 100)


class Ledger:
    """Per day and room: heating time, heat units, hidden heating time. Plus meter readings."""

    def __init__(self) -> None:
        self.days: dict[str, dict[str, Any]] = {}
        self.totals: dict[str, float] = {}  # heat units per room since the start
        self.readings: list[dict[str, Any]] = []
        self.energy_total = 0.0  # running kWh estimate, never goes down (energy dashboard)
        self.water: dict[str, list[dict[str, Any]]] = {"warm": [], "cold": []}  # readings in m³
        self.log: list[dict[str, Any]] = []  # every reading ever entered, deleted ones stay marked

    # ------------------------------------------------------------------ persistence
    def to_dict(self) -> dict[str, Any]:
        return {"days": self.days, "totals": self.totals, "readings": self.readings, "energy_total": self.energy_total, "water": self.water, "log": self.log}

    def restore(self, data: dict[str, Any] | None) -> None:
        if not data:
            return
        self.days = dict(data.get("days") or {})
        self.totals = dict(data.get("totals") or {})
        self.readings = list(data.get("readings") or [])
        self.energy_total = float(data.get("energy_total") or 0.0)
        for meter, readings in (data.get("water") or {}).items():
            self.water[meter] = list(readings)
        if "log" in data:
            self.log = list(data["log"])
        else:  # readings from before the log existed, typed or from a sensor
            self.log = [{"ts": r["ts"], "meter": "heat", "value": r["kwh"], "source": None} for r in self.readings]

    # ------------------------------------------------------------------ log
    def _record(self, now: datetime, meter: str, value: float, source: str) -> None:
        self.log.append({"ts": now.isoformat(), "meter": meter, "value": float(value), "source": source})
        del self.log[:-MAX_LOG]

    def _strike(self, now: datetime, meter: str, reading_ts: str) -> None:
        """Mark a deleted reading, it stays in the log."""
        for entry in reversed(self.log):
            if entry["meter"] == meter and entry["ts"] == reading_ts and "deleted" not in entry:
                entry["deleted"] = now.isoformat()
                return

    def log_entry(self, meter: str, ts: str) -> dict[str, Any] | None:
        return next((e for e in self.log if e["meter"] == meter and e["ts"] == ts), None)

    def photo_files(self) -> set[str]:
        return {photo["file"] for entry in self.log for photo in entry.get("photos", [])}

    # ------------------------------------------------------------------ collecting
    def _day(self, day: date) -> dict[str, Any]:
        key = day.isoformat()
        if key not in self.days:
            self.days[key] = {"rooms": {}, "temp_sum": 0.0, "temp_n": 0}
            limit = (day - timedelta(days=HISTORY_DAYS)).isoformat()
            for old in [k for k in self.days if k < limit]:
                del self.days[old]
        return self.days[key]

    def add(self, now: datetime, room: str, heat_s: float, load_s: float, hidden_s: float, watts: float) -> None:
        """Book what one room did since the last update. ``load_s`` is seconds x valve opening (0..1)."""
        units = load_s * watts / 1000 / 3600
        values = self._day(now.date())["rooms"].setdefault(room, [0.0, 0.0, 0.0])
        values[0] += heat_s
        values[1] += units
        values[2] += hidden_s
        self.totals[room] = self.totals.get(room, 0.0) + units
        self.energy_total += units * self.current_factor

    def add_comfort(self, now: datetime, room: str, judged_s: float, held_s: float, cold: float, warm: float) -> None:
        """Book how well one room held its target since the last update."""
        if judged_s <= 0:
            return
        values = self._day(now.date()).setdefault("comfort", {}).setdefault(room, [0.0, 0.0, 0.0, 0.0])
        values[0] += judged_s
        values[1] += held_s
        values[2] = max(values[2], cold)
        values[3] = max(values[3], warm)

    def add_temperature(self, now: datetime, temperature: float) -> None:
        day = self._day(now.date())
        day["temp_sum"] += temperature
        day["temp_n"] += 1

    # ------------------------------------------------------------------ meter
    def add_reading(self, now: datetime, kwh: float, source: str = "manual") -> None:
        if self.readings and kwh < self.readings[-1]["kwh"]:
            raise ReadingTooLow
        self.readings.append({"ts": now.isoformat(), "kwh": float(kwh), "units": dict(self.totals)})
        del self.readings[:-MAX_READINGS]
        self._record(now, "heat", kwh, source)

    def delete_last_reading(self, now: datetime) -> None:
        if self.readings:
            self._strike(now, "heat", self.readings.pop()["ts"])

    def add_water_reading(self, now: datetime, meter: str, m3: float, source: str = "manual") -> None:
        readings = self.water[meter]
        if readings and m3 < readings[-1]["m3"]:
            raise ReadingTooLow
        readings.append({"ts": now.isoformat(), "m3": float(m3)})
        del readings[:-MAX_READINGS]
        self._record(now, meter, m3, source)

    def delete_last_water_reading(self, now: datetime, meter: str) -> None:
        if self.water[meter]:
            self._strike(now, meter, self.water[meter].pop()["ts"])

    def intervals(self) -> list[tuple[str, str, float]]:
        """(first day, last day, kWh per unit) between readings with enough heating in between.

        Readings close together are joined, until enough has been heated.
        """
        result: list[tuple[str, str, float]] = []
        start = self.readings[0] if self.readings else None
        for reading in self.readings[1:]:
            units = sum(max(0.0, v - start["units"].get(k, 0.0)) for k, v in reading["units"].items())
            if units < MIN_UNITS:
                continue
            kwh = reading["kwh"] - start["kwh"]
            if kwh > 0:
                result.append((start["ts"][:10], reading["ts"][:10], kwh / units))
            start = reading
        return result

    @property
    def calibrated(self) -> bool:
        return bool(self.intervals())

    @property
    def current_factor(self) -> float:
        intervals = self.intervals()
        return intervals[-1][2] if intervals else ROUGH_FACTOR

    def factor_for(self, day: str, intervals: list[tuple[str, str, float]] | None = None) -> float:
        intervals = self.intervals() if intervals is None else intervals
        if not intervals:
            return ROUGH_FACTOR
        for _, end, factor in intervals:
            if day <= end:
                return factor
        return intervals[-1][2]

    # ------------------------------------------------------------------ evaluating
    def totals_for(self, days: list[date], rooms: list[str]) -> dict[str, Any]:
        intervals = self.intervals()
        per_room = {room: {"kwh": 0.0, "heat_min": 0.0, "hidden_min": 0.0} for room in rooms}
        with_data = 0
        degree_days = 0.0
        with_temperature = 0
        for day in days:
            entry = self.days.get(day.isoformat())
            if entry is None:
                continue
            with_data += 1
            if entry["temp_n"]:
                with_temperature += 1
                mean = entry["temp_sum"] / entry["temp_n"]
                if mean < HEATING_LIMIT:
                    degree_days += ROOM_TEMPERATURE - mean
            factor = self.factor_for(day.isoformat(), intervals)
            for room in rooms:
                heat_s, units, hidden_s = entry["rooms"].get(room, (0.0, 0.0, 0.0))
                per_room[room]["kwh"] += units * factor
                per_room[room]["heat_min"] += heat_s / 60
                per_room[room]["hidden_min"] += hidden_s / 60
        return {
            "kwh": sum(r["kwh"] for r in per_room.values()),
            "heat_min": sum(r["heat_min"] for r in per_room.values()),
            "hidden_min": sum(r["hidden_min"] for r in per_room.values()),
            "rooms": per_room,
            "days": with_data,
            "degree_days": degree_days if with_data and with_temperature == with_data else None,
        }

    def period(self, today: date, period: str, rooms: list[str]) -> dict[str, Any]:
        """Running period, compared with the same stretch of the one before.

        Today is not over, so only finished days are compared: Monday to yesterday with last Monday
        to the day before. For a single day, yesterday is just shown next to it.
        """
        now = self.totals_for(period_dates(today, period), rooms)
        before_days = period_dates(today, period, previous=True)
        if period == "day":
            before = self.totals_for(before_days, rooms)
            previous = before["kwh"] if before["days"] else None
            return {**now, "previous_kwh": previous, "change": None, "change_weather": None}
        done = [d for d in period_dates(today, period) if d < today]
        before_days = before_days[: len(done)]
        current = self.totals_for(done, rooms)
        before = self.totals_for(before_days, rooms)
        # only compare complete with complete
        comparable = done and current["days"] == before["days"] == len(done) == len(before_days)
        change = _change(current["kwh"], before["kwh"]) if comparable else None
        weather = None
        if change is not None and current["degree_days"] and before["degree_days"]:
            weather = _change(current["kwh"] / current["degree_days"], before["kwh"] / before["degree_days"])
        return {**now, "previous_kwh": before["kwh"] if comparable else None, "change": change, "change_weather": weather}

    def chart(self, today: date, rooms: list[str]) -> list[dict[str, Any]]:
        out = []
        for offset in range(CHART_DAYS - 1, -1, -1):
            day = today - timedelta(days=offset)
            totals = self.totals_for([day], rooms)
            entry = self.days.get(day.isoformat())
            temp = entry["temp_sum"] / entry["temp_n"] if entry and entry["temp_n"] else None
            out.append(
                {
                    "date": day.isoformat(),
                    "kwh": round(totals["kwh"], 2) if totals["days"] else None,
                    "temp": None if temp is None else round(temp, 1),
                }
            )
        return out

    def comfort(self, today: date, rooms: list[str]) -> dict[str, dict[str, float]]:
        """Share of the last seven days each room was on target, and its largest misses."""
        week = [self.days.get((today - timedelta(days=i)).isoformat(), {}) for i in range(7)]
        result: dict[str, dict[str, float]] = {}
        for room in rooms:
            values = [day["comfort"][room] for day in week if room in day.get("comfort", {})]
            judged = sum(v[0] for v in values)
            if judged < MIN_COMFORT_S:
                continue
            result[room] = {
                "held": int(100 * sum(v[1] for v in values) / judged),
                "cold": round(max(v[2] for v in values), 1),
                "warm": round(max(v[3] for v in values), 1),
            }
        return result

    def tips(self, today: date, rooms: list[str]) -> list[dict[str, Any]]:
        """Hints from the last seven days. The card and the report put them into words."""
        week = [today - timedelta(days=i) for i in range(7)]
        now = self.totals_for(week, rooms)
        tips: list[dict[str, Any]] = []
        if len(rooms) > 1 and now["kwh"] > 0:
            room, values = max(now["rooms"].items(), key=lambda item: item[1]["kwh"])
            share = round(100 * values["kwh"] / now["kwh"])
            if share >= max(35, 150 / len(rooms)):
                tips.append({"code": "top", "room": room, "percent": share})
        before = self.totals_for([d - timedelta(days=7) for d in week], rooms)
        if now["days"] == before["days"] == 7 and now["degree_days"] and before["degree_days"] and before["kwh"] > 0:
            change = _change(now["kwh"] / now["degree_days"], before["kwh"] / before["degree_days"])
            if change is not None and change >= 15:
                tips.append({"code": "more", "percent": change})
        return tips
