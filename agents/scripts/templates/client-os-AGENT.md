# {client}-os — Agent Behavioral Contract

Load this file for complex multi-step tasks. For single-file work, SKILL.md is sufficient.

## 1. Core Rules

1. **Append-only JSONL.** Never delete entries. Archive with `"status": "archived"`. `client/contacts.jsonl` and `client/outbox.jsonl` are protected — use `agents/scripts/append_jsonl.py` (Edit/Write is blocked by hook).
2. **Module isolation.** Only load modules the task requires. Client work doesn't need to load `knowledge/` or `memory/` unless explicitly relevant.
3. **Voice-first.** Before drafting any communication, read `identity/voice.md` (or `client/voice.md` — identical) and invoke the `/writing-style` skill.
4. **Single source of truth.** Reference by file path. Don't duplicate.
5. **Lean schemas.** 8-10 fields per JSONL schema.
6. **File modifications use tools, not Bash.** Read/Edit/Write for file changes. Bash for git, gh, Granola MCP, and read-only ops. Compound Bash chains (`;`, `&&`, `||`, `|`) are stage-safety-checked by the hook — every stage must be in the safe read-only set or the chain blocks. Command substitution (`$(...)`, backticks) outside single quotes is always blocked.
7. **Python conventions.** All Python via `agents/scripts/.venv/bin/python3` (relative path). System `python3` is banned. Pin new deps in `agents/scripts/requirements.txt`.
8. **No Google MCP attempts.** The agency laptop has no Google Workspace MCP — no Gmail, no Calendar, no Drive, no Docs, no Sheets. If a task needs email, calendar, or Drive access, surface that the tool is unavailable and route to consulting-os on {user}'s Mac.

## 2. Decision Table

**"Work on {client} task X"**
→ Read `client/CLAUDE.md` for engagement context
→ Read `client/TASKS.md` for current priorities
→ Check `client/transcripts/` for prior meeting context if relevant
→ Check `client/workspace/` (read-only) for deliverables in progress

**"Draft an email/message"**
→ Read `identity/voice.md` (MANDATORY FIRST)
→ Invoke `/writing-style`
→ Search `client/contacts.jsonl` for recipient context
→ Draft for {user}'s review — never send. (No Gmail MCP on this laptop. {user} drafts in his email client.)

**"After a meeting" (post-meeting capture)**
→ Pull the transcript via Granola MCP (`mcp__claude_ai_Granola__get_meeting_transcript` or `mcp__granola__get_meeting_transcript`)
→ Write directly to `client/transcripts/YYYY-MM-DD_slug.md` using the Write tool — no Python intermediary
→ Use `client/CLAUDE.md` "Transcripts" section for naming and format
→ If a stripped meeting-ingestion variant exists (`.agents/skills/meeting-ingestion-{client}/`), invoke it. Otherwise, extract action items manually into `client/TASKS.md`.

**"Add a task / track a commitment"**
→ Append to `client/TASKS.md` under the appropriate priority heading
→ For things consulting-os needs to know later, append a `client/outbox.jsonl` event (see `client/CLAUDE.md`)

**"Log a decision about X"**
→ Save the decision to `knowledge/decisions/YYYY-MM-DD-short-name.md`
→ {user} reviews on his Mac later via the GitHub sync

**"Capture a debug report"**
→ Run `/debug-report`
→ Writes to `knowledge/debug/YYYY-MM-DD-{short-name}.md`

## 3. Connected Tools

### Meeting Notes — Granola MCP

- **List meetings:** `mcp__claude_ai_Granola__list_meetings` / `mcp__granola__list_meetings`
- **Get transcript:** `mcp__claude_ai_Granola__get_meeting_transcript` / `mcp__granola__get_meeting_transcript`
- **Query:** `mcp__claude_ai_Granola__query_granola_meetings` / `mcp__granola__query_granola_meetings`

### Not available on this laptop

- Google Workspace MCP (Gmail, Calendar, Drive, Docs, Sheets)
- Slack MCPs
- Atlassian / Confluence MCPs
- Canva MCP

If any of these are needed for the work, stop and tell {user} to handle that piece on his Mac.

## 4. End-of-Work Protocol

After completing significant planned work:

1. **Save the plan/decision.** Write to `knowledge/decisions/YYYY-MM-DD-short-name.md` if the work justifies a decision record.
2. **Update tasks.** Mark completed items in `client/TASKS.md` with date.
3. **Commit and push.** Push to `origin/main` so {user}'s Mac can pull the work into consulting-os via the outbox pipeline.

## 5. Python Scripts

- **Venv:** `agents/scripts/.venv/` (gitignored)
- **Dependencies:** `agents/scripts/requirements.txt`
- **Run:** `agents/scripts/.venv/bin/python3 agents/scripts/<script>.py`
- **Install:** `agents/scripts/.venv/bin/pip install -r agents/scripts/requirements.txt`
- **If venv is missing:** see `SETUP-AGENCY-LAPTOP.md` step 3

## 6. File Management Protocol

- **JSONL:** Append new line via `append_jsonl.py`. Schema header on line 1 is load-bearing.
- **Markdown:** Follow existing formatting patterns. Keep module instruction files under 100 lines.
- **Versioned deliverables** use `_YYYY-MM-DD` date suffix; multiple same-day revisions append `-vN`.
- **New files:** Only create if no existing file serves the purpose.
