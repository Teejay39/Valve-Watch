# Valve Watch

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="custom_components/valve_watch/brand/dark_logo.png">
  <img alt="Valve Watch" src="custom_components/valve_watch/brand/logo.png">
</picture>

A card and integration for Home Assistant that shows how much each radiator **really** heats.
If you drive Sonoff TRVZB valves with your own controller, the thermostat often says *idle* while the valve is still
partly open. Valve Watch works out the real valve position per room, counts the heating time, warns you when something looks wrong and shows how much heat every room uses, in kWh and, if you like, in euros.
It can also keep track of your water meters and tell you early whether the yearly utility bill will ask for more money.
The card is available in **English and German**.

<p align="center"><img src="docs/images/designs.gif" alt="The Valve Watch card: Classic, Modern and the Consumption view" width="400"></p>

## Features

- **Real valve opening per room**, next to what the thermostat says
- **Heating while idle** badge for rooms that heat without the thermostat showing it
- **Short list:** one line per radiator, with a second line only when something needs your attention
- **Sorting in the card:** by room (the areas of Home Assistant), by dragging radiators yourself, by valve opening or by name, the same on every device
- **One place for all meter readings:** the button **Meter readings** turns orange when a reading is due
- **Timeline** of the last 24 hours in the details of a room, with hidden heating in purple
- **Heating time** for today, this week and this month, kept across restarts
- **Consumption per room** and for the whole home: weighted by valve opening and radiator size, compared with last week and last month, also weather adjusted
- **Heating costs** from your price per kWh, calibrated with the readings of your heat meter
- **Water:** warm and cold water meters with use and cost (optional)
- **Yearly forecast:** expected bill against your advance payments, before the bill arrives (optional)
- **Reading log:** every meter reading with date and time, to save as a CSV file
- **Weekly report** as a notification, with hints where to look
- **Meter reminder** once a month and on 31 December
- **Photos of the meters**, saved with date and time next to the reading
- **Price changes** from a date on, so that old months stay right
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
2. Choose language and card design. Both are preset.
3. Select your thermostats. For each room check the detected *opening degree* and *closing degree* entities.
   A window contact and a battery sensor are optional.
4. Edit your dashboard → **Add card → Valve Watch**

The card loads itself, you do not have to add a dashboard resource. Valve Watch keeps one small entry (a `data:` address) under **Settings → Dashboards → ⋮ → Resources**, so that the card also appears on a dashboard opened while Home Assistant is still starting. Leave it there; deleting the integration removes it. After an update, open dashboards reload by themselves.

## Consumption and costs

The **Consumption** tab of the card shows the heating.

<p align="center">
  <a href="docs/images/card-usage-light.png"><img src="docs/images/card-usage-light.png" alt="Consumption view, light theme" width="360"></a>
  <a href="docs/images/card-usage-dark.png"><img src="docs/images/card-usage-dark.png" alt="Consumption view, dark theme" width="360"></a>
</p>

<p align="center"><sub>The screenshots show invented sample data.</sub></p>

1. **Configure → Radiator sizes:** width, height and type of every radiator, or its power from the data sheet.
2. **Configure → Costs and weather:** your price per kWh, and an outdoor temperature for the weather adjusted comparison.
3. Type the reading of your heat meter into the card, again after a few days of heating, and from then on whenever you like.

Without meter readings the kWh are a rough estimate. How it works is in [Consumption](https://github.com/Teejay39/Valve-Watch/blob/main/docs/usage.md#consumption).

## Water and yearly forecast

<p align="center">
  <a href="docs/images/card-water-light.png"><img src="docs/images/card-water-light.png" alt="Water view, light theme" width="360"></a>
  <a href="docs/images/card-water-dark.png"><img src="docs/images/card-water-dark.png" alt="Water view, dark theme" width="360"></a>
</p>
<p align="center">
  <a href="docs/images/card-year-light.png"><img src="docs/images/card-year-light.png" alt="Forecast view, light theme" width="360"></a>
  <a href="docs/images/card-year-dark.png"><img src="docs/images/card-year-dark.png" alt="Forecast view, dark theme" width="360"></a>
</p>

<p align="center"><sub>The screenshots show invented sample data.</sub></p>

Both tabs are off until you set them up:

1. **Configure → Water:** switch it on and enter the price per m³ of water (with waste water), what heating the warm water costs per m³ and the fixed water costs.
2. **Configure → Yearly forecast:** your monthly advance payment, the other costs on your bill and, from your last bill, the meter readings with the day they were read.
3. Type today's readings into the card.

The readings of your last bill let the forecast start right away. Details are in [Water and forecast](https://github.com/Teejay39/Valve-Watch/blob/main/docs/usage.md#water-and-yearly-forecast).

## Design

Click an image to see it large. Choose the design under **Configure → General**, or for a single card with `design:` in the card editor. All screenshots show invented sample data.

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

### Sorting and meter readings

Tap the sorting button on the card to order the radiators **by room** or **by hand**: choose *My order*, drag the handles with mouse or finger (or use the arrow keys) and tap **Done**. The order is kept by the integration, so phone and computer show the same. **Meter readings** opens all meters on one page, with photos and one Save button.

<p align="center">
  <a href="docs/images/card-sort-light.png"><img src="docs/images/card-sort-light.png" alt="Moving radiators, light theme" width="360"></a>
  <a href="docs/images/card-sort-dark.png"><img src="docs/images/card-sort-dark.png" alt="Moving radiators, dark theme" width="360"></a>
</p>
<p align="center">
  <a href="docs/images/card-meters-light.png"><img src="docs/images/card-meters-light.png" alt="Meter readings, light theme" width="360"></a>
  <a href="docs/images/card-meters-dark.png"><img src="docs/images/card-meters-dark.png" alt="Meter readings, dark theme" width="360"></a>
</p>

<sub>The screenshots show invented sample data.</sub>

## Card options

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

YAML examples are in [Card](https://github.com/Teejay39/Valve-Watch/blob/main/docs/cards.md).

## Settings

**Settings → Devices & services → Valve Watch → Configure** opens a menu. **OK** saves a category and brings you back to the menu, **Done** closes it.

### General

| Setting | Default | Meaning |
| --- | --- | --- |
| Language | Automatic | Card and weekly report: automatic (same as Home Assistant), Deutsch or English |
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

- [Using Valve Watch](https://github.com/Teejay39/Valve-Watch/blob/main/docs/usage.md): how the valve position is calculated, warnings, limits of the values
- [Card](https://github.com/Teejay39/Valve-Watch/blob/main/docs/cards.md): YAML, details view, wide cards
- [Entities and automations](https://github.com/Teejay39/Valve-Watch/blob/main/docs/reference.md)

## Contributing

See [CONTRIBUTING](https://github.com/Teejay39/Valve-Watch/blob/main/CONTRIBUTING.md). Ideas and bug reports are welcome.

## License

[MIT](https://github.com/Teejay39/Valve-Watch/blob/main/LICENSE)

---

*This integration was built with the help of [Claude](https://claude.ai) by Anthropic.*
