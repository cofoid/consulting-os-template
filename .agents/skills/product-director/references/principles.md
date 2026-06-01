# Design Principles

These are the non-negotiable design principles for all work on this OS. Every sub-agent must load this file before producing output. The Director and QA agent validate work against this checklist.

---

## 1. Append-Only JSONL

Never delete JSONL entries. Archive with `"status": "archived"`. Every JSONL data file starts with a schema header: `{"_schema": "name", "_version": "X.Y", "_description": "..."}`.

**How to check:** Search for delete/remove operations on JSONL files. Verify schema headers on new files. Confirm status-field archival instead of row deletion.

## 2. Module Isolation

Only load modules the task requires. A network skill never reads `library/`. Client work never loads the writing archive. Each module is self-contained with its own MODULE.md routing file.

**How to check:** Trace file reads in the implementation. Flag any cross-module reads that aren't explicitly required by the spec.

## 3. Progressive Disclosure

Three levels: L1 (SKILL.md, ~50 tokens) → L2 (MODULE.md, <100 lines) → L3 (data files). Maximum two hops from routing file to any data. SKILL.md files must stay under 500 lines.

**How to check:** Count lines in new SKILL.md files. Verify routing files exist for new modules. Count hops from entry point to data.

## 4. Lean Schemas

8-10 essential fields per JSONL schema. Only add optional fields when data actually exists. Don't bloat schemas with speculative fields.

**How to check:** Count fields in new or modified JSONL schemas. Flag any schema with more than 10 fields.

## 5. Voice-First

Read `identity/voice.md` before any content creation, communication drafting, or writing task. Invoke the `/writing-style` skill for all drafted content.

**How to check:** Verify voice.md is in the required-reads list for any spec that produces written output.

## 6. Single Source of Truth

Never duplicate data across files. Cross-reference by file path or ID. Contacts live in `network/contacts.jsonl` — reference them by ID from `clients/`, `operations/`, etc.

**How to check:** Search for data that already exists elsewhere. Flag any spec that proposes storing the same information in two places.

## 7. Versioned Deliverables

Decision records and specs use date-suffix naming: `YYYY-MM-DD-kebab-case.md`. Multiple same-day revisions append `-vN`. Each version includes a `<!-- Version History -->` comment.

**How to check:** Verify naming convention on new `knowledge/decisions/` files.

## 8. File Format Conventions

JSONL for append-only event logs. YAML for hierarchical configuration. Markdown for narrative content and instructions. Choose format by data shape, not preference.

**How to check:** Verify new files use the correct format for their data type. Flag markdown files storing tabular data that should be JSONL.

---

## 9. Behavioral Enforcement at Point of Action

Load-bearing rules must be enforced at the exact step where the action occurs, not in preambles or required-reads sections. Skills declare behavioral categories in YAML frontmatter (`checklists:`) and include enforcement lines at the point of action. Definitions in `reference/checklists/`.

**How to check:** For any skill that produces prose or creates external artifacts, verify the enforcement line appears at the drafting/creation step. For orchestrator skills, verify the operating-mode line appears at the pipeline entry point.

---

## Meta-Principle: Don't Over-Build

This is a personal operating system for one user. Prefer simplicity over generality. Three similar lines of code beat a premature abstraction. Only build what the current task requires.
