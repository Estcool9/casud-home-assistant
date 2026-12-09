"""Optional native reminders, in Reunion time, with completion-aware filtering."""
from datetime import datetime,timedelta,time
from homeassistant.helpers.event import async_track_utc_time_change
from .engine.model import TZ,events,uid,health,DAYS
from .const import KINDS_FR,KINDS_EN


def due_items(data,completed,types,day,skip_completed=True):
    return [(d,k) for d,k,_ in events(data,day,day+timedelta(days=1))
            if k in types and (not skip_completed or not completed.get(uid(data,d,k),{}).get("done"))]


def setup_reminders(hass,entry,c):
    if not c.opts["reminders"]:
        return
    async def remind(phase):
        now=datetime.now(TZ)
        if c.error or not c.data or health(c.data,now) not in ("ok","missing_next"):
            return
        day=now.date()+timedelta(days=phase=="evening")
        rows=due_items(c.data,c.completions,c.opts["types"],day,c.opts["skip_completed"])
        if not rows:return
        key=day.isoformat()+":"+phase
        if key in c.household.get("reminders",{}):return
        names=KINDS_FR if c.language=="fr" else KINDS_EN
        titles=", ".join(names[k] for _,k in rows)
        if c.language=="fr":
            message=("Demain" if phase=="evening" else "Aujourd'hui")+", "+DAYS[day.weekday()]+" : "+titles+"."
            if phase=="evening":message+=" Sortir les bacs à partir de 18 h."
        else:
            message=("Tomorrow" if phase=="evening" else "Today")+", "+day.strftime("%A")+": "+titles+"."
            if phase=="evening":message+=" Put bins out after 6 pm."
        await c._notice("reminder","Collecte" if c.language=="fr" else "Collection",message)
        for target in c.opts["targets"]:
            if hass.services.has_service("notify",target):
                try:
                    await hass.services.async_call("notify",target,{"title":"CASUD","message":message},blocking=True)
                except Exception:
                    # Failure of one mobile recipient must not prevent others.
                    pass
        await c.mark_reminder(key)
    for phase in ("evening","morning"):
        t=time.fromisoformat(c.opts[phase])
        async def handler(_now,phase=phase):
            await remind(phase)
        # Reunion stays UTC+4 throughout the year, independent of HA host timezone.
        entry.async_on_unload(async_track_utc_time_change(hass,handler,
            hour=(t.hour-4)%24,minute=t.minute,second=t.second))

