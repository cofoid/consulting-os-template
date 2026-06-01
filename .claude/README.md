# `.claude/` — Claude Code project config

This directory holds Claude Code's project-level configuration and hooks for the OS.

## What ships here

| Path | Purpose |
|------|---------|
| `hooks/guard-append-only.py` | PreToolUse hook — denies direct Edit/Write on append-only JSONL data files, routing writes through `agents/scripts/append_jsonl.py` so schema validation isn't bypassed. Stdlib-only. |
| `hooks/clear-active-context.py` | SessionStart hook — deletes `.claude/active-context.md` so each session starts in neutral (no client bundle focused). Stdlib-only. |

The third hook, `agents/scripts/bash_safety_hook.py`, lives with the scripts (it's
referenced by AGENT.md Rule 8) and blocks unsafe compound Bash commands.

**The hooks are inert until you wire them in `settings.json`.** Nothing here
changes Claude Code's behavior on its own.

## Enabling the guardrails

AGENT.md Rule 8 and `reference/context-aware-skills.md` assume a `settings.json`
that registers these hooks and an allowlist that reduces permission prompts.
This file is **not shipped pre-applied** — a project `settings.json` grants tool
permissions, so you should review and opt in deliberately. To enable it, create
`.claude/settings.json` with:

```json
{
  "permissions": {
    "allow": [
      "Read", "Edit", "Write", "Glob", "Grep", "WebFetch", "WebSearch",
      "Agent", "ToolSearch",
      "Skill(writing-style)", "Skill(writing-style:*)",
      "Skill(interactive-document)", "Skill(interactive-document:*)",
      "Skill(executive-assistant)", "Skill(executive-assistant:*)",
      "Skill(product-director)", "Skill(product-director:*)",
      "Bash(ls:*)", "Bash(cat:*)", "Bash(head:*)", "Bash(tail:*)",
      "Bash(wc:*)", "Bash(du:*)", "Bash(find:*)", "Bash(grep:*)",
      "Bash(rg:*)", "Bash(sed:*)", "Bash(awk:*)", "Bash(jq:*)",
      "Bash(sort:*)", "Bash(uniq:*)", "Bash(diff:*)", "Bash(stat:*)",
      "Bash(echo:*)", "Bash(date:*)", "Bash(mkdir:*)", "Bash(cp:*)",
      "Bash(mv:*)", "Bash(ln:*)", "Bash(touch:*)", "Bash(test:*)",
      "Bash(realpath:*)", "Bash(basename:*)", "Bash(dirname:*)",
      "Bash(git:*)", "Bash(gh:*)", "Bash(python3:*)",
      "Bash(agents/scripts/.venv/bin/python3:*)",
      "Bash(agents/scripts/.venv/bin/python3 agents/scripts/append_jsonl.py:*)",
      "Bash(agents/scripts/.venv/bin/pip:*)"
    ]
  },
  "hooks": {
    "SessionStart": [
      { "hooks": [ { "type": "command",
        "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/clear-active-context.py\"",
        "timeout": 5 } ] }
    ],
    "PreToolUse": [
      { "matcher": "Edit|Write|NotebookEdit", "hooks": [ { "type": "command",
        "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/guard-append-only.py\"",
        "timeout": 5 } ] },
      { "matcher": "Bash", "hooks": [ { "type": "command",
        "command": "python3 \"$CLAUDE_PROJECT_DIR/agents/scripts/bash_safety_hook.py\"",
        "timeout": 5 } ] }
    ]
  }
}
```

Notes:
- The hooks run under **system `python3`** (they're stdlib-only), so they work
  before you build the venv.
- `settings.local.json` is gitignored — put machine-specific overrides (e.g.
  `$ORS_API_KEY` for `/distance-lookup`) there, not in `settings.json`.
- Tighten or loosen the Bash allowlist to taste; the `bash_safety_hook.py`
  structurally blocks unsafe compound commands regardless of the allowlist.
