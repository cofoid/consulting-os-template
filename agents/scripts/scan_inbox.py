#!/usr/bin/env python3
"""List files in inbox/ waiting for routing.

Scans the inbox/ directory, excludes README.md, processed/, .DS_Store,
and .gitkeep, and outputs a Markdown table of pending files.

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/scan_inbox.py

Exit codes: 0 always (trivial script)
"""
import os
import sys
from datetime import datetime
from pathlib import Path


EXCLUDE = {"README.md", ".DS_Store", ".gitkeep", "processed"}


def find_repo_root():
    """Walk up from script location looking for CLAUDE.md."""
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def format_size(size_bytes):
    """Format file size in human-readable form."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.1f} MB"


def format_date(timestamp):
    """Format modification timestamp as 'Mon DD' (e.g. Apr 1)."""
    dt = datetime.fromtimestamp(timestamp)
    return dt.strftime("%b %-d")


def main():
    root = find_repo_root()
    if not root:
        print("Error: could not find repo root (no CLAUDE.md found).",
              file=sys.stderr)
        sys.exit(0)

    inbox_path = root / "inbox"
    if not inbox_path.is_dir():
        # No inbox directory -- nothing to report
        sys.exit(0)

    # Collect files, excluding known non-content entries
    files = []
    try:
        for entry in inbox_path.iterdir():
            if entry.name in EXCLUDE:
                continue
            if entry.is_file():
                stat = entry.stat()
                files.append({
                    "name": entry.name,
                    "size": stat.st_size,
                    "modified": stat.st_mtime,
                })
    except Exception as e:
        print(f"Error: could not read inbox/ — {e}", file=sys.stderr)
        sys.exit(0)

    if not files:
        # Empty inbox -- output nothing
        sys.exit(0)

    # Sort by modification date descending (newest first)
    files.sort(key=lambda f: f["modified"], reverse=True)

    # Format output
    count = len(files)
    lines = []
    lines.append("## File Inbox")
    lines.append("")
    lines.append(f"{count} file{'s' if count != 1 else ''} waiting for routing:")
    lines.append("")
    lines.append("| # | File | Size | Modified |")
    lines.append("|---|------|------|----------|")

    for i, f in enumerate(files, 1):
        lines.append(
            f"| {i} | {f['name']} | {format_size(f['size'])} | "
            f"{format_date(f['modified'])} |"
        )

    lines.append("")
    lines.append("Run `/process-inbox` to classify and route.")

    print("\n".join(lines))
    sys.exit(0)


if __name__ == "__main__":
    main()
