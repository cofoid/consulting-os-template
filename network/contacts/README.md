# Contact Narrative Files

Individual markdown files holding relationship detail that doesn't fit the structured fields in `../contacts.jsonl` — history, personal context, preferences, how the relationship has evolved.

This directory starts empty. Files are created by skills like `/meeting-ingestion` and `/inbox-triage` (act mode), or by hand.

- **Naming:** `{contact-id}.md` (matching the `id` in `contacts.jsonl`).
- **Relationship to `contacts.jsonl`:** the JSONL row is the structured source of truth (email, org, tier, last contact); the markdown file is the narrative companion. Don't duplicate structured fields here.
