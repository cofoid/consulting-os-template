# Skill Architecture

## Summary

Claude Code skills provide domain-specific instructions that produce better results than working from scratch. Skills are developed in `.agents/skills/` and activated for Claude Code via symlinks in `.claude/skills/`. The system uses progressive disclosure — metadata triggers loading, SKILL.md provides instructions, and bundled resources (scripts/, references/, assets/) are loaded on demand.

## Directory Convention

```
.agents/skills/       → Canonical source of truth. Real directories with SKILL.md + resources.
.claude/skills/       → Activation layer. Symlinks to ../../.agents/skills/<name>.
~/.claude/skills/     → User-level skills (apply across all projects).
agents/scripts/       → Python utilities called by skills. NOT skills themselves.
```

**Why two directories?** Claude Code discovers skills by scanning `.claude/skills/`. The `.agents/` directory is the project's organizational choice for where skill source files live. Symlinks bridge these two concerns — one source of truth, one discovery interface.

**Why `agents/scripts/` is NOT `.agents/scripts/`:** Dotfile directories (`.agents/`, `.claude/`) are Claude Code plumbing — things Claude discovers and triggers. Visible directories (`agents/`) are project automation — scripts that skills invoke. Mixing them would blur the boundary.

## Skill Structure

```
skill-name/
├── SKILL.md          # Required: YAML frontmatter (name, description) + instructions
├── scripts/          # Optional: executable code bundled with the skill
├── references/       # Optional: docs, templates, patterns
└── assets/           # Optional: templates, icons, fonts
```

The `description` field in SKILL.md frontmatter determines when Claude auto-triggers the skill.

## Installing Skills

### From `npx skill` (Vercel skills.sh)

`npx skill` installs directly into `.claude/skills/`. After installing:

1. Move the real directory: `mv .claude/skills/<name> .agents/skills/<name>`
2. Create the symlink: `cd .claude/skills && ln -s ../../.agents/skills/<name> <name>`
3. Add permission entries to `.claude/settings.json`: `"Skill(<name>)"` and `"Skill(<name>:*)"` in the `allow` array
4. Verify: `ls -la .claude/skills/<name>` should show the symlink

### Creating new skills

Use the `/skill-creator` skill. It handles placement in `.agents/skills/` and symlink creation. After creating, add `Skill(<name>)` and `Skill(<name>:*)` to `.claude/settings.json`.

### Knowledge bases (research artifacts)

Research outputs are not skills. They live as plain markdown under `knowledge/research/{Topic}/` — chunked by theme, with an `INDEX.md` file index, the original `prompt.md`, and a `research_report_*.md` raw archive. Load specific files on demand; don't read the full folder. The `/conducting-deep-research` skill writes directly into this layout.

## Decisions

- **2026-03-16**: Knowledge base skills live in `.agents/skills/` with symlinks, same as all other skills
- **2026-03-16**: User-level skills (like writing-style) live in `~/.claude/skills/` and apply across all projects
- **2026-03-24**: Removed `memory-management` skill — it was a community skill designed for a corporate team memory architecture (glossary, people profiles, project codenames) that conflicts with consulting-os's native data model (contacts in `network/`, clients in `clients/`, decisions in `memory/`)

## Gotchas

- Skill descriptions must be precise — too broad and the skill fires on unrelated tasks, too narrow and it never triggers
- The `skill-creator` skill has an eval framework for testing trigger accuracy
- After `npx skill` install, always move to `.agents/skills/` and create symlink — otherwise the skill exists only in `.claude/skills/` and isn't versioned properly
- Skills that call Python scripts reference `agents/scripts/` paths, not bundled scripts — the shared `.venv` is in `agents/scripts/.venv/`
