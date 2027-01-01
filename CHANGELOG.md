# Changelog

## 0.7.3

- **New:** A meter reading that is far higher than the last one is no longer saved straight away. The card asks whether the decimal point is missing, offers the corrected value with one tap, and saves the typed one only if you confirm it.
- **Changed:** Entering such a value through the number entity is refused with a message. Confirm it on the card instead.

## 0.7.2

- **New:** The weekly report shows **Target held**: how much of the week each room was close to its target. Rooms under 90 % are named with their largest miss. A warm room only counts if its radiator heated it there; open windows and warming up after a raised target do not count. The data is collected from this update on.
- **Changed: a clearer weekly report.** Short blocks instead of one long text, and room names without "Heating" in front. Consumption and costs are in the title once two meter readings are entered. In the Android app it has bold headings and an orange radiator icon.
- **Changed:** A valve that is a little open while the thermostat says idle now counts as normal heating, because controllers often do that on purpose. The purple marking, "unnoticed" and the hint "check the closing degree" are gone from the card and the report, and the two entities have neutral names (their entity ids stay). A valve that keeps heating above the target is still reported as a warning.
- **Changed:** The yearly forecast is only in every fourth weekly report of a year (first one late in January). The card and the sensor show it all the time.
- **Changed:** Until two meter readings are entered, the report shows how the heat splits between the rooms in percent. The rough kWh and euros could be far off.

## 0.7.1

- **Changed:** Open pages no longer reload by themselves after an update. Every card shows **New version available** with a **Reload** button; one tap updates all cards. The button shows up from the next update on: pages still running 0.7.0 reload by themselves one last time.
- **Changed:** If the weekly report or the meter reminder cannot be put together or sent, the log now says which one it was, and the other one is still sent.
- **Fixed:** The description of the card in the card picker was always German. It now follows the language of Home Assistant.
- **Changed:** The installation guide uses the Marketplace, the new name of HACS since Home Assistant 2026.11, with a button that opens Valve Watch directly. The README is shorter and built like the one of Task Board; consumption, water and meter readings are explained in the guides.

## 0.7.0

- **Changed: a much tidier card.** Each radiator is one short line with temperature, target and valve opening. A second line only appears when it heats or something is wrong. The 24 hour history moved into the details: tap a radiator.
- **New: sorting on the card.** By room (now the default, using the areas of Home Assistant), your own order by dragging with mouse or finger, as set up, by valve opening or by name. The order is the same on all devices.
- **Changed: one place for all meter readings.** The new **Meter readings** button holds all meters, photos, one Save button and the list of all readings. It turns orange when a reading is due.
- **Changed: Consumption, Water and Year show results first.** Hints and explanations open with a tap.

## 0.6.0

- **New:** Meter reminder: a notification once a month and on 31 December that asks you to read the meters. Set it up under **Configure → Notifications**. It stays quiet if the readings were just entered.
- **New:** Photos of the meters: the camera button next to a meter field saves a photo with the reading, and **All meter readings** lets you add one later and look at it. Photos are kept unchanged on your Home Assistant and need a login.
- **New:** New prices from a date: enter the prices of your next bill under **Configure → New prices from a date**. Older days keep their old price.
- **Fixed:** Home Assistant no longer writes warnings that Valve Watch uses functions which stop working in 2027.

## 0.5.1

- **New: back to the menu.** After **OK** in a category you return to the settings menu and can open the next one, without opening the dialog again. Every category is saved right away. **Done** closes the dialog.

## 0.5.0

- **Changed: new settings menu, the same in all my integrations.** Task Board, Garage, Valve Watch and Lebensretter now share one structure. If you know one, you know them all. You find it under **Settings → Devices & services → Valve Watch → Configure**.
- **Changed:** The menu always starts with **General** and **Notifications**. After that come the categories only Valve Watch has: **Rooms**, **Radiator sizes**, **Warnings and limits**, **Costs and weather**, **Water**, **Yearly forecast**. Each category is saved on its own.
- **Changed:** Setting up the integration follows the same pattern everywhere: it only asks for what is needed, everything else can be changed later. All your existing settings are kept.
- **Changed:** The card design moved to **General**, the weekly report to **Notifications**.
- **New:** Choose the language of the card and the weekly report: automatic (same as Home Assistant, as before), Deutsch or English.
- **New:** Language and card design can be chosen right when you add Valve Watch. Both are preset, so you can simply continue.

## 0.4.0

- **New:** A **Water** tab for your warm and cold water meters: use since the first reading, litres a day, expected use and cost per year. Switch it on under **Configure → Water**.
- **New:** A **Year** tab that shows before the utility bill arrives whether you will have to pay extra: heating, water and other costs against your advance payments. With the meter readings from your last bill it works right away (**Configure → Yearly forecast**). There is also a sensor for it, and a line in the weekly report.
- **New:** A list of all meter readings with date and time, also deleted ones, which you can save as a CSV file.
- **Changed:** The card option **Show tabs** (`show_usage`) now hides the Water and Year tabs as well.

## 0.3.1

- **Fixed:** After an update an open page often kept the old card: if you installed the update on another page of Home Assistant and then clicked around on the dashboard, every click postponed the reload. The page now reloads as soon as you change the page, or after a short pause on the dashboard. It still waits while you type, a dialog is open or you edit the dashboard. This works from the next update after this one, because the update to 0.3.1 is still handled by the old card.

## 0.3.0

- **New:** A **Consumption** tab in the card: energy today, this week and this month per room and for the whole home, a chart of the last 14 days and the comparison with last week or month, also weather adjusted. A valve that is only slightly open now counts less than a fully open one, and large radiators count more (**Configure → Radiator sizes**).
- **New:** Heating costs from your price per kWh, and the readings of your heat meter to turn the estimate into real kWh. Readings are typed into the card or taken from a meter sensor.
- **New:** A weekly report as a notification, and hints such as a room that heats mostly unnoticed.
- **New:** Sensors for energy and cost, a number to enter the meter reading and a button to delete the last one.

## 0.2.2

- **Fixed:** A dashboard opened or reloaded while Home Assistant was still starting showed "Configuration error" until you reloaded it. The card now appears by itself as soon as Valve Watch is ready. For this, Valve Watch adds one entry under **Settings → Dashboards → ⋮ → Resources** (a `data:` address); deleting the integration removes it. It takes effect from the second start after the update.

## 0.2.1

- **Fixed:** After a restart of Home Assistant, the history bars of an open dashboard could stay old for up to five minutes, or disappear for that long if the history was not ready yet. The card now loads the history again as soon as it reconnects, and retries every 5 seconds until that works.
- **Fixed:** The card now waits for Home Assistant to be ready before registering, so that older versions of Home Assistant cannot show "Configuration error" after opening a dashboard.

## 0.2.0

- **New:** A second card design, **Modern**: every room is its own tile with an icon and a colored edge (red: warning, purple: heating while idle, orange: heating, green: valve closed, grey: off). The state of the house stands at the top, and on a wide card the rooms stand in two columns.
- **New:** Choose the design under **Settings → Devices & services → Valve Watch → Configure → Card design**, or for a single card in the card editor (`design: auto`, `classic` or `modern`).
- **Changed:** The design you know is now called **Classic**. It looks the same as before and stays the default.

## 0.1.2

- **Changed:** The notice "There is a new version of this card." and its **Reload** button are gone. The card still notices an update in the background and reloads the page by itself once, when nobody is using it or editing the dashboard.
- **Changed:** The card reads its version from the address it was loaded from, so it can no longer get out of sync with the integration.

## 0.1.1

- **Fixed:** After an update you no longer have to reload the card by hand. The start page of Home Assistant, which browsers may keep, pointed at the old card file. It now points at a small loader that is never cached and always fetches the current card. Dashboards that stay open, such as a wall tablet, reload by themselves once Home Assistant is back, but not while someone is using the page, has a dialog open or is editing the dashboard. A **Reload** button only appears if that did not help. (The update to this version may need one last reload by hand, because the old card is still in the browser.)

## 0.1.0

- **New:** First version of Valve Watch.
- **New:** The real valve opening per room: the opening degree while the thermostat heats, `100 - closing degree` while it is idle, 0 % while it is off. Rooms that heat although the thermostat says idle are marked as **heating while idle**.
- **New:** Heating time per room for today, this week and this month, and the hidden heating time today. The counters survive restarts.
- **New:** Warnings: window open with an open valve, target reached but valve still open, long heating without a temperature rise, battery low, thermostat offline.
- **New:** Dashboard card with a 24 hour timeline per room, a detail view, English and German texts, dark and light themes and a visual editor.
- **New:** The setup dialog finds the valve entities of a Sonoff TRVZB by itself (ZHA and Zigbee2MQTT, English and German entity names).
- **New:** Icon and logos, and the integration declares that it is set up from the UI only.
