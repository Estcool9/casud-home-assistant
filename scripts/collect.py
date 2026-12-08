#!/usr/bin/env python3
"""Read the official CASUD street search and validate its PDF calendar.
Only explicit dates are emitted. Never guess a URL or a collection date.
"""
import argparse
import fcntl
import hashlib
import html
import json
import os
import re
import subprocess
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from pdf_extract import calendar

SEARCH = ("https://www.casud.re/views/ajax?_wrapper_format=drupal_ajax"
          "&view_name=calendrier_de_collectes&view_display_id=block_search_cal"
          "&view_path=%2Fnode%2F99&search_api_fulltext=")
ROW = re.compile(
    r'views-field-field-adresse-nom"><span class="field-content">(.*?)<br\s*/?>\s*<small>(.*?)</small>.*?'
    r'views-field-field-adresse-secteur-1"><span class="field-content">(.*?)</span></div>', re.S)
TZ = ZoneInfo("Indian/Reunion")
KINDS = {"OM": (50, 110), "CS": (20, 60), "DV": (10, 60), "EN": (5, 55)}
UA = "CASUD-calendar-reader/0.2 (daily public calendar; Home Assistant)"
MAX_BYTES = 12 * 1024 * 1024


def normalize(value):
    value = html.unescape(re.sub(r"<[^>]+>", " ", value))
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[a-z0-9]+", value.lower()))


def official_url(value):
    u = urllib.parse.urlsplit(value)
    if u.scheme != "https" or u.netloc != "www.casud.re" or not u.path.endswith(".pdf"):
        raise ValueError("untrusted_pdf_url")
    return value


def discover(payload, config):
    """Exact street + commune matching, no fuzzy matching or address disclosure."""
    found = {}
    expected = normalize(config["sector"].split("-")[-1])
    wanted = normalize(config["street"] + ", " + config["commune"])
    for item in payload:
        text = item.get("data")
        if not isinstance(text, str):
            continue
        for label, _, markup in ROW.findall(text):
            if normalize(label) != wanted:
                continue
            for href in re.findall(r'href="([^"]+)"', markup):
                url = official_url(urllib.parse.urljoin(SEARCH, html.unescape(href)))
                path = urllib.parse.unquote(urllib.parse.urlsplit(url).path)
                year = re.search(r"(?<!\d)(20\d{2})(?!\d)", path)
                sector = re.search(r"[Ss]ecteur[- ]([A-Za-z0-9]+)", path)
                if not year or not sector or normalize(sector.group(1)) != expected:
                    raise ValueError("sector_or_filename_changed")
                year = int(year.group(1))
                if year in found and found[year] != url:
                    raise ValueError("ambiguous_official_calendar")
                found[year] = url
    if not found:
        raise ValueError("street_not_found")
    return found


def fetch(url, limit=MAX_BYTES):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=35) as response:
        if urllib.parse.urlsplit(response.geturl()).netloc != "www.casud.re":
            raise ValueError("unexpected_redirect")
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("response_too_large")
    return data


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".new-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, sort_keys=True, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(temp, 0o640)
        os.replace(temp, path)
        dfd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def validate_pdf(body, year, sector):
    if not body.startswith(b"%PDF"):
        raise ValueError("not_pdf")
    with tempfile.TemporaryDirectory(prefix="casud-") as tmp:
        path = Path(tmp) / "calendar.pdf"
        path.write_bytes(body)
        info = subprocess.check_output(["pdfinfo", str(path)], timeout=15, text=True)
        if not re.search(r"^Pages:\s+2\s*$", info, re.M):
            raise ValueError("unexpected_page_count")
        text = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], timeout=20).decode("utf-8", "replace")
        normalized = normalize(text)
        if "calendrier de collecte " + str(year) not in normalized:
            raise ValueError("pdf_year_mismatch")
        commune, letter = sector.rsplit("-", 1)
        if normalize("secteur " + letter) not in normalized or normalize(commune) not in normalized:
            raise ValueError("pdf_sector_mismatch")
        result = calendar(path, year, sector)
        if set(result) != set(KINDS):
            raise ValueError("missing_collection_kind")
        limit = (date(year+1, 1, 1)-date(year, 1, 1)).days
        for k, values in result.items():
            low, high = KINDS[k]
            if not low <= len(values) <= high or len(set(values)) != len(values) or any(not 1 <= v <= limit for v in values):
                raise ValueError("incomplete_calendar")
        return {k: [(date(year, 1, 1) + timedelta(days=n-1)).isoformat() for n in values]
                for k, values in result.items()}


def update(config, path, *, get=fetch, parser=validate_pdf, now=None, delay=3):
    now = now or datetime.now(TZ)
    timestamp = now.isoformat()
    old = json.loads(path.read_text()) if path.exists() else {
        "schema": 1, "sector": config["sector"], "years": {}, "last_success": None, "revision": None}
    if old["sector"] != config["sector"] or old.get("schema") != 1:
        raise ValueError("cache_sector_mismatch")
    try:
        query = SEARCH + urllib.parse.quote(config["query"])
        links = discover(json.loads(get(query)), config)
        wanted = {year: url for year, url in links.items() if now.year <= year <= now.year+1}
        # If the directory switches to next year, keep verifying the current year's
        # previously discovered official URL until the end of the current year.
        if now.year not in wanted and str(now.year) in old["years"]:
            wanted[now.year] = official_url(old["years"][str(now.year)]["pdf"])
        if not wanted:
            raise ValueError("no_current_or_next_calendar")
        years = dict(old["years"])
        failures = {}
        for year, url in sorted(wanted.items()):
            try:
                if delay:
                    time.sleep(delay)
                body = get(url)
                digest = hashlib.sha256(body).hexdigest()
                previous = years.get(str(year))
                if previous and previous["sha256"] == digest:
                    record = dict(previous, pdf=url, last_verified=timestamp)
                else:
                    dates = parser(body, year, config["sector"])
                    changed = previous is None or previous["dates"] != dates
                    if previous and changed:
                        archive = path.parent / "archive" / (str(year) + "-" + previous["sha256"][:16] + ".json")
                        if not archive.exists():
                            write_json(archive, {"sector": config["sector"], "year": year, "record": previous})
                    record = {"pdf": url, "sha256": digest, "dates": dates,
                              "changed_at": timestamp if changed else previous["changed_at"],
                              "last_verified": timestamp}
                years[str(year)] = record
            except Exception as exc:
                failures[str(year)] = str(exc) if isinstance(exc, ValueError) and re.fullmatch(r"[a-z_]+", str(exc)) else type(exc).__name__
        # A retired PDF must not prevent a separately validated new year being published.
        # Keep the older year intact and signal degraded health until all requested PDFs work.
        if not years:
            raise ValueError("no_valid_calendar")
        revision = hashlib.sha256(json.dumps(
            {y: x["dates"] for y, x in years.items()}, sort_keys=True).encode()).hexdigest()
        status = ("error" if failures else "missing_current" if str(now.year) not in years else
                  "missing_next" if now.month >= 11 and str(now.year+1) not in years else "ok")
        new = dict(old, years=years, last_success=old.get("last_success") if failures else timestamp,
                   last_attempt=timestamp, status=status, error=failures or None, revision=revision)
        if old.get("revision") != revision:
            new["last_change"] = timestamp
        write_json(path, new)
        return new
    except Exception as exc:
        # Never publish a partial replacement or clear last known dates.
        error = str(exc) if isinstance(exc, ValueError) and re.fullmatch(r"[a-z_]+", str(exc)) else type(exc).__name__
        new = dict(old, last_attempt=timestamp, status="error", error=error)
        write_json(path, new)
        return new


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with (args.output.parent / ".collector.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = update(json.loads(args.config.read_text()), args.output)
    print("CASUD:", result["status"], "years:", ",".join(result["years"]), "error:", result.get("error"))
    return int(result["status"] in ("error", "missing_current"))


if __name__ == "__main__":
    raise SystemExit(main())

