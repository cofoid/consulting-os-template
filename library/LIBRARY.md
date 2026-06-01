# Library Module

The writing and reference archive — where ideas become drafts and drafts become published work, plus reusable reference material.

This module starts mostly empty. Populate it as you write. Suggested structure:

| Directory | Purpose |
|-----------|---------|
| `ideas.jsonl` | Append-only idea capture (one line per idea: title, note, tags, date) |
| `posts.jsonl` | Append-only log of published pieces (title, platform, published_date, path) |
| `drafts/` | Work-in-progress pieces |
| `blog/` | Published or near-final blog posts |
| `linkedin-posts/` | LinkedIn posts (+ `assets/` for generated visuals) |
| `white-papers/` | Long-form pieces |
| `presales/` | Reusable engagement frameworks and proposal building blocks |
| `prompts/` | Reusable prompt templates |

## Conventions

- **`ideas.jsonl` is append-only.** Archive with `"status": "archived"`; never delete.
- **Drafting reads voice first.** Any piece created here goes through `identity/voice.md` and the `/writing-style` skill.
- **Naming.** Date-suffix versioned deliverables as `name_YYYY-MM-DD.md`; multiple same-day revisions append `-vN`.

## Workflow: ideate → draft → publish

1. Capture the idea in `ideas.jsonl`.
2. Draft in `drafts/` (apply voice).
3. On publish, move to the platform directory (`blog/`, `linkedin-posts/`, `white-papers/` — create it on first use) and append a row to `posts.jsonl` via `agents/scripts/append_jsonl.py`.
