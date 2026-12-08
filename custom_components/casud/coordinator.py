import json
import logging
from pathlib import Path
from datetime import timedelta
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .model import validate

LOGGER = logging.getLogger(__name__)


class Coordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(hass, LOGGER, name="CASUD", config_entry=entry,
                         update_interval=timedelta(minutes=5))
        self.entry = entry
        self.path = Path(hass.config.path("casud_data", "schedule.json"))
        self.error = None

    async def _async_update_data(self):
        def read():
            return validate(json.loads(self.path.read_text()), self.entry.data["sector"])
        try:
            data = await self.hass.async_add_executor_job(read)
            if not data["years"]:
                raise ValueError("no validated calendar")
            self.error = None
            return data
        except Exception as exc:
            self.error = type(exc).__name__
            if self.data:
                return self.data
            raise UpdateFailed("No validated CASUD calendar") from exc

