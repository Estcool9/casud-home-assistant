from datetime import datetime,timedelta
from homeassistant.components.sensor import SensorEntity,SensorDeviceClass
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .engine.model import KINDS,SLUG,TZ,events,health,describe,label,uid

async def async_setup_entry(hass,entry,async_add_entities):
    c=entry.runtime_data
    async_add_entities([CasudSensor(c,k,m) for k in KINDS for m in ("date","days")]+
                      [CasudSensor(c,None,m) for m in ("next","health","revision","sync")])

class CasudSensor(CoordinatorEntity,SensorEntity):
    _attr_has_entity_name=True

    def __init__(self,c,kind,mode):
        super().__init__(c)
        self.kind,self.mode=kind,mode
        key=(("prochaine_collecte_" if mode=="date" else "jours_avant_")+SLUG[kind]) if kind else {
            "next":"prochaine_collecte","health":"synchronisation","revision":"revision","sync":"derniere_synchronisation"}[mode]
        self.entity_id="sensor."+c.prefix+"_"+key
        self._attr_unique_id=c.entry.entry_id+"_"+key
        self._attr_device_info=c.device_info
        fr=c.language=="fr"
        self._attr_name=(("Prochaine collecte " if mode=="date" else "Jours avant ") if fr else ("Next collection " if mode=="date" else "Days until "))+label(kind,c.language) if kind else (
            {"next":"Prochaine collecte","health":"Synchronisation","revision":"Révision","sync":"Dernière synchronisation"} if fr else
            {"next":"Next collection","health":"Source health","revision":"Revision","sync":"Last verified"})[mode]
        if mode=="date":self._attr_device_class=SensorDeviceClass.DATE
        elif mode=="sync":self._attr_device_class=SensorDeviceClass.TIMESTAMP
        elif mode=="days":self._attr_native_unit_of_measurement="j" if fr else "d"
        if mode in ("health","revision","sync"):self._attr_entity_category=EntityCategory.DIAGNOSTIC
        self._attr_icon={"OM":"mdi:trash-can","CS":"mdi:recycle","DV":"mdi:leaf","EN":"mdi:package-variant"}.get(kind,"mdi:calendar-clock")

    def rows(self,today):
        return [r for r in events(self.coordinator.data,today) if self.kind is None or r[1]==self.kind]

    @property
    def native_value(self):
        c=self.coordinator;now=datetime.now(TZ);data=c.data
        if self.mode=="health":return "error" if c.error else health(data,now)
        if self.mode=="sync":return datetime.fromisoformat(data["last_success"]) if data.get("last_success") else None
        if self.mode=="revision":return data.get("revision")
        rows=self.rows(now.date())
        if not rows:return None
        day,kind,_=rows[0]
        if self.mode=="next":return ", ".join(label(k,c.language) for d,k,_ in rows if d==day)
        return day if self.mode=="date" else (day-now.date()).days

    @property
    def extra_state_attributes(self):
        c=self.coordinator;now=datetime.now(TZ);data=c.data
        attrs={"secteur":data["sector"],"annees":sorted(data["years"]),"etat_source":c.error or health(data,now),
               "derniere_verification":data.get("last_success"),"erreur":data.get("error")}
        if self.mode in ("health","revision","sync"):
            attrs["derniere_modification"]=data.get("last_change");return attrs
        def details(d,k,record):
            value=describe(data,d,k,record)
            value["type"]=label(k,c.language)
            value["done"]=bool(c.completions.get(uid(data,d,k),{}).get("done"))
            return value
        rows=self.rows(now.date())
        if rows:
            day,kind,record=rows[0];attrs.update(details(day,kind,record));attrs["jours_restants"]=(day-now.date()).days
        if self.mode=="next":
            attrs["collectes_30_jours"]=[details(*r) for r in rows if r[0]<now.date()+timedelta(days=30)]
            attrs["aujourdhui"]=[label(k,c.language) for d,k,_ in rows if d==now.date()]
            attrs["demain"]=[label(k,c.language) for d,k,_ in rows if d==now.date()+timedelta(days=1)]
            attrs["types_suivis"]=c.opts["types"]
        return attrs
