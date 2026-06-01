#!/usr/bin/env python3
"""Sync Gmail received (inbox) messages to operations/received-messages.jsonl.

Reads OAuth credentials from macOS Keychain (shared with hardened-workspace MCP),
fetches inbox message metadata from the Gmail API, and writes a JSONL cache file.
Supports incremental sync — only fetches messages newer than the last sync.

Mirrors sync_sent_mail.py for received mail. Used by reconcile_followups.py to
detect reply-based closures and unreplied sent threads.

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/sync_received_mail.py
    agents/scripts/.venv/bin/python3 agents/scripts/sync_received_mail.py --days 60
    agents/scripts/.venv/bin/python3 agents/scripts/sync_received_mail.py --full
"""
import argparse
import email.utils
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
DEFAULT_DAYS = 30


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
        print(f"Error: No credentials found at {TOKEN_FILE} or in Keychain for {KEYCHAIN_ACCOUNT}.", file=sys.stderr)
        print(f"Run: python3 -c \"import keyring; print(keyring.get_password('{KEYCHAIN_SERVICE}', '{KEYCHAIN_ACCOUNT}'))\" > {TOKEN_FILE}", file=sys.stderr)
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


def load_existing_cache(path):
    """Load existing received-messages cache if present.

    Returns (synced_at: datetime | None, messages: dict[message_id, record]).
    """
    if not path.is_file():
        return None, {}

    messages = {}
    synced_at = None
    try:
        with open(path, "r", encoding="utf-8") as f:
            for i, line in enumerate(f):
                line = line.strip()
                if not line:
                    continue
                record = json.loads(line)
                if i == 0 and "_cache" in record:
                    ts = record.get("_synced_at", "")
                    if ts:
                        synced_at = datetime.fromisoformat(ts)
                    continue
                msg_id = record.get("message_id")
                if msg_id:
                    messages[msg_id] = record
    except (json.JSONDecodeError, OSError) as e:
        print(f"Warning: Could not read existing cache ({e}). Starting fresh.", file=sys.stderr)
        return None, {}

    return synced_at, messages


def fetch_received_message_ids(service, query):
    """Fetch all message IDs matching the query, handling pagination."""
    ids = []
    page_token = None

    while True:
        response = (
            service.users()
            .messages()
            .list(userId="me", q=query, maxResults=500, pageToken=page_token)
            .execute()
        )
        ids.extend(m["id"] for m in response.get("messages", []))
        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return ids


def parse_addresses(header_value):
    """Parse RFC 2822 address header into list of {name, email} dicts."""
    if not header_value:
        return []
    parsed = email.utils.getaddresses([header_value])
    return [
        {"name": name.strip(), "email": addr.lower()}
        for name, addr in parsed
        if addr
    ]


def parse_single_address(header_value):
    """Parse a single address header (typically From) into {name, email} or None."""
    addrs = parse_addresses(header_value)
    return addrs[0] if addrs else None


def fetch_and_transform_message(service, msg_id):
    """Fetch message metadata and transform to cache schema."""
    response = (
        service.users()
        .messages()
        .get(
            userId="me",
            id=msg_id,
            format="metadata",
            metadataHeaders=["From", "To", "Cc", "Subject", "Date"],
        )
        .execute()
    )

    # Build header lookup
    headers = {}
    for h in response.get("payload", {}).get("headers", []):
        headers[h["name"]] = h["value"]

    # Convert internalDate (epoch ms) to ISO 8601
    internal_date_ms = int(response.get("internalDate", "0"))
    dt = datetime.fromtimestamp(internal_date_ms / 1000, tz=timezone.utc)
    date_iso = dt.strftime("%Y-%m-%dT%H:%M:%S%z")

    return {
        "message_id": msg_id,
        "thread_id": response.get("threadId", ""),
        "date": date_iso,
        "from": parse_single_address(headers.get("From", "")),
        "to": parse_addresses(headers.get("To", "")),
        "cc": parse_addresses(headers.get("Cc", "")),
        "subject": headers.get("Subject", ""),
        "snippet": response.get("snippet", ""),
        "labels": response.get("labelIds", []),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Sync Gmail received (inbox) messages to JSONL cache"
    )
    parser.add_argument(
        "--days",
        type=int,
        default=DEFAULT_DAYS,
        help=f"Include received messages from the last N days (default: {DEFAULT_DAYS})",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Force full refresh, ignoring existing cache",
    )
    args = parser.parse_args()

    root = find_repo_root()
    if not root:
        print("Error: could not find repo root (no CLAUDE.md found).", file=sys.stderr)
        sys.exit(1)

    output_path = root / "operations" / "received-messages.jsonl"

    # Auth
    print(f"Loading credentials for {KEYCHAIN_ACCOUNT}...", file=sys.stderr)
    credentials = load_credentials()
    service = build("gmail", "v1", credentials=credentials)

    # Load existing cache for incremental sync
    incremental = False
    existing_synced_at, existing_messages = None, {}
    if not args.full:
        existing_synced_at, existing_messages = load_existing_cache(output_path)

    # Build query. NOTE: `in:inbox` is intentionally NOT used. Archive is a
    # closure signal for reconcile_followups.py (reply arrives → {user} reads
    # → archives → INBOX label removed). Filtering on `in:inbox` here would
    # drop those messages from the cache before reconciliation can match them.
    # The triage_preflight.py filter requires the INBOX label to keep archived
    # messages out of the triage queue while leaving them in the cache.
    # Excludes sent/drafts/spam/trash; chats are excluded by default.
    base_filter = "-in:sent -in:drafts -in:spam -in:trash"
    if existing_synced_at and not args.full:
        # Incremental: fetch messages after last sync date
        after_date = existing_synced_at.strftime("%Y/%m/%d")
        query = f"{base_filter} after:{after_date}"
        incremental = True
        print(f"Incremental sync: fetching messages received after {after_date}...", file=sys.stderr)
    else:
        query = f"{base_filter} newer_than:{args.days}d"
        print(f"Full sync: fetching messages from the last {args.days} days...", file=sys.stderr)

    # Fetch message IDs
    all_ids = fetch_received_message_ids(service, query)
    print(f"Found {len(all_ids)} message IDs from API.", file=sys.stderr)

    # Dedup: skip IDs already in cache
    new_ids = [mid for mid in all_ids if mid not in existing_messages]
    skipped = len(all_ids) - len(new_ids)
    if skipped > 0:
        print(f"Skipping {skipped} already-cached messages.", file=sys.stderr)
    print(f"Fetching metadata for {len(new_ids)} new messages...", file=sys.stderr)

    # Fetch metadata for new messages
    new_messages = {}
    for i, msg_id in enumerate(new_ids, 1):
        try:
            msg = fetch_and_transform_message(service, msg_id)
            new_messages[msg["message_id"]] = msg
        except Exception as e:
            print(f"  Warning: failed to fetch {msg_id}: {e}", file=sys.stderr)
            continue

        # Progress reporting
        if len(new_ids) > 100 and i % 100 == 0:
            print(f"  Fetched {i}/{len(new_ids)}...", file=sys.stderr)
        elif len(new_ids) <= 100 and i % 10 == 0:
            print(f"  Fetched {i}/{len(new_ids)}...", file=sys.stderr)

    # Merge: existing + new (new wins on ID collision)
    merged = {**existing_messages, **new_messages}

    # Prune: drop messages older than the --days window
    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    pruned = {}
    for msg_id, msg in merged.items():
        try:
            msg_date = datetime.fromisoformat(msg["date"])
            if msg_date >= cutoff:
                pruned[msg_id] = msg
        except (ValueError, KeyError):
            # Keep messages with unparseable dates rather than losing them
            pruned[msg_id] = msg

    pruned_count = len(merged) - len(pruned)
    if pruned_count > 0:
        print(f"Pruned {pruned_count} messages older than {args.days} days.", file=sys.stderr)

    # Sort by date descending for readability
    sorted_messages = sorted(
        pruned.values(),
        key=lambda m: m.get("date", ""),
        reverse=True,
    )

    # Write cache
    header = {
        "_cache": "received-messages",
        "_synced_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "_days": args.days,
        "_message_count": len(sorted_messages),
        "_incremental": incremental,
        "_new_messages": len(new_messages),
    }

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(header) + "\n")
        for msg in sorted_messages:
            f.write(json.dumps(msg) + "\n")

    print(
        f"Wrote {len(sorted_messages)} messages to {output_path.relative_to(root)}"
        f" ({len(new_messages)} new, {len(existing_messages) - pruned_count} carried)"
    )


if __name__ == "__main__":
    main()
