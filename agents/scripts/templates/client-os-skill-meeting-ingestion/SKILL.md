---
name: meeting-ingestion-{client}
description: "Capture Granola meeting transcripts into {client}-os, match attendees against client/contacts.jsonl, and extract action items into client/TASKS.md. {client}-only stripped variant of consulting-os meeting-ingestion. Triggers on: ingest meetings, pull Granola meeting, sync meeting notes, process today's {client} meeting, log meeting from Granola."
---

# Meeting Ingestion ({client}-os variant)

Pull {client} meeting data from Granola into `client/transcripts/` and `client/TASKS.md`. Matches attendees against `client/contacts.jsonl`, extracts {user}'s commitments and inbound items as TASKS.md entries, and writes an outbox event so consulting-os can reconcile when {user} pulls the repo.

This is a **stripped variant** of the consulting-os `meeting-ingestion` skill. It does not:

- Use any Google MCP (Gmail, Calendar, Drive — none of those are available here)
- Read `clients/registry.jsonl` or any cross-client config (only one client lives in this repo)
- Cross-reference Slack messages
- Cross-reference email threads
- Backfill `network/contacts.jsonl` or `network/interactions.jsonl` (those don't exist in {client}-os)
- Write to `operations/meetings.jsonl` (that file doesn't exist here either)

What it does: Granola transcript → on-disk markdown + attendee matching + TASKS.md follow-ups + outbox event.

## Prerequisites

1. Granola MCP is authenticated (test with `mcp__claude_ai_Granola__list_meetings` or `mcp__granola__list_meetings`).
2. `client/contacts.jsonl` exists with the {client} contact subset (vended on first build).
3. `client/TASKS.md` exists with Active/Done sections.

## Step 1: Determine scope

Default: today's {client} meetings. Accept overrides like "yesterday", "this week", a specific date, or a specific Granola meeting ID.

Ask {user} if scope is unclear. Solo "notes" sessions count — {user} uses Granola for both meetings and idea capture.

## Step 2: Fetch from Granola

Use the Granola MCP directly. There is no granola-cache here — the cache plumbing is consulting-os infrastructure not vended to {client}-os.

```
mcp__claude_ai_Granola__list_meetings (or mcp__granola__list_meetings)
```

For each candidate meeting in scope:

```
mcp__claude_ai_Granola__get_meeting_transcript (or mcp__granola__get_meeting_transcript)
```

**Use the full UUID** returned by `list_meetings` — passing a partial ID silently misroutes. Verify the UUID matches before fetching the transcript.

## Step 3: Write transcript to disk

For each meeting, write directly to `client/transcripts/YYYY-MM-DD_slug.md` using the **Write tool** (no Python intermediary).

**Naming convention:** `YYYY-MM-DD_[short-slug].md` — slug is 2–5 words from the title, lowercase, hyphen-separated.

**File format:**

```markdown
# [Meeting Title]

**Date:** YYYY-MM-DD
**Time:** HH:MM AM/PM CDT (if known)
**Granola ID:** [uuid]
**Attendees:** [comma-separated names and roles]

---

[raw transcript text]
```

If a file already exists at that path, present a dedup prompt to {user} before overwriting.

## Step 4: Match attendees against client/contacts.jsonl

Read `client/contacts.jsonl` once (it's small — {client} subset only). For each attendee:

1. **Match by email** (exact, case-insensitive). If hit, record `contact_id`.
2. **Match by name** (case-insensitive substring) if no email match.
3. **No match** → propose a contact stub for {user}'s review.

**Self-reference rule.** "{user}" / `{email}@{organization}.com` / the agency-issued email → the user, not a contact. Never create a `{user}-{organization}` row; he is implicit.

Contact stub template (only if {user} approves):

```json
{
  "id": "firstname-lastname",
  "name": "Full Name",
  "role": "",
  "organization": "[from email domain or meeting context]",
  "email": "their@email.com",
  "relationship_type": "unknown",
  "how_met": "Granola meeting: [title] ([date])",
  "last_contact": "YYYY-MM-DD",
  "can_help_with": [],
  "notes": "Auto-created from meeting ingestion. Enrich when more context surfaces."
}
```

Append via:

```bash
agents/scripts/.venv/bin/python3 agents/scripts/append_jsonl.py client/contacts.jsonl --json '<stub-json>'
```

## Step 5: Extract action items from transcript

For each meeting, scan the transcript for:

1. **Commitments {user} made** — specific promises with a verb of action and a recipient. "I'll send the dashboard mockup to Jordan by Friday" = yes. "We should think about this" = no.
2. **Commitments others made to {user}** — things people promised to send, do, or follow up on. These are inbound items {user} is waiting on.
3. **Next steps** — scheduled or agreed-upon future actions (meetings, deadlines, deliverables).
4. **Decisions** — anything explicitly decided in the meeting.

**Disqualifiers:** "I should", "we should", "It would be nice to", "Maybe I'll" — aspirational, not commitments. {user}'s self-directed notes ("I need to remember…") are personal action items, not commitments to others.

## Step 6: Present for review

Show a structured summary before writing anything:

```
## Meeting: [Title] ([date])

**Granola ID:** [uuid]
**Attendees matched:** Jordan Lee (jordan-lee), Sam Rivera (sam-rivera)
**Attendees unmatched:** Casey Kim (propose stub: casey-kim?)

**Summary:** [2-4 sentence summary from transcript]

**{user}'s commitments (→ client/TASKS.md):**
| # | To | What | Due | Priority |
|---|----|------|-----|----------|
| 1 | Jordan | Send revised dashboard mockup | Fri 2026-05-22 | P1 |

**Inbound — expect from others (→ client/TASKS.md as "Awaiting"):**
| # | From | What | Due |
|---|------|------|-----|
| 1 | Sam | Send [client system] data extract | next week |

**Next steps:**
| # | What | Due |
|---|------|-----|
| 1 | Joint deep-dive with Dr. Taylor | TBD |

**Decisions:** [list]

Confirm? [Yes / Edit / Skip]
```

Wait for {user}'s confirmation before writing.

## Step 7: Write to client/TASKS.md

Use the **Edit tool** on `client/TASKS.md`. TASKS.md is NOT protected by the guard hook.

**{user}'s commitments:** Add under `## Active / ### P1` (or P2 if not time-sensitive) using this format:

```
- [ ] [Action] — [recipient/context] (due YYYY-MM-DD, from [meeting slug])
```

**Inbound:** Add under `## Active / ### P2` with an "Awaiting" prefix:

```
- [ ] Awaiting: [What] from [Who] (expected by YYYY-MM-DD, from [meeting slug])
```

**Due date defaults** (when transcript doesn't state one):

| Type | Default due | Rationale |
|---|---|---|
| Thank-you / follow-up email / send-a-note | Next day | Warmth decays fast |
| Intro / connect two people | 3 days | Drafting time |
| Inbound (waiting on someone) | 7 days | Reminder, not {user}'s action |
| Deliverable (send doc, write recommendation) | 7 days or explicit date | Real work required |

## Step 8: Write outbox event

For each meeting ingested, append an outbox event so consulting-os can reconcile when {user} pulls the repo into his Mac. Use the helper:

```bash
agents/scripts/.venv/bin/python3 agents/scripts/append_jsonl.py client/outbox.jsonl --json '<event-json>'
```

Event format:

```json
{
  "id": "OB-{client}-YYYY-MM-DD-NNN",
  "type": "meeting_ingested",
  "timestamp": "YYYY-MM-DDTHH:MM:SS-05:00",
  "source": "{client}-os",
  "client": "{client}",
  "subject": "[meeting title]",
  "status": "pending",
  "notes": "Granola ID: [uuid]. Transcript: client/transcripts/YYYY-MM-DD_slug.md. Action items added: N. Inbound items added: M."
}
```

Direct Edit/Write on `client/outbox.jsonl` is blocked by the guard hook — use `append_jsonl.py`.

## Step 9: Summary

```
## Ingestion Complete — [date range]

Meetings ingested: N
Transcripts written: N
New contacts proposed: N (M created, K declined)
Action items added: N
Inbound items added: M
Outbox events: N
```

## Edge cases

- **No attendees in Granola:** Log meeting, skip attendee matching. Flag: "No attendees — solo notes session?"
- **Solo notes session:** Always ingest. Two types — (a) post-meeting captures from in-person/unrecorded meetings (ask {user} for attendees), (b) idea/task captures (extract work items into TASKS.md).
- **(Clone) meetings:** Recurring calendar events often lack attendee data. Ask {user} for participants.
- **Duplicate Granola meetings for same slot:** Present both, ask {user} which is real.
- **Granola transcription typos:** Apply corrections inline when obvious (e.g., "Cooper" → "Kouper" if context makes it clear). Flag ambiguous ones for {user}.
- **TASKS.md doesn't have a P1 / P2 heading:** Add the heading inline at the right place rather than failing.

## What this skill explicitly does NOT do

These are consulting-os features that don't apply here:

- Client matching against `clients/registry.jsonl` (only one client)
- Email signal cross-referencing
- Slack signal cross-referencing
- `network/interactions.jsonl` writes
- `operations/meetings.jsonl` writes
- granola-cache.jsonl deduplication (no cache here)
- Relationship intelligence routing to `network/contacts/{id}.md` narrative files
- Engagement-health signal extraction (the engagement is the whole repo)
- Closure reconciliation against `follow-ups.jsonl` (no such file here)

If {user} asks for any of those, surface that the work belongs in consulting-os on his Mac and stop.
