# Identity Module

Personal brand, voice, positioning, and biographical materials for {organization}.

## File Inventory

| File               | Format | Purpose                                                                                              |
| ------------------ | ------ | ---------------------------------------------------------------------------------------------------- |
| voice.md           | md     | Tone, style, anti-patterns, platform adaptations.**MUST be read before any content creation.** |
| brand.md           | md     | Positioning, expertise areas, target audience, content pillars.                                      |
| values.yaml        | yaml   | Core principles, beliefs, decision framework.                                                        |
| bio-variants.md    | md     | Platform-specific bios (LinkedIn, conference, short, long).                                          |
| biography.md       | md     | Full narrative biography.                                                                            |
| value-statement.md | md     | Core value proposition for consulting practice.                                                      |

## Billing

> Fill in your billing identity (legal/business name, billing address, payment terms, invoicing email, tax ID if relevant) — or delete this section if you don't invoice from this OS. Agents reference it when drafting invoices or payment instructions.

## External Reference

Detailed professional history lives outside this repo at `~/resume/` — keep it there, reference it, never copy it in (per the "no duplication" rule). Key files:

- `summaries.md` — Role summaries by position
- `experience.md` — Full work history
- `projects.md` — Notable project details
- `education.md` — Degrees and certifications
- `technologies.md` — Technical skills inventory

> Note: `~/resume/` is a separate, optional repo on your machine. If you don't have one, the workflows above degrade to using `bio-variants.md` and `brand.md` alone.

## Workflows

### Update bio for platform X

1. Read `bio-variants.md` for existing versions
2. Reference `~/resume/summaries.md` for current role details
3. Apply `voice.md` tone and style rules
4. Update the target platform variant in `bio-variants.md`

### Draft content

1. Read `voice.md` FIRST — non-negotiable
2. Check `brand.md` for topic alignment and content pillars
3. Draft using voice guidelines
4. Review against anti-patterns in `voice.md` before finalizing

### Describe expertise

1. Read `value-statement.md` for positioning
2. Check `brand.md` for expertise areas and audience framing
3. Reference `~/resume/projects.md` for concrete examples
4. Draft using `voice.md` tone

### Refresh positioning

1. Read `brand.md` for current state
2. Pull latest experience from `~/resume/experience.md`
3. Check `values.yaml` for alignment
4. Update `brand.md` and `value-statement.md` as needed

## Instructions

- `voice.md` is ALWAYS read before any writing task. No exceptions.
- Never duplicate resume content into identity files. Reference `~/resume/` instead.
- Keep `voice.md` under 300 lines. Front-load distinctive patterns in the first 100 lines.
- `values.yaml` drives decision-making guidance. Update it rarely and deliberately.
- `bio-variants.md` should cover at minimum: LinkedIn headline, conference bio, one-paragraph, and full bio.
- When creating new content, check `brand.md` content pillars to stay on-message.
