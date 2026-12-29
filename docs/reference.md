# Entities and automations

[← Back to the README](https://github.com/Teejay39/Valve-Watch/blob/main/README.md)

## Entities

For every room:

| Entity | Meaning |
| --- | --- |
| `sensor.<room>_valve_actual` | Real valve opening in %. Attributes show the source, both angles, thermostat state and temperatures |
| `sensor.<room>_heating_time_today` / `_week` / `_month` | Heating time in minutes |
| `sensor.<room>_heating_while_idle_today` | Heating while idle today, in minutes. Installations from before 0.7.2 keep `_hidden_heating_today` |
| `sensor.<room>_heating_energy_today` | Estimated energy today in kWh |
| `binary_sensor.<room>_really_heating` | On while the valve is open |
| `binary_sensor.<room>_heating_while_idle` | On while the valve is open although the thermostat says idle |
| `binary_sensor.<room>_warning` | On while the room has a warning. Attributes `reasons` and `since` |

For the whole house:

| Entity | Meaning |
| --- | --- |
| `sensor.valve_watch_heating_rooms` | Number of rooms that really heat |
| `sensor.valve_watch_warnings` | Number of active warnings, with the rooms as attributes |
| `sensor.valve_watch_heating_energy_today` / `_this_month` | Estimated energy of all rooms in kWh |
| `sensor.valve_watch_heating_energy_total` | Running total that only goes up, usable in the energy dashboard. It is an estimate and is not corrected afterwards, so it can differ from the card |
| `sensor.valve_watch_heating_cost_this_month` | Cost this month without fixed costs, unknown until a price is entered |
| `number.valve_watch_heat_meter_reading` | Last meter reading; setting a value records a new one |
| `button.valve_watch_delete_last_meter_reading` | Removes the last reading |
| `number.valve_watch_warm_water_meter_reading` / `cold_water_...` | Water meter readings, only with water switched on |
| `button.valve_watch_delete_last_warm_water_reading` / `..._cold_water_...` | Removes the last water reading |
| `sensor.valve_watch_expected_additional_payment` | Forecast of the yearly bill, only with an advance payment entered |

The exact IDs depend on your language and the room names, check **Settings → Devices & services → Valve Watch**. Valve Watch adds no services.

## Automation example

A notification when a room has had a warning for 10 minutes (room and phone are examples):

```yaml
alias: Radiator warning in the office
triggers:
  - trigger: state
    entity_id: binary_sensor.office_warning
    to: "on"
    for: "00:10:00"
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: Valve Watch
      message: "Office: {{ state_attr('binary_sensor.office_warning', 'reasons') | join(', ') }}"
```
