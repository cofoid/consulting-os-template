#!/usr/bin/env python3
"""Weekly review generator for consulting-os.

Reads from known data files and prints a structured markdown summary to stdout.
Intended to be invoked by the /weekly-review skill, which layers interactive
prompts on top of the mechanical signal collection done here.

No external dependencies — stdlib only. Handles missing files gracefully.
"""
import json, re, subprocess, sys
from datetime import datetime, timedelta
from pathlib import Path

TODAY = datetime.now().date()
WEEK_AGO = TODAY - timedelta(days=7)


def find_repo_root() -> Path:
    p = Path(__file__).resolve().parent
    for _ in range(10):
        if (p / "CLAUDE.md").exists():
            return p
        p = p.parent
    sys.exit("Could not find repo root (no CLAUDE.md in ancestors)")


def read_jsonl(filepath: Path) -> list[dict]:
    if not filepath.exists():
        return []
    out = []
    for line in filepath.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "_schema" not in obj:
            out.append(obj)
    return out


def recent_by_date(records: list[dict], field: str) -> list[dict]:
    out = []
    for r in records:
        try:
            if datetime.strptime(r.get(field, ""), "%Y-%m-%d").date() >= WEEK_AGO:
                out.append(r)
        except (ValueError, TypeError):
            pass
    return out


def parse_goals_yaml(text: str) -> list[dict]:
    """Minimal parser for the known goals.yaml structure."""
    objectives, quarter, obj = [], None, None
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        qm = re.match(r'^(\w+):\s*$', line)
        if qm and not line.startswith(" "):
            quarter = qm.group(1); continue
        if "- objective:" in s:
            if obj: objectives.append(obj)
            obj = {"quarter": quarter, "objective": s.split("objective:", 1)[1].strip().strip('"'),
                   "key_results": [], "status": ""}
            continue
        if obj and '- "' in s and "objective" not in s and "status" not in s:
            obj["key_results"].append(s.strip('- "').strip('"')); continue
        if obj and "status:" in s:
            obj["status"] = s.split("status:", 1)[1].strip().strip('"'); continue
    if obj: objectives.append(obj)
    return objectives


# -- Section renderers -------------------------------------------------------

def section_clients(root):
    active = [r for r in read_jsonl(root / "clients/registry.jsonl") if r.get("status") == "active"]
    if not active: return "_No active clients._\n"
    lines = []
    for c in active:
        n = c.get("notes", "") or ""
        lines.append(f"- **{c['name']}** ({c.get('engagement_type','—')}) — {n[:80]}{'...' if len(n)>80 else ''}")
    return "\n".join(lines) + "\n"


def section_engagements(root):
    active = [r for r in read_jsonl(root / "clients/engagements.jsonl") if r.get("status") == "active"]
    if not active: return "_No active engagements._\n"
    lines = []
    for e in active:
        ms = e.get("milestones", [])
        tail = f" | Next: {ms[-1]}" if ms else ""
        lines.append(f"- **{e.get('title','?')}** ({e.get('client_id','?')}, {e.get('type','—')}){tail}")
    return "\n".join(lines) + "\n"


def section_tasks(root):
    fp = root / "operations/todos.md"
    if not fp.exists(): return "_No todos.md found._\n"
    completed, active, waiting = [], [], []
    section = None
    for line in fp.read_text().splitlines():
        if re.match(r'^## Active', line):   section = "active"; continue
        if re.match(r'^## Waiting', line):  section = "waiting"; continue
        if re.match(r'^## Done', line):     section = "done"; continue
        if re.match(r'^## Someday', line):  section = "someday"; continue
        if line.startswith("### "): continue
        m = re.match(r'\s*- \[(.)\] (.+)', line)
        if not m: continue
        checked, body = m.group(1) == "x", m.group(2)
        if section == "done" and checked:
            dm = re.search(r'\((\d{4}-\d{2}-\d{2})\)\s*$', body)
            if not dm or datetime.strptime(dm.group(1), "%Y-%m-%d").date() >= WEEK_AGO:
                completed.append(f"- {body}")
        elif section == "active" and not checked:
            active.append(f"- {body}")
        elif section == "waiting" and not checked:
            waiting.append(f"- {body}")
    parts = ["### Completed This Week", "\n".join(completed) or "_None._", "",
             "### Active", "\n".join(active) or "_None._"]
    if waiting:
        parts += ["", "### Waiting On", "\n".join(waiting)]
    return "\n".join(parts) + "\n"


def section_goals(root):
    fp = root / "operations/goals.yaml"
    if not fp.exists(): return "_No goals.yaml found._\n"
    objs = parse_goals_yaml(fp.read_text())
    if not objs: return "_Could not parse goals._\n"
    icons = {"active": "~", "in_progress": "~", "planned": " ", "completed": "x"}
    lines = []
    for o in objs:
        lines.append(f"- [{icons.get(o['status'],' ')}] **{o['objective']}** ({o['quarter']}) — {o['status']}")
        for kr in o["key_results"]:
            lines.append(f"  - {kr}")
    return "\n".join(lines) + "\n"


def section_metrics(root):
    recent = recent_by_date(read_jsonl(root / "operations/metrics.jsonl"), "date")
    if not recent: return "_No metrics in the last 7 days._\n"
    return "\n".join(
        f"- {r.get('date')} | {r.get('category','?')}: {r.get('metric','?')} = {r.get('value','?')} {r.get('unit','')}"
        .rstrip() for r in recent) + "\n"


def section_content(root):
    recent = recent_by_date(read_jsonl(root / "library/posts.jsonl"), "published_date")
    if not recent: return "_No content published this week._\n"
    return "\n".join(
        f"- [{r.get('platform','?')}] **{r.get('title','Untitled')}** ({r.get('published_date','?')})"
        for r in recent) + "\n"


def section_decisions(root):
    recent = recent_by_date(read_jsonl(root / "memory/decisions.jsonl"), "date")
    if not recent: return "_No decisions logged this week._\n"
    lines = []
    for r in recent:
        plan = f" ({r['plan_path']})" if r.get("plan_path") else ""
        lines.append(f"- **{r.get('id','?')}** {r.get('date','?')} — {r.get('decision','?')}{plan}")
    return "\n".join(lines) + "\n"


def section_failures(root):
    recent = recent_by_date(read_jsonl(root / "memory/failures.jsonl"), "date")
    if not recent: return "_No failures logged this week._\n"
    lines = []
    for r in recent:
        lines.append(f"- **{r.get('id','?')}** {r.get('date','?')} — {r.get('what_happened','?')[:120]}")
        if r.get("lessons_learned"):
            lines.append(f"  - Lesson: {r['lessons_learned'][:160]}")
    return "\n".join(lines) + "\n"


def git_log_paths(root, *paths):
    """Return a list of (date, subject) for commits touching any of the given paths in the last week."""
    try:
        result = subprocess.run(
            ["git", "log", f"--since={WEEK_AGO.isoformat()}", "--pretty=format:%ad|%s", "--date=short", "--", *paths],
            cwd=root, capture_output=True, text=True, check=False,
        )
    except FileNotFoundError:
        return []
    out = []
    for line in result.stdout.splitlines():
        if "|" in line:
            d, s = line.split("|", 1)
            out.append((d, s))
    return out


def section_heuristics(root):
    commits = git_log_paths(root, "memory/heuristics.yaml")
    if not commits: return "_No heuristics edits this week._\n"
    return "\n".join(f"- {d} — {s}" for d, s in commits) + "\n"


def section_skills(root):
    commits = git_log_paths(root, ".agents/skills/")
    if not commits: return "_No skill changes this week._\n"
    return "\n".join(f"- {d} — {s}" for d, s in commits) + "\n"


def section_meetings(root):
    recent = recent_by_date(read_jsonl(root / "operations/meetings.jsonl"), "date")
    if not recent: return "_No meetings logged this week._\n"
    return f"- {len(recent)} meetings logged this week\n"


# -- Main --------------------------------------------------------------------

def main():
    root = find_repo_root()
    sections = [
        ("Active Clients", section_clients), ("Engagement Status", section_engagements),
        ("Task Summary", section_tasks), ("Goal Progress", section_goals),
        ("Meetings", section_meetings),
        ("Metrics (Last 7 Days)", section_metrics), ("Content Published", section_content),
        ("Decisions Logged", section_decisions), ("Failures Logged", section_failures),
        ("Heuristics Edits", section_heuristics), ("Skill Changes", section_skills),
    ]
    print(f"# Weekly Review — {TODAY.isoformat()}\n")
    print(f"_Period: {WEEK_AGO.isoformat()} to {TODAY.isoformat()}_\n")
    for title, fn in sections:
        print(f"## {title}\n")
        print(fn(root))

if __name__ == "__main__":
    main()
