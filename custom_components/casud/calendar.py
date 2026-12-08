from datetime import datetime, timedelta
from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .model import KINDS, TZ, events, uid


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([CasudCalendar(entry.runtime_data)])


class CasudCalendar(CoordinatorEntity, CalendarEntity):
    _attr_name = "CASUD Collectes"
    _attr_icon = "mdi:calendar-month"

    def __init__(self, c):
        super().__init__(c)
        self._attr_unique_id = c.entry.entry_id + "_calendar"
        self.entity_id = "calendar.casud_collectes"

    def make(self, day, kind, record):
        return CalendarEvent(start=day, end=day+timedelta(days=1),
                             summary=KINDS[kind], description="Secteur " + self.coordinator.data["sector"] +
                             " – sortir la veille à partir de 18 h. " + record["pdf"],
                             uid=uid(self.coordinator.data, day, kind))

    @property
    def event(self):
        rows = events(self.coordinator.data, datetime.now(TZ).date())
        return self.make(*rows[0]) if rows else None

    async def async_get_events(self, hass, start_date, end_date):
        start = start_date.astimezone(TZ)
        end = end_date.astimezone(TZ)
        exclusive = end.date() + (timedelta(days=1) if end.time() != datetime.min.time() else timedelta())
        return [self.make(*r) for r in events(self.coordinator.data, start.date(), exclusive)]

