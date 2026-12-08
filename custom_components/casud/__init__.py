import hmac
from pathlib import Path
import voluptuous as vol
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import SOURCE_IMPORT
from homeassistant.helpers import config_validation as cv
from .coordinator import Coordinator
from .model import ical

DOMAIN = "casud"
PLATFORMS = ["sensor", "calendar"]
CONFIG_SCHEMA = vol.Schema({vol.Optional(DOMAIN): vol.Schema({vol.Required("sector"): cv.string})}, extra=vol.ALLOW_EXTRA)


class CalendarView(HomeAssistantView):
    url = "/api/casud/ical/{token}.ics"
    name = "api:casud:ical"
    requires_auth = False

    def __init__(self, hass):
        self.hass = hass

    async def get(self, request, token):
        if len(token) != 64:
            raise web.HTTPNotFound()
        for coordinator, secret in self.hass.data.get(DOMAIN, {}).values():
            if secret and hmac.compare_digest(token, secret) and coordinator.data:
                return web.Response(text=ical(coordinator.data), content_type="text/calendar",
                                    headers={"Cache-Control": "private, max-age=900", "X-Robots-Tag": "noindex, nofollow",
                                             "Content-Disposition": 'inline; filename="casud.ics"'})
        raise web.HTTPNotFound()


async def async_setup(hass, config):
    hass.data.setdefault(DOMAIN, {})
    hass.http.register_view(CalendarView(hass))
    if DOMAIN in config and not hass.config_entries.async_entries(DOMAIN):
        hass.async_create_task(hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_IMPORT}, data=config[DOMAIN]))
    return True


async def async_setup_entry(hass, entry):
    coordinator = Coordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    token_path = Path(hass.config.path("casud_data", "ics_token"))
    def load_token():
        if not token_path.is_file():
            return None
        token = token_path.read_text().strip()
        return token if len(token) == 64 and all(c in "0123456789abcdef" for c in token) else None
    token = await hass.async_add_executor_job(load_token)
    entry.runtime_data = coordinator
    hass.data[DOMAIN][entry.entry_id] = (coordinator, token)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
        return True
    return False

