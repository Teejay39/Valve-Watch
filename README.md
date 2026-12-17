# Valve Watch

Shows how much each radiator **really** heats.

If you drive Sonoff TRVZB valves with your own controller (via `valve_opening_degree` and `valve_closing_degree`), the thermostat often says *idle* while the valve is still partly open and the radiator is warm. Valve Watch calculates the real valve position and shows it on a dashboard card.

## How the real valve position is calculated

| Thermostat | Real opening |
|---|---|
| heating | `valve_opening_degree` |
| idle | `100 − valve_closing_degree` |
| off | 0 % |

A room counts as **heating while idle** ("unbemerkt") when the valve is open although the thermostat says idle.

## What you get

- Dashboard card: per room set/actual temperature, real valve opening, "heating while idle" badge, 24 h timeline (purple = hidden heating), details per room.
- Per room: sensors *Valve actual*, *Heating time today/week/month*, *Hidden heating today*; binary sensors *Really heating*, *Heating while idle*, *Warning*.
- Overview sensors *Heating rooms* and *Warnings*.
- Warnings: window open and valve open, target reached but valve still open (controller not reacting), heating for hours without temperature rise, battery low, thermostat offline.

## Installation

**HACS:** add this repository as a custom repository (category *Integration*), install *Valve Watch*, restart Home Assistant.

**Manually:** copy `custom_components/valve_watch` into your Home Assistant `custom_components` folder and restart.

Then: *Settings → Devices & services → Add integration → Valve Watch*.

1. Select your thermostats (the `climate.*` entities).
2. For each room check the detected *opening degree* and *closing degree* number entities. Optional: window contact and battery sensor.

The card is loaded automatically. Add it to a dashboard:

```yaml
type: custom:valve-watch-card
```

Options: `title`, `entity` (only needed if the sensor is not found), `show_timeline` (default `true`), `hours` (history, default `24`), `sort` (`default`, `valve`, `name`). There is also a visual editor.

## Settings

*Settings → Devices & services → Valve Watch → Configure* lets you change the rooms and the limits (what counts as heating, when to warn).

## Notes

- Heating time is counted from the moment the integration runs; gaps longer than 15 minutes (restart, outage) are not counted.
- The values are derived from the states Home Assistant knows. The Sonoff TRVZB does not report the real motor position, so the result is the commanded position.

---

## Kurzanleitung (Deutsch)

Valve Watch zeigt, wie stark jeder Heizkörper **wirklich** heizt. Bei eigener Ventilsteuerung zeigt das Thermostat oft „Leerlauf“, obwohl das Ventil noch teilweise offen ist. Valve Watch rechnet die echte Ventilöffnung aus (heizt: Öffnungswinkel, Leerlauf: 100 − Schließwinkel, aus: 0 %) und zeigt „Heizt trotz Leerlauf“ pro Raum.

Installation: Ordner `custom_components/valve_watch` kopieren oder per HACS, Home Assistant neu starten, *Integration hinzufügen → Valve Watch*, Thermostate wählen, die automatisch gefundenen Ventil-Entitäten prüfen. Karte: `type: custom:valve-watch-card`.
