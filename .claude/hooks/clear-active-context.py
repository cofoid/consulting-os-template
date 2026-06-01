#!/usr/bin/env python3
"""SessionStart hook: clear the active-bundle context marker.

`.claude/active-context.md` records which client bundle is focused (written by
the /client skill, read by context-aware skills at step 0). It is session-scoped:
a new session should start in neutral mode, so this hook deletes it on start.

Stdlib-only; safe to run under system python3. No-ops if the marker is absent.
"""
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MARKER = REPO_ROOT / ".claude" / "active-context.md"

try:
    MARKER.unlink(missing_ok=True)
except OSError:
    pass
sys.exit(0)
