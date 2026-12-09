#!/usr/bin/env python3
import glob
import json
import os
import re
import subprocess

HOME = os.path.expanduser("~/.claude")
MODEL = re.compile(rb'"model":"(claude-[a-z0-9-]+)"')
NAME = re.compile(r"claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-\d{6,})?$")


def pretty(model):
    m = NAME.match(model)
    if not m:
        return model.removeprefix("claude-")
    family, major, minor = m.groups()
    return f"{family.capitalize()} {major}" + (f".{minor}" if minor else "")


def model_of(pid):
    try:
        session = json.load(open(f"{HOME}/sessions/{pid}.json"))["sessionId"]
        path = glob.glob(f"{HOME}/projects/*/{session}.jsonl")[0]
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 400_000))
            found = MODEL.findall(f.read())
        return pretty(found[-1].decode()) if found else None
    except (OSError, IndexError, KeyError, ValueError):
        return None


def default():
    for path in ("/Library/Application Support/ClaudeCode/managed-settings.json", f"{HOME}/remote-settings.json", f"{HOME}/settings.json"):
        try:
            model = json.load(open(path)).get("model")
        except (OSError, ValueError):
            continue
        if model:
            return pretty(model) if model.startswith("claude-") else model.split("[")[0].capitalize()
    return None


def hc(*args):
    return json.loads(subprocess.run(["hc", *args, "--json"], capture_output=True, text=True, timeout=10).stdout)


if __name__ == "__main__":
    out = {}
    fallback = default()
    for t in hc("ls").get("terminals", []):
        if t.get("agent") != "claude-code":
            continue
        pid = (hc("get", t["address"]).get("foreground") or {}).get("pid")
        name = (model_of(pid) if pid else None) or fallback
        if name:
            out[t["address"]] = name
    assert pretty("claude-fable-5-2") == "Fable 5.2" and pretty("claude-sonnet-5-5-20261001") == "Sonnet 5.5"
    print(json.dumps(out))
