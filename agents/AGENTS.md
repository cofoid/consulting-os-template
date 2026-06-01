# Agents Module

This module contains automation scripts that operate on consulting-os data. Scripts are tools, not services — run them on-demand or as part of workflows defined in `AGENT.md`.

## What these scripts are

These are **reference implementations**, not turnkey tools. They illustrate the patterns this OS uses — reading JSONL by known path, scoring relationships, syncing external signal into local caches — but several are wired to the original author's accounts and need setup before they run. Read each script's docstring, then adapt. **See `SETUP.md` for what each script needs** (venv, credentials, MCP-issued tokens).

Two tiers (no third-party deps in the first; system Python works for all of it):

- **Stdlib, run as-is once the repo has data:** e.g. `weekly_review.py`, `append_jsonl.py`. No setup beyond having JSONL data to read.
- **Stdlib, but need `crm.db` built first:** `db_query.py`, `stale_contacts.py`, `vend_client_tasks.py`, and the follow-up/relationship readers. `crm.db` is a derived SQLite index (gitignored, absent on a fresh clone) — build it once with `python3 agents/scripts/rebuild_crm_db.py`, then these run. They exit with a "crm.db not found (run rebuild_crm_db.py)" hint if it's missing.
- **Externally-wired (need the venv + credentials):** the `sync_*` scripts (Google Workspace / Granola), `relationship_health.py`, `assemble_email_context.py`, etc. These import third-party libraries pinned in `requirements.txt` and read OAuth/API credentials from the OS keyring or `~/.config`. They `sys.exit` with a clear message when a credential is missing.

> See `agents/scripts/` for the full set; each has a docstring explaining its purpose and exit codes.

## File Inventory

| Script | Purpose | Tier |
|--------|---------|------|
| `scripts/weekly_review.py` | Reads metrics, todos, and goals; generates a weekly summary | stdlib |
| `scripts/stale_contacts.py` | Cross-references contacts, interactions, and circles; flags stale relationships | needs `crm.db` |
| `scripts/append_jsonl.py` | Schema-validating append to any JSONL data file (the canonical write path) | stdlib |
| `scripts/sync_calendar.py` | Fetches Google Calendar events into `operations/upcoming-events.jsonl` | venv + creds |

> Representative sample. The full list is in `agents/scripts/`.

## Conventions

- **Read from known paths.** Scripts reference files within consulting-os using relative paths from the repo root.
- **Output structured text to stdout** unless the script's documented purpose is writing a file or cache (the `sync_*` scripts write caches; that's their job and it's stated in their docstrings).
- **Side effects are documented.** A script that writes files, caches, or reaches an external API says so in its docstring and CLI help. Don't assume read-only.
- **Degrade on missing local data, where it makes sense.** Most readers treat a missing JSONL file as empty input and produce empty results, not crashes. A few scripts whose whole job is one input file (`todays_agenda.py` → `upcoming-events.jsonl`, `triage_preflight.py` → `triage-queue.jsonl`, `inbox_triage_preflight.py` → `inbox-cache.jsonl`) instead exit with a setup hint when that file is absent — and several of those inputs are sync-generated caches that don't ship, so they'll be missing until you run the relevant sync. Missing *credentials* are likewise a hard exit with a hint — that's intentional.

## Usage

Run scripts from the consulting-os root. Stdlib-only scripts work with system Python; externally-wired scripts use the shared venv (see `SETUP.md` and AGENT.md §6):

```bash
# stdlib-only
python3 agents/scripts/weekly_review.py

# externally-wired (venv)
agents/scripts/.venv/bin/python3 agents/scripts/sync_calendar.py
```

## Instructions

- **Scripts are tools, not services.** They run, produce output, and exit.
- **Don't over-automate.** If a task requires judgment, keep it manual. Scripts handle the data gathering and formatting; {user} makes the decisions.
- **New scripts** follow the same conventions: single file, side effects documented in the docstring, structured stdout output, graceful failure on missing local data. Third-party deps get pinned in `requirements.txt` (never `pip install` without a pin — see `reference/python-conventions.md`).
- **Test with real data** before relying on output. Schemas evolve — scripts should validate the data they read.
- **Cross-module references** are documented in `AGENT.md` (the top-level behavioral contract). Check there for how scripts fit into larger workflows.
