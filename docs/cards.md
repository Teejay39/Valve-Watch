# Card

[← Back to the README](https://github.com/Teejay39/Valve-Watch/blob/main/README.md)

## YAML

```yaml
type: custom:valve-watch-card
title: Heating        # leave empty ("") for the default title
design: auto          # auto = as in the settings, classic or modern
show_timeline: true   # history in the details of a room
hours: 24             # 6 to 72
sort: default         # default (chosen on the card), room, manual, valve or name
show_usage: true      # the tabs Consumption, Water and Year
view: now             # start with now, usage, water or year
```

## Sorting

With `sort: default` the card has a sorting button: by room (default), your own order, as set up, by valve opening or by name. The choice is stored by the integration and applies to every device and every Valve Watch card with `sort: default`. A fixed `sort` in the card options hides the button.

By room uses the area of the thermostat (or of its device). Radiators of the same area share a box; radiators without an area come last.

## Meter readings

The button **Meter readings** opens all meters on one page: type the readings, add photos if you like and press **Save** once. Empty fields stay as they are. The button turns orange when a meter has no recent reading (same rule as the meter reminder). The list of all readings and photos is at the bottom of that page. With `show_usage: false` the tabs and the button are hidden.

All options are also in the visual editor and are listed in the [README](https://github.com/Teejay39/Valve-Watch/blob/main/README.md#card-options).

## Details of a room

Tap a radiator to see what the thermostat says, how the valve value came about, both angles, the heating time, battery and window state, the active warnings and the history of the valve. Hover over a bar of the timeline for the time and the average opening. The card can be used with keyboard and screen reader.

## Wide cards

The **Modern** design shows the rooms in two columns on a card of about 700 px and more. **Classic** stays a single list.

<p align="center"><img src="images/card-modern-wide.png" alt="Modern design on a wide card" width="720"></p>
<p align="center"><img src="images/card-classic-wide.png" alt="Classic design on a wide card" width="720"></p>

<sub>The screenshots show invented sample data.</sub>
