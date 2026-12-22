# Valve Watch

![Valve Watch](custom_components/valve_watch/brand/logo.png)

A card and integration for your Home Assistant dashboard that shows how much each radiator **really** heats.
If you drive Sonoff TRVZB valves with your own controller (through `valve_opening_degree` and `valve_closing_degree`), the thermostat often says *idle* while the valve is still partly open and the radiator is warm. Valve Watch calculates the real valve position per room, counts the heating time and warns you when something looks wrong.
The card is available in **English and German**.

<p align="center">
  <img src="docs/images/card-light.png" alt="Valve Watch card in a light theme" width="360">
  <img src="docs/images/card-dark.png" alt="Valve Watch card in a dark theme" width="360">
</p>

<sub>The screenshots show the card with sample data.</sub>

## How the real valve position is calculated

| Thermostat | Real opening |
| --- | --- |
| heating | `valve_opening_degree` |
| idle | `100 − valve_closing_degree` |
| off | 0 % |

A room counts as **heating while idle** when the valve is open although the thermostat says idle. That is exactly the case that the thermostat's own display hides.

## Features

- **Real valve opening per room**, next to what the thermostat says
- **"Heating while idle" badge** for rooms that heat without the thermostat showing it
- **24 hour timeline** per room: orange bars are normal heating, purple bars are hidden heating. Hover over a bar for the time and the average opening
- **Heating time** per room for today, this week and this month, and how much of it was hidden. The counters survive restarts and also exist as sensors
- **Warnings** per room:
  - window open while the valve is open
  - target temperature reached but the valve stays open (your controller does not react)
  - heating for hours without a temperature rise
  - battery low
  - thermostat unreachable
- **Sensors** for every room (valve position, heating time, hidden heating) and for the whole house (heating rooms, warnings), so you can use them in automations
- **Automatic detection** of the valve entities of a Sonoff TRVZB (ZHA and Zigbee2MQTT, English and German entity names)
- **Visual card editor**
- **Dark and light themes**, usable with keyboard and screen reader

## Installation

### HACS (custom repository)

1. HACS → three dots (top right) → **Custom repositories**
2. Add `https://github.com/Teejay39/Valve-Watch` with category **Integration**
3. Install **Valve Watch** and restart Home Assistant

### Manual

1. Copy `custom_components/valve_watch` to `/config/custom_components/valve_watch`
2. Restart Home Assistant

## Setup

1. **Settings → Devices & services → Add integration → Valve Watch**
2. Select your thermostats (the `climate.*` entities). For each room check the detected *opening degree* and *closing degree* entities. A window contact and a battery sensor are optional.
3. Edit your dashboard → **Add card → Valve Watch**. All options are in the visual editor.

The card loads itself, no dashboard resource needs to be added. After an update, open dashboards reload by themselves.

## Card options

```yaml
type: custom:valve-watch-card
title: Heating            # leave empty ("") for the default title
show_timeline: true
hours: 24
sort: valve               # default, valve or name
```

| Option | Default | Meaning |
| --- | --- | --- |
| `title` | Valve Watch | Heading of the card |
| `entity` | found automatically | The *Heating rooms* sensor of Valve Watch. Only needed if the card does not find it |
| `show_timeline` | `true` | Show the timeline of the valve opening under each room |
| `hours` | `24` | Length of the timeline in hours (6 to 72) |
| `sort` | `default` | `default` (as set up), `valve` (most open first) or `name` |

Tap a room to see the details: what the thermostat says, how the valve value came about, both angles, the heating time, battery and window state, and the active warnings.

## Settings

**Settings → Devices & services → Valve Watch → Configure**

| Setting | Default | Meaning |
| --- | --- | --- |
| Change rooms | | Pick other thermostats or change the entities of a room |
| Valve opening that counts as heating | 1 % | Below this opening a room is not counted as heating |
| Window open and valve open: warn after | 5 min | |
| Target reached but valve still open: warn after | 20 min | |
| Heating without temperature rise: warn after | 3 h | |
| … if the rise is less than | 0.3 °C | |
| Battery low at | 20 % | |

## Notes

- Heating time is counted while Home Assistant runs. Gaps longer than 15 minutes (restart, outage) are not counted.
- The Sonoff TRVZB does not report where the motor really stands, so the result is the position that was commanded.
- The card needs the history of the sensors (recorder) for the timeline. Without it the timeline is simply hidden.
