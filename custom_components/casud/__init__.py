"""CASUD calendar and private iCalendar subscriptions."""
import hmac
import json
from pathlib import Path
import voluptuous as vol
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import SOURCE_IMPORT
from homeassistant.helpers import config_validation as cv
from .const import DOMAIN
from .coordinator import Coordinator
from .engine.model import ical
from .reminders import setup_reminders

PLATFORMS=["sensor","calendar","todo"]
CONFIG_SCHEMA=vol.Schema({vol.Optional(DOMAIN):vol.Schema({vol.Required("sector"):cv.string})},extra=vol.ALLOW_EXTRA)


class CalendarView(HomeAssistantView):
    url="/api/casud/ical/{token}.ics"
    name="api:casud:ical"
    requires_auth=False

    def __init__(self,hass):
        self.hass=hass

    async def get(self,request,token):
        if len(token)!=64:
            raise web.HTTPNotFound()
        for c in self.hass.data.get(DOMAIN,{}).values():
            if c.token and hmac.compare_digest(token,c.token) and c.data:
                body=ical(c.data,c.completions if c.opts["ics_completion"] else None,language=c.language)
                return web.Response(text=body,content_type="text/calendar",
                    headers={"Cache-Control":"private, max-age=900","X-Robots-Tag":"noindex, nofollow",
                             "Content-Disposition":'inline; filename="casud.ics"'})
        raise web.HTTPNotFound()


async def async_setup(hass,config):
    hass.data.setdefault(DOMAIN,{})
    hass.http.register_view(CalendarView(hass))
    if DOMAIN in config and not hass.config_entries.async_entries(DOMAIN):
        hass.async_create_task(hass.config_entries.flow.async_init(
            DOMAIN,context={"source":SOURCE_IMPORT},data=config[DOMAIN]))
    return True


async def async_setup_entry(hass,entry):
    if not entry.data.get("query"):
        # Optional migration file, written locally by the owner from the 0.2
        # collector configuration. Never include it in a repository or logs.
        def legacy():
            p=Path(hass.config.path("casud_data","legacy_location.json"))
            if not p.is_file():return None
            data=json.loads(p.read_text())
            if data.get("sector")!=entry.data["sector"]:return None
            if not all(data.get(k) for k in ("query","street","commune")):return None
            return ({k:data[k] for k in ("query","street","commune","sector","key","detail") if k in data},data.get("options",{}))
        data=await hass.async_add_executor_job(legacy)
        opts=dict(entry.options)
        if data:
            data,migration_options=data
            opts={**migration_options,**opts}
            data["legacy"]=True
            # Preserve the old entity IDs and subscription URL.
            hass.config_entries.async_update_entry(entry,data=data,unique_id=data.get("key") or entry.unique_id)
        if "ics_enabled" not in opts:
            def token_exists():
                return Path(hass.config.path("casud_data","ics_token")).is_file()
            if await hass.async_add_executor_job(token_exists):
                opts["ics_enabled"]=True
        if opts!=dict(entry.options):
            hass.config_entries.async_update_entry(entry,options=opts)
    c=Coordinator(hass,entry)
    await c.async_config_entry_first_refresh()
    entry.runtime_data=c
    hass.data[DOMAIN][entry.entry_id]=c
    await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    setup_reminders(hass,entry,c)
    return True


async def async_unload_entry(hass,entry):
    if await hass.config_entries.async_unload_platforms(entry,PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id,None)
        return True
    return False

