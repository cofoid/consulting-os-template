# Knowledge Base — Consulting OS

Institutional knowledge for the consulting-os workspace. Each file covers a topic (feature, subsystem, decision area) and evolves over time. Load specific files based on the task at hand — don't read everything at once.

## File Index

| File | Contents | Load when... |
|------|----------|-------------|
| [skill-architecture.md](skill-architecture.md) | How skills are structured, symlink conventions, `npx skill` install workflow, activation layer | Working on skills, installing new skills, onboarding a new client project, or debugging skill loading |
| [messaging-architecture.md](messaging-architecture.md) | Multi-account email routing, MCP bindings, skill relationships for email operations | Working with email, debugging MCP issues, or modifying message-related skills |
| [decisions/](decisions/) | Plan archives for significant design decisions (YYYY-MM-DD-short-name.md) | Tracing *why* something was built — search `memory/decisions.jsonl` first, then load the referenced plan file |
| [product-lifecycle.md](product-lifecycle.md) | Product Director orchestration model, feature lifecycle states, sub-agent roles (PM/Engineer/QA), principle enforcement gates | Planning consulting-os features, running kick-off/triage/retro, or understanding how the roadmap works |

## Research

Completed research reports are stored in [research/](research/). The directory starts empty.

When a research effort finishes (e.g. via the `/conducting-deep-research` or `/deep-research` skills), save its output here as either a single markdown file or a self-contained subdirectory, named with a topic slug and optional date (e.g. `research/secret-management-landscape-2026.md` or `research/topic-name_YYYYMMDD/`). Then add a row to the table below so the report is discoverable:

| File | Contents | Load when... |
|------|----------|-------------|
| _(none yet)_ | One-line summary of the report's scope and key findings | The task or decision this research informs |
