#!/usr/bin/env python3
"""Discover, deduplicate, and surface pending EA triage queue items.

Reads operations/triage-queue.jsonl plus three source caches
(received-messages, follow-ups, granola-cache) to produce a JSON manifest of
items requiring {user}'s P1/P2/P3 priority assignment in the daily-review drip.

Three phases:
  1. Load     — materialize existing queue by item_id (latest row per key)
  2. Discover — find new items from each source cache within the lookback window
  3. Reconcile — skip already-pending, re-open resolved email threads with new
                 inbound activity, append truly new items

Re-open logic (email only): a resolved item re-opens when received-messages.jsonl
contains a message on the same thread_id with received date > resolved_at.

Output (stdout): JSON manifest
  {
    "meta": {"new": N, "reopened": N, "pending": N, "in_progress": N,
             "total": N, "session_date": "YYYY-MM-DD", "dry_run": bool},
    "items": [
      {"item_id": "email:...", "source": "email", "title": "...",
       "status": "pending", "created_at": "...", "source_ref": "...",
       "reopened_by_message_id": null, "freetext": null}
    ]
  }

Items are sorted: assigned priorities (p1→p2→p3) first, then pending;
within each group, email → followup → granola by source.

Usage:
  agents/scripts/.venv/bin/python3 agents/scripts/triage_preflight.py
  agents/scripts/.venv/bin/python3 agents/scripts/triage_preflight.py --days 3
  agents/scripts/.venv/bin/python3 agents/scripts/triage_preflight.py --dry-run

Exit codes: 0 success; 1 queue file missing or unreadable.
"""

import argparse
import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

# Patterns matched against sender email (lowercase). Matching threads are excluded.
SYSTEM_SENDER_PATTERNS = [
    r"noreply@",
    r"no-reply@",
    r"donotreply@",
    r"do-not-reply@",
    r"notifications?@",
    r"alerts?@",
    r"auto-reply@",
    r"automated@",
    r"invitations?@",
    r"calendar-notification",
    r"@usps\.com$",
    r"@ups\.com$",
    r"@fedex\.com$",
    r"mailer-daemon",
    r"postmaster@",
]

EXCLUSIONS_FILENAME = "triage-exclusions.yaml"

ACTIVE_FU_STATUSES = {"pending", "active"}
PENDING_QUEUE_STATUSES = {"pending", "p1", "p2", "p3"}
TERMINAL_QUEUE_STATUSES = {"dismissed", "resolved"}


def find_repo_root():
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def load_jsonl(path):
    """Yield parsed records from a JSONL file, skipping headers and blank lines."""
    if not path.is_file():
        return
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "_schema" in rec or "_cache" in rec:
                continue
            yield rec


def materialize(records, key):
    """Return dict keyed by record[key], last write wins."""
    latest = {}
    for r in records:
        k = r.get(key)
        if k:
            latest[k] = r
    return latest


def is_system_sender(email):
    e = (email or "").lower()
    return any(re.search(p, e) for p in SYSTEM_SENDER_PATTERNS)


def load_exclusions(path):
    """Load triage-exclusions.yaml. Returns (skip_labels: set, sender_patterns: list).

    Silent fallback: missing file or parse error returns empty exclusions and
    logs a warning to stderr — preserves prior behavior so the script never
    fails closed on a missing config.
    """
    skip_labels = set()
    sender_patterns = []
    if not path.is_file():
        return skip_labels, sender_patterns
    try:
        with path.open() as f:
            cfg = yaml.safe_load(f) or {}
    except (yaml.YAMLError, OSError) as e:
        print(f"warn: could not load {path.name}: {e}", file=sys.stderr)
        return skip_labels, sender_patterns

    gmail_cfg = cfg.get("gmail_labels") or {}
    if gmail_cfg.get("enabled", True):
        skip_labels.update(gmail_cfg.get("skip") or [])

    for cat_key, cat in (cfg.get("categories") or {}).items():
        if not (cat or {}).get("enabled", True):
            continue
        sender_patterns.extend(cat.get("patterns") or [])

    return skip_labels, sender_patterns


def has_excluded_label(msg, skip_labels):
    if not skip_labels:
        return False
    return any(lbl in skip_labels for lbl in (msg.get("labels") or []))


def matches_excluded_sender(email, compiled_patterns):
    if not compiled_patterns:
        return False
    e = (email or "").lower()
    return any(p.search(e) for p in compiled_patterns)


def parse_dt(s):
    """Parse ISO 8601 string to timezone-aware datetime, or return None."""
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


_EPOCH = datetime.min.replace(tzinfo=timezone.utc)


def append_queue_row(repo_root, record, dry_run):
    """Append one record to triage-queue.jsonl via append_jsonl.py. Returns True on success."""
    if dry_run:
        return True
    venv_python = repo_root / "agents/scripts/.venv/bin/python3"
    python = venv_python if venv_python.exists() else Path(sys.executable)
    result = subprocess.run(
        [
            str(python),
            str(repo_root / "agents/scripts/append_jsonl.py"),
            "operations/triage-queue.jsonl",
            "--json", json.dumps(record),
        ],
        capture_output=True,
        text=True,
        cwd=repo_root,
    )
    if result.returncode != 0:
        print(
            f"warn: append_jsonl rejected {record.get('item_id')}: {result.stderr.strip()}",
            file=sys.stderr,
        )
        return False
    return True


def main():
    p = argparse.ArgumentParser(description="Discover and surface pending EA triage queue items.")
    p.add_argument("--days", type=int, default=7, help="Lookback window for email items (default 7)")
    p.add_argument("--dry-run", action="store_true", help="Discover and report without writing to triage-queue.jsonl")
    args = p.parse_args()

    root = find_repo_root()
    if not root:
        print(json.dumps({"error": "repo root not found"}), file=sys.stderr)
        sys.exit(1)

    queue_path = root / "operations/triage-queue.jsonl"
    received_path = root / "operations/received-messages.jsonl"
    followups_path = root / "network/follow-ups.jsonl"
    granola_path = root / "operations/granola-cache.jsonl"
    exclusions_path = root / "operations" / EXCLUSIONS_FILENAME

    skip_labels, custom_sender_patterns = load_exclusions(exclusions_path)
    compiled_custom_patterns = [re.compile(p) for p in custom_sender_patterns]

    if not queue_path.is_file():
        print(
            json.dumps({"error": "triage-queue.jsonl not found; create it with schema header first"}),
            file=sys.stderr,
        )
        sys.exit(1)

    # ── Phase 1: Load existing queue ──────────────────────────────────────────
    queue_latest = materialize(load_jsonl(queue_path), "item_id")
    pending_ids = {k for k, v in queue_latest.items() if v.get("status") in PENDING_QUEUE_STATUSES}
    resolved_map = {k: v for k, v in queue_latest.items() if v.get("status") in TERMINAL_QUEUE_STATUSES}

    # ── Phase 2: Discover items from source caches ────────────────────────────
    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    today_str = date.today().isoformat()
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # --- Email: group received-messages by thread_id, keep latest per thread --
    # Cache may contain archived messages (no INBOX label) — those exist so
    # reconcile_followups.py can match archive-as-closure signals. They must
    # NOT enter the triage queue. INBOX-label filter below handles this.
    thread_latest = {}
    received_by_thread = {}  # built in parallel for re-open detection
    excluded_label_count = 0
    excluded_sender_count = 0
    excluded_archived_count = 0

    for msg in load_jsonl(received_path):
        msg_dt = parse_dt(msg.get("date"))
        tid = msg.get("thread_id")
        if not tid:
            continue

        # Accumulate all messages per thread for re-open detection
        # (includes archived messages — they remain valid reconciliation signals)
        received_by_thread.setdefault(tid, []).append(msg)

        # Email discovery: only within lookback window and non-system senders
        if msg_dt and msg_dt < cutoff:
            continue
        from_info = msg.get("from") or {}
        from_email = ((from_info.get("email") if isinstance(from_info, dict) else "") or "").lower()
        if is_system_sender(from_email):
            continue
        if has_excluded_label(msg, skip_labels):
            excluded_label_count += 1
            continue
        if matches_excluded_sender(from_email, compiled_custom_patterns):
            excluded_sender_count += 1
            continue
        # Archived messages: in cache for reconciliation, not for triage.
        # A message without INBOX label is either archived or labeled-only.
        if "INBOX" not in (msg.get("labels") or []):
            excluded_archived_count += 1
            continue

        existing = thread_latest.get(tid)
        existing_dt = parse_dt(existing.get("date")) if existing else None
        if existing is None or (msg_dt or _EPOCH) > (existing_dt or _EPOCH):
            thread_latest[tid] = msg

    email_items = []
    for tid, msg in thread_latest.items():
        from_info = msg.get("from") or {}
        from_name = (from_info.get("name") if isinstance(from_info, dict) else "") or ""
        subject = msg.get("subject") or "(no subject)"
        title = f"{from_name} — {subject}" if from_name else subject
        email_items.append({
            "item_id": f"email:{tid}",
            "source": "email",
            "title": title[:160],
            "source_ref": tid,
        })

    # --- Follow-ups: due or overdue, active status ---------------------------
    fu_latest = materialize(load_jsonl(followups_path), "id")
    fu_items = []
    for fu_id, fu in fu_latest.items():
        if fu.get("status") not in ACTIVE_FU_STATUSES:
            continue
        due = fu.get("due_date")
        if due and due > today_str:
            continue
        desc = fu.get("description") or fu_id
        fu_items.append({
            "item_id": f"fu:{fu_id}",
            "source": "followup",
            "title": desc[:160],
            "source_ref": fu_id,
        })

    # --- Granola: unprocessed new meetings (raw phase, status=new) -----------
    granola_latest = materialize(load_jsonl(granola_path), "granola_id")
    granola_items = []
    for gid, row in granola_latest.items():
        if row.get("status") != "new":
            continue
        if row.get("_phase") != "raw":
            continue
        title = row.get("title") or gid
        granola_items.append({
            "item_id": f"granola:{gid}",
            "source": "granola",
            "title": title[:160],
            "source_ref": gid,
        })

    # Sort order: email (highest signal), followup (time-sensitive), granola
    discovered = email_items + fu_items + granola_items

    # ── Phase 3: Reconcile ────────────────────────────────────────────────────
    new_count = 0
    reopened_count = 0
    dry_run_additions = {}  # item_id → row, used to build manifest in dry-run

    for item in discovered:
        iid = item["item_id"]

        if iid in pending_ids:
            continue  # already queued

        if iid in resolved_map:
            # Re-open check: email threads only
            if item["source"] != "email":
                continue
            resolved_at = parse_dt(resolved_map[iid].get("resolved_at"))
            if not resolved_at:
                continue
            thread_id = item["source_ref"]
            newer = [
                m for m in received_by_thread.get(thread_id, [])
                if (parse_dt(m.get("date")) or _EPOCH) > resolved_at
            ]
            if not newer:
                continue
            trigger = max(newer, key=lambda m: parse_dt(m.get("date")) or _EPOCH)
            row = {
                "item_id": iid,
                "status": "pending",
                "source": item["source"],
                "title": item["title"],
                "created_at": now_iso,
                "session_date": today_str,
                "source_ref": item.get("source_ref"),
                "reopened_by_message_id": trigger.get("message_id"),
            }
            if append_queue_row(root, row, args.dry_run):
                reopened_count += 1
                if args.dry_run:
                    dry_run_additions[iid] = row
        else:
            # New item
            row = {
                "item_id": iid,
                "status": "pending",
                "source": item["source"],
                "title": item["title"],
                "created_at": now_iso,
                "session_date": today_str,
                "source_ref": item.get("source_ref"),
            }
            if append_queue_row(root, row, args.dry_run):
                new_count += 1
                if args.dry_run:
                    dry_run_additions[iid] = row

    # ── Build manifest ────────────────────────────────────────────────────────
    # Re-read queue to pick up rows just written (or simulate for dry-run)
    if args.dry_run:
        queue_fresh = dict(queue_latest)
        queue_fresh.update(dry_run_additions)
    else:
        queue_fresh = materialize(load_jsonl(queue_path), "item_id")

    pending_items = [v for v in queue_fresh.values() if v.get("status") in PENDING_QUEUE_STATUSES]

    source_order = {"email": 0, "followup": 1, "granola": 2}
    status_order = {"p1": 0, "p2": 1, "p3": 2, "pending": 3}
    pending_items.sort(key=lambda x: (
        status_order.get(x.get("status"), 9),
        source_order.get(x.get("source"), 9),
        x.get("created_at") or "",
    ))

    manifest_items = [
        {
            "item_id": v.get("item_id"),
            "source": v.get("source"),
            "title": v.get("title"),
            "status": v.get("status"),
            "created_at": v.get("created_at"),
            "source_ref": v.get("source_ref"),
            "reopened_by_message_id": v.get("reopened_by_message_id"),
            "freetext": v.get("freetext"),
        }
        for v in pending_items
    ]

    manifest = {
        "meta": {
            "new": new_count,
            "reopened": reopened_count,
            "pending": sum(1 for x in pending_items if x.get("status") == "pending"),
            "in_progress": sum(1 for x in pending_items if x.get("status") in {"p1", "p2", "p3"}),
            "total": len(pending_items),
            "session_date": today_str,
            "dry_run": args.dry_run,
            "excluded_by_label": excluded_label_count,
            "excluded_by_sender_pattern": excluded_sender_count,
            "excluded_archived": excluded_archived_count,
        },
        "items": manifest_items,
    }

    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
