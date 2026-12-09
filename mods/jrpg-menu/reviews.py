#!/usr/bin/env python3
import json
import shutil
import subprocess
from datetime import datetime, timezone
from urllib.parse import quote

QUERY = """{search(query:"is:pr is:open review-requested:@me archived:false",type:ISSUE,first:100){nodes{
... on PullRequest{number title url createdAt additions deletions reviewDecision isDraft
author{login __typename} repository{name}}}}}"""
STATE = {"APPROVED": "approved", "CHANGES_REQUESTED": "changes"}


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
    out = subprocess.run([gh(), "api", "graphql", "-f", f"query={QUERY}"], capture_output=True, text=True, timeout=30)
    if out.returncode:
        print(json.dumps({"error": (out.stderr.strip().splitlines() or ["gh failed"])[-1]}))
    else:
        nodes = json.loads(out.stdout)["data"]["search"]["nodes"]
        print(json.dumps(shape(nodes, datetime.now(timezone.utc))))
