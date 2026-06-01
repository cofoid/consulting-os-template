#!/usr/bin/env python3
"""Sync Gmail inbox messages to operations/inbox-cache.jsonl.

Append-only cache with archive-and-append semantics for label/read-state changes.
Bound to {email}@{org}.com via the hardened-workspace MCP Keychain credentials.

Modes:
- default: delta sync since last run (uses sync state file)
- --since YYYY-MM-DD: sync from given date forward
- --full: rebuild last 90 days (renames existing cache to .bak)

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/sync_inbox.py
    agents/scripts/.venv/bin/python3 agents/scripts/sync_inbox.py --since 2026-04-01
    agents/scripts/.venv/bin/python3 agents/scripts/sync_inbox.py --full
"""
import argparse
import email.utils
import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import keyring
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

KEYCHAIN_SERVICE = "hardened-google-workspace-mcp"
KEYCHAIN_ACCOUNT = "{email}@{org}.com"
DEFAULT_FIRST_RUN_DAYS = 30
FULL_REBUILD_DAYS = 90

SCHEMA_HEADER = {
    "_schema": "inbox-cache",
    "_version": "1.0",
    "_description": (
        "Gmail inbox cache for EA, populated by sync script. "
        "{email}@{org}.com only. Append-only; label/read-state changes "
        "archive the old row and append a new active row."
    ),
}


def find_repo_root():
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def load_credentials():
    creds_json = keyring.get_password(KEYCHAIN_SERVICE, KEYCHAIN_ACCOUNT)
    if not creds_json:
        print(
            f"Error: No credentials found in Keychain for {KEYCHAIN_ACCOUNT}.",
            file=sys.stderr,
        )
        print(
            "Run the hardened-workspace MCP server first to authenticate.",
            file=sys.stderr,
        )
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


def parse_addresses(header_value):
    if not header_value:
        return []
    parsed = email.utils.getaddresses([header_value])
    return [addr.lower() for _, addr in parsed if addr]


def load_cache(path):
    """Return (header_present: bool, rows: list[dict]).

    Rows are returned in file order. Caller decides what to do with them.
    """
    if not path.is_file():
        return False, []
    rows = []
    header_present = False
    with open(path, "r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as e:
                print(f"Warning: skipping malformed line {i+1}: {e}", file=sys.stderr)
                continue
            if i == 0 and "_schema" in rec:
                header_present = True
                continue
            rows.append(rec)
    return header_present, rows


def latest_active_by_id(rows):
    """Return dict[id] -> latest active row (skips archived)."""
    out = {}
    for r in rows:
        if r.get("status") != "active":
            continue
        out[r["id"]] = r
    return out


def load_sync_state(path):
    if not path.is_file():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def save_sync_state(path, state):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
        f.write("\n")


def fetch_message_ids(service, query):
    ids = []
    page_token = None
    while True:
        resp = (
            service.users()
            .messages()
            .list(userId="me", q=query, maxResults=500, pageToken=page_token)
            .execute()
        )
        ids.extend(m["id"] for m in resp.get("messages", []))
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return ids


def fetch_message(service, msg_id):
    resp = (
        service.users()
        .messages()
        .get(
            userId="me",
            id=msg_id,
            format="metadata",
            metadataHeaders=["From", "To", "Subject", "Date"],
        )
        .execute()
    )
    headers = {h["name"]: h["value"] for h in resp.get("payload", {}).get("headers", [])}
    internal_ms = int(resp.get("internalDate", "0"))
    dt = datetime.fromtimestamp(internal_ms / 1000, tz=timezone.utc)
    date_iso = dt.strftime("%Y-%m-%dT%H:%M:%S%z")
    labels = resp.get("labelIds", []) or []
    return {
        "id": msg_id,
        "thread_id": resp.get("threadId", ""),
        "from": headers.get("From", ""),
        "to": parse_addresses(headers.get("To", "")),
        "subject": headers.get("Subject", ""),
        "snippet": (resp.get("snippet", "") or "")[:150],
        "date": date_iso,
        "labels": labels,
        "unread": "UNREAD" in labels,
        "status": "active",
    }


def row_changed(old, new):
    """Detect label or unread changes worth archiving the old row over."""
    return set(old.get("labels", [])) != set(new.get("labels", [])) or old.get(
        "unread"
    ) != new.get("unread")


def write_cache(path, rows):
    """Rewrite cache: schema header + rows, in given order."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(SCHEMA_HEADER) + "\n")
        for r in rows:
            f.write(json.dumps(r) + "\n")


def append_rows(path, header_present, rows_to_append):
    """Append rows; write header first if missing."""
    mode = "a" if header_present else "w"
    with open(path, mode, encoding="utf-8") as f:
        if not header_present:
            f.write(json.dumps(SCHEMA_HEADER) + "\n")
        for r in rows_to_append:
            f.write(json.dumps(r) + "\n")


def main():
    parser = argparse.ArgumentParser(description="Sync Gmail inbox to JSONL cache")
    parser.add_argument(
        "--since",
        type=str,
        default=None,
        help="Sync from YYYY-MM-DD forward (overrides delta state)",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help=f"Rebuild last {FULL_REBUILD_DAYS} days from scratch",
    )
    args = parser.parse_args()

    root = find_repo_root()
    if not root:
        print("Error: could not find repo root.", file=sys.stderr)
        sys.exit(1)

    cache_path = root / "operations" / "inbox-cache.jsonl"
    state_path = root / "operations" / ".inbox-sync-state.json"

    print(f"Loading credentials for {KEYCHAIN_ACCOUNT}...", file=sys.stderr)
    creds = load_credentials()
    service = build("gmail", "v1", credentials=creds)

    state = load_sync_state(state_path)

    # Determine query and existing-rows handling
    if args.full:
        if cache_path.is_file():
            # .bak retained indefinitely by design — see knowledge/decisions/2026-04-28-cli-email-cache-build-spec.md
            bak = cache_path.with_suffix(cache_path.suffix + ".bak")
            shutil.move(str(cache_path), str(bak))
            print(f"Moved existing cache to {bak.name}", file=sys.stderr)
        existing_active = {}
        existing_rows = []
        header_present = False
        query = f"in:inbox newer_than:{FULL_REBUILD_DAYS}d"
        mode_label = f"full rebuild ({FULL_REBUILD_DAYS}d)"
    else:
        header_present, existing_rows = load_cache(cache_path)
        existing_active = latest_active_by_id(existing_rows)
        if args.since:
            try:
                since_dt = datetime.strptime(args.since, "%Y-%m-%d")
            except ValueError:
                print("Error: --since must be YYYY-MM-DD", file=sys.stderr)
                sys.exit(1)
            query = f"in:inbox after:{since_dt.strftime('%Y/%m/%d')}"
            mode_label = f"since {args.since}"
        else:
            last_sync = state.get("last_sync_at")
            if last_sync:
                try:
                    last_dt = datetime.fromisoformat(last_sync)
                except ValueError:
                    last_dt = None
            else:
                last_dt = None
            if last_dt:
                # Gmail "after:" is date-granular; back off one day to avoid edge misses.
                anchor = (last_dt - timedelta(days=1)).strftime("%Y/%m/%d")
                query = f"in:inbox after:{anchor}"
                mode_label = f"delta since {anchor}"
            else:
                query = f"in:inbox newer_than:{DEFAULT_FIRST_RUN_DAYS}d"
                mode_label = f"first-run ({DEFAULT_FIRST_RUN_DAYS}d)"

    print(f"Mode: {mode_label}", file=sys.stderr)
    print(f"Query: {query}", file=sys.stderr)

    started = datetime.now(timezone.utc)
    ids = fetch_message_ids(service, query)
    print(f"API returned {len(ids)} message IDs.", file=sys.stderr)

    added = 0
    archived = 0
    unchanged = 0
    fetched = 0
    failed = 0

    new_rows_to_append = []
    rows_to_archive_ids = set()

    for i, mid in enumerate(ids, 1):
        try:
            new_rec = fetch_message(service, mid)
            fetched += 1
        except Exception as e:
            print(f"  Warning: failed to fetch {mid}: {e}", file=sys.stderr)
            failed += 1
            continue

        old = existing_active.get(mid)
        if old is None:
            new_rows_to_append.append(new_rec)
            added += 1
        elif row_changed(old, new_rec):
            rows_to_archive_ids.add(mid)
            new_rows_to_append.append(new_rec)
            archived += 1
        else:
            unchanged += 1

        if len(ids) > 100 and i % 100 == 0:
            print(f"  Fetched {i}/{len(ids)}...", file=sys.stderr)

    if args.full:
        # Fresh write: only the new rows.
        write_cache(cache_path, new_rows_to_append)
    else:
        if rows_to_archive_ids:
            # Mutate existing rows in memory: flip matching active rows to archived.
            mutated = []
            for r in existing_rows:
                if (
                    r.get("status") == "active"
                    and r.get("id") in rows_to_archive_ids
                ):
                    r = {**r, "status": "archived"}
                mutated.append(r)
            # Rewrite cache with mutated history + new rows appended.
            write_cache(cache_path, mutated + new_rows_to_append)
        elif new_rows_to_append:
            append_rows(cache_path, header_present, new_rows_to_append)
        elif not header_present and not existing_rows:
            # Empty cache, nothing to add — still write the header so the file exists.
            write_cache(cache_path, [])

    finished = datetime.now(timezone.utc)
    state["last_sync_at"] = finished.isoformat()
    state["last_query"] = query
    state["last_mode"] = mode_label
    state["last_added"] = added
    state["last_archived"] = archived
    save_sync_state(state_path, state)

    elapsed = (finished - started).total_seconds()
    print(
        f"Done in {elapsed:.1f}s. added={added} archived={archived} "
        f"unchanged={unchanged} fetched={fetched} failed={failed}",
        file=sys.stderr,
    )
    # stdout summary for skill wrapper consumption
    print(
        json.dumps(
            {
                "added": added,
                "archived": archived,
                "unchanged": unchanged,
                "fetched": fetched,
                "failed": failed,
                "elapsed_sec": round(elapsed, 2),
                "mode": mode_label,
            }
        )
    )


if __name__ == "__main__":
    main()
