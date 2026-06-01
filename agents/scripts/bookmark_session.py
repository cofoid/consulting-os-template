#!/usr/bin/env python3
"""
bookmark_session.py — Identify the current Claude Code session UUID and ai-title.
Outputs JSON: {"uuid": "...", "ai_title": "..."}

The "current" session is the most recently modified JSONL in the project directory.
Project directory is derived dynamically from git rev-parse --show-toplevel.
"""

import glob
import json
import os
import subprocess
import sys


def get_project_dir():
    """Derive the Claude Code project directory for the current git repo."""
    try:
        toplevel = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        slug = toplevel.replace("/", "-")
        return os.path.join(os.path.expanduser("~"), ".claude", "projects", slug)
    except subprocess.CalledProcessError:
        return None


def main():
    project_dir = get_project_dir()
    if not project_dir:
        print(json.dumps({"error": "Not in a git repo; cannot resolve project dir", "uuid": None, "ai_title": None}))
        sys.exit(1)

    pattern = os.path.join(project_dir, "*.jsonl")
    files = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)

    if not files:
        print(json.dumps({"error": f"No conversation files found in {project_dir}", "uuid": None, "ai_title": None}))
        sys.exit(1)

    current_file = files[0]
    uuid = os.path.basename(current_file).replace(".jsonl", "")
    ai_title = None

    with open(current_file) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                if rec.get("type") == "ai-title":
                    ai_title = rec.get("aiTitle", "")
                    break
            except json.JSONDecodeError:
                continue

    print(json.dumps({"uuid": uuid, "ai_title": ai_title}))


if __name__ == "__main__":
    main()
