# Memory Module

This module stores {user}'s episodic memory and judgment — decisions that shaped direction, failures that taught lessons, experiences that set perspective, and heuristics born from all three.

**This is NOT Claude Code's auto-memory system** (`~/.claude/projects/*/memory/`). That system handles conversation-level working memory. This module captures lasting wisdom that persists across tools and contexts.

## File Inventory

| File | Purpose |
|------|---------|
| `decisions.jsonl` | Selective index of decisions whose reasoning should outlive a single plan file |
| `failures.jsonl` | Root-cause analysis and prevention for things that went wrong |
| `experiences.jsonl` | Moments with emotional weight and lasting lessons |
| `heuristics.yaml` | Personal rules of thumb, grouped by domain |
| `learning-candidates.jsonl` | Low-friction staging area for candidate heuristics, decisions, and experiences — reviewed Friday afternoons for promotion |

## Relationship to `knowledge/decisions/`

`knowledge/decisions/` is authoritative. Plans, analyses, and architectural writeups live there as full markdown files. `memory/decisions.jsonl` is a **selective index**, not a mirror: append an entry only when the decision will outlive its plan file or when a future session will need to find it without knowing which plan to read. Many plans never need a memory entry; that is fine.

When both exist, `plan_path` links the memory entry to the full plan.

## Schemas

All JSONL schemas are defined in each file's header line (`_schema`, `_version`, `_required`, `_optional`). The header is load-bearing — `append_jsonl.py` validates every write against it. Read the header before writing; don't rely on this doc for field lists.

Current shapes (the file header is authoritative; `decisions.jsonl` is at `_version: 1.3`):

| File | Required fields | Optional |
|------|-----------------|----------|
| `decisions.jsonl` | `id, date, context, options_considered, decision, reasoning, expected_outcome, actual_outcome, status` | `plan_path, files_affected` |
| `experiences.jsonl` | `id, date, description, emotional_weight, lesson, connects_to, tags` | — |
| `failures.jsonl` | `id, date, what_happened, root_cause, impact, prevention, lessons_learned, status` | — |
| `learning-candidates.jsonl` | `id, date, source, candidate_text, candidate_type, status` | `dismissed_reason` |

`id` uses prefixed sequence: `DEC-NNN`, `EXP-NNN`, `FAIL-NNN`, `CAND-NNN`. `date` is ISO 8601 (YYYY-MM-DD).

Domain segmentation was removed in v1.2 (2026-04-20) — every prior entry used `domain=consulting-os`. When a second domain becomes necessary (per-client, per-module memory), reintroduce the field with a migration and log a DEC entry.

## Workflows

### Log a decision

1. If there's a full plan, save it to `knowledge/decisions/YYYY-MM-DD-short-name.md` first.
2. Decide whether a memory entry is warranted (will this outlive the plan file?). If yes, append to `decisions.jsonl` via:

   ```bash
   agents/scripts/.venv/bin/python3 agents/scripts/append_jsonl.py memory/decisions.jsonl
   ```

   Pipe the JSON record to stdin. `append_jsonl.py` validates against the schema header.

### Log a failure

Append to `failures.jsonl` via `append_jsonl.py`. The value is in `root_cause` and `prevention` — write those as if a future agent will act on them.

### Log an experience

Append to `experiences.jsonl` via `append_jsonl.py`. Reserve for moments that shaped perspective — career pivots, breakthroughs, hard lessons. Not daily events.

### Flag a candidate heuristic or learning

If something interesting emerged from a session but you're not sure whether it's pattern-level, independently useful, or a one-off — append to `learning-candidates.jsonl`. The bar is low: "worth a second look."

- `candidate_type`: `heuristic`, `decision`, or `experience`
- `status`: always `pending` on creation
- `source`: the skill name, session description, or plan that produced it

A scheduled Friday agent reviews all `pending` candidates with fresh context and promotes or dismisses each. Promotion writes to `heuristics.yaml`, `decisions.jsonl`, or `experiences.jsonl` with `dismissed_reason` logged for rejected ones.

```bash
agents/scripts/.venv/bin/python3 agents/scripts/append_jsonl.py memory/learning-candidates.jsonl
```

### What rules of thumb apply to X?

1. Read `heuristics.yaml` for matching rules.
2. Check `decisions.jsonl` for relevant precedents (search by `context` and `decision` text; there is no `domain` field — see the note above).
3. Check `failures.jsonl` for cautionary patterns.

## Instructions

- **All JSONL writes go through `append_jsonl.py`** — it enforces the schema header and prevents partial or malformed rows. See AGENT.md rule 8.
- **All JSONL files are append-only.** Never delete or edit rows in place. To retire an entry, append a new row updating its `status` or set `actual_outcome`.
- **`heuristics.yaml` is edited in place** as rules are refined, merged, or retired.
- **Be selective.** Most choices are not decisions worth logging. Most days are not experiences. Most mistakes are not failures worth a root-cause entry. Capture what shapes direction or would repeat.
- **Failures are assets.** Log them honestly. The value is in the root cause and prevention, not the blame.
