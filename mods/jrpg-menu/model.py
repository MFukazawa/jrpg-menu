#!/usr/bin/env python3
import glob
import json
import os
import re
import subprocess
from datetime import datetime

HOME = os.path.expanduser("~/.claude")
CACHE = os.path.expanduser("~/.cache/jrpg-menu/compactions.json")
SPEND = os.path.expanduser("~/.cache/jrpg-menu/spend.json")
BRANCH = re.compile(rb'"gitBranch":"([^"]*)"')
ERRORS = re.compile(rb'"is_error":(true|false)')
PRICES = {
    "opus-5-5": (4, 20, 0.2), "sonnet-5-5": (2, 10, 0.1), "sonnet-5": (2, 10, 0.2), "haiku-5-5": (0.1, 0.5, 0.01),
    "fable-5-2": (8, 40, 0.2), "fable-5-1": (10, 50, 0.25),
    "opus": (5, 25, 0.5), "sonnet": (3, 15, 0.3), "haiku": (1, 5, 0.1), "fable": (10, 50, 1),
}
COMPACT = b'"subtype":"compact_boundary"'
MODEL = re.compile(rb'"model":"(claude-[a-z0-9-]+)"')
USAGE = re.compile(rb'"usage":\{"input_tokens":(\d+),"cache_creation_input_tokens":(\d+),"cache_read_input_tokens":(\d+)')
NAME = re.compile(r"claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-\d{6,})?$")


def pretty(model):
    m = NAME.match(model)
    if not m:
        return model.removeprefix("claude-")
    family, major, minor = m.groups()
    return f"{family.capitalize()} {major}" + (f".{minor}" if minor else "")


def price(model):
    m = NAME.match(model)
    if not m:
        return PRICES["opus"]
    family, major, minor = m.groups()
    return PRICES.get(f"{family}-{major}" + (f"-{minor}" if minor else "")) or PRICES.get(family, PRICES["opus"])


def cost(model, usage, speed):
    i, o, r = price(model)
    made = usage.get("cache_creation") or {}
    long = made.get("ephemeral_1h_input_tokens", 0)
    short = usage.get("cache_creation_input_tokens", 0) - long
    total = usage.get("input_tokens", 0) * i + short * i * 1.25 + long * i * 2 + usage.get("cache_read_input_tokens", 0) * r + usage.get("output_tokens", 0) * o
    return total / 1e6 * (2 if speed == "fast" else 1)


def spend(cache, today):
    midnight = datetime.combine(today, datetime.min.time()).timestamp()
    total = 0.0
    for path in glob.glob(f"{HOME}/projects/**/*.jsonl", recursive=True):
        if os.path.getmtime(path) < midnight:
            continue
        offset, last, days = cache.get(path, (0, None, {}))
        size = os.path.getsize(path)
        if offset > size:
            offset, last, days = 0, None, {}
        with open(path, "rb") as f:
            f.seek(offset)
            chunk = f.read()
        end = chunk.rfind(b"\n") + 1
        for line in chunk[:end].splitlines():
            if b'"usage"' not in line or b'"assistant"' not in line:
                continue
            try:
                d = json.loads(line)
                msg = d["message"]
                if msg["id"] == last:
                    continue
                last = msg["id"]
                day = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).astimezone().date().isoformat()
                days[day] = days.get(day, 0) + cost(msg["model"], msg["usage"], msg["usage"].get("speed"))
            except (ValueError, KeyError, TypeError):
                continue
        days = {k: v for k, v in days.items() if k == today.isoformat()}
        cache[path] = (offset + end, last, days)
        total += days.get(today.isoformat(), 0)
    for path in [p for p in cache if not os.path.exists(p)]:
        del cache[path]
    return total


def window(model):
    return 200_000 if "haiku" in model else 1_000_000


def compactions(path, cache):
    size = os.path.getsize(path)
    offset, count = cache.get(path, (0, 0))
    if offset > size:
        offset, count = 0, 0
    with open(path, "rb") as f:
        f.seek(offset)
        chunk = f.read()
    end = chunk.rfind(b"\n") + 1
    count += chunk[:end].count(COMPACT)
    cache[path] = (offset + end, count)
    return count


def session_of(pid):
    try:
        return json.load(open(f"{HOME}/sessions/{pid}.json"))["sessionId"]
    except (OSError, KeyError, ValueError):
        return None


def stats(session, cache):
    try:
        path = glob.glob(f"{HOME}/projects/*/{session}.jsonl")[0]
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 400_000))
            tail = f.read()
    except (OSError, IndexError, KeyError, ValueError):
        return None
    models = MODEL.findall(tail)
    if not models:
        return None
    model = models[-1].decode()
    usage = USAGE.findall(tail)
    used = sum(map(int, usage[-1])) if usage else 0
    top = window(model)
    branch = BRANCH.findall(tail)
    return {
        "model": pretty(model), "hp": max(0, top - used), "max": top, "lv": 1 + compactions(path, cache),
        "branch": branch[-1].decode() if branch else None,
        "errors": ERRORS.findall(tail)[-8:].count(b"true"),
    }


def load(path):
    try:
        return {k: tuple(v) for k, v in json.load(open(path)).items()}
    except (OSError, ValueError):
        return {}


def hc(*args):
    return json.loads(subprocess.run(["hc", *args, "--json"], capture_output=True, text=True, timeout=10).stdout)


if __name__ == "__main__":
    out = {}
    sessions = {}
    cache = load(CACHE)
    spent = load(SPEND)
    for t in hc("ls").get("terminals", []):
        if t.get("agent") != "claude-code":
            continue
        pid = (hc("get", t["address"]).get("foreground") or {}).get("pid")
        session = session_of(pid) if pid else None
        if session:
            sessions[t["address"]] = session
        found = stats(session, cache) if session else None
        if found:
            out[t["address"]] = {**found, "turns": t.get("turn", 0)}
    gp = spend(spent, datetime.now().date())
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(cache, open(CACHE, "w"))
    json.dump(spent, open(SPEND, "w"))
    assert pretty("claude-fable-5-2") == "Fable 5.2" and pretty("claude-sonnet-5-5-20261001") == "Sonnet 5.5"
    sample = b'"usage":{"input_tokens":2,"cache_creation_input_tokens":4995,"cache_read_input_tokens":110605,"output_tokens":9}'
    assert sum(map(int, USAGE.findall(sample)[-1])) == 115602
    assert price("claude-opus-5-5") == (4, 20, 0.2) and price("claude-opus-4-8") == (5, 25, 0.5) and price("claude-sonnet-5") == (2, 10, 0.2)
    assert round(cost("claude-opus-5-5", {"input_tokens": 1_000_000, "cache_creation_input_tokens": 1_000_000, "cache_creation": {"ephemeral_1h_input_tokens": 1_000_000}, "cache_read_input_tokens": 1_000_000, "output_tokens": 1_000_000}, "standard"), 2) == 32.2
    print(json.dumps({"agents": out, "sessions": sessions, "gp": round(gp, 2)}))
