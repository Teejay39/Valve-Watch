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
