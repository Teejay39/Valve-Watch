# Using Valve Watch

[← Back to the README](https://github.com/Teejay39/Valve-Watch/blob/main/README.md)

## How the real valve position is calculated

Sonoff TRVZB valves driven by your own controller are set through `valve_opening_degree` and `valve_closing_degree`.

| Thermostat | Real opening |
| --- | --- |
| heating | `valve_opening_degree` |
| idle | `100 − valve_closing_degree` |
| off | 0 % |

A room counts as **heating while idle** when the valve is open although the thermostat says idle. That is exactly the case that the thermostat's own display hides.

## Heating time

Heating time is counted per room for today, this week and this month, and how much of it was hidden. The counters survive restarts and also exist as [sensors](https://github.com/Teejay39/Valve-Watch/blob/main/docs/reference.md).

## Consumption

**What is measured.** For every room Valve Watch adds up *valve opening × radiator power × time*. A valve that is 20 % open counts a fifth of a fully open one, and a large radiator counts more than a small one. Without a size a radiator counts with 1000 W.

**What a kWh is.** This sum says how the heat splits between rooms and days, not how many kWh it really was: that depends on the temperature of the heating water. Two readings of your heat meter fix this. The kWh measured between them are shared over the rooms, and the factor found is used until the next reading. Before that a rough factor is used and the card marks the values with ≈.

**Meter readings.** Type the reading into the card, or set `number.valve_watch_heat_meter_reading`. A reading lower than the last one is refused; **Delete last meter reading** takes back a typo. If Home Assistant can read your meter, choose its energy sensor under **Configure → Costs and weather** and Valve Watch takes over the reading once a day.

**Comparisons.** The current week or month is compared with the same days of the one before, only finished days. *Weather adjusted* divides by the degree days (20 °C inside, days below 15 °C outside).

**Costs** are kWh × your price per kWh. Fixed costs do not depend on how much you heat and are only shown next to the month.

**Limits.**

- A meter covers the whole home. The heat of a radiator without a smart valve is shared over the other rooms. Hot water does not belong into the reading.
- Valve opening and heat output are not strictly proportional, so the split between rooms is an estimate.
- Time in which Home Assistant did not run is missing and raises the factor of that stretch.
- The history starts with version 0.3.0 and is kept for about two years.

## Warnings

- Window open while the valve is open
- Target temperature reached but the valve stays open (your controller does not react)
- Heating for hours without a temperature rise
- Battery low
- Thermostat unreachable

The limits are set under **Configure → Warnings and limits**, see [Settings](https://github.com/Teejay39/Valve-Watch/blob/main/README.md#settings).

## Good to know

- Heating time is counted while Home Assistant runs. Gaps longer than 15 minutes (restart, outage) are not counted.
- The Sonoff TRVZB does not report where the motor really stands, so the result is the position that was commanded.
- The timeline needs the history of the sensors (recorder). Without it the timeline is simply hidden.
