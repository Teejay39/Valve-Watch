# Changelog

## 0.1.0

- **New:** First version of Valve Watch.
- **New:** The real valve opening per room: the opening degree while the thermostat heats, `100 - closing degree` while it is idle, 0 % while it is off. Rooms that heat although the thermostat says idle are marked as **heating while idle**.
- **New:** Heating time per room for today, this week and this month, and the hidden heating time today. The counters survive restarts.
- **New:** Warnings: window open with an open valve, target reached but valve still open, long heating without a temperature rise, battery low, thermostat offline.
- **New:** Dashboard card with a 24 hour timeline per room, a detail view, English and German texts, dark and light themes and a visual editor.
- **New:** The setup dialog finds the valve entities of a Sonoff TRVZB by itself (ZHA and Zigbee2MQTT, English and German entity names).
- **New:** Icon and logos, and the integration declares that it is set up from the UI only.
