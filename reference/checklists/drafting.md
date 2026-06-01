# Checklist: Drafting

Applies when a skill produces prose a human will read — emails, updates, proposals, white papers, outreach messages, advisory content. Organized around one question: **does captured context exist?** The answer routes the draft down one of two paths.

## Source-first routing (the gate)

1. **Assemble captured context** before drafting anything. For email drafts to a known contact:

   ```bash
   agents/scripts/.venv/bin/python3 agents/scripts/assemble_email_context.py \
     --contact <id-or-email-or-name> [--topic <keyword>] [--days 60]
   ```

   The script returns a JSON bundle with a `source_count: N` field. For other drafting (LinkedIn posts, articles, proposals): load the relevant meeting records, `library/ideas.jsonl` entry, prior drafts in `library/drafts/`, related decision records in `knowledge/decisions/`. `source_count` for those is the number of substantive sources found.

2. **Branch on source_count:**

   | `source_count` | Path | Why |
   |---|---|---|
   | ≥ 1 | **Sourced-draft** | Context exists. Draft from specifics. |
   | 0, first contact / cold outreach / novel content | **Cold-draft** | No captured context by design. Voice carries the quality. |
   | 0, but context should exist (prior meeting, existing thread) | **Stop and report** | Do not generate from LLM defaults. Ask {user} for the pointer. |

## Sourced-draft path

Captured context does the heavy lifting. Voice rides on top.

1. **Emit a provenance block before the draft** listing every source the draft uses — meeting id + transcript line range, FU id, thread subject + date, interaction id, contact narrative path.

   ```
   [provenance]
   - Meeting: MTG-YYYY-MM-DD-NNN ([Contact Name], M/D) — transcript where
     they committed to [specific thing they said]
   - Commitment: FU-YYYY-MM-DD-NNN (inbound, pending) — "[the commitment]"
   - Prior thread: "[subject]" sent YYYY-MM-DD (closed FU-YYYY-MM-DD-NNN)
   [end provenance]
   ```

2. **Draft with citations.** Every substantive sentence either traces to a source in the provenance block or is marked as a proposal (`draft proposal — tell me if this lands`). If a sentence has no traceable source, find one, mark it proposal, or cut it. Do not default to generic warmth to fill gaps — the gaps are the signal.

3. **Light voice check** — scan the draft against the minimum-viable anti-pattern set from §"Voice anti-patterns" below:
   - em dash count = 0
   - generic warm opener = absent
   - generic-artifact flattery = absent
   - hype recap = absent

   The full voice ceremony (writing-style invocation, voice.md read, all named anti-patterns) is NOT required here. Sourced specifics do what voice conventions do in the cold case.

4. **Output a sourced-draft audit block** above the draft:

   ```
   [sourced-draft audit]
   - source_count: N (from assemble_email_context.py)
   - Sources cited in provenance block: {M}
   - Every substantive sentence traces to a source: {yes / marked as proposal}
   - Light voice check: em dashes=0, warm-opener=absent, flattery=absent, hype=absent
   [end audit]
   ```

## Cold-draft path

No captured context. Voice is the primary quality bar. Run the full ceremony.

1. **Invoke `/writing-style`** (the skill, not just the rules).
2. **Read `identity/voice.md`.**
3. **If the source material is thin** (one-line idea outlines, gestural briefs, heading-only notes), do the thin-source audit instead of drafting:
   - Categorize each section/claim/analogy/numeric as (a) explicit in source, (b) carried from adjacent context, or (c) would need to be invented.
   - Produce a gap inventory — present (c) items to {user} as questions, never as prose, never at the same assertoric level as (a)/(b).
   - Wait for {user}'s fill-in. Then draft.
4. **Draft.**
5. **Run every named anti-pattern test from §"Voice anti-patterns"** explicitly. If you can't state a test's result, you didn't run it.
6. **Run the factual and invention self-reviews from §"Source fidelity checks."**
7. **Output a cold-draft audit block** above the draft:

   ```
   [cold-draft audit]
   - /writing-style invoked this turn: yes
   - voice.md read this turn: yes
   - Source material: {cold outreach / thin outline / novel content}
   - Thin-source gap inventory completed (if applicable): {yes / n/a}
   - Named anti-pattern tests:
     - em dash count: {N}
     - generic warm opener: {present / absent}
     - generic-artifact flattery: {present / absent}
     - hype recap: {present / absent}
     - rhetorical question opener: {present / absent}
     - manufactured parallels / four-act arc: {present / absent}
     - sentence fragments / AI slop / throat-clearing / hedging: {present / absent}
   - Factual self-review: {yes / n/a}
   - Invention self-review: {yes}
   [end audit]
   ```

## Audit-block discipline (both paths)

The audit block is a gate, not a decoration. **Skipping it means the checks were skipped.** Drafting without the block is a checklist violation. If a required row is `no` or `present`, stop and fix before presenting. The audit precedes the draft in the same response — {user} sees it above the draft itself.

History: the drafting checklist has been skipped in documented sessions (see `knowledge/debug/` reports on skipped drafting checks). Loading rules and applying rules are two separate actions. The audit block is how you demonstrate the second.

## Voice anti-patterns (named tests)

Referenced from both paths. Run the applicable subset per the path's voice check.

- **Em dashes.** Count them. Any count > 0 is a violation. Replace with period, colon, or comma.
- **Generic warm openers.** "Hope April's treating you well," "Hope your week's going great," "Hope you're doing well." LLM-default openers. Delete or replace with something grounded in the actual context — a recent thread, a specific observation, a mutual.
- **Generic-artifact flattery.** Praise of something non-specific ("your newsletter is a sharp resource," "love what you're building," "great post"). If the praise isn't grounded in a concrete observation OR attributed to a specific third party (the "[Name] shared how well they think you're doing" pattern in voice.md), delete it.
- **Hype recap.** Superlative characterization after a concrete example ("the single biggest unlock," "one of the most interesting things"). If the example was good, the reader gets it. Delete the superlative.
- **Rhetorical question openers.** "Ever wondered why...?" / "What if I told you...?" Delete.
- **Manufactured parallel constructions.** Triads, quartets, or other rhythmic structures that aren't load-bearing. Prefer one clear sentence.
- **Four-act LinkedIn arc.** Setup → tension → reveal → takeaway. If the draft traces that shape and it wasn't actually {user}'s experience, flatten it.
- **Sentence fragments, AI slop vocab, throat-clearing, excessive hedging.** Per voice.md.

## Source fidelity checks

Referenced from the cold-draft path. Applied implicitly by the provenance block on the sourced-draft path.

- **Factual self-review.** For every specific claim about a person, meeting, or event in the draft: verify against the source record (contact file, meeting record MTG-*, transcript), not from memory or Granola AI summaries. Granola AI summaries are leads, not facts. If you don't have a source for a claim (location, role, detail), omit it or ask {user} — never fabricate specificity.
- **Invention self-review.** Scan the draft for any content that was NOT in the source material or established in adjacent context: analogies, historical parallels, numeric specifics, third-party framings, hypothetical examples. Each must trace to a source. If a sentence or paragraph can't be traced, mark it `draft proposal — tell me if this lands` or cut it and ask {user}.
