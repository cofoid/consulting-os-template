#!/usr/bin/env python3
"""Print materialized status counts from operations/granola-cache.jsonl.

Materializes by granola_id (last entry per id wins), then counts by status.
Default output: one line: new=N ingested=M skipped=K

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/granola_cache_status.py
    agents/scripts/.venv/bin/python3 agents/scripts/granola_cache_status.py --date 2026-04-15
    agents/scripts/.venv/bin/python3 agents/scripts/granola_cache_status.py --since 2026-04-10
    agents/scripts/.venv/bin/python3 agents/scripts/granola_cache_status.py --days 7
    agents/scripts/.venv/bin/python3 agents/scripts/granola_cache_status.py --format detail
    agents/scripts/.venv/bin/python3 agents/scripts/granola_cache_status.py --format detail --transcript-status
    agents/scripts/.venv/bin/python3 agents/scripts/granola_cache_status.py --audit
    agents/scripts/.venv/bin/python3 agents/scripts/granola_cache_status.py --audit --since 2026-04-06
    agents/scripts/.venv/bin/python3 agents/scripts/granola_cache_status.py --dedup <id1> <id2>
    agents/scripts/.venv/bin/python3 agents/scripts/granola_cache_status.py --dedup-file ids.txt
"""
import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

PLACEHOLDER_RE = re.compile(r"^\[.*persisted.*\]$|^\[full transcript\]$|^\[transcript\]$")
MIN_REAL_TRANSCRIPT_LEN = 200
TERMINAL_STATUSES = frozenset({"ingested", "skipped"})


def merge_sticky(existing: dict, new: dict) -> dict:
    """Merge `new` into `existing`, keeping `status` sticky at terminal values.

    Once a granola_id's materialized status is `ingested` or `skipped`, a later
    row cannot regress it to `new`. A row carrying `_phase: "reopen"` is the
    only discriminator that lifts the lock. Non-status fields merge normally.
    """
    current_status = existing.get("status")
    new_status = new.get("status")
    phase = new.get("_phase")
    merged = dict(existing)
    merged.update(new)
    if (
        current_status in TERMINAL_STATUSES
        and new_status not in TERMINAL_STATUSES
        and phase != "reopen"
        and new_status is not None
    ):
        merged["status"] = current_status
    return merged


def find_repo_root():
    """Walk up from script location looking for CLAUDE.md."""
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Print materialized status counts from "
            "operations/granola-cache.jsonl. Default output is "
            "'new=N ingested=M skipped=K' (summary). Use --date/--since to "
            "narrow the window and --format detail for per-meeting rows."
        )
    )
    parser.add_argument(
        "--date",
        metavar="YYYY-MM-DD",
        help=(
            "Filter to meetings whose 'date' field equals this ISO date. "
            "Overrides --since when both are provided."
        ),
    )
    parser.add_argument(
        "--since",
        metavar="YYYY-MM-DD",
        help=(
            "Filter to meetings whose 'date' field is on or after this ISO "
            "date (lexicographic string compare)."
        ),
    )
    parser.add_argument(
        "--format",
        choices=["summary", "detail"],
        default="summary",
        help=(
            "summary (default): one-line 'new=N ingested=M skipped=K'. "
            "detail: one tab-separated row per materialized meeting "
            "(granola_id\\tstatus\\tdate\\ttitle)."
        ),
    )
    parser.add_argument(
        "--audit",
        action="store_true",
        help=(
            "Audit mode: cross-reference cache against meetings.jsonl and report "
            "placeholder transcripts, stub rows (raw-phase without date/time), "
            "and ingested-without-cache-marker divergences. Exits 1 if any "
            "issues found; 0 if clean. Honors --date/--since."
        ),
    )
    parser.add_argument(
        "--audit-detail",
        action="store_true",
        help="With --audit, also list each problematic granola_id.",
    )
    parser.add_argument(
        "--days",
        metavar="N",
        type=int,
        help=(
            "Filter to meetings in the last N days (rolling window). "
            "Equivalent to --since <today minus N days>. "
            "Overridden by --date when both are provided."
        ),
    )
    parser.add_argument(
        "--transcript-status",
        action="store_true",
        help=(
            "Augment --format detail output with a transcript_phase column. "
            "Values: real (transcript present, >=200 chars, no placeholder pattern), "
            "placeholder (matches placeholder pattern or below threshold), "
            "missing (no transcript field). Requires --format detail."
        ),
    )
    parser.add_argument(
        "--dedup",
        metavar="ID",
        nargs="+",
        help=(
            "Check which granola_ids are already present in operations/meetings.jsonl. "
            "Output: one line per id — <granola_id>\\t<present|absent>. "
            "Exit 0 always (presence/absence is informational, not an error)."
        ),
    )
    parser.add_argument(
        "--dedup-file",
        metavar="PATH",
        help=(
            "Read granola_ids from a newline-delimited file and run dedup check. "
            "Same output format as --dedup."
        ),
    )
    return parser.parse_args()


def transcript_phase(record: dict) -> str:
    """Classify a materialized cache record's transcript as real, placeholder, or missing.

    transcript_path (file on disk) is treated as real — the content is there,
    just not inlined. Inline transcript is checked for length and placeholder patterns.
    """
    if record.get("transcript_path"):
        return "real"
    t = record.get("transcript")
    if t is None:
        return "missing"
    if not isinstance(t, str):
        return "missing"
    if PLACEHOLDER_RE.match(t) or len(t) < MIN_REAL_TRANSCRIPT_LEN:
        return "placeholder"
    return "real"


def main():
    args = parse_args()

    root = find_repo_root()
    if root is None:
        print(
            "fatal: could not find repo root (no CLAUDE.md found)",
            file=sys.stderr,
        )
        sys.exit(1)

    # --dedup and --dedup-file: check granola_ids against meetings.jsonl
    if args.dedup or args.dedup_file:
        ids = list(args.dedup or [])
        if args.dedup_file:
            p = Path(args.dedup_file)
            if not p.is_file():
                print(f"fatal: --dedup-file path not found: {args.dedup_file}", file=sys.stderr)
                sys.exit(1)
            for line in p.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    ids.append(line)
        meetings_path = root / "operations" / "meetings.jsonl"
        indexed = meetings_index(meetings_path)
        for gid in ids:
            status = "present" if gid in indexed else "absent"
            print(f"{gid}\t{status}")
        sys.exit(0)

    # --days N: compute --since date as today minus N days
    if args.days is not None and not args.date:
        since_date = (date.today() - timedelta(days=args.days)).isoformat()
        # Only set if --since wasn't already provided
        if not args.since:
            args.since = since_date

    cache_path = root / "operations" / "granola-cache.jsonl"
    if not cache_path.is_file():
        if args.format == "summary":
            print("new=0 ingested=0 skipped=0")
        sys.exit(0)

    # Materialize: merge entries per granola_id (later fields win, earlier
    # metadata like date/title is preserved when a partial status update
    # lands after the initial record).
    materialized = {}
    with open(cache_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            # Skip schema header
            if "_schema" in record:
                continue
            gid = record.get("granola_id")
            if gid:
                if gid in materialized:
                    materialized[gid] = merge_sticky(materialized[gid], record)
                else:
                    materialized[gid] = dict(record)

    # Apply date filter (--date wins over --since when both provided)
    if args.date:
        materialized = {
            gid: rec
            for gid, rec in materialized.items()
            if rec.get("date") == args.date
        }
    elif args.since:
        materialized = {
            gid: rec
            for gid, rec in materialized.items()
            if (rec.get("date") or "") >= args.since
        }

    if args.audit:
        # For audit, we want the UNFILTERED materialized view so that meetings
        # whose cache rows lack date/time (stubs) can still be cross-referenced
        # against meetings.jsonl (which carries the real date). Rebuild without
        # the date filter.
        unfiltered = {}
        with open(cache_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if "_schema" in record:
                    continue
                gid = record.get("granola_id")
                if gid:
                    if gid in unfiltered:
                        unfiltered[gid] = merge_sticky(unfiltered[gid], record)
                    else:
                        unfiltered[gid] = dict(record)
        audit(
            root,
            unfiltered,
            date_filter=args.date,
            since_filter=args.since,
            detail=args.audit_detail,
        )
        return

    if args.format == "detail":
        for gid, record in materialized.items():
            status = record.get("status", "new")
            rec_date = record.get("date", "") or ""
            title = record.get("title", "") or ""
            if args.transcript_status:
                phase = transcript_phase(record)
                print(f"{gid}\t{status}\t{rec_date}\t{title}\t{phase}")
            else:
                print(f"{gid}\t{status}\t{rec_date}\t{title}")
        return

    # Count by status (summary format)
    counts = {"new": 0, "ingested": 0, "skipped": 0}
    for record in materialized.values():
        status = record.get("status", "new")
        if status in counts:
            counts[status] += 1
        else:
            counts[status] = counts.get(status, 0) + 1

    print(f"new={counts['new']} ingested={counts['ingested']} skipped={counts['skipped']}")


def load_raw_rows(cache_path: Path):
    """Return all non-header cache rows as a list (preserves duplicates per granola_id)."""
    rows = []
    with open(cache_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "_schema" in record:
                continue
            rows.append(record)
    return rows


def meetings_index(meetings_path: Path):
    """Return a set of granola_id values present in meetings.jsonl."""
    ids = set()
    if not meetings_path.is_file():
        return ids
    with open(meetings_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "_schema" in record:
                continue
            gid = record.get("granola_id")
            if gid:
                ids.add(gid)
    return ids


def load_meetings(meetings_path: Path):
    """Return a list of meeting rows from meetings.jsonl (excluding schema header)."""
    meetings = []
    if not meetings_path.is_file():
        return meetings
    with open(meetings_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "_schema" in record:
                continue
            meetings.append(record)
    return meetings


def in_window(date_str: str, date_filter: str | None, since_filter: str | None) -> bool:
    if date_filter:
        return date_str == date_filter
    if since_filter:
        return (date_str or "") >= since_filter
    return True


def audit(
    root: Path,
    materialized: dict,
    date_filter: str | None = None,
    since_filter: str | None = None,
    detail: bool = False,
) -> None:
    """Cross-reference cache against meetings.jsonl; report and exit 1 if issues.

    Window semantics:
      - placeholder_transcripts: filtered by the raw row's `date`.
      - stub_rows: always reported (stubs have no date — window-independent).
      - missing_markers: filtered by the meeting row's `date` in meetings.jsonl.
    """
    cache_path = root / "operations" / "granola-cache.jsonl"
    meetings_path = root / "operations" / "meetings.jsonl"

    all_rows = load_raw_rows(cache_path)
    meetings = load_meetings(meetings_path)

    # Track the most recent raw row per granola_id (what audits operate on)
    seen_raw_by_id = {}
    for row in all_rows:
        phase = row.get("_phase", "raw")  # pre-v1.2 rows default to raw
        gid = row.get("granola_id")
        if not gid:
            continue
        if phase == "raw":
            seen_raw_by_id[gid] = row

    placeholder_rows = []
    stub_rows = []
    for gid, row in seen_raw_by_id.items():
        date = row.get("date", "") or ""
        # Placeholder check respects the window
        t = row.get("transcript")
        if isinstance(t, str) and in_window(date, date_filter, since_filter):
            if PLACEHOLDER_RE.match(t) or len(t) < MIN_REAL_TRANSCRIPT_LEN:
                placeholder_rows.append((gid, date, row.get("title", ""), len(t)))
        # Stub check is window-independent (no date to filter by)
        if not row.get("date") or not row.get("time"):
            stub_rows.append((gid, row.get("title", "")))

    # Missing cache markers: iterate meetings.jsonl, filter by its own date,
    # and check whether the materialized cache state is ingested/skipped.
    missing_markers = []
    for m in meetings:
        gid = m.get("granola_id")
        if not gid:
            continue
        date = m.get("date", "") or ""
        if not in_window(date, date_filter, since_filter):
            continue
        rec = materialized.get(gid)
        status = (rec or {}).get("status")
        if status not in ("ingested", "skipped"):
            missing_markers.append((gid, date, m.get("title", "") or ""))

    # Report
    window_desc = date_filter or (f"since {since_filter}" if since_filter else "all-time")
    print(f"granola-cache audit (window: {window_desc})")
    print(f"  placeholder_transcripts: {len(placeholder_rows)}")
    print(f"  stub_rows_missing_date_or_time: {len(stub_rows)}  (window-independent)")
    print(f"  in_meetings_jsonl_without_ingested_marker: {len(missing_markers)}")

    if detail:
        if placeholder_rows:
            print("\n  placeholder_transcripts:")
            for gid, date, title, tlen in sorted(placeholder_rows, key=lambda r: r[1]):
                print(f"    {date}\t{gid}\t(len={tlen})\t{title}")
        if stub_rows:
            print("\n  stub_rows:")
            for gid, title in stub_rows:
                print(f"    {gid}\t{title}")
        if missing_markers:
            print("\n  missing_ingested_markers:")
            for gid, date, title in sorted(missing_markers, key=lambda r: r[1]):
                print(f"    {date}\t{gid}\t{title}")

    issues = len(placeholder_rows) + len(stub_rows) + len(missing_markers)
    sys.exit(1 if issues > 0 else 0)


if __name__ == "__main__":
    main()
