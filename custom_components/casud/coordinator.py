from datetime import timedelta, datetime
from zoneinfo import ZoneInfo
import hashlib
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
import logging
from .model import parse
URL = "https://raw.githubusercontent.com/rundata-re/rundata/main/src/vie/collecte-casud.json"
TZ = ZoneInfo("Indian/Reunion")
class Coordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry):
        super().__init__(hass,logging.getLogger(__name__),name="CASUD",update_interval=timedelta(days=1),config_entry=entry)
        self.entry=entry
        self.store=Store(hass,1,"casud."+entry.entry_id)
        self.error=None
    async def _async_update_data(self):
        old=await self.store.async_load()
        try:
            session=async_get_clientsession(self.hass)
            async with session.get(URL,timeout=30) as response:
                response.raise_for_status()
                raw=await response.json(content_type=None)
            now=datetime.now(TZ)
            new=parse(raw,self.entry.data["sector"],now.date())
            async with session.get(new["pdf"],timeout=60) as response:
                response.raise_for_status()
                pdf=await response.read()
            if not pdf.startswith(b"%PDF"):
                raise ValueError("Invalid PDF")
            digest=hashlib.sha256(pdf).hexdigest()
            if old and old.get("pdf_sha256") != digest and old.get("source_updated") == new["source_updated"]:
                raise ValueError("Official PDF changed without upstream update")
            new["pdf_sha256"]=digest
            new["last_sync"]=now.isoformat()
            await self.store.async_save(new)
            self.error=None
            return new
        except Exception as exc:
            self.error=str(type(exc).__name__)
            if old:
                return old
            raise UpdateFailed("CASUD source unavailable or invalid") from exc
