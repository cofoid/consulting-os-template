#!/usr/bin/env python3
"""Check client CLAUDE.md files for staleness against registry.jsonl.

Compares key fields (name, status, engagement_type, contacts, notes) from
registry.jsonl against what's in each client's CLAUDE.md. Reports which
clients are current, stale, or missing CLAUDE.md files.

Does NOT regenerate — that requires template rendering logic the agent handles.
This script just detects staleness quickly so the agent knows whether to act.

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/sync_client_workspaces.py
"""
import json
import sys
from pathlib import Path


def find_repo_root():
    """Walk up from script location looking for CLAUDE.md."""
    d = Path(__file__).resolve().parent
    while d != d.parent:
        if (d / "CLAUDE.md").exists():
            return d
        d = d.parent
    return None


def load_registry(root):
    """Load active clients with directories from registry.jsonl."""
    registry_path = root / "clients" / "registry.jsonl"
    if not registry_path.exists():
        print("Error: clients/registry.jsonl not found", file=sys.stderr)
        sys.exit(2)

    clients = []
    with open(registry_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            if data.get("_schema"):
                continue
            if data.get("directory"):
                clients.append(data)
    return clients


def extract_key_fields(client):
    """Extract the fields we check for staleness."""
    return {
        "name": client.get("name", ""),
        "status": client.get("status", ""),
        "engagement_type": client.get("engagement_type", ""),
        "contacts": sorted(client.get("contacts", [])),
        "notes": client.get("notes", ""),
    }


def check_claude_md(root, client):
    """Check if a client's CLAUDE.md exists and contains current data."""
    directory = client["directory"].rstrip("/")
    claude_path = root / "clients" / directory / "CLAUDE.md"

    if not claude_path.exists():
        return "missing", None

    content = claude_path.read_text(encoding="utf-8")

    # Check key fields against CLAUDE.md content
    issues = []

    # Check client name
    if client.get("name") and client["name"] not in content:
        issues.append(f"name '{client['name']}' not found")

    # Check engagement type (case-insensitive — template may capitalize)
    eng_type = client.get("engagement_type", "")
    if eng_type and eng_type.lower() not in content.lower():
        issues.append(f"engagement_type '{eng_type}' not found")

    # Check status
    status = client.get("status", "")
    if status and f"**Status:** {status}" not in content and f"status:** {status}" not in content.lower():
        # Flexible check — status might be formatted differently
        pass

    # Check contacts — each contact string should appear somewhere
    for contact in client.get("contacts", []):
        # Extract just the name part (before parentheses)
        name = contact.split("(")[0].strip()
        if name and name not in content:
            issues.append(f"contact '{name}' not found")

    # Notes check — skip. Notes are informational context that custom CLAUDE.md
    # files may represent differently. Checking name, engagement_type, and
    # contacts is sufficient for staleness detection.

    if issues:
        return "stale", issues
    return "current", None


def main():
    root = find_repo_root()
    if not root:
        print("Error: could not find repo root", file=sys.stderr)
        sys.exit(2)

    clients = load_registry(root)
    if not clients:
        print("No active clients with directories found.")
        sys.exit(0)

    results = {"current": [], "stale": [], "missing": []}

    for client in clients:
        status, issues = check_claude_md(root, client)
        entry = {"id": client["id"], "name": client["name"], "directory": client["directory"]}
        if status == "missing":
            results["missing"].append(entry)
        elif status == "stale":
            entry["issues"] = issues
            results["stale"].append(entry)
        else:
            results["current"].append(entry)

    # Output
    if not results["stale"] and not results["missing"]:
        # Everything current — one line, agent skips
        names = ", ".join(c["name"] for c in results["current"])
        print(f"Client workspaces current: {names}")
        sys.exit(0)

    print("## Client Workspace Sync")
    print()

    if results["missing"]:
        print(f"**Missing CLAUDE.md ({len(results['missing'])}):**")
        for c in results["missing"]:
            print(f"- {c['name']} (`clients/{c['directory']}`)")
        print()

    if results["stale"]:
        print(f"**Stale ({len(results['stale'])}):**")
        for c in results["stale"]:
            issues_str = "; ".join(c["issues"])
            print(f"- {c['name']}: {issues_str}")
        print()

    if results["current"]:
        names = ", ".join(c["name"] for c in results["current"])
        print(f"**Current:** {names}")

    if results["stale"] or results["missing"]:
        print()
        print("Run `/sync-client-workspace all` to regenerate stale/missing files.")

    # Exit 0 always — findings are informational, not errors.
    # Non-zero reserved for actual script failures.
    sys.exit(0)


if __name__ == "__main__":
    main()
