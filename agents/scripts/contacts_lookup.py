#!/usr/bin/env python3
"""DEPRECATED: thin wrapper over `db_query.py contacts`.

This script is preserved for backward compatibility with skills still referencing
the original interface. New work should call db_query.py directly:

    agents/scripts/.venv/bin/python3 agents/scripts/db_query.py contacts \\
        --email <addr> | --name <substring> | --id <id> | --all-ids | --check-ids <id>...

The original flags map 1:1 to the db_query.py contacts subcommand. Output is
identical (db_query.py was built to mirror the contacts_lookup.py output shapes
for these specific flags).
"""
import os
import sys
from pathlib import Path


def main():
    here = Path(__file__).resolve().parent
    db_query = here / "db_query.py"
    # Prepend `contacts` subcommand to forwarded args
    args = [sys.executable, str(db_query), "contacts"] + sys.argv[1:]
    os.execvp(args[0], args)


if __name__ == "__main__":
    main()
