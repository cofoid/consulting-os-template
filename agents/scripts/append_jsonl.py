#!/usr/bin/env python3
"""Schema-validating safe-append primitive for JSONL files.

Reads NDJSON from stdin, validates each record against the target file's
schema header, and appends valid records.

Validation sources (in order):
    1. `_required` — flat list of required fields (applied to every row).
    2. `_required_by_phase` — map from `_phase` value to a per-phase required
       field list. If present and a record carries `_phase`, the union of
       `_required` and the phase's list is checked. Records carrying a
       `_phase` not in the map are rejected.
    3. `_content_checks` — list of per-field content rules. Each entry is
       `{"field": "...", "allow_null": bool, "min_length": int, "forbid_regex": "..."}`.
       String fields are length-checked and regex-matched; null is allowed iff
       `allow_null` is true. Non-string non-null values fail.

Usage:
    echo '{"id": "1", "status": "new"}' \
      | agents/scripts/.venv/bin/python3 agents/scripts/append_jsonl.py <target-path>

Exit codes:
    0 — all input lines valid and appended (or empty stdin)
    1 — partial: some lines rejected, but at least one appended
    2 — fatal: target missing, unwritable, malformed header, or arg missing
"""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path


def find_repo_root():
    """Walk up from script location looking for CLAUDE.md."""
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


# ---------------------------------------------------------------------------
# Per-file referential/enum/conditional validators.
#
# The generic schema-header validation (below) handles presence, null, regex,
# and length. These validators add file-specific rules that would be awkward
# or impossible to express declaratively in the header — referential integrity
# against contacts.jsonl, enum bounds on status/type, conditional required
# fields, and date parseability. Called after the generic pass succeeds.
# ---------------------------------------------------------------------------

FU_STATUS_ENUM = {"pending", "active", "completed", "deferred", "expired"}
FU_TYPE_ENUM = {"action", "inbound", "cadence"}
INT_TYPE_ENUM = {"meeting", "email", "call", "message", "note", "event", "touchpoint"}
RESERVED_CONTACT_IDS = {"{user}-{org}", "unknown"}  # unknown is a legitimate fallback


def _parse_date(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _load_contact_ids(repo_root):
    """Return the set of current contact_ids from contacts.jsonl."""
    path = repo_root / "network/contacts.jsonl"
    if not path.is_file():
        return set()
    ids = set()
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "_schema" in rec:
                continue
            cid = rec.get("id")
            if cid:
                ids.add(cid)
    return ids


def validate_followup(record, context):
    """Return list of error messages for a follow-ups.jsonl record."""
    errors = []

    # Enum: status
    status = record.get("status")
    if status not in FU_STATUS_ENUM:
        errors.append(
            f"status={status!r} not in enum {sorted(FU_STATUS_ENUM)}"
        )

    # Enum: type (optional field, check only if present)
    if "type" in record and record["type"] is not None:
        if record["type"] not in FU_TYPE_ENUM:
            errors.append(
                f"type={record['type']!r} not in enum {sorted(FU_TYPE_ENUM)}"
            )

    # id pattern: FU-YYYY-MM-DD-...
    rid = record.get("id", "")
    if not re.match(r"^FU-\d{4}-\d{2}-\d{2}-", rid):
        errors.append(
            f"id={rid!r} does not match pattern FU-YYYY-MM-DD-... (typos produce orphan supersede rows)"
        )

    # Referential: contact_id must exist in contacts.jsonl or be reserved
    cid = record.get("contact_id")
    if cid is not None and cid not in RESERVED_CONTACT_IDS:
        if cid not in context["contact_ids"]:
            errors.append(
                f"contact_id={cid!r} not found in contacts.jsonl "
                f"(and not in reserved set {sorted(RESERVED_CONTACT_IDS)}). "
                "Create the contact stub first, or use {user}-{org} for self-directed items."
            )

    # Date parsing
    for date_field in ("due_date", "created_date", "completed_date", "deferred_to", "anchor_date"):
        v = record.get(date_field)
        if v is not None and _parse_date(v) is None:
            errors.append(
                f"{date_field}={v!r} does not parse as YYYY-MM-DD"
            )

    # Conditional required: status=completed → completed_date + completed_by
    if status == "completed":
        if not record.get("completed_date"):
            errors.append(
                "status=completed requires completed_date (YYYY-MM-DD)"
            )
        if not record.get("completed_by"):
            errors.append(
                "status=completed requires completed_by (interaction id or marker)"
            )

    # Conditional required: status=deferred → deferred_to
    if status == "deferred" and not record.get("deferred_to"):
        errors.append("status=deferred requires deferred_to (YYYY-MM-DD)")

    # excluded_signals shape (schema v1.2)
    exs = record.get("excluded_signals")
    if exs is not None:
        if not isinstance(exs, list):
            errors.append("excluded_signals must be a list")
        else:
            for i, entry in enumerate(exs):
                if not isinstance(entry, dict):
                    errors.append(f"excluded_signals[{i}] must be an object")
                    continue
                if not entry.get("id"):
                    errors.append(
                        f"excluded_signals[{i}] missing 'id' (thread_id or event_id)"
                    )

    return errors


def validate_interaction(record, context):
    """Return list of error messages for an interactions.jsonl record."""
    errors = []

    # id pattern: INT-YYYY-MM-DD-...
    rid = record.get("id", "")
    if not re.match(r"^INT-\d{4}-\d{2}-\d{2}-", rid):
        errors.append(
            f"id={rid!r} does not match pattern INT-YYYY-MM-DD-..."
        )

    # date parseable
    d = record.get("date")
    if d is not None and _parse_date(d) is None:
        errors.append(f"date={d!r} does not parse as YYYY-MM-DD")

    # type enum (soft-warn: log unknown but don't reject — the enum drifts over time)
    if "type" in record and record["type"] not in INT_TYPE_ENUM:
        errors.append(
            f"type={record['type']!r} not in enum {sorted(INT_TYPE_ENUM)}"
        )

    # Referential: contact_id must exist in contacts.jsonl or be reserved
    cid = record.get("contact_id")
    if cid is not None and cid not in RESERVED_CONTACT_IDS:
        if cid not in context["contact_ids"]:
            errors.append(
                f"contact_id={cid!r} not found in contacts.jsonl "
                f"(and not in reserved set {sorted(RESERVED_CONTACT_IDS)})"
            )

    return errors


def validate_contact(record, context):
    """Return list of error messages for a contacts.jsonl record."""
    errors = []

    # id slug format: lowercase, hyphens, no spaces
    cid = record.get("id", "")
    if not re.match(r"^[a-z0-9][a-z0-9\-]*$", cid):
        errors.append(
            f"id={cid!r} must be lowercase-slug format (e.g., first-last)"
        )

    # Email shape if present
    email = record.get("email")
    if email:
        if "@" not in email or "." not in email.split("@")[-1]:
            errors.append(f"email={email!r} does not look like an email address")

    # last_contact date if present
    lc = record.get("last_contact")
    if lc and _parse_date(lc) is None:
        errors.append(f"last_contact={lc!r} does not parse as YYYY-MM-DD")

    return errors


_TRIAGE_VALID_STATUSES = {"pending", "p1", "p2", "p3", "dismissed", "resolved"}
_TRIAGE_VALID_SOURCES = {"email", "granola", "followup"}
_TRIAGE_ITEM_ID_RE = re.compile(r"^(email|granola|fu):.+$")


def validate_triage_queue(record, context):
    errors = []

    item_id = record.get("item_id", "")
    if not _TRIAGE_ITEM_ID_RE.match(item_id):
        errors.append(
            f"item_id={item_id!r} must match ^(email|granola|fu):.+$"
        )

    status = record.get("status", "")
    if status not in _TRIAGE_VALID_STATUSES:
        errors.append(
            f"status={status!r} must be one of {sorted(_TRIAGE_VALID_STATUSES)}"
        )

    source = record.get("source", "")
    if source not in _TRIAGE_VALID_SOURCES:
        errors.append(
            f"source={source!r} must be one of {sorted(_TRIAGE_VALID_SOURCES)}"
        )

    if status not in ("pending", "") and not record.get("resolved_at"):
        pass  # resolved_at is encouraged but not strictly required for p1/p2/p3
    if status in ("dismissed", "resolved") and not record.get("resolved_at"):
        errors.append("resolved_at is required when status is dismissed or resolved")

    return errors


PER_FILE_VALIDATORS = {
    "network/follow-ups.jsonl": validate_followup,
    "network/interactions.jsonl": validate_interaction,
    "network/contacts.jsonl": validate_contact,
    "operations/triage-queue.jsonl": validate_triage_queue,
}


def main():
    parser = argparse.ArgumentParser(
        description="Append validated NDJSON records to a JSONL file."
    )
    parser.add_argument(
        "target",
        help="Path to the target JSONL file (relative to repo root or absolute).",
    )
    parser.add_argument(
        "--json",
        metavar="JSON",
        help="JSON record(s) to append (newline-delimited). If omitted, reads from stdin.",
    )
    args = parser.parse_args()

    target_path = Path(args.target)

    # Resolve relative paths against repo root
    if not target_path.is_absolute():
        root = find_repo_root()
        if root is None:
            print(
                "fatal: could not find repo root (no CLAUDE.md found)",
                file=sys.stderr,
            )
            sys.exit(2)
        target_path = root / target_path

    if not target_path.is_file():
        print(f"fatal: target file not found: {args.target}", file=sys.stderr)
        sys.exit(2)

    # Read schema header (first line)
    try:
        with open(target_path, "r", encoding="utf-8") as f:
            header_line = f.readline().strip()
    except OSError as e:
        print(f"fatal: could not read {args.target}: {e}", file=sys.stderr)
        sys.exit(2)

    try:
        header = json.loads(header_line)
    except json.JSONDecodeError:
        print(
            f"fatal: schema header is not valid JSON in {args.target}",
            file=sys.stderr,
        )
        sys.exit(2)

    if "_required" not in header:
        print("fatal: schema header missing _required field.", file=sys.stderr)
        sys.exit(2)

    required_fields = header["_required"]
    optional_fields = header.get("_optional", [])
    required_by_phase = header.get("_required_by_phase", {})
    content_checks = header.get("_content_checks", [])

    # Compile forbid_regex patterns once
    for check in content_checks:
        if check.get("forbid_regex"):
            check["_compiled_forbid"] = re.compile(check["forbid_regex"])

    if args.json:
        raw_input = args.json
    else:
        try:
            raw_input = sys.stdin.read()
        except Exception as e:
            print(f"fatal: could not read stdin: {e}", file=sys.stderr)
            sys.exit(2)

    # Resolve per-file validator (keyed by repo-relative path)
    repo_root = find_repo_root()
    per_file_validator = None
    per_file_context = {}
    if repo_root is not None:
        try:
            rel = target_path.resolve().relative_to(repo_root).as_posix()
        except ValueError:
            rel = None
        if rel in PER_FILE_VALIDATORS:
            per_file_validator = PER_FILE_VALIDATORS[rel]
            per_file_context = {"contact_ids": _load_contact_ids(repo_root)}

    appended = 0
    rejected = 0
    records_to_append = []

    for line_num, line in enumerate(raw_input.splitlines(), 1):
        line = line.strip()
        if not line:
            continue

        try:
            record = json.loads(line)
        except json.JSONDecodeError as e:
            print(
                f"rejected: line {line_num} — JSON parse error: {e}",
                file=sys.stderr,
            )
            rejected += 1
            continue

        # Determine effective required set (base + phase-conditional)
        effective_required = list(required_fields)
        if required_by_phase:
            phase = record.get("_phase")
            if phase is None:
                print(
                    f"rejected: line {line_num} — schema uses _required_by_phase but record has no _phase field",
                    file=sys.stderr,
                )
                rejected += 1
                continue
            if phase not in required_by_phase:
                print(
                    f"rejected: line {line_num} — _phase={phase!r} is not in _required_by_phase (allowed: {list(required_by_phase)})",
                    file=sys.stderr,
                )
                rejected += 1
                continue
            # Union the base _required with the phase-specific list
            for f in required_by_phase[phase]:
                if f not in effective_required:
                    effective_required.append(f)

        # Validate required fields
        missing = [f for f in effective_required if f not in record]
        if missing:
            print(
                f"rejected: line {line_num} — record missing required fields: {', '.join(missing)}",
                file=sys.stderr,
            )
            print(f"schema for {args.target}:", file=sys.stderr)
            print(f"  _required: {json.dumps(required_fields)}", file=sys.stderr)
            if required_by_phase:
                print(f"  _required_by_phase: {json.dumps(required_by_phase)}", file=sys.stderr)
            print(f"  _optional: {json.dumps(optional_fields)}", file=sys.stderr)
            rejected += 1
            continue

        # Content checks (content-level validation on specific fields)
        content_ok = True
        for check in content_checks:
            field = check["field"]
            if field not in record:
                continue  # field not present; _required handles presence
            value = record[field]
            if value is None:
                if not check.get("allow_null", False):
                    print(
                        f"rejected: line {line_num} — field {field!r} is null but allow_null=false",
                        file=sys.stderr,
                    )
                    content_ok = False
                    break
                continue
            if not isinstance(value, str):
                print(
                    f"rejected: line {line_num} — field {field!r} must be string or null (got {type(value).__name__})",
                    file=sys.stderr,
                )
                content_ok = False
                break
            min_length = check.get("min_length")
            if min_length is not None and len(value) < min_length:
                print(
                    f"rejected: line {line_num} — field {field!r} length {len(value)} < min_length {min_length}",
                    file=sys.stderr,
                )
                content_ok = False
                break
            compiled = check.get("_compiled_forbid")
            if compiled is not None and compiled.search(value):
                print(
                    f"rejected: line {line_num} — field {field!r} matches forbid_regex {check['forbid_regex']!r}",
                    file=sys.stderr,
                )
                content_ok = False
                break
        if not content_ok:
            rejected += 1
            continue

        # Per-file validator (referential integrity, enums, conditional required)
        if per_file_validator is not None:
            errors = per_file_validator(record, per_file_context)
            if errors:
                print(
                    f"rejected: line {line_num} — {len(errors)} validation error(s):",
                    file=sys.stderr,
                )
                for err in errors:
                    print(f"  - {err}", file=sys.stderr)
                rejected += 1
                continue

        records_to_append.append(record)

    # Append valid records
    if records_to_append:
        try:
            with open(target_path, "a", encoding="utf-8") as f:
                for record in records_to_append:
                    f.write(json.dumps(record) + "\n")
        except OSError as e:
            print(f"fatal: could not write to {args.target}: {e}", file=sys.stderr)
            sys.exit(2)

        if repo_root is not None:
            try:
                (repo_root / "agents" / ".db-stale").touch()
            except OSError:
                pass

    appended = len(records_to_append)
    print(f"appended {appended} lines to {args.target}")

    # Exit code logic
    if rejected > 0 and appended > 0:
        sys.exit(1)
    elif rejected > 0 and appended == 0:
        sys.exit(2)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
