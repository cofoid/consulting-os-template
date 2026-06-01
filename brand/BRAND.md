# Brand Module

Visual identity and document templates — the design system agents use when producing branded output (slides, docs, visuals).

This module starts empty. Populate it with your own assets. Suggested structure:

| Directory / File | Purpose |
|------------------|---------|
| `logos/` | Logo files (PNG + vector) |
| `color-palette.md` | Color system with hex values and usage rules |
| `document-spec.md` | Typography and document styling guide |
| `guide/` | Fuller brand guide — positioning, voice-in-design, ICP (optional) |
| `templates/` | PowerPoint/Word/theme templates |
| `scripts/` | Brand-asset build scripts (optional) |

## Conventions

- **Brand assets are the canonical home** for visual identity. Other modules reference `brand/`, they don't duplicate it.
- **Visual output** (slides, diagrams, infographics) should pull colors and fonts from here so everything stays on-brand.
- Keep `color-palette.md` and `document-spec.md` authoritative — when they change, regenerate derived assets rather than hand-editing copies.
- **Office/PDF assets are gitignored by default.** The root `.gitignore` excludes `*.docx`, `*.xlsx`, `*.pptx`, and `*.pdf` (they're usually generated deliverables). If you want to version brand templates or logos in those formats, force-add them (`git add -f brand/templates/deck.pptx`) or add a `!brand/**` negation to `.gitignore`. Vector/PNG logos (`.svg`, `.png`) track normally.
