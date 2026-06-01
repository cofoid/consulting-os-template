#!/usr/bin/env python3
"""Atomic meeting-ingestion write: meetings.jsonl row + granola-cache status marker.

Closes the silent-skip gap documented in knowledge/debug/2026-04-15-granola-cache-status-drift.md
(Issue 2): 118 meetings written, only 20 with cache markers — 17% compliance when the
status-update instruction lived 5 sections away from the meeting-write.

Usage:
    echo '{"meeting": {...meeting row...}, "granola_id": "uuid"}' \
      | agents/scripts/.venv/bin/python3 agents/scripts/write_meeting_ingested.py

Alternative for skipped meetings:
    echo '{"skip": {"granola_id": "uuid", "reason": "no actionable content"}}' \
      | agents/scripts/.venv/bin/python3 agents/scripts/write_meeting_ingested.py --skip

Contract:
    - Reads a single JSON object on stdin.
    - For ingestion: appends the meeting row to operations/meetings.jsonl, then appends
      a `_phase: processed, status: ingested` row to operations/granola-cache.jsonl.
    - For skips (--skip flag or top-level "skip" key): appends only the cache row with
      `_phase: processed, status: skipped, skip_reason: ...`.
    - If the meeting-write succeeds but the cache-write fails, appends an error marker
      row to granola-cache.jsonl with status="ingested-cache-write-failed" so the
      divergence is visible to audits. Exits 1 so callers see the partial failure.
    - If the meeting-write itself fails, exits 2 and writes nothing to the cache.

Exit codes:
    0 — both writes succeeded
    1 — meeting written but cache marker failed; error row appended to cache
    2 — meeting-write failed; nothing appended
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def find_repo_root():
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    raise SystemExit("fatal: could not find repo root")


def append_jsonl(root: Path, target: str, record: dict) -> tuple[bool, str]:
    """Pipe a record through append_jsonl.py. Returns (ok, stderr)."""
    venv_py = root / "agents/scripts/.venv/bin/python3"
    python = venv_py if venv_py.exists() else Path(sys.executable)
    script = root / "agents/scripts/append_jsonl.py"
    proc = subprocess.run(
        [str(python), str(script), target],
        input=json.dumps(record) + "\n",
        capture_output=True,
        text=True,
        cwd=root,
    )
    return proc.returncode == 0, (proc.stderr or "") + (proc.stdout or "")


def main():
    parser = argparse.ArgumentParser(
        description="Atomic write: meetings.jsonl + granola-cache status marker."
    )
    parser.add_argument(
        "--skip",
        action="store_true",
        help="Skip mode: write only the cache row with status=skipped.",
    )
    args = parser.parse_args()

    root = find_repo_root()

    try:
        payload = json.loads(sys.stdin.read())
    except json.JSONDecodeError as e:
        print(f"fatal: invalid JSON on stdin: {e}", file=sys.stderr)
        sys.exit(2)

    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    # Skip path: write only the cache row
    if args.skip or "skip" in payload:
        skip = payload.get("skip", payload)
        granola_id = skip.get("granola_id")
        reason = skip.get("reason") or skip.get("skip_reason") or ""
        if not granola_id:
            print("fatal: skip payload requires granola_id", file=sys.stderr)
            sys.exit(2)
        cache_row = {
            "granola_id": granola_id,
            "status": "skipped",
            "_phase": "processed",
            "processed_at": now,
            "skip_reason": reason,
        }
        ok, err = append_jsonl(root, "operations/granola-cache.jsonl", cache_row)
        if not ok:
            print(f"fatal: cache skip-write failed:\n{err}", file=sys.stderr)
            sys.exit(2)
        print(f"skipped {granola_id}")
        return

    # Ingest path: meetings.jsonl row + cache marker
    meeting = payload.get("meeting")
    granola_id = payload.get("granola_id") or (meeting or {}).get("granola_id")
    if not meeting or not granola_id:
        print(
            "fatal: ingest payload requires top-level 'meeting' object and 'granola_id' "
            "(either at the top level or inside the meeting row)",
            file=sys.stderr,
        )
        sys.exit(2)

    # Step 1: append meeting row
    ok, err = append_jsonl(root, "operations/meetings.jsonl", meeting)
    if not ok:
        print(f"fatal: meetings.jsonl write failed:\n{err}", file=sys.stderr)
        sys.exit(2)

    # Step 2: append cache status marker
    cache_row = {
        "granola_id": granola_id,
        "status": "ingested",
        "_phase": "processed",
        "processed_at": now,
    }
    ok, err = append_jsonl(root, "operations/granola-cache.jsonl", cache_row)
    if not ok:
        # Partial failure: meeting written but cache marker missing.
        # Append an error marker so the divergence is visible to audits.
        error_row = {
            "granola_id": granola_id,
            "status": "ingested-cache-write-failed",
            "_phase": "processed",
            "processed_at": now,
            "reason": err.strip()[:500],
        }
        # This secondary write may also fail; append_jsonl will complain but we
        # exit with the partial-failure code regardless.
        append_jsonl(root, "operations/granola-cache.jsonl", error_row)
        print(
            f"warn: meeting {meeting.get('id','?')} written, cache marker failed:\n{err}",
            file=sys.stderr,
        )
        sys.exit(1)

    print(f"ingested {meeting.get('id','?')} (granola {granola_id})")


if __name__ == "__main__":
    main()
