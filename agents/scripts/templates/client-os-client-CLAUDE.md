# {client} — Client Workspace

## Engagement

- **Client:** {client}
- **Engagement type:** subcontract-{agency}
- **Status:** active
- **Notes:** Subcontracting through the partner agency ({agency}) at $XXX/hr. Scope: evaluation of the client's core system and processes. Kickoff [date] with Jordan Lee and Sam Rivera. Pat Morgan (Ops Director) handles contracting and provisioned the agency email. Alex Chen at {vendor} is external collaborator.

## Key contacts

| Name | Role | Email |
|------|------|-------|
| Jordan Lee | Managing Director Leadership Empowerment | jordan.lee@{agency}.com |
| Sam Rivera | Consultant | sam.rivera@{agency}.com |
| Pat Morgan | Director of Operations | pat.morgan@{agency}.com |
| Alex Chen | {vendor} | alex.chen@{vendor}.com |

Full contact records in `contacts.jsonl` (same directory).

## Available tools on the agency laptop

| Tool | MCP | Notes |
|------|-----|-------|
| Meeting notes | `mcp__claude_ai_Granola__*` / `mcp__granola__*` | Transcripts and search across meetings |

Google MCPs (Gmail, Calendar, Drive, Docs, Sheets) are NOT available here — the agency laptop is on a Microsoft identity. If a task needs them, route it to consulting-os on {user}'s Mac.

## Writing style

Before drafting any communication, email, or written content, read `../identity/voice.md` (or this directory's `voice.md` — identical) and apply the `/writing-style` skill. {user}'s voice is casual professional, short paragraphs, no AI slop. Default email sign-off is "Cheers,".

## Task management

This engagement tracks tasks in `TASKS.md` (this directory).

- **Format:** Markdown checklist grouped by priority (P1, P2) under `## Active`, completed items under `## Done`
- **Completing a task:** Move the line to `## Done` with a date suffix: `- [x] ~~Task description~~ (YYYY-MM-DD)`
- **Adding a task:** Append under the appropriate priority heading in `## Active`
- **Cross-repo signals:** If consulting-os needs to know something (a follow-up, a captured insight, a completed deliverable), write it to the outbox instead of editing consulting-os files directly. The outbox is processed when {user}'s Mac pulls the {client}-os repo.

## Outbox

When you need consulting-os to process something (log a follow-up, capture knowledge, record a task completion), append a JSON event to `outbox.jsonl` in this directory via `agents/scripts/append_jsonl.py`. Direct Edit/Write on `outbox.jsonl` is blocked by the guard hook.

### Event format

Each line is a JSON object:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| id | string | yes | `OB-{client}-YYYY-MM-DD-NNN` (sequential within day) |
| type | string | yes | Currently: `task_completed`, `knowledge_captured`, `follow_up_triggered` |
| timestamp | string | yes | ISO 8601 |
| source | string | yes | `{client}-os` (this repo) |
| client | string | optional | `{client}` |
| subject | string | optional | Short summary |
| recipients | array | optional | For follow-up events |
| status | string | optional | `pending` / `processed` |
| notes | string | optional | Free text |

### Rules

- **Append-only.** Never delete or modify existing outbox entries.
- **One event per line.** Standard JSONL.
- **Schema header is line 1.** Do not edit. `append_jsonl.py` validates against it.

## Transcripts

All {client} meeting transcripts should be copied to `transcripts/YYYY-MM-DD_slug.md` after each Granola fetch.

**Naming convention:** `YYYY-MM-DD_[short-slug].md` — date is the meeting date, slug is 2–5 words from the title, lowercase, hyphen-separated.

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

**When:** After fetching from Granola MCP. Write directly via the Write tool — no Python intermediary.

If `.agents/skills/meeting-ingestion-{client}/` is present, prefer that skill — it handles attendee matching against `contacts.jsonl` and action-item extraction into `TASKS.md`.

## Boundaries

**This agent should:**
- Work on delivery tasks scoped to this client
- Manage `TASKS.md` in this directory
- Write outbox events for anything consulting-os needs to know
- Use the Granola MCP for meeting capture

**This agent should NOT:**
- Attempt to call Google MCPs — they're not available here
- Send emails directly — drafts only, for {user}'s review (and most drafting happens on his Mac anyway)
- Duplicate data across this directory and consulting-os — the outbox is the bridge
