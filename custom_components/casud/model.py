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


def ical(data):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CASUD Home Assistant//FR",
             "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:Collecte des déchets – CASUD",
             "X-WR-TIMEZONE:Indian/Reunion", "REFRESH-INTERVAL;VALUE=DURATION:PT24H"]
    for day, kind, record in events(data):
        stamp = datetime.fromisoformat(record["changed_at"]).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        description = f"Secteur {data['sector']}. Sortir la veille à partir de 18 h. Calendrier officiel : {record['pdf']}"
        lines += ["BEGIN:VEVENT", "UID:" + uid(data, day, kind), "DTSTAMP:" + stamp,
                  "LAST-MODIFIED:" + stamp, "DTSTART;VALUE=DATE:" + day.strftime("%Y%m%d"),
                  "DTEND;VALUE=DATE:" + (day+timedelta(days=1)).strftime("%Y%m%d"),
                  "SUMMARY:" + esc(KINDS[kind]), "DESCRIPTION:" + esc(description),
                  "CATEGORIES:" + esc(KINDS[kind]), "TRANSP:TRANSPARENT", "BEGIN:VALARM",
                  "ACTION:DISPLAY", "TRIGGER:-PT5H", "DESCRIPTION:" + esc("Sortir " + KINDS[kind].lower()),
                  "END:VALARM", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(line) for line in lines) + "\r\n"

