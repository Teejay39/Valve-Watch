"""Constants for Valve Watch."""

from __future__ import annotations

DOMAIN = "valve_watch"
VERSION = "0.2.0"

# Config / options keys
CONF_ROOMS = "rooms"
CONF_CLIMATES = "climates"
CONF_NAME = "name"
CONF_CLIMATE = "climate"
CONF_OPEN = "open_entity"
CONF_CLOSE = "close_entity"
CONF_WINDOW = "window_entity"
CONF_BATTERY = "battery_entity"

OPT_MIN_PCT = "min_pct"
OPT_WINDOW_MINUTES = "window_minutes"
OPT_STUCK_MINUTES = "stuck_minutes"
OPT_NO_RISE_HOURS = "no_rise_hours"
OPT_NO_RISE_DELTA = "no_rise_delta"
OPT_BATTERY_LOW = "battery_low"

OPT_CARD_DESIGN = "card_design"
CARD_DESIGNS = ("classic", "modern")  # look of the dashboard card
DEFAULT_CARD_DESIGN = "classic"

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
