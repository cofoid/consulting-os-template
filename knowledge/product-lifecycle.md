# Product Lifecycle Management

## Summary
consulting-os uses three complementary agents at different levels of concern: **Product Director** orchestrates feature development (what to build), **Consulting Partner** advises on business operations (whether the right processes exist), and **Executive Assistant** handles day-to-day operational execution (keeping the business running). Product Director spawns PM, Engineer, and QA sub-agents. Consulting Partner is advisory-only. Executive Assistant is designed for semi-continuous conversations that accumulate context throughout the day. Features flow through a lifecycle tracked in `operations/roadmap.md`, with knowledge capture enforced at every gate.

## Decisions
- **2026-03-31**: Added Executive Assistant as day-to-day operational coordinator. Runs in semi-continuous conversations. Four routines: morning (full daily-review pipeline), check-in (delta-only refresh), post-meeting (Granola ingest + action items), end-of-day (reconciliation + tomorrow preview). Designed to be the single conversational interface for all admin work. Automatic morning trigger unresolved (remote lacks MCP access, launchd requires setup). Born from consulting-partner audit finding that daily-review infrastructure existed but wasn't being invoked — EA makes it automatic.
- **2026-03-27**: Added Consulting Partner as strategic operations advisor. Complements Product Director: CP identifies business workflow gaps and writes feature requests; PD specs and builds. CP is advisory-only (writes to backlog.md and knowledge/decisions/ only). Has its own 7 operational principles distinct from PD's 8 design principles. No sub-agents — it's a thinking partner, not an orchestrator.
- **2026-03-26**: Built Product Director as orchestrator, not executor. Sub-agents have hard scope boundaries. Roadmap is Markdown (items move through states, not append-only). Lives in operations/ not inside the skill. See `knowledge/decisions/2026-03-26-product-director-skill.md`.

## Architecture
- **Product Director:** `.agents/skills/product-director/` — platform features and builds
  - **Sub-agents:** `agents/pm.md` (specs), `agents/engineer.md` (implements), `agents/qa.md` (validates)
  - **Principles:** `references/principles.md` — 8 design principles, QA validates 1:1
  - **Modes:** plan, kick-off, review, retro, triage
- **Consulting Partner:** `.agents/skills/consulting-partner/` — business operations advisory
  - **No sub-agents** — solo advisor, reads broadly, writes feature requests
  - **Principles:** `references/operational-principles.md` — 7 operational principles (capture at source, current state on demand, workflow over willpower, close the loop, minimum viable process, client commitments first, interrupted-day resilient)
  - **Modes:** audit, diagnose, design, review
- **Executive Assistant:** `.agents/skills/executive-assistant/` — daily operational execution
  - **No sub-agents** — invokes existing skills, handles routine work directly
  - **Routines:** morning, check-in, post-meeting, end-of-day
  - **Semi-continuous:** designed for all-day conversations that accumulate context
  - **Morning trigger:** Manual ("start my day") — automatic scheduling unresolved (see decision record)
- **Handoff:** CP writes feature requests to `operations/backlog.md` → PD picks them up for spec/build/QA
- **Escalation:** EA flags recurring operational gaps → CP designs the workflow → PD builds if needed
- **Lifecycle states:** Backlog → Planned → Specced → In Progress → Review → Done | Deferred
- **Roadmap:** `operations/roadmap.md` — items graduate from `operations/backlog.md`

## Gotchas
- The Director never writes code or modifies JSONL files directly — it only reads and dispatches
- Consulting Partner never writes code, skills, or JSONL data — it only reads and advises
- Consulting Partner writes to backlog.md (feature requests) and knowledge/decisions/ (decision records) only
- Executive Assistant DOES write to operational files (todos, tasks, follow-ups, interactions, contacts) — it's the execution layer
- Roadmap is NOT append-only like JSONL files; items move between sections
- Specs go in `knowledge/decisions/` (reusing existing decision record infrastructure), not inside the skill
- QA agent reports issues but never fixes them — fixes go back through the Engineer
- CP's operational principles are about business effectiveness; PD's design principles are about platform quality — don't conflate them

## Open Questions
- How well does the sub-agent dispatch work in practice? May need iteration on the prompt handoff
- Best scheduling mechanism for EA morning trigger: remote trigger (Anthropic infra) vs. system launchd (local macOS)? Remote triggers may lack MCP/OAuth access; launchd is more reliable but requires manual setup.
