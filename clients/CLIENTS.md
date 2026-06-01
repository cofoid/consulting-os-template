# Clients Module

Per-client engagement workspaces plus a registry that maps clients to their signals (email domains, calendar keywords, contacts).

| File / Directory | Purpose |
|------------------|---------|
| `registry.jsonl` | One row per client: id, name, status, engagement_type, email_domains, calendar_keywords, task_tags |
| `proposals/` | Prior proposals and SOWs, kept as reference examples for drafting new ones |
| `_template/` | Template for a new client workspace (`CLAUDE.md.template`) |
| `{client-id}/` | A client's workspace — CLAUDE.md, TASKS.md (generated), workspace/, transcripts/, outbox.jsonl |

## Creating a new client

1. Copy `_template/` to a new `{client-id}/` directory.
2. Add a row to `registry.jsonl` with the client's email domains and calendar keywords so meeting/mileage/triage skills can route automatically.
3. Fill in the engagement context in the client's `CLAUDE.md`.

## Conventions

- **`registry.jsonl` is append-only.** Update a client by appending a new row with the same `id` (last-row-wins materialization); archive with `"status": "archived"`.
- **Client workspaces are isolated.** A client-folder agent writes only within its own directory and signals consulting-os via its `outbox.jsonl`.
- **`workspace/`** typically symlinks to cloud-storage deliverables and is gitignored.
- For a fully self-contained single-client fork (e.g. an agency-issued laptop with a different identity), `agents/scripts/templates/` holds reference templates (`client-os-*`) showing how that fork is structured — CLAUDE.md, SKILL.md, settings, a guard hook, and a meeting-ingestion skill. Copy and adapt them by hand for the fork you need.
