# Using Valve Watch

[← Back to the README](https://github.com/Teejay39/Valve-Watch/blob/main/README.md)

## How the real valve position is calculated

Sonoff TRVZB valves driven by your own controller are set through `valve_opening_degree` and `valve_closing_degree`.

| Thermostat | Real opening |
| --- | --- |
| heating | `valve_opening_degree` |
| idle | `100 − valve_closing_degree` |
| off | 0 % |

A valve can stay a little open while the thermostat says idle, for example when your controller sets the closing degree below 100 % so that a room does not cool down and then heat up hard again. Valve Watch counts this as heating, because warm water flows. It is not a fault and gives no warning. A valve that stays open although the target is reached is still reported.

## Heating time

Heating time is counted per room for today, this week and this month, and how much of it while the thermostat said idle. The counters survive restarts and also exist as [sensors](https://github.com/Teejay39/Valve-Watch/blob/main/docs/reference.md).

## Target held

The weekly report shows how much of the last seven days each room was close to its target: at most 0.5 °C below and 1 °C above. Not counted are times with the thermostat off or the window open, up to three hours of warming up after the target was raised, and one hour after airing. A room that is too warm only counts if its radiator heated it there, so sun or a lowered target do not. Rooms appear once there are six hours of data.

The yearly forecast is added to every fourth report of a year, for the first time late in January.

## Consumption

The **Consumption** tab of the card shows the heating.

<p align="center">
  <a href="https://github.com/Teejay39/Valve-Watch/blob/main/docs/images/card-usage-light.png"><img src="images/card-usage-light.png" alt="Consumption view, light theme" width="360"></a>
  <a href="https://github.com/Teejay39/Valve-Watch/blob/main/docs/images/card-usage-dark.png"><img src="images/card-usage-dark.png" alt="Consumption view, dark theme" width="360"></a>
</p>

<p align="center"><sub>The screenshots show invented sample data.</sub></p>

1. **Configure → Radiator sizes:** width, height and type of every radiator, or its power from the data sheet.
2. **Configure → Costs and weather:** your price per kWh, and an outdoor temperature for the weather adjusted comparison.
3. Type the reading of your heat meter into the card, again after a few days of heating, and from then on whenever you like.

Without meter readings the kWh are a rough estimate.

**What is measured.** For every room Valve Watch adds up *valve opening × radiator power × time*. A valve that is 20 % open counts a fifth of a fully open one, and a large radiator counts more than a small one. Without a size a radiator counts with 1000 W.

**What a kWh is.** This sum says how the heat splits between rooms and days, not how many kWh it really was: that depends on the temperature of the heating water. Two readings of your heat meter fix this. The kWh measured between them are shared over the rooms, and the factor found is used until the next reading. Before that a rough factor is used and the card marks the values with ≈.

**Meter readings.** Type the reading on the card after tapping **Meter readings**, or set `number.valve_watch_heat_meter_reading`. A reading lower than the last one is refused; **Delete last meter reading** takes back a typo. A reading far higher than the last one (more than 500 kWh plus 200 kWh per day since then, for water 10 m³ plus 2 m³ per day) is not saved straight away: the card asks whether the decimal point is missing and saves it only after you confirm. The number entity refuses such a value. If Home Assistant can read your meter, choose its energy sensor under **Configure → Costs and weather** and Valve Watch takes over the reading once a day.

**Comparisons.** The current week or month is compared with the same days of the one before, only finished days. *Weather adjusted* divides by the degree days (20 °C inside, days below 15 °C outside).

**Costs** are kWh × your price per kWh, every day with the price that applied then. Fixed costs do not depend on how much you heat and are only shown next to the month.

**Limits.**

- The forecast only uses meter readings, not the estimate from the valves.
- A meter covers the whole home. The heat of a radiator without a smart valve is shared over the other rooms. Hot water does not belong into the reading.
- Valve opening and heat output are not strictly proportional, so the split between rooms is an estimate.
- Time in which Home Assistant did not run is missing and raises the factor of that stretch.
- The history starts with version 0.3.0 and is kept for about two years.

## Water and yearly forecast

<p align="center">
  <a href="https://github.com/Teejay39/Valve-Watch/blob/main/docs/images/card-water-light.png"><img src="images/card-water-light.png" alt="Water view, light theme" width="360"></a>
  <a href="https://github.com/Teejay39/Valve-Watch/blob/main/docs/images/card-water-dark.png"><img src="images/card-water-dark.png" alt="Water view, dark theme" width="360"></a>
</p>
<p align="center">
  <a href="https://github.com/Teejay39/Valve-Watch/blob/main/docs/images/card-year-light.png"><img src="images/card-year-light.png" alt="Forecast view, light theme" width="360"></a>
  <a href="https://github.com/Teejay39/Valve-Watch/blob/main/docs/images/card-year-dark.png"><img src="images/card-year-dark.png" alt="Forecast view, dark theme" width="360"></a>
</p>

<p align="center"><sub>The screenshots show invented sample data.</sub></p>

Both tabs are off until you set them up:

1. **Configure → Water:** switch it on and enter the price per m³ of water (with waste water), what heating the warm water costs per m³ and the fixed water costs.
2. **Configure → Yearly forecast:** your monthly advance payment, the other costs on your bill and, from your last bill, the meter readings with the day they were read.
3. Type today's readings into the card.

The readings of your last bill let the forecast start right away.

**Water.** A water meter only tells the total, so there is no split by room. The use is the difference between two readings; per day and per year it is scaled from that. A year is shown once the readings are at least 30 days apart. Warm water costs the water price plus the price for heating it.

**Forecast.** The **Year** tab adds up what the running calendar year will probably cost and subtracts your advance payments:

- **Heating:** the kWh between meter readings, scaled to a year with the usual monthly degree days (January counts far more than June), times your price, plus the fixed costs. The readings have to cover about a tenth of a heating year, which is some weeks in winter.
- **Water:** the use per year times the price, plus the fixed water costs.
- **Other costs:** the amount you entered.

It uses the newest reading and the oldest one of the last 400 days, so it keeps working after New Year. If you move the advance payment, enter the new amount and the month it starts. The sensor `sensor.valve_watch_expected_additional_payment` holds the result, negative for a credit.

## Meter readings log

**All meter readings** at the bottom of the **Meter readings** page lists every reading with date, time and source (typed, sensor or last bill). A deleted reading stays in the list, marked with the day it was deleted. **Save as file (CSV)** exports the list. Readings saved before version 0.4.0 are listed without a source; only heating readings existed then, and deleted ones are gone.

## Photos of the meters

On the **Meter readings** page, tap the camera button next to a meter field before saving, or use **Add photo** in the list of readings. The file is stored as it is, in the folder `valve_watch_photos` of your Home Assistant configuration, so it is part of your backups. It is only shown after a login and is not reachable under `/local/`. A photo added on a later day is marked with that day. Up to five photos per reading, 15 MB each. Removing the integration keeps the folder.

The log and the photos are your own record and are stored on your Home Assistant, so they do not prove anything by themselves. If it may come to a dispute, photograph the meter with its serial number and also send the photo to yourself or your landlord.

## Meter reminder

**Configure → Notifications** can send a notification on the chosen day of the month (1 to 28) and on 31 December. It names the meters that need a reading: heat, and with water switched on also warm and cold water. A meter with a reading from the last three days is left out, on 31 December only a reading of that day counts.

## New prices

The prices under **Costs and weather** and **Water** apply until the first change. Under **New prices from a date** enter the day from which new prices apply; empty fields stay as they are. The yearly forecast averages the prices over its year, for heating weighted by how much is usually heated in each month. Saving the same date again replaces the entry, saving it without a price removes it.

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

## Troubleshooting

**The card looks old after an update.** Restart Home Assistant after installing the update. Open dashboards then show **New version available**
on every card; tap **Reload**. If a card still looks old, reload the page with `Ctrl+Shift+R`
(in the mobile app: *Settings → Companion app → Debugging → Reset frontend cache*).

**There is an entry of Valve Watch under Settings → Dashboards → ⋮ → Resources.** Leave this small `data:` address there. With it the card also appears on a dashboard
that is opened while Home Assistant is still starting. Deleting the integration removes it.

**No notification arrives.** Choose your phone under **Settings → Devices & services → Valve Watch → Configure → Notifications**. The meter reminder stays quiet
if the meters were read in the last days, see [Meter reminder](#meter-reminder).
