#!/usr/bin/env python3
"""Sync meeting transcripts from the Granola Personal API to disk.

Reads the Granola API key from ~/.granola/api_key, fetches notes with
transcripts, writes each transcript as a standalone markdown file under
operations/transcripts/, and appends a transcript-synced row to
operations/granola-cache.jsonl.

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/sync_granola_transcripts.py
    agents/scripts/.venv/bin/python3 agents/scripts/sync_granola_transcripts.py --past-days 7
    agents/scripts/.venv/bin/python3 agents/scripts/sync_granola_transcripts.py --since 2026-05-01
    agents/scripts/.venv/bin/python3 agents/scripts/sync_granola_transcripts.py --past-days 7 --dry-run
    agents/scripts/.venv/bin/python3 agents/scripts/sync_granola_transcripts.py --past-days 7 --force
"""
import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

GRANOLA_API_BASE = "https://public-api.granola.ai"
API_KEY_PATH = Path.home() / ".granola" / "api_key"
RATE_LIMIT_SLEEP = 0.2  # 5 req/s sustained


def find_repo_root():
    """Walk up from script location looking for CLAUDE.md."""
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def load_api_key():
    """Read the Granola API key from ~/.granola/api_key."""
    if not API_KEY_PATH.exists():
        print(
            f"Error: Granola API key file not found at {API_KEY_PATH}\n"
            "Create the file and paste your Granola Personal API key into it.\n"
            "You can generate a key at https://app.granola.ai/settings/api"
        )
        sys.exit(1)
    key = API_KEY_PATH.read_text(encoding="utf-8").strip()
    if not key:
        print(f"Error: {API_KEY_PATH} is empty. Paste your Granola API key into it.")
        sys.exit(1)
    return key


def make_session(api_key):
    """Return a requests.Session pre-configured with the auth header."""
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {api_key}"})
    return s


def slugify(text, max_len=20):
    """Apply the consulting-os slugging rules.

    1. Lowercase
    2. Replace spaces with hyphens
    3. Strip non-[a-z0-9-] characters
    4. Collapse consecutive hyphens
    5. Truncate to max_len
    6. Strip trailing hyphens
    """
    s = text.lower()
    s = s.replace(" ", "-")
    s = re.sub(r"[^a-z0-9-]", "", s)
    s = re.sub(r"-{2,}", "-", s)
    s = s[:max_len]
    s = s.rstrip("-")
    return s


def load_client_folder_map(root):
    """Build {granola_folder_raw_lower: client_id} from clients/registry.jsonl.

    Matches case-insensitively against the granola_folder field.
    """
    registry_path = root / "clients" / "registry.jsonl"
    mapping = {}
    with open(registry_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("_schema"):
                continue  # skip header
            folder = row.get("granola_folder")
            if folder:
                mapping[folder.strip().lower()] = row["id"]
    return mapping


def load_synced_ids(root):
    """Return granola_ids that don't need re-syncing.

    Synced = any row has transcript_path set, OR last-row status is
    'ingested'/'skipped' (handles meetings processed before the rewire that
    have no transcript_path in the cache).
    """
    cache_path = root / "operations" / "granola-cache.jsonl"
    path_ids: set[str] = set()
    last_status: dict[str, str] = {}
    with open(cache_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("_schema"):
                continue
            gid = row.get("granola_id")
            if not gid:
                continue
            if row.get("transcript_path"):
                path_ids.add(gid)
            if row.get("status"):
                last_status[gid] = row["status"]
    terminal = {"ingested", "skipped"}
    return path_ids | {gid for gid, s in last_status.items() if s in terminal}


def fetch_notes_page(session, updated_after_iso, page_size=30, cursor=None):
    """Fetch one page of notes from GET /v1/notes."""
    params = {"updated_after": updated_after_iso, "page_size": page_size}
    if cursor:
        params["cursor"] = cursor
    resp = session.get(f"{GRANOLA_API_BASE}/v1/notes", params=params)
    if not resp.ok:
        print(f"  API error {resp.status_code}: {resp.text[:500]}", file=sys.stderr)
    resp.raise_for_status()
    return resp.json()


def fetch_note_detail(session, note_id):
    """Fetch a single note with transcript via GET /v1/notes/{id}?include=transcript."""
    resp = session.get(
        f"{GRANOLA_API_BASE}/v1/notes/{note_id}",
        params={"include": "transcript"},
    )
    resp.raise_for_status()
    return resp.json()


def resolve_speaker_name(speaker):
    """Return the best display name for a transcript speaker.

    Actual API shape: {source: "microphone"|"speaker", diarization_label: optional}
    Priority: diarization_label → source-based fallback ("{user}" for mic, "Participant" for remote)
    """
    s = speaker or {}
    label = s.get("diarization_label", "")
    if label:
        return label
    source = s.get("source", "")
    if source == "microphone":
        return "{user}"
    return "Participant"


def note_time(detail):
    """Extract HH:MM from calendar_event scheduled_start_time, or '00:00'."""
    cal = detail.get("calendar_event") or {}
    start = cal.get("scheduled_start_time") or ""
    if start:
        try:
            # ISO 8601 — strip trailing Z for fromisoformat compat
            dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
            return dt.strftime("%H:%M")
        except Exception:
            pass
    return "00:00"


def note_duration_str(detail):
    """Derive duration string from calendar_event start/end times, or 'unknown'."""
    cal = detail.get("calendar_event") or {}
    start = cal.get("scheduled_start_time")
    end = cal.get("scheduled_end_time")
    if start and end:
        try:
            from datetime import datetime
            fmt = "%Y-%m-%dT%H:%M:%S%z"
            s = datetime.fromisoformat(start)
            e = datetime.fromisoformat(end)
            minutes = int((e - s).total_seconds() / 60)
            return f"{minutes} minutes"
        except Exception:
            pass
    return "unknown"


def build_transcript_markdown(note_summary, detail):
    """Build the transcript markdown string from list-endpoint summary and detail response."""
    title = note_summary.get("title") or detail.get("title") or "Untitled"
    date_str = note_date(note_summary)  # YYYY-MM-DD
    duration_str = note_duration_str(detail)

    # Attendees from detail (list endpoint only has id/title/owner/created_at/updated_at)
    attendees_raw = detail.get("attendees") or []
    if attendees_raw and isinstance(attendees_raw[0], dict):
        attendee_names = [a.get("name") or a.get("email") or "" for a in attendees_raw]
    else:
        attendee_names = [str(a) for a in attendees_raw]
    attendees_str = ", ".join(n for n in attendee_names if n) or "Unknown"

    lines = [
        f"# {title}",
        "",
        f"**Date:** {date_str}",
        f"**Duration:** {duration_str}",
        f"**Attendees:** {attendees_str}",
        "",
        "---",
        "",
    ]

    transcript = detail.get("transcript") or []
    for utterance in transcript:
        speaker = utterance.get("speaker") or {}
        name = resolve_speaker_name(speaker)
        text = (utterance.get("text") or "").strip()
        if text:
            lines.append(f"**{name}:** {text}")
            lines.append("")

    return "\n".join(lines)


def note_date(note_summary):
    """Extract YYYY-MM-DD from a note summary. Uses created_at (list endpoint field)."""
    return (note_summary.get("created_at") or note_summary.get("date") or "")[:10]


def note_folder_name(note_summary, detail):
    """Extract the Granola folder name from detail's folder_membership array."""
    memberships = detail.get("folder_membership") or []
    if memberships:
        return memberships[0].get("name") or ""
    return ""


def build_central_path(root, note_summary, detail):
    """Build the repo root-relative path string for the central transcript file."""
    date_str = note_date(note_summary)
    folder = note_folder_name(note_summary, detail)
    folder_slug = slugify(folder) if folder.strip() else "no-folder"
    title = note_summary.get("title") or "untitled"
    title_slug = slugify(title)
    filename = f"{date_str}_{folder_slug}_{title_slug}.md"
    return f"operations/transcripts/{filename}"


def build_client_path(client_id, note_summary):
    """Build the repo root-relative path string for the client transcript copy."""
    date_str = note_date(note_summary)
    title = note_summary.get("title") or "untitled"
    title_slug = slugify(title)
    filename = f"{date_str}_{title_slug}.md"
    return f"clients/{client_id}/transcripts/{filename}"


def append_jsonl_row(root, jsonl_path_rel, row, dry_run):
    """Append a JSONL row to the given file using append_jsonl.py."""
    if dry_run:
        print(f"  [dry-run] Would append to {jsonl_path_rel}: {json.dumps(row)}")
        return

    append_script = root / "agents" / "scripts" / "append_jsonl.py"
    venv_python = root / "agents" / "scripts" / ".venv" / "bin" / "python3"
    python = venv_python if venv_python.exists() else Path(sys.executable)
    result = subprocess.run(
        [str(python), str(append_script), str(root / jsonl_path_rel)],
        input=json.dumps(row),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"  Warning: append_jsonl.py failed: {result.stderr.strip()}")
    else:
        print(f"  Appended row to {jsonl_path_rel}")


def main():
    parser = argparse.ArgumentParser(
        description="Sync Granola Personal API transcripts to disk"
    )
    since_group = parser.add_mutually_exclusive_group()
    since_group.add_argument(
        "--since",
        metavar="YYYY-MM-DD",
        help="Fetch notes updated after this date (default: 30 days ago)",
    )
    since_group.add_argument(
        "--past-days",
        type=int,
        metavar="N",
        help="Shorthand: fetch notes updated in the last N days",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing transcript files (default: skip)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned writes without writing anything",
    )
    args = parser.parse_args()

    root = find_repo_root()
    if not root:
        print("Error: could not find repo root (no CLAUDE.md found).")
        sys.exit(1)

    # Resolve since date
    if args.since:
        since_dt = datetime.strptime(args.since, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    elif args.past_days is not None:
        since_dt = datetime.now(timezone.utc) - timedelta(days=args.past_days)
    else:
        since_dt = datetime.now(timezone.utc) - timedelta(days=30)

    since_iso = since_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"Fetching notes updated after: {since_iso}")
    if args.dry_run:
        print("[dry-run mode — no files or JSONL rows will be written]")

    api_key = load_api_key()
    session = make_session(api_key)

    client_folder_map = load_client_folder_map(root)
    print(f"Loaded {len(client_folder_map)} client→folder mappings from registry.")

    synced_ids = load_synced_ids(root)
    print(f"Already synced: {len(synced_ids)} transcript IDs in cache.")

    # Pagination loop
    cursor = None
    total_notes = 0
    synced_count = 0
    skipped_exists = 0
    skipped_no_transcript = 0

    while True:
        page = fetch_notes_page(session, since_iso, page_size=30, cursor=cursor)
        notes = page.get("notes") or []
        has_more = page.get("hasMore", False)
        cursor = page.get("cursor")

        total_notes += len(notes)
        print(f"Fetched page: {len(notes)} notes (hasMore={has_more})")

        for note_summary in notes:
            note_id = note_summary.get("id")
            title = note_summary.get("title") or "Untitled"

            # Skip already synced (unless --force)
            if note_id in synced_ids and not args.force:
                print(f"  Skipping {note_id} ({title!r}) — already synced")
                skipped_exists += 1
                continue

            # Fetch detail with transcript (rate-limited)
            # Must happen before path-building: folder name lives in detail.folder_membership,
            # not in the list-endpoint summary.
            time.sleep(RATE_LIMIT_SLEEP)
            detail = fetch_note_detail(session, note_id)

            transcript = detail.get("transcript") or []
            if not transcript:
                print(f"  Skipping {note_id} ({title!r}) — no transcript in detail response")
                skipped_no_transcript += 1
                continue

            # Build paths (requires detail for folder_membership)
            central_rel = build_central_path(root, note_summary, detail)
            central_abs = root / central_rel

            if central_abs.exists() and not args.force:
                print(f"  Skipping {note_id} ({title!r}) — file exists: {central_rel}")
                skipped_exists += 1
                continue

            markdown_content = build_transcript_markdown(note_summary, detail)

            # Determine client copy path via folder_membership
            folder = note_folder_name(note_summary, detail)
            client_id = client_folder_map.get(folder.strip().lower())
            client_rel = build_client_path(client_id, note_summary) if client_id else None

            if args.dry_run:
                print(f"  [dry-run] Would write: {central_rel}")
                if client_rel:
                    print(f"  [dry-run] Would write client copy: {client_rel}")
                row = {
                    "granola_id": note_id,
                    "_phase": "raw",
                    "status": "new",
                    "title": title,
                    "date": note_date(note_summary),
                    "time": "00:00",
                    "attendees": [],
                    "transcript_path": central_rel,
                }
                if client_rel:
                    row["client_transcript_path"] = client_rel
                print(f"  [dry-run] Would append to granola-cache.jsonl: {json.dumps(row)}")
                synced_count += 1
                continue

            # Write central transcript file
            central_abs.parent.mkdir(parents=True, exist_ok=True)
            central_abs.write_text(markdown_content, encoding="utf-8")
            print(f"  Wrote: {central_rel}")

            # Write client copy if mapped
            if client_rel:
                client_abs = root / client_rel
                client_abs.parent.mkdir(parents=True, exist_ok=True)
                client_abs.write_text(markdown_content, encoding="utf-8")
                print(f"  Wrote client copy: {client_rel}")

            # Append raw/new row so meeting-ingestion finds it via granola_cache_status.py
            attendees_raw = detail.get("attendees") or []
            if attendees_raw and isinstance(attendees_raw[0], dict):
                attendees_list = [
                    {"name": a.get("name") or "", "email": a.get("email") or ""}
                    for a in attendees_raw
                ]
            else:
                attendees_list = []
            row = {
                "granola_id": note_id,
                "_phase": "raw",
                "status": "new",
                "title": title,
                "date": note_date(note_summary),
                "time": note_time(detail),
                "attendees": attendees_list,
                "transcript_path": central_rel,
            }
            if client_rel:
                row["client_transcript_path"] = client_rel

            append_jsonl_row(root, "operations/granola-cache.jsonl", row, dry_run=False)
            synced_count += 1

        if not has_more:
            break

    print(
        f"\nDone. Total notes in range: {total_notes} | "
        f"Synced: {synced_count} | "
        f"Skipped (exists): {skipped_exists} | "
        f"Skipped (no transcript): {skipped_no_transcript}"
    )

    # Always update granola-cache.jsonl mtime so the daily-review freshness check
    # (-mmin -120) sees the job ran, even when no new transcripts were written.
    if not args.dry_run:
        cache_path = root / "operations" / "granola-cache.jsonl"
        if cache_path.exists():
            cache_path.touch()


if __name__ == "__main__":
    main()
