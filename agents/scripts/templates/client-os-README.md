# {client}-os

A trimmed fork of `consulting-os` scoped to {user}'s {client} engagement, designed to run on the agency-issued laptop where the Microsoft-bound identity blocks all Google MCP integrations.

## What this is

- The {client} client workspace from `consulting-os`, copied (not symlinked) into a self-contained repo
- A curated subset of skills that work without any Google Workspace MCP (no Gmail, Calendar, or Drive integrations)
- Vendored utility scripts (`append_jsonl.py`, `bash_safety_hook.py`, a {client}-adapted `guard-append-only.py`)
- A pre-built Python venv for hooks and helpers

## Vending source

Built by `agents/scripts/vend_{client}_os.sh` in `consulting-os` on {user}'s Mac, then pushed to `{organization}/{client}-os` (private). On the agency laptop, this repo is cloned and used standalone.

## Authorized user

{user} ({email}@{organization}.com on Mac, agency-issued account on the partner agency laptop). Repo is private — no collaborators.

## Scope boundary

This repo holds only {client}-relevant data. It does NOT carry:

- {organization} brand assets (`brand/`, `library/`)
- Other clients (any client besides {client})
- Cross-client identity material (bios, presales, white papers)
- Personal coaching or family material
- {user}'s full contact graph — only {client}-relevant contacts

## Refresh procedure

The fork drifts from the moment of clone. To pick up new workspace deliverables from {user}'s Mac (one-way, Mac → agency):

```bash
# On {user}'s Mac:
agents/scripts/vend_{client}_os.sh --target ~/{client}-os --refresh-workspace
cd ~/{client}-os && git add -A && git commit -m "refresh: workspace files" && git push

# On the agency laptop:
git pull
```

Refresh updates **workspace files only** — never templates, never contacts, never skills. Those are vended once and frozen.

## First-time setup on a new clone

See `SETUP-AGENCY-LAPTOP.md` for the 7-step bootstrap.

## What works here vs what doesn't

| Capability | Status |
|---|---|
| Drafting (apply voice.md) | Works (`/writing-style`) |
| Annotating a doc | Works (`/interactive-document`) |
| Diagrams | Works (`/diagram`) |
| Doc conversions | Works (`/docx-to-markdown`, `/pdf-to-markdown`, `/md-to-docx`) |
| Granola transcript capture | Works (Granola MCP) |
| Git commits | Works (`/git-commit`) |
| Session transfer | Works (`/session-transfer`) |
| Email (search, draft, send) | **Unavailable** — handle on Mac |
| Calendar (read, modify) | **Unavailable** — handle on Mac |
| Drive / Docs / Sheets | **Unavailable** — handle on Mac |
| Slack | **Unavailable** |
| Canva | **Unavailable** |
| Inbox triage, daily review, weekly update | **Unavailable** (skills not vendored) |
