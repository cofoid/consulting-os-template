# {client}-os — Agency Laptop Setup

Run these steps on the agency-issued laptop after first clone. Each step is a yes/no verification — report results in step 7.

## 1. Clone

```bash
git clone git@github.com:{organization}/{client}-os.git ~/{client}-os
cd ~/{client}-os
```

Substitute the HTTPS URL + a GitHub PAT if SSH is not configured on the laptop:

```bash
git clone https://github.com/{organization}/{client}-os.git ~/{client}-os
```

## 2. Granola authentication

- Open Granola desktop app and sign in with the same account used on {user}'s Mac.
- In Claude Code, run: `/granola` (or invoke any Granola MCP tool) and complete the auth handshake if prompted.
- Test: ask Claude to "list my recent Granola meetings." Expect a non-empty result.

## 3. Rebuild Python venv if Python version differs

The vendored venv was built on {user}'s Mac. If `python3 --version` on the laptop differs from what's in `agents/scripts/.venv/bin/python3 --version`, rebuild:

```bash
rm -rf agents/scripts/.venv
python3 -m venv agents/scripts/.venv
agents/scripts/.venv/bin/pip install -r agents/scripts/requirements.txt
```

If `python3` is missing entirely, install Python 3.12 first (homebrew or official installer).

## 4. Hook smoke-test

`.claude/settings.json` references absolute paths (`__{client}_OS_ROOT__` was substituted at vend time). Verify the path resolves:

```bash
cat .claude/settings.json | grep guard-append-only.py
```

Then in Claude Code, paste this compound Bash command:

```
ls && rm /tmp/does-not-exist
```

**Expected:** the bash safety hook BLOCKS the compound command (because `rm` is not in the safe read-only set) and emits a denial message. If it runs successfully, hooks are not firing — check `.claude/settings.json` hook paths and re-run step 3 to make sure the venv exists where the absolute path points.

## 5. Append-guard smoke-test

In Claude Code:

- Ask: "Append a test row to `client/contacts.jsonl` using `append_jsonl.py --json`." Expected: appends successfully (or rejects with a schema reason — both are valid; what matters is the helper ran).
- Then ask: "Edit the last row in `client/contacts.jsonl` to change the email." Expected: the guard blocks the Edit tool call with a message pointing back at `append_jsonl.py`.

## 6. First Claude Code interaction sanity check

- Confirm no errors mentioning a missing Google Workspace MCP (Gmail, Calendar, or Drive integrations).
- Confirm `/writing-style` is loadable: ask Claude to list available skills, or invoke `/find-skills writing-style`.
- Confirm `voice.md` is readable at both `identity/voice.md` and `client/voice.md` (identical content).

## 7. Report status

Append a note to `knowledge/decisions/YYYY-MM-DD-agency-laptop-bootstrap.md` capturing:

- Python version on the laptop
- Granola auth result (success / failure with detail)
- Hook fire test result (denial confirmed / hook silent)
- Append-guard test result (block confirmed / edit allowed)
- `/writing-style` loadable (yes / no)
- Any anomalies

Commit and push that file. {user}'s Mac pulls it next time he opens this repo.

```bash
git add knowledge/decisions/
git commit -m "bootstrap: agency laptop verification YYYY-MM-DD"
git push
```
