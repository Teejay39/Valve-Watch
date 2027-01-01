"""Water meters and the forecast for the yearly utility bill.

No Home Assistant imports in here, like engine.py. All consumption comes from meter readings:
the difference between two readings, scaled up to a whole year.
"""

from __future__ import annotations

from calendar import monthrange
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

# Heating degree days per month in per mille of a year (VDI 2067), as utility bills use them
# to split heating costs over the year.
DEGREE_PER_MILLE = (170, 150, 130, 80, 40, 40 / 3, 40 / 3, 40 / 3, 30, 80, 120, 160)
WINDOW_DAYS = 400  # older readings say little about today
MIN_HEAT_SHARE = 0.1  # share of a heating year that two readings must cover
MIN_WATER_DAYS = 30
WATER_METERS = ("warm", "cold")
# A typed reading is doubted above: last reading + first number + second number per day since then.
# Far more than a home uses; a forgotten decimal point overshoots it many times over.
PLAUSIBLE_RISE = {"heat": (500, 200), "warm": (10, 2), "cold": (10, 2)}

Point = tuple[date, float]


def heating_share(start: date, end: date) -> float:
    """Share of a year's heating that falls between two dates (after start, up to end)."""
    total = 0.0
    day = start + timedelta(days=1)
    while day <= end:
        total += DEGREE_PER_MILLE[day.month - 1] / monthrange(day.year, day.month)[1]
        day += timedelta(days=1)
    return total / 1000


def price_on(base: dict[str, Any], changes: list[dict[str, Any]], key: str, day: date) -> float | None:
    """The price that applies on a day: the base price, replaced by every change up to that day."""
    value = base.get(key)
    for change in sorted(changes, key=lambda c: c["valid_from"]):
        if change["valid_from"] <= day.isoformat() and change.get(key) is not None:
            value = change[key]
    return None if value is None else float(value)


def average(start: date, end: date, value_on: Callable[[date], float | None], heating: bool) -> float | None:
    """Mean of a price between two dates (after start, up to end), by heating need or by days."""
    total = weights = 0.0
    day = start + timedelta(days=1)
    while day <= end:
        value = value_on(day)
        if value is None:
            return None
        weight = DEGREE_PER_MILLE[day.month - 1] / monthrange(day.year, day.month)[1] if heating else 1.0
        total += value * weight
        weights += weight
        day += timedelta(days=1)
    return total / weights if weights else None


def points(readings: list[dict[str, Any]], key: str, bill_date: date | None, bill_value: float | None) -> list[Point]:
    """One value per day, oldest first: the reading from the last bill plus the readings entered."""
    by_day: dict[date, float] = {}
    if bill_date and bill_value:
        by_day[bill_date] = float(bill_value)
    for reading in readings:
        by_day[date.fromisoformat(reading["ts"][:10])] = float(reading[key])
    return sorted(by_day.items())


def doubt(meter: str, value: float, last: Point | None, today: date) -> dict[str, Any] | None:
    """Why a typed reading looks wrong, None if it is believable or there is nothing to compare with.

    ``suggestion`` is the value with the decimal point put back, if exactly one place fits.
    """
    if last is None:
        return None
    day, before = last
    allowance, per_day = PLAUSIBLE_RISE[meter]
    limit = before + allowance + per_day * max((today - day).days, 0)
    if value <= limit:
        return None
    fits = [shifted for shifted in (round(value / f, 3) for f in (10, 100, 1000)) if before <= shifted <= limit]
    return {"last": before, "more": round(value - before, 3), "suggestion": fits[0] if len(fits) == 1 else None}


def span(values: list[Point]) -> dict[str, Any] | None:
    """Consumption between the newest reading and the oldest one that is recent enough."""
    if len(values) < 2:
        return None
    end, last = values[-1]
    start, first = next(p for p in values if (end - p[0]).days <= WINDOW_DAYS)
    if start == end or last < first:
        return None
    return {"from": start, "to": end, "amount": last - first, "days": (end - start).days}


def per_year(measured: dict[str, Any] | None, heating: bool) -> float | None:
    """Scale the measured consumption to a year, None while there is too little to tell."""
    if measured is None:
        return None
    if heating:
        share = heating_share(measured["from"], measured["to"])
        return measured["amount"] / share if share >= MIN_HEAT_SHARE else None
    if measured["days"] < MIN_WATER_DAYS:
        return None
    return measured["amount"] * 365 / measured["days"]


def water_meter(values: list[Point], price: float | None, past_price: float | None) -> dict[str, Any]:
    """What one water meter says. ``past_price`` applied while the water was used, ``price`` applies now."""
    measured = span(values)
    year = per_year(measured, heating=False)

    def cost(amount: float | None, price: float | None) -> float | None:
        return None if amount is None or price is None else amount * price

    return {
        "since": measured["from"].isoformat() if measured else None,
        "amount": measured["amount"] if measured else None,
        "cost": cost(measured["amount"] if measured else None, past_price),
        "litres_per_day": measured["amount"] * 1000 / measured["days"] if measured else None,
        "per_year": year,
        "cost_per_year": cost(year, price),
    }


def advances(year: int, monthly: float, new_monthly: float | None, new_from: date | None) -> float:
    """Advance payments of one calendar year, with at most one change in between."""
    total = 0.0
    for month in range(1, 13):
        changed = new_monthly and new_from and (year, month) >= (new_from.year, new_from.month)
        total += new_monthly if changed else monthly
    return total


def year_forecast(
    year: int,
    parts: dict[str, dict[str, Any] | None],
    other: float,
    monthly: float,
    new_monthly: float | None = None,
    new_from: date | None = None,
) -> dict[str, Any]:
    """Expected bill of a year against the advance payments.

    ``parts`` holds heat and, with water switched on, warm and cold: {cost, from, to} or None
    if it cannot be told yet. A balance above zero is an additional payment.
    """
    paid = advances(year, monthly, new_monthly, new_from)
    missing = [key for key, part in parts.items() if part is None]
    total = None if missing else sum(part["cost"] for part in parts.values()) + other
    return {
        "year": year,
        "parts": {
            key: None if part is None else {"cost": part["cost"], "from": part["from"].isoformat(), "to": part["to"].isoformat()}
            for key, part in parts.items()
        },
        "other": other,
        "missing": missing,
        "total": total,
        "advances": paid,
        "balance": None if total is None else total - paid,
        "monthly_needed": None if total is None else total / 12,
    }
