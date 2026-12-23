# Card

[← Back to the README](https://github.com/Teejay39/Valve-Watch/blob/main/README.md)

## YAML

```yaml
type: custom:valve-watch-card
title: Heating        # leave empty ("") for the default title
design: auto          # auto = as in the settings, classic or modern
show_timeline: true
hours: 24             # 6 to 72
sort: valve           # default, valve or name
show_usage: true      # the tabs Consumption, Water and Year
view: now             # start with now, usage, water or year
```

All options are also in the visual editor and are listed in the [README](https://github.com/Teejay39/Valve-Watch/blob/main/README.md#card-options).

## Details of a room

Tap a room to see what the thermostat says, how the valve value came about, both angles, the heating time, battery and window state and the active warnings. Hover over a bar of the timeline for the time and the average opening. The card can be used with keyboard and screen reader.

## Wide cards

The **Modern** design shows the rooms in two columns on a card of about 700 px and more. **Classic** stays a single list.

<p align="center"><img src="images/card-modern-wide.png" alt="Modern design on a wide card" width="720"></p>
<p align="center"><img src="images/card-classic-wide.png" alt="Classic design on a wide card" width="720"></p>

<sub>The screenshots show invented sample data.</sub>
