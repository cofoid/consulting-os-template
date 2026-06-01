#!/usr/bin/env python3
"""Emit a pointer-only manifest of unread Primary inbox messages for /inbox-triage.

Reads `operations/inbox-cache.jsonl` ({email}@{org}.com canonical), filters to
active+unread+Primary, enriches each row with contact / follow-up / interaction
context from local JSONL caches, and emits a JSON manifest to stdout. Each row
carries pointers (message_id, snippet, contact metadata) plus a pre-written
`dispatch_prompt` the orchestrator hands to a sub-agent verbatim.

The manifest does NOT carry message bodies. To classify, the sub-agent must
fetch the body itself via `get_inbox_message.py`. This is the structural gate
that keeps Sonnet's orchestrator context bounded — there is no body to inline.

Usage:
  agents/scripts/.venv/bin/python3 agents/scripts/inbox_triage_preflight.py
  agents/scripts/.venv/bin/python3 agents/scripts/inbox_triage_preflight.py --bundle {workspace}
  agents/scripts/.venv/bin/python3 agents/scripts/inbox_triage_preflight.py --max 10

Output schema (stdout):
  {
    "meta": {"total_unread": N, "manifest_rows": M, "bundle": "id|null",
             "synced_at": "ISO-8601", "stale_minutes": int},
    "rows": [
      {"row": 1, "message_id": "...", "thread_id": "...",
       "from_email": "...", "from_name": "...",
       "subject": "...", "snippet": "...", "date": "...",
       "labels": [...],
       "contact": {...} | null,
       "open_follow_ups": [...],
       "last_interaction": {...} | null,
       "dispatch_prompt": "..."},
      ...
    ]
  }

Exit codes: 0 success; 1 cache missing / unreadable.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def find_repo_root():
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def load_jsonl(path):
    if not path.is_file():
        return
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "_schema" in rec or "_cache" in rec:
                continue
            yield rec


def materialize_latest(records, key="id"):
    """Return dict keyed by record id, last write wins."""
    latest = {}
    for r in records:
        k = r.get(key)
        if k:
            latest[k] = r
    return latest


def parse_from_header(from_header):
    """Parse 'Name <email@addr>' or bare 'email@addr' into (name, email)."""
    if not from_header:
        return ("", "")
    s = from_header.strip()
    if "<" in s and ">" in s:
        name = s[: s.index("<")].strip().strip('"')
        email = s[s.index("<") + 1 : s.index(">")].strip().lower()
        return (name, email)
    return ("", s.lower())


def is_primary(labels):
    """{email}@{org}.com Primary = explicit CATEGORY_PERSONAL label."""
    return "CATEGORY_PERSONAL" in (labels or [])


def matches_bundle(from_email, bundle_domains):
    if not bundle_domains:
        return True
    return any(from_email.endswith("@" + d) or from_email.endswith("." + d) for d in bundle_domains)


def load_bundle_domains(root, bundle_id):
    """Return list of email_domains from clients/registry.jsonl for bundle, or None."""
    if not bundle_id or bundle_id == "operational":
        return None
    reg = root / "clients/registry.jsonl"
    for r in load_jsonl(reg):
        if r.get("id") == bundle_id:
            doms = r.get("email_domains") or []
            return [d.lower() for d in doms] if doms else None
    return None


def find_contact_by_email(email, contacts_by_id):
    e = (email or "").lower()
    if not e:
        return None
    for c in contacts_by_id.values():
        if (c.get("email") or "").lower() == e:
            return c
    return None


def open_followups_for_contact(contact_id, fu_latest):
    if not contact_id:
        return []
    out = []
    for fu in fu_latest.values():
        if fu.get("contact_id") != contact_id:
            continue
        status = fu.get("status")
        if status not in ("pending", "active"):
            continue
        out.append(
            {
                "id": fu.get("id"),
                "type": fu.get("type"),
                "description": (fu.get("description") or "")[:120],
                "due_date": fu.get("due_date"),
            }
        )
    out.sort(key=lambda f: f.get("due_date") or "9999")
    return out


def last_interaction_for_contact(contact_id, interactions):
    if not contact_id:
        return None
    matches = [i for i in interactions if i.get("contact_id") == contact_id]
    if not matches:
        return None
    matches.sort(key=lambda i: i.get("date") or "", reverse=True)
    top = matches[0]
    return {
        "date": top.get("date"),
        "type": top.get("type"),
        "context": (top.get("context") or "")[:100],
    }


def build_dispatch_prompt(row_index, row):
    """Pre-written sub-agent prompt. Sub-agent fetches body, classifies, returns structured JSON."""
    contact_block = "Unknown sender (not in contacts)."
    if row.get("contact"):
        c = row["contact"]
        contact_block = (
            f"Known contact: {c.get('name')} ({c.get('email')}) — "
            f"tier={c.get('tier') or 'unknown'}, "
            f"relationship={c.get('relationship_type') or 'unknown'}, "
            f"org={c.get('organization') or '—'}"
        )
    fu_block = "No open follow-ups."
    if row.get("open_follow_ups"):
        fus = row["open_follow_ups"]
        fu_block = "Open follow-ups: " + "; ".join(
            f"{f['id']} (due {f.get('due_date') or '—'}): {f.get('description')}" for f in fus[:3]
        )
    last_block = "No prior interactions logged."
    li = row.get("last_interaction")
    if li:
        last_block = f"Last interaction: {li.get('date')} ({li.get('type')}) — {li.get('context')}"

    return f"""You are classifying a single Gmail message for /inbox-triage. Return ONLY a single JSON object on stdout — no prose, no preamble.

**Message pointer:**
- message_id: {row['message_id']}
- from: {row['from_name']} <{row['from_email']}>
- subject: {row['subject']}
- date: {row['date']}
- snippet: {row['snippet']}

**Context (from caches, no fetch needed):**
- {contact_block}
- {fu_block}
- {last_block}

**Step 1 — Fetch the body.** Run this Bash command exactly:
  agents/scripts/.venv/bin/python3 agents/scripts/get_inbox_message.py {row['message_id']} --json

**Step 2 — Classify.** Read the body and pick one action:
  REPLY            — direct question/request to {user}, deliverable, meeting request needing manual scheduling
  REPLY-QUICK      — simple ack ("thanks", "got it"), brief "noted"
  DEFER            — needs thoughtful response but no deadline pressure, or {user} must research first
  ARCHIVE          — automated notification, slipped-past-filter newsletter, completed transaction
  CREATE-FOLLOW-UP — mentions a future event/deliverable to track without immediate reply
  DELEGATE         — better handled by someone else
  FYI              — informational, no response expected (CC, status update, broadcast)

**Step 3 — Return JSON only.** Output exactly this shape on stdout, then stop:
  {{"row": {row_index}, "message_id": "{row['message_id']}", "action": "<one of the seven>", "reasoning": "<one sentence>", "suggested_action": "<one short imperative sentence {user} can act on>"}}

**Rules:**
- Read-only. Do not write files, draft replies, or call MCP tools.
- One JSON object on stdout, nothing else. No markdown fences.
- If body fetch fails, return action="ARCHIVE" and reasoning="body fetch failed: <error>"."""


def main():
    p = argparse.ArgumentParser(description="Emit pointer manifest for /inbox-triage.")
    p.add_argument("--bundle", default=None, help="Bundle id from clients/registry.jsonl (filters by email_domains)")
    p.add_argument("--max", type=int, default=25, help="Cap manifest rows (default 25)")
    args = p.parse_args()

    root = find_repo_root()
    if not root:
        print(json.dumps({"error": "repo root not found"}), file=sys.stderr)
        sys.exit(1)

    cache_path = root / "operations/inbox-cache.jsonl"
    state_path = root / "operations/.inbox-sync-state.json"
    if not cache_path.is_file():
        print(json.dumps({"error": f"inbox cache missing at {cache_path}; run /sync-inbox first"}), file=sys.stderr)
        sys.exit(1)

    # Materialize latest active row per message id (cache is append-only with archive+append).
    latest_by_id = {}
    for r in load_jsonl(cache_path):
        mid = r.get("id")
        if mid:
            latest_by_id[mid] = r

    active_unread = [r for r in latest_by_id.values() if r.get("status") == "active" and r.get("unread") and is_primary(r.get("labels"))]
    active_unread.sort(key=lambda r: r.get("date") or "", reverse=True)

    bundle_domains = load_bundle_domains(root, args.bundle) if args.bundle else None
    if bundle_domains:
        active_unread = [r for r in active_unread if matches_bundle(parse_from_header(r.get("from"))[1], bundle_domains)]

    capped = active_unread[: args.max]

    contacts_by_id = materialize_latest(load_jsonl(root / "network/contacts.jsonl"))
    fu_latest = materialize_latest(load_jsonl(root / "network/follow-ups.jsonl"))
    interactions = list(load_jsonl(root / "network/interactions.jsonl"))

    rows = []
    for idx, msg in enumerate(capped, start=1):
        from_name, from_email = parse_from_header(msg.get("from"))
        contact_rec = find_contact_by_email(from_email, contacts_by_id)
        contact_block = None
        if contact_rec:
            contact_block = {
                "id": contact_rec.get("id"),
                "name": contact_rec.get("name"),
                "email": contact_rec.get("email"),
                "tier": contact_rec.get("tier"),
                "relationship_type": contact_rec.get("relationship_type"),
                "organization": contact_rec.get("organization"),
            }
        contact_id = contact_rec.get("id") if contact_rec else None
        fus = open_followups_for_contact(contact_id, fu_latest)
        last_int = last_interaction_for_contact(contact_id, interactions)

        row = {
            "row": idx,
            "message_id": msg.get("id"),
            "thread_id": msg.get("thread_id"),
            "from_email": from_email,
            "from_name": from_name,
            "subject": msg.get("subject") or "(no subject)",
            "snippet": (msg.get("snippet") or "")[:200],
            "date": msg.get("date"),
            "labels": msg.get("labels") or [],
            "contact": contact_block,
            "open_follow_ups": fus,
            "last_interaction": last_int,
        }
        row["dispatch_prompt"] = build_dispatch_prompt(idx, row)
        rows.append(row)

    synced_at = None
    stale_minutes = None
    if state_path.is_file():
        try:
            state = json.loads(state_path.read_text())
            synced_at = state.get("last_sync_at")
            if synced_at:
                # Best-effort: parse ISO 8601, compute minutes since.
                try:
                    if synced_at.endswith("Z"):
                        synced_at_dt = datetime.fromisoformat(synced_at[:-1]).replace(tzinfo=timezone.utc)
                    else:
                        synced_at_dt = datetime.fromisoformat(synced_at)
                    if synced_at_dt.tzinfo is None:
                        synced_at_dt = synced_at_dt.replace(tzinfo=timezone.utc)
                    stale_minutes = int((datetime.now(timezone.utc) - synced_at_dt).total_seconds() // 60)
                except ValueError:
                    pass
        except (OSError, json.JSONDecodeError):
            pass

    manifest = {
        "meta": {
            "total_unread_primary": len(active_unread),
            "manifest_rows": len(rows),
            "bundle": args.bundle,
            "synced_at": synced_at,
            "stale_minutes": stale_minutes,
        },
        "rows": rows,
    }
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
