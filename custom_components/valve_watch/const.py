"""Constants for Valve Watch."""

from __future__ import annotations

DOMAIN = "valve_watch"
VERSION = "0.7.0"

# Config / options keys
CONF_ROOMS = "rooms"
CONF_CLIMATES = "climates"
CONF_NAME = "name"
CONF_CLIMATE = "climate"
CONF_OPEN = "open_entity"
CONF_CLOSE = "close_entity"
CONF_WINDOW = "window_entity"
CONF_BATTERY = "battery_entity"
# Size of the radiator of a room (all optional)
CONF_WIDTH = "width_cm"
CONF_HEIGHT = "height_cm"
CONF_TYPE = "radiator_type"
CONF_POWER = "power_w"
SIZE_KEYS = (CONF_WIDTH, CONF_HEIGHT, CONF_TYPE, CONF_POWER)

# Consumption and costs
OPT_PRICE = "price_ct"
OPT_FIXED = "fixed_per_year"
OPT_OUTDOOR = "outdoor_entity"
OPT_METER = "meter_entity"
OPT_REPORT_TARGET = "report_notify"
OPT_REPORT_DAY = "report_day"
OPT_REPORT_TIME = "report_time"
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DEFAULT_REPORT_DAY = "sun"
DEFAULT_REPORT_TIME = "18:00:00"

# Water, off until switched on. Prices per cubic metre.
OPT_WATER = "water"
OPT_WATER_PRICE = "water_price"  # fresh and waste water, for both meters
OPT_WARMING_PRICE = "warming_price"  # heating the warm water, on top
OPT_WATER_FIXED = "water_fixed_per_year"
OPT_WARM_ENTITY = "water_warm_entity"
OPT_COLD_ENTITY = "water_cold_entity"

# Prices that change on a date, e.g. with the next utility bill. The options above apply until
# the first change; each change holds only the prices that are different from that day on.
OPT_PRICE_CHANGES = "price_changes"
CONF_VALID_FROM = "valid_from"
PRICE_KEYS = (OPT_PRICE, OPT_FIXED, OPT_WATER_PRICE, OPT_WARMING_PRICE, OPT_WATER_FIXED)

# Reminder to read the meters, once a month and on 31 December
OPT_REMINDER_TARGET = "reminder_notify"
OPT_REMINDER_DAY = "reminder_day"
OPT_REMINDER_TIME = "reminder_time"
DEFAULT_REMINDER_DAY = 1
DEFAULT_REMINDER_TIME = "18:00:00"
REMINDER_DONE_DAYS = 3  # a reading this recent makes the monthly reminder unnecessary

# Photos of the meters. Not below /config/www, which is readable without a login.
PHOTO_DIR = f"{DOMAIN}_photos"
MAX_PHOTO_BYTES = 15 * 1024 * 1024
MAX_PHOTOS_PER_READING = 5

# Forecast of the yearly utility bill, off until an advance payment is entered
OPT_ADVANCE = "advance_monthly"
OPT_ADVANCE_NEW = "advance_new"
OPT_ADVANCE_FROM = "advance_new_from"
OPT_OTHER_COSTS = "other_costs_per_year"
OPT_BILL_DATE = "bill_date"
OPT_BILL_HEAT = "bill_heat"
OPT_BILL_WARM = "bill_warm"
OPT_BILL_COLD = "bill_cold"

OPT_MIN_PCT = "min_pct"
OPT_WINDOW_MINUTES = "window_minutes"
OPT_STUCK_MINUTES = "stuck_minutes"
OPT_NO_RISE_HOURS = "no_rise_hours"
OPT_NO_RISE_DELTA = "no_rise_delta"
OPT_BATTERY_LOW = "battery_low"

OPT_LANGUAGE = "language"
LANGUAGES = ("auto", "de", "en")  # of the card and the notifications, auto = as in Home Assistant
DEFAULT_LANGUAGE = "auto"

OPT_CARD_DESIGN = "card_design"
CARD_DESIGNS = ("classic", "modern")  # look of the dashboard card
DEFAULT_CARD_DESIGN = "classic"

# Order of the radiators in the card: by area, dragged by hand, as set up, most open first, by name
CARD_SORTS = ("room", "manual", "setup", "valve", "name")
DEFAULT_CARD_SORT = "room"

DEFAULT_OPTIONS: dict[str, float] = {
    OPT_MIN_PCT: 1,
    OPT_WINDOW_MINUTES: 5,
    OPT_STUCK_MINUTES: 20,
    OPT_NO_RISE_HOURS: 3,
    OPT_NO_RISE_DELTA: 0.3,
    OPT_BATTERY_LOW: 20,
}

# Warning codes (also used as translation keys in the card)
WARN_WINDOW = "window_open"
WARN_STUCK = "controller_stuck"
WARN_NO_RISE = "no_rise"
WARN_BATTERY = "battery_low"
WARN_OFFLINE = "offline"

FRONTEND_URL = f"/{DOMAIN}_static/valve-watch-card.js"
# Below /api/ because the service worker of Home Assistant never caches anything there
LOADER_URL = f"/api/{DOMAIN}/card.js"
