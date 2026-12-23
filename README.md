# Valve Watch

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="custom_components/valve_watch/brand/dark_logo.png">
  <img alt="Valve Watch" src="custom_components/valve_watch/brand/logo.png">
</picture>

A card and integration for Home Assistant that shows how much each radiator **really** heats.
If you drive Sonoff TRVZB valves with your own controller, the thermostat often says *idle* while the valve is still
partly open. Valve Watch works out the real valve position per room, counts the heating time and warns you when something looks wrong.
The card is available in **English and German**.

<p align="center"><img src="docs/images/designs.gif" alt="The designs of the Valve Watch card: Classic and Modern" width="400"></p>

## Features

- **Real valve opening per room**, next to what the thermostat says
- **Heating while idle** badge for rooms that heat without the thermostat showing it
- **Timeline** of the last 24 hours per room, with hidden heating in purple
- **Heating time** for today, this week and this month, kept across restarts
- **Warnings:** window open, target reached but valve still open, no temperature rise, battery low, thermostat offline
- **Sensors** per room and for the whole house, for your automations
- **Automatic detection** of the valve entities of a Sonoff TRVZB (ZHA and Zigbee2MQTT)
- Two **designs**, a visual card editor, dark and light themes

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
2. Select your thermostats. For each room check the detected *opening degree* and *closing degree* entities.
   A window contact and a battery sensor are optional.
3. Edit your dashboard → **Add card → Valve Watch**

The card loads itself, you do not have to add a dashboard resource. Valve Watch keeps one small entry (a `data:` address) under **Settings → Dashboards → ⋮ → Resources**, so that the card also appears on a dashboard opened while Home Assistant is still starting. Leave it there; deleting the integration removes it. After an update, open dashboards reload by themselves.

## Design

Click an image to see it large. Choose the design under **Configure → Card design**, or for a single card with `design:` in the card editor. All screenshots show invented sample data.

### Classic

The default: a compact list with one bar per room.

<p align="center">
  <a href="docs/images/card-classic-light.png"><img src="docs/images/card-classic-light.png" alt="Classic design, light theme" width="240"></a>
  <a href="docs/images/card-classic-dark.png"><img src="docs/images/card-classic-dark.png" alt="Classic design, dark theme" width="240"></a>
</p>

### Modern

Every room is a tile with a colored edge: red for a warning, purple for heating while idle, orange for heating, green for a closed valve, grey for off. The state of the house is at the top, and a wide card shows two columns.

<p align="center">
  <a href="docs/images/card-modern-light.png"><img src="docs/images/card-modern-light.png" alt="Modern design, light theme" width="240"></a>
  <a href="docs/images/card-modern-dark.png"><img src="docs/images/card-modern-dark.png" alt="Modern design, dark theme" width="240"></a>
</p>

## Card options

| Option | Default | Meaning |
| --- | --- | --- |
| `title` | Valve Watch | Heading of the card |
| `design` | `auto` | `auto` (as in the settings), `classic` or `modern` |
| `show_timeline` | `true` | Show the timeline under each room |
| `hours` | `24` | Length of the timeline in hours (6 to 72) |
| `sort` | `default` | `default` (as set up), `valve` (most open first) or `name` |
| `entity` | found automatically | The *Heating rooms* sensor, only needed if the card does not find it |

YAML examples are in [Card](https://github.com/Teejay39/Valve-Watch/blob/main/docs/cards.md).

## Settings

**Settings → Devices & services → Valve Watch → Configure**

| Setting | Default | Meaning |
| --- | --- | --- |
| Change rooms | | Pick other thermostats or change the entities of a room |
| Card design | Classic | **Classic** or **Modern**, see [Design](#design) |
| Valve opening that counts as heating | 1 % | Below this a room is not counted as heating |
| Window open and valve open: warn after | 5 min | |
| Target reached but valve still open: warn after | 20 min | |
| Heating without temperature rise: warn after | 3 h | |
| … if the rise is less than | 0.3 °C | |
| Battery low at | 20 % | |

## More

- [Using Valve Watch](https://github.com/Teejay39/Valve-Watch/blob/main/docs/usage.md): how the valve position is calculated, warnings, limits of the values
- [Card](https://github.com/Teejay39/Valve-Watch/blob/main/docs/cards.md): YAML, details view, wide cards
- [Entities and automations](https://github.com/Teejay39/Valve-Watch/blob/main/docs/reference.md)

## Contributing

See [CONTRIBUTING](https://github.com/Teejay39/Valve-Watch/blob/main/CONTRIBUTING.md). Ideas and bug reports are welcome.

## License

[MIT](https://github.com/Teejay39/Valve-Watch/blob/main/LICENSE)

---

*This integration was built with the help of [Claude](https://claude.ai) by Anthropic.*
