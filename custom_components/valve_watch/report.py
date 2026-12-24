"""Weekly report as a notification."""

from __future__ import annotations

from typing import Any

TEXT = {
    "de": {
        "title": "Valve Watch: deine Heizwoche",
        "total": "Diese Woche: {kwh} kWh",
        "rough": " (grob geschätzt)",
        "cost": ", etwa {cost} €",
        "up": "Bis gestern {p} % mehr als letzte Woche",
        "down": "Bis gestern {p} % weniger als letzte Woche",
        "weather": " (wetterbereinigt {p} %)",
        "rooms": "Am meisten: {rooms}",
        "hidden": "{room}: {p} % der Heizzeit unbemerkt, Schließwinkel prüfen.",
        "top": "{room} braucht {p} % der Wärme.",
        "pay": "Prognose {year}: etwa {sum} € Nachzahlung.",
        "credit": "Prognose {year}: etwa {sum} € Guthaben.",
        "more": "Trotz Wetterbereinigung {p} % mehr als in den sieben Tagen davor.",
    },
    "en": {
        "title": "Valve Watch: your heating week",
        "total": "This week: {kwh} kWh",
        "rough": " (rough estimate)",
        "cost": ", about {cost} €",
        "up": "Up to yesterday {p} % more than last week",
        "down": "Up to yesterday {p} % less than last week",
        "weather": " (weather adjusted {p} %)",
        "rooms": "Most: {rooms}",
        "hidden": "{room}: {p} % of the heating time unnoticed, check the closing degree.",
        "top": "{room} takes {p} % of the heat.",
        "pay": "Forecast {year}: about {sum} € to pay extra.",
        "credit": "Forecast {year}: about {sum} € credit.",
        "more": "Even weather adjusted {p} % more than in the seven days before.",
    },
}


def build_report(usage: dict[str, Any], language: str) -> tuple[str, str]:
    """Title and message from the usage data that also feeds the card."""
    lang = "de" if language.lower().startswith("de") else "en"
    t = TEXT[lang]

    def num(value: float, digits: int = 1) -> str:
        text = f"{value:.{digits}f}"
        return text.replace(".", ",") if lang == "de" else text

    week = usage["periods"]["week"]
    first = t["total"].format(kwh=num(week["kwh"]))
    if week["cost"] is not None:
        first += t["cost"].format(cost=num(week["cost"], 2))
    if not usage["calibrated"]:
        first += t["rough"]
    lines = [first]
    if week["change"] is not None:
        line = t["up" if week["change"] >= 0 else "down"].format(p=abs(week["change"]))
        if week["change_weather"] is not None:
            line += t["weather"].format(p=f"{week['change_weather']:+d}")
        lines.append(line)
    names = {room["key"]: room["name"] for room in usage["rooms"]}
    ranked = sorted(week["rooms"].items(), key=lambda item: item[1]["kwh"], reverse=True)
    top = [f"{names[key]} {num(values['kwh'])} kWh" for key, values in ranked[:3] if values["kwh"] > 0]
    if top:
        lines.append(t["rooms"].format(rooms=", ".join(top)))
    for tip in usage["tips"]:
        lines.append(t[tip["code"]].format(room=names.get(tip.get("room"), ""), p=tip["percent"]))
    year = usage.get("year")
    if year and year["balance"] is not None:
        lines.append(t["pay" if year["balance"] > 0 else "credit"].format(year=year["year"], sum=num(abs(year["balance"]), 0)))
    return t["title"], "\n".join(lines)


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
