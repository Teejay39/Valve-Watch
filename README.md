# Valve Watch

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="custom_components/valve_watch/brand/dark_logo.png">
  <img alt="Valve Watch" src="custom_components/valve_watch/brand/logo.png">
</picture>

A card for your Home Assistant dashboard that shows how much each radiator **really** heats.
If you drive Sonoff TRVZB valves with your own controller, for example to keep rooms at a steady temperature with a slightly open valve, the thermostat often says *idle* while warm water still flows.
Valve Watch works out the real valve position, counts the heating time, warns you when something looks wrong and shows what every room uses.
The card and the notifications are available in **English and German**.

<p align="center"><img src="docs/images/designs.gif" alt="The Valve Watch card: Classic, Modern and the Consumption view" width="400"></p>

<sub>All pictures show invented sample data.</sub>

## Features

- **Real valve opening per room**, next to what the thermostat says, also while it says idle
- **Heating time** for today, this week and this month, and a **timeline** of the last 24 hours
- **Warnings:** window open, target reached but valve still open, no temperature rise, battery low, thermostat offline
- **Consumption and costs** per room and for the whole home, compared with last week and last month, also weather adjusted
- **Water** meters with use and cost, and a **yearly forecast** of the bill against your advance payments (both optional)
- **Meter readings** in one place, with **photos**, a log of all readings (CSV) and **price changes** from a date on
- **Weekly report** with how well every room held its target, and a **meter reminder**, as push notifications
- **Sorting in the card** by room, by hand, by valve opening or by name, the same on every device
- **Sensors** per room and for the whole house, for your automations
- **Automatic detection** of the valve entities of a Sonoff TRVZB (ZHA and Zigbee2MQTT)
- Two **designs**, a visual card editor, dark and light themes, usable with keyboard and screen reader
- All data stays in Home Assistant and survives restarts

More in [Using Valve Watch](https://github.com/Teejay39/Valve-Watch/blob/main/docs/usage.md) and [Card](https://github.com/Teejay39/Valve-Watch/blob/main/docs/cards.md).

## Installation

### Marketplace

The Marketplace is what HACS is called since Home Assistant 2026.11. Valve Watch is not in its list, so you add it as a **custom repository**:

1. Click the button below and confirm that you want to add the repository
2. Click **Install**
3. Restart Home Assistant

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Teejay39&repository=Valve-Watch&category=integration)

Without the button: in the Marketplace choose **Add from link** and enter `https://github.com/Teejay39/Valve-Watch`.
Before Home Assistant 2026.11: HACS → three dots (top right) → **Custom repositories**, the same address, category **Integration**.

### Manual

1. Copy `custom_components/valve_watch` to `/config/custom_components/valve_watch`
2. Restart Home Assistant

## Setup

1. **Settings → Devices & services → Add integration → Valve Watch** and choose language and card design
2. Select your thermostats. For each room check the detected *opening degree* and *closing degree* entities. A window contact and a battery sensor are optional.
3. Edit your dashboard → **Add card → Valve Watch**. All options are in the visual editor.

[Consumption and costs](https://github.com/Teejay39/Valve-Watch/blob/main/docs/usage.md#consumption) and [water and the yearly forecast](https://github.com/Teejay39/Valve-Watch/blob/main/docs/usage.md#water-and-yearly-forecast) need a few more details, which you can add whenever you like.

The card loads itself, no dashboard resource needs to be added. After an update, open pages (for example a wall tablet) show **New version available** with a **Reload** button on every card. One tap reloads the page and updates all cards.

## Design

Click an image to see it large. Choose the design in the [settings](#settings), or for a single card with `design:` in the card editor.

### Classic

The default: a compact list with one bar per room.

<p align="center">
  <a href="https://github.com/Teejay39/Valve-Watch/blob/main/docs/images/card-classic-light.png"><img src="docs/images/card-classic-light.png" alt="Classic design, light theme" width="240"></a>
  <a href="https://github.com/Teejay39/Valve-Watch/blob/main/docs/images/card-classic-dark.png"><img src="docs/images/card-classic-dark.png" alt="Classic design, dark theme" width="240"></a>
</p>

### Modern

Every room is a tile with a colored edge: red for a warning, orange for heating, green for a closed valve, grey for off. The state of the house is at the top, and a wide card shows two columns.

<p align="center">
  <a href="https://github.com/Teejay39/Valve-Watch/blob/main/docs/images/card-modern-light.png"><img src="docs/images/card-modern-light.png" alt="Modern design, light theme" width="240"></a>
  <a href="https://github.com/Teejay39/Valve-Watch/blob/main/docs/images/card-modern-dark.png"><img src="docs/images/card-modern-dark.png" alt="Modern design, dark theme" width="240"></a>
</p>

## Card options

All options of `custom:valve-watch-card` are also in the visual editor.

| Option | Default | Meaning |
| --- | --- | --- |
| `title` | Valve Watch | Heading of the card |
| `design` | `auto` | `auto` (as in the settings), `classic` or `modern` |
| `show_usage` | `true` | Show the tabs **Consumption**, **Water** and **Year** |
| `view` | `now` | Tab the card starts with: `now`, `usage`, `water` or `year` |
| `show_timeline` | `true` | History of the valve in the details of a room |
| `hours` | `24` | Length of the timeline in hours (6 to 72) |
| `sort` | `default` | `default` (as chosen on the card), `room`, `manual` (your own order), `valve` (most open first) or `name` |
| `entity` | found automatically | The *Heating rooms* sensor, only needed if the card does not find it |

YAML examples, sorting and the page for the meter readings are described in [Card](https://github.com/Teejay39/Valve-Watch/blob/main/docs/cards.md).

## Settings

**Settings → Devices & services → Valve Watch → Configure** opens a menu. **OK** saves a category and brings you back to the menu, **Done** closes it.

### General

| Setting | Default | Meaning |
| --- | --- | --- |
| Language | Automatic | Card and notifications: automatic (same as Home Assistant), Deutsch or English |
| Card design | Classic | **Classic** or **Modern**, see [Design](#design) |

### Notifications

| Setting | Default | Meaning |
| --- | --- | --- |
| Send the weekly report to | none | Pick your phone from the list, or type your own notify action. Empty = no report |
| Weekday | Sunday | Day the report is sent |
| Time | 18:00 | Time the report is sent |
| Send the meter reminder to | none | Notify action for the reminder to read the meters. Empty = no reminder |
| Day of the month | 1 | 1 to 28. The reminder also comes on 31 December |
| Time | 18:00 | Time the reminder is sent |

### Rooms

Pick other thermostats or change the entities of a room.

### Radiator sizes

One room after the other: width, height and type, or the power in W. Without a size, 1000 W is assumed.

### Warnings and limits

| Setting | Default | Meaning |
| --- | --- | --- |
| Valve opening that counts as heating | 1 % | Below this a room is not counted as heating |
| Window open and valve open: warn after | 5 min | |
| Target reached but valve still open: warn after | 20 min | |
| Heating without temperature rise: warn after | 3 h | |
| … if the rise is less than | 0.3 °C | |
| Battery low at | 20 % | |

### Costs and weather

| Setting | Default | Meaning |
| --- | --- | --- |
| Price per kWh | empty | The usage part on your heating bill |
| Fixed costs per year | empty | |
| Outdoor temperature | none | Sensor or weather entity, for the weather adjusted comparison |
| Heat meter | none | Energy sensor, if your meter is read automatically |

### New prices from a date

| Setting | Default | Meaning |
| --- | --- | --- |
| Valid from | empty | First day of the new prices |
| Price per kWh, fixed costs, water prices | empty | Only what changes. Without any price the entry for that day is removed |

### Water

| Setting | Default | Meaning |
| --- | --- | --- |
| Show water | off | Adds the **Water** tab |
| Price per m³ of water | empty | Including waste water |
| Heating the warm water, per m³ | empty | Added to the water price for warm water |
| Fixed water costs per year | empty | |
| Warm and cold water meter | none | Sensors, if the meters are read automatically |

### Yearly forecast

| Setting | Default | Meaning |
| --- | --- | --- |
| Advance payment per month | empty | Entering it adds the **Year** tab |
| New advance payment and its start | empty | If the payment changes during the year |
| Other costs per year | empty | Everything except heating and water |
| Last bill | empty | Date and readings of the heat, warm and cold water meters |

## More

- [Using Valve Watch](https://github.com/Teejay39/Valve-Watch/blob/main/docs/usage.md): how the valve position is calculated, consumption and costs, water and forecast, meter readings and photos, warnings, troubleshooting
- [Card](https://github.com/Teejay39/Valve-Watch/blob/main/docs/cards.md): YAML, sorting, meter readings, details of a room, wide cards
- [Entities and automations](https://github.com/Teejay39/Valve-Watch/blob/main/docs/reference.md): sensors and an example

## Contributing

See [CONTRIBUTING](https://github.com/Teejay39/Valve-Watch/blob/main/CONTRIBUTING.md). Ideas and bug reports are welcome.

## License

[MIT](https://github.com/Teejay39/Valve-Watch/blob/main/LICENSE)

---

*This integration was built with the help of [Claude](https://claude.ai) by Anthropic.*
