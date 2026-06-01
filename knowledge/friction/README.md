# Friction Logs

Catalogs of recurring friction observed while working — permission prompts that fire
too often, manual steps that should be scripted, skills that get bypassed. The durable
artifact is this markdown catalog, not the transient evidence (screenshots are
gitignored).

This directory starts empty. It is populated during friction sweeps:

- **Naming:** `YYYY-MM-DD-friction-sweep-catalog.md` or a topic slug.
- **What goes here:** each friction incident — what triggered it, how often it recurs,
  and a candidate fix. Three sightings of the same shape is a common bar for acting.
- **Relationship to backlog:** confirmed friction graduates into an `operations/backlog.md`
  enhancement with a link back to the catalog.

## Example entry

```markdown
## Incident: compound Bash command prompts on every run

**Trigger:** `cd path && ls` prompts because the allowlist matches the first token.
**Frequency:** 3 sightings in one session.
**Candidate fix:** Use Glob/Read with absolute paths instead of `cd && ls` chains.
```
