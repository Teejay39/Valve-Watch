"""Valve Watch - shows how much your radiators really heat."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
import hashlib
import logging
from pathlib import Path
from typing import Any

from aiohttp import web
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util, slugify

from .const import (
    CARD_SORTS,
    DEFAULT_REMINDER_DAY,
    DEFAULT_REMINDER_TIME,
    DEFAULT_LANGUAGE,
    DEFAULT_REPORT_DAY,
    DEFAULT_REPORT_TIME,
    DOMAIN,
    FRONTEND_URL,
    LOADER_URL,
    OPT_REMINDER_DAY,
    OPT_REMINDER_TARGET,
    OPT_REMINDER_TIME,
    OPT_LANGUAGE,
    OPT_REPORT_DAY,
    OPT_REPORT_TARGET,
    OPT_REPORT_TIME,
    VERSION,
    WEEKDAYS,
)
from .coordinator import ValveWatchCoordinator
from .entity import hub_fields
from .photos import PhotosView, PhotoUploadView
from .forecast import WATER_METERS
from .report import build_reminder, build_report, forecast_due
from .resource import async_add_resource, async_remove_resource

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["sensor", "binary_sensor", "number", "button"]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type ValveWatchConfigEntry = ConfigEntry[ValveWatchCoordinator]


def _file_hash(path: Path) -> str:
    """Short content hash, so that every change of the card gets a new address."""
    return hashlib.md5(path.read_bytes(), usedforsecurity=False).hexdigest()[:8]


class CardLoaderView(HomeAssistantView):
    """Tiny script with a fixed address that always loads the current card.

    Browsers may keep the start page of Home Assistant, including the script addresses in it.
    With the versioned card address in there, the old card would come back after an update.
    """

    url = LOADER_URL
    name = f"api:{DOMAIN}:card"
    requires_auth = False  # browsers load scripts without a login, like the card itself

    def __init__(self, card_url: str) -> None:
        """Remember the script that imports the card."""
        self._body = f'import "{card_url}";\n'

    async def get(self, request: web.Request) -> web.Response:
        """Return the loader, never to be cached."""
        return web.Response(text=self._body, content_type="text/javascript", headers={"Cache-Control": "no-store"})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/version"})
@callback
def ws_version(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Tell an open page which card version belongs to the running integration."""
    connection.send_result(msg["id"], {"version": VERSION})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/usage"})
@callback
def ws_usage(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Consumption data for the card."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        connection.send_error(msg["id"], "not_loaded", "Valve Watch is not set up")
        return
    connection.send_result(msg["id"], entries[0].runtime_data.usage())


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/readings"})
@callback
def ws_readings(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """The log of all meter readings."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        connection.send_error(msg["id"], "not_loaded", "Valve Watch is not set up")
        return
    connection.send_result(msg["id"], {"readings": entries[0].runtime_data.reading_log()})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/save_reading",
        vol.Required("meter"): vol.In(("heat", *WATER_METERS)),
        vol.Required("value"): vol.All(vol.Coerce(float), vol.Range(min=0, max=10_000_000)),
        vol.Optional("confirmed", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_save_reading(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """A reading typed into the card. A doubtful one is only saved once the user confirmed it."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        connection.send_error(msg["id"], "not_loaded", "Valve Watch is not set up")
        return
    coordinator = entries[0].runtime_data
    meter, value = msg["meter"], msg["value"]
    if meter != "heat" and not coordinator.water_enabled:
        connection.send_error(msg["id"], "not_found", "Water meters are switched off")
        return
    if not msg["confirmed"] and (found := coordinator.reading_doubt(meter, value)):
        connection.send_result(msg["id"], {"saved": False, "doubt": found})
        return
    if meter == "heat":
        await coordinator.async_add_reading(value, confirmed=True)
    else:
        await coordinator.async_add_water_reading(meter, value, confirmed=True)
    connection.send_result(msg["id"], {"saved": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_view",
        vol.Optional("sort"): vol.In(CARD_SORTS),
        vol.Optional("order"): vol.All([cv.string], vol.Length(max=200)),
    }
)
@websocket_api.async_response
async def ws_set_view(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """The card changed how the radiators are sorted."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        connection.send_error(msg["id"], "not_loaded", "Valve Watch is not set up")
        return
    await entries[0].runtime_data.async_set_card_view(msg.get("sort"), msg.get("order"))
    connection.send_result(msg["id"])


def _language(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> str:
    """Language of the notifications: as chosen in the settings, otherwise as in Home Assistant."""
    language = entry.options.get(OPT_LANGUAGE, DEFAULT_LANGUAGE)
    return hass.config.language if language == DEFAULT_LANGUAGE else language


def _is_android_app(hass: HomeAssistant, target: str) -> bool:
    """Whether the notify action belongs to a phone with the Android companion app."""
    return any(
        entry.data.get("os_name") == "Android" and target == f"notify.mobile_app_{slugify(entry.data.get('device_name', ''))}"
        for entry in hass.config_entries.async_entries("mobile_app")
    )


def _schedule_report(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> None:
    """Send the weekly report if a notify action is chosen."""
    target = entry.options.get(OPT_REPORT_TARGET)
    if not target:
        return
    day = entry.options.get(OPT_REPORT_DAY, DEFAULT_REPORT_DAY)
    at = dt_util.parse_time(entry.options.get(OPT_REPORT_TIME, DEFAULT_REPORT_TIME))

    async def send(now: datetime) -> None:
        if WEEKDAYS[now.weekday()] != day:
            return
        android = _is_android_app(hass, target)
        # orange radiator in front of the message, only the Android app knows these
        data = {"color": "#ea7a1f", "notification_icon": "mdi:radiator"} if android else None

        def build() -> tuple[str, str]:
            usage = entry.runtime_data.usage()
            return build_report(usage, _language(hass, entry), rich=android, forecast=forecast_due(now.date()))

        await _notify(hass, target, "Weekly report", build, data)

    entry.async_on_unload(async_track_time_change(hass, send, hour=at.hour, minute=at.minute, second=0))


async def _notify(
    hass: HomeAssistant,
    target: str,
    what: str,
    build: Callable[[], tuple[str, str] | None],
    data: dict[str, str] | None = None,
) -> None:
    """Build and send one notification. A failure is logged and never stops the others."""
    try:
        content = build()
        if content is None:
            return
        domain, _, service = target.partition(".")
        if not hass.services.has_service(domain, service):
            _LOGGER.warning("%s not sent, the action %s does not exist", what, target)
            return
        title, message = content
        payload: dict[str, Any] = {"title": title, "message": message}
        if data:
            payload["data"] = data
        await hass.services.async_call(domain, service, payload)
    except Exception:  # noqa: BLE001
        _LOGGER.exception("%s could not be sent", what)


def _schedule_reminder(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> None:
    """Ask for meter readings once a month and on 31 December, if a notify action is chosen."""
    target = entry.options.get(OPT_REMINDER_TARGET)
    if not target:
        return
    day = int(entry.options.get(OPT_REMINDER_DAY, DEFAULT_REMINDER_DAY))
    at = dt_util.parse_time(entry.options.get(OPT_REMINDER_TIME, DEFAULT_REMINDER_TIME))

    async def send(now: datetime) -> None:
        year_end = (now.month, now.day) == (12, 31)
        if now.day != day and not year_end:
            return

        def build() -> tuple[str, str] | None:
            meters = entry.runtime_data.meters_to_read(now)
            return build_reminder(meters, year_end, _language(hass, entry)) if meters else None

        await _notify(hass, target, "Meter reminder", build)

    entry.async_on_unload(async_track_time_change(hass, send, hour=at.hour, minute=at.minute, second=0))


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the dashboard card and load it into the frontend."""
    websocket_api.async_register_command(hass, ws_usage)
    websocket_api.async_register_command(hass, ws_readings)
    websocket_api.async_register_command(hass, ws_set_view)
    websocket_api.async_register_command(hass, ws_save_reading)
    http = getattr(hass, "http", None)
    if http is None:
        _LOGGER.debug("HTTP not available, dashboard card not registered")
        return True

    from homeassistant.components.frontend import add_extra_js_url

    card = Path(__file__).parent / "frontend" / "valve-watch-card.js"
    http.register_view(PhotoUploadView())
    http.register_view(PhotosView())
    await http.async_register_static_paths([StaticPathConfig(FRONTEND_URL, str(card), False)])
    digest = await hass.async_add_executor_job(_file_hash, card)
    http.register_view(CardLoaderView(f"{FRONTEND_URL}?v={VERSION}-{digest}"))
    add_extra_js_url(hass, LOADER_URL)
    websocket_api.async_register_command(hass, ws_version)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> bool:
    """Set up Valve Watch from a config entry."""
    coordinator = ValveWatchCoordinator(hass, entry)
    await coordinator.async_start()
    entry.runtime_data = coordinator

    # The overview device must exist before the room devices can point at it.
    hub = dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, **hub_fields(entry.entry_id))
    coordinator.hub_device_id = hub.id

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await async_add_resource(hass)
    _schedule_report(hass, entry)
    _schedule_reminder(hass, entry)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_shutdown()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> None:
    """The integration was deleted."""
    await async_remove_resource(hass)


async def _async_reload(hass: HomeAssistant, entry: ValveWatchConfigEntry) -> None:
    """Reload after the options changed."""
    await hass.config_entries.async_reload(entry.entry_id)
