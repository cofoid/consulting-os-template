# Operations Module

Load this file when working on tasks, goals, reviews, meeting notes, or business metrics.

## File Inventory

| File | Format | Purpose |
|------|--------|---------|
| `todos.md` | Markdown | Task list with priority levels (P0-P3) |
| `goals.yaml` | YAML | OKRs and strategic goals |
| `meetings.jsonl` | JSONL | Meeting notes with attendees, decisions, and action items |
| `metrics.jsonl` | JSONL | Business and engagement metrics |
| `reviews/` | Directory | Weekly and monthly review documents |
| `backlog.md` | Markdown | consulting-os system features, enhancements, and tech debt |
| `sent-messages.jsonl` | JSONL | Sent email cache — managed by `agents/scripts/sync_sent_mail.py`, not append-only |
| `upcoming-events.jsonl` | JSONL | Calendar event cache — managed by `agents/scripts/sync_calendar.py`, not append-only |
| `mileage/` | Directory | Business mileage tracking (trips.jsonl, locations.yaml) |

## Workflows

### Weekly review

1. Read `todos.md` for current task status
2. Read `goals.yaml` for OKR progress
3. Pull this week's calendar events via `hardened-workspace__get_events`
4. Query Granola for this week's meeting transcripts and action items
5. Search email via `hardened-workspace` for client threads this week
6. Review `metrics.jsonl` for trends
7. Run `agents/scripts/weekly_review.py` if available
8. Update `todos.md` -- move completed items to Done, reprioritize
9. Create review document in `reviews/`

### Log meeting (single)

1. Check Granola for meeting transcript (`query_granola_meetings` or `get_meeting_transcript`)
2. Append to `meetings.jsonl` with: date, attendees, topic, decisions, action_items, granola_id
3. Create tasks from action items in `todos.md` (or client `TASKS.md` if client-specific)
4. Cross-reference `network/contacts.jsonl` for attendee context if needed

### Ingest meetings from Granola (bulk)

Use the `/meeting-ingestion` skill for batch processing.

1. Fetch meetings from Granola for the date range (default: last 7 days)
2. Deduplicate against existing `meetings.jsonl` entries (by `granola_id`)
3. Match meetings to clients via `clients/registry.jsonl`
4. Link attendees to `network/contacts.jsonl`, create stubs for unknowns
5. Append meeting records to `meetings.jsonl` with summary, key_topics, decisions, action_items
6. Log interactions in `network/interactions.jsonl` for each attendee
7. Extract action items into `operations/todos.md` or client `TASKS.md`

### Update tasks

1. Edit `todos.md` directly
2. Move completed items to Done section with date: `- [x] ~~Task~~ (YYYY-MM-DD)`
3. New tasks get a priority level: P0 (urgent), P1 (important), P2 (normal), P3 (someday)

### Track metric

1. Append to `metrics.jsonl` with: date, metric_name, value, context
2. Reference from `goals.yaml` if the metric maps to an OKR

### Track mileage

Use the `/mileage-tracker` skill. See `mileage/MILEAGE.md` for full details.

1. Scan `{email}@{org}.com` calendar for business events in date range
2. Match events to clients via `clients/registry.jsonl`
3. Confirm routes with {user} (multi-event days get interactive review)
4. Calculate distances from `mileage/locations.yaml` cache
5. Append confirmed trips to `mileage/trips.jsonl`

### Monthly review

1. Collect weekly reviews from `reviews/`
2. Assess `goals.yaml` OKR progress
3. Review `metrics.jsonl` trends over the month
4. Identify themes, blockers, and adjustments
5. Create monthly review in `reviews/`

## Priority Levels

| Level | Meaning | Response time |
|-------|---------|---------------|
| P0 | Urgent -- blocking or time-sensitive | Same day |
| P1 | Important -- high impact, near-term | This week |
| P2 | Normal -- standard work | This sprint |
| P3 | Someday -- ideas, low priority | When capacity allows |

## Rules

- **meetings.jsonl is append-only.** Every meeting record is permanent.
- **metrics.jsonl is append-only.** Each data point gets its own line.
- **Client-specific tasks belong in client TASKS.md**, not here. `todos.md` tracks practice-level work: networking, content creation, business development.
- **System features go in `backlog.md`**, not `todos.md`. If a task builds a capability into consulting-os itself, it's backlog. If {user} does it personally, it's a todo.
- **Completed tasks get a date stamp:** `- [x] ~~Task~~ (YYYY-MM-DD)`
- **goals.yaml is edited in place.** Keep existing comments. Update progress inline.
- **All JSONL entries use ISO 8601 dates** and include all required schema fields.
- **Reviews follow a consistent naming pattern:** `YYYY-MM-DD-weekly.md` or `YYYY-MM-monthly.md`
