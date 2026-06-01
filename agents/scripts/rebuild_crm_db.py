#!/usr/bin/env python3
"""Rebuild network/crm.db from JSONL source files.

Creates SQLite tables for contacts, interactions, follow-ups, meetings,
granola_cache, sent_messages, received_messages, and inbox_cache with
FTS5 full-text search indexes. Drops and recreates everything on each run.

Usage: python3 agents/scripts/rebuild_crm_db.py
"""
import json
import sqlite3
from pathlib import Path


def find_repo_root():
    """Walk up from script location looking for CLAUDE.md."""
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def read_jsonl(path):
    """Read a JSONL file, skipping schema headers and blank lines."""
    if not path.is_file():
        return []
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not obj.get("_schema"):
                rows.append(obj)
    return rows


def materialize(rows, key="id"):
    """Last entry per ID wins — returns dict keyed by ID."""
    out = {}
    for row in rows:
        k = row.get(key)
        if k:
            out[k] = row
    return out


def js(val):
    """Serialize lists/dicts to JSON string; pass scalars through."""
    if isinstance(val, (list, dict)):
        return json.dumps(val)
    return val


def main():
    root = find_repo_root()
    if not root:
        print("Error: could not find repo root (no CLAUDE.md found).")
        return

    network = root / "network"
    ops = root / "operations"
    db_path = network / "crm.db"

    # --- Load all source files ---
    contacts_raw = read_jsonl(network / "contacts.jsonl")
    interactions_raw = read_jsonl(network / "interactions.jsonl")
    follow_ups_raw = read_jsonl(network / "follow-ups.jsonl")
    meetings_raw = read_jsonl(ops / "meetings.jsonl")
    granola_cache_raw = read_jsonl(ops / "granola-cache.jsonl")
    sent_raw = read_jsonl(ops / "sent-messages.jsonl")
    received_raw = read_jsonl(ops / "received-messages.jsonl")
    inbox_raw = read_jsonl(ops / "inbox-cache.jsonl")

    # Materialize files with superseding rows (last-row-wins)
    contacts = list(materialize(contacts_raw).values())
    follow_ups = list(materialize(follow_ups_raw).values())
    meetings = list(materialize(meetings_raw).values())
    granola_cache = list(materialize(granola_cache_raw, key="granola_id").values())
    inbox_cache = list(materialize(inbox_raw).values())
    # append-only (each row is unique): keep all
    interactions = interactions_raw
    sent_messages = sent_raw
    received_messages = received_raw

    # Full rebuild: drop existing db
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL;")

    # ------------------------------------------------------------------ #
    # CRM tables                                                           #
    # ------------------------------------------------------------------ #

    conn.execute("""
        CREATE TABLE contacts (
            id TEXT PRIMARY KEY,
            name TEXT,
            role TEXT,
            organization TEXT,
            email TEXT,
            relationship_type TEXT,
            how_met TEXT,
            last_contact TEXT,
            can_help_with TEXT,
            notes TEXT,
            tier TEXT,
            cadence TEXT,
            linkedin_url TEXT,
            phone TEXT,
            tags TEXT
        )
    """)
    for c in contacts:
        conn.execute(
            "INSERT OR REPLACE INTO contacts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                c.get("id"), c.get("name"), c.get("role"), c.get("organization"),
                c.get("email"), c.get("relationship_type"), c.get("how_met"),
                c.get("last_contact"), js(c.get("can_help_with")), c.get("notes"),
                c.get("tier"), c.get("cadence"), c.get("linkedin_url"),
                c.get("phone"), js(c.get("tags")),
            ),
        )

    conn.execute("""
        CREATE TABLE interactions (
            id TEXT PRIMARY KEY,
            contact_id TEXT,
            date TEXT,
            type TEXT,
            context TEXT,
            follow_up TEXT,
            status TEXT,
            source TEXT,
            follow_up_id TEXT,
            creates_follow_up TEXT
        )
    """)
    for i in interactions:
        conn.execute(
            "INSERT OR REPLACE INTO interactions VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                i.get("id"), i.get("contact_id"), i.get("date"), i.get("type"),
                i.get("context"), i.get("follow_up"), i.get("status"),
                i.get("source"), i.get("follow_up_id"), i.get("creates_follow_up"),
            ),
        )

    conn.execute("""
        CREATE TABLE follow_ups (
            id TEXT PRIMARY KEY,
            contact_id TEXT,
            client TEXT,
            type TEXT,
            description TEXT,
            due_date TEXT,
            anchor_date TEXT,
            status TEXT,
            priority TEXT,
            created_date TEXT,
            created_from TEXT,
            completed_date TEXT,
            completed_by TEXT,
            deferred_to TEXT,
            notes TEXT,
            excluded_signals TEXT
        )
    """)
    for f in follow_ups:
        conn.execute(
            "INSERT OR REPLACE INTO follow_ups VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                f.get("id"), f.get("contact_id"), f.get("client"),
                f.get("type"), f.get("description"),
                f.get("due_date"), f.get("anchor_date"), f.get("status"),
                f.get("priority"), f.get("created_date"), f.get("created_from"),
                f.get("completed_date"), f.get("completed_by"),
                f.get("deferred_to"), f.get("notes"),
                js(f.get("excluded_signals")),
            ),
        )

    # ------------------------------------------------------------------ #
    # Operations tables                                                    #
    # ------------------------------------------------------------------ #

    conn.execute("""
        CREATE TABLE meetings (
            id TEXT PRIMARY KEY,
            granola_id TEXT,
            date TEXT,
            time TEXT,
            title TEXT,
            client TEXT,
            type TEXT,
            summary TEXT,
            key_topics TEXT,
            decisions TEXT,
            action_items TEXT,
            notes TEXT,
            engagement_signals TEXT,
            attendees TEXT
        )
    """)
    for m in meetings:
        conn.execute(
            "INSERT OR REPLACE INTO meetings VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                m.get("id"), m.get("granola_id"), m.get("date"), m.get("time"),
                m.get("title"), m.get("client"), m.get("type"), m.get("summary"),
                js(m.get("key_topics")), js(m.get("decisions")),
                js(m.get("action_items")), js(m.get("notes")),
                js(m.get("engagement_signals")), js(m.get("attendees")),
            ),
        )

    conn.execute("""
        CREATE TABLE granola_cache (
            granola_id TEXT PRIMARY KEY,
            status TEXT,
            date TEXT,
            time TEXT,
            title TEXT,
            transcript_path TEXT,
            client_transcript_path TEXT,
            _phase TEXT
        )
    """)
    for g in granola_cache:
        conn.execute(
            "INSERT OR REPLACE INTO granola_cache VALUES (?,?,?,?,?,?,?,?)",
            (
                g.get("granola_id"), g.get("status"), g.get("date"), g.get("time"),
                g.get("title"), g.get("transcript_path"),
                g.get("client_transcript_path"), g.get("_phase"),
            ),
        )

    conn.execute("""
        CREATE TABLE sent_messages (
            message_id TEXT PRIMARY KEY,
            thread_id TEXT,
            date TEXT,
            to_addrs TEXT,
            cc_addrs TEXT,
            subject TEXT,
            snippet TEXT,
            labels TEXT
        )
    """)
    for s in sent_messages:
        conn.execute(
            "INSERT OR REPLACE INTO sent_messages VALUES (?,?,?,?,?,?,?,?)",
            (
                s.get("message_id"), s.get("thread_id"), s.get("date"),
                js(s.get("to")), js(s.get("cc")),
                s.get("subject"), s.get("snippet"), js(s.get("labels")),
            ),
        )

    conn.execute("""
        CREATE TABLE received_messages (
            message_id TEXT PRIMARY KEY,
            thread_id TEXT,
            date TEXT,
            from_addr TEXT,
            subject TEXT,
            snippet TEXT,
            labels TEXT
        )
    """)
    for r in received_messages:
        conn.execute(
            "INSERT OR REPLACE INTO received_messages VALUES (?,?,?,?,?,?,?)",
            (
                r.get("message_id"), r.get("thread_id"), r.get("date"),
                js(r.get("from")), r.get("subject"), r.get("snippet"),
                js(r.get("labels")),
            ),
        )

    conn.execute("""
        CREATE TABLE inbox_cache (
            id TEXT PRIMARY KEY,
            thread_id TEXT,
            from_addr TEXT,
            subject TEXT,
            snippet TEXT,
            date TEXT,
            labels TEXT,
            unread INTEGER,
            status TEXT
        )
    """)
    for ic in inbox_cache:
        conn.execute(
            "INSERT OR REPLACE INTO inbox_cache VALUES (?,?,?,?,?,?,?,?,?)",
            (
                ic.get("id"), ic.get("thread_id"), js(ic.get("from")),
                ic.get("subject"), ic.get("snippet"), ic.get("date"),
                js(ic.get("labels")), 1 if ic.get("unread") else 0,
                ic.get("status"),
            ),
        )

    # ------------------------------------------------------------------ #
    # FTS5 indexes                                                         #
    # ------------------------------------------------------------------ #

    conn.execute("""
        CREATE VIRTUAL TABLE contacts_fts USING fts5(
            name, organization, role, notes, tags,
            content='contacts', content_rowid='rowid'
        )
    """)
    conn.execute(
        "INSERT INTO contacts_fts(rowid, name, organization, role, notes, tags) "
        "SELECT rowid, name, organization, role, notes, tags FROM contacts"
    )

    conn.execute("""
        CREATE VIRTUAL TABLE interactions_fts USING fts5(
            context, content='interactions', content_rowid='rowid'
        )
    """)
    conn.execute(
        "INSERT INTO interactions_fts(rowid, context) "
        "SELECT rowid, context FROM interactions"
    )

    conn.execute("""
        CREATE VIRTUAL TABLE sent_messages_fts USING fts5(
            subject, content='sent_messages', content_rowid='rowid'
        )
    """)
    conn.execute(
        "INSERT INTO sent_messages_fts(rowid, subject) "
        "SELECT rowid, subject FROM sent_messages"
    )

    conn.execute("""
        CREATE VIRTUAL TABLE received_messages_fts USING fts5(
            subject, content='received_messages', content_rowid='rowid'
        )
    """)
    conn.execute(
        "INSERT INTO received_messages_fts(rowid, subject) "
        "SELECT rowid, subject FROM received_messages"
    )

    # ------------------------------------------------------------------ #
    # Views                                                                #
    # ------------------------------------------------------------------ #

    conn.execute("""
        CREATE VIEW contact_last_interaction AS
        SELECT
            c.*,
            li.last_interaction_date
        FROM contacts c
        LEFT JOIN (
            SELECT contact_id, MAX(date) AS last_interaction_date
            FROM interactions
            GROUP BY contact_id
        ) li ON c.id = li.contact_id
    """)

    conn.commit()
    conn.close()

    print(
        f"Rebuilt crm.db: {len(contacts)} contacts, {len(interactions)} interactions, "
        f"{len(follow_ups)} follow-ups, {len(meetings)} meetings, "
        f"{len(granola_cache)} granola_cache, {len(sent_messages)} sent_messages, "
        f"{len(received_messages)} received_messages, {len(inbox_cache)} inbox_cache"
    )


if __name__ == "__main__":
    main()
