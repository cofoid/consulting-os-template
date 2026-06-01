#!/usr/bin/env python3
"""Audit meeting-ingestion coverage: extracted staging items vs FUs/interactions written.

For each staging file in operations/meeting-extractions-{date}/ (or .meeting-extractions-{date}/
if archived), compares the extracted items against what landed in
network/follow-ups.jsonl and network/interactions.jsonl. Reports per-item
present/absent so silent drops surface.

Match heuristic for "did this staging item land?":
  - Direct match: FU/interaction with created_from = MTG-id AND description
    contains (case-insensitive) ≥3 distinctive words from staging description
  - Fuzzy dedup match: same logic but also matches against ANY recent FU
    (within 30 days) — covers the legitimate "deduplicated to another meeting"
    case
  - Status "absent" means neither match worked

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/verify_meeting_ingest_coverage.py 2026-05-18
    agents/scripts/.venv/bin/python3 agents/scripts/verify_meeting_ingest_coverage.py --meeting MTG-2026-05-18-008
    agents/scripts/.venv/bin/python3 agents/scripts/verify_meeting_ingest_coverage.py --recent
"""
import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path


STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "as", "is", "was", "are", "were", "be",
    "been", "being", "have", "has", "had", "do", "does", "did", "will",
    "would", "could", "should", "may", "might", "must", "shall", "can",
    "this", "that", "these", "those", "i", "you", "he", "she", "it", "we",
    "they", "my", "your", "his", "her", "its", "our", "their",
}


def find_repo_root():
    d = Path(__file__).resolve().parent
    for _ in range(10):
        if (d / "CLAUDE.md").is_file():
            return d
        d = d.parent
    return None


def load_jsonl(path):
    if not path.is_file():
        return []
    rows = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("_schema") or rec.get("_cache"):
                continue
            rows.append(rec)
    return rows


def materialize(rows, key="id"):
    out = {}
    for row in rows:
        k = row.get(key)
        if k:
            out[k] = row
    return out


def distinctive_words(text):
    words = re.findall(r"[A-Za-z][A-Za-z\-]+", (text or "").lower())
    return [w for w in words if w not in STOP_WORDS and len(w) > 2]


def matches(staging_desc, candidate_desc, min_overlap=3, min_jaccard=0.25):
    """True if ≥min_overlap distinctive words overlap AND Jaccard ratio ≥ min_jaccard.

    Two thresholds because either alone produces false positives:
      - Pure word-count: short descriptions sharing 3 common words ("laura", "send",
        "bill") look like a match but aren't
      - Pure Jaccard: a 5/8 ratio in a 4-word description is meaningless
    """
    s_words = set(distinctive_words(staging_desc))
    c_words = set(distinctive_words(candidate_desc))
    if not s_words or not c_words:
        return False
    overlap = s_words & c_words
    if len(overlap) < min_overlap:
        return False
    union = s_words | c_words
    return (len(overlap) / len(union)) >= min_jaccard


def find_staging_files(root, date_str):
    """Return list of (gid, staging_path) for the given date."""
    candidates = [
        root / "operations" / f"meeting-extractions-{date_str}",
        root / "operations" / f".meeting-extractions-{date_str}",
    ]
    for d in candidates:
        if d.is_dir():
            return [(f.stem, f) for f in sorted(d.glob("*.json"))]
    return []


def audit_one_meeting(staging_path, fus_by_mtg, all_fus, ints_by_mtg, granola_to_mtg, days_window=30):
    """Audit one staging file. Returns dict with results."""
    with staging_path.open() as f:
        staging = json.load(f)

    # Staging meeting.id is null until orchestrator assigns MTG-id at write time.
    # Resolve via granola_id → meetings.jsonl mapping.
    granola_id = staging.get("granola_id")
    mtg_id = (staging.get("meeting") or {}).get("id") or granola_to_mtg.get(granola_id)
    mtg_date_str = (staging.get("meeting") or {}).get("date")
    try:
        mtg_date = datetime.strptime(mtg_date_str or "", "%Y-%m-%d").date()
    except ValueError:
        mtg_date = None

    out = {
        "staging_file": str(staging_path.name),
        "meeting_id": mtg_id,
        "meeting_date": mtg_date_str,
        "outbound": [],
        "inbound": [],
        "interactions": [],
    }

    direct_fus = [f for f in (fus_by_mtg.get(mtg_id) or [])]

    def classify_match(desc, candidates):
        # Direct: FU created_from this meeting
        for fu in direct_fus:
            if matches(desc, fu.get("description") or ""):
                return ("direct", fu.get("id"))
        # Fuzzy: any FU within window with matching description
        if mtg_date:
            cutoff_lo = (mtg_date - timedelta(days=days_window)).isoformat()
            cutoff_hi = (mtg_date + timedelta(days=days_window)).isoformat()
            for fu in all_fus:
                cd = fu.get("created_date") or ""
                if cd < cutoff_lo or cd > cutoff_hi:
                    continue
                if (fu.get("created_from") or "").startswith("MTG-") and fu.get("created_from") != mtg_id:
                    if matches(desc, fu.get("description") or ""):
                        return ("dedup", fu.get("id"))
        return ("absent", None)

    for item in staging.get("followups_outbound") or []:
        desc = item.get("description") or ""
        status, fu_id = classify_match(desc, direct_fus)
        out["outbound"].append({"description": desc, "status": status, "matched_fu": fu_id})

    for item in staging.get("followups_inbound") or []:
        desc = item.get("description") or ""
        status, fu_id = classify_match(desc, direct_fus)
        out["inbound"].append({"description": desc, "status": status, "matched_fu": fu_id})

    # Interactions: simpler — just count how many were extracted vs written
    out["interactions"] = {
        "extracted": len(staging.get("interactions") or []),
        "written": len(ints_by_mtg.get(mtg_id) or []),
    }
    return out


def render(audit_results, only_drops=False):
    needs_review_total = 0
    items_total = 0
    print("Legend:  ✓ direct match (this meeting's FU)   ≈ dedup match (FU from another meeting, within 30d)   ? needs review (no fuzzy match — could be a true drop or a missed dedup)")
    for r in audit_results:
        mtg_id = r["meeting_id"] or "(unknown)"
        has_review = any(o["status"] == "absent" for o in r["outbound"] + r["inbound"])
        if only_drops and not has_review:
            continue
        print(f"\n## {mtg_id} — {r['meeting_date']} — {r['staging_file']}")
        for kind in ("outbound", "inbound"):
            items = r[kind]
            if not items:
                continue
            print(f"\n  {kind.upper()} ({len(items)}):")
            for item in items:
                marker = {"direct": "✓", "dedup": "≈", "absent": "?"}[item["status"]]
                fu_ref = f" → {item['matched_fu']}" if item["matched_fu"] else ""
                desc = item["description"][:80]
                print(f"    {marker} {desc}{fu_ref}")
                items_total += 1
                if item["status"] == "absent":
                    needs_review_total += 1
        ints = r["interactions"]
        if ints["written"] != ints["extracted"]:
            print(f"\n  INTERACTIONS: extracted={ints['extracted']} written={ints['written']} ⚠")
    print(f"\n{'-' * 60}")
    print(f"Total: {items_total} staged FU items, {needs_review_total} need manual review")
    print(f"(? items have no fuzzy match — verify whether each is a true drop or a missed dedup")
    print(f" against a similarly-worded FU from a prior meeting)")


def main():
    parser = argparse.ArgumentParser()
    g = parser.add_mutually_exclusive_group(required=True)
    g.add_argument("date", nargs="?", help="Date string (YYYY-MM-DD) for staging directory")
    g.add_argument("--meeting", metavar="MTG-ID", help="Audit one specific meeting id")
    g.add_argument("--recent", action="store_true", help="Audit last 7 days of staging dirs")
    parser.add_argument("--only-drops", action="store_true", help="Only show meetings with drops")
    args = parser.parse_args()

    root = find_repo_root()
    if root is None:
        print("fatal: could not find repo root", file=sys.stderr)
        sys.exit(1)

    fus = load_jsonl(root / "network" / "follow-ups.jsonl")
    ints = load_jsonl(root / "network" / "interactions.jsonl")
    meetings = load_jsonl(root / "operations" / "meetings.jsonl")
    granola_to_mtg = {m["granola_id"]: m["id"] for m in meetings if m.get("granola_id") and m.get("id")}

    # Group by created_from
    fus_by_mtg = {}
    for fu in fus:
        cf = fu.get("created_from") or ""
        if cf.startswith("MTG-"):
            fus_by_mtg.setdefault(cf, []).append(fu)
    ints_by_mtg = {}
    for ix in ints:
        cf = ix.get("source") or ix.get("created_from") or ""
        # interactions reference meetings via source or follow_up_id chain
        m = re.search(r"MTG-\d{4}-\d{2}-\d{2}-\d+", str(ix.get("source") or "") + " " + str(ix.get("notes") or ""))
        if m:
            ints_by_mtg.setdefault(m.group(0), []).append(ix)

    # Resolve which staging files to audit
    if args.meeting:
        # Find staging containing this meeting id (resolve via granola_id → MTG-id map)
        mtg_date_match = re.match(r"MTG-(\d{4}-\d{2}-\d{2})-\d+", args.meeting)
        if not mtg_date_match:
            print(f"fatal: cannot parse date from {args.meeting}", file=sys.stderr)
            sys.exit(1)
        date_str = mtg_date_match.group(1)
        files = find_staging_files(root, date_str)
        target = []
        for gid, p in files:
            try:
                with p.open() as f:
                    s = json.load(f)
                gid_field = s.get("granola_id")
                resolved = granola_to_mtg.get(gid_field)
                if resolved == args.meeting or (s.get("meeting") or {}).get("id") == args.meeting:
                    target.append((gid, p))
            except (json.JSONDecodeError, OSError):
                continue
        files = target
    elif args.recent:
        today = date.today()
        files = []
        for i in range(7):
            d = (today - timedelta(days=i)).isoformat()
            files.extend(find_staging_files(root, d))
    else:
        files = find_staging_files(root, args.date)

    if not files:
        print("no staging files found for the requested scope", file=sys.stderr)
        sys.exit(0)

    audits = [audit_one_meeting(p, fus_by_mtg, fus, ints_by_mtg, granola_to_mtg) for _, p in files]
    render(audits, only_drops=args.only_drops)


if __name__ == "__main__":
    main()
