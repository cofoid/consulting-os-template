# Agent Setup Runbook

**You are an AI agent setting up this template for its new owner.** The human just
cloned this repo and pointed you here. Your job: turn this generic template into
*their* personal OS, working interactively.

This runbook is the agent-facing companion to [SETUP.md](SETUP.md) (the human guide).
Where this file says "see SETUP.md §N," that section is the canonical source — read it,
don't re-derive it. Do not duplicate its commands from memory; the repo is the source
of truth.

## How to run this

Work in two stages:

1. **Interview first.** Gather *all* the answers you need in one conversation up front
   (Phase 0). Don't start writing files until you have them.
2. **Then execute** Phases 1–8 in order, mostly autonomously. Stop and confirm only at
   the three **irreversible gates** flagged with ⛔ below — everything else you can do
   straight through and report at the end.

Use the Read/Edit/Write tools for file changes (per `AGENT.md` Rule 8 — not Bash
heredocs). Use Bash only for the commands this runbook explicitly calls for (the
personalize script, git, the venv build).

> **Scope check.** Steps 1–4 produce a working, guard-railed OS — that's the goal of a
> first setup. Steps 5–8 (skills, scripts, tool credentials, scheduled syncs) are
> optional infrastructure; offer them, but don't insist. Many users want only 1–4 on
> day one.

---

## Phase 0 — Interview (gather everything, write nothing)

Ask the user for the following in one pass. Confirm the placeholder values back to them
before you proceed, because Phase 1 writes them everywhere.

**Required — the placeholder tokens** (see the table in [README.md](README.md#placeholder-tokens)):

- `{user}` — their display name (e.g. "Jane Doe")
- `{email}` — their email local-part / annotation-verb handle, **no spaces** (e.g. "jane"). This is distinct from `{user}`: it becomes the email address local-part *and* the `/interactive-document` annotation verb, so a space here silently breaks Google auth and annotations.
- `{org}` — short org slug; also the domain in their primary email `{email}@{org}.com`
- `{organization}` — org display name (e.g. "Acme Consulting")

**Optional tokens** (have sensible defaults — only ask if they volunteer them):

- `{workspace}` — a secondary account/workspace slug
- `{client}` / `{agency}` / `{vendor}` / `{coachee}` — illustrative names used only in
  example/fork files

**Scope questions** (decide how far this setup run goes):

- Do they want just a working OS (Phases 1–4), or also the optional layers
  (skills / scripts / tool connections — Phases 5–8)?
- Which identity files do they want to fill *now* vs. leave as templates? (Phase 3.
  `identity/voice.md` is the highest-leverage one — recommend it.)
- Are they on macOS? (Phase 8 scheduled syncs are macOS-only.)

Once you have the three required tokens and a sense of scope, proceed.

---

## Phase 1 — Personalize the tokens  ⛔ (irreversible write)

See [SETUP.md §1](SETUP.md). The bundled script does this in one pass:

1. **Preview first** (writes nothing). Run the personalize script in dry-run with the
   user's values and show them the summary of how many occurrences in how many files
   will change.
2. ⛔ **Gate:** confirm the values and the scope with the user before applying.
3. **Apply** by re-running with `--apply`.

Exact commands and flags are in [SETUP.md §1](SETUP.md) and the script's own `--help`
([agents/scripts/personalize.py](agents/scripts/personalize.py)). The script is
idempotent and skips `agents/scripts/templates/` and itself — don't try to personalize
those by hand.

After applying, spot-check: grep for any remaining `{user}`/`{org}`/`{organization}`
tokens outside `agents/scripts/templates/` and `personalize.py`. There should be none.

---

## Phase 2 — Initialize git  ⛔ (only if not already a repo)

See [SETUP.md §2](SETUP.md).

- First check whether this is already a git repo (`git rev-parse --git-dir`). If it is,
  **do not re-init** — just note it and move on.
- ⛔ **Gate:** if it's *not* a repo, confirm with the user, then `git init` and make the
  first commit. A clean first commit *after* Phase 1 ensures the generic template tokens
  (and anything the user is replacing) never sit in history.

---

## Phase 3 — Fill in who they are (interactive, per file)

See [SETUP.md §3](SETUP.md) for the file list. Several files carry an
`INTERACTIVE SETUP PROMPT` block at the top — an interview script written for you to run.
For each file the user chose in Phase 0:

1. Read the file's `INTERACTIVE SETUP PROMPT` block.
2. Run that interview with the user.
3. Write their answers into the file, replacing the generic example content. Keep the
   structural scaffolding and any broadly-applicable craft guidance; replace only the
   personal parts.

Files with embedded interview prompts: `identity/voice.md`, `identity/values.yaml`,
`identity/brand.md`, `identity/value-statement.md`, `identity/biography.md`,
`identity/bio-variants.md`, `operations/goals.yaml`, `memory/heuristics.yaml`,
`knowledge/learning.yaml`, `operations/triage-exclusions.yaml`.

**Order matters:** do `identity/voice.md` first if they're filling any — it's read before
every drafting task, so it pays off immediately.

Empty modules are fine. Don't pressure the user to fill everything; the structure is the
value and data accrues over time.

---

## Phase 4 — Enable the guardrails  ⛔ (creates settings.json, grants permissions)

See [SETUP.md §4](SETUP.md) and **[.claude/README.md](.claude/README.md)** — the latter
contains the exact, ready-to-paste `settings.json` (hook wiring + Bash allowlist).

1. Read [.claude/README.md](.claude/README.md). Confirm the three hook scripts it names
   actually exist (`.claude/hooks/guard-append-only.py`,
   `.claude/hooks/clear-active-context.py`, `agents/scripts/bash_safety_hook.py`).
2. ⛔ **Gate:** a project `settings.json` grants tool permissions — show the user what
   it will contain and confirm before creating it.
3. Write `.claude/settings.json` with the contents from `.claude/README.md`.
4. Tell the user to **restart the session** so Claude Code loads the hooks (you can't do
   this for them). Note that machine-specific secrets go in `.claude/settings.local.json`
   (gitignored), never in `settings.json`.

**After Phase 4 the user has a working, guard-railed OS.** Stop here unless they opted
into the optional layers.

---

## Phase 5 — Skills (optional)

See [SETUP.md §5](SETUP.md) and [.agents/skills/README.md](.agents/skills/README.md).
Four skills ship bundled; the rest are documented extension points. If the user wants
the bundled skills active, **symlink** them into their skills dir (don't copy — copying
breaks the repo-relative paths). The exact `ln -s` form is at the top of
`.agents/skills/README.md`. Offer to install the Tier-1 public skills (`skill-creator`,
`find-skills`, `docx`/`pdf`/…) only if they ask.

## Phase 6 — Python scripts (optional)

See [SETUP.md §6](SETUP.md). Build the shared venv only if they want the externally-wired
scripts (sync jobs, relationship health). The stdlib scripts run without it. If they want
the CRM readers (`db_query.py`, `stale_contacts.py`, …), note those need `crm.db` built
once via `rebuild_crm_db.py` after there's data — see [agents/AGENTS.md](agents/AGENTS.md).

## Phase 7 — Connect tools (optional)

See [SETUP.md §7](SETUP.md). The `hardened-workspace` MCP referenced throughout was the
original author's private connector — **the user supplies their own** Google Workspace
connector (any MCP exposing Gmail/Calendar/Drive). Walk them through the integration
table in SETUP.md §7 for whichever tools they use. Each wired script exits with a clear
hint naming the credential it needs — run one and follow the hint if unsure.

## Phase 8 — Scheduled syncs (optional, macOS only)

See [SETUP.md §8](SETUP.md). Only relevant on macOS and only if Phases 6–7 are done.
The launchd plists carry `__ABS_REPO_PATH__` / `__HOME__` markers to fill per-machine
(personalize.py intentionally does *not* touch these).

---

## When you're done

Report back a short summary: which tokens you set, which identity files you filled vs.
left as templates, whether git was initialized, whether `settings.json` was created (and
the reminder to restart), and which optional phases were done or skipped. Point the user
at [SETUP.md](SETUP.md) for anything they deferred.
