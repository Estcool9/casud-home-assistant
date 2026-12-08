from datetime import date,datetime,timedelta
from homeassistant.components.calendar import CalendarEntity,CalendarEvent
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .model import KINDS,upcoming
from .coordinator import TZ
async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([CasudCalendar(entry.runtime_data)])
class CasudCalendar(CoordinatorEntity,CalendarEntity):
    _attr_name="CASUD Collectes"
    def __init__(self,c):
        super().__init__(c)
        self._attr_unique_id=c.entry.entry_id+"_calendar"
    def make(self,d,k):
        day=date.fromisoformat(d)
        return CalendarEvent(start=day,end=day+timedelta(days=1),summary=KINDS[k],description=self.coordinator.data["pdf"],uid=f"{self.coordinator.data['sector']}-{k}-{d}")
    @property
    def event(self):
        rows=upcoming(self.coordinator.data,datetime.now(TZ).date())
        return self.make(*rows[0]) if rows else None
    async def async_get_events(self,hass,start_date,end_date):
        return [self.make(d,k) for d,k in upcoming(self.coordinator.data,start_date.astimezone(TZ).date()) if date.fromisoformat(d)<=end_date.astimezone(TZ).date()]
