#!/usr/bin/env python3
"""Scan outbox.jsonl files across active client directories and output unprocessed events.

Reads clients/registry.jsonl to find active clients with directories,
then checks each client's outbox.jsonl for unprocessed events. Materializes
by ID (last entry wins) and filters to entries where processed is false.

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/process_outboxes.py

Exit codes: 0 = success, 1 = partial (some clients failed), 2 = fatal
"""
import json
import sys
from pathlib import Path


def find_repo_root():
    """Walk up from script location looking for CLAUDE.md."""
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def load_jsonl(path):
    """Read a JSONL file, yielding each parsed line. Skips schema/cache headers."""
    if not path.is_file():
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if obj.get("_schema") or obj.get("_cache"):
                continue
            yield obj


def materialize_by_id(rows):
    """Materialize JSONL rows by 'id' -- last entry wins (event-sourcing)."""
    state = {}
    for row in rows:
        rid = row.get("id")
        if rid:
            state[rid] = row
    return state


def main():
    root = find_repo_root()
    if not root:
        print("Error: could not find repo root (no CLAUDE.md found).",
              file=sys.stderr)
        sys.exit(2)

    # Load registry
    registry_path = root / "clients" / "registry.jsonl"
    if not registry_path.is_file():
        print("Error: clients/registry.jsonl not found.", file=sys.stderr)
        sys.exit(2)

    # Collect active clients with directories
    clients = []
    for obj in load_jsonl(registry_path):
        status = (obj.get("status") or "").lower()
        directory = obj.get("directory")
        if status == "active" and directory:
            clients.append({
                "id": obj.get("id", "unknown"),
                "name": obj.get("name", obj.get("id", "unknown")),
                "directory": directory.rstrip("/"),
            })

    if not clients:
        # No active clients with directories -- nothing to do
        sys.exit(0)

    # Scan outboxes
    warnings = []
    all_events = []  # list of (client_name, event_dict)

    for client in clients:
        outbox_path = root / "clients" / client["directory"] / "outbox.jsonl"
        if not outbox_path.is_file():
            continue

        try:
            rows = list(load_jsonl(outbox_path))
        except Exception as e:
            warnings.append(f"{client['name']}: failed to read outbox — {e}")
            continue

        if not rows:
            continue

        materialized = materialize_by_id(rows)
        unprocessed = {
            eid: ev for eid, ev in materialized.items()
            if not ev.get("processed", False)
        }

        for eid, ev in unprocessed.items():
            all_events.append((client["name"], ev))

    # If no unprocessed events, output nothing
    if not all_events:
        # Warnings only -- still exit 0 if just empty
        for w in warnings:
            print(f"Warning: {w}", file=sys.stderr)
        sys.exit(1 if warnings else 0)

    # Sort by client name, then event ID for stable output
    all_events.sort(key=lambda x: (x[0], x[1].get("id", "")))

    # Count clients with events
    client_names = sorted(set(name for name, _ in all_events))

    # Format output
    lines = []
    lines.append("## Client Outbox")
    lines.append("")
    lines.append("| # | Client | Event ID | Type | Summary |")
    lines.append("|---|--------|----------|------|---------|")

    for i, (client_name, ev) in enumerate(all_events, 1):
        eid = ev.get("id", "?")
        event_type = ev.get("event_type", "?")
        payload = ev.get("payload", {})

        # Build summary from payload based on event type
        if event_type == "follow_up_triggered":
            action = payload.get("action", "")
            due = payload.get("due_date", "")
            summary = f"{action} by {due}" if due else action
        elif event_type == "task_completed":
            summary = payload.get("task_summary", "")
        elif event_type == "knowledge_captured":
            summary = payload.get("topic", "")
        else:
            summary = str(payload)[:80]

        # Truncate long summaries
        if len(summary) > 80:
            summary = summary[:77] + "..."

        lines.append(f"| {i} | {client_name} | {eid} | {event_type} | {summary} |")

    lines.append("")
    event_count = len(all_events)
    client_count = len(client_names)
    lines.append(
        f"{event_count} event{'s' if event_count != 1 else ''} across "
        f"{client_count} client{'s' if client_count != 1 else ''}. "
        f"Agent will route follow_up_triggered events automatically."
    )

    print("\n".join(lines))

    # Warnings to stderr
    for w in warnings:
        print(f"Warning: {w}", file=sys.stderr)

    sys.exit(1 if warnings else 0)


if __name__ == "__main__":
    main()
