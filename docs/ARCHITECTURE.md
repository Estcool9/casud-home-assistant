# Architecture

One repository, one Home Assistant integration, one portable engine.

- `custom_components/casud/engine/`: official directory lookup, PDFium/NumPy graphical extraction, multi-year atomic cache, explicit dates, deterministic event IDs and ICS serialization. No HA imports.
- `config_flow.py`: municipality and keyword, explicit exact-segment selection, preferences. Never assume a sector from a fuzzy match.
- `coordinator.py`: per-entry cache, bounded network refresh, private HA Store for completion and subscription token.
- `calendar.py`, `sensor.py`, `todo.py`: separate official dates and household completion. Multiple entries keep independent caches and checklist states.
- `reminders.py`: time-based, completion-aware reminders in UTC+4. No automatic reminder when data are unhealthy.
- `scripts/collect.py`: standalone interface to the same engine.

Source trust: public CASUD HTTPS only, exact road selection, official PDF URL sector/year identity, graphical grid/weekday validation. Raster-only PDFs have no independently readable heading. No inferred recurrence. A source change that cannot be validated is an error.

Private addresses and tokens remain local. The optional token URL is a read-only capability, not a login token. Do not publish it. The public feed contains sector/date/type and optional completion, never street or household identity. Each household checklist is shared by HA users permitted to access it; not an audit of which person performed a chore.

Google Calendar subscription is read-only and refreshed by Google. API OAuth/Google Tasks synchronization is not implemented. Do not add duplicate static imports.

