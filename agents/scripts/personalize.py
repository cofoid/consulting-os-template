#!/usr/bin/env python3
"""Personalize the consulting-os template: replace placeholder tokens with your
values across all text files in the repo.

This is a ONE-TIME setup step. Run it right after cloning. It is idempotent and
safe to re-run (already-replaced tokens simply won't match again), and it shows
a dry-run preview by default — nothing is written until you pass --apply.

Tokens (see README.md for meanings):
    {user}          your display name (e.g. "Jane Doe")
    {email}         your email local-part / annotation-verb handle, no spaces
                    (e.g. "jane"). Distinct from {user}: a space here breaks
                    Google auth (KEYCHAIN_ACCOUNT) and the annotation verb.
    {org}           short org slug, also your email domain in {email}@{org}.com
    {organization}  org display name (e.g. "Acme Consulting")
    {workspace}     a secondary account/workspace slug (optional)
    {client} {agency} {vendor} {coachee}
                    illustrative names in examples (optional; sensible defaults)

NOTE: this does NOT touch the launchd install-path markers __ABS_REPO_PATH__ and
__HOME__ — those are filled per-machine when you install the scheduled jobs
(see SETUP.md § "Scheduled syncs").

Usage:
    # interactive — prompts for each value, previews, asks before writing
    python3 agents/scripts/personalize.py

    # non-interactive
    python3 agents/scripts/personalize.py \
        --user "Jane Doe" --org acme --organization "Acme Consulting" \
        --workspace acmeinc --apply

    # preview only (default if --apply omitted)
    python3 agents/scripts/personalize.py --user "Jane Doe" --org acme
"""
import argparse
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# What to touch
# ---------------------------------------------------------------------------

# Extensions treated as text. Everything else is skipped.
TEXT_SUFFIXES = {
    ".md", ".markdown", ".yaml", ".yml", ".jsonl", ".json", ".py", ".sh",
    ".plist", ".template", ".txt", ".csv", ".css", ".toml", ".cfg",
}

# Directories never descended into.
# `agents/scripts/templates/` holds client-fork templates whose {client}/{user}
# tokens are filled when you create a fork, not during main personalization —
# leave them as tokens here.
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", ".idea", ".vscode", "templates"}

# Files never modified. personalize.py documents the tokens; the rest are
# meta-docs that *explain* the token system by printing the literal tokens —
# personalizing them turns the instructions into nonsense (e.g. README's
# placeholder table reading "| Jane Doe | Your name |"). They describe the
# template, not your working OS content, so they keep their tokens verbatim.
SKIP_FILES = {
    "personalize.py",
    "README.md",
    "SETUP.md",
    "SETUP-AGENT.md",
    "CONTRIBUTING.md",
}

# Line-level guard. A line containing this sentinel is left untouched even in a
# file that is otherwise personalized. Use it to protect a token-explaining
# passage inside a mixed file (e.g. CLAUDE.md, which both explains the tokens
# and carries real content that *should* be personalized). Put the sentinel in
# an HTML comment on (or adjacent to) the line so it stays invisible in render.
KEEP_SENTINEL = "personalize:keep"

# Token -> (flag name, prompt, default-or-None). Order is the prompt order.
TOKENS = [
    ("{user}",         "user",         "Your display name (e.g. Jane Doe)",         None),
    ("{email}",        "email",        "Your email local-part / handle, no spaces (e.g. jane in jane@acme.com)", None),
    ("{org}",          "org",          "Org slug / email domain in {email}@SLUG.com", None),
    ("{organization}", "organization", "Org display name (e.g. Acme Consulting)",   None),
    ("{workspace}",    "workspace",    "Secondary workspace slug (optional)",       "workspace"),
    ("{client}",       "client",       "Example client name (optional)",            "example-client"),
    ("{agency}",       "agency",       "Example agency name (optional)",            "example-agency"),
    ("{vendor}",       "vendor",       "Example vendor name (optional)",            "example-vendor"),
    ("{coachee}",      "coachee",      "Example coachee name (optional)",           "example-coachee"),
]


def find_repo_root() -> Path:
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    sys.exit("error: could not locate repo root (no CLAUDE.md found above this script)")


def iter_text_files(root: Path):
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        if p.name in SKIP_FILES:
            continue
        if p.suffix.lower() not in TEXT_SUFFIXES:
            continue
        yield p


def build_mapping(args) -> dict:
    mapping = {}
    for token, attr, prompt, default in TOKENS:
        val = getattr(args, attr, None)
        if val is None and args.interactive:
            shown = f" [{default}]" if default else ""
            entered = input(f"{prompt}{shown}: ").strip()
            val = entered or default
        elif val is None:
            val = default
        if val:  # only replace tokens we have a value for
            mapping[token] = val
    return mapping


def main():
    ap = argparse.ArgumentParser(description="Replace template tokens with your values.")
    for token, attr, prompt, default in TOKENS:
        ap.add_argument(f"--{attr}", help=prompt)
    ap.add_argument("--apply", action="store_true", help="write changes (default: preview only)")
    ap.add_argument("--no-interactive", dest="interactive", action="store_false",
                    help="never prompt; use flags/defaults only")
    ap.set_defaults(interactive=True)
    args = ap.parse_args()

    # If any required flag was passed, assume non-interactive unless re-enabled.
    if (args.user or args.org or args.organization) and "--no-interactive" not in sys.argv:
        # still allow interactive fill of the ones not passed, unless explicitly off
        pass

    root = find_repo_root()
    mapping = build_mapping(args)

    required = ["{user}", "{email}", "{org}", "{organization}"]
    missing = [t for t in required if t not in mapping]
    if missing:
        sys.exit(f"error: missing required value(s) for {', '.join(missing)}. "
                 f"Pass --user/--email/--org/--organization or run interactively.")

    # {email} and {org} become an email address and a domain — they must not
    # contain spaces, or auth lookups (KEYCHAIN_ACCOUNT) and the annotation verb
    # silently break. {user} (display name) is free-form.
    for tok in ("{email}", "{org}"):
        if " " in mapping[tok]:
            sys.exit(f"error: {tok} value {mapping[tok]!r} contains a space. "
                     f"Use a no-space handle/slug (e.g. 'jane', 'acme') — it becomes "
                     f"an email local-part/domain and an annotation verb.")

    total_files = 0
    total_hits = 0
    changed = []
    for path in iter_text_files(root):
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        # Replace per-line so a `personalize:keep` sentinel can exempt
        # individual token-explanation lines inside an otherwise-personalized
        # file (see KEEP_SENTINEL).
        out_lines = []
        hits = 0
        for line in text.splitlines(keepends=True):
            if KEEP_SENTINEL in line:
                out_lines.append(line)
                continue
            hits += sum(line.count(tok) for tok in mapping)
            for tok, val in mapping.items():
                line = line.replace(tok, val)
            out_lines.append(line)
        if not hits:
            continue
        new_text = "".join(out_lines)
        total_files += 1
        total_hits += hits
        changed.append((path.relative_to(root), hits))
        if args.apply:
            path.write_text(new_text, encoding="utf-8")

    print("\nReplacements:")
    for tok, val in mapping.items():
        print(f"  {tok:16s} -> {val}")
    print(f"\n{total_hits} occurrences across {total_files} files.")
    for rel, hits in changed:
        print(f"  {hits:4d}  {rel}")

    if args.apply:
        print("\nApplied. Review with `git diff` (init git first if you haven't).")
    else:
        print("\nPreview only — no files written. Re-run with --apply to write.")


if __name__ == "__main__":
    main()
