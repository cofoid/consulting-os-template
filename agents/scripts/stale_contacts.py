#!/usr/bin/env python3
"""Stale contacts detector — flags relationships that need attention.

Queries network/crm.db (the contact_last_interaction view does the
contacts × interactions join) and circles.yaml for tier metadata.
Surfaces stale (30+ days) and dormant (90+ days) contacts.

Usage: python3 stale_contacts.py
"""
import os
import re
import sqlite3
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

STALE_DAYS, DORMANT_DAYS = 30, 90
SKIP_TYPES = {"inactive", "archived", "self"}
TIER_PRIORITY = {
    "inner_circle": 0,
    "professional_network": 1,
    "client_contacts": 2,
    "acquaintances": 3,
}


def find_repo_root():
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def maybe_rebuild(root: Path) -> Path:
    """Rebuild crm.db if .db-stale sentinel is present."""
    sentinel = root / "agents" / ".db-stale"
    db_path = root / "network" / "crm.db"
    if sentinel.is_file():
        script = root / "agents" / "scripts" / "rebuild_crm_db.py"
        venv_python = root / "agents" / "scripts" / ".venv" / "bin" / "python3"
        python = venv_python if venv_python.exists() else Path(sys.executable)
        result = subprocess.run(
            [str(python), str(script)], capture_output=True, text=True
        )
        if result.returncode == 0:
            try:
                sentinel.unlink()
            except OSError:
                pass
    return db_path


def parse_circles(path):
    """Minimal YAML parse — maps contact ids to their tier name."""
    if not path.is_file():
        return {}
    mapping, tier = {}, None
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^(\w+):", line)
            if m and m.group(1) in TIER_PRIORITY:
                tier = m.group(1)
                continue
            if tier:
                m = re.match(r"^\s+-\s+(\S+)", line)
                if m:
                    mapping[m.group(1)] = tier
    return mapping


def parse_date(s):
    if not s:
        return None
    try:
        return datetime.strptime(s.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def main():
    root = find_repo_root()
    if not root:
        print("Error: could not find repo root (no CLAUDE.md found).", file=sys.stderr)
        sys.exit(1)

    db_path = maybe_rebuild(root)
    if not db_path.is_file():
        print(f"Error: crm.db not found at {db_path}", file=sys.stderr)
        sys.exit(1)

    circles = parse_circles(root / "network" / "circles.yaml")

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, name, organization, relationship_type, last_contact, "
        "last_interaction_date FROM contact_last_interaction"
    ).fetchall()
    conn.close()

    if not rows:
        print("No contacts found in crm.db.", file=sys.stderr)
        sys.exit(0)

    today = date.today()
    stale, dormant, never = [], [], []

    for c in rows:
        cid = c["id"]
        rel = (c["relationship_type"] or "").lower()
        if rel in SKIP_TYPES:
            continue
        # Most recent: max of computed interaction date and last_contact field
        last = parse_date(c["last_interaction_date"])
        field_date = parse_date(c["last_contact"])
        if field_date:
            last = max(last, field_date) if last else field_date

        tier = circles.get(cid, "acquaintances")
        entry = (
            TIER_PRIORITY.get(tier, 99),
            c["name"] or cid,
            c["organization"] or "",
            last,
        )

        if last is None:
            never.append(entry)
        elif (today - last).days >= DORMANT_DAYS:
            dormant.append(entry)
        elif (today - last).days >= STALE_DAYS:
            stale.append(entry)

    key = lambda e: (e[0], e[1])
    stale.sort(key=key)
    dormant.sort(key=key)
    never.sort(key=key)

    def fmt(entry):
        _, name, org, last = entry
        label = f"{name} ({org})" if org else name
        if last:
            return f"- {label} — last contact: {last.isoformat()} ({(today - last).days} days ago)"
        return f"- {label} — no recorded interaction"

    def section(title, items):
        print(f"## {title}\n")
        print("\n".join(fmt(e) for e in items) if items else "_None._")
        print()

    print(f"# Stale Contacts Report — {today.isoformat()}\n")
    section("Stale (30+ days, no interaction)", stale)
    section("Dormant (90+ days)", dormant)
    section("Never Contacted", never)


if __name__ == "__main__":
    main()
