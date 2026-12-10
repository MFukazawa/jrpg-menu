#!/usr/bin/env python3
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from urllib.parse import quote

QUERY = """{search(query:"is:pr is:open review-requested:@me archived:false",type:ISSUE,first:100){nodes{
... on PullRequest{number title url createdAt additions deletions reviewDecision isDraft
author{login __typename} repository{name}}}}}"""
MINE = """{viewer{login} search(query:"is:pr is:open author:@me archived:false",type:ISSUE,first:100){nodes{
... on PullRequest{number title url createdAt additions deletions reviewDecision isDraft headRefName repository{name}
reviews(last:100){nodes{state submittedAt author{login __typename}}}
commits(last:1){nodes{commit{statusCheckRollup{state}}}}}}}}"""
STATE = {"APPROVED": "approved", "CHANGES_REQUESTED": "changes"}
CI = {"SUCCESS": "pass", "FAILURE": "fail", "ERROR": "fail", "PENDING": "running", "EXPECTED": "running"}


def age(since, now):
    hours = int((now - datetime.fromisoformat(since.replace("Z", "+00:00"))).total_seconds() // 3600)
    return f"{hours // 24}d" if hours >= 24 else f"{hours}h"


def mine(viewer, nodes, now):
    out = []
    for n in nodes:
        if not n:
            continue
        human = [
            r for r in n["reviews"]["nodes"]
            if r.get("author") and r["author"]["__typename"] == "User" and r["author"]["login"] != viewer
        ]
        last = human[-1] if human else None
        rollup = (n["commits"]["nodes"] or [{}])[0].get("commit", {}).get("statusCheckRollup") or {}
        out.append({
            "number": n["number"],
            "repo": n["repository"]["name"],
            "title": n["title"],
            "url": n["url"],
            "open": age(n["createdAt"], now),
            "hours": (now - datetime.fromisoformat(n["createdAt"].replace("Z", "+00:00"))).total_seconds() / 3600,
            "plus": n["additions"],
            "minus": n["deletions"],
            "draft": n["isDraft"],
            "state": STATE.get(n["reviewDecision"]) or ("commented" if human else "unreviewed"),
            "by": last["author"]["login"] if last else None,
            "ci": CI.get(rollup.get("state"), "none"),
            "branch": n.get("headRefName"),
        })
    out.sort(key=lambda p: -p["hours"])
    return {"prs": out}


def gh():
    return shutil.which("gh") or next(
        p for p in ("/opt/homebrew/bin/gh", "/usr/local/bin/gh") if shutil.os.path.exists(p)
    )


def shape(nodes, now):
    prs, bots = [], []
    for n in nodes:
        if not n:
            continue
        author = n.get("author") or {"login": "ghost", "__typename": "User"}
        if author["__typename"] == "Bot":
            bots.append(n)
            continue
        created = datetime.fromisoformat(n["createdAt"].replace("Z", "+00:00"))
        prs.append({
            "number": n["number"],
            "repo": n["repository"]["name"],
            "title": n["title"],
            "url": n["url"],
            "author": author["login"],
            "days": (now - created).days,
            "plus": n["additions"],
            "minus": n["deletions"],
            "state": STATE.get(n["reviewDecision"], "waiting"),
            "draft": n["isDraft"],
        })
    prs.sort(key=lambda p: -p["days"])
    q = "is:open is:pr review-requested:@me " + " ".join(sorted({f"author:app/{b['author']['login']}" for b in bots}))
    bumps = {
        "count": len(bots),
        "approved": sum(b["reviewDecision"] == "APPROVED" for b in bots),
        "url": "https://github.com/pulls?q=" + quote(q),
    }
    return {"prs": prs, "bumps": bumps}


if __name__ == "__main__":
    now = datetime(2026, 12, 9, tzinfo=timezone.utc)
    sample = shape([
        {"number": 1, "title": "t", "url": "u", "createdAt": "2026-12-01T00:00:00Z", "additions": 3, "deletions": 1,
         "reviewDecision": "APPROVED", "isDraft": False, "author": {"login": "a", "__typename": "User"}, "repository": {"name": "r"}},
        {"number": 2, "title": "b", "url": "u", "createdAt": "2026-12-08T00:00:00Z", "additions": 1, "deletions": 1,
         "reviewDecision": None, "isDraft": False, "author": {"login": "renovate", "__typename": "Bot"}, "repository": {"name": "r"}},
    ], now)
    assert sample["prs"][0]["days"] == 8 and sample["prs"][0]["state"] == "approved" and sample["bumps"]["count"] == 1
    sample = mine("me", [
        {"number": 3, "title": "t", "url": "u", "createdAt": "2026-12-08T18:00:00Z", "additions": 1, "deletions": 1,
         "reviewDecision": "REVIEW_REQUIRED", "isDraft": False, "headRefName": "fix/x", "repository": {"name": "r"},
         "reviews": {"nodes": [{"state": "COMMENTED", "author": {"login": "me", "__typename": "User"}},
                               {"state": "COMMENTED", "author": {"login": "devin", "__typename": "Bot"}}]},
         "commits": {"nodes": [{"commit": {"statusCheckRollup": {"state": "FAILURE"}}}]}},
    ], now)
    assert sample["prs"][0]["state"] == "unreviewed" and sample["prs"][0]["open"] == "6h" and sample["prs"][0]["ci"] == "fail" and sample["prs"][0]["branch"] == "fix/x"
    kind = sys.argv[1] if len(sys.argv) > 1 else "review"
    out = subprocess.run([gh(), "api", "graphql", "-f", f"query={MINE if kind == 'mine' else QUERY}"], capture_output=True, text=True, timeout=30)
    if out.returncode:
        print(json.dumps({"error": (out.stderr.strip().splitlines() or ["gh failed"])[-1]}))
    else:
        data = json.loads(out.stdout)["data"]
        now = datetime.now(timezone.utc)
        print(json.dumps(mine(data["viewer"]["login"], data["search"]["nodes"], now) if kind == "mine" else shape(data["search"]["nodes"], now)))
