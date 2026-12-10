#!/usr/bin/env python3
import json
import sys


def load(path):
    try:
        return json.load(open(path))
    except FileNotFoundError:
        return {}


def save(path, data):
    json.dump(data, open(path, "w"), indent=2)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "keys":
        src, dest = sys.argv[2], sys.argv[3]
        keys = load(dest)
        for section, binds in load(src).items():
            mine = keys.setdefault(section, {})
            for key, action in binds.items():
                mine.setdefault(key, action)
        save(dest, keys)
    elif mode == "sounds":
        settings = load(sys.argv[2])
        sounds = settings.setdefault("sounds", {})
        for name in ("done", "blocked"):
            sounds[name] = f"mods/jrpg-menu/sfx/{name}.mp3"
        save(sys.argv[2], settings)
    else:
        sys.exit(f"unknown mode: {mode}")
