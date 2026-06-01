#!/usr/bin/env python3
"""Fetch PR activity across GitHub repos, apply filters, emit structured JSON.

Shells out to `gh pr list` for each requested repo, applies bot/Develop/date
filters, and outputs a single JSON object to stdout. Per-repo failures are
handled gracefully (logged to stderr, added to repos_skipped).

Usage:
    agents/scripts/.venv/bin/python3 agents/scripts/fetch_github_activity.py \
        --org {workspace}-inc --repos {workspace}-app,cloud-functions --since 2026-04-01 --until 2026-04-07

Exit codes:
    0 — success, all requested repos queried without error
    1 — partial, at least one repo failed but others succeeded
    2 — fatal, gh not installed/authenticated, or no repos succeeded
"""
import argparse
import json
import subprocess
import sys


def check_gh_available():
    """Verify gh CLI is installed and authenticated."""
    try:
        result = subprocess.run(
            ["gh", "auth", "status"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.returncode == 0
    except FileNotFoundError:
        return False
    except subprocess.TimeoutExpired:
        return False


def fetch_repo_prs(org, repo):
    """Fetch PRs from a single repo via gh CLI.

    Returns (prs_list, error_string). On success error_string is None.
    On failure prs_list is None and error_string describes the problem.
    """
    cmd = [
        "gh", "pr", "list",
        "--repo", f"{org}/{repo}",
        "--state", "all",
        "--limit", "30",
        "--json", "number,title,state,author,updatedAt,mergedAt",
    ]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        return None, "gh timed out after 30s"
    except Exception as e:
        return None, str(e)

    if result.returncode != 0:
        error_msg = result.stderr.strip() or f"gh exit {result.returncode}"
        return None, error_msg

    try:
        prs = json.loads(result.stdout)
    except json.JSONDecodeError as e:
        return None, f"JSON parse error: {e}"

    return prs, None


def is_bot_pr(pr):
    """Check if a PR is from a bot author."""
    author = pr.get("author") or {}
    if author.get("is_bot"):
        return True
    login = author.get("login", "")
    if login.startswith("app/"):
        return True
    return False


def is_develop_pr(pr):
    """Check if a PR is a merge-only Develop PR (exact title match)."""
    return pr.get("title") == "Develop"


def is_in_date_range(pr, since, until):
    """Check if PR's updatedAt falls within [since, until] inclusive.

    Compares the date portion (first 10 chars) of updatedAt against the
    YYYY-MM-DD bounds using string comparison.
    """
    updated_at = pr.get("updatedAt", "")
    if not updated_at:
        return False
    updated_date = updated_at[:10]
    return since <= updated_date <= until


def classify_pr(pr):
    """Classify a PR into merged, open_or_in_review, or dropped (abandoned).

    Returns 'merged', 'open', or None (for abandoned/closed PRs to drop).
    """
    state = pr.get("state", "")
    if state == "MERGED":
        return "merged"
    elif state == "OPEN":
        return "open"
    else:
        # CLOSED without merge — abandoned, drop entirely
        return None


def main():
    parser = argparse.ArgumentParser(
        description="Fetch GitHub PR activity across repos and emit filtered JSON."
    )
    parser.add_argument(
        "--org",
        required=True,
        help="GitHub org or user (e.g., {workspace}-inc)",
    )
    parser.add_argument(
        "--repos",
        required=True,
        help="Comma-separated repo names (e.g., {workspace}-app,cloud-functions)",
    )
    parser.add_argument(
        "--since",
        required=True,
        help="Inclusive lower bound on updatedAt (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--until",
        required=True,
        help="Inclusive upper bound on updatedAt (YYYY-MM-DD)",
    )
    args = parser.parse_args()

    repos = [r.strip() for r in args.repos.split(",") if r.strip()]
    if not repos:
        print("fatal: no repos specified", file=sys.stderr)
        sys.exit(2)

    # Verify gh is available
    if not check_gh_available():
        print("fatal: gh CLI not installed or not authenticated", file=sys.stderr)
        sys.exit(2)

    repos_queried = []
    repos_skipped = []
    all_prs = []  # (repo, pr) tuples for successfully fetched PRs
    bot_count = 0
    develop_count = 0

    for repo in repos:
        prs, error = fetch_repo_prs(args.org, repo)
        if error is not None:
            print(f"warn: {repo} — {error} (skipping)", file=sys.stderr)
            repos_skipped.append({"repo": repo, "reason": error})
            continue

        repos_queried.append(repo)

        for pr in prs:
            # Bot filter
            if is_bot_pr(pr):
                bot_count += 1
                continue

            # Develop filter
            if is_develop_pr(pr):
                develop_count += 1
                continue

            # Date filter
            if not is_in_date_range(pr, args.since, args.until):
                continue

            all_prs.append((repo, pr))

    # Check for total failure
    if not repos_queried:
        print("fatal: no repos succeeded", file=sys.stderr)
        # Still output JSON structure for consistency
        output = {
            "since": args.since,
            "until": args.until,
            "repos_queried": [],
            "repos_skipped": repos_skipped,
            "bot_prs_filtered": bot_count,
            "develop_prs_filtered": develop_count,
            "merged": [],
            "open_or_in_review": [],
        }
        print(json.dumps(output, indent=2))
        sys.exit(2)

    # Classify PRs into groups
    merged = []
    open_or_in_review = []

    for repo, pr in all_prs:
        category = classify_pr(pr)
        if category is None:
            continue  # abandoned — drop

        author = pr.get("author") or {}
        entry = {
            "repo": repo,
            "number": pr.get("number"),
            "title": pr.get("title"),
            "author": author.get("login", author.get("name", "")),
            "state": pr.get("state"),
            "updatedAt": pr.get("updatedAt"),
            "mergedAt": pr.get("mergedAt"),
        }

        if category == "merged":
            merged.append(entry)
        elif category == "open":
            open_or_in_review.append(entry)

    output = {
        "since": args.since,
        "until": args.until,
        "repos_queried": repos_queried,
        "repos_skipped": repos_skipped,
        "bot_prs_filtered": bot_count,
        "develop_prs_filtered": develop_count,
        "merged": merged,
        "open_or_in_review": open_or_in_review,
    }

    print(json.dumps(output, indent=2))

    # Exit code
    if repos_skipped:
        sys.exit(1)  # partial — at least one repo failed
    else:
        sys.exit(0)  # all repos queried successfully


if __name__ == "__main__":
    main()
