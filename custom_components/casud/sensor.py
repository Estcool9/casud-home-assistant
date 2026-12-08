from datetime import date, datetime
from homeassistant.components.sensor import SensorEntity,SensorDeviceClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.event import async_track_time_change
from .model import KINDS,upcoming
from .coordinator import TZ
async def async_setup_entry(hass,entry,async_add_entities):
    c=entry.runtime_data
    async_add_entities([CasudSensor(c,k,mode) for k in KINDS for mode in ("date","days")]+[CasudSensor(c,None,m) for m in ("next","health")])
class CasudSensor(CoordinatorEntity,SensorEntity):
    def __init__(self,c,k,mode):
        super().__init__(c)
        self.k,self.mode=k,mode
        self._attr_unique_id=f"{c.entry.entry_id}_{k}_{mode}"
        self._attr_name="CASUD "+(KINDS[k]+" "+("jours" if mode=="days" else "prochaine collecte") if k else {"next":"Prochaine collecte","health":"Synchronisation"}[mode])
        if mode=="date":
            self._attr_device_class=SensorDeviceClass.DATE
    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(async_track_time_change(self.hass,lambda now:self.async_write_ha_state(),hour=0,minute=0,second=1))
    @property
    def native_value(self):
        today=datetime.now(TZ).date()
        if self.mode=="health":
            return "degraded" if self.coordinator.error or self.coordinator.data["year"]!=today.year else "ok"
        rows=[(d,k) for d,k in upcoming(self.coordinator.data,today) if self.k is None or k==self.k]
        if not rows:return None
        d,k=rows[0]
        if self.mode=="next":return ", ".join(KINDS[x] for day,x in rows if day==d)
        value=date.fromisoformat(d)
        return value if self.mode=="date" else (value-today).days
    @property
    def extra_state_attributes(self):
        data=self.coordinator.data
        return {k:data[k] for k in ("sector","year","pdf","last_sync","source_updated")}
