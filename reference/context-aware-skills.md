# Context-Aware Skills Contract

Skills that respect the active bundle read `.claude/active-context.md` at **step 0**, before doing any real work. This doc is the contract.

## The marker file

- **Location:** `.claude/active-context.md` at the consulting-os repo root
- **Owner:** `/client`, `/clear-context`, `/show-context` (skill `client-context`). Nobody else writes it.
- **Lifecycle:** written by `/client {id}`, deleted by `/clear-context`, auto-deleted on session start by the `SessionStart` hook in `.claude/settings.json`.
- **Format:** markdown. First line is `# Active Context: {NAME}`. Frontmatter-ish details in bullets. See `client-context/scripts/write_context.py` for the canonical composer.

## Step 0 contract

Every context-aware skill's SKILL.md begins with a **Step 0: Read active-context** that:

1. Checks if `.claude/active-context.md` exists.
2. If **absent**: operate in **neutral mode** — the skill's historical behavior, no bundle narrowing. This is the dispatcher world; don't ask {user} which client.
3. If **present**: extract `Bundle id` (line like `- **Bundle id:** \`{id}\``) and apply the **Focus rules** listed in the file. Skip non-bundle work unless the skill's own rules mark an item urgent (P1 / due ≤24h).

**Announce the mode:** in the skill's first line of output, state the mode briefly — e.g., `({workspace} context active — filtering)` or `(neutral mode)`. One parenthetical, not a banner.

## Which skills honor this contract

| Skill | Bundle narrowing |
|-------|------------------|
| `daily-review` | Filter inbox, follow-ups, meetings to bundle. Pivot signals in Step 9 surface cross-bundle pressure. |
| `inbox-triage` | Gmail search restricted to bundle's `email_domains`. Non-bundle emails skipped unless urgent. |
| `follow-up-review` | Filter by contact→bundle via email-domain mapping. |
| `meeting-ingestion` | Default `client` field and `intelligence.md` target to the bundle; don't prompt. |
| `executive-assistant` | If context active → stay focused. If absent → render dispatcher view. |
| `whats-next` | Always accepts a bundle argument. Falls back to active context when called bare. |

## Which skills do NOT honor this contract

Skills that are inherently cross-cutting or read-only-about-the-system:

- `sync-*` data fetchers (calendar, sent-mail, received-mail) — always full sync
- `contact-lookup`, `relationship-health` — cross-bundle by design
- `writing-style`, `canva`, `pdf-to-markdown`, `docx-to-markdown` — content tooling, bundle-agnostic
- `/git-commit`, `/debug-report` — infrastructure, bundle-agnostic

## Reading the marker

Claude (or a skill script) should read the file literally. Key regex patterns:

- Bundle id: `^- \*\*Bundle id:\*\* \`(.+?)\``
- Email domains: parse the `**Email:**` bullet in **Focus rules**
- MCP routing: the `## MCP routing` table block (from the client CLAUDE.md)

Scripts can invoke `write_context.py show` to print the raw marker.

## Pivot signals

Even in focused mode, `daily-review` Step 9 surfaces **advisory** cross-bundle items that meet *any* of:

- Follow-up due ≤48h in another bundle
- P1 task in another bundle
- Meeting in another bundle within 24h

Shown as a compact advisory block at the end, never inline in the focused flow. {user} decides whether to pivot.

## Rules

- **Neutral default.** If the marker is ever ambiguous, malformed, or missing — treat as neutral. Never crash.
- **No cross-session persistence.** Do not write bundle state anywhere other than `.claude/active-context.md`. The SessionStart hook's guarantee is the whole architecture.
- **Sub-agents inherit context.** When a context-aware skill dispatches a sub-agent (Task/Agent), pass the bundle id explicitly. Sub-agents can read the marker directly too.
- **Skills honor {user}'s override.** If {user} says "check {workspace} email" while in a client context, run the query — don't block on the mismatch. Announce the override.
