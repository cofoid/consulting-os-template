# Checklist: External Write

Applies when a skill creates or modifies an artifact outside consulting-os — Gmail drafts, Canva designs, Google Docs, Jira tickets, Confluence pages, Slack messages.

## Before creating the external artifact

1. Present the artifact to {user} for review in the conversation
2. Verify the correct account/workspace:
   - `hardened-workspace` MCP = {email}@{org}.com (DEFAULT)
   - `Gmail` / `Google Calendar` MCP = {email}@{workspace}.com (ONLY for {workspace} context)
3. Create in the external system only after {user} explicitly approves

## After a Gmail send lands (post-send tracking)

**Load-bearing rule.** Sending email without creating an awaiting-reply follow-up is how outreach leaks out of the tracking system. Validated across multiple real threads {user} remembered but the system was not surfacing. Section 4 of `reconcile_followups.py` is a net, not a substitute. See the outreach-tracking-gap debug report in `knowledge/debug/`.

After {user} confirms a Gmail send has gone through, append a follow-up to `network/follow-ups.jsonl` covering the awaiting-reply state. Apply tiered defaults by email type:

| Email type | Default due | Signal words |
|---|---|---|
| Thank-you / "send a note" / warmth | today + 1d | "thank", "follow up with", "send a note", "reach out to" |
| Intro / connect two people | today + 3d | "introduce", "connect", "put in touch" |
| Deliverable / "send the doc" / substantive ask | today + 7d | "send the", "write", "put together", "prepare", "draft" |
| General outbound with a question / expectation of reply | today + 5d | default when none of the above matches |

Follow-up record shape:

```json
{
  "id": "FU-YYYY-MM-DD-NNN",
  "contact_id": "<resolved from recipient email>",
  "type": "action",
  "description": "Follow up on <short subject or ask> — await reply",
  "due_date": "<today + tier>",
  "status": "pending",
  "created_date": "<today>",
  "created_from": "external-write:gmail-send",
  "notes": "Post-send tracking FU. Original subject: <subject>. Thread: <thread_id if available>."
}
```

Append via `agents/scripts/append_jsonl.py network/follow-ups.jsonl`.

**Exceptions — do NOT create a post-send FU when:**
- The send closes an existing open FU (a reply/closure signal will come through `reconcile_followups.py` Section 1 naturally).
- The recipient is `{user}-{org}` (self-emails).
- The email is a pure FYI with no expectation of response (no question, no ask, not a delivery).
- {user} explicitly says "no follow-up needed" for this send.

When in doubt, create the FU. A stray FU is easier to close than a leaked thread is to recover.
