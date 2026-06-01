---
name: {client}-os
description: "L1 router for {client}-os, the {client} engagement workspace on the agency-issued laptop. Routes {client} client tasks, meeting capture, writing, and decisions to the right module."
---

# {client}-os router

This is the always-loaded L1 router. Use it to find the right module for any request.

## Quick routing

| Request type | Read first | Skill |
|---|---|---|
| {client} client work | `client/CLAUDE.md`, `client/TASKS.md` | — |
| Drafting any communication | `identity/voice.md` | `/writing-style` |
| After a meeting (transcript capture) | `client/CLAUDE.md` "Transcripts" section | (Granola MCP + Write tool) |
| Add or complete a task | `client/TASKS.md` | `/task-management` |
| Annotate a markdown doc | the doc with `<!-- @... -->` blocks | `/interactive-document` |
| Convert a Word doc to markdown | the .docx file | `/docx-to-markdown` |
| Convert a PDF to markdown | the .pdf file | `/pdf-to-markdown` |
| Convert markdown to .docx | the .md file | `/md-to-docx` |
| Diagram or visual | `library/` analogs do not exist here — go directly | `/diagram` |
| Capture a debug report | the failed session | `/debug-report` |
| Write a structured commit | staged changes | `/git-commit` |
| Save / resume a session | `~/.claude/plans/` | `/session-transfer` |
| Find a skill | — | `/find-skills` |
| Create or modify a skill | — | `/skill-creator` |

## Module map

- **`client/`** — All {client} engagement context (CLAUDE.md, TASKS.md, voice.md, contacts.jsonl, outbox.jsonl, transcripts/, workspace/)
- **`identity/`** — `voice.md` only
- **`knowledge/`** — `decisions/`, `research/`, `debug/`
- **`memory/`** — Episodic memory grown on this laptop
- **`inbox/`** — File landing zone for unrouted items
- **`agents/scripts/`** — Vendored utilities + shared venv
- **`.agents/skills/`** and **`.claude/skills/`** — Vendored skill copies

## Available MCPs

**Only Granola.** Google MCPs are unavailable here — see `AGENT.md` §3.

## When in doubt

1. Load `AGENT.md` for the full decision table.
2. Load `CLAUDE.md` for the core rules.
3. Ask {user}.
