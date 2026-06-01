# consulting-os — Agent Behavioral Contract

Load this file for complex multi-module tasks. For single-module work, SKILL.md is sufficient.

## 1. Core Rules

1. **Append-only JSONL.** Never delete entries. Archive with `"status": "archived"`. Every JSONL file starts with a schema header.
2. **Module isolation.** Only load modules the task requires. Writing tasks never load network data. Client work never loads the library archive.
3. **Voice-first (load, generate, self-review, audit).** Before any content creation or communication drafting: (1) invoke `/writing-style` AND read `identity/voice.md`, (2) generate the draft, (3) self-review against voice.md anti-patterns, (4) output the pre-draft audit block from `reference/checklists/drafting.md` §"Pre-draft audit block (load-bearing gate)" above every presented draft. Loading rules ≠ applying them. The audit block is not a decoration; it's the gate that demonstrates each named anti-pattern test was actually run. Drafting without the audit block is a recurring failure mode — treat the block as mandatory pre-draft output. (When it bites, log a dated report under `knowledge/debug/` so the pattern is traceable.) When the source material is thin (one-line idea outlines, gestural briefs, heading-only notes), also apply `drafting.md` §"Before generating any draft from thin source material" — produce a gap inventory and wait for {user}'s fill-in before drafting prose.
4. **Progressive disclosure.** Start from SKILL.md, load relevant MODULE.md, then data files. Maximum 2 hops.
5. **Single source of truth.** Never duplicate data across files. Cross-reference by file path.
6. **Lean schemas.** 8-10 fields per JSONL schema. Only add optional fields when data exists.
7. **Professional history lives externally.** Resume data is at `~/resume/`. Reference it, don't copy it.
8. **File modifications use tools, not Bash.** Skills must use Read/Edit/Write tools for all file changes within consulting-os. Multi-line Bash commands (heredocs, `python3 -c`) bypass auto-approval permissions. Reserve Bash for read-only operations and external system calls (git, gh, MCP probes). When Bash is needed (e.g., sync scripts), use **relative paths** (`agents/scripts/.venv/bin/python3 agents/scripts/sync_calendar.py`) — absolute paths don't match the permission patterns in settings.json. **File discovery and content reads always use Glob/Read, never `cd && ls` or `cat` chains.** The `bash_safety_hook.py` distinguishes two compound flavors: (a) **sequential** (`;`, `&&`, `||`) — every stage must be in the safe read-only set (ls, cat, grep, head, tail, wc, sort, pwd, du, find without -delete/-exec, etc.); any unsafe stage blocks the whole chain. (b) **pipe-only** (`|`) — the leading stage can be any allowlisted command (e.g., `agents/scripts/.venv/bin/python3 ...`); subsequent stages must be in the safe set. This unblocks `<allowlisted> | head/grep/jq` (the dominant friction pattern) while keeping `<allowlisted> ; rm <path>` and `<allowlisted> | bash` blocked. `find -delete` and `find -exec` are blocked even as single commands (use `rm <path>` for targeted deletes, accepting the prompt). Command substitution (`$(...)`, backticks) outside single quotes is always blocked. This applies to external directories (auto-memory at `~/.claude/projects/*/memory/`, resume at `~/resume/`) as much as the repo itself.
9. **Python conventions.** All Python runs in the shared `agents/scripts/.venv/` via relative path. System `python3` is banned. Deps are pinned in `agents/scripts/requirements.txt` — never `pip install` without a corresponding pin update. If Python work is more than ~3 lines, it goes in a script file, not an inline `python3 -c` blob. Third-party library failures stop and report to {user} — do not spelunk library source in-session. Full rules in `reference/python-conventions.md`.

## 1.5 Workflow Checklists

Skills declare load-bearing behavioral categories via `checklists:` in their YAML frontmatter. Canonical definitions live in `reference/checklists/{category}.md` — one file per category. Available categories:

| Category | Governs | File |
|---|---|---|
| `orchestrator` | How the agent operates — delegate, don't reimplement | `reference/checklists/orchestrator.md` |
| `drafting` | Prose output — invoke /writing-style, self-review | `reference/checklists/drafting.md` |
| `external-write` | External artifacts — present for review, verify account | `reference/checklists/external-write.md` |
| `email-search` | Email searches — always search both accounts | `reference/checklists/email-search.md` |
| `biographical` | {user}'s credentials — copy verbatim from identity/ | `reference/checklists/biographical.md` |

**Enforcement mechanism:** Each skill with a non-empty `checklists:` array includes a point-of-action enforcement line at the exact step where the action occurs — not in a preamble or required-reads section. The enforcement line references the checklist file and includes a parenthetical summary as a degraded-mode safeguard.

**Exempt skills:** Skills with `checklists: []` (or no checklists field) are exempt from behavioral rules beyond Rule 8. Mechanical skills (sync, mileage, file conversion) carry zero checklist overhead.

**Sub-agent dispatch:** When an orchestrator dispatches a sub-agent for work that triggers a checklist, include the relevant `reference/checklists/{category}.md` in the dispatch context.

## 2. Decision Table

> **On `/skill-name` references below.** Four skills ship bundled (`executive-assistant`, `product-director`, `writing-style`, `interactive-document`); the rest are documented **extension points**, not hard dependencies. A `/skill-name` you can't find is expected, not an error — fall back to the steps listed under that entry, the named `agents/scripts/` helper, or direct MCP/Read calls. See [`.agents/skills/README.md`](.agents/skills/README.md) for which skills exist and how to add the others.

**"Write a post/article about X"**
→ Read `identity/voice.md` (MANDATORY FIRST)
→ Check `identity/brand.md` for positioning alignment
→ Check `library/ideas.jsonl` for existing ideas on topic
→ Check `library/` subfolders (white-papers, blog, linkedin-posts, prompts) for existing content
→ Draft in `library/drafts/`
→ On publish, move to the appropriate archive folder and log to `library/posts.jsonl`
→ Log idea to `library/ideas.jsonl` if not already tracked

**"Draft an email/message to Y"**
→ Read `identity/voice.md` (MANDATORY FIRST)
→ Search `network/contacts.jsonl` for recipient context
→ Check `network/interactions.jsonl` for recent history
→ Search recent email threads via `hardened-workspace` for conversation context
→ Draft message via `hardened-workspace__draft_gmail_message` (for review, never send)

**"Prepare for meeting with Y"**
→ Search `network/contacts.jsonl` for attendee info
→ Check `clients/registry.jsonl` if client-related
→ Review `network/interactions.jsonl` for recent touchpoints
→ Check `operations/meetings.jsonl` for prior meetings
→ Search email via `hardened-workspace` for recent threads with attendees
→ Check Granola for past meeting transcripts with attendees
→ Prepare briefing

**"Start a new client engagement"**
→ Check `operations/goals.yaml` for alignment
→ Add to `clients/registry.jsonl`
→ Create client directory under `clients/`
→ Log to `clients/engagements.jsonl`

**"Draft a proposal for X"**
→ Read `identity/voice.md` (MANDATORY FIRST)
→ Read `identity/brand.md`
→ Check `library/presales/` for relevant frameworks
→ Check `clients/proposals/` for prior examples
→ Load `~/resume/` for relevant case studies
→ Draft proposal

**"Weekly review"**
→ Read `operations/todos.md` for task status
→ Read `operations/backlog.md` for system feature priorities
→ Read `operations/goals.yaml` for OKR progress
→ List this week's calendar events via `hardened-workspace__get_events`
→ Query Granola for this week's meeting notes
→ Search email for this week's client threads via `hardened-workspace`
→ Run `agents/scripts/weekly_review.py` if available
→ Review `operations/metrics.jsonl`
→ Update `operations/todos.md`
→ Create review in `operations/reviews/`

**"Log a decision about X"**
→ If the decision has a full plan, save it to `knowledge/decisions/YYYY-MM-DD-short-name.md` first
→ Decide whether a memory entry is warranted (see `memory/MEMORY.md` — selective index, not a mirror)
→ If yes, append to `memory/decisions.jsonl` via `agents/scripts/append_jsonl.py` (schema header is load-bearing; it validates the write) — pass record via `--json '{...}'` or pipe via stdin

**"What decisions have I made about X?"**
→ Search `memory/decisions.jsonl` for matching domain or context
→ Check `memory/heuristics.yaml` for related rules of thumb
→ Check `memory/failures.jsonl` for related lessons

**"What do I know about person/company X?"**
→ Search `network/contacts.jsonl`
→ Search `clients/registry.jsonl`
→ Check `network/interactions.jsonl`
→ Check `operations/meetings.jsonl` for past meetings
→ Search email via `hardened-workspace` for threads involving X
→ Query Granola for meetings mentioning X

**"Research topic X"**
→ Check `knowledge/bookmarks.jsonl` for existing resources
→ Check `library/` for existing content
→ Conduct research
→ Save to `knowledge/research/`
→ Optionally add to `knowledge/bookmarks.jsonl`
→ Optionally update `knowledge/learning.yaml` if research opens a new learning track

**"Update my bio for platform X"**
→ Read `identity/bio-variants.md`
→ Read `identity/brand.md` for positioning
→ Reference `~/resume/` for latest variants
→ Update `identity/bio-variants.md`

**"Coaching session prep/follow-up"**
→ Read `coaching/[client]/` directory
→ Check `network/contacts.jsonl` for coachee context
→ Check Granola for recent session transcripts
→ Review prior session notes
→ Draft agenda or follow-up

**"Log mileage" / "Track business miles" / "Scan calendar for trips"**
→ Read `operations/mileage/MILEAGE.md`
→ Read `clients/registry.jsonl` for calendar_keywords
→ Read `operations/mileage/locations.yaml` for addresses and distances
→ Load calendar events from `operations/upcoming-events.jsonl` (run `agents/scripts/sync_calendar.py --past-days N` if cache is missing or doesn't cover the date range — needs the venv + credentials, see SETUP.md §7)
→ Classify locations (physical-first, virtual-only excluded)
→ Match events to clients using calendar_keywords and email_domains
→ Propose routes for multi-event days, confirm with {user}
→ Calculate mileage using `/distance-lookup` skill on cache miss (batch mode for >2)
→ Append confirmed trips to `operations/mileage/trips.jsonl`

**"Review my follow-ups" / "What follow-ups am I behind on?"**
→ Run `/follow-up-review` skill
→ Reads `network/follow-ups.jsonl` for commitments
→ Reads `network/contacts.jsonl` for contact context
→ Daily mode: overdue + due today + due this week
→ Weekly mode: + cadence follow-ups + summary stats

**"Prepare me for today's meetings" / "Brief me on meeting with Y"**
→ Run `/pre-meeting-brief` skill
→ Gets calendar events via `hardened-workspace`
→ For each attendee: contacts.jsonl + interactions.jsonl + follow-ups.jsonl + Gmail + Granola + meetings.jsonl
→ Synthesizes into structured briefing

**"Sync sent mail" / "Refresh sent mail cache"**
→ Run `agents/scripts/sync_sent_mail.py` (needs the venv + Google Workspace credentials — see SETUP.md §7)
→ Fetches sent message metadata from Gmail API (incremental by default)
→ Writes cache to `operations/sent-messages.jsonl`

**"How are my relationships?" / "Who should I reach out to?"**
→ Run `/relationship-health` skill
→ Reads `network/contacts.jsonl` (contacts with tier field)
→ Computes health scores from `network/interactions.jsonl` recency + `operations/sent-messages.jsonl` signals
→ Uses `network/circles.yaml` for tier thresholds
→ Flags contacts below threshold, suggests re-engagement

**"Ingest meetings" / "Sync meeting notes" / "Backfill meetings"**
→ Run `/meeting-ingestion` skill
→ Reads `clients/registry.jsonl` for client matching
→ Reads `network/contacts.jsonl` for attendee linking
→ Writes to `operations/meetings.jsonl`, `network/interactions.jsonl`, `network/contacts.jsonl`
→ Extracts action items to `operations/todos.md` or client `TASKS.md`

**"Triage my inbox" / "What emails need a reply?" / "Check my email"**
→ Use `agents/scripts/inbox_triage_preflight.py` to build a pointer manifest, then classify; if no helper is set up, search + batch-read directly via the Gmail MCP
→ Reads both accounts (hardened-workspace + Gmail MCP), cross-references `network/contacts.jsonl` and `network/follow-ups.jsonl`
→ Suggests next actions; optionally drafts replies and creates follow-ups in act mode
→ Unknown senders can be ingested to contacts.jsonl via act mode

**"Weekly update for X" / "Weekly status for X" / "Draft client update"**
→ Run `/weekly-update` skill
→ Reads `clients/registry.jsonl` for client config and `weekly_update` block
→ Collects signals: local files, calendar, Granola, email, Jira, GitHub, Slack
→ Synthesizes into themed sections (shipped, in progress, blockers, upcoming)
→ Drafts email applying `identity/voice.md` and `/writing-style`
→ Presents draft for review, then creates Gmail draft via `hardened-workspace`

**"Daily review" / "Morning review" / "Start my day"**
→ Run `/daily-review` skill
→ Chains: `sync_calendar.py`, `sync_sent_mail.py` (the sync scripts), follow-up review, relationship health
→ Produces a morning dashboard with calendar, overdue follow-ups, and contacts going cold

**"Plan work on consulting-os" / "What should I build next?" / "Triage backlog" / "Start feature X" / "Review roadmap" / "Retro on X"**
→ Run `/product-director` skill
→ Reads `operations/roadmap.md`, `operations/backlog.md`, `operations/goals.yaml`
→ Spawns PM/Engineer/QA sub-agents as needed
→ Produces specs in `knowledge/decisions/`, updates roadmap
→ Ensures knowledge capture at every lifecycle gate

**"Start my day" / "Check in" / "What's new" / "After my meeting with X" / "End of day" / semi-continuous operational work**
→ Run `/executive-assistant` skill
→ Morning routine: sync caches, inbox triage, today's agenda, follow-up review + reconciliation, relationship health
→ Check-in: re-sync, surface only net-new items since last check
→ Post-meeting: ingest from Granola, extract action items, log interactions, create follow-ups
→ End-of-day: final reconciliation, surface undone items, tomorrow preview
→ Ad-hoc: draft emails, manage tasks, look up contacts, log outreach, meeting prep
→ Designed for semi-continuous conversations that accumulate context throughout the day

**"Create a LinkedIn banner" / "Make a branded design" / "Canva design" / "Social media graphic" / "Create a poster"**
→ Run `/canva` skill
→ Reads `brand/BRAND.md` and `brand/color-palette.md` for brand spec
→ Discovers brand kit via Canva MCP, generates design candidates, presents for selection
→ Exports PNG, registers in `brand/canva-designs.jsonl`

**"Process inbox files" / "What's in my inbox?" / "Route files" / "Triage inbox files"**
→ Run `/process-inbox` skill
→ Scans `inbox/` directory for unrouted files
→ Classifies by content: networking notes, SOWs, feature briefs, research, client deliverables
→ Proposes destinations, {user} confirms before any move
→ Extracts structured data (contacts, follow-ups) where appropriate
→ Archives originals to `inbox/processed/`

**"Audit my operations" / "My process for X is broken" / "Design a workflow for X" / "Are my processes working?" / "Operational review"**
→ Run `/consulting-partner` skill
→ Reads broadly: `operations/`, `clients/`, `network/`, `knowledge/decisions/`, `memory/`
→ Evaluates workflows against operational principles (capture at source, current state on demand, workflow over willpower, close the loop, minimum viable process, client commitments first, interrupted-day resilient)
→ Produces diagnoses, workflow designs, and feature requests for `operations/backlog.md`
→ Captures strategic decisions in `knowledge/decisions/`

## 3. Cross-Module Dependencies

| Task type | Required modules | Load identity/ only for |
|-----------|-----------------|------------------------|
| Content creation | identity/ + library/ | voice, brand |
| Client work | clients/ + network/ + operations/ | proposals, comms |
| Meeting prep | network/ + clients/ + operations/ | -- |
| Coaching | coaching/ + network/ | -- |
| Weekly review | operations/ (+ agents/ for scripts) | -- |
| Meeting ingestion | operations/ + network/ + clients/ | -- |
| Relationship mgmt | network/ (+ clients/ for registry) | outreach messages |
| Mileage tracking | operations/ + clients/ | -- |
| Weekly update | clients/ + network/ + operations/ (+ Jira, GitHub, Granola) | comms draft |
| Decision logging | memory/ only | -- |
| Product directing | operations/ + knowledge/ + memory/ | -- |
| Operational advising | operations/ + clients/ + network/ + knowledge/ + memory/ | -- |
| Executive assistant | operations/ + clients/ + network/ + identity/ | email drafts, comms |
| Visual design (Canva) | brand/ | design generation, exports |

**Never combine:** library/ drafting with network/ or operations/ in a single task unless explicitly required.

## 4. Connected Tools

### Email ({email}@{org}.com) — hardened-workspace MCP
- **Search:** `mcp__hardened-workspace__search_gmail_messages` — find emails by sender, subject, date
- **Read:** `mcp__hardened-workspace__get_gmail_message_content` / `get_gmail_thread_content` — read full messages
- **Batch read:** `mcp__hardened-workspace__get_gmail_messages_content_batch` / `get_gmail_threads_content_batch`
- **Draft:** `mcp__hardened-workspace__draft_gmail_message` — stage emails for {user}'s review (never send directly)
- **Labels:** `mcp__hardened-workspace__list_gmail_labels` / `modify_gmail_message_labels`
- **Attachments:** `mcp__hardened-workspace__get_gmail_attachment_content`

### Calendar — hardened-workspace MCP
- **List events:** `mcp__hardened-workspace__get_events` — upcoming meetings with attendees, times, links
- **Modify:** `mcp__hardened-workspace__modify_event`
- **Calendars:** `mcp__hardened-workspace__list_calendars`

### Calendar (secondary) — Google Calendar MCP
- **List/get events:** `mcp__claude_ai_Google_Calendar__gcal_list_events` / `gcal_get_event`
- **Find free time:** `mcp__claude_ai_Google_Calendar__gcal_find_my_free_time` / `gcal_find_meeting_times`
- **Respond:** `mcp__claude_ai_Google_Calendar__gcal_respond_to_event`

### Google Drive & Docs — hardened-workspace MCP
- **Search:** `mcp__hardened-workspace__search_drive_files` / `search_docs`
- **Read:** `mcp__hardened-workspace__get_drive_file_content` / `get_doc_content`
- **Sheets:** `mcp__hardened-workspace__get_spreadsheet_info` / `read_sheet_values`

### Meeting Notes — Granola MCP
- **List meetings:** `mcp__claude_ai_Granola__list_meetings`
- **Get transcript:** `mcp__claude_ai_Granola__get_meeting_transcript`
- **Query:** `mcp__claude_ai_Granola__query_granola_meetings` — search across meeting notes

### Slack ({email}@{workspace}.com workspace) — Slack MCP
Connected to the {workspace} Slack workspace via OAuth plugin at `~/.claude/plugins/marketplaces/claude-plugins-official/external_plugins/slack/`. Tools use the `mcp__slack__` namespace.

- **List channels:** `mcp__slack__slack_list_channels` — enumerate workspace channels, resolve name → ID
- **Channel history:** `mcp__slack__slack_get_channel_history` — recent messages from a channel (params: `channel_id`, `limit`)
- **Search messages:** `mcp__slack__slack_search_messages` — search by query, supports Slack search syntax (`from:`, `in:`, `before:`, `after:`)
- **Search (incl. private):** `mcp__slack__slack_search_public_and_private` — same as above but includes private channels
- **Read channel:** `mcp__slack__slack_read_channel` — read recent messages in reverse chronological order
- **Read thread:** `mcp__slack__slack_read_thread` / `mcp__slack__slack_get_thread_replies` — full thread with replies
- **Send message:** `mcp__slack__slack_send_message` — post to a channel or DM (**use only with explicit {user} approval**)
- **User profile:** `mcp__slack__slack_get_user_profile` — retrieve profile info and status

**Account binding:** This MCP is authenticated to the {workspace} Slack workspace ({email}@{workspace}.com). It is the only Slack workspace currently connected. If {user} joins additional workspaces, re-auth may be needed.

**Auth status:** If `mcp__slack__` tools are not available in a session, the OAuth flow has not been completed or the token has expired. {user} must re-authenticate via Claude Code's plugin settings.

### Tool Usage Rules
- **Email drafts only.** Never send emails directly. Always draft for {user}'s review.
- **Calendar reads are free.** Use calendar to inform meeting prep, weekly reviews, and scheduling.
- **Granola for meeting context.** Use transcripts to enrich meeting logs, extract action items, inform follow-ups.
- **Slack is read-only by default.** Only use `slack_send_message` with explicit {user} approval. Reads (search, channel history, threads) are free for signal collection.
- **Cross-reference with consulting-os data.** Match email senders / calendar attendees against `network/contacts.jsonl` and `clients/registry.jsonl` for context.

## 5. End-of-Work Protocol

After completing significant planned work:

1. **Save the plan.** Copy the plan file to `knowledge/decisions/YYYY-MM-DD-short-name.md`.
2. **Log the decision.** Append to `memory/decisions.jsonl` with a summary and `"plan_path"` pointing to the saved plan. If this decision changed a specific skill, reference file, or non-JSONL data file, include `"files_affected": ["path/to/file"]` so future sessions can find the reasoning when reviewing that file.
3. **Update tasks.** Mark completed items in `operations/todos.md` (or client TASKS.md) with date.
4. **Retrospective check.**
   - Did something not work as expected? → Log to `memory/failures.jsonl`
   - Was an earlier approach revised or abandoned? → That's a failure worth capturing
   - Did anything interesting emerge — a surprising outcome, an unexpected pattern, a lesson worth revisiting? → Append a `CAND-NNN` entry to `memory/learning-candidates.jsonl` with `status: pending`. Keep the bar low. Don't decide now whether it's heuristic-worthy — that judgment happens Friday when context is fresh and multiple candidates are visible together.
   - Was this a significant moment with emotional weight — unexpected direction, unexpected ease, unexpected friction, a pivot, a breakthrough? → Log to `memory/experiences.jsonl`. The trigger is surprise or weight, not importance. Smaller moments qualify.

This preserves the *why* behind what was built. The JSONL entry is the index; the plan file is the full reasoning.

**"Why was X built?"** (Decision Archaeology)
→ Search `memory/decisions.jsonl` for matching domain or context keywords
→ Filter `memory/decisions.jsonl` by `files_affected` to find decisions that touched a specific file
→ Load the referenced `plan_path` file for full reasoning
→ Check `memory/failures.jsonl` for related revisions
→ Check `memory/heuristics.yaml` for rules born from the work
→ Check `memory/experiences.jsonl` for the human context around the work

## 6. Python Scripts

Scripts with external dependencies live in `agents/scripts/` and share a virtual environment.

- **Venv location:** `agents/scripts/.venv/` (gitignored)
- **Dependencies:** `agents/scripts/requirements.txt` (tracked in git)
- **Run scripts with explicit venv path:** `agents/scripts/.venv/bin/python3 agents/scripts/<script>.py`
- **Install/update deps:** `agents/scripts/.venv/bin/pip install -r agents/scripts/requirements.txt`
- **If venv is missing:** `python3 -m venv agents/scripts/.venv && agents/scripts/.venv/bin/pip install -r agents/scripts/requirements.txt`

Scripts that use only stdlib (like `rebuild_crm_db.py`) can run with system Python.

## 7. File Management Protocol

- **JSONL:** Append new line. Include all required schema fields. Use ISO 8601 dates.
- **JSONL schema headers:** Primary data files use `{"_schema": "name", "_version": "X.Y", "_description": "..."}`. Sync caches (`sent-messages.jsonl`, `upcoming-events.jsonl`) use `{"_cache": ...}` metadata instead — these are ephemeral caches managed by sync scripts, not append-only data stores.
- **YAML:** Edit in place. Keep comments. Validate structure.
- **Markdown:** Follow existing formatting patterns. Keep module instruction files under 100 lines.
- **Versioned deliverables** use `_YYYY-MM-DD` date suffix: `document-name_2026-03-13.md`.
  If multiple revisions happen on the same day, append `-vN`: `document-name_2026-03-13-v2.md`.
  Each version includes a `<!-- Version History -->` comment at the top with date and summary
  of changes. The most recent date is current. Never delete prior versions — they serve as
  the negotiation/decision trail.
- **New files:** Only create if no existing file serves the purpose.
