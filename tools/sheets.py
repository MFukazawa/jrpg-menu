#!/usr/bin/env python3
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "mods" / "jrpg-menu" / "art"
CANVAS, SCALE, SLOTS = 24, 6, 6
STANDARD = {"stand": 10, "up": 15, "walk": 18, "walk2": 19, "walk3": 20, "ko": 40, "weak": 34, "tent": 21}
LAYOUTS = {
    45: STANDARD,
    47: {**STANDARD, "weak": 36},
    60: {"stand": 12, "up": 17, "walk": 21, "walk2": 22, "walk3": 23, "ko": 52, "weak": 49, "tent": 24},
}
WALK = ("walk", "walk2", "walk3")


def boxes(im):
    w, h = im.size
    px = im.load()
    bg = px[0, 0][:3]
    solid = lambda x, y: px[x, y][3] > 0 and px[x, y][:3] != bg
    seen = [[False] * w for _ in range(h)]
    out = []
    for y in range(h):
        for x in range(w):
            if seen[y][x] or not solid(x, y):
                continue
            stack, x0, y0, x1, y1 = [(x, y)], x, y, x, y
            seen[y][x] = True
            while stack:
                cx, cy = stack.pop()
                x0, y0, x1, y1 = min(x0, cx), min(y0, cy), max(x1, cx), max(y1, cy)
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < w and 0 <= ny < h and not seen[ny][nx] and solid(nx, ny):
                            seen[ny][nx] = True
                            stack.append((nx, ny))
            if 10 <= x1 - x0 + 1 <= 34 and 10 <= y1 - y0 + 1 <= 30:
                out.append((x0, y0, x1 + 1, y1 + 1))
    out.sort(key=lambda b: (round(b[1] / 12), b[0]))
    return bg, out


def head(im, bg, box):
    x0, y0, x1, _ = box
    px = im.load()
    xs = [x for y in range(y0, y0 + 8) for x in range(x0, x1) if px[x, y][3] > 0 and px[x, y][:3] != bg]
    return (min(xs) + max(xs) + 1) / 2


def cut(im, bg, box, anchor, bottom):
    frame = im.crop(box)
    frame.putdata([(0, 0, 0, 0) if p[:3] == bg else p for p in frame.getdata()])
    canvas = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    canvas.paste(frame, (round(CANVAS / 2 - (anchor - box[0])), CANVAS - (bottom - box[1])))
    return canvas.resize((CANVAS * SCALE, CANVAS * SCALE), Image.NEAREST)


if __name__ == "__main__":
    sheets = sorted((ROOT / "sheets").glob("*.png"))[:SLOTS]
    assert sheets, "no PNG sheets in sheets/"
    for slot, path in enumerate(sheets):
        im = Image.open(path).convert("RGBA")
        bg, found = boxes(im)
        layout = LAYOUTS.get(len(found))
        if not layout:
            print(f"skipped {path.name}: unknown layout ({len(found)} sprites found)", file=sys.stderr)
            continue
        floor = max(found[layout[pose]][3] for pose in WALK)
        for pose, index in layout.items():
            box = found[index]
            anchor = (box[0] + box[2]) / 2 if pose in ("ko", "tent") else head(im, bg, box)
            cut(im, bg, box, anchor, floor if pose in WALK else box[3]).save(ART / f"hero-{slot}-{pose}.png")
        (ART / f"hero-{slot}.custom").touch()
        print(f"slot {slot}: {path.stem.split(' - ')[-1]}", file=sys.stderr)
