# {client}-os

{user}'s {client} engagement workspace, scoped for the agency-issued laptop. A trimmed fork of `consulting-os` containing only what's needed for the {client} subcontract.

This is not a codebase. It's a structured knowledge system. Every file is designed to be read by an LLM.

## Scope

Subcontracting through the partner agency ({agency}) on the {client} engagement. Evaluation of the client's core system and processes. Work happens on the agency-issued laptop, which is bound to a Microsoft identity with no Google MCP pathway. Only Granola is connected.

## Module map

| Directory | Purpose |
|-----------|---------|
| `client/` | The {client} engagement — CLAUDE.md, TASKS.md, voice.md, contacts.jsonl, outbox.jsonl, transcripts/, workspace/ |
| `identity/` | Only `voice.md` (writing style) — no bios, no brand assets |
| `knowledge/` | `decisions/`, `research/`, `debug/` — populated agency-side |
| `memory/` | Episodic memory grown agency-side |
| `inbox/` | File landing zone |
| `agents/scripts/` | Vendored utilities + shared `.venv/` |
| `.agents/skills/` and `.claude/skills/` | Vendored skill copies (no symlinks) |

## File format conventions

- **JSONL** (`.jsonl`): Append-only logs. Every file starts with a schema header: `{"_schema": "name", "_version": "X.Y", "_description": "..."}`. Never delete entries — archive with `"status": "archived"`.
- **YAML** (`.yaml`): Hierarchical configuration.
- **Markdown** (`.md`): Narrative content, instructions, templates.

## Core rules

1. **JSONL is append-only.** Archive entries with status field. Never delete rows. `client/contacts.jsonl` and `client/outbox.jsonl` are protected by `guard-append-only.py` — direct Edit/Write is blocked; use `agents/scripts/append_jsonl.py`.
2. **Module isolation.** Load only what the task needs.
3. **Voice-first.** Read `identity/voice.md` (or the duplicate at `client/voice.md`) and invoke `/writing-style` before any drafting.
4. **Single source of truth.** Cross-reference between modules. Don't duplicate data.
5. **Lean schemas.** 8-10 essential fields per JSONL schema.
6. **File modifications use tools, not Bash.** Use Read/Edit/Write for file mods. Reserve Bash for read-only operations and external system calls (git, gh, MCP probes). `bash_safety_hook.py` enforces stage-safety on compound commands.
7. **Python conventions.** All Python runs in `agents/scripts/.venv/` via relative path. System `python3` is banned. Deps pinned in `agents/scripts/requirements.txt`.

## Connected tools

**Only Granola is connected on the agency laptop.** Google Workspace MCPs (Gmail, Calendar, Drive, Docs, Sheets) are unavailable because the agency identity is Microsoft-bound. Do not attempt to call them.

| Tool | MCP | Notes |
|------|-----|-------|
| Meeting notes | Granola MCP (`mcp__claude_ai_Granola__*` / `mcp__granola__*`) | Transcripts, queries across meetings |

If {user} asks for email, calendar, or Drive operations on this laptop, surface that those tools are unavailable here and route the work to consulting-os on his Mac.

## Writing style

Apply `/writing-style` when drafting, editing, or revising any content. Casual professional tone, short paragraphs, no AI slop. Full guide in `identity/voice.md` and `client/voice.md` (identical copies).

## Inline annotation syntax

{user} annotates markdown documents with HTML-comment blocks:
- `<!-- @verb: body -->` placed inline next to the passage
- `<!-- @verb[anchor: "start...end"]: body -->` for spans
- Verbs: `{email}`, `deeper`, `verify`, `rewrite`, `xref(path)`, `research`

Route to `/interactive-document` when you see open `<!-- @... -->` blocks.

## Git workflow

When preparing commit messages, use `git diff --stat` instead of `git diff` — the full diff can exceed context and gets persisted out of view.

## Key pointers

- **AGENT.md** — Decision table for {client}-scoped tasks
- **SKILL.md** — L1 module router
- **SETUP-AGENCY-LAPTOP.md** — One-time bootstrap checklist (run on first clone)
- **README.md** — Fork pointer, vending source, refresh procedure
