# Decision Records

Authoritative home for plans, analyses, and architectural writeups. Each significant
decision lives here as a full markdown file. `memory/decisions.jsonl` is a *selective
index* into this directory — it points back here via `plan_path` when a decision's
reasoning needs to outlive its plan file.

This directory starts empty. It is populated as you work:

- **Naming:** `YYYY-MM-DD-short-name.md` (e.g. `2026-05-20-client-workspace-isolation.md`).
- **Plans:** plan artifacts captured from plan-mode land in `decisions/plans/`.
- **What goes here:** the full narrative — context, options considered, the decision,
  the reasoning, and the expected outcome.
- **What goes in `memory/decisions.jsonl`:** a short structured index entry, only when
  the decision will be referenced later without knowing which plan file to open.

## Example record

```markdown
# 2026-05-20 — Example: Adopt a single source of truth for contacts

**Context:** Contact data was drifting between two files.
**Options considered:** (a) keep both and sync, (b) collapse to one, (c) database.
**Decision:** Collapse to one append-only JSONL plus a derived read model.
**Reasoning:** Two editable surfaces guarantee drift.
**Expected outcome:** No more reconciliation passes; one write path.
```
