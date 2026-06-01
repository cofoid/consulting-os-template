# Python Conventions

Load-bearing rules for Python work in consulting-os. Opinionated on purpose — no isolation, no per-skill venvs, no lock files. Shared venv, pinned deps, relative paths, scripts not heredocs.

## The shared venv

All Python executes in `agents/scripts/.venv/`. There is no second venv. Skills never create their own.

- **Interpreter:** `agents/scripts/.venv/bin/python3` — always. Relative to repo root.
- **Python version pin:** 3.12+ (current venv: 3.14). Pin to a concrete minor when creating the venv; don't let macOS `python3` drift swap it out silently.
- **Location:** `agents/scripts/.venv/` — never elsewhere. Never `~/.venv/`, never skill-local.

## Rules

### 1. Venv-first execution

Every Python invocation uses the venv interpreter by relative path:

```bash
agents/scripts/.venv/bin/python3 agents/scripts/foo.py
```

System `python3` is banned. Reasons: it bypasses pinned deps, breaks the permission patterns in settings.json, and varies by machine. If a script runs under system Python the pins are meaningless and the regression surface is wide open.

### 2. Scripts, not heredocs

If Python work is more than ~3 lines, it belongs in a file under `agents/scripts/` or `.agents/skills/{skill}/scripts/`. Invoked via the venv interpreter.

Multi-line `python3 -c "blob"` and heredocs (`<<EOF`) are banned. They bypass auto-approval permissions and hide from version control. See `memory/feedback_file_mods_use_tools.md`.

### 3. Script location

Two directories only:

| Directory | Use for |
|---|---|
| `agents/scripts/` | Shared CLI helpers called by three or more skills, or canonical utilities (sync_calendar, reconcile_followups, append_jsonl, etc.) |
| `.agents/skills/{skill}/scripts/` | Skill-local scripts called by a single skill |

Default to skill-local. Promote to `agents/scripts/` only after three skills would use it (per `memory/feedback_three_sightings_earns_a_script.md`). Below three, inline.

### 4. Dependencies are pinned, one source of truth

`agents/scripts/requirements.txt` is the only requirements file in the repo. All skill scripts inherit from it. No per-skill `requirements.txt`.

Pin style:

- **ML libraries with API surface risk** (marker-pdf, anything loading models) → `==` exact pin. These break hardest on minor upgrades.
- **Core libraries with stable APIs** → `~=` minor-pin (e.g., `requests~=2.32`). Patch updates flow in automatically; minors require an explicit bump.
- **Small single-purpose libs** → `~=` minor-pin.

Bare names (`mammoth`, `marker-pdf` with no version) are not allowed. Every line has a version constraint.

### 5. Dependency add/upgrade procedure

One dep change per commit. The procedure:

1. Edit `agents/scripts/requirements.txt` — add new pin or bump existing.
2. `agents/scripts/.venv/bin/pip install -r agents/scripts/requirements.txt`
3. Run the primary caller once to confirm the script still works.
4. Commit the `requirements.txt` change alongside any code that depends on the new version.

Never `pip install X` without the `requirements.txt` update. The pin file is the source of truth; the installed venv is derived state.

### 6. Transitive conflicts — escape hatch, not default

When two scripts need incompatible versions of a shared transitive (numpy<2 vs numpy>=2 is the stock example), the answer is **pick one and update the other skill** — not "add isolation." Isolation re-earns the three-venv upgrade surface this convention was designed to kill.

Conflict count today: zero. If one lands, handle it case-by-case. Don't preemptively refactor.

### 7. Third-party library debugging policy

When a third-party library fails at runtime, the agent response is:

1. Retry the skill's documented fallback if one exists (per SKILL.md failure-mode section).
2. Stop and surface to {user}. Report the failure, the library version, and the primary-call signature.

**Do NOT spelunk library source to patch it inline.** Library breaks are repo-level fixes (bump the pin, fix the caller, or swap the dep) — not in-session puzzles. This rule exists because of the 2026-04-13 pdf-to-markdown session where the agent spent 7 tool calls inside marker-pdf internals before {user} called it off.

### 8. SKILL.md failure-mode sections are mandatory for script-running skills

Every skill that wraps a third-party tool documents the primary-failure response. Template:

```
## Failure modes

**Primary engine fails (<specific error signature>):** retry with `--engine <fallback>`.
**Both engines fail:** stop and report to {user}. Do not attempt to fix the library.
```

Without a failure-mode section, the agent improvises, and improvisation in Python debugging means spelunking.

### 9. Bootstrap / reset

If the venv wedges or a new machine needs setup:

```bash
python3.12 -m venv agents/scripts/.venv && \
  agents/scripts/.venv/bin/pip install -r agents/scripts/requirements.txt
```

Use the pinned Python minor. Do not accept whatever `python3` resolves to — that's how pins drift.

### 10. Relative paths, always

The venv interpreter path is **always** relative to repo root: `agents/scripts/.venv/bin/python3`. Absolute paths (`/Users/{user}/...`) break the permission patterns in `settings.json`, don't survive devcontainer moves, and are not portable across machines. Per AGENT.md Rule 8.

## What this convention deliberately excludes

- **Lock files** (`pip-compile`, `uv lock`) — nice-to-have but not load-bearing without multi-developer concerns.
- **Migration to uv** — uv is faster and stricter, but pip works today and the migration isn't urgent. Revisit if dep-management pain returns.
- **pyproject.toml** — adds formality without solving the silent-drift problem that motivated this convention.
- **Per-skill isolation** — see Rule 6.

Revisit these if the codebase grows multi-contributor or if dep conflicts actually surface.
