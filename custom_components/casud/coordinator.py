"""Refresh the official source at bounded intervals; preserve validated dates."""
import asyncio
import json
import logging
import secrets
from datetime import datetime, timedelta
from pathlib import Path
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.storage import Store
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from .const import DOMAIN, options
from .engine import source
from .engine.model import TZ, validate, health

LOGGER = logging.getLogger(__name__)


class Coordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry):
        super().__init__(hass,LOGGER,name="CASUD "+entry.data["sector"],config_entry=entry,
                         update_interval=timedelta(minutes=5))
        self.entry=entry
        self.path=Path(hass.config.path("casud_data",entry.entry_id,"schedule.json"))
        self.legacy_path=Path(hass.config.path("casud_data","schedule.json"))
        self.legacy=bool(entry.data.get("legacy")) or not entry.data.get("query")
        self.opts=options(entry)
        self.language="fr" if hass.config.language.startswith("fr") else "en"
        self.prefix="casud" if self.legacy else "casud_"+entry.data["sector"].lower().replace("-","_")+"_"+entry.entry_id[-6:].lower()
        self.device_info=DeviceInfo(identifiers={(DOMAIN,entry.entry_id)},name=entry.title,
                                    manufacturer="CASUD (public service)",model=entry.data["sector"],
                                    entry_type=DeviceEntryType.SERVICE)
        self.store=Store(hass,1,"casud."+entry.entry_id+".household",private=True,atomic_writes=True)
        self.household={"completion":{},"reminders":{}}
        self.completions=self.household["completion"]
        self.token=None
        self.error=None
        self.lock=asyncio.Lock()
        self._cache=None
        self._last_try=None
        self._force=bool(entry.data.get("query"))
        self._health=None

    async def _async_setup(self):
        def read():
            if self.path.is_file():
                return validate(json.loads(self.path.read_text()),self.entry.data["sector"])
            if self.legacy and self.legacy_path.is_file():
                old=validate(json.loads(self.legacy_path.read_text()),self.entry.data["sector"])
                if self.entry.data.get("query"):
                    source.write_json(self.path,old)
                return old
            return None
        try:
            self._cache=await self.hass.async_add_executor_job(read)
        except Exception as exc:
            self.error=type(exc).__name__
        self.household=await self.store.async_load() or {"completion":{},"reminders":{}}
        self.completions=self.household.setdefault("completion",{})
        if self.opts["ics_enabled"]:
            token=self.household.get("token")
            if not token and self.legacy:
                def load_legacy_token():
                    p=Path(self.hass.config.path("casud_data","ics_token"))
                    return p.read_text().strip() if p.is_file() else None
                token=await self.hass.async_add_executor_job(load_legacy_token)
            if not token or len(token)!=64 or any(c not in "0123456789abcdef" for c in token):
                token=secrets.token_hex(32)
            self.token=token
            if self.household.get("token")!=token:
                self.household["token"]=token
                await self.store.async_save(self.household)

    async def _async_update_data(self):
        now=datetime.now(TZ)
        old=self._cache
        try:
            if not self.entry.data.get("query"):
                # Legacy mode only: no address stored yet. Reconfigure to use
                # native fetching instead of the old external collector.
                def read_legacy():
                    return validate(json.loads(self.legacy_path.read_text()),self.entry.data["sector"])
                self._cache=await self.hass.async_add_executor_job(read_legacy)
                self.error=None
            else:
                interval=timedelta(hours=6 if now.month in (11,12,1) else 24)
                if self._force or self._last_try is None or now-self._last_try>=interval:
                    self._force=False
                    self._last_try=now
                    try:
                        result=await self.hass.async_add_executor_job(source.update,dict(self.entry.data),self.path)
                        self._cache=validate(result,self.entry.data["sector"])
                        self.error=None
                    except Exception as exc:
                        self.error=type(exc).__name__
                if self._cache is None or not self._cache.get("years"):
                    raise UpdateFailed("No validated official calendar")
            if not self._cache or not self._cache["years"]:
                raise UpdateFailed("No validated official calendar")
            state="error" if self.error else health(self._cache,now)
            if state!=self._health:
                await self._health_notice(state)
                self._health=state
            if old and old.get("revision") and old.get("revision")!=self._cache.get("revision"):
                await self._notice("changed","Calendar updated","Official collection dates have changed." if self.language=="en" else "Les dates officielles ont changé.")
            return self._cache
        except UpdateFailed:
            if old and old.get("years"):
                self.error="source_unavailable"
                return old
            raise
        except Exception as exc:
            self.error=type(exc).__name__
            if old and old.get("years"):
                return old
            raise UpdateFailed("CASUD source unavailable") from None

    async def _notice(self,key,title,message):
        if self.hass.services.has_service("persistent_notification","create"):
            await self.hass.services.async_call("persistent_notification","create",{
                "notification_id":f"casud_{self.entry.entry_id}_{key}",
                "title":"CASUD · "+title,"message":message},blocking=False)

    async def _health_notice(self,state):
        if state=="ok":
            if self.hass.services.has_service("persistent_notification","dismiss"):
                await self.hass.services.async_call("persistent_notification","dismiss",{
                    "notification_id":f"casud_{self.entry.entry_id}_health"},blocking=False)
        else:
            messages={
                "missing_next":("Next year's official calendar is not available yet.","Le calendrier officiel de l’année suivante n’est pas encore disponible."),
                "missing_current":("No validated calendar for this year.","Aucun calendrier validé pour cette année."),
                "stale":("The source has not been verified recently.","La source n’a pas été vérifiée récemment."),
                "error":("Source verification failed. Last valid dates are retained.","Échec de vérification. Les dernières dates valides sont conservées."),
            }
            en,fr=messages.get(state,("Check the source.","Vérifier la source."))
            await self._notice("health","Source",fr if self.language=="fr" else en)

    async def set_completed(self,uid,done):
        async with self.lock:
            previous=self.completions.get(uid,{})
            if bool(previous.get("done"))==done:
                return
            record={"done":done,"changed_at":datetime.now(TZ).isoformat()}
            new={**self.household,"completion":{**self.completions,uid:record}}
            await self.store.async_save(new)
            self.household=new
            self.completions=new["completion"]
        self.async_update_listeners()

    async def mark_reminder(self,key):
        async with self.lock:
            cutoff=(datetime.now(TZ).date()-timedelta(days=7)).isoformat()
            reminders={k:v for k,v in self.household.get("reminders",{}).items() if v>=cutoff}
            reminders[key]=datetime.now(TZ).date().isoformat()
            new={**self.household,"reminders":reminders}
            await self.store.async_save(new)
            self.household=new

