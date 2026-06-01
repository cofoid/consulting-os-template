#!/usr/bin/env python3
"""Archive a meeting-ingestion staging directory by renaming it to a hidden dot-prefixed path.

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/archive_staging_dir.py \
        operations/meeting-extractions-YYYY-MM-DD

The directory is renamed to operations/.meeting-extractions-YYYY-MM-DD (leading dot = hidden).
The archived directory is excluded from git via .gitignore (operations/.meeting-extractions-*/).

Exit codes:
    0 — success
    1 — path validation failed or rename error
"""
import argparse
import os
import re
import sys


STAGING_PATTERN = re.compile(r'^operations/meeting-extractions-\d{4}-\d{2}-\d{2}/?$')


def main():
    parser = argparse.ArgumentParser(
        description="Archive a meeting-ingestion staging directory."
    )
    parser.add_argument(
        "staging_dir",
        help="Path to staging directory, e.g. operations/meeting-extractions-2026-05-06",
    )
    args = parser.parse_args()

    # Normalise: strip trailing slash for pattern check
    path = args.staging_dir.rstrip("/")

    if not STAGING_PATTERN.match(path):
        print(
            f"ERROR: path '{path}' does not match expected pattern "
            "'operations/meeting-extractions-YYYY-MM-DD'. Refusing to proceed.",
            file=sys.stderr,
        )
        sys.exit(1)

    if not os.path.isdir(path):
        print(
            f"ERROR: '{path}' does not exist or is not a directory.",
            file=sys.stderr,
        )
        sys.exit(1)

    # Derive the archive path: operations/.meeting-extractions-YYYY-MM-DD
    parent = os.path.dirname(path)
    basename = os.path.basename(path)
    archive_name = "." + basename
    archive_path = os.path.join(parent, archive_name)

    if os.path.exists(archive_path):
        print(
            f"ERROR: archive path '{archive_path}' already exists. Remove it manually before archiving.",
            file=sys.stderr,
        )
        sys.exit(1)

    os.rename(path, archive_path)
    print(f"Archived: '{path}' → '{archive_path}'")


if __name__ == "__main__":
    main()
