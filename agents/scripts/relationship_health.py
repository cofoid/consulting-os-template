#!/usr/bin/env python3
"""Compute relationship health scores and output a Markdown summary.

Reads contacts, interactions, circles config, follow-ups, upcoming events,
and sent messages to compute exponential-decay health scores for tiered
contacts. Flags contacts below threshold, suppresses those with upcoming
meetings or pending follow-ups, and outputs a concise dashboard to stdout.

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/relationship_health.py
"""
import json
import math
import re
import sqlite3
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CADENCE_DAYS = {
    "weekly": 7,
    "biweekly": 14,
    "monthly": 30,
    "quarterly": 90,
    "semiannual": 180,
}

TIER_ORDER = ["inner_circle", "key", "active", "extended"]
TIER_LABELS = {
    "inner_circle": "Inner Circle",
    "key": "Key Relationships",
    "active": "Active Network",
    "extended": "Extended Network",
}

TOP_N = 5  # Max contacts to show in the "Needs Attention" table

# Engagement-signal canonical types per meetings.jsonl v1.2 schema and how
# each affects relationship health. Negative signals can escalate a contact
# into "Needs Attention" even if cadence-based health is fine; positive
# signals contextualize or slightly dampen urgency. Uncanonical types (e.g.,
# "referral_potential", "content_opportunity") are ignored — ambiguous
# sentiment, not safe to auto-score.
SIGNAL_POLARITY = {
    "dissatisfaction": "negative",
    "wind_down":       "negative",
    "scope_creep":     "negative",
    "satisfaction":    "positive",
    "expansion":       "positive",
}

# Window beyond which signals no longer influence scoring.
SIGNAL_RECENCY_DAYS = 60

# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------


def find_repo_root():
    """Walk up from script location looking for CLAUDE.md."""
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def parse_date(s):
    """Parse an ISO-ish date string, return a date or None."""
    if not s:
        return None
    # Handle full ISO datetime (e.g. from sent-messages)
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S+%f",
                "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(s[:19], fmt[:min(len(fmt), 19 + 2)]).date()
        except ValueError:
            continue
    # Last resort: extract YYYY-MM-DD from the front
    m = re.match(r"(\d{4}-\d{2}-\d{2})", s)
    if m:
        try:
            return datetime.strptime(m.group(1), "%Y-%m-%d").date()
        except ValueError:
            pass
    return None


def read_jsonl(path):
    """Read a JSONL file, skipping schema/cache headers and blank lines."""
    if not path.is_file():
        return None  # Distinguish missing from empty
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            # Skip schema headers and cache headers
            if obj.get("_schema") or obj.get("_cache"):
                continue
            rows.append(obj)
    return rows


def materialize_by_id(rows):
    """Materialize JSONL rows by 'id' — last entry wins (event-sourcing)."""
    state = {}
    for row in rows:
        rid = row.get("id")
        if rid:
            state[rid] = row
    return state


def _maybe_rebuild_db(root: Path) -> Path:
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


def _decode_json_field(val):
    """Deserialize a JSON-stringified field back to its original list/dict.

    crm.db stores list/dict columns (engagement_signals, to_addrs, cc_addrs,
    from_addr) as JSON text. Scalars pass through unchanged.
    """
    if not val or not isinstance(val, str):
        return val
    s = val.strip()
    if not s or s[0] not in "[{":
        return val
    try:
        return json.loads(s)
    except (json.JSONDecodeError, ValueError):
        return val


def load_data_from_db(root: Path):
    """Return (contacts_dict, interactions_list, sent_list, followups_dict, meetings_list).

    Shapes mirror what `materialize_by_id(read_jsonl(...))` returned, so the
    scoring/suppression logic downstream doesn't need to change. JSON-string
    columns are deserialized back to their original list/dict form.
    """
    db_path = _maybe_rebuild_db(root)
    if not db_path.is_file():
        return None, None, None, None, None

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    contacts = {}
    for row in conn.execute("SELECT * FROM contacts"):
        d = dict(row)
        d["can_help_with"] = _decode_json_field(d.get("can_help_with"))
        d["tags"] = _decode_json_field(d.get("tags"))
        if d.get("id"):
            contacts[d["id"]] = d

    interactions = [dict(r) for r in conn.execute("SELECT * FROM interactions")]

    sent = []
    for row in conn.execute("SELECT * FROM sent_messages"):
        d = dict(row)
        # Map db columns back to original JSONL shape used by downstream code
        d["to"] = _decode_json_field(d.pop("to_addrs", None)) or []
        d["cc"] = _decode_json_field(d.pop("cc_addrs", None)) or []
        d["labels"] = _decode_json_field(d.get("labels"))
        sent.append(d)

    followups = {}
    for row in conn.execute("SELECT * FROM follow_ups"):
        d = dict(row)
        if d.get("id"):
            followups[d["id"]] = d

    meetings = []
    for row in conn.execute("SELECT * FROM meetings"):
        d = dict(row)
        d["engagement_signals"] = _decode_json_field(d.get("engagement_signals")) or []
        d["attendees"] = _decode_json_field(d.get("attendees")) or []
        d["key_topics"] = _decode_json_field(d.get("key_topics"))
        d["decisions"] = _decode_json_field(d.get("decisions"))
        d["action_items"] = _decode_json_field(d.get("action_items"))
        meetings.append(d)

    conn.close()
    return contacts, interactions, sent, followups, meetings


def parse_circles_yaml(path):
    """Parse circles.yaml without PyYAML — extracts tier config.

    Returns dict like:
        {"inner_circle": {"decay_rate": 0.1, "health_threshold": 0.4, "cadence": "weekly"}, ...}
    """
    if not path.is_file():
        return None
    config = {}
    current_tier = None
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            # Skip comments and blank lines
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            # Top-level tier key (no leading whitespace, ends with colon)
            if not line[0].isspace() and stripped.endswith(":"):
                current_tier = stripped[:-1]
                config[current_tier] = {}
                continue
            # Nested key-value under a tier
            if current_tier:
                m = re.match(r"\s+(\w+):\s*(.+)", line)
                if m:
                    key = m.group(1)
                    val = m.group(2).strip()
                    # Strip inline comments (e.g. "0.1  # half-life 7 days")
                    if "#" in val:
                        val = val[:val.index("#")].strip()
                    val = val.strip('"').strip("'")
                    # Coerce numeric values
                    try:
                        val = float(val)
                    except ValueError:
                        pass
                    config[current_tier][key] = val
    return config


def has_linkedin(contact):
    """Check if a contact has a LinkedIn URL (field or notes)."""
    if contact.get("linkedin_url"):
        return True
    notes = contact.get("notes", "")
    return "linkedin.com" in notes.lower() if notes else False


# ---------------------------------------------------------------------------
# Core algorithm
# ---------------------------------------------------------------------------


def load_engagement_signals_by_contact(meetings, today):
    """Extract recent canonical engagement signals, keyed by contact_id.

    Attributes every canonical signal in a meeting to all non-self attendees.
    Signals older than SIGNAL_RECENCY_DAYS are dropped. Returns:
        {contact_id: [{type, polarity, signal, meeting_date, age_days, meeting_id}, ...]}
    sorted most-recent first within each contact.
    """
    by_contact = {}
    if not meetings:
        return by_contact
    for m in meetings:
        signals = m.get("engagement_signals") or []
        if not signals:
            continue
        meeting_date = parse_date(m.get("date"))
        if meeting_date is None:
            continue
        age_days = (today - meeting_date).days
        if age_days > SIGNAL_RECENCY_DAYS or age_days < 0:
            continue
        attendee_cids = set()
        for att in m.get("attendees") or []:
            cid = att.get("contact_id")
            if cid and cid != "{user}-{org}":
                attendee_cids.add(cid)
        if not attendee_cids:
            continue  # Clone meetings or unresolved attendees — no attribution possible
        for sig in signals:
            stype = (sig.get("type") or "").strip().lower()
            polarity = SIGNAL_POLARITY.get(stype)
            if polarity is None:
                continue  # uncanonical type, skip
            entry = {
                "type": stype,
                "polarity": polarity,
                "signal": sig.get("signal") or "",
                "meeting_date": meeting_date,
                "age_days": age_days,
                "meeting_id": m.get("id"),
            }
            for cid in attendee_cids:
                by_contact.setdefault(cid, []).append(entry)
    # Sort most-recent first per contact
    for cid in by_contact:
        by_contact[cid].sort(key=lambda e: e["meeting_date"], reverse=True)
    return by_contact


def dominant_signal(signals):
    """Pick the signal that most influences urgency: most recent negative if
    any, else most recent positive. Returns None if no signals."""
    if not signals:
        return None
    negatives = [s for s in signals if s["polarity"] == "negative"]
    if negatives:
        return negatives[0]  # already sorted by recency
    return signals[0]


def compute_health_scores(contacts, interactions_list, circles, sent_lookup,
                          today, signals_by_contact=None):
    """Compute health score for each tiered contact.

    Returns list of dicts with keys:
        contact, tier, health, days_since, last_date
    """
    # Build latest interaction date per contact_id
    interaction_latest = {}
    if interactions_list:
        for ix in interactions_list:
            cid = ix.get("contact_id", "")
            d = parse_date(ix.get("date"))
            if cid and d:
                if cid not in interaction_latest or d > interaction_latest[cid]:
                    interaction_latest[cid] = d

    results = []
    for cid, contact in contacts.items():
        # Skip the reserved self-contact ({user}-{org}). Relationship health is
        # about external relationships; the user has no tracked interactions
        # "with themselves."
        if (contact.get("relationship_type") or "").lower() == "self":
            continue
        tier = contact.get("tier")
        if not tier or tier == "archive":
            continue
        tier_config = circles.get(tier)
        if not tier_config:
            continue
        decay_rate = tier_config.get("decay_rate", 0)
        threshold = tier_config.get("health_threshold", 0.4)
        if decay_rate == 0:
            continue

        # Find most recent contact date from all sources
        dates = []

        # Source 1: interactions.jsonl
        ix_date = interaction_latest.get(cid)
        if ix_date:
            dates.append(ix_date)

        # Source 2: sent-messages (by email match)
        email = (contact.get("email") or "").strip().lower()
        if email and email in sent_lookup:
            dates.append(sent_lookup[email])

        # Source 3: last_contact field on contact record
        lc_date = parse_date(contact.get("last_contact"))
        if lc_date:
            dates.append(lc_date)

        if dates:
            last_date = max(dates)
            days_since = (today - last_date).days
        else:
            last_date = None
            days_since = 999

        health = math.exp(-decay_rate * days_since)

        # Engagement-signal overlay. A recent canonical negative signal escalates
        # the contact to flagged regardless of cadence-based health; a recent
        # positive signal is informational only (no health adjustment) but
        # surfaces in the output as context.
        signal = None
        if signals_by_contact:
            signal = dominant_signal(signals_by_contact.get(cid, []))

        base_flagged = health < threshold
        signal_escalated = (
            signal is not None and signal["polarity"] == "negative"
        )

        results.append({
            "contact": contact,
            "contact_id": cid,
            "tier": tier,
            "health": health,
            "days_since": days_since,
            "last_date": last_date,
            "threshold": threshold,
            "flagged": base_flagged or signal_escalated,
            "signal": signal,
            "signal_escalated": signal_escalated and not base_flagged,
        })

    return results


def check_suppression(flagged, followups_materialized, events_list, circles,
                      today):
    """Check flagged contacts for suppression via follow-ups or calendar.

    Returns (unsuppressed, suppressed) — each a list of result dicts
    with added 'suppression_reason' and 'suppression_detail' fields.
    """
    # Build pending/active follow-ups by contact_id
    fu_by_contact = {}
    if followups_materialized:
        for fu in followups_materialized.values():
            status = (fu.get("status") or "").lower()
            if status not in ("pending", "active"):
                continue
            due = parse_date(fu.get("due_date"))
            if due and due < today:
                # Overdue follow-ups do NOT suppress
                continue
            cid = fu.get("contact_id")
            if not cid:
                continue
            if cid not in fu_by_contact:
                fu_by_contact[cid] = fu
            else:
                # Keep the one with the nearest due date
                existing_due = parse_date(fu_by_contact[cid].get("due_date"))
                if due and existing_due and due < existing_due:
                    fu_by_contact[cid] = fu

    # Build event lookup: map attendee email (lowercased) and name (lowercased)
    # to list of events
    event_by_email = {}
    event_by_name = {}
    if events_list:
        for ev in events_list:
            # Skip all-day events
            if ev.get("all_day"):
                continue
            # Only accepted or tentative
            my_status = (ev.get("my_status") or "").lower()
            if my_status not in ("accepted", "tentative"):
                continue
            ev_start = parse_date(ev.get("start"))
            if not ev_start or ev_start < today:
                continue
            for att in ev.get("attendees", []):
                att_email = (att.get("email") or "").strip().lower()
                att_name = (att.get("name") or "").strip().lower()
                if att_email:
                    event_by_email.setdefault(att_email, []).append(ev)
                if att_name:
                    event_by_name.setdefault(att_name, []).append(ev)

    unsuppressed = []
    suppressed = []

    for result in flagged:
        contact = result["contact"]
        cid = result["contact_id"]
        tier = result["tier"]
        tier_config = circles.get(tier, {})

        reasons = []
        details = []

        # Check follow-up
        fu = fu_by_contact.get(cid)
        if fu:
            due_str = fu.get("due_date", "?")
            desc = fu.get("description", "Follow-up")
            # Truncate long descriptions
            if len(desc) > 50:
                desc = desc[:47] + "..."
            reasons.append("Follow-up")
            details.append(f"{desc} (due {due_str})")

        # Check calendar — use cadence window
        contact_cadence = contact.get("cadence") or tier_config.get("cadence")
        window_days = CADENCE_DAYS.get(str(contact_cadence), 14)
        window_end = today

        email = (contact.get("email") or "").strip().lower()
        name = (contact.get("name") or "").strip().lower()

        matching_events = []
        if email and email in event_by_email:
            matching_events.extend(event_by_email[email])
        if name and name in event_by_name:
            matching_events.extend(event_by_name[name])

        # Deduplicate by event_id
        seen_ids = set()
        unique_events = []
        for ev in matching_events:
            eid = ev.get("event_id")
            if eid not in seen_ids:
                seen_ids.add(eid)
                unique_events.append(ev)

        # Find nearest event within cadence window
        nearest_event = None
        nearest_event_beyond = None
        for ev in unique_events:
            ev_start = parse_date(ev.get("start"))
            if not ev_start:
                continue
            days_until = (ev_start - today).days
            if 0 <= days_until <= window_days:
                if nearest_event is None or ev_start < parse_date(
                        nearest_event.get("start")):
                    nearest_event = ev
            elif days_until > window_days:
                if nearest_event_beyond is None or ev_start < parse_date(
                        nearest_event_beyond.get("start")):
                    nearest_event_beyond = ev

        if nearest_event:
            ev_summary = nearest_event.get("summary", "Meeting")
            ev_date = nearest_event.get("start", "?")[:10]
            reasons.append("Calendar")
            details.append(f"{ev_summary} — {ev_date}")

        result["suppression_reason"] = " + ".join(reasons) if reasons else None
        result["suppression_detail"] = " | ".join(details) if details else None

        # Note beyond-window events for context
        if nearest_event_beyond and not nearest_event:
            ev_date = nearest_event_beyond.get("start", "?")[:10]
            result["next_meeting_note"] = f"Next meeting: {ev_date}"
        else:
            result["next_meeting_note"] = None

        if reasons:
            suppressed.append(result)
        else:
            unsuppressed.append(result)

    return unsuppressed, suppressed


def suggest_action(result):
    """Generate a suggested action for an unsuppressed flagged contact."""
    contact = result["contact"]
    tier = result["tier"]
    days = result["days_since"]

    # Negative engagement signals take priority — escalate regardless of tier.
    sig = result.get("signal")
    if sig and sig["polarity"] == "negative":
        if sig["type"] == "wind_down":
            return f"Retention call — {sig['type']} signal on {sig['meeting_date']}"
        if sig["type"] == "dissatisfaction":
            return f"Address dissatisfaction — signal on {sig['meeting_date']}"
        if sig["type"] == "scope_creep":
            return f"Scope conversation — signal on {sig['meeting_date']}"

    if days > 180:
        return "Re-engagement -- personal note"
    if tier == "inner_circle":
        return "Schedule call or coffee"
    email = (contact.get("email") or "").strip()
    if email:
        return "Send check-in email"
    if has_linkedin(contact):
        return "LinkedIn message"
    return "Reach out (no email on file)"


# ---------------------------------------------------------------------------
# Output formatting
# ---------------------------------------------------------------------------


def format_output(scored, unsuppressed, suppressed, today):
    """Format the Markdown output for stdout."""
    total_scored = len(scored)
    total_flagged = len(unsuppressed) + len(suppressed)
    total_suppressed = len(suppressed)

    if total_flagged == 0:
        return "## Relationship Health\n\nAll tiered contacts are healthy. No action needed."

    lines = []
    lines.append("## Relationship Health")
    lines.append("")
    lines.append(
        f"**Summary:** {total_scored} contacts scored | "
        f"{len(unsuppressed)} need attention | "
        f"{total_suppressed} below threshold but managed (suppressed)"
    )

    # Needs Attention — top N by urgency (lowest health first)
    if unsuppressed:
        unsuppressed_sorted = sorted(unsuppressed, key=lambda r: r["health"])
        top = unsuppressed_sorted[:TOP_N]

        lines.append("")
        lines.append(f"### Needs Attention (top {len(top)} by urgency)")
        lines.append("")
        lines.append(
            "| Contact | Tier | Health | Days Silent | Suggested Action |"
        )
        lines.append(
            "|---------|------|--------|-------------|------------------|"
        )
        for r in top:
            name = r["contact"].get("name", r["contact_id"])
            tier_label = r["tier"]
            health_str = f"{r['health']:.2f}"
            days_str = str(r["days_since"])
            action = suggest_action(r)
            note = r.get("next_meeting_note")
            if note:
                action = f"{action} ({note})"
            lines.append(
                f"| {name} | {tier_label} | {health_str} | "
                f"{days_str} | {action} |"
            )

        # If more unsuppressed beyond top N, note them
        remaining = len(unsuppressed_sorted) - TOP_N
        if remaining > 0:
            lines.append("")
            lines.append(
                f"*{remaining} additional contact(s) below threshold not shown.*"
            )

    # Suppressed section
    if suppressed:
        lines.append("")
        lines.append("### Suppressed (managed)")
        lines.append("")
        lines.append(
            f"{total_suppressed} contact(s) below threshold but have "
            f"upcoming meetings or pending follow-ups."
        )

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    root = find_repo_root()
    if not root:
        print("Error: could not find repo root (no CLAUDE.md found).",
              file=sys.stderr)
        sys.exit(2)

    today = date.today()
    warnings = []

    # --- Load circles.yaml ---
    circles_path = root / "network" / "circles.yaml"
    circles = parse_circles_yaml(circles_path)
    if not circles:
        print("Error: could not read network/circles.yaml — "
              "cannot compute health scores.", file=sys.stderr)
        sys.exit(2)

    # --- Load all crm.db tables in one open (contacts, interactions, sent, followups, meetings) ---
    contacts, interactions, sent_raw, followups, meetings_raw = load_data_from_db(root)
    if contacts is None:
        print("Error: network/crm.db not found (run rebuild_crm_db.py).", file=sys.stderr)
        sys.exit(2)

    # Filter to contacts with a tier
    tiered = {cid: c for cid, c in contacts.items() if c.get("tier")}
    if not tiered:
        print("## Relationship Health\n\nNo tiered contacts found. "
              "Assign tiers in contacts.jsonl first.")
        sys.exit(0)

    # Build email-keyed sent-mail lookup from sent_raw (to + cc, lowercased)
    sent_lookup = {}
    for msg in sent_raw:
        msg_date = parse_date(msg.get("date"))
        if not msg_date:
            continue
        for recipient_list in (msg.get("to", []), msg.get("cc", [])):
            for recipient in recipient_list:
                email = (recipient.get("email") or "").strip().lower()
                if email:
                    if email not in sent_lookup or msg_date > sent_lookup[email]:
                        sent_lookup[email] = msg_date

    # upcoming-events.jsonl is a calendar cache (gitignored, not in crm.db)
    events_raw = read_jsonl(root / "operations" / "upcoming-events.jsonl")
    events = events_raw if events_raw else []
    if events_raw is None:
        warnings.append("Calendar data unavailable")

    # Engagement signals from meetings
    signals_by_contact = load_engagement_signals_by_contact(meetings_raw, today)

    # --- Compute ---
    scored = compute_health_scores(tiered, interactions, circles,
                                   sent_lookup, today, signals_by_contact)
    flagged = [r for r in scored if r["flagged"]]
    unsuppressed, suppressed = check_suppression(flagged, followups, events,
                                                  circles, today)

    # --- Output ---
    output = format_output(scored, unsuppressed, suppressed, today)
    print(output)

    # Warnings to stderr
    for w in warnings:
        print(f"Warning: {w}", file=sys.stderr)

    # Exit code
    if warnings:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
