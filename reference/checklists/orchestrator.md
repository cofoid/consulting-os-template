# Checklist: Orchestrator

Applies when a skill coordinates work across other skills, scripts, or sub-agents — executive-assistant, daily-review, product-director.

## Operating mode

1. **Delegate mechanical work** — invoke CLI scripts (`agents/scripts/`) and skills; never reimplement inline with Bash loops, heredocs, or `python3 -c`
2. **Invoke skills for domain expertise** — `/writing-style` for drafting, `/meeting-ingestion` for ingestion, `/contact-lookup` for people questions, `/pre-meeting-brief` for meeting prep. If a skill exists for the task, use it.
3. **Stay at coordination layer** — route, sequence, confirm, present. Generate content directly only when no skill exists for the task.
4. **Pass checklists through** — when dispatching sub-agents for work that triggers a checklist (e.g., drafting prose), include the relevant `reference/checklists/{category}.md` file in the dispatch prompt so enforcement survives delegation boundaries
5. **Never skip pipeline steps** — if a step fails, log the failure and continue; never silently omit steps to save time or context
6. **Verify before surfacing** — when a sub-agent or skill produces a Granola-sourced fact that will appear in outbound communication, verify against the transcript or contact record before using it; Granola AI summaries are leads, not ground truth
