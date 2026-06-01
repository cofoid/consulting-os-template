#!/usr/bin/env python3
"""Auto-dismiss stale pending triage items.

Rule: a pending email item where {user} hasn't replied in N days (default 14)
is dismissed automatically. The rationale: if {user} was going to act, he
would have. Newsletters, marketing, and forgotten-but-low-value items get
swept; items {user} cares about have outbound activity on their thread and
are preserved.

Cross-references operations/triage-queue.jsonl against
operations/sent-messages.jsonl ({user}'s outbound). For each pending item:
  1. Resolve its thread_id from operations/received-messages.jsonl
  2. Check if any sent message exists on that thread_id with date > item.created_at
  3. If no reply within the window → append a supersede row with status=dismissed
     and note explaining the auto-sweep

Idempotent: items already dismissed are skipped. Safe to re-run.

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/sweep_stale_triage.py
    agents/scripts/.venv/bin/python3 agents/scripts/sweep_stale_triage.py --days 21
    agents/scripts/.venv/bin/python3 agents/scripts/sweep_stale_triage.py --dry-run
"""
import argparse
import json
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path


def find_repo_root():
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def load_jsonl(path):
    if not path.is_file():
        return []
    rows = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("_schema") or rec.get("_cache"):
                continue
            rows.append(rec)
    return rows


def materialize(rows, key):
    out = {}
    for row in rows:
        k = row.get(key)
        if k:
            out[k] = row
    return out


def parse_dt(s):
    if not s:
        return None
    try:
        if s.endswith("Z"):
            return datetime.fromisoformat(s[:-1]).replace(tzinfo=timezone.utc)
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=14, help="Stale threshold in days (default 14)")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    root = find_repo_root()
    if root is None:
        print("fatal: no repo root", file=sys.stderr)
        sys.exit(1)

    queue_rows = load_jsonl(root / "operations" / "triage-queue.jsonl")
    queue_state = materialize(queue_rows, key="item_id")

    received = load_jsonl(root / "operations" / "received-messages.jsonl")
    msg_to_thread = {m["message_id"]: m.get("thread_id") for m in received if m.get("message_id")}

    # Build thread → latest sent date map
    sent = load_jsonl(root / "operations" / "sent-messages.jsonl")
    thread_to_sent = {}
    for s in sent:
        tid = s.get("thread_id")
        d = parse_dt(s.get("date"))
        if not tid or not d:
            continue
        prev = thread_to_sent.get(tid)
        if prev is None or d > prev:
            thread_to_sent[tid] = d

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=args.days)

    to_dismiss = []
    skipped_recent = skipped_replied = skipped_non_pending = skipped_no_thread = 0

    for item_id, item in queue_state.items():
        if item.get("status") != "pending":
            skipped_non_pending += 1
            continue
        if item.get("source") != "email":
            continue
        created = parse_dt(item.get("created_at"))
        if not created or created >= cutoff:
            skipped_recent += 1
            continue
        msg_id = item.get("source_ref")
        if not msg_id:
            skipped_no_thread += 1
            continue
        thread_id = msg_to_thread.get(msg_id)
        if not thread_id:
            skipped_no_thread += 1
            continue
        sent_after = thread_to_sent.get(thread_id)
        if sent_after and sent_after > created:
            skipped_replied += 1
            continue
        to_dismiss.append(item)

    print(
        f"Sweep summary (threshold: {args.days} days, cutoff: {cutoff.date().isoformat()})",
        file=sys.stderr,
    )
    print(f"  Total pending email items: {sum(1 for i in queue_state.values() if i.get('status') == 'pending' and i.get('source') == 'email')}", file=sys.stderr)
    print(f"  Skipped (within {args.days}-day window): {skipped_recent}", file=sys.stderr)
    print(f"  Skipped ({user} replied after item created): {skipped_replied}", file=sys.stderr)
    print(f"  Skipped (no resolvable thread): {skipped_no_thread}", file=sys.stderr)
    print(f"  TO DISMISS: {len(to_dismiss)}", file=sys.stderr)

    if args.dry_run:
        print("(dry-run — no writes)", file=sys.stderr)
        if to_dismiss:
            print("\nSample (first 10):", file=sys.stderr)
            for item in to_dismiss[:10]:
                print(f"  {item['item_id']}: {item.get('title', '')[:80]}", file=sys.stderr)
        return

    if not to_dismiss:
        return

    now_iso = now.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    helper = root / "agents" / "scripts" / "append_jsonl.py"
    venv_python = root / "agents" / "scripts" / ".venv" / "bin" / "python3"
    python = venv_python if venv_python.exists() else Path(sys.executable)

    rows = []
    for item in to_dismiss:
        row = dict(item)
        row["status"] = "dismissed"
        row["resolved_at"] = now_iso
        existing_notes = item.get("notes") or ""
        sweep_note = f"Auto-dismissed by sweep_stale_triage on {now.date().isoformat()} ({args.days}-day no-reply window)"
        row["notes"] = f"{existing_notes} | {sweep_note}" if existing_notes else sweep_note
        rows.append(row)

    ndjson = "\n".join(json.dumps(r) for r in rows) + "\n"
    result = subprocess.run(
        [str(python), str(helper), "operations/triage-queue.jsonl"],
        input=ndjson, text=True, capture_output=True, cwd=str(root),
    )
    print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
