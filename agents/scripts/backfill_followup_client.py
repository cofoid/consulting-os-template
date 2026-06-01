#!/usr/bin/env python3
"""One-shot backfill: add `client` field to every existing follow-up.

For each materialized FU (last row per id), derives the client via cascade:
  1. created_from references a meeting → use that meeting's `client` field
  2. contact's email domain matches a registry email_domain
  3. contact's organization matches a registry name (case-insensitive substring)
  4. null (flagged in stderr summary)

Writes one supersede row per FU through append_jsonl.py — full row preservation
with only `client` added. Idempotent: re-running with no schema/data changes
produces no additional appends (skips rows that already have a non-null client).

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/backfill_followup_client.py
    agents/scripts/.venv/bin/python3 agents/scripts/backfill_followup_client.py --dry-run
"""
import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path


def find_repo_root():
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def load_jsonl(path):
    if not path.is_file():
        return []
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("_schema") or rec.get("_cache"):
                continue
            rows.append(rec)
    return rows


def materialize(rows, key="id"):
    out = {}
    for row in rows:
        k = row.get(key)
        if k:
            out[k] = row
    return out


def build_registry_lookups(registry_rows):
    """Return (email_domain → client_id, organization_lower → client_id)."""
    domain_to_client = {}
    name_to_client = {}
    for r in registry_rows:
        cid = r.get("id")
        if not cid:
            continue
        for d in r.get("email_domains") or []:
            domain_to_client[d.lower().strip()] = cid
        name = (r.get("name") or "").strip().lower()
        if name:
            name_to_client[name] = cid
    return domain_to_client, name_to_client


def derive_client(fu, contacts, meetings, domain_to_client, name_to_client, valid_clients):
    # 1. created_from references a meeting → use meeting's client IF registry-validated
    created_from = fu.get("created_from") or ""
    if created_from.startswith("MTG-"):
        mtg = meetings.get(created_from)
        if mtg:
            c = mtg.get("client")
            if c and c in valid_clients:
                return c

    # 2 & 3. contact email domain / organization match
    contact_id = fu.get("contact_id")
    if not contact_id:
        return None
    contact = contacts.get(contact_id)
    if not contact:
        return None

    email = (contact.get("email") or "").strip().lower()
    if email and "@" in email:
        domain = email.split("@", 1)[1]
        if domain in domain_to_client:
            return domain_to_client[domain]

    org = (contact.get("organization") or "").strip().lower()
    if org:
        # Exact match first
        if org in name_to_client:
            return name_to_client[org]
        # Substring match (covers "Client Inc.", "Client A / Subsidiary", etc.)
        for name, cid in name_to_client.items():
            if name and name in org:
                return cid

    return None


def main():
    parser = argparse.ArgumentParser(description="Backfill `client` on follow-ups.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Compute and report; do not write any supersede rows.")
    args = parser.parse_args()

    root = find_repo_root()
    if root is None:
        print("fatal: could not find repo root", file=sys.stderr)
        sys.exit(1)

    fu_path = root / "network" / "follow-ups.jsonl"
    contacts = materialize(load_jsonl(root / "network" / "contacts.jsonl"))
    meetings = materialize(load_jsonl(root / "operations" / "meetings.jsonl"))
    registry = load_jsonl(root / "clients" / "registry.jsonl")
    domain_to_client, name_to_client = build_registry_lookups(registry)
    valid_clients = {r.get("id") for r in registry if r.get("id")}

    all_fus = load_jsonl(fu_path)
    materialized = materialize(all_fus)

    supersedes = []
    counts = Counter()
    for fu_id, fu in materialized.items():
        # Idempotency: skip rows that already have a non-null client
        if fu.get("client"):
            counts[f"skip: already has client={fu['client']}"] += 1
            continue

        client = derive_client(
            fu, contacts, meetings, domain_to_client, name_to_client, valid_clients
        )
        new_row = dict(fu)
        new_row["client"] = client
        supersedes.append(new_row)
        counts[client if client else "<unresolved>"] += 1

    # Stderr summary
    print(f"\nBackfill plan for {fu_path}:", file=sys.stderr)
    for label, n in counts.most_common():
        print(f"  {label}: {n}", file=sys.stderr)
    print(f"  TOTAL supersedes: {len(supersedes)}", file=sys.stderr)

    if args.dry_run:
        print("(dry-run — no rows written)", file=sys.stderr)
        return

    if not supersedes:
        print("nothing to backfill", file=sys.stderr)
        return

    # Pipe all supersede rows through append_jsonl.py in one invocation
    ndjson_input = "\n".join(json.dumps(r) for r in supersedes) + "\n"
    helper = root / "agents" / "scripts" / "append_jsonl.py"
    venv_python = root / "agents" / "scripts" / ".venv" / "bin" / "python3"
    python = venv_python if venv_python.exists() else Path(sys.executable)
    result = subprocess.run(
        [str(python), str(helper), str(fu_path)],
        input=ndjson_input, text=True, capture_output=True,
    )
    print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
