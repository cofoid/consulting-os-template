# Feature Lifecycle

State machine for OS features from ideation through completion.

## States

| State | Definition | Location |
|-------|-----------|----------|
| **Backlog** | Identified but not yet prioritized for work | `operations/backlog.md` |
| **Planned** | Selected for implementation, not yet specced | `operations/roadmap.md` → Planned |
| **Specced** | Spec written and approved by {user} | `operations/roadmap.md` → In Progress |
| **In Progress** | Engineer actively implementing | `operations/roadmap.md` → In Progress |
| **Review** | Implementation complete, QA validating | `operations/roadmap.md` → In Progress |
| **Done** | QA passed, retro captured | `operations/roadmap.md` → Done |
| **Deferred** | Deprioritized with documented reason | `operations/roadmap.md` → Deferred |

## Transitions

```
Backlog ──(triage selects)──→ Planned
Planned ──(PM writes spec)──→ Specced
Specced ──({user} approves)──→ In Progress
In Progress ──(Engineer done)──→ Review
Review ──(QA passes)──→ Done
Review ──(QA fails)──→ In Progress (re-dispatch to Engineer)
Any ──(deprioritized)──→ Deferred
Deferred ──(reprioritized)──→ Planned
```

## Gate Requirements

### Backlog → Planned
- **Who triggers:** Director (triage or plan mode)
- **Required:** OKR alignment check, priority assigned (P0-P3)
- **Artifact:** Entry added to roadmap.md Planned section

### Planned → Specced
- **Who triggers:** Director (kick-off mode) → PM agent
- **Required:** Feature spec in `knowledge/decisions/YYYY-MM-DD-{name}.md`
- **Spec must include:** Problem statement, phases, schema changes, skill changes, integration points, acceptance criteria
- **Artifact:** Spec file created, roadmap updated with spec path

### Specced → In Progress
- **Who triggers:** {user} (approval)
- **Required:** {user} has reviewed and approved the spec
- **Artifact:** Roadmap entry updated with start date

### In Progress → Review
- **Who triggers:** Director → dispatches QA agent
- **Required:** Implementation committed, Engineer signals completion
- **Artifact:** QA review report

### Review → Done
- **Who triggers:** Director (after QA passes)
- **Required:** QA checklist passes, retro captured
- **Artifacts:** Retro section appended to decision record, `memory/decisions.jsonl` entry, roadmap moved to Done
- **Knowledge capture:** Check for failures.jsonl entry, heuristics.yaml update, experiences.jsonl entry per AGENT.md §5

### Any → Deferred
- **Who triggers:** Director or {user}
- **Required:** Documented reason
- **Artifact:** Roadmap entry moved to Deferred with reason
