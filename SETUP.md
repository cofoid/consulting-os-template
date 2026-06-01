# Setup

The first-run guide for a fresh clone of this template. Work top to bottom. Steps
1–4 get you a usable, guard-railed OS in ~15 minutes; steps 5–8 are optional and
add skills, automation, and integrations when you want them.

> **Prefer to let your agent drive?** Hand it [SETUP-AGENT.md](SETUP-AGENT.md) — an
> agent-facing runbook of this same process ("set this repo up for me"). It interviews
> you for your details, then executes these steps, pausing for confirmation at the few
> irreversible ones. This page is the human reference for doing it yourself.

> **What this template is.** A structured knowledge system your AI agent reads —
> not an app you "run." Most of the value is the markdown/YAML/JSONL structure
> and the instructions in `CLAUDE.md` / `AGENT.md` / the module `*.md` files. The
> scripts and integrations are an optional layer on top.

---

## 1. Make it yours: fill the placeholder tokens

The template ships with placeholder tokens (`{user}`, `{org}`, etc. — see the
table in [README.md](README.md#placeholder-tokens)). A bundled script replaces
them everywhere in one pass. It previews by default and writes nothing until you
pass `--apply`.

```bash
# preview (no writes)
python3 agents/scripts/personalize.py

# it will prompt for each value, then show you the diff scope; re-run with --apply:
python3 agents/scripts/personalize.py --apply
```

Or non-interactively:

```bash
python3 agents/scripts/personalize.py \
  --user "Jane Doe" --org acme --organization "Acme Consulting" \
  --workspace acmeinc --apply
```

What it does **not** touch: the `agents/scripts/templates/` client-fork templates
(those tokens are filled when you create a fork) and the launchd install-path
markers (`__ABS_REPO_PATH__`, `__HOME__`, handled in step 6).

## 2. Initialize git

The OS is designed to be version-controlled — `git log` is part of how the
`product-director` skill reasons about what changed and when.

```bash
git init
git add -A
git commit -m "chore: personalize consulting-os template"
```

## 3. Fill in who you are (the part that matters)

Empty modules are fine — the structure is the value — but a few files make every
later interaction sharper. Hand each to your agent and answer its built-in
interview prompt (look for the `INTERACTIVE SETUP PROMPT` comment at the top):

| File | What it teaches the agent |
|------|---------------------------|
| `identity/voice.md` | How you write (read before any drafting) |
| `identity/values.yaml` | How you think and decide |
| `identity/brand.md`, `identity/value-statement.md`, `identity/biography.md`, `identity/bio-variants.md` | Your positioning and bios |
| `operations/goals.yaml` | Your current OKRs |
| `memory/heuristics.yaml`, `knowledge/learning.yaml` | Rules of thumb and learning tracks |

Then add real data as you go: a row in `clients/registry.jsonl`, contacts in
`network/contacts.jsonl`, a brand palette in `brand/color-palette.md`.

## 4. Enable the guardrails (recommended — do this now)

The OS assumes a set of safety hooks (`AGENT.md` Rule 8 leans on them): one routes
JSONL writes through the schema-validating `append_jsonl.py`, one resets bundle
context each session, and one blocks unsafe compound Bash. The hook *scripts* ship
in `.claude/hooks/` and `agents/scripts/`, but they are **inert until you wire them
in `.claude/settings.json`**.

This template deliberately does **not** ship `.claude/settings.json` — a project
settings file grants tool permissions, so you should create it yourself, on
purpose, after a look. It's load-bearing, so set it up now rather than later:

1. Open [.claude/README.md](.claude/README.md) — it contains the exact, ready-to-paste
   `settings.json` (hook wiring + a sensible Bash allowlist).
2. Create `.claude/settings.json` and paste it in. Or just ask your agent:
   *"Set up `.claude/settings.json` from `.claude/README.md` and confirm the hooks load."*
3. Restart the session so Claude Code picks up the hooks.

Put machine-specific secrets (e.g. `$ORS_API_KEY`) in `.claude/settings.local.json`,
which is gitignored — never in `settings.json`.

**At this point you have a working, guard-railed personal OS.** Everything below is optional.

---

## 5. Add skills (optional)

The instructions reference skills beyond the four that ship. The orchestrators work
without them, but they get sharper as you add them.
[.agents/skills/README.md](.agents/skills/README.md) sorts every referenced skill
into three tiers: **installable from a public source** (with real
`/plugin install` commands — e.g. `skill-creator`, `find-skills`, `docx`/`pdf`),
**built-in or MCP-backed** (`deep-research`, `canva`), and **the author's own**
(build-your-own with `skill-creator`). Start there.

To install the discovery/authoring pair first:

```text
/plugin marketplace add anthropics/skills
/plugin install skill-creator@anthropic-agent-skills
/plugin marketplace add vercel-labs/skills
/plugin install find-skills@vercel-labs-skills
```

When installing the four **bundled** skills into your skills dir, **symlink** them in
place (don't copy) so their repo-relative paths keep resolving — see the note at the
top of [.agents/skills/README.md](.agents/skills/README.md).

## 6. Python scripts (optional)

The bundled scripts in `agents/scripts/` are **reference implementations** (see
[agents/AGENTS.md](agents/AGENTS.md)). Two tiers:

- **Stdlib** (`weekly_review.py`, `append_jsonl.py`, `rebuild_crm_db.py`, …) run
  under system `python3` with no setup once the repo has data. The CRM readers
  (`db_query.py`, `stale_contacts.py`, `vend_client_tasks.py`) are also stdlib but
  need the derived `crm.db` first — build it once with
  `python3 agents/scripts/rebuild_crm_db.py`. (See [agents/AGENTS.md](agents/AGENTS.md) for the full breakdown.)
- **Externally-wired** (`sync_*.py`, `relationship_health.py`,
  `assemble_email_context.py`, …) need a virtual environment and credentials.

Build the shared venv:

```bash
python3 -m venv agents/scripts/.venv
agents/scripts/.venv/bin/pip install -r agents/scripts/requirements.txt
```

`requirements.txt` has two blocks. The **bundled-scripts** block (Google APIs,
keyring, requests, PyYAML) is all you need for the scripts that ship. The
**non-bundled-skills** block (mammoth, marker-pdf, playwright, …) is only needed
if you add the document/visual skills the OS references but doesn't bundle —
skip it otherwise (it's heavy). To use those skills' browser rendering:
`agents/scripts/.venv/bin/playwright install chromium`.

## 7. Connect tools (optional)

The instructions reference these integrations. None are required; the orchestrator
skills fall back to working without them. Connect the ones you want:

| Integration | Used for | How the scripts authenticate |
|-------------|----------|------------------------------|
| **Google Workspace** (email, calendar, Drive) | `sync_calendar`, `sync_sent_mail`, `sync_received_mail`, `sync_inbox` | OAuth creds read from the macOS Keychain under account `{email}@{org}.com`, or a token file at `~/.config/{org}/google-token.json`. The original author issued these via a hardened Google Workspace MCP — **you supply your own** (e.g. a Google OAuth client, or any MCP that writes the token where the script looks). |
| **Granola** (meeting transcripts) | `sync_granola_transcripts` | API key at `~/.granola/api_key` |
| **Slack** (signal collection) | referenced by `/weekly-update` | the Slack MCP/plugin (workspace OAuth) |

> **MCP note.** `CLAUDE.md` mentions a `hardened-workspace` MCP — that was the
> author's private Google Workspace MCP. It is **not installable as-is**. Treat
> every `hardened-workspace` reference as "your Google Workspace connector":
> point the scripts/skills at whatever MCP or credentials you use. Any
> Google-connected MCP that exposes Gmail/Calendar/Drive works.

Each externally-wired script exits with a clear message naming the credential it
couldn't find — run one and follow the hint.

## 8. Scheduled syncs (optional, macOS)

`agents/launchd/` holds template launchd jobs that run the sync scripts on a
schedule. Each contains two markers to replace before loading:

```bash
REPO="$(pwd)"
for p in agents/launchd/*.plist; do
  sed -i '' "s#__ABS_REPO_PATH__#$REPO#g; s#__HOME__#$HOME#g" "$p"
  cp "$p" ~/Library/LaunchAgents/
  launchctl load ~/Library/LaunchAgents/"$(basename "$p")"
done
mkdir -p ~/Library/Logs/consulting-os-sync
```

They require the venv (step 4) and credentials (step 5) to actually do anything.

---

## What ships vs. what you bring

- **Ships and works:** the module structure, all instruction docs, four skills
  (`executive-assistant`, `product-director`, `writing-style`,
  `interactive-document`), the stdlib scripts, the safety hooks, and starter
  templates with interview prompts.
- **Referenced but not bundled:** the other skills the instructions name. A few
  are installable from a public source (`skill-creator`, `find-skills`,
  `docx`/`pdf`/…), a couple are built-in/MCP-backed (`deep-research`, `canva`),
  and the rest are the author's own — build-your-own. The three tiers, with real
  install commands, are in [.agents/skills/README.md](.agents/skills/README.md).
  The orchestrators treat a missing skill as a fallback path, not an error.
- **You bring:** your data, your tool credentials, your own Google Workspace
  connector, and your `.claude/settings.json` (step 4).
