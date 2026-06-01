#!/usr/bin/env python3
"""Unified parameterized read interface over network/crm.db.

Checks for agents/.db-stale sentinel on startup; rebuilds crm.db if present,
then executes the requested query. Output defaults to JSON array.

Usage:
    db_query.py contacts --email foo@bar.com [bar@baz.com ...]
    db_query.py contacts --name "substring"
    db_query.py contacts --id <id> [<id> ...]
    db_query.py contacts --all-ids
    db_query.py contacts --check-ids id1 id2        # tsv: <id>\\t<present|absent>

    db_query.py interactions --contact <contact-id> [--since YYYY-MM-DD] [--limit N]
    db_query.py interactions --id <interaction-id>

    db_query.py follow_ups --contact <contact-id> [--status pending|active|...]
    db_query.py follow_ups --id <fu-id>

    db_query.py meetings --granola-id <uuid> [<uuid> ...]   # tsv: <id>\\t<present|absent>
    db_query.py meetings --since YYYY-MM-DD [--client <slug>]
    db_query.py meetings --id <meeting-id>

    db_query.py sent_messages --contact-email <addr> [--since YYYY-MM-DD]
    db_query.py sent_messages --subject-contains <keyword> [--since YYYY-MM-DD]
    db_query.py sent_messages --thread-id <id>

    db_query.py received_messages --contact-email <addr> [--since YYYY-MM-DD]
    db_query.py received_messages --thread-id <id>

    db_query.py inbox_cache --from-addr <addr> [--status active]
    db_query.py inbox_cache --thread-id <id>

Global flags:
    --format json|tsv|count   Output format (default: json)
"""
import argparse
import json
import sqlite3
import subprocess
import sys
from pathlib import Path


def find_repo_root():
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def maybe_rebuild(root: Path) -> Path:
    """Rebuild crm.db if .db-stale sentinel is present. Returns db path."""
    sentinel = root / "agents" / ".db-stale"
    db_path = root / "network" / "crm.db"
    if sentinel.is_file():
        script = root / "agents" / "scripts" / "rebuild_crm_db.py"
        venv_python = root / "agents" / "scripts" / ".venv" / "bin" / "python3"
        python = venv_python if venv_python.exists() else Path(sys.executable)
        result = subprocess.run(
            [str(python), str(script)],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            print(f"warning: rebuild failed: {result.stderr.strip()}", file=sys.stderr)
        else:
            try:
                sentinel.unlink()
            except OSError:
                pass
    return db_path


def emit(rows: list, fmt: str):
    if fmt == "json":
        print(json.dumps(rows, indent=2))
    elif fmt == "count":
        print(len(rows))
    elif fmt == "tsv":
        if not rows:
            return
        keys = list(rows[0].keys())
        for row in rows:
            print("\t".join(str(row.get(k, "")) for k in keys))


def emit_tsv_lines(lines: list[str]):
    for line in lines:
        print(line)


def rows_to_dicts(cursor) -> list[dict]:
    cols = [d[0] for d in cursor.description]
    return [dict(zip(cols, row)) for row in cursor.fetchall()]


# ---------------------------------------------------------------------------
# Subcommand handlers
# ---------------------------------------------------------------------------

def cmd_contacts(conn, args):
    fmt = args.format

    if args.all_ids:
        cur = conn.execute("SELECT id FROM contacts ORDER BY name")
        ids = [r[0] for r in cur.fetchall()]
        print(json.dumps(ids))
        return

    if args.check_ids:
        existing = {r[0] for r in conn.execute("SELECT id FROM contacts")}
        lines = [f"{cid}\t{'present' if cid in existing else 'absent'}" for cid in args.check_ids]
        emit_tsv_lines(lines)
        return

    if args.email:
        results = []
        for addr in args.email:
            cur = conn.execute(
                "SELECT * FROM contacts WHERE lower(email) = lower(?)", (addr.strip(),)
            )
            rows = rows_to_dicts(cur)
            results.append({"query": addr, "match": rows[0] if rows else None})
        print(json.dumps(results, indent=2))
        return

    if args.name:
        cur = conn.execute(
            "SELECT * FROM contacts WHERE lower(name) LIKE lower(?) ORDER BY name",
            (f"%{args.name}%",),
        )
        emit(rows_to_dicts(cur), fmt)
        return

    if args.id:
        placeholders = ",".join("?" * len(args.id))
        cur = conn.execute(f"SELECT * FROM contacts WHERE id IN ({placeholders})", args.id)
        emit(rows_to_dicts(cur), fmt)
        return


def cmd_interactions(conn, args):
    fmt = args.format
    params = []
    clauses = []

    if args.id:
        cur = conn.execute("SELECT * FROM interactions WHERE id = ?", (args.id,))
        emit(rows_to_dicts(cur), fmt)
        return

    if args.contact:
        clauses.append("contact_id = ?")
        params.append(args.contact)

    if args.since:
        clauses.append("date >= ?")
        params.append(args.since)

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    limit = f"LIMIT {args.limit}" if args.limit else ""
    cur = conn.execute(
        f"SELECT * FROM interactions {where} ORDER BY date DESC {limit}", params
    )
    emit(rows_to_dicts(cur), fmt)


def cmd_follow_ups(conn, args):
    fmt = args.format
    params = []
    clauses = []

    if args.id:
        cur = conn.execute("SELECT * FROM follow_ups WHERE id = ?", (args.id,))
        emit(rows_to_dicts(cur), fmt)
        return

    if args.contact:
        clauses.append("contact_id = ?")
        params.append(args.contact)

    if args.client:
        clauses.append("client = ?")
        params.append(args.client)

    if args.status:
        clauses.append("status = ?")
        params.append(args.status)

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    cur = conn.execute(
        f"SELECT * FROM follow_ups {where} ORDER BY due_date ASC", params
    )
    emit(rows_to_dicts(cur), fmt)


def cmd_meetings(conn, args):
    fmt = args.format

    if args.granola_id:
        existing = {
            r[0] for r in conn.execute("SELECT granola_id FROM meetings WHERE granola_id IS NOT NULL")
        }
        lines = [f"{gid}\t{'present' if gid in existing else 'absent'}" for gid in args.granola_id]
        emit_tsv_lines(lines)
        return

    if args.id:
        cur = conn.execute("SELECT * FROM meetings WHERE id = ?", (args.id,))
        emit(rows_to_dicts(cur), fmt)
        return

    params = []
    clauses = []

    if args.since:
        clauses.append("date >= ?")
        params.append(args.since)

    if args.client:
        clauses.append("client = ?")
        params.append(args.client)

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    cur = conn.execute(f"SELECT * FROM meetings {where} ORDER BY date DESC", params)
    emit(rows_to_dicts(cur), fmt)


def cmd_sent_messages(conn, args):
    fmt = args.format
    params = []
    clauses = []

    if args.thread_id:
        cur = conn.execute("SELECT * FROM sent_messages WHERE thread_id = ?", (args.thread_id,))
        emit(rows_to_dicts(cur), fmt)
        return

    if args.contact_email:
        clauses.append("lower(to_addrs) LIKE lower(?)")
        params.append(f"%{args.contact_email}%")

    if args.subject_contains:
        cur = conn.execute(
            "SELECT sm.* FROM sent_messages_fts fts "
            "JOIN sent_messages sm ON fts.rowid = sm.rowid "
            "WHERE sent_messages_fts MATCH ?"
            + (" AND sm.date >= ?" if args.since else "")
            + " ORDER BY sm.date DESC",
            ([args.subject_contains] + ([args.since] if args.since else [])),
        )
        emit(rows_to_dicts(cur), fmt)
        return

    if args.since:
        clauses.append("date >= ?")
        params.append(args.since)

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    cur = conn.execute(f"SELECT * FROM sent_messages {where} ORDER BY date DESC", params)
    emit(rows_to_dicts(cur), fmt)


def cmd_received_messages(conn, args):
    fmt = args.format
    params = []
    clauses = []

    if args.thread_id:
        cur = conn.execute("SELECT * FROM received_messages WHERE thread_id = ?", (args.thread_id,))
        emit(rows_to_dicts(cur), fmt)
        return

    if args.subject_contains:
        cur = conn.execute(
            "SELECT rm.* FROM received_messages_fts fts "
            "JOIN received_messages rm ON fts.rowid = rm.rowid "
            "WHERE received_messages_fts MATCH ?"
            + (" AND rm.date >= ?" if args.since else "")
            + " ORDER BY rm.date DESC",
            ([args.subject_contains] + ([args.since] if args.since else [])),
        )
        emit(rows_to_dicts(cur), fmt)
        return

    if args.contact_email:
        clauses.append("lower(from_addr) LIKE lower(?)")
        params.append(f"%{args.contact_email}%")

    if args.since:
        clauses.append("date >= ?")
        params.append(args.since)

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    cur = conn.execute(f"SELECT * FROM received_messages {where} ORDER BY date DESC", params)
    emit(rows_to_dicts(cur), fmt)


def cmd_inbox_cache(conn, args):
    fmt = args.format
    params = []
    clauses = []

    if args.thread_id:
        cur = conn.execute("SELECT * FROM inbox_cache WHERE thread_id = ?", (args.thread_id,))
        emit(rows_to_dicts(cur), fmt)
        return

    if args.from_addr:
        clauses.append("lower(from_addr) LIKE lower(?)")
        params.append(f"%{args.from_addr}%")

    if args.status:
        clauses.append("status = ?")
        params.append(args.status)

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    cur = conn.execute(f"SELECT * FROM inbox_cache {where} ORDER BY date DESC", params)
    emit(rows_to_dicts(cur), fmt)


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Query network/crm.db (self-rebuilding from JSONL if stale)."
    )
    parser.add_argument(
        "--format", choices=["json", "tsv", "count"], default="json",
        help="Output format (default: json)",
    )
    sub = parser.add_subparsers(dest="table", required=True)

    # contacts
    p_c = sub.add_parser("contacts")
    g = p_c.add_mutually_exclusive_group(required=True)
    g.add_argument("--email", nargs="+", metavar="ADDR")
    g.add_argument("--name", metavar="SUBSTRING")
    g.add_argument("--id", nargs="+", metavar="ID")
    g.add_argument("--all-ids", action="store_true")
    g.add_argument("--check-ids", nargs="+", metavar="ID")

    # interactions
    p_i = sub.add_parser("interactions")
    gi = p_i.add_mutually_exclusive_group(required=True)
    gi.add_argument("--id", metavar="ID")
    gi.add_argument("--contact", metavar="CONTACT_ID")
    p_i.add_argument("--since", metavar="YYYY-MM-DD")
    p_i.add_argument("--limit", type=int, metavar="N")

    # follow_ups
    p_f = sub.add_parser("follow_ups")
    gf = p_f.add_mutually_exclusive_group(required=True)
    gf.add_argument("--id", metavar="ID")
    gf.add_argument("--contact", metavar="CONTACT_ID")
    gf.add_argument("--client", metavar="SLUG")
    p_f.add_argument("--status", metavar="STATUS")

    # meetings
    p_m = sub.add_parser("meetings")
    gm = p_m.add_mutually_exclusive_group(required=True)
    gm.add_argument("--granola-id", nargs="+", metavar="UUID")
    gm.add_argument("--id", metavar="ID")
    gm.add_argument("--since", metavar="YYYY-MM-DD")
    p_m.add_argument("--client", metavar="SLUG")

    # sent_messages
    p_s = sub.add_parser("sent_messages")
    gs = p_s.add_mutually_exclusive_group(required=True)
    gs.add_argument("--contact-email", metavar="ADDR")
    gs.add_argument("--subject-contains", metavar="KEYWORD")
    gs.add_argument("--thread-id", metavar="ID")
    p_s.add_argument("--since", metavar="YYYY-MM-DD")

    # received_messages
    p_r = sub.add_parser("received_messages")
    gr = p_r.add_mutually_exclusive_group(required=True)
    gr.add_argument("--contact-email", metavar="ADDR")
    gr.add_argument("--subject-contains", metavar="KEYWORD")
    gr.add_argument("--thread-id", metavar="ID")
    p_r.add_argument("--since", metavar="YYYY-MM-DD")

    # inbox_cache
    p_ic = sub.add_parser("inbox_cache")
    gic = p_ic.add_mutually_exclusive_group(required=True)
    gic.add_argument("--from-addr", metavar="ADDR")
    gic.add_argument("--thread-id", metavar="ID")
    p_ic.add_argument("--status", metavar="STATUS")

    return parser


HANDLERS = {
    "contacts": cmd_contacts,
    "interactions": cmd_interactions,
    "follow_ups": cmd_follow_ups,
    "meetings": cmd_meetings,
    "sent_messages": cmd_sent_messages,
    "received_messages": cmd_received_messages,
    "inbox_cache": cmd_inbox_cache,
}


def main():
    parser = build_parser()
    args = parser.parse_args()

    root = find_repo_root()
    if root is None:
        print("fatal: could not find repo root (no CLAUDE.md found)", file=sys.stderr)
        sys.exit(1)

    db_path = maybe_rebuild(root)

    if not db_path.is_file():
        print(f"fatal: crm.db not found at {db_path}", file=sys.stderr)
        sys.exit(1)

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    handler = HANDLERS.get(args.table)
    if handler is None:
        print(f"fatal: unknown table {args.table!r}", file=sys.stderr)
        sys.exit(1)

    handler(conn, args)
    conn.close()


if __name__ == "__main__":
    main()
