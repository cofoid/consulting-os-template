#!/usr/bin/env python3
"""Assemble captured context for drafting an email to a contact.

Returns a structured JSON bundle of everything consulting-os knows about
recent exchanges with a contact, intended as the source material a drafting
agent must cite before producing prose. Read-only — never writes.

Inputs:
  --contact X       Contact id (e.g., jordan-lee), email, or first/full name
  --topic Y         Optional keyword to filter meetings/threads/FUs
  --days N          Lookback window for threads/interactions (default 60)
  --transcript-lines N  Max transcript lines to include per meeting (default 50)

Output: JSON on stdout with these sections, each empty-array if nothing found:
  contact               Basic record from contacts.jsonl
  narrative             Content of network/contacts/{id}.md if present
  recent_meetings       Meetings where contact is an attendee, most recent first
  open_follow_ups       Pending/active FUs involving this contact
  recent_threads        Email threads (sent + received), grouped by thread_id,
                        most recent first
  recent_interactions   Last N interaction log entries for this contact
  past_sends_to_contact Prior sent messages to this contact's email
                        (for voice/phrasing patterns)
  source_count          Total citations available. 0 means cold-draft path.

The calling skill uses this bundle to produce a sourced draft. If
source_count == 0, the skill should switch to the cold-draft path (full
voice ceremony) or stop and ask {user} for context.

Usage:
  agents/scripts/.venv/bin/python3 agents/scripts/assemble_email_context.py \\
    --contact jordan-lee

  agents/scripts/.venv/bin/python3 agents/scripts/assemble_email_context.py \\
    --contact jordan-lee --topic "project kickoff" --days 30
"""

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta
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


def parse_date(s):
    if not s:
        return None
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def resolve_contact(identifier, contacts):
    """Resolve a contact id, email, or name to a contact record."""
    ident = (identifier or "").lower().strip()
    # Exact id match
    for c in contacts:
        if c.get("id") == ident:
            return c
    # Exact email match
    for c in contacts:
        if (c.get("email") or "").lower() == ident:
            return c
    # Name match (case-insensitive; full name or first name)
    hits_full = []
    hits_first = []
    for c in contacts:
        name = (c.get("name") or "").lower()
        if not name:
            continue
        if name == ident:
            hits_full.append(c)
        elif name.split()[0] == ident:
            hits_first.append(c)
    if len(hits_full) == 1:
        return hits_full[0]
    if hits_full:
        # Ambiguous — return first with a note? For now return first.
        return hits_full[0]
    if len(hits_first) == 1:
        return hits_first[0]
    return None


def topic_match(text, topic):
    if not topic:
        return True
    t = topic.lower()
    return t in (text or "").lower()


def main():
    parser = argparse.ArgumentParser(
        description="Assemble captured context for drafting an email."
    )
    parser.add_argument("--contact", required=True,
                        help="Contact id, email, or name")
    parser.add_argument("--topic", default=None,
                        help="Optional topic filter")
    parser.add_argument("--days", type=int, default=60,
                        help="Lookback window for threads/interactions (default 60)")
    parser.add_argument("--transcript-lines", type=int, default=50,
                        help="Max transcript lines per meeting (default 50)")
    args = parser.parse_args()

    root = find_repo_root()
    if not root:
        print(json.dumps({"error": "repo root not found"}))
        sys.exit(1)

    today = date.today()
    cutoff = today - timedelta(days=args.days)

    # Load contacts (materialize latest per id)
    contacts_raw = list(load_jsonl(root / "network/contacts.jsonl"))
    latest_contact = {}
    for c in contacts_raw:
        cid = c.get("id")
        if cid:
            latest_contact[cid] = c
    contacts = list(latest_contact.values())

    contact = resolve_contact(args.contact, contacts)
    if contact is None:
        print(json.dumps({
            "error": f"no contact found for '{args.contact}'",
            "contact_found": False,
            "thread_count": 0,
            "source_count": 0,
        }))
        sys.exit(0)

    cid = contact.get("id")
    cemail = (contact.get("email") or "").lower()
    cname = contact.get("name") or ""

    bundle = {
        "contact": contact,
        "contact_found": True,
        "thread_count": 0,
        "narrative": None,
        "recent_meetings": [],
        "open_follow_ups": [],
        "recent_threads": [],
        "recent_interactions": [],
        "past_sends_to_contact": [],
        "source_count": 0,
    }

    # Narrative file
    narrative_path = root / "network/contacts" / f"{cid}.md"
    if narrative_path.is_file():
        bundle["narrative"] = {
            "path": str(narrative_path.relative_to(root)),
            "content": narrative_path.read_text(),
        }

    # Meetings where contact appears as attendee
    meetings = list(load_jsonl(root / "operations/meetings.jsonl"))
    matched_meetings = []
    for m in meetings:
        attendees = m.get("attendees") or []
        hit = False
        for a in attendees:
            if not isinstance(a, dict):
                continue
            if a.get("contact_id") == cid:
                hit = True
                break
            aemail = (a.get("email") or "").lower()
            if cemail and aemail == cemail:
                hit = True
                break
            aname = (a.get("name") or "").lower()
            if cname and aname == cname.lower():
                hit = True
                break
        if not hit:
            continue
        mdate = parse_date(m.get("date"))
        if mdate is None or mdate < cutoff:
            continue
        # Topic filter against summary/title/topics
        searchable = " ".join([
            m.get("title") or "",
            m.get("summary") or "",
            " ".join(m.get("key_topics") or []),
            " ".join(m.get("action_items") or []) if isinstance(
                m.get("action_items"), list) and all(
                    isinstance(x, str) for x in (m.get("action_items") or [])
                ) else "",
        ])
        if not topic_match(searchable, args.topic):
            continue
        # Pull transcript excerpt from cache if available
        transcript_excerpt = None
        gid = m.get("granola_id")
        if gid:
            # Scan cache rows for the longest transcript on this gid
            best_transcript = None
            for r in load_jsonl(root / "operations/granola-cache.jsonl"):
                if r.get("granola_id") != gid:
                    continue
                t = r.get("transcript") or ""
                if t and (best_transcript is None or len(t) > len(best_transcript)):
                    best_transcript = t
            if best_transcript:
                lines = best_transcript.splitlines()
                if len(lines) > args.transcript_lines:
                    transcript_excerpt = (
                        "\n".join(lines[:args.transcript_lines])
                        + f"\n... [{len(lines) - args.transcript_lines} more lines in cache]"
                    )
                else:
                    transcript_excerpt = "\n".join(lines)
        matched_meetings.append({
            "id": m.get("id"),
            "date": m.get("date"),
            "title": m.get("title"),
            "summary": m.get("summary"),
            "decisions": m.get("decisions") or [],
            "action_items": m.get("action_items") or [],
            "granola_id": gid,
            "transcript_excerpt": transcript_excerpt,
        })
    matched_meetings.sort(key=lambda x: x.get("date") or "", reverse=True)
    bundle["recent_meetings"] = matched_meetings

    # Open follow-ups — materialize latest per FU id
    fus = list(load_jsonl(root / "network/follow-ups.jsonl"))
    latest_fu = {}
    for fu in fus:
        fid = fu.get("id")
        if fid:
            latest_fu[fid] = fu
    for fu in latest_fu.values():
        if fu.get("contact_id") != cid:
            continue
        if fu.get("status") not in ("pending", "active"):
            continue
        if args.topic and not topic_match(
            (fu.get("description") or "") + " " + (fu.get("notes") or ""),
            args.topic,
        ):
            continue
        bundle["open_follow_ups"].append({
            "id": fu.get("id"),
            "type": fu.get("type"),
            "description": fu.get("description"),
            "due_date": fu.get("due_date"),
            "created_date": fu.get("created_date"),
            "created_from": fu.get("created_from"),
            "notes": fu.get("notes"),
        })

    # Recent threads — group sent+received by thread_id, most recent first
    sent = list(load_jsonl(root / "operations/sent-messages.jsonl"))
    received = list(load_jsonl(root / "operations/received-messages.jsonl"))

    threads_by_id = {}
    def add_message(msg, direction):
        msg_date = parse_date(msg.get("date"))
        if msg_date is None or msg_date < cutoff:
            return
        tid = msg.get("thread_id") or ""
        if args.topic and not topic_match(msg.get("subject", ""), args.topic):
            return
        # Filter to messages involving the contact
        involved = False
        if direction == "sent":
            for recip in (msg.get("to") or []) + (msg.get("cc") or []):
                if (recip.get("email") or "").lower() == cemail:
                    involved = True
                    break
        else:  # received
            from_email = ""
            fr = msg.get("from") or {}
            if isinstance(fr, dict):
                from_email = (fr.get("email") or "").lower()
            if from_email == cemail:
                involved = True
        if not involved:
            return
        if tid not in threads_by_id:
            threads_by_id[tid] = {
                "thread_id": tid,
                "subject": msg.get("subject"),
                "messages": [],
                "latest": msg_date.isoformat(),
            }
        threads_by_id[tid]["messages"].append({
            "direction": direction,
            "date": msg_date.isoformat(),
            "subject": msg.get("subject"),
            "snippet": msg.get("snippet"),
        })
        if msg_date.isoformat() > threads_by_id[tid]["latest"]:
            threads_by_id[tid]["latest"] = msg_date.isoformat()

    for m in sent:
        add_message(m, "sent")
    for m in received:
        add_message(m, "received")

    threads = list(threads_by_id.values())
    for t in threads:
        t["messages"].sort(key=lambda x: x["date"], reverse=True)
    threads.sort(key=lambda t: t["latest"], reverse=True)
    bundle["recent_threads"] = threads

    # Recent interactions
    ints = list(load_jsonl(root / "network/interactions.jsonl"))
    for r in ints:
        if r.get("contact_id") != cid:
            continue
        idate = parse_date(r.get("date"))
        if idate is None or idate < cutoff:
            continue
        if args.topic and not topic_match(r.get("context", ""), args.topic):
            continue
        bundle["recent_interactions"].append({
            "id": r.get("id"),
            "date": r.get("date"),
            "type": r.get("type"),
            "context": r.get("context"),
            "follow_up_id": r.get("follow_up_id"),
        })
    bundle["recent_interactions"].sort(key=lambda x: x.get("date") or "",
                                        reverse=True)

    # Past sends to contact — full archive, not windowed
    # (useful for voice/phrasing patterns from older correspondence)
    for m in sent:
        for recip in (m.get("to") or []) + (m.get("cc") or []):
            if (recip.get("email") or "").lower() == cemail:
                bundle["past_sends_to_contact"].append({
                    "date": m.get("date"),
                    "subject": m.get("subject"),
                    "snippet": m.get("snippet"),
                })
                break
    bundle["past_sends_to_contact"].sort(key=lambda x: x.get("date") or "",
                                          reverse=True)

    # thread_count: number of distinct email threads involving this contact
    bundle["thread_count"] = len(bundle["recent_threads"])

    # Source count: sum of everything
    bundle["source_count"] = (
        (1 if bundle["narrative"] else 0)
        + len(bundle["recent_meetings"])
        + len(bundle["open_follow_ups"])
        + len(bundle["recent_threads"])
        + len(bundle["recent_interactions"])
        + len(bundle["past_sends_to_contact"])
    )

    json.dump(bundle, sys.stdout, indent=2, default=str)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
