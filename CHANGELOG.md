# Changelog

## 0.1.0

- First version.
- **Real valve opening per room**: opening degree while the thermostat heats, `100 - closing degree` while it is idle, 0 while it is off.
- **"Heating while idle"** detection for setups with their own valve controller.
- Heating time per room (today, week, month) and hidden heating time today, kept across restarts.
- Warnings: window open with open valve, target reached but valve still open, long heating without temperature rise, battery low, thermostat offline.
- Dashboard card with 24 h valve timeline, detail view, German and English, visual editor.
- Setup dialog detects the valve entities of a Sonoff TRVZB automatically (ZHA and Zigbee2MQTT, English and German entity names).
