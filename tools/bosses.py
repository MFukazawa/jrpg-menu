#!/usr/bin/env python3
from collections import deque
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "mods" / "jrpg-menu" / "art"
SIZE = 64
GAP = 3
SMALLEST, LARGEST = 28, 190
SKIP = {0, 5, 6, 16, 28, 39, 41, 42}


def sprites(im):
    w, h = im.size
    px = im.load()
    solid = [[px[x, y][:3] not in ((255, 0, 255), (0, 0, 0)) for x in range(w)] for y in range(h)]
    seen = [[False] * w for _ in range(h)]
    for y0 in range(h):
        for x0 in range(w):
            if not solid[y0][x0] or seen[y0][x0]:
                continue
            seen[y0][x0] = True
            todo = deque([(x0, y0)])
            l, t, r, b, n = x0, y0, x0, y0, 0
            while todo:
                x, y = todo.popleft()
                n += 1
                l, t, r, b = min(l, x), min(t, y), max(r, x), max(b, y)
                for ny in range(max(0, y - GAP), min(h, y + GAP + 1)):
                    for nx in range(max(0, x - GAP), min(w, x + GAP + 1)):
                        if solid[ny][nx] and not seen[ny][nx]:
                            seen[ny][nx] = True
                            todo.append((nx, ny))
            bw, bh = r - l + 1, b - t + 1
            if SMALLEST <= max(bw, bh) <= LARGEST and min(bw, bh) >= 20 and n > 0.3 * bw * bh:
                yield l, t, r + 1, b + 1


def cut(im, box):
    l, t, r, b = box
    tile = Image.new("RGBA", (r - l + 2, b - t + 2), (0, 0, 0, 255))
    tile.paste(im.crop(box), (1, 1))
    tile.putdata([(0, 0, 0, 255) if p[:3] == (255, 0, 255) else p for p in tile.getdata()])
    ImageDraw.floodfill(tile, (0, 0), (0, 0, 0, 0), thresh=0)
    tile = tile.crop(tile.getbbox())
    scale = min(2, SIZE / tile.width, SIZE / tile.height)
    size = (max(1, round(tile.width * scale)), max(1, round(tile.height * scale)))
    tile = tile.resize(size, Image.NEAREST if scale >= 1 else Image.LANCZOS)
    out = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    out.paste(tile, ((SIZE - size[0]) // 2, (SIZE - size[1]) // 2))
    return out


if __name__ == "__main__":
    for old in ART.glob("boss-*.png"):
        old.unlink()
    count = found = 0
    for sheet in sorted((ROOT / "bosses").glob("*.png")):
        im = Image.open(sheet).convert("RGBA")
        for box in sprites(im):
            found += 1
            if found - 1 in SKIP:
                continue
            cut(im, box).save(ART / f"boss-{count}.png")
            count += 1
    assert count > 10, count
    print(count)
