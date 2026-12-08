from datetime import datetime, timedelta
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .model import KINDS, SLUG, TZ, events, health, describe


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    async_add_entities([CasudSensor(c, kind, mode) for kind in KINDS for mode in ("date", "days")] +
                       [CasudSensor(c, None, mode) for mode in ("next", "health", "revision", "sync")])


class CasudSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = False

    def __init__(self, c, kind, mode):
        super().__init__(c)
        self.kind, self.mode = kind, mode
        key = (("prochaine_collecte_" if mode == "date" else "jours_avant_") + SLUG[kind]) if kind else {
            "next": "prochaine_collecte", "health": "synchronisation", "revision": "revision", "sync": "derniere_synchronisation"}[mode]
        self.entity_id = "sensor.casud_" + key
        self._attr_unique_id = c.entry.entry_id + "_" + key
        self._attr_name = "CASUD " + (
            ("Prochaine collecte " if mode == "date" else "Jours avant ") + KINDS[kind] if kind else
            {"next": "Prochaine collecte", "health": "Synchronisation", "revision": "Révision", "sync": "Dernière synchronisation"}[mode])
        if mode == "date":
            self._attr_device_class = SensorDeviceClass.DATE
        elif mode == "sync":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        elif mode == "days":
            self._attr_native_unit_of_measurement = "j"
        self._attr_icon = {"OM": "mdi:trash-can", "CS": "mdi:recycle", "DV": "mdi:leaf", "EN": "mdi:package-variant"}.get(kind, "mdi:calendar-clock")

    def rows(self, today):
        return [r for r in events(self.coordinator.data, today) if self.kind is None or r[1] == self.kind]

    @property
    def native_value(self):
        now = datetime.now(TZ)
        data = self.coordinator.data
        if self.mode == "health":
            return "error" if self.coordinator.error else health(data, now)
        if self.mode == "sync":
            return datetime.fromisoformat(data["last_success"]) if data.get("last_success") else None
        if self.mode == "revision":
            return data.get("revision")
        rows = self.rows(now.date())
        if not rows:
            return None
        day, kind, record = rows[0]
        if self.mode == "next":
            return ", ".join(KINDS[k] for d, k, _ in rows if d == day)
        return day if self.mode == "date" else (day - now.date()).days

    @property
    def extra_state_attributes(self):
        now = datetime.now(TZ)
        data = self.coordinator.data
        attrs = {"secteur": data["sector"], "annees": sorted(data["years"]),
                 "etat_source": self.coordinator.error or health(data, now),
                 "derniere_verification": data.get("last_success"), "erreur": data.get("error")}
        if self.mode in ("health", "revision", "sync"):
            attrs["derniere_modification"] = data.get("last_change")
            return attrs
        rows = self.rows(now.date())
        if rows:
            day, kind, record = rows[0]
            attrs.update(describe(data, day, kind, record))
            attrs["jours_restants"] = (day-now.date()).days
        if self.mode == "next":
            attrs["collectes_30_jours"] = [describe(data, *r) for r in rows if r[0] < now.date()+timedelta(days=30)]
            attrs["aujourdhui"] = [KINDS[k] for d,k,_ in rows if d == now.date()]
            attrs["demain"] = [KINDS[k] for d,k,_ in rows if d == now.date()+timedelta(days=1)]
        return attrs

