# CASUD Waste Collection

[![Open in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Estcool9&repository=casud-home-assistant&category=integration)
[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Estcool9&repository=casud-home-assistant&category=integration)
[![Validation](https://github.com/Estcool9/casud-home-assistant/actions/workflows/validate.yml/badge.svg)](https://github.com/Estcool9/casud-home-assistant/actions/workflows/validate.yml)

**English** · [Français](README.fr.md) · [Releases](https://github.com/Estcool9/casud-home-assistant/releases)

Official household waste collection calendars for the CASUD municipalities on Réunion Island: Le Tampon, Saint-Joseph, Saint-Philippe and Entre-Deux. An independent community project, not affiliated with CASUD.

- Search your municipality and street, then confirm the exact road segment.
- Official collection dates, including alternate weeks and holiday shifts. No guessed recurrence.
- Shared household checklist, configurable reminders, sensors and a native calendar.
- Optional private ICS subscription for Google Calendar, Apple Calendar and others.
- Native PDF extraction, no separate server, shell access, Docker container or Poppler installation required.
- The same engine is available as a standalone command-line tool.

## Install

1. Open **Settings → Marketplace → Add from link** with this repository URL, or add it as a custom integration repository in HACS. Install the latest validated release and restart Home Assistant when prompted.
2. Open **Settings → Devices & services → Add integration → CASUD Waste Collection**.
3. Choose your municipality, enter a street keyword (at least 3 characters), then select the exact official street segment.

Home Assistant 2026.12+ (tested against 2026.12.1). Marketplace and HACS require the repository to be public; default catalog inclusion is a separate review process.

## Everyday use

Add the generated **Put out bins** to-do entity to a native To-do list card, and the calendar entity to a native Calendar card. The four next-date sensors can also be added to a native Entities card. For a compact, colour-coded dashboard, [TrashCard is supported as an optional presentation layer](docs/USER_GUIDE.md#optional-trashcard-dashboard-display-only). Household members with HA access share the same checklist. Completing a task does not delete or move an official date. The checklist shows today/tomorrow and recently completed tasks.

Under the integration's **Configure** dialog, select waste types and optional mobile recipients. Defaults: green/yellow bins, previous evening at 19:00 and collection morning at 07:30 (Réunion time). Garden waste and bulky waste are optional reminders. All four types remain in the official calendar.

Enable private ICS sharing if your HA has a reachable HTTPS URL. Reopen Configure to obtain the private subscription link. Subscribe by URL in Google Calendar, rather than importing a static file. Optional completion marks are exported without names. Google controls its refresh delay; this is **read-only, one-way**, not Google Tasks or Google Calendar OAuth synchronization.

## Reliability

The official CASUD directory determines the address and PDF. The engine checks the official URL identity, validates the graphical layout and year, and checks PDF headings when text is available. It keeps all validated years and archives changed revisions. It checks every six hours in November–January, daily otherwise. HA refreshes local entities every five minutes. Unavailable or changed sources raise a diagnostic and preserve the last valid dates. No future dates are fabricated.

All 32 published 2026 sector PDFs were compared against Rundata: 3,859 dates, zero differences. New annual PDF layouts and exceptional announcements outside the PDFs may need maintenance. A completed task is a household confirmation, not evidence that a collection truck passed.

## Standalone CLI

Install dependencies with `python -m pip install -r requirements.txt`. From the repository:

```bash
python scripts/collect.py search "ABEILLES" --commune Tampon
python scripts/collect.py search "ABEILLES" --commune Tampon --select 1 --save config.json
python scripts/collect.py sync --config config.json --output schedule.json
python scripts/collect.py ics --input schedule.json --output calendar.ics
```

Check the displayed segment before using `--select`. Keep your configuration private. A scheduler can run `sync` daily; the same engine is used by Home Assistant.

[Architecture](docs/ARCHITECTURE.md) · [User guide](docs/USER_GUIDE.md) · [Roadmap](ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Agent instructions](AGENTS.md) · [Changelog](CHANGELOG.md)

MIT. PDF extraction adapted from [Rundata](https://github.com/rundata-re/rundata) under its MIT license; see THIRD_PARTY_LICENSE. Calendars are retrieved directly from [CASUD](https://www.casud.re/au-quotidien/preserver-lenvironnement/collecte-et-traitement-des-dechets). Official data and branding are not redistributed.

