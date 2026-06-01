#!/usr/bin/env python3
"""Filter calendar cache to today's events and output a formatted agenda.

Reads operations/upcoming-events.jsonl for today's events and
operations/granola-cache.jsonl for unreviewed meeting count.

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/todays_agenda.py
"""
import json
import sys
from datetime import date, datetime
from pathlib import Path


def find_repo_root():
    """Walk up from script location looking for CLAUDE.md."""
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def parse_event_date(start_str):
    """Extract the date from a start field (ISO 8601 datetime or date)."""
    if not start_str:
        return None
    # Try datetime with timezone offset (e.g., 2026-04-03T09:00:00-05:00)
    # Strip the timezone for date extraction — we only need the local date
    try:
        # Handle full ISO datetime (with or without timezone)
        dt = datetime.fromisoformat(start_str)
        return dt.date()
    except ValueError:
        pass
    # Try date-only
    try:
        return datetime.strptime(start_str, "%Y-%m-%d").date()
    except ValueError:
        return None


def format_time(start_str):
    """Format a start timestamp as 'H:MM AM/PM'."""
    try:
        dt = datetime.fromisoformat(start_str)
        return dt.strftime("%-I:%M %p")
    except (ValueError, TypeError):
        return start_str or "—"


def format_attendees(attendees):
    """Format attendee list as comma-separated first names."""
    if not attendees:
        return "—"
    names = []
    for att in attendees:
        name = att.get("name", "")
        if name:
            # Use first name only, title-cased
            names.append(name.split()[0].title())
        else:
            # Fall back to email prefix, title-cased
            email = att.get("email", "")
            if email:
                names.append(email.split("@")[0].title())
    return ", ".join(names) if names else "—"


def has_external_attendees(attendees):
    """Check if any attendees are external (non-empty list)."""
    return bool(attendees)


def count_unreviewed_granola(granola_path):
    """Count entries with status: 'new' in granola-cache.jsonl."""
    if not granola_path.is_file():
        return 0
    count = 0
    with open(granola_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "_schema" in entry or "_cache" in entry:
                continue
            if entry.get("status") == "new":
                count += 1
    return count


def main():
    root = find_repo_root()
    if not root:
        print("Error: could not find repo root (no CLAUDE.md found).", file=sys.stderr)
        sys.exit(2)

    events_path = root / "operations" / "upcoming-events.jsonl"
    granola_path = root / "operations" / "granola-cache.jsonl"

    if not events_path.is_file():
        print("Error: upcoming-events.jsonl not found.", file=sys.stderr)
        sys.exit(2)

    today = date.today()
    today_formatted = today.strftime("%B %-d, %Y")

    # Read events, filter to today
    todays_events = []
    with open(events_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            # Skip metadata header
            if "_cache" in entry:
                continue
            event_date = parse_event_date(entry.get("start"))
            if event_date == today:
                todays_events.append(entry)

    # Sort by start time
    todays_events.sort(key=lambda e: e.get("start", ""))

    # Output header
    print(f"## Today's Agenda — {today_formatted}")

    if not todays_events:
        print()
        print("No meetings today.")
    else:
        print()
        print("| Time | Event | Attendees | Location |")
        print("|------|-------|-----------|----------|")

        any_external = False
        for event in todays_events:
            time_str = format_time(event.get("start"))
            summary = event.get("summary", "(No title)")
            attendees = event.get("attendees", [])
            attendees_str = format_attendees(attendees)
            location = event.get("location") or "—"

            if has_external_attendees(attendees):
                any_external = True

            print(f"| {time_str} | {summary} | {attendees_str} | {location} |")

        if any_external:
            print()
            print("For meetings with external attendees: run `/pre-meeting-brief [name]` for prep.")

    # Granola cache check
    unreviewed = count_unreviewed_granola(granola_path)
    if unreviewed > 0:
        print()
        print("---")
        print(f"{unreviewed} unreviewed meetings in Granola cache — run `/meeting-ingestion` to process.")


if __name__ == "__main__":
    main()
