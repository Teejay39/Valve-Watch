"""Photos of the meters: what is accepted, and how the card sends and shows them.

Both addresses need a login, photos of a home are private.
"""

from __future__ import annotations

from http import HTTPStatus

from aiohttp import web

from homeassistant.components.http import KEY_HASS, HomeAssistantView

from .const import DOMAIN, MAX_PHOTO_BYTES

PHOTOS_URL = f"/api/{DOMAIN}/photos"


class PhotoError(Exception):
    """A photo that cannot be kept."""

    def __init__(self, code: str, status: int) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


def photo_extension(data: bytes) -> str | None:
    """File type by content, None for anything that is not a photo."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[4:8] == b"ftyp" and data[8:12] in (b"heic", b"heix", b"hevc", b"mif1"):
        return "heic"
    return None


def _coordinator(request: web.Request):
    entries = request.app[KEY_HASS].config_entries.async_loaded_entries(DOMAIN)
    return entries[0].runtime_data if entries else None


class PhotoUploadView(HomeAssistantView):
    """Add a photo to a reading: the file is the body, meter and time say which reading."""

    url = PHOTOS_URL
    name = f"api:{DOMAIN}:photos"

    async def post(self, request: web.Request) -> web.Response:
        coordinator = _coordinator(request)
        if coordinator is None:
            return self.json_message("not_loaded", HTTPStatus.SERVICE_UNAVAILABLE)
        if (request.content_length or 0) > MAX_PHOTO_BYTES:
            return self.json_message("too_big", HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        data = await request.read()
        if len(data) > MAX_PHOTO_BYTES:
            return self.json_message("too_big", HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        try:
            record = await coordinator.async_add_photo(
                request.query.get("meter", ""), request.query.get("ts", ""), data
            )
        except PhotoError as err:
            return self.json_message(err.code, err.status)
        return self.json(record)


class PhotosView(HomeAssistantView):
    """One stored photo, only if it belongs to a reading."""

    url = PHOTOS_URL + "/{name}"
    name = f"api:{DOMAIN}:photo"

    async def get(self, request: web.Request, name: str) -> web.StreamResponse:
        coordinator = _coordinator(request)
        if coordinator is None or name not in coordinator.ledger.photo_files():
            return self.json_message("not_found", HTTPStatus.NOT_FOUND)
        path = coordinator.photo_dir / name
        if not await request.app[KEY_HASS].async_add_executor_job(path.is_file):
            return self.json_message("not_found", HTTPStatus.NOT_FOUND)
        return web.FileResponse(path, headers={"Cache-Control": "private, max-age=86400"})
