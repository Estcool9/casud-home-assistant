"""Pure calendar model shared by sensors and iCalendar."""
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from zoneinfo import ZoneInfo
import re

TZ = ZoneInfo("Indian/Reunion")
KINDS = {"OM": "Poubelle verte", "CS": "Poubelle jaune", "DV": "Déchets végétaux", "EN": "Encombrants"}
SLUG = {"OM": "ordures_menageres", "CS": "tri", "DV": "dechets_verts", "EN": "encombrants"}
DAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def validate(data, sector):
    if data.get("schema") != 1 or data.get("sector") != sector or not isinstance(data.get("years"), dict):
        raise ValueError("invalid schedule")
    for year, record in data["years"].items():
        if not re.fullmatch(r"20\d\d", year) or set(record["dates"]) != set(KINDS):
            raise ValueError("invalid year")
        if not record["pdf"].startswith("https://www.casud.re/"):
            raise ValueError("invalid source")
        for dates in record["dates"].values():
            if not dates or len(set(dates)) != len(dates) or any(date.fromisoformat(d).year != int(year) for d in dates):
                raise ValueError("invalid dates")
    return data


def events(data, start=None, end=None):
    rows = []
    for year, record in data["years"].items():
        for k, dates in record["dates"].items():
            for value in dates:
                day = date.fromisoformat(value)
                if (start is None or day >= start) and (end is None or day < end):
                    rows.append((day, k, record))
    return sorted(rows, key=lambda x: (x[0], list(KINDS).index(x[1])))


def uid(data, day, kind):
    return sha256(f"casud:{data['sector']}:{kind}:{day}".encode()).hexdigest()[:32] + "@casud-ha"


def health(data, now):
    if str(now.year) not in data["years"]:
        return "missing_current"
    if data.get("status") == "error":
        return "error"
    try:
        if now - datetime.fromisoformat(data["last_success"]) > timedelta(hours=36):
            return "stale"
    except (ValueError, TypeError, KeyError):
        return "stale"
    if now.month >= 11 and str(now.year + 1) not in data["years"]:
        return "missing_next"
    return "ok"


def describe(data, day, kind, record):
    return {"date": day.isoformat(), "jour": DAYS[day.weekday()], "type": KINDS[kind],
            "kind": kind, "sector": data["sector"], "semaine_iso": day.isocalendar().week,
            "parite": "paire" if day.isocalendar().week % 2 == 0 else "impaire",
            "source": record["pdf"], "uid": uid(data, day, kind)}


def esc(s):
    return str(s).replace("\\", "\\\\").replace("\r", "").replace("\n", "\\n").replace(";", "\\;").replace(",", "\\,")


def fold(line):
    out, chunk = [], ""
    for char in line:
        if len((chunk + char).encode("utf-8")) > 75:
            out.append(chunk)
            chunk = " "
        chunk += char
    out.append(chunk)
    return "\r\n".join(out)


def label(kind, language="fr"):
    return KINDS[kind] if language=="fr" else {"OM":"Green bin","CS":"Yellow bin","DV":"Garden waste","EN":"Bulky waste"}[kind]


def ical(data, completions=None, *, language="fr"):
    """Publish immutable official dates and optional household completion."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CASUD Calendar//EN",
             "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             "X-WR-CALNAME:"+esc("Collecte des déchets – CASUD" if language=="fr" else "Waste collection – CASUD"),
             "X-WR-TIMEZONE:Indian/Reunion", "REFRESH-INTERVAL;VALUE=DURATION:PT24H"]
    for day, kind, record in events(data):
        key=uid(data,day,kind)
        status=(completions or {}).get(key,{})
        stamp=datetime.fromisoformat(record["changed_at"]).astimezone(timezone.utc)
        if status.get("changed_at"):
            stamp=max(stamp,datetime.fromisoformat(status["changed_at"]).astimezone(timezone.utc))
        ts=stamp.strftime("%Y%m%dT%H%M%SZ")
        name=label(kind,language)
        done=bool(status.get("done"))
        summary=("✓ " if done else "")+name
        description=(f"Secteur {data['sector']}. Sortir la veille à partir de 18 h. Source officielle : {record['pdf']}" if language=="fr" else
                     f"Sector {data['sector']}. Put bins out after 6 pm on the previous day. Official source: {record['pdf']}")
        if done:description+=("\nPoubelle sortie (confirmée dans Home Assistant)." if language=="fr" else "\nCompleted in Home Assistant.")
        lines += ["BEGIN:VEVENT", "UID:"+key, "DTSTAMP:"+ts,"LAST-MODIFIED:"+ts,
                  "SEQUENCE:"+str(max(0,int(stamp.timestamp()-1577836800))),
                  "DTSTART;VALUE=DATE:"+day.strftime("%Y%m%d"),
                  "DTEND;VALUE=DATE:"+(day+timedelta(days=1)).strftime("%Y%m%d"),
                  "SUMMARY:"+esc(summary),"DESCRIPTION:"+esc(description),
                  "CATEGORIES:"+esc(name),"TRANSP:TRANSPARENT"]
        # Reminder hints are client-dependent; HA notifications are authoritative.
        if not done:
            lines += ["BEGIN:VALARM","ACTION:DISPLAY","TRIGGER:-PT5H","DESCRIPTION:"+esc(name),"END:VALARM"]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(line) for line in lines)+"\r\n"
