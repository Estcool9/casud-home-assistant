# User guide / Guide utilisateur

## Add an address

Choose the municipality and a distinctive street keyword. Select the matching street segment, not just the first result. Streets split by number ranges may have separate sectors. Add another integration entry for another address. Reconfigure within the same sector to correct a segment; a new sector should be a new entry.

## A minimal dashboard

Use two native cards with your actual entity IDs:

```yaml
type: todo-list
entity: todo.YOUR_CASUD_CHECKLIST
```

```yaml
type: calendar
entities:
  - calendar.YOUR_CASUD_CALENDAR
initial_view: listWeek
```


## Optional: TrashCard (dashboard display only)

CASUD works without additional dashboard cards. Its standard Home Assistant calendar and next-collection sensors are the source of truth. If you have installed [TrashCard](https://github.com/idaho/hassio-trash-card) through Marketplace/HACS, you can show one upcoming collection per waste type using that same calendar. No extra integration, duplicate calendar, or date rules are needed.

Replace the calendar entity ID with the one created for your address. The following example matches French event summaries:

```yaml
type: custom:trash-card
entities:
  - calendar.YOUR_CASUD_CALENDAR
layout: vertical
event_grouping: true
drop_todayevents_from: '23:59:59'
next_days: 60
day_style: default
card_style: card
color_mode: icon
items_per_row: 2
refresh_rate: 5
with_label: true
filter_events: true
use_summary: true
hide_time_range: true
only_all_day_events: true
pattern:
  - type: waste
    label: Poubelle verte
    pattern: Poubelle verte
    pattern_exact: false
    color: green
    icon: mdi:trash-can
  - type: recycle
    label: Poubelle jaune
    pattern: Poubelle jaune
    pattern_exact: false
    color: amber
    icon: mdi:recycle
  - type: organic
    label: Déchets végétaux
    pattern: Déchets végétaux
    pattern_exact: false
    color: light-green
    icon: mdi:leaf
  - type: custom
    label: Encombrants
    pattern: Encombrants
    pattern_exact: false
    color: brown
    icon: mdi:package-variant-closed
```

For English summaries, replace each `pattern` and `label` with the corresponding title used by your CASUD calendar:

| Français | English |
| --- | --- |
| Poubelle verte | Green bin |
| Poubelle jaune | Yellow bin |
| Déchets végétaux | Garden waste |
| Encombrants | Bulky waste |

Check the actual event titles if your setup differs. Substring matching also recognizes titles prefixed with a completion tick (✓). Grouping selects the next confirmed event for each type within the 60-day window; a type with no confirmed event in that period may be absent. Keep the native next-date sensors and source health indicator available so missing future dates are not interpreted as an absence of collections. The shared checklist and reminder settings remain independent of TrashCard.

### Native alternative / Alternative native

Without TrashCard, add an Entities card with the four next-collection date sensors, plus the native To-do list card. Select the actual entity IDs created by CASUD in your installation. The calendar remains available as a separate agenda.

**En français :** TrashCard est entièrement facultatif. Le YAML ci-dessus réutilise le calendrier CASUD existant et affiche une prochaine collecte par type, sans réinventer de dates. Les quatre capteurs de date, la liste à cocher, les rappels et le calendrier natif restent utilisables sans carte personnalisée. La carte ne doit pas servir de source de vérité si des dates officielles manquent.


## Settings

Choose tracked waste types, reminder times and mobile recipients in Configure. Notifications use Réunion local time. No mobile recipients means local HA notifications only. A tick means a household user confirmed the task, not that the truck has passed. Completed tasks may be reopened.

## Calendar sharing

Enable private ICS sharing, ensure HA already has a reachable HTTPS address, reopen Configure and subscribe to the provided URL in Google Calendar. Do not expose a new network port just for this feature. Google may take hours or longer to refresh; edits on Google do not return to HA. Disable sharing to close the endpoint.

## Troubleshooting

Source health: `ok`, `missing_next`, `missing_current`, `stale`, `error`. No validated next year means no invented dates. Check the official directory. For an address/sector/layout change, report the sector, year and a public PDF URL, not your personal address, private link or logs containing secrets.

## Upgrade from 0.2.x

The older host-side timer is legacy. Preserve its schedule and subscription token before migrating. Reconfigure the integration with the official street, or provide a local migration file from the old collector configuration. After verifying native extraction and the old ICS URL, disable the old timer and any duplicate reminder automations. Keep the backup; never edit HA storage files while HA is running.

