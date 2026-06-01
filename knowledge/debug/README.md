# Debug Reports

Root-cause writeups for things that went wrong in an agent session — a skill that
misrouted, a script that failed silently, a behavior that recurred. Captured via the
`/debug-report` skill or by hand.

This directory starts empty. It is populated as issues are diagnosed:

- **Naming:** `YYYY-MM-DD-short-name.md` (e.g. `2026-05-14-meeting-review-missing-action-items.md`).
- **What goes here:** what happened, the root cause, the impact, and the fix or
  prevention. Write the root cause and prevention as if a future agent will act on them.
- **Relationship to memory:** a recurring or instructive failure may graduate into a
  `memory/failures.jsonl` entry or a `memory/heuristics.yaml` rule.

## Example report

```markdown
# 2026-05-14 — Example: Skill resolution failed under context pressure

**What happened:** The agent checked the wrong registry to see if a skill was
available and fell back to an inline workaround.
**Root cause:** Looked up the deferred-tools list instead of the skills list.
**Impact:** Lower-quality output; the right tool existed but went unused.
**Prevention:** Name the correct lookup path in the routing doc; revisit if it recurs.
```
