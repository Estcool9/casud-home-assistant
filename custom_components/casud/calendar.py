from datetime import datetime, timedelta
from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .engine.model import TZ,events,uid,label

async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([CasudCalendar(entry.runtime_data)])

class CasudCalendar(CoordinatorEntity,CalendarEntity):
    _attr_icon="mdi:calendar-month"
    _attr_has_entity_name=True

    def __init__(self,c):
        super().__init__(c)
        self._attr_unique_id=c.entry.entry_id+"_calendar"
        self._attr_device_info=c.device_info
        self._attr_name="Collectes" if c.language=="fr" else "Collections"
        self.entity_id="calendar."+c.prefix+"_collectes"

    def make(self,day,kind,record):
        c=self.coordinator
        key=uid(c.data,day,kind)
        done=c.completions.get(key,{}).get("done",False)
        summary=("✓ " if done else "")+label(kind,c.language)
        description=("Secteur " if c.language=="fr" else "Sector ")+c.data["sector"]+" · "+record["pdf"]
        return CalendarEvent(start=day,end=day+timedelta(days=1),summary=summary,description=description,uid=key)

    @property
    def event(self):
        rows=events(self.coordinator.data,datetime.now(TZ).date())
        return self.make(*rows[0]) if rows else None

    async def async_get_events(self,hass,start_date,end_date):
        start=start_date.astimezone(TZ); end=end_date.astimezone(TZ)
        exclusive=end.date()+(timedelta(days=1) if end.time()!=datetime.min.time() else timedelta())
        return [self.make(*r) for r in events(self.coordinator.data,start.date(),exclusive)]
