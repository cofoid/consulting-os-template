# consulting-os

{user}'s **Personal OS for AI Agents** — a Git-versioned repository of markdown, YAML, and JSONL that gives Claude persistent context across conversations. Built on the progressive-disclosure idea from Anthropic's Agent Skills / context-engineering guidance; the conventions that implement it locally live in [`reference/`](reference/).

This is not a codebase. It's a structured knowledge system. Every file is designed to be read by an LLM.

> **Template placeholders.** This repo ships as a template. Replace these tokens with your own values:
> `{user}` (your display name), `{email}` (your email local-part / annotation-verb handle, no spaces — e.g. `jane`), `{organization}` (your org's display name), `{org}` (short org slug, used in repo names and your primary email domain `{email}@{org}.com`), `{workspace}` (a secondary account/workspace), and `{client}` / `{agency}` / `{vendor}` (placeholder names in client-fork examples). <!-- personalize:keep — this note explains the tokens; personalize.py leaves this line literal. Delete the whole note after setup if you like. -->

## About {user}

Founder of **{organization}**. {one-line professional summary — what {user} does and who he helps}. Full background in `identity/`. Professional history (experience, projects, credentials) lives in `~/resume/` — load when needed for bios, proposals, or positioning.

## Module map

| Directory | Purpose |
|-----------|---------|
| `identity/` | Who {user} is, how he communicates (voice, brand, values, bios) |
| `clients/` | Per-client directories and engagement tracking. Each has `workspace/` symlink to OneDrive deliverables. |
| `coaching/` | Coaching engagements (one directory per coachee) |
| `knowledge/` | Personal knowledge base (bookmarks, learning, research) |
| `network/` | Relationship management (contacts, interactions, circles) |
| `operations/` | Productivity and goals (todos, OKRs, meetings, metrics) |
| `memory/` | Episodic memory and judgment (decisions, failures, heuristics) — NOT Claude Code auto-memory |
| `library/` | Writing and reference archive — ideas, drafts, published work, presales, white papers, prompts |
| `brand/` | Design system (color palette, logos, document specs, templates). Ships with a starter `color-palette.md`; logos/templates are yours to add. |
| `agents/` | Automation scripts |
| `.agents/skills/` | Forked Claude Code skills |

## File format conventions

- **JSONL** (`.jsonl`): Append-only logs. Every file starts with a schema header: `{"_schema": "name", "_version": "1.0", "_description": "..."}`. Never delete entries — archive with `"status": "archived"`.
- **YAML** (`.yaml`): Hierarchical configuration. Human-readable, supports comments.
- **Markdown** (`.md`): Narrative content, instructions, templates. LLM-native.

## Progressive disclosure

- **L1: SKILL.md** — Always loaded. Routes to the relevant module. (~50 tokens)
- **L2: [MODULE].md** — Loaded on-demand. Module-specific instructions. (< 100 lines each)
- **L3: Data files** — Loaded only when the task requires them.

Maximum **two hops** from routing file to any piece of data.

## Core rules

1. **JSONL is append-only.** Archive entries with status field. Never delete rows.
2. **Module isolation.** Load only what the task needs. Don't read the whole repo.
3. **Voice-first.** Read `identity/voice.md` before any content creation or communication drafting.
4. **Single source of truth.** Cross-reference between modules. Don't duplicate data.
5. **Schemas stay lean.** 8-10 essential fields per JSONL schema.
6. **See AGENT.md** for the full decision table and detailed behavioral rules.

## Writing style

Always apply `/writing-style` when drafting, editing, or revising written content. Quick summary: casual professional tone, short paragraphs, no AI slop. Full guide in `identity/voice.md`.

## Inline annotation syntax

{user} annotates markdown documents with HTML-comment blocks:
- `<!-- @verb: body -->` placed inline next to the passage (position is the anchor)
- `<!-- @verb[anchor: "start...end"]: body -->` for spans or non-adjacent references
- Verbs: `{email}`, `deeper`, `verify`, `rewrite`, `xref(path)`, `research` (omitted verb defaults to `{email}`)
- Resolved annotations are marked `@verb-resolved` and kept in the file as history

When you see open `<!-- @... -->` blocks in any doc {user} is working on, route to the `/interactive-document` skill. Do not silently answer annotations in chat — responses must land in the file.

## Workflow checklists

Skills declare load-bearing behavioral categories (drafting, external-write, email-search, biographical, orchestrator) via `checklists:` in SKILL.md frontmatter. Definitions in `reference/checklists/`. Enforcement details in AGENT.md §1.5.

## Connected tools

**Two MCPs touch email and calendar. They are bound to different accounts. Using the wrong one silently operates on the wrong mailbox.**

| MCP | Account | Use for |
|-----|---------|---------|
| `hardened-workspace` (`mcp__hardened-workspace__*`) | **{email}@{org}.com** (DEFAULT) | All email, calendar, Drive, Docs, Sheets |
| `Gmail` / `Google Calendar` (`mcp__claude_ai_Gmail__*`, `mcp__claude_ai_Google_Calendar__*`) | {email}@{workspace}.com | ONLY when explicitly working in {workspace} context |
| `Slack` (`mcp__slack__*`) | {email}@{workspace}.com ({workspace} workspace) | Slack channel history, message search, DMs. Used by `/weekly-update` for signal collection. |

**Default to `hardened-workspace` for everything.** If you're about to call a `mcp__claude_ai_Gmail__*` or `mcp__claude_ai_Google_Calendar__*` tool, stop and verify the task is specifically about the {workspace} account. When in doubt, use `hardened-workspace`.

- **Meeting notes:** Granola MCP — transcripts, queries across meetings
- **Google Drive/Docs/Sheets:** hardened-workspace MCP — search and read
- **Slack:** Slack MCP — channel history, message search, DMs ({workspace} workspace only)
- **Visual design:** Canva MCP (`mcp__claude_ai_Canva__*`) — branded design generation, editing, export. Run `/canva` skill.

See AGENT.md Section 4 for full tool reference and usage rules.

## External references

- **Professional history:** `~/resume/` (experience, projects, credentials, technologies)
- **Brand assets canonical home:** `brand/` (this repo)
- **Local design conventions:** [`reference/`](reference/) (`context-aware-skills.md`, `python-conventions.md`, `checklists/`)

## Git workflow

When preparing commit messages, use `git diff --stat` instead of `git diff`. The full diff in this repo regularly exceeds 100KB and gets persisted out of context, making it unreadable. `git diff --stat` (a summary of changed files and line counts) is sufficient for drafting accurate commit messages.

## Key pointers

- **AGENT.md** — Decision table mapping common requests to action sequences
- **SKILL.md** — Quick module router (always loaded)
- **README.md** — What this project is, the placeholder tokens, the module layout, and how to get started
- **SETUP.md** — First-run guide: fill tokens, init git, build the venv, connect tools (start here on a fresh clone)
