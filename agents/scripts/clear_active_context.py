#!/usr/bin/env python3
"""Remove .claude/active-context.md if present. Idempotent.

Intended as a SessionStart hook target so every new Claude Code session
begins in neutral/dispatcher mode, not in a stale bundle context.
"""
import sys
from pathlib import Path


def find_root(start: Path) -> Path | None:
    d = start.resolve()
    for _ in range(10):
        if (d / "CLAUDE.md").is_file() and (d / "clients" / "registry.jsonl").is_file():
            return d
        d = d.parent
    return None


def main() -> int:
    root = find_root(Path(__file__).parent)
    if root is None:
        # Nothing to do if we're not inside consulting-os
        return 0
    target = root / ".claude" / "active-context.md"
    if target.exists():
        target.unlink()
    return 0


if __name__ == "__main__":
    sys.exit(main())
