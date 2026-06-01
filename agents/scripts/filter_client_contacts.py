#!/usr/bin/env python3
"""Filter consulting-os network/contacts.jsonl down to the subset relevant to one client.

A row qualifies as relevant if ANY of the following match (case-insensitive):

  - `clients` field (list or string) contains a CLIENT_NEEDLES value
  - `email` domain is in CLIENT_EMAIL_DOMAINS
  - `companies` / `company` / `organization` field contains an ORG_NEEDLES value
  - `notes` contains one of the NOTES_PATTERNS (whole-word match)

The schema header line is preserved verbatim. Output is JSONL with the schema
header followed by matching rows, written to the path given by --output
(default: /tmp/client-contacts-preview.jsonl).

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/filter_client_contacts.py \
        --source network/contacts.jsonl \
        --output /tmp/client-contacts-preview.jsonl
"""
import argparse
import json
import re
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# CUSTOMIZE THESE MATCH-SETS PER CLIENT.
# The values below are PLACEHOLDERS — edit them to the real domains and names
# for the client (and any agency/vendor) you are filtering for before running.
# ---------------------------------------------------------------------------

CLIENT_EMAIL_DOMAINS = {
    "client.org",
    "agency.com",
    "vendor.com",
}

ORG_NEEDLES = (
    "client name",
    "agency name",
    "vendor name",
)

CLIENT_NEEDLES = (
    "client name",
    "agency name",
)

# Whole-word match (case-insensitive) for the client tag / client & agency names
# in free-text notes. The CLIENT_TAG ("CLIENT") must be word-bounded to avoid
# false hits on words that merely contain it.
CLIENT_TAG = "CLIENT"
NOTES_PATTERNS = [
    re.compile(r"\b" + re.escape(CLIENT_TAG) + r"\b", re.IGNORECASE),
    re.compile(r"\bclient\s+name\b", re.IGNORECASE),
    re.compile(r"\bagency\s+name\b", re.IGNORECASE),
]


def _email_domain(value: str) -> str:
    if not isinstance(value, str) or "@" not in value:
        return ""
    return value.split("@", 1)[1].strip().lower()


def _normalize_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(str(v) for v in value).lower()
    return str(value).lower()


def matches(row: dict) -> bool:
    # Email domain
    domain = _email_domain(row.get("email", ""))
    if domain and domain in CLIENT_EMAIL_DOMAINS:
        return True

    # Org-like fields
    org_text = " ".join(
        _normalize_text(row.get(field))
        for field in ("organization", "company", "companies")
    )
    if any(needle in org_text for needle in ORG_NEEDLES):
        return True

    # Clients field
    client_text = _normalize_text(row.get("clients"))
    if any(needle in client_text for needle in CLIENT_NEEDLES):
        return True

    # Notes — whole-word match
    notes = row.get("notes")
    if isinstance(notes, str):
        if any(p.search(notes) for p in NOTES_PATTERNS):
            return True

    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--source",
        default="network/contacts.jsonl",
        help="Path (absolute or repo-relative) to source contacts.jsonl",
    )
    ap.add_argument(
        "--output",
        default="/tmp/client-contacts-preview.jsonl",
        help="Path to write the filtered subset",
    )
    ap.add_argument(
        "--repo-root",
        default=None,
        help="Repo root (defaults to script's grandparent if omitted)",
    )
    args = ap.parse_args()

    repo_root = (
        Path(args.repo_root).resolve()
        if args.repo_root
        else Path(__file__).resolve().parents[2]
    )

    src = Path(args.source)
    if not src.is_absolute():
        src = repo_root / src
    if not src.is_file():
        print(f"fatal: source not found: {src}", file=sys.stderr)
        sys.exit(2)

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)

    header_line = None
    matches_out = []
    skipped_invalid = 0

    with src.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            line = line.rstrip("\n")
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                skipped_invalid += 1
                continue
            if "_schema" in row and header_line is None:
                header_line = line
                continue
            if matches(row):
                matches_out.append((row, line))

    if header_line is None:
        print(
            "fatal: source has no schema header on first non-blank line",
            file=sys.stderr,
        )
        sys.exit(2)

    with out.open("w", encoding="utf-8") as f:
        f.write(header_line + "\n")
        for _, raw in matches_out:
            f.write(raw + "\n")

    # Summary to stdout
    print(f"source:  {src}")
    print(f"output:  {out}")
    print(f"schema:  preserved verbatim")
    print(f"matches: {len(matches_out)}")
    if skipped_invalid:
        print(f"skipped invalid JSON rows: {skipped_invalid}")
    print()
    print("Preview (id | name | email | organization):")
    for row, _ in matches_out:
        print(
            "  {id} | {name} | {email} | {org}".format(
                id=row.get("id", ""),
                name=row.get("name", ""),
                email=row.get("email", ""),
                org=row.get("organization", row.get("company", "")),
            )
        )


if __name__ == "__main__":
    main()
