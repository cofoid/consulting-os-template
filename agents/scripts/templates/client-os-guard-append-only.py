#!/usr/bin/env python3
"""PreToolUse hook: block direct Edit/Write on append-only JSONL data files.

Forked from the main consulting-os repo's .claude/hooks/guard-append-only.py
for the {client}-os fork. The fork has a flatter layout — only `client/`
(singular) holds
contacts.jsonl and outbox.jsonl. There is no network/, operations/, or
clients/{id}/ tree on this side.

This hook makes `append_jsonl.py` the only path for adding rows to the
protected files. Direct Edit/Write on the protected paths is denied.

Input (stdin JSON):
  {
    "tool_name": "Edit" | "Write" | "NotebookEdit" | ...,
    "tool_input": {"file_path": "...", ...},
    "tool_use_id": "toolu_..."
  }

Output (stdout JSON on exit 0):
  Allow:  no output (agent proceeds)
  Deny:   {"hookSpecificOutput": {"permissionDecision": "deny",
                                   "permissionDecisionReason": "..."}}

Schema-header edits (line 1 of each JSONL) are the one legitimate Edit use
case and must be done via Bash with an inline python one-liner instead.
"""
import json
import sys
from pathlib import Path


# Hook lives at <repo>/.claude/hooks/guard-append-only.py — parents[2] = repo
REPO_ROOT = Path(__file__).resolve().parents[2]

# Protected files in the {client}-os fork. Key: path relative to repo root.
PROTECTED = {
    "client/contacts.jsonl": (
        "agents/scripts/append_jsonl.py client/contacts.jsonl "
        "(append-only contact log; updates re-append with same id + new fields)"
    ),
    "client/outbox.jsonl": (
        "agents/scripts/append_jsonl.py client/outbox.jsonl "
        "(append-only client-to-OS event bridge)"
    ),
}

BLOCKED_TOOLS = {"Edit", "Write", "NotebookEdit"}


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)

    tool = payload.get("tool_name", "")
    if tool not in BLOCKED_TOOLS:
        sys.exit(0)

    file_path = (payload.get("tool_input", {}) or {}).get("file_path", "")
    if not file_path:
        sys.exit(0)

    try:
        abs_path = Path(file_path).resolve()
        rel_path = abs_path.relative_to(REPO_ROOT).as_posix()
    except (ValueError, OSError):
        sys.exit(0)

    if rel_path not in PROTECTED:
        sys.exit(0)

    helper = PROTECTED[rel_path]
    reason = (
        f"BLOCKED: Direct {tool} on {rel_path} bypasses schema validation "
        f"and append-only semantics. Use: {helper}. "
        f"If you genuinely need to edit the schema header (line 1), do it "
        f"via Bash with an inline python one-liner."
    )

    response = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }
    json.dump(response, sys.stdout)
    sys.exit(0)


if __name__ == "__main__":
    main()
