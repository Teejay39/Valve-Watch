"""Weekly report as a notification."""

from __future__ import annotations

from datetime import date
from html import escape
from typing import Any

TEXT = {
    "de": {
        "title": "Heizwoche: {kwh} kWh",
        "title_cost": " · ca. {cost} €",
        "title_open": "Deine Heizwoche",
        "held": "Ziel gehalten",
        "cold": "bis {deg}° zu kalt",
        "warm": "bis {deg}° zu warm",
        "others": "Übrige Räume: mindestens {p} %",
        "all": "Alle Räume: mindestens {p} %",
        "top": "Am meisten geheizt",
        "share": "Anteil an der Heizwärme",
        "calibrate": "kWh und € folgen nach dem nächsten Zählerstand in der Karte.",
        "up": "Bis gestern {p} % mehr als letzte Woche",
        "down": "Bis gestern {p} % weniger als letzte Woche",
        "weather": " (wetterbereinigt {p} %)",
        "more": "Trotz Wetterbereinigung {p} % mehr als in den sieben Tagen davor.",
        "forecast": "Prognose {year}:",
        "pay": "ca. {sum} € Nachzahlung",
        "credit": "ca. {sum} € Guthaben",
    },
    "en": {
        "title": "Heating week: {kwh} kWh",
        "title_cost": " · about {cost} €",
        "title_open": "Your heating week",
        "held": "Target held",
        "cold": "up to {deg}° too cold",
        "warm": "up to {deg}° too warm",
        "others": "Other rooms: at least {p} %",
        "all": "All rooms: at least {p} %",
        "top": "Heated the most",
        "share": "Share of the heat",
        "calibrate": "kWh and € follow after the next meter reading in the card.",
        "up": "Up to yesterday {p} % more than last week",
        "down": "Up to yesterday {p} % less than last week",
        "weather": " (weather adjusted {p} %)",
        "more": "Even weather adjusted {p} % more than in the seven days before.",
        "forecast": "Forecast {year}:",
        "pay": "about {sum} € to pay extra",
        "credit": "about {sum} € credit",
    },
}

# A room below this share of time on target is named in the report.
GOOD_SHARE = 90

# Words in front of a room name that only repeat what the report is about.
NAME_PREFIXES = ("Heizung ", "Heizkörper ", "Thermostat ", "Radiator ", "Heating ")


def short_names(rooms: list[dict[str, Any]]) -> dict[str, str]:
    """Room names without "Heating" in front, unless two rooms would then be called the same."""
    names = {room["key"]: room["name"] for room in rooms}
    short = {}
    for key, name in names.items():
        prefix = next((p for p in NAME_PREFIXES if name.startswith(p) and name[len(p) :].strip()), "")
        short[key] = name[len(prefix) :].strip()
    return short if len(set(short.values())) == len(short) else names


def forecast_due(day: date) -> bool:
    """The yearly forecast is only part of every fourth report of a year, the first one late in January."""
    return ((day.timetuple().tm_yday - 1) // 7 + 1) % 4 == 0


def build_report(usage: dict[str, Any], language: str, rich: bool = False, forecast: bool = True) -> tuple[str, str]:
    """Title and message from the usage data that also feeds the card.

    ``rich`` uses the few HTML tags the Android app understands. Everything else gets plain text.
    Before the first calibration kWh and euros are too far off to be shown, only the shares are.
    """
    lang = "de" if language.lower().startswith("de") else "en"
    t = TEXT[lang]

    def num(value: float, digits: int = 1) -> str:
        text = f"{value:.{digits}f}"
        return text.replace(".", ",") if lang == "de" else text

    def plain(text: str) -> str:
        return escape(text, quote=False) if rich else text

    def bold(text: str) -> str:
        return f"<b>{text}</b>" if rich else text

    def small(text: str) -> str:
        return f"<small>{text}</small>" if rich else text

    week = usage["periods"]["week"]
    calibrated = usage["calibrated"]
    title = t["title_open"]
    if calibrated:
        title = t["title"].format(kwh=num(week["kwh"]))
        if week["cost"] is not None:
            title += t["title_cost"].format(cost=num(week["cost"], 2))
    names = short_names(usage["rooms"])
    blocks: list[list[str]] = []

    comfort = {key: values for key, values in (usage.get("comfort") or {}).items() if key in names}
    if comfort:
        block = [bold(t["held"])]
        bad = sorted((item for item in comfort.items() if item[1]["held"] < GOOD_SHARE), key=lambda item: item[1]["held"])
        for key, values in bad:
            share = f"{values['held']} %"
            line = f"{bold(share)}  {plain(names[key])}"
            for side in ("cold", "warm"):
                if values[side]:
                    line += " · " + t[side].format(deg=num(values[side]))
            block.append(line)
        if len(bad) < len(comfort):
            block.append(small(t["others" if bad else "all"].format(p=GOOD_SHARE)))
        blocks.append(block)

    ranked = sorted(week["rooms"].items(), key=lambda item: item[1]["kwh"], reverse=True)
    top = [(key, values["kwh"]) for key, values in ranked[:3] if values["kwh"] > 0]
    if top:
        parts = []
        for key, kwh in top:
            value = f"{num(kwh)} kWh" if calibrated else f"{round(100 * kwh / week['kwh'])} %"
            parts.append(f"{plain(names[key])} {value}")
        blocks.append([bold(t["top"]), " · ".join(parts)])

    notes = []
    if week["change"] is not None:
        line = t["up" if week["change"] >= 0 else "down"].format(p=abs(week["change"]))
        if week["change_weather"] is not None:
            line += t["weather"].format(p=f"{week['change_weather']:+d}")
        notes.append(line)
    notes += [t["more"].format(p=tip["percent"]) for tip in usage["tips"] if tip["code"] == "more"]
    if notes:
        blocks.append(notes)

    end = []
    year = usage.get("year") if forecast else None
    if year and year["balance"] is not None:
        value = t["pay" if year["balance"] > 0 else "credit"].format(sum=num(abs(year["balance"]), 0))
        end.append(f"{bold(t['forecast'].format(year=year['year']))} {value}")
    if not calibrated:
        end.append(small(t["calibrate"]))
    if end:
        blocks.append(end)

    newline = "<br>" if rich else "\n"
    message = (newline * 2).join(newline.join(block) for block in blocks)
    return title, message or t["title_open"]


REMINDER = {
    "de": {
        "title": "Valve Watch: Zähler ablesen",
        "month": "Zeit für den monatlichen Zählerstand.",
        "year": "Jahresende: heute noch ablesen, das hilft bei der Abrechnung.",
        "photo": "Am besten gleich mit Foto in der Karte speichern.",
        "last": "zuletzt {value} {unit}",
        "heat": "Wärmezähler",
        "warm": "Warmwasser",
        "cold": "Kaltwasser",
    },
    "en": {
        "title": "Valve Watch: read your meters",
        "month": "Time for the monthly meter reading.",
        "year": "End of the year: read the meters today, it helps with the bill.",
        "photo": "Best saved in the card together with a photo.",
        "last": "last {value} {unit}",
        "heat": "Heat meter",
        "warm": "Warm water",
        "cold": "Cold water",
    },
}


def build_reminder(meters: list[tuple[str, float | None]], year_end: bool, language: str) -> tuple[str, str]:
    """Title and message that ask for the readings of the given meters."""
    lang = "de" if language.lower().startswith("de") else "en"
    t = REMINDER[lang]
    lines = [t["year" if year_end else "month"]]
    for meter, value in meters:
        line = t[meter]
        if value is not None:
            text = f"{value:.3f}".rstrip("0").rstrip(".")
            if lang == "de":
                text = text.replace(".", ",")
            line += f" ({t['last'].format(value=text, unit='kWh' if meter == 'heat' else 'm³')})"
        lines.append(line)
    lines.append(t["photo"])
    return t["title"], "\n".join(lines)
