"""Standalone CASUD source engine. No Home Assistant dependency.
Official directory -> validated PDF -> explicit dates; no inferred recurrence.
"""
import hashlib
import html
import json
import os
import re
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .pdf_extract import extract_pdf

SEARCH = ("https://www.casud.re/views/ajax?_wrapper_format=drupal_ajax"
          "&view_name=calendrier_de_collectes&view_display_id=block_search_cal"
          "&view_path=%2Fnode%2F99&search_api_fulltext=")
ROW = re.compile(
    r'views-field-field-adresse-nom"><span class="field-content">(.*?)<br\s*/?>\s*<small>(.*?)</small>.*?'
    r'views-field-field-adresse-secteur-1"><span class="field-content">(.*?)</span></div>', re.S)
TZ = ZoneInfo("Indian/Reunion")
KINDS = {"OM": (50, 110), "CS": (20, 60), "DV": (10, 60), "EN": (5, 55)}
COMMUNES = {"Tampon": "Le Tampon", "Saint-Joseph": "Saint-Joseph", "Saint-Philippe": "Saint-Philippe", "Entre-Deux": "Entre-Deux"}
UA = "CASUD-calendar-reader/0.3 (public collection calendar)"
MAX_BYTES = 12 * 1024 * 1024


def clean(value):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value)).split())


def normalize(value):
    value = unicodedata.normalize("NFKD", clean(value)).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[a-z0-9]+", value.lower()))


def official_url(value):
    u = urllib.parse.urlsplit(value)
    if u.scheme != "https" or u.netloc != "www.casud.re" or not u.path.lower().endswith(".pdf") or u.query or u.fragment:
        raise ValueError("untrusted_pdf_url")
    return value


def link_identity(url):
    url = official_url(url)
    path = urllib.parse.unquote(urllib.parse.urlsplit(url).path)
    for commune in COMMUNES:
        match = re.search(r"(?:^|[-/])" + re.escape(commune) + r"[-_ ](20\d{2})[-_ ]Secteur[-_ ]([A-Za-z0-9]+)\.pdf$", path, re.I)
        if match:
            letter = match.group(2).upper() if len(match.group(2)) == 1 else match.group(2).capitalize()
            return int(match.group(1)), commune + "-" + letter
    raise ValueError("unknown_official_filename")


def row_key(street, detail, commune, sector):
    return hashlib.sha256("|".join(normalize(x) for x in (street,detail,commune,sector)).encode()).hexdigest()


def matches(payload, commune=None):
    """Return distinct official address segments; never auto-select a fuzzy result."""
    found = {}
    for item in payload:
        text = item.get("data") if isinstance(item, dict) else None
        if not isinstance(text, str):
            continue
        for label, detail, markup in ROW.findall(text):
            label, detail = clean(label), clean(detail)
            if "," not in label:
                continue
            street, city = (x.strip() for x in label.rsplit(",",1))
            city = next((k for k,v in COMMUNES.items() if normalize(city) in (normalize(k),normalize(v))), None)
            if city is None or (commune and city != commune):
                continue
            by_sector = {}
            for href in re.findall(r'href="([^"]+)"', markup):
                try:
                    url = official_url(urllib.parse.urljoin(SEARCH,html.unescape(href)))
                    year, sector = link_identity(url)
                except ValueError:
                    continue
                if not sector.startswith(city+"-"):
                    continue
                links = by_sector.setdefault(sector,{})
                if year in links and links[year] != url:
                    raise ValueError("ambiguous_official_calendar")
                links[year] = url
            for sector, links in by_sector.items():
                key = row_key(street,detail,city,sector)
                record = found.setdefault(key, {"key":key,"street":street,"detail":detail,"commune":city,"sector":sector,"links":{}})
                for year,url in links.items():
                    if year in record["links"] and record["links"][year] != url:
                        raise ValueError("ambiguous_official_calendar")
                    record["links"][year] = url
    return sorted(found.values(), key=lambda x:(x["commune"],normalize(x["street"]),normalize(x["detail"]),x["sector"]))


class OfficialRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlsplit(newurl)
        if u.scheme != "https" or u.netloc != "www.casud.re":
            raise ValueError("unexpected_redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, limit=MAX_BYTES):
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" or u.netloc != "www.casud.re":
        raise ValueError("untrusted_source")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.build_opener(OfficialRedirect).open(req, timeout=30) as response:
        body = response.read(limit+1)
    if len(body)>limit:
        raise ValueError("response_too_large")
    return body


def search_addresses(query, commune=None, *, get=fetch):
    query = query.strip()
    if not 3 <= len(query) <= 120:
        raise ValueError("invalid_query")
    data = json.loads(get(SEARCH + urllib.parse.quote(query)))
    if not isinstance(data,list):
        raise ValueError("invalid_directory")
    return matches(data, commune)


def discover(config, *, get=fetch):
    candidates = search_addresses(config["query"], config["commune"], get=get)
    wanted = [r for r in candidates if normalize(r["street"])==normalize(config["street"]) and r["sector"]==config["sector"]]
    if config.get("key"):
        wanted = [r for r in wanted if r["key"]==config["key"]]
    if len(wanted)!=1:
        raise ValueError("address_or_sector_changed")
    return wanted[0]["links"]


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".new-")
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(data,f,ensure_ascii=False,sort_keys=True,indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(temp,0o600)
        os.replace(temp,path)
        if hasattr(os,"O_DIRECTORY"):
            dfd=os.open(path.parent,os.O_DIRECTORY)
            try: os.fsync(dfd)
            finally: os.close(dfd)
    finally:
        if os.path.exists(temp): os.unlink(temp)


def validate_pdf(body,year,sector):
    if not body.startswith(b"%PDF"):
        raise ValueError("not_pdf")
    result,text=extract_pdf(body,year,sector)
    normalized=normalize(text)
    # Many official calendars are raster-only. Their identity comes from the
    # exact official directory row and validated URL; the grid also checks the
    # year against Sunday positions. Check the header too when available.
    if normalized:
        if not re.search(r"\bcalendrier de collecte\s+"+str(year)+r"\b",normalized):
            raise ValueError("pdf_year_mismatch")
        commune,letter=sector.rsplit("-",1)
        if not re.search(r"\bsecteur\s+"+re.escape(normalize(letter))+r"\b",normalized) or not re.search(r"\b"+re.escape(normalize(commune))+r"\b",normalized):
            raise ValueError("pdf_sector_mismatch")
    if set(result)!=set(KINDS):
        raise ValueError("missing_collection_kind")
    limit=(date(year+1,1,1)-date(year,1,1)).days
    for k,values in result.items():
        low,high=KINDS[k]
        if not low<=len(values)<=high or len(set(values))!=len(values) or any(not 1<=v<=limit for v in values):
            raise ValueError("incomplete_calendar")
    return {k:[(date(year,1,1)+timedelta(days=n-1)).isoformat() for n in values] for k,values in result.items()}


def error_code(exc):
    # Never include street keywords, query URLs or arbitrary response content in logs/cache.
    return str(exc) if isinstance(exc,ValueError) and re.fullmatch(r"[a-z_]+",str(exc)) else type(exc).__name__


def update(config,path,*,get=fetch,parser=validate_pdf,now=None,delay=1):
    now=now or datetime.now(TZ)
    timestamp=now.isoformat()
    path=Path(path)
    old=json.loads(path.read_text()) if path.exists() else {"schema":1,"sector":config["sector"],"years":{},"last_success":None,"revision":None}
    if old.get("sector")!=config["sector"] or old.get("schema")!=1:
        raise ValueError("cache_sector_mismatch")
    try:
        links=discover(config,get=get)
        wanted={year:url for year,url in links.items() if now.year<=year<=now.year+1}
        if now.year not in wanted and str(now.year) in old["years"]:
            wanted[now.year]=official_url(old["years"][str(now.year)]["pdf"])
        if not wanted:
            raise ValueError("no_current_or_next_calendar")
        years=dict(old["years"])
        failures={}
        for year,url in sorted(wanted.items()):
            try:
                if delay: time.sleep(delay)
                if link_identity(url)!=(year,config["sector"]):
                    raise ValueError("source_identity_changed")
                body=get(url)
                digest=hashlib.sha256(body).hexdigest()
                previous=years.get(str(year))
                if previous and previous.get("sha256")==digest:
                    record=dict(previous,pdf=url,last_verified=timestamp)
                else:
                    dates=parser(body,year,config["sector"])
                    changed=previous is None or previous["dates"]!=dates
                    if previous and changed:
                        archive=path.parent/"archive"/(str(year)+"-"+previous["sha256"][:16]+".json")
                        if not archive.exists():write_json(archive,{"sector":config["sector"],"year":year,"record":previous})
                    record={"pdf":url,"sha256":digest,"dates":dates,"changed_at":timestamp if changed else previous["changed_at"],"last_verified":timestamp}
                years[str(year)]=record
            except Exception as exc:
                failures[str(year)]=error_code(exc)
        if not years: raise ValueError("no_valid_calendar")
        revision=hashlib.sha256(json.dumps({y:x["dates"] for y,x in years.items()},sort_keys=True).encode()).hexdigest()
        status="error" if failures else "missing_current" if str(now.year) not in years else "missing_next" if now.month>=11 and str(now.year+1) not in years else "ok"
        new=dict(old,years=years,last_success=old.get("last_success") if failures else timestamp,last_attempt=timestamp,status=status,error=failures or None,revision=revision)
        if old.get("revision")!=revision: new["last_change"]=timestamp
    except Exception as exc:
        new=dict(old,last_attempt=timestamp,status="error",error=error_code(exc))
    write_json(path,new)
    return new
