#!/usr/bin/env python3
"""Sync Google Calendar events to operations/upcoming-events.jsonl.

Reads OAuth credentials from macOS Keychain (shared with hardened-workspace MCP),
fetches events from the Google Calendar API, and writes a JSONL cache file.

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/sync_calendar.py
    agents/scripts/.venv/bin/python3 agents/scripts/sync_calendar.py --past-days 90
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import keyring
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

KEYCHAIN_SERVICE = "hardened-google-workspace-mcp"
KEYCHAIN_ACCOUNT = "{email}@{org}.com"
TOKEN_FILE = Path.home() / ".config/{org}/google-token.json"
CALENDAR_ID = "primary"
FORWARD_DAYS = 180
# Calendar owner's own addresses, used to detect "self" attendee rows.
# The {email}@{org}.com token is filled in during setup (see SETUP.md).
OWNER_EMAILS = {"{email}@{org}.com"}


def find_repo_root():
    """Walk up from script location looking for CLAUDE.md."""
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def load_credentials():
    """Load Google OAuth credentials from token file, falling back to Keychain."""
    if TOKEN_FILE.exists():
        creds_json = TOKEN_FILE.read_text()
    else:
        creds_json = keyring.get_password(KEYCHAIN_SERVICE, KEYCHAIN_ACCOUNT)
    if not creds_json:
        print(f"Error: No credentials found at {TOKEN_FILE} or in Keychain for {KEYCHAIN_ACCOUNT}.")
        print(f"Run: python3 -c \"import keyring; print(keyring.get_password('{KEYCHAIN_SERVICE}', '{KEYCHAIN_ACCOUNT}'))\" > {TOKEN_FILE}")
        sys.exit(1)

    creds_data = json.loads(creds_json)
    return Credentials(
        token=creds_data["token"],
        refresh_token=creds_data["refresh_token"],
        token_uri=creds_data.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=creds_data["client_id"],
        client_secret=creds_data["client_secret"],
        scopes=creds_data.get("scopes", []),
    )


def fetch_events(service, time_min, time_max):
    """Fetch all events in the given time range, handling pagination."""
    events = []
    request = service.events().list(
        calendarId=CALENDAR_ID,
        timeMin=time_min.isoformat(),
        timeMax=time_max.isoformat(),
        singleEvents=True,
        orderBy="startTime",
        maxResults=250,
    )

    while request is not None:
        response = request.execute()
        events.extend(response.get("items", []))
        request = service.events().list_next(request, response)

    return events


def transform_event(event):
    """Transform a Google Calendar API event into our cache schema."""
    # Determine all-day vs timed
    start_raw = event.get("start", {})
    end_raw = event.get("end", {})
    all_day = "date" in start_raw and "dateTime" not in start_raw

    start = start_raw.get("dateTime") or start_raw.get("date")
    end = end_raw.get("dateTime") or end_raw.get("date")

    # Find the owner's response status
    my_status = "accepted"
    attendees_out = []
    for att in event.get("attendees", []):
        email = att.get("email", "").lower()
        if att.get("self") or email in OWNER_EMAILS:
            my_status = att.get("responseStatus", "accepted")
        else:
            attendees_out.append({
                "name": att.get("displayName", ""),
                "email": att.get("email", ""),
            })

    return {
        "event_id": event.get("id"),
        "summary": event.get("summary", "(No title)"),
        "start": start,
        "end": end,
        "all_day": all_day,
        "location": event.get("location"),
        "my_status": my_status,
        "attendees": attendees_out,
    }


def main():
    parser = argparse.ArgumentParser(description="Sync Google Calendar to JSONL cache")
    parser.add_argument(
        "--past-days", type=int, default=0,
        help="Also fetch events from N days ago (default: 0, future only)",
    )
    parser.add_argument(
        "--future-days", type=int, default=FORWARD_DAYS,
        help=f"Fetch events up to N days ahead (default: {FORWARD_DAYS})",
    )
    args = parser.parse_args()

    root = find_repo_root()
    if not root:
        print("Error: could not find repo root (no CLAUDE.md found).")
        sys.exit(1)

    output_path = root / "operations" / "upcoming-events.jsonl"

    # Auth
    print(f"Loading credentials for {KEYCHAIN_ACCOUNT}...")
    credentials = load_credentials()
    service = build("calendar", "v3", credentials=credentials)

    # Time range
    now = datetime.now(timezone.utc)
    time_min = now - timedelta(days=args.past_days)
    time_max = now + timedelta(days=args.future_days)
    print(f"Fetching events: {time_min.strftime('%Y-%m-%d')} to {time_max.strftime('%Y-%m-%d')}...")

    # Fetch
    raw_events = fetch_events(service, time_min, time_max)
    print(f"Received {len(raw_events)} raw events from API.")

    # Transform and filter
    events = []
    for raw in raw_events:
        transformed = transform_event(raw)
        if transformed["my_status"] == "declined":
            continue
        events.append(transformed)

    print(f"After filtering declined: {len(events)} events.")

    # Write cache
    header = {
        "_cache": "upcoming-events",
        "_synced_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "_range_days": args.future_days,
        "_past_days": args.past_days,
        "_event_count": len(events),
    }

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(header) + "\n")
        for event in events:
            f.write(json.dumps(event) + "\n")

    print(f"Wrote {len(events)} events to {output_path.relative_to(root)}")


if __name__ == "__main__":
    main()
