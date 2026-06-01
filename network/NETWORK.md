# Network Module

Load this file when working with contacts, relationship management, interaction logging, follow-ups, or introductions.

## File Inventory

| File | Format | Purpose |
|------|--------|---------|
| `contacts.jsonl` | JSONL | People database with relationship context |
| `interactions.jsonl` | JSONL | Interaction log (meetings, emails, touchpoints) |
| `follow-ups.jsonl` | JSONL | Follow-up commitments with lifecycle tracking (action + cadence types) |
| `circles.yaml` | YAML | Relationship tiers: cadence expectations and health scoring thresholds |
| `contacts/` | Directory | Individual contact files with narrative detail beyond JSONL fields. Written by meeting-ingestion / inbox-triage workflows (if installed) or by hand. |
| `crm.db` | SQLite | Derived query index (.gitignored) — rebuilt from JSONL via `/sqlite-rebuild` |

## Workflows

### Who is X?

Run `/contact-lookup` skill, or manually:

1. Search `contacts.jsonl` for name/org match
2. Check `contacts/` for detailed notes if a file exists
3. Check `interactions.jsonl` for recent touchpoints
4. Check `follow-ups.jsonl` for open commitments
5. Check `clients/registry.jsonl` if the person may be client-related

### Prepare for meeting

Run `/pre-meeting-brief` skill, which synthesizes:

1. Contact profiles for all attendees
2. Last 3-5 interactions per attendee
3. Open follow-ups with attendees
4. Recent Gmail threads and Granola transcripts
5. Prior meeting history from `operations/meetings.jsonl`

### Log interaction with X

1. Find or create contact in `contacts.jsonl`
2. Append to `interactions.jsonl` with: date, contact, type, context, follow_up
3. If the interaction creates a commitment, append to `follow-ups.jsonl`
4. Update `contacts/` narrative file if the interaction is significant

### Review follow-ups

Run `/follow-up-review` skill (daily or weekly mode):

1. Materialize current state of each follow-up from `follow-ups.jsonl` (latest entry per ID)
2. Surface overdue, due today, and due this week
3. Accept actions: complete, defer, expire (writes new JSONL line with updated status)
4. Weekly mode adds cadence follow-ups and summary statistics

### Relationship health check

Run `/relationship-health` skill:

1. Read contacts with `tier` field set
2. Compute health score from interaction recency using decay rates in `circles.yaml`
3. Flag contacts below tier health threshold
4. Suggest re-engagement actions

### Rebuild SQLite index

Run `/sqlite-rebuild` skill:

1. Reads `contacts.jsonl`, `interactions.jsonl`, `follow-ups.jsonl`
2. Creates/replaces `crm.db` with materialized tables and FTS5 indexes
3. Used for complex queries on large contact sets (500+ contacts)

### Find stale contacts

1. Run `/relationship-health` skill, or manually:
2. Cross-reference `contacts.jsonl`, `interactions.jsonl`, and `circles.yaml`
3. Flag inner-circle and key contacts with no recent interactions
4. Suggest outreach actions

### Prepare for introduction

1. Search `contacts.jsonl` for both parties
2. Review `interactions.jsonl` for recent context with each
3. Check `circles.yaml` for relationship tier
4. Draft intro message (read `identity/voice.md` first)

## Rules

- **contacts.jsonl is append-only.** Update existing contacts by appending a new entry with the same identifier and updated fields. Never delete entries.
- **interactions.jsonl is append-only.** Every logged touchpoint is permanent.
- **follow-ups.jsonl is event-sourced.** State changes (complete, defer, expire) append a new line with the same ID and updated status. Current state = latest line per ID.
- **Contact markdown files** in `contacts/` provide narrative detail — relationship history, personal context, preferences — that doesn't fit in JSONL fields.
- **circles.yaml defines tier configuration** — cadence expectations and health scoring thresholds. Tier membership lives on the contact record (`tier` field), not in circles.yaml.
- **crm.db is derived.** Never committed to Git. Rebuilt from JSONL files on demand via `/sqlite-rebuild`.
- **Cross-reference, don't duplicate.** Client-specific context lives in `clients/registry.jsonl`. Network records reference clients by name, not by copying client data.
- **All JSONL entries use ISO 8601 dates** and include all required schema fields.
- **Read `identity/voice.md` first** before drafting any outreach messages or introductions.
