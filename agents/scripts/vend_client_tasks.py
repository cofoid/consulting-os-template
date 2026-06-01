#!/usr/bin/env python3
"""Generate per-client TASKS.md from network/follow-ups.jsonl via crm.db.

For each client in clients/registry.jsonl with a `directory`, query crm.db
for pending/active and recently-completed follow-ups and write a fresh
TASKS.md to clients/{directory}/TASKS.md.

The output is marked GENERATED in a header comment. If an existing TASKS.md
does NOT have the GENERATED marker, it's backed up to
`TASKS.md.manual-backup-YYYY-MM-DD` before being overwritten (one-shot
migration safety net — {user} can mine the backup for items to convert via
inbox CRUD).

Idempotent: if regenerated content is byte-identical to existing, no write
(preserves mtime).

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/vend_client_tasks.py
    agents/scripts/.venv/bin/python3 agents/scripts/vend_client_tasks.py --dry-run
"""
import argparse
import json
import sqlite3
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

DONE_WINDOW_DAYS = 30
GENERATED_MARKER = "<!-- GENERATED FROM network/follow-ups.jsonl"
PRIORITY_ORDER = {"P1": 0, "P2": 1, "P3": 2, None: 9, "": 9}


def find_repo_root():
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def maybe_rebuild(root: Path) -> Path:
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


VEND_STATUSES = {"active", "prospect"}


def load_registry(root: Path):
    """Return list of {id, name, directory} for vendable clients.

    Vendable = has a directory AND status in {active, prospect}. Inactive
    clients are skipped — no point generating empty TASKS.md for them.
    """
    path = root / "clients" / "registry.jsonl"
    out = []
    if not path.is_file():
        return out
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if r.get("_schema"):
                continue
            if r.get("directory") and r.get("id") and r.get("status") in VEND_STATUSES:
                out.append({"id": r["id"], "name": r.get("name") or r["id"], "directory": r["directory"]})
    return out


def query_fus(conn, client_id, today):
    """Return (active_rows, done_rows) for one client."""
    active = list(conn.execute(
        "SELECT * FROM follow_ups WHERE client = ? AND status IN ('pending', 'active') "
        "ORDER BY due_date ASC, id ASC",
        (client_id,),
    ))
    done_cutoff = (today - timedelta(days=DONE_WINDOW_DAYS)).isoformat()
    done = list(conn.execute(
        "SELECT * FROM follow_ups WHERE client = ? AND status = 'completed' "
        "AND completed_date >= ? ORDER BY completed_date DESC, id ASC",
        (client_id, done_cutoff),
    ))
    return active, done


def truncate(s, n):
    if s is None:
        return ""
    s = str(s).strip()
    if len(s) <= n:
        return s
    return s[: n - 1].rstrip() + "…"


def render_active_line(row):
    pri = row["priority"] or "—"
    desc = truncate(row["description"], 200)
    due = row["due_date"] or "no due date"
    notes = truncate(row["notes"], 160)
    contact = row["contact_id"] or "—"
    line = f"- [ ] **{pri}: {desc}** — due {due} · contact: {contact} · `{row['id']}`"
    if notes:
        line += f"\n  _{notes}_"
    return line


def render_done_line(row):
    desc = truncate(row["description"], 200)
    completed = row["completed_date"] or "—"
    return f"- [x] ~~{desc}~~ (completed {completed}, `{row['id']}`)"


def render_tasks_md(client, active, done, today):
    name = client["name"]
    header = (
        f"{GENERATED_MARKER} ON {today.isoformat()} by vend_client_tasks.py\n"
        f"     DO NOT EDIT MANUALLY. To CRUD tasks: drop a markdown file in inbox/ "
        f"(processed by /process-inbox) or write to outbox.jsonl from this client agent.\n"
        f"     Source of truth: network/follow-ups.jsonl filtered to client={client['id']}. "
        f"Live query: agents/scripts/.venv/bin/python3 agents/scripts/db_query.py "
        f"follow_ups --client {client['id']} --status pending -->\n\n"
    )
    body = f"# {name} Tasks\n\n## Active\n\n"
    if active:
        # Group by priority (P1 first), then due_date within
        sorted_active = sorted(
            active,
            key=lambda r: (PRIORITY_ORDER.get(r["priority"], 9), r["due_date"] or "9999-99-99", r["id"]),
        )
        body += "\n".join(render_active_line(r) for r in sorted_active)
    else:
        body += "_No active tasks._"
    body += f"\n\n## Done (last {DONE_WINDOW_DAYS} days)\n\n"
    if done:
        body += "\n".join(render_done_line(r) for r in done)
    else:
        body += "_None._"
    body += "\n"
    return header + body


def existing_is_manual(path: Path) -> bool:
    """True if the existing TASKS.md is hand-written (no GENERATED marker)."""
    if not path.is_file():
        return False
    try:
        head = path.read_text(errors="replace")[:500]
    except OSError:
        return False
    return GENERATED_MARKER not in head


def main():
    parser = argparse.ArgumentParser(description="Generate per-client TASKS.md from crm.db.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Compute and report; do not write files.")
    args = parser.parse_args()

    root = find_repo_root()
    if root is None:
        print("fatal: could not find repo root", file=sys.stderr)
        sys.exit(1)

    db_path = maybe_rebuild(root)
    if not db_path.is_file():
        print(f"fatal: crm.db not found at {db_path}", file=sys.stderr)
        sys.exit(1)

    today = date.today()
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row

    clients = load_registry(root)
    if not clients:
        print("no clients with directories in registry", file=sys.stderr)
        sys.exit(0)

    # Detect unresolved FUs (client IS NULL) whose contact org matches a registry name
    unresolved_flags = []
    name_to_id = {c["name"].lower(): c["id"] for c in clients}
    unresolved = conn.execute(
        "SELECT fu.id, fu.description, c.organization "
        "FROM follow_ups fu LEFT JOIN contacts c ON fu.contact_id = c.id "
        "WHERE fu.client IS NULL AND fu.status IN ('pending', 'active')"
    ).fetchall()
    for row in unresolved:
        org = (row["organization"] or "").strip().lower()
        if not org:
            continue
        for name_l, cid in name_to_id.items():
            if name_l and name_l in org:
                unresolved_flags.append((row["id"], row["description"], cid))
                break

    written = skipped = backed_up = 0
    for client in clients:
        active, done = query_fus(conn, client["id"], today)
        new_content = render_tasks_md(client, active, done, today)
        target = root / "clients" / client["directory"].rstrip("/") / "TASKS.md"
        target.parent.mkdir(parents=True, exist_ok=True)

        if target.is_file() and target.read_text(errors="replace") == new_content:
            skipped += 1
            print(f"  {client['id']}: unchanged ({len(active)} active, {len(done)} done)", file=sys.stderr)
            continue

        if existing_is_manual(target) and not args.dry_run:
            backup = target.with_name(f"TASKS.md.manual-backup-{today.isoformat()}")
            if not backup.exists():
                backup.write_bytes(target.read_bytes())
                backed_up += 1
                print(f"  {client['id']}: backed up manual TASKS.md → {backup.name}", file=sys.stderr)

        if args.dry_run:
            print(f"  {client['id']}: would write ({len(active)} active, {len(done)} done)", file=sys.stderr)
        else:
            target.write_text(new_content)
            written += 1
            print(f"  {client['id']}: wrote ({len(active)} active, {len(done)} done)", file=sys.stderr)

    print(
        f"\nvend_client_tasks: {written} written, {skipped} unchanged, "
        f"{backed_up} manual backups created",
        file=sys.stderr,
    )

    if unresolved_flags:
        print(
            f"\n⚠ {len(unresolved_flags)} unresolved FU(s) have a contact whose "
            f"organization matches a registry client name — consider backfilling:",
            file=sys.stderr,
        )
        for fu_id, desc, suggested in unresolved_flags[:20]:
            print(f"  {fu_id} → suggest client={suggested}: {truncate(desc, 80)}", file=sys.stderr)
        if len(unresolved_flags) > 20:
            print(f"  … and {len(unresolved_flags) - 20} more", file=sys.stderr)

    conn.close()


if __name__ == "__main__":
    main()
