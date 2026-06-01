#!/usr/bin/env python3
"""PreToolUse hook: block direct Edit/Write on append-only JSONL data files.

Makes `agents/scripts/append_jsonl.py` the only path for adding rows to the
protected append-only logs. Direct Edit/Write on a protected path is denied so
that schema validation and append-only semantics can't be bypassed by accident.

Stdlib-only, so it runs under system python3 even before the venv is built.

Input (stdin JSON):
  {"tool_name": "Edit"|"Write"|"NotebookEdit", "tool_input": {"file_path": "..."}}

Output (stdout JSON, exit 0):
  Allow:  no output (agent proceeds)
  Deny:   {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                   "permissionDecision": "deny",
                                   "permissionDecisionReason": "..."}}

Editing a schema header (line 1 of a JSONL) is the one legitimate Edit case;
do it via Bash with an inline python one-liner rather than the Edit tool.
"""
import json
import sys
from pathlib import Path

# Hook lives at <repo>/.claude/hooks/guard-append-only.py — parents[2] = repo root.
REPO_ROOT = Path(__file__).resolve().parents[2]

# Protected append-only data logs. Key: path relative to repo root.
# (Sync caches and per-client outbox/registry rows are written by their own
# scripts and are intentionally NOT listed here.)
PROTECTED = {
    "memory/decisions.jsonl",
    "memory/failures.jsonl",
    "memory/experiences.jsonl",
    "memory/learning-candidates.jsonl",
    "network/contacts.jsonl",
    "network/interactions.jsonl",
    "network/follow-ups.jsonl",
    "operations/meetings.jsonl",
    "operations/metrics.jsonl",
    "operations/mileage/trips.jsonl",
    "clients/registry.jsonl",
    "library/ideas.jsonl",
    "knowledge/bookmarks.jsonl",
}

BLOCKED_TOOLS = {"Edit", "Write", "NotebookEdit"}


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)

    if payload.get("tool_name", "") not in BLOCKED_TOOLS:
        sys.exit(0)

    file_path = (payload.get("tool_input", {}) or {}).get("file_path", "")
    if not file_path:
        sys.exit(0)

    try:
        rel_path = Path(file_path).resolve().relative_to(REPO_ROOT).as_posix()
    except (ValueError, OSError):
        sys.exit(0)

    if rel_path not in PROTECTED:
        sys.exit(0)

    reason = (
        f"BLOCKED: Direct {payload['tool_name']} on {rel_path} bypasses schema "
        f"validation and append-only semantics. Append rows via: "
        f"agents/scripts/.venv/bin/python3 agents/scripts/append_jsonl.py {rel_path}. "
        f"To edit the schema header (line 1) only, use Bash with an inline python one-liner."
    )
    json.dump({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }, sys.stdout)
    sys.exit(0)


if __name__ == "__main__":
    main()
