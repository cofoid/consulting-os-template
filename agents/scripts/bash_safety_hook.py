#!/usr/bin/env python3
"""PreToolUse hook: structural compound-command safety for Bash.

The allowlist in settings.json permits commands via prefix matching, which is
unsafe by itself — `python3 script.py && rm -rf /tmp` passes `Bash(python3:*)`
because the shell evaluates the full string. This hook is the structural
enforcement layer.

Behavior:

  1. Command substitution ($(...) or `...`) outside single-quoted regions →
     always BLOCK. The hook cannot validate what executes inside substitution.

  2. Standalone `find` with destructive flags (-delete, -exec, -execdir, -ok,
     -okdir) → always BLOCK. These are auto-approved by Bash(find:*) but
     should require explicit confirmation.

  3. Single-stage commands:
     - First token in SAFE_COMMANDS (and `find` without destructive flags) →
       APPROVE (bypass permission prompt).
     - Otherwise → pass through ({}). Allowlist decides.

  4. Compound commands (separated by ;, &&, ||, |):
     - ALL stages must pass the stage-safety check (first token in
       SAFE_COMMANDS or `find` without destructive flags; no output
       redirects > or >>).
     - All safe → APPROVE the chain.
     - Any unsafe → BLOCK with a per-stage reason.

This closes the gap where `python3 X && rm Y` would be approved by
`Bash(python3:*)`, while allowing legitimate safe-safe chains like
`ls /a ; ls /b` or `ls /foo || echo missing`.

Input (stdin JSON):
  {"tool_name": "Bash", "tool_input": {"command": "<full command string>"}}

Output (stdout JSON, exit 0):
  Pass through: {}
  Approve:      {"decision": "approve"}
  Block:        {"decision": "block", "reason": "<explanation>"}

Exit code is always 0. Non-zero exit is a hook error, not a block.
"""
import json
import sys
import shlex


# Truly read-only commands: cannot mutate filesystem state under normal usage.
# `find` is handled as a special case (destructive flags below).
SAFE_COMMANDS = {
    # Filesystem inspection
    "ls", "stat", "file", "tree", "readlink", "realpath",
    "basename", "dirname", "pwd", "which", "du",
    # Content inspection
    "cat", "head", "tail", "grep", "rg", "diff",
    # Stream processing (read-only modes)
    "wc", "sort", "uniq", "cut", "tr", "jq",
    # Tests and utilities
    "test", "[", "date", "echo", "printf",
}

DESTRUCTIVE_FIND_FLAGS = {"-delete", "-exec", "-execdir", "-ok", "-okdir"}
REDIRECT_TOKENS = {">", ">>"}
STAGE_SEPARATORS = {"&&", "||", "|"}


def output(payload):
    print(json.dumps(payload))
    sys.exit(0)


def has_command_substitution(command):
    """Return True if $(...) or backticks appear outside single-quoted regions.

    Double quotes do NOT prevent command substitution — `"$(rm)"` still runs rm.
    Only single quotes are literal.
    """
    in_single = False
    in_double = False
    i = 0
    while i < len(command):
        c = command[i]
        if c == "'" and not in_double:
            in_single = not in_single
        elif c == '"' and not in_single:
            in_double = not in_double
        elif not in_single:
            if c == "`":
                return True
            if c == "$" and i + 1 < len(command) and command[i + 1] == "(":
                return True
        i += 1
    return False


def split_on_unquoted_semicolon(command):
    """Split command string on ; outside quoted regions. Returns list of substrings."""
    parts = []
    current = []
    in_single = False
    in_double = False
    for c in command:
        if c == "'" and not in_double:
            in_single = not in_single
            current.append(c)
        elif c == '"' and not in_single:
            in_double = not in_double
            current.append(c)
        elif c == ';' and not in_single and not in_double:
            parts.append("".join(current).strip())
            current = []
        else:
            current.append(c)
    parts.append("".join(current).strip())
    return [p for p in parts if p]


def has_sequential_operator(tokens, command):
    """True if the command chains stages via ;, &&, or || (escalation operators).

    Sequential operators introduce new INDEPENDENT commands — each stage runs as
    its own process and any unsafe stage can do anything. This is different from
    pipes (`|`) which only connect stdin/stdout without escalation.
    """
    if any(t in ("&&", "||") for t in tokens):
        return True
    # ; isn't a standalone shlex token; use quote-aware split-then-count
    if len(split_on_unquoted_semicolon(command)) > 1:
        return True
    return False


def parse_into_stages(command):
    """Parse a command string into a list of stages.

    Stages are separated by ;, &&, ||, or |. Each stage is a list of tokens.
    Returns None on parse failure (unbalanced quotes).
    """
    semi_parts = split_on_unquoted_semicolon(command)
    stages = []
    for part in semi_parts:
        try:
            tokens = shlex.split(part)
        except ValueError:
            return None
        current = []
        for tok in tokens:
            if tok in STAGE_SEPARATORS:
                if current:
                    stages.append(current)
                current = []
            else:
                current.append(tok)
        if current:
            stages.append(current)
    return stages


def is_stage_safe(stage):
    """A stage is safe iff:
      - First token is in SAFE_COMMANDS, OR
      - First token is `find` without any destructive flag.
      - AND the stage contains no output redirect (>, >>).
    """
    if not stage:
        return False
    first = stage[0]
    if first == "find":
        if any(flag in stage for flag in DESTRUCTIVE_FIND_FLAGS):
            return False
    elif first not in SAFE_COMMANDS:
        return False
    if any(tok in REDIRECT_TOKENS for tok in stage):
        return False
    return True


def stage_block_reason(stage):
    """Human-readable reason explaining why a stage failed safety."""
    if not stage:
        return "empty stage"
    first = stage[0]
    if first == "find" and any(f in stage for f in DESTRUCTIVE_FIND_FLAGS):
        bad = sorted(set(stage) & DESTRUCTIVE_FIND_FLAGS)
        return f"`find` with destructive flag {bad[0]} (must be run separately for explicit approval)"
    if any(tok in REDIRECT_TOKENS for tok in stage):
        return f"`{first}` stage contains output redirect (>, >>)"
    if first not in SAFE_COMMANDS:
        return f"`{first}` is not in the safe read-only set"
    return f"`{first}` failed safety check"


def main():
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        output({})

    command = (data.get("tool_input") or {}).get("command", "")
    if not command:
        output({})

    # Block command substitution outright — the hook cannot validate it.
    if has_command_substitution(command):
        output({
            "decision": "block",
            "reason": (
                "Command contains command substitution ($(...) or backticks) outside "
                "single quotes. The hook cannot validate what executes inside the "
                "substitution. Restructure to run the substituted command separately "
                "and pass the result explicitly, or quote with single quotes if the "
                "substitution syntax is literal."
            )
        })

    stages = parse_into_stages(command)
    if stages is None:
        # Unbalanced quotes — fail open, let the shell error out
        output({})
    if not stages:
        output({})

    # Standalone `find` with destructive flag — always block.
    # Bash(find:*) auto-approves, so the hook is the only safety net here.
    if len(stages) == 1 and stages[0][0] == "find":
        bad_flags = sorted(set(stages[0]) & DESTRUCTIVE_FIND_FLAGS)
        if bad_flags:
            output({
                "decision": "block",
                "reason": (
                    f"`find` with destructive flag {bad_flags[0]} is auto-allowed by "
                    f"`Bash(find:*)` but should require explicit confirmation. "
                    f"Either restructure (use Glob + Read for inspection; use a specific "
                    f"path with rm for targeted deletes), or invoke as a separate tool call "
                    f"after {user} has explicitly approved the destructive operation."
                )
            })

    if len(stages) == 1:
        if is_stage_safe(stages[0]):
            # Known-safe single command — bypass permission prompt
            output({"decision": "approve"})
        # Not safe (but may still be allowlisted, e.g., python3, git) — pass through
        output({})

    # Compound command. Two flavors with different safety implications:
    #
    #   Sequential (;, &&, ||): each stage runs as an independent process.
    #     An unsafe stage anywhere = bad. Stays strict — every stage must
    #     be in SAFE_COMMANDS.
    #
    #   Pipe-only (|): stdin/stdout connection only, no command escalation.
    #     The leading stage can be anything the allowlist permits (e.g.,
    #     `agents/scripts/.venv/bin/python3 agents/scripts/X.py`); subsequent
    #     stages must be SAFE so they can't tee/exec/process-substitute the
    #     leading output to mutate state. This unblocks `<allowlisted> | head`,
    #     `<allowlisted> | jq`, `<allowlisted> | grep` — the dominant friction
    #     pattern in real sessions.
    try:
        all_tokens = shlex.split(command)
    except ValueError:
        all_tokens = []
    sequential = has_sequential_operator(all_tokens, command)

    if sequential:
        for i, stage in enumerate(stages):
            if not is_stage_safe(stage):
                reason = stage_block_reason(stage)
                output({
                    "decision": "block",
                    "reason": (
                        f"Sequential compound (stage {i+1} of {len(stages)}): {reason}. "
                        f"Sequential operators (;, &&, ||) introduce independent commands "
                        f"and require every stage to be in the safe read-only set. Run "
                        f"each stage as a separate Bash call, or use only safe commands: "
                        f"{', '.join(sorted(SAFE_COMMANDS))}."
                    )
                })
        output({"decision": "approve"})

    # Pipe-only chain: subsequent stages must be SAFE. Leading stage can pass
    # through (allowlist will gate it).
    for i, stage in enumerate(stages[1:], start=2):
        if not is_stage_safe(stage):
            reason = stage_block_reason(stage)
            output({
                "decision": "block",
                "reason": (
                    f"Pipe chain (stage {i} of {len(stages)}): {reason}. "
                    f"Pipe stages after the first must be safe read-only commands so "
                    f"they cannot mutate state from the leading stage's output. "
                    f"Approved subsequent stages: {', '.join(sorted(SAFE_COMMANDS))}."
                )
            })

    # Leading stage may not be SAFE (e.g., python3 path); let allowlist decide.
    # We can't pre-approve because the leading stage's permission isn't ours to grant.
    if is_stage_safe(stages[0]):
        output({"decision": "approve"})
    output({})


if __name__ == "__main__":
    main()
