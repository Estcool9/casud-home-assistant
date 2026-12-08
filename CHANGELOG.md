# Changelog

## 0.2.1

- Sort manifest keys for Hassfest. Add Hassfest as a release gate. HACS validation is restricted to public repositories; this private repository remains deployable manually. No runtime logic change.

## 0.2.0

- Official PDF lookup with exact street/sector validation and no inferred recurrence.
- Atomic multi-year cache, previous revision archive, independent annual validation.
- Local coordinator, date/countdown sensors, calendar, ICS with private capability token.
- Example dashboard, reminder automations, source-health alerts and systemd timer.
- Tests for rollover, exact sector, report dates, duplicates, failure/recovery and archive.
- Google API authorization and HACS catalog validation remain separate tasks.
