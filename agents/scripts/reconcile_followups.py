#!/usr/bin/env python3
"""Cross-reference incoming and outgoing signals against open follow-ups.

Produces Markdown tables of:
  1. Sent emails that may close open follow-ups (sent-mail matching)
  2. Open follow-ups closable via accepted calendar events (calendar matching)
  3. Open follow-ups closable via received replies (reply matching)
  4. Sent emails awaiting reply with no open follow-up (unreplied detection)

The daily-review agent presents these lists to {user} for confirmation — this
script never writes to any JSONL file. Each section is independently numbered
and is omitted entirely if it has no candidates.

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/reconcile_followups.py
    agents/scripts/.venv/bin/python3 agents/scripts/reconcile_followups.py --since 2026-03-28
    agents/scripts/.venv/bin/python3 agents/scripts/reconcile_followups.py --unreplied-days 7

Exit code: always 0 (findings are informational; errors go to stderr).
"""
import argparse
import json
import re
import sqlite3
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path


MTG_ID_RE = re.compile(r"MTG-(\d{4}-\d{2}-\d{2})")

# Contact IDs whose follow-ups are NOT eligible for email/calendar signal
# matching regardless of FU type. `{user}-{org}` is the reserved self-reference:
# {user} sending mail to himself (via CC-self or Calendar-invite forwards) or
# replying to himself is not a closure signal, just an artifact of how the
# inbox is structured. Closure for self-directed FUs routes through
# meeting-ingestion Step 9.5 completion_signals or manual close in
# follow-up-review.
SIGNAL_INELIGIBLE_CONTACT_IDS = frozenset({"{user}-{org}", "unknown"})

# Type-to-signal eligibility. Which signals can close which FU types.
# Default (for unknown/None types): permissive — all signals eligible.
# Rationale:
#   - `inbound` tracks {user} waiting on someone else. {user} sending an email is
#     a nudge, not a closure. The closure signal is the received reply or the
#     accepted meeting that resulted from the ask.
#   - `cadence` and `satisfaction` are recurring check-ins. Any single signal
#     refreshes but does not complete them — they close on their own schedule.
#   - Other types (`action`, `information`, `feedback`, `expansion`, `reminder`,
#     `referral_link`) are one-shot deliverables closed by either a sent email
#     from {user} or a received reply.
TYPE_SIGNAL_ELIGIBILITY = {
    "action":        {"sent": True,  "received": True,  "calendar": True},
    "inbound":       {"sent": False, "received": True,  "calendar": True},
    "cadence":       {"sent": False, "received": False, "calendar": False},
    "satisfaction":  {"sent": False, "received": False, "calendar": False},
    "information":   {"sent": True,  "received": True,  "calendar": True},
    "feedback":      {"sent": True,  "received": True,  "calendar": True},
    "expansion":     {"sent": True,  "received": True,  "calendar": True},
    "reminder":      {"sent": True,  "received": True,  "calendar": True},
    "referral_link": {"sent": True,  "received": True,  "calendar": True},
}


def signal_closes_type(signal_kind: str, fu_type) -> bool:
    """Return True if `signal_kind` ('sent'|'received'|'calendar') is eligible
    to close a FU of the given type. Unknown/None types default to permissive
    (backward-compatible with pre-typed rows)."""
    if fu_type is None:
        return True
    rule = TYPE_SIGNAL_ELIGIBILITY.get(fu_type)
    if rule is None:
        return True
    return rule.get(signal_kind, True)


def excluded_signal_ids(fu):
    """Return the set of signal ids this FU has been told are NOT closures.

    {user} can annotate a FU with `excluded_signals: [{type, id, note}, ...]` to
    persist the reconciliation correction "this thread/event isn't the closure."
    The id is the thread_id (for sent/received mail) or event_id (for calendar).
    Future reconciliation runs filter matches against this set.
    """
    out = set()
    for entry in fu.get("excluded_signals") or []:
        sid = (entry.get("id") or "").strip()
        if sid:
            out.add(sid)
    return out


def anchor_date_for_fu(fu):
    """Return the effective anchor date for matching signals to this follow-up.

    Order of precedence:
      1. Explicit `anchor_date` field (YYYY-MM-DD)
      2. Meeting date parsed from `created_from` when it contains MTG-YYYY-MM-DD-NNN
         (covers `meeting-ingestion:MTG-...`, `granola-trueup:MTG-...`,
         `granola-trueup-ext:MTG-...`, etc.)
      3. `created_date`

    Backfilled follow-ups (logged retroactively) anchor on the meeting rather
    than their creation, so sent/received mail between the meeting and the
    backfill date is included in the match window.
    """
    anchor = parse_date(fu.get("anchor_date"))
    if anchor is not None:
        return anchor
    m = MTG_ID_RE.search(fu.get("created_from") or "")
    if m:
        parsed = parse_date(m.group(1))
        if parsed is not None:
            return parsed
    return parse_date(fu.get("created_date"))


def find_repo_root():
    """Walk up from script location looking for CLAUDE.md."""
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def load_jsonl(path):
    """Read a JSONL file, yielding each parsed line. Skips schema headers and cache headers."""
    if not path.is_file():
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            # Skip schema headers and cache metadata lines
            if "_schema" in record or "_cache" in record:
                continue
            yield record


def materialize_by_id(records, id_field="id"):
    """Materialize JSONL records by ID — last entry wins."""
    state = {}
    for record in records:
        rid = record.get(id_field)
        if rid:
            state[rid] = record
    return state


def _maybe_rebuild_db(root):
    sentinel = root / "agents" / ".db-stale"
    db_path = root / "network" / "crm.db"
    if sentinel.is_file():
        script = root / "agents" / "scripts" / "rebuild_crm_db.py"
        venv_python = root / "agents" / "scripts" / ".venv" / "bin" / "python3"
        python = venv_python if venv_python.exists() else Path(sys.executable)
        result = subprocess.run(
            [str(python), str(script)], capture_output=True, text=True
        )
        if result.returncode == 0:
            try:
                sentinel.unlink()
            except OSError:
                pass
    return db_path


def _decode_json(val):
    """Deserialize a JSON-stringified field back to its original list/dict shape."""
    if not val or not isinstance(val, str):
        return val
    s = val.strip()
    if not s or s[0] not in "[{":
        return val
    try:
        return json.loads(s)
    except (json.JSONDecodeError, ValueError):
        return val


def load_contacts_from_db(conn):
    out = {}
    for row in conn.execute("SELECT * FROM contacts"):
        d = dict(row)
        d["can_help_with"] = _decode_json(d.get("can_help_with"))
        d["tags"] = _decode_json(d.get("tags"))
        if d.get("id"):
            out[d["id"]] = d
    return out


def load_followups_from_db(conn):
    out = {}
    for row in conn.execute("SELECT * FROM follow_ups"):
        d = dict(row)
        d["excluded_signals"] = _decode_json(d.get("excluded_signals")) or []
        if d.get("id"):
            out[d["id"]] = d
    return out


def load_sent_records_from_db(conn):
    """Yield sent message dicts in the original JSONL shape (with `to`/`cc` lists)."""
    for row in conn.execute("SELECT * FROM sent_messages"):
        d = dict(row)
        d["to"] = _decode_json(d.pop("to_addrs", None)) or []
        d["cc"] = _decode_json(d.pop("cc_addrs", None)) or []
        d["labels"] = _decode_json(d.get("labels"))
        yield d


def load_received_records_from_db(conn):
    """Yield received message dicts in the original JSONL shape (with `from` dict)."""
    for row in conn.execute("SELECT * FROM received_messages"):
        d = dict(row)
        d["from"] = _decode_json(d.pop("from_addr", None)) or {}
        d["labels"] = _decode_json(d.get("labels"))
        yield d


def build_contact_email_lookup(contacts):
    """Build contact_id -> lowercase email mapping. Skips contacts without email."""
    lookup = {}
    for cid, contact in contacts.items():
        email = (contact.get("email") or "").strip().lower()
        if email:
            lookup[cid] = email
    return lookup


def build_contact_name_lookup(contacts):
    """Build contact_id -> display name mapping."""
    return {cid: contact.get("name", cid) for cid, contact in contacts.items()}


def parse_date(date_str):
    """Parse a date string into a date object. Handles YYYY-MM-DD and ISO datetime."""
    if not date_str:
        return None
    # Strip to just the date portion for comparison
    date_part = date_str[:10]
    try:
        return datetime.strptime(date_part, "%Y-%m-%d").date()
    except ValueError:
        return None


def extract_sent_emails(sent_records, since_date):
    """Extract sent messages on or after since_date. Returns list of dicts."""
    messages = []
    for record in sent_records:
        msg_date = parse_date(record.get("date"))
        if msg_date is None:
            continue
        if msg_date < since_date:
            continue
        # Collect all recipient emails (to + cc), lowercased
        recipient_emails = set()
        for recipient in record.get("to", []):
            email = (recipient.get("email") or "").strip().lower()
            if email:
                recipient_emails.add(email)
        for recipient in record.get("cc", []):
            email = (recipient.get("email") or "").strip().lower()
            if email:
                recipient_emails.add(email)
        messages.append({
            "date": msg_date,
            "recipient_emails": recipient_emails,
            "subject": record.get("subject", "(no subject)"),
            "thread_id": record.get("thread_id", ""),
        })
    return messages


def format_date_short(d):
    """Format a date as 'Mon DD' (e.g., 'Mar 27')."""
    return d.strftime("%b %d").replace(" 0", " ").replace("  ", " ")


def extract_accepted_events(event_records):
    """Extract calendar events {user} has accepted. Returns list of dicts.

    Each dict has: date (date), summary (str), attendee_emails (set of lower-case)."""
    events = []
    for record in event_records:
        if record.get("my_status") != "accepted":
            continue
        event_date = parse_date(record.get("start"))
        if event_date is None:
            continue
        attendee_emails = set()
        for att in record.get("attendees", []):
            email = (att.get("email") or "").strip().lower()
            if email:
                attendee_emails.add(email)
        if not attendee_emails:
            continue
        events.append({
            "date": event_date,
            "summary": record.get("summary", "(No title)"),
            "attendee_emails": attendee_emails,
            "event_id": record.get("event_id", ""),
        })
    return events


def match_sent_emails(open_followups, contact_emails, contact_names, sent_messages):
    """Match open follow-ups to sent emails. Returns sorted list of candidate dicts."""
    candidates = []
    for fid, fu in open_followups.items():
        contact_id = fu.get("contact_id")
        if not contact_id:
            continue

        if contact_id in SIGNAL_INELIGIBLE_CONTACT_IDS:
            continue

        if not signal_closes_type("sent", fu.get("type")):
            continue

        contact_email = contact_emails.get(contact_id)
        if not contact_email:
            continue

        fu_created = anchor_date_for_fu(fu)
        if fu_created is None:
            continue

        excluded = excluded_signal_ids(fu)
        matching_messages = [
            msg for msg in sent_messages
            if contact_email in msg["recipient_emails"]
            and msg["date"] >= fu_created
            and msg.get("thread_id", "") not in excluded
        ]
        if not matching_messages:
            continue

        # Keep only the most recent sent message for this follow-up
        best_match = max(matching_messages, key=lambda m: m["date"])
        candidates.append({
            "followup_id": fid,
            "description": fu.get("description", ""),
            "contact_name": contact_names.get(contact_id, contact_id),
            "sent_date": best_match["date"],
            "subject": best_match["subject"],
            "thread_id": best_match.get("thread_id", ""),
        })

    # Most recent first, with stable tie-break by followup_id
    candidates.sort(key=lambda c: (c["sent_date"], c["followup_id"]), reverse=True)
    return candidates


def match_calendar_events(open_followups, contact_emails, contact_names, accepted_events):
    """Match open follow-ups to accepted calendar events. Returns sorted list of dicts.

    Calendar matching uses `created_date` as the anchor (not the meeting-date
    override used for mail). A calendar accept is only a meaningful closure
    signal when it post-dates the commitment — a recurring meeting accepted
    months earlier does not close a FU created today.

    Backfilled follow-ups (created_from includes a MTG- meeting id) skip
    calendar matching entirely. The source meeting has already occurred; any
    future event with the contact is unrelated to the retroactive commitment
    and generates noise.
    """
    candidates = []
    for fid, fu in open_followups.items():
        contact_id = fu.get("contact_id")
        if not contact_id:
            continue

        if contact_id in SIGNAL_INELIGIBLE_CONTACT_IDS:
            continue

        if not signal_closes_type("calendar", fu.get("type")):
            continue

        contact_email = contact_emails.get(contact_id)
        if not contact_email:
            continue

        # Skip backfilled FUs — calendar matching doesn't apply to retroactive extractions.
        if MTG_ID_RE.search(fu.get("created_from") or ""):
            continue

        fu_created = parse_date(fu.get("created_date"))
        if fu_created is None:
            continue

        excluded = excluded_signal_ids(fu)
        matching_events = [
            ev for ev in accepted_events
            if contact_email in ev["attendee_emails"]
            and ev["date"] >= fu_created
            and ev.get("event_id", "") not in excluded
        ]
        if not matching_events:
            continue

        # First accept is most likely the trigger — keep the earliest event
        best_match = min(matching_events, key=lambda e: e["date"])
        candidates.append({
            "followup_id": fid,
            "description": fu.get("description", ""),
            "contact_name": contact_names.get(contact_id, contact_id),
            "event_summary": best_match["summary"],
            "event_date": best_match["date"],
            "event_id": best_match.get("event_id", ""),
        })

    # Earliest event first, with stable tie-break by followup_id
    candidates.sort(key=lambda c: (c["event_date"], c["followup_id"]))
    return candidates


def extract_received_messages(received_records):
    """Extract received messages. Returns list of dicts.

    Each dict has: date (date), from_email (str, lowercase), subject (str),
    thread_id (str)."""
    messages = []
    for record in received_records:
        msg_date = parse_date(record.get("date"))
        if msg_date is None:
            continue
        from_field = record.get("from") or {}
        from_email = (from_field.get("email") or "").strip().lower()
        if not from_email:
            continue
        messages.append({
            "date": msg_date,
            "from_email": from_email,
            "subject": record.get("subject", "(no subject)"),
            "thread_id": record.get("thread_id", ""),
        })
    return messages


def match_received_replies(open_followups, contact_emails, contact_names, received_messages):
    """Match open follow-ups to received replies. Returns sorted list of dicts."""
    candidates = []
    for fid, fu in open_followups.items():
        contact_id = fu.get("contact_id")
        if not contact_id:
            continue

        if contact_id in SIGNAL_INELIGIBLE_CONTACT_IDS:
            continue

        if not signal_closes_type("received", fu.get("type")):
            continue

        contact_email = contact_emails.get(contact_id)
        if not contact_email:
            continue

        fu_created = anchor_date_for_fu(fu)
        if fu_created is None:
            continue

        excluded = excluded_signal_ids(fu)
        matching = [
            msg for msg in received_messages
            if msg["from_email"] == contact_email
            and msg["date"] >= fu_created
            and msg.get("thread_id", "") not in excluded
        ]
        if not matching:
            continue

        # Latest reply is the trigger — keep the most recent
        best_match = max(matching, key=lambda m: m["date"])
        candidates.append({
            "followup_id": fid,
            "description": fu.get("description", ""),
            "contact_name": contact_names.get(contact_id, contact_id),
            "received_date": best_match["date"],
            "subject": best_match["subject"],
            "thread_id": best_match["thread_id"],
        })

    # Most recent first, with stable tie-break by followup_id
    candidates.sort(key=lambda c: (c["received_date"], c["followup_id"]), reverse=True)
    return candidates


def build_email_to_contact_index(contacts):
    """Build a lowercase email -> contact_id index. Skips contacts without email."""
    index = {}
    for cid, contact in contacts.items():
        email = (contact.get("email") or "").strip().lower()
        if email:
            index[email] = cid
    return index


def build_contact_open_followup_set(open_followups):
    """Return the set of contact_ids that already have an open follow-up."""
    return {
        fu.get("contact_id") for fu in open_followups.values()
        if fu.get("contact_id")
    }


def threshold_for_contact(contact, default_threshold):
    """Return the unreplied threshold (in days) for a contact based on type/tier.

    Rules:
      - relationship_type in {client, client_contact} → 7 days
      - tier in {inner_circle, key} → 7 days
      - tier == "networking" → 3 days
      - relationship_type == "network" → default_threshold (5 by default)
      - otherwise → default_threshold
    """
    rt = (contact.get("relationship_type") or "").strip().lower()
    tier = (contact.get("tier") or "").strip().lower()

    if rt in ("client", "client_contact"):
        return 7
    if tier in ("inner_circle", "key"):
        return 7
    if tier == "networking":
        return 3
    return default_threshold


def find_unreplied_sent(
    sent_messages,
    contacts,
    email_to_contact,
    open_followup_contact_ids,
    received_messages,
    default_threshold,
    today,
):
    """Find sent messages awaiting a reply with no tracking.

    Returns a list of candidate dicts (one per contact, the OLDEST qualifying
    sent message), sorted by days_silent descending (most overdue first).
    """
    # Pre-index received messages by from_email -> latest received date
    latest_received_by_email = {}
    for msg in received_messages:
        existing = latest_received_by_email.get(msg["from_email"])
        if existing is None or msg["date"] > existing:
            latest_received_by_email[msg["from_email"]] = msg["date"]

    # Per contact, collect qualifying sent messages, then keep the oldest
    qualifying_by_contact = {}

    for sent_msg in sent_messages:
        sent_date = sent_msg["date"]
        days_silent = (today - sent_date).days
        if days_silent < 0:
            continue  # future date — skip

        for recipient_email in sent_msg["recipient_emails"]:
            contact_id = email_to_contact.get(recipient_email)
            if not contact_id:
                continue  # unknown contact — skip

            if contact_id in open_followup_contact_ids:
                continue  # already tracked

            latest_received = latest_received_by_email.get(recipient_email)
            if latest_received is not None and latest_received > sent_date:
                continue  # reply received after this send

            contact = contacts.get(contact_id, {})
            threshold = threshold_for_contact(contact, default_threshold)
            if days_silent < threshold:
                continue  # too fresh

            entry = {
                "contact_id": contact_id,
                "contact_name": contact.get("name", contact_id),
                "sent_date": sent_date,
                "subject": sent_msg["subject"],
                "days_silent": days_silent,
                "threshold": threshold,
            }
            existing = qualifying_by_contact.get(contact_id)
            if existing is None or sent_date < existing["sent_date"]:
                # Recompute days_silent for the kept (oldest) entry
                entry["days_silent"] = (today - sent_date).days
                qualifying_by_contact[contact_id] = entry

    candidates = list(qualifying_by_contact.values())
    # Most overdue first, with stable tie-break by contact_id
    candidates.sort(key=lambda c: (c["days_silent"], c["contact_id"]), reverse=True)
    return candidates


def format_iso(d):
    """Format a date as YYYY-MM-DD."""
    return d.strftime("%Y-%m-%d")


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Cross-reference sent emails and accepted calendar events "
            "against open follow-ups."
        )
    )
    parser.add_argument(
        "--since",
        type=str,
        default=None,
        help="Only check sent messages after this date (YYYY-MM-DD). Default: 2 days ago.",
    )
    parser.add_argument(
        "--unreplied-days",
        type=int,
        default=5,
        help="Default threshold (in days) for flagging unreplied sent emails. "
             "Tier-specific overrides apply (clients/key contacts: 7, networking tier: 3). "
             "Default: 5.",
    )
    args = parser.parse_args()

    root = find_repo_root()
    if not root:
        print("Error: could not find repo root (no CLAUDE.md found).", file=sys.stderr)
        sys.exit(0)

    # Determine the since date for sent-mail matching
    if args.since:
        since_date = parse_date(args.since)
        if since_date is None:
            print(f"Error: invalid date format '{args.since}'. Use YYYY-MM-DD.", file=sys.stderr)
            sys.exit(0)
    else:
        since_date = (datetime.now().date() - timedelta(days=2))

    # File paths
    sent_path = root / "operations" / "sent-messages.jsonl"
    received_path = root / "operations" / "received-messages.jsonl"
    events_path = root / "operations" / "upcoming-events.jsonl"
    followups_path = root / "network" / "follow-ups.jsonl"
    # upcoming-events.jsonl is gitignored (calendar cache) — still read from file
    if not events_path.is_file():
        print(f"Warning: upcoming-events.jsonl not found at {events_path}", file=sys.stderr)

    # Open crm.db for shared data (contacts, follow-ups, sent/received messages)
    db_path = _maybe_rebuild_db(root)
    if not db_path.is_file():
        print(f"Error: crm.db not found at {db_path}", file=sys.stderr)
        sys.exit(0)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    contacts = load_contacts_from_db(conn)
    if not contacts:
        print("Warning: no contacts in crm.db", file=sys.stderr)
        sys.exit(0)
    contact_emails = build_contact_email_lookup(contacts)
    contact_names = build_contact_name_lookup(contacts)
    email_to_contact = build_email_to_contact_index(contacts)

    followups = load_followups_from_db(conn)
    if not followups:
        print("Warning: no follow-ups in crm.db", file=sys.stderr)
        sys.exit(0)
    # Filter to open follow-ups (pending or active)
    open_followups = {
        fid: fu for fid, fu in followups.items()
        if fu.get("status") in ("pending", "active")
    }
    open_contact_ids = build_contact_open_followup_set(open_followups)

    # Load sent and received messages once — used by multiple sections
    sent_messages = extract_sent_emails(load_sent_records_from_db(conn), since_date)
    received_messages = list(extract_received_messages(load_received_records_from_db(conn)))

    conn.close()

    today = date.today()

    # ------------------------------------------------------------------
    # Section 1: sent-mail matching (closes open follow-ups via sent reply)
    # ------------------------------------------------------------------
    sent_candidates = []
    if sent_messages and open_followups:
        sent_candidates = match_sent_emails(
            open_followups, contact_emails, contact_names, sent_messages
        )

    # ------------------------------------------------------------------
    # Section 2: calendar-accept matching
    # ------------------------------------------------------------------
    calendar_candidates = []
    if events_path.is_file() and open_followups:
        accepted_events = extract_accepted_events(load_jsonl(events_path))
        if accepted_events:
            calendar_candidates = match_calendar_events(
                open_followups, contact_emails, contact_names, accepted_events
            )

    # ------------------------------------------------------------------
    # Section 3: received-reply matching
    # ------------------------------------------------------------------
    reply_candidates = []
    if received_messages and open_followups:
        reply_candidates = match_received_replies(
            open_followups, contact_emails, contact_names, received_messages
        )

    # Deduplicate: if a follow-up appears in both sent and reply sections,
    # prefer the reply signal (it's stronger evidence of closure).
    if reply_candidates and sent_candidates:
        reply_followup_ids = {c["followup_id"] for c in reply_candidates}
        sent_candidates = [
            c for c in sent_candidates if c["followup_id"] not in reply_followup_ids
        ]

    # ------------------------------------------------------------------
    # Section 4: unreplied sent-email detection
    # ------------------------------------------------------------------
    unreplied_candidates = []
    if sent_messages:
        unreplied_candidates = find_unreplied_sent(
            sent_messages,
            contacts,
            email_to_contact,
            open_contact_ids,
            received_messages,
            args.unreplied_days,
            today,
        )

    # ------------------------------------------------------------------
    # Output
    # ------------------------------------------------------------------
    if not (sent_candidates or calendar_candidates or reply_candidates or unreplied_candidates):
        sys.exit(0)

    print("## Follow-Up Reconciliation")

    if sent_candidates:
        print()
        print(
            f"### Sent emails that may close open follow-ups ({len(sent_candidates)})"
        )
        print()
        print("| # | Follow-Up | Contact | Sent | Subject |")
        print("|---|-----------|---------|------|---------|")
        for i, c in enumerate(sent_candidates, 1):
            fu_label = f"{c['followup_id']} \u2014 {c['description']}"
            sent_label = format_date_short(c["sent_date"])
            print(
                f"| {i} | {fu_label} | {c['contact_name']} | "
                f"{sent_label} | {c['subject']} |"
            )

    if calendar_candidates:
        print()
        print(
            f"### Open follow-ups closable via calendar accept "
            f"({len(calendar_candidates)})"
        )
        print()
        print("| # | Follow-Up | Contact | Event | Date |")
        print("|---|-----------|---------|-------|------|")
        for i, c in enumerate(calendar_candidates, 1):
            fu_label = f"{c['followup_id']} \u2014 {c['description']}"
            print(
                f"| {i} | {fu_label} | {c['contact_name']} | "
                f"{c['event_summary']} | {format_iso(c['event_date'])} |"
            )

    if reply_candidates:
        print()
        print(
            f"### Open follow-ups closable via received reply "
            f"({len(reply_candidates)})"
        )
        print()
        print("| # | Follow-Up | Contact | Received | Subject |")
        print("|---|-----------|---------|----------|---------|")
        for i, c in enumerate(reply_candidates, 1):
            fu_label = f"{c['followup_id']} \u2014 {c['description']}"
            recv_label = format_date_short(c["received_date"])
            print(
                f"| {i} | {fu_label} | {c['contact_name']} | "
                f"{recv_label} | {c['subject']} |"
            )

    if unreplied_candidates:
        print()
        print(
            f"### Sent emails awaiting reply \u2014 create follow-up? "
            f"({len(unreplied_candidates)})"
        )
        print()
        print("| # | Contact | Sent | Days silent | Subject |")
        print("|---|---------|------|-------------|---------|")
        for i, c in enumerate(unreplied_candidates, 1):
            sent_label = format_date_short(c["sent_date"])
            print(
                f"| {i} | {c['contact_name']} | {sent_label} | "
                f"{c['days_silent']} | {c['subject']} |"
            )

    sys.exit(0)


if __name__ == "__main__":
    main()
