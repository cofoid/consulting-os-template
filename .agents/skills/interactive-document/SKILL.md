---
name: interactive-document
description: "Process inline annotations in markdown documents. {user} annotates docs with HTML-comment blocks (<!-- @verb: body -->) placed next to the passage they reference. This skill finds open annotations, acts on each, appends a response inline, and marks them resolved. Triggers on: process annotations, process my notes, act on my comments, resolve annotations, work through my annotations, /interactive-document, or when the user pastes/references a doc containing open <!-- @... --> blocks."
---

# Interactive Document

{user} annotates markdown documents with HTML-comment blocks. This skill resolves those annotations inline — the file is the persistence layer, git tracks history.

## Annotation convention

**Default (inline, passage is implicit from position):**
```markdown
The vendor's marketing claim — "40% fewer errors on average"
<!-- @verify: find a peer-reviewed source for this magnitude -->
— is widely cited...
```

**Range (for spans, or when annotation is not adjacent to the passage):**
```markdown
<!-- @rewrite[anchor: "The strategic overhang...managed decline."]: tighter, cut the hedging -->
```
Anchor syntax: `"start text...end text"` — `...` means "everything between." Used sparingly; inline position covers ~95% of cases.

**Verbs:**

| Verb | Action |
|------|--------|
| `{user}` (or omitted) | Freeform — read surrounding context, respond |
| `deeper` | Expand on the passage with more detail |
| `verify` | Fact-check the claim, cite sources |
| `rewrite` | Propose a tighter/clearer version of the passage (response only, don't touch source) |
| `xref(path)` | Read the referenced path, compare alignment with the passage |
| `research` | Dispatch an Explore/general-purpose sub-agent for external research |

Unknown verbs: treat as `{email}`, note in response.

**Response format** (skill writes this, {user} doesn't):
```markdown
<!-- @response[YYYY-MM-DD]: response body -->
```

**Resolved annotation** (skill rewrites the opening verb):
```markdown
<!-- @{email}-resolved: original body -->
<!-- @response[2026-04-24]: response body -->
```
Resolved annotations stay in the file. Git history is the audit trail. {user} deletes manually when they stop being useful.

## Workflow

### 1. Parse invocation

- `/interactive-document {file.md}` — process annotations in one file
- `/interactive-document list [path]` — list open annotations across a path (read-only)
- No file given + active client context → offer to scan that client's workspace

### 2. Find open annotations

Grep for `<!-- @[a-z_]+(\(.+\))?(\[anchor:)?` in the target file. Match only opening annotations where the verb does NOT end in `-resolved`. For each: capture line number, verb, optional anchor, body.

Zero open annotations → report and exit.

### 3. Present the plan

Show {user} a numbered list:
```
1. [L42] @deeper — what's the stack and who runs it?
2. [L87] @verify — anchor: "40% fewer errors" — find peer-reviewed source
3. [L112] @{email} — worth cross-referencing with the related brief?
```
Ask: "Process all, a subset, or pick one?" Wait for answer. **This is the draft-review gate — never act without confirmation.**

### 4. Execute per annotation

1. Read ±20 lines around the annotation for context. If anchor present, verify the text exists; if missing, flag to {user} before proceeding.
2. Dispatch by verb (see table).
3. Draft a short response — one tight paragraph or bulleted list. Don't rehash the source; assume reader has it open.
4. Invoke `/writing-style` for any prose response.
5. Show the response to {user} for approval before writing to the file.

For files with >5 approved annotations, chunk into groups of 3-5 with approval between chunks.

### 5. Write and mark resolved

After approval, for each annotation:
1. Edit the opening verb: `@verb` → `@verb-resolved`.
2. Insert `<!-- @response[YYYY-MM-DD]: ... -->` on the line immediately after.

Use Edit tool (`old_string` / `new_string`) per annotation. Never rewrite the whole file.

**Never modify passages outside annotation blocks** unless verb is `rewrite` AND {user} has explicitly approved applying the rewrite to the source (default: rewrite lives in the response; {user} hand-applies).

### 6. Report

Summarize: N processed, M remaining, any failures (missing anchor, unknown verb).

## `list` subcommand

Grep across path for `<!-- @[a-z_]+` (excluding `-resolved`). Group by file. Print `{file}:{line} @verb — {body snippet}`. Include total count. Read-only.

## Rules

- **Inline responses, no sidecars.** File is authoritative.
- **Resolved annotations persist.** Never delete — git is the audit trail.
- **Anchor verification.** If anchor text is missing from the current doc, surface before acting.
- **Draft-review gate.** Every response {user} hasn't seen gets shown first.
- **Voice.** `/writing-style` applies to every prose response.
