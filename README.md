# Personal OS for AI Agents (template)

A Git-versioned **personal operating system for AI agents** — a structured repository of markdown, YAML, and JSONL that gives an AI assistant (Claude Code or any agentic tool) persistent, on-demand context about who you are and how you work.

This is **not a codebase**. It's a knowledge system. Every file is written to be read by an LLM. It's built on the **progressive-disclosure** idea from Anthropic's Agent Skills / context-engineering guidance: a tiny always-loaded router (`SKILL.md`) points to module instructions, which point to data — never more than two hops, never loading the whole repo at once. The conventions that implement it locally live in [`reference/`](reference/).

This repo is a **template**. It ships with the structure, conventions, instructions, and illustrative examples — but the personal data has been replaced with placeholders. Fill it with your own.

> **What to expect on first clone.** This is a knowledge structure your agent *reads*, not an app you *run*. There's no server, no build, no "start" command. Most modules ship **empty on purpose** — the structure, conventions, and instructions are the value; you add your data over time. So a fresh clone where "nothing happens" is working as intended: point your agent at it (via `CLAUDE.md` + `SKILL.md`) and the value shows up when you ask it to do real work. The Python scripts and tool integrations are an optional layer on top.

## Quick start

**Two ways to set up:**

- **Let your agent drive it.** Point your AI agent at [SETUP-AGENT.md](SETUP-AGENT.md) and say *"set this repo up for me."* It interviews you for your details, then runs the whole process, pausing only at the irreversible steps. Easiest path.
- **Do it yourself.** Follow [SETUP.md](SETUP.md), the full human first-run guide.

The short version of either:

1. **Replace the placeholder tokens** with your own values in one pass: `python3 agents/scripts/personalize.py` (previews; add `--apply` to write). Tokens are listed below.
2. **Initialize git:** `git init && git add -A && git commit -m "personalize"`.
3. **Run the setup prompts.** Several files (`identity/values.yaml`, `identity/voice.md`, `identity/brand.md`, `knowledge/learning.yaml`, `memory/heuristics.yaml`, `operations/goals.yaml`, and the other `identity/` files) contain an interactive interview prompt at the top. Hand each to your agent and answer the questions — it fills the file in your words.
4. **Start small.** Fill in `identity/` first (who you are, your voice), then add real contacts, clients, and goals as you go. Empty modules are fine; the structure is the value.
5. **Point your agent at it.** In Claude Code, the always-loaded `CLAUDE.md` + `SKILL.md` route requests to the right module.

The scripts, tool integrations, and scheduled syncs are an **optional layer** — see SETUP.md steps 4–6.

## Placeholder tokens

Replace these everywhere they appear:

| Token | Meaning |
|-------|---------|
| `{user}` | Your display name (e.g. `Jane Doe`) |
| `{email}` | Your email local-part / annotation-verb handle — **no spaces** (e.g. `jane` in `jane@acme.com`) |
| `{organization}` | Your organization's display name |
| `{org}` | Short org slug — used in repo names and your primary email domain `{email}@{org}.com` |
| `{workspace}` | A secondary account/workspace (if you have one) |
| `{client}` / `{agency}` / `{vendor}` / `{coachee}` | Placeholder names used in client- and coaching-fork examples |

## Module map

| Directory | Purpose | Module file |
|-----------|---------|-------------|
| `identity/` | Who you are — voice, brand, values, bios | `IDENTITY.md` |
| `clients/` | Per-client engagement workspaces + registry | `CLIENTS.md` |
| `coaching/` | Coaching/mentorship engagements | `COACHING.md` |
| `knowledge/` | Bookmarks, learning, research, decisions, debug, friction | `KNOWLEDGE.md` |
| `network/` | Contacts, interactions, follow-ups, relationship tiers | `NETWORK.md` |
| `operations/` | Todos, goals, reviews, meetings, metrics, mileage | `OPERATIONS.md` |
| `memory/` | Episodic memory and judgment — decisions, failures, experiences, heuristics | `MEMORY.md` |
| `library/` | Writing archive — ideas, drafts, published work, prompts | `LIBRARY.md` |
| `brand/` | Design system — logos, palette, templates | `BRAND.md` |
| `agents/` | Automation scripts | `AGENTS.md` |
| `inbox/` | Drop zone for unrouted files | — |
| `reference/` | Framework docs, checklists, conventions | — |

## File-format conventions

- **JSONL** (`.jsonl`) — Append-only logs. Line 1 is a load-bearing `_schema` header. Never delete rows; archive with a `status` field. Many `.jsonl` files here ship as **schema-header only** — the structure is defined, the data is yours to add.
- **YAML** (`.yaml`) — Hierarchical config, human-readable, supports comments.
- **Markdown** (`.md`) — Narrative content, instructions, templates.

## Key files

- **`CLAUDE.md`** — Always-loaded project instructions (the entry point).
- **`SKILL.md`** — One-screen module router.
- **`AGENT.md`** — Decision table mapping common requests to action sequences.

## Skills

The instructions reference agent skills by name (e.g. `/writing-style`). Four ship sanitized in `.agents/skills/` — the two orchestrators that run the OS day to day (`executive-assistant`, `product-director`) plus `writing-style` and `interactive-document`. The rest are referenced but not bundled; the orchestrators fall back gracefully when a dependency isn't installed. See [`.agents/skills/README.md`](.agents/skills/README.md) for the full list and how to install them.

## A note on the automation scripts

`agents/scripts/` contains real working scripts (contact lookup, follow-up reconciliation, mileage, sync jobs, etc.). They come in two tiers: **stdlib-only** scripts that run as-is, and **externally-wired** ones (Granola, Gmail/Google Workspace, GitHub) that need credentials you supply. Treat the wired ones as **reference implementations** — useful patterns to adapt, not turnkey tools. Each is a self-contained file with a docstring explaining what it does. See [SETUP.md](SETUP.md) and [agents/AGENTS.md](agents/AGENTS.md) for what each needs.

## License

MIT — see [LICENSE](LICENSE). Use it, fork it, make it your own.

Portions of this repository were drafted with AI assistance and curated, structured, and edited by the author. Released under MIT — use freely.
