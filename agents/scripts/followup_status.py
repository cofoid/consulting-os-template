#!/usr/bin/env python3
"""Materialize follow-up state and output a categorized summary.

Reads network/follow-ups.jsonl, materializes by ID (last entry wins),
and categorizes active follow-ups by due date relative to today.

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/followup_status.py
    agents/scripts/.venv/bin/python3 agents/scripts/followup_status.py --contact jordan-lee
    agents/scripts/.venv/bin/python3 agents/scripts/followup_status.py --contact jordan --format json
    agents/scripts/.venv/bin/python3 agents/scripts/followup_status.py --contact client-a --all
"""
import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path


def find_repo_root():
    """Walk up from script location looking for CLAUDE.md."""
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def load_contacts(contacts_path):
    """Build a contact_id -> name lookup from contacts.jsonl."""
    lookup = {}
    if not contacts_path.is_file():
        return lookup
    with open(contacts_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "_schema" in entry:
                continue
            cid = entry.get("id", "")
            name = entry.get("name", "")
            if cid and name:
                lookup[cid] = name
    return lookup


def contact_name(contact_id, contacts):
    """Resolve contact_id to display name, falling back to title-cased ID."""
    if contact_id in contacts:
        return contacts[contact_id]
    return contact_id.replace("-", " ").title()


def format_date(iso_date):
    """Format YYYY-MM-DD as 'Mon DD' (e.g., 'Mar 26')."""
    try:
        d = datetime.strptime(iso_date, "%Y-%m-%d").date()
        return d.strftime("%b %-d")
    except (ValueError, TypeError):
        return iso_date or "—"


def main():
    parser = argparse.ArgumentParser(
        description="Materialize follow-up state and output a categorized summary."
    )
    parser.add_argument(
        "--contact",
        metavar="CONTACT_ID",
        help="Filter to entries whose contact_id contains this string (case-insensitive).",
    )
    parser.add_argument(
        "--format",
        choices=["table", "json"],
        default="table",
        help="Output format: table (default) or json (one materialized record per line).",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Include completed/expired/archived entries. Default: active only.",
    )
    parser.add_argument(
        "--max-overdue",
        type=int,
        default=15,
        help="Cap the overdue list at this many items, sorted by days-overdue ascending "
             "(fresh overdue surface first). Older overdue collapse to a one-line summary. "
             "Default: 15. Use --max-overdue 999 for full list.",
    )
    args = parser.parse_args()

    root = find_repo_root()
    if not root:
        print("Error: could not find repo root (no CLAUDE.md found).", file=sys.stderr)
        sys.exit(2)

    followups_path = root / "network" / "follow-ups.jsonl"
    contacts_path = root / "network" / "contacts.jsonl"

    if not followups_path.is_file():
        print("Error: follow-ups.jsonl not found.", file=sys.stderr)
        sys.exit(2)

    # Load contacts for name resolution
    contacts = load_contacts(contacts_path)

    # Read and materialize by ID (last entry wins — event-sourcing)
    materialized = {}
    with open(followups_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "_schema" in entry:
                continue
            fid = entry.get("id")
            if fid:
                materialized[fid] = entry

    # Apply --contact filter
    contact_filter = args.contact.lower() if args.contact else None
    if contact_filter:
        materialized = {
            fid: e
            for fid, e in materialized.items()
            if contact_filter in (e.get("contact_id") or "").lower()
        }

    # --format json: emit raw records and exit
    if args.format == "json":
        TERMINAL = {"completed", "expired", "archived"}
        for entry in materialized.values():
            if not args.all and entry.get("status") in TERMINAL:
                continue
            print(json.dumps(entry))
        sys.exit(0)

    today = date.today()
    week_end = today + timedelta(days=7)
    three_days_ago = today - timedelta(days=3)

    TERMINAL = {"completed", "expired", "archived"}

    overdue = []
    due_today = []
    due_this_week = []
    recently_completed = []
    all_entries = []  # populated only when --all

    for fid, entry in materialized.items():
        status = entry.get("status", "")
        due_str = entry.get("due_date", "")

        if args.all:
            all_entries.append(entry)
            continue

        # Recently completed: completed within last 3 days
        if status == "completed":
            comp_str = entry.get("completed_date", "")
            if comp_str:
                try:
                    comp_date = datetime.strptime(comp_str, "%Y-%m-%d").date()
                    if comp_date >= three_days_ago:
                        recently_completed.append(entry)
                except ValueError:
                    pass
            continue

        # Skip other terminal statuses
        if status in TERMINAL:
            continue

        # Parse due date
        if not due_str:
            continue
        try:
            due_date = datetime.strptime(due_str, "%Y-%m-%d").date()
        except ValueError:
            continue

        if due_date < today:
            overdue.append(entry)
        elif due_date == today:
            due_today.append(entry)
        elif due_date <= week_end:
            due_this_week.append(entry)

    # --all: flat table of all entries for this contact
    if args.all:
        all_entries.sort(key=lambda e: e.get("due_date") or e.get("created_date") or "")
        print("## Follow-Up Records (all statuses)")
        if not all_entries:
            print()
            print("No follow-up records found.")
            sys.exit(0)
        print()
        print("| ID | Contact | Status | Description | Due | Created |")
        print("|----|---------|--------|-------------|-----|---------|")
        for entry in all_entries:
            name = contact_name(entry.get("contact_id", ""), contacts)
            print(
                f"| {entry['id']} | {name} | {entry.get('status', '')} "
                f"| {entry.get('description', '')} "
                f"| {format_date(entry.get('due_date', ''))} "
                f"| {format_date(entry.get('created_date', ''))} |"
            )
        print()
        print(f"**Total:** {len(all_entries)} records")
        sys.exit(0)

    # Sort each bucket
    overdue.sort(key=lambda e: e.get("due_date", ""))
    due_today.sort(key=lambda e: e.get("id", ""))
    due_this_week.sort(key=lambda e: e.get("due_date", ""))
    recently_completed.sort(key=lambda e: e.get("completed_date", ""))

    # Check if everything is empty
    if not overdue and not due_today and not due_this_week and not recently_completed:
        print("## Follow-Up Review")
        print()
        print("No pending follow-ups.")
        sys.exit(0)

    print("## Follow-Up Review")

    if overdue:
        print()
        # Sort by days-over ascending so the freshest overdue surface first; the user
        # can address recent slips before triaging the long tail.
        overdue_sorted = sorted(
            overdue,
            key=lambda e: (today - datetime.strptime(e["due_date"], "%Y-%m-%d").date()).days,
        )
        shown = overdue_sorted[: args.max_overdue]
        hidden = overdue_sorted[args.max_overdue :]
        header_count = f"{len(overdue)} (showing {len(shown)})" if hidden else f"{len(overdue)}"
        print(f"### Overdue ({header_count})")
        print("| # | ID | Contact | Description | Due | Days Over |")
        print("|---|-----|---------|-------------|-----|-----------|")
        for i, entry in enumerate(shown, 1):
            due_date = datetime.strptime(entry["due_date"], "%Y-%m-%d").date()
            days_over = (today - due_date).days
            name = contact_name(entry.get("contact_id", ""), contacts)
            print(f"| {i} | {entry['id']} | {name} | {entry.get('description', '')} | {format_date(entry['due_date'])} | {days_over} |")
        if hidden:
            oldest_days = (today - datetime.strptime(hidden[-1]["due_date"], "%Y-%m-%d").date()).days
            print()
            print(f"_+{len(hidden)} more overdue items, oldest is {oldest_days} days past due._ "
                  f"Use `followup_status.py --max-overdue 999` to see the full list, "
                  f"or sweep with the inbox CRUD path (drop a markdown in `inbox/` referencing the IDs to defer/expire).")

    if due_today:
        print()
        print(f"### Due Today ({len(due_today)})")
        print("| # | ID | Contact | Description |")
        print("|---|-----|---------|-------------|")
        for i, entry in enumerate(due_today, 1):
            name = contact_name(entry.get("contact_id", ""), contacts)
            print(f"| {i} | {entry['id']} | {name} | {entry.get('description', '')} |")

    if due_this_week:
        print()
        print(f"### Due This Week ({len(due_this_week)})")
        print("| # | ID | Contact | Description | Due |")
        print("|---|-----|---------|-------------|-----|")
        for i, entry in enumerate(due_this_week, 1):
            name = contact_name(entry.get("contact_id", ""), contacts)
            print(f"| {i} | {entry['id']} | {name} | {entry.get('description', '')} | {format_date(entry['due_date'])} |")

    if recently_completed:
        print()
        print(f"### Recently Completed ({len(recently_completed)})")
        print("| # | ID | Contact | Description | Completed |")
        print("|---|-----|---------|-------------|-----------|")
        for i, entry in enumerate(recently_completed, 1):
            name = contact_name(entry.get("contact_id", ""), contacts)
            print(f"| {i} | {entry['id']} | {name} | {entry.get('description', '')} | {format_date(entry.get('completed_date', ''))} |")

    # Summary line
    parts = []
    if overdue:
        parts.append(f"{len(overdue)} overdue")
    if due_today:
        parts.append(f"{len(due_today)} due today")
    if due_this_week:
        parts.append(f"{len(due_this_week)} due this week")
    if recently_completed:
        parts.append(f"{len(recently_completed)} recently completed")
    print()
    print(f"**Summary:** {' | '.join(parts)}")


if __name__ == "__main__":
    main()
