# Skills

Agent skills this OS uses. Install them where your agent looks for skills (for Claude
Code, that's `~/.claude/skills/` or the project `.claude/skills/`).

> **Symlink, don't copy.** These skills reference repo-root paths
> (`reference/checklists/*`, `operations/*`, `AGENT.md`) and skill-local paths
> (`.agents/skills/product-director/references/*`). Both resolve only when the
> skill runs with the repo as the working directory and the `.agents/skills/`
> tree intact in place. **Symlink** each skill into your skills dir
> (`ln -s "$PWD/.agents/skills/<name>" ~/.claude/skills/<name>`) so those paths
> keep resolving. Copying a skill *out* of the repo breaks its cross-references.

## Bundled in this template

Sanitized copies ship here. These are the load-bearing ones — the OS doesn't do much
without them.

| Skill | Why it's here |
|-------|---------------|
| `executive-assistant` | The day-to-day orchestrator. Runs the morning briefing, monitors inbox/follow-ups, routes tasks, coordinates drafting. The agent you talk to most. |
| `product-director` | Orchestrates work on the OS itself — plan/kick-off/review/retro/triage, dispatching PM → Engineer → QA sub-agents. Ships with its support files (`agents/`, `references/`). |
| `writing-style` | `CLAUDE.md` mandates it for all drafting; the most-referenced skill in the repo. Portable companion to `identity/voice.md`. |
| `interactive-document` | Implements the `<!-- @verb -->` annotation system documented in `CLAUDE.md`. |

**Note on the orchestrators.** `executive-assistant` and `product-director` are written
to **degrade gracefully**: they prefer named helper skills/scripts (e.g. `/daily-review`,
`/meeting-ingestion`, the `agents/scripts/` helpers) but fall back to doing the work
directly via MCP tools and the Read tool when a dependency isn't installed. So they're
usable on day one and get sharper as you add the skills below.

## Referenced but NOT bundled

The instructions and the two orchestrators invoke other skills by name. They're not
included here. The orchestrators treat a missing one as a fallback path, not an error —
so the OS works without any of them and gets sharper as you add them. They fall into
three tiers.

### Tier 1 — install from a public source

A few of the referenced skills (or close equivalents) are genuinely available. Verified
sources as of this writing:

| Need | Get | How |
|------|-----|-----|
| Build/discover skills | `skill-creator` | `/plugin marketplace add anthropics/skills` then `/plugin install skill-creator@anthropic-agent-skills` |
| Find existing skills | `find-skills` | `/plugin marketplace add vercel-labs/skills` then `/plugin install find-skills@vercel-labs-skills` |
| Word / PDF / slides / sheets | `docx`, `pdf`, `pptx`, `xlsx` | `/plugin marketplace add anthropics/skills` then `/plugin install docx@anthropic-agent-skills` (etc.) — these are the official equivalents of the repo's `/docx-to-markdown`, `/pdf-to-markdown`, `/md-to-docx` |
| Commit helper (`/git-commit`) | `commit-commands` | `/plugin install commit-commands@claude-plugins-official` |
| Session handoff (`/session-transfer`) | `session-report` | `/plugin install session-report@claude-plugins-official` |

> Browse more at [github.com/anthropics/skills](https://github.com/anthropics/skills),
> the official marketplace ([claude.com/plugins](https://claude.com/plugins)), and the
> cross-agent directory [skills.sh](https://www.skills.sh). For Claude Code, prefer
> `/plugin install` over `npx skills add` — the latter installs to `~/.agents/skills/`,
> which Claude Code doesn't read.

### Tier 2 — built-in or MCP-backed (not a skill to install)

- **`/deep-research`** — ships with Claude Code as a built-in capability.
- **`/canva`** — backed by the **Canva MCP**, configured in your MCP settings, not a skill file. (See `CLAUDE.md` § Connected tools.)

### Tier 3 — the author's own skills (build your own)

The domain-specific skills below were written for this author's setup and are **not
redistributable** — they assume this repo's data shapes and the author's tools. Treat
them as a spec for what to build (use `skill-creator` from Tier 1):

`/daily-review`, `/weekly-update`, `/process-inbox`, `/task-management`, `/debug-report`,
`/meeting-ingestion`, `/contact-lookup`, `/pre-meeting-brief`, `/follow-up-review`,
`/relationship-health`, `/sqlite-rebuild`, `/whats-next`, `/consulting-partner`,
`/mileage-tracker`, `/distance-lookup`, `/diagram`, `/article-visual`.

If your agent encounters a `/skill-name` it can't find, that's expected — treat the
reference as a documented extension point, not a bug.
