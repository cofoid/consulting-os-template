# Knowledge Module

This module stores what {user} knows and is learning — bookmarks, research, notes, and architectural decisions.

## File Inventory

| File / Directory | Purpose |
|------------------|---------|
| `bookmarks.jsonl` | Saved resources with tags and notes |
| `learning.yaml` | Skills and learning goals, current tracks |
| `research/` | Deep-dive research notes (topic-name.md) |
| `INDEX.md` | Table of contents for knowledge topics |
| `decisions/` | Plan archives — full reasoning behind significant builds and changes |
| `debug/` | Root-cause writeups for things that went wrong in a session |
| `friction/` | Catalogs of recurring workflow friction and candidate fixes |
| `skill-architecture.md` | Decision record on skill organization |
| `messaging-architecture.md` | Decision record on email routing |

## Workflows

### Research topic X

1. Check `bookmarks.jsonl` for existing resources on the topic
2. Check `library/` for existing content that covers it
3. Conduct research (web search, reading, synthesis)
4. Save output to `research/` (deep analysis or quick capture)
5. Log any valuable sources to `bookmarks.jsonl`

### What do I know about X?

1. Search `bookmarks.jsonl` for tagged resources
2. Search `research/` for existing write-ups
3. Check `library/` for published or reference content on the topic

### Update learning goals

1. Read `learning.yaml` for current skills and learning tracks
2. Add, update, or reprioritize learning goals
3. Mark completed tracks and note key takeaways

## Instructions

- **bookmarks.jsonl is append-only.** Never delete entries. Archive with `"status": "archived"`.
- **Research docs** use descriptive filenames: `topic-name.md`. Include date, sources, and key takeaways.
- **Decision records** (skill-architecture.md, messaging-architecture.md) document significant architectural choices with context, options considered, and rationale.
- **Plan archives** go in `decisions/`. After completing a significant plan, save it as `YYYY-MM-DD-short-name.md`. The corresponding `memory/decisions.jsonl` entry should include `"plan_path": "knowledge/decisions/YYYY-MM-DD-short-name.md"` for cross-reference.
- **learning.yaml** is edited in place as goals shift and tracks progress.
- **INDEX.md** serves as a table of contents with "Load when..." guidance. Update it when adding new topic files.

## Schema: bookmarks.jsonl

```jsonl
{"url": "", "title": "", "tags": [], "notes": "", "source": "", "date": "YYYY-MM-DD"}
```

Required fields: `url`, `title`, `date`. All others optional.
