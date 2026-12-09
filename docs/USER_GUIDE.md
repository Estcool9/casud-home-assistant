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

## Settings

Choose tracked waste types, reminder times and mobile recipients in Configure. Notifications use Réunion local time. No mobile recipients means local HA notifications only. A tick means a household user confirmed the task, not that the truck has passed. Completed tasks may be reopened.

## Calendar sharing

Enable private ICS sharing, ensure HA already has a reachable HTTPS address, reopen Configure and subscribe to the provided URL in Google Calendar. Do not expose a new network port just for this feature. Google may take hours or longer to refresh; edits on Google do not return to HA. Disable sharing to close the endpoint.

## Troubleshooting

Source health: `ok`, `missing_next`, `missing_current`, `stale`, `error`. No validated next year means no invented dates. Check the official directory. For an address/sector/layout change, report the sector, year and a public PDF URL, not your personal address, private link or logs containing secrets.

## Upgrade from 0.2.x

The older host-side timer is legacy. Preserve its schedule and subscription token before migrating. Reconfigure the integration with the official street, or provide a local migration file from the old collector configuration. After verifying native extraction and the old ICS URL, disable the old timer and any duplicate reminder automations. Keep the backup; never edit HA storage files while HA is running.

