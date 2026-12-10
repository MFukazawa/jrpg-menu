#!/usr/bin/env python3
import math
import struct
import subprocess
import sys
import tempfile
import wave
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOD = ROOT / "mods" / "jrpg-menu"
RATE = 44100

PARTIALS = {
    "soft": [(1, 1.0), (2, 0.25), (3, 0.08)],
    "bell": [(1, 1.0), (2, 0.4), (2.76, 0.25), (5.4, 0.1)],
    "buzz": [(k, 1 / k) for k in range(1, 9)],
}
GAIN = {"move": -12, "confirm": -6, "cancel": -6, "error": -6, "open": -6}

SOUNDS = {
    "move": (0.16, [(0.0, 1320, 0.018, 0.5, "soft")]),
    "confirm": (0.55, [(0.0, 1760, 0.03, 0.4, "bell"), (0.055, 2637, 0.11, 0.45, "bell")]),
    "cancel": (0.3, [(0.0, 660, 0.03, 0.45, "soft"), (0.06, 440, 0.06, 0.45, "soft")]),
    "error": (0.4, [(0.0, 147, 0.035, 0.4, "buzz"), (0.11, 147, 0.06, 0.4, "buzz")]),
    "done": (0.9, [(0.0, 784, 0.05, 0.35, "bell"), (0.1, 988, 0.05, 0.35, "bell"), (0.2, 1175, 0.05, 0.35, "bell"), (0.3, 1568, 0.2, 0.4, "bell")]),
    "blocked": (0.7, [(0.0, 1568, 0.08, 0.4, "bell"), (0.18, 1568, 0.12, 0.4, "bell")]),
    "open": (0.45, [(0.0, 880, 0.03, 0.35, "bell"), (0.05, 1320, 0.03, 0.35, "bell"), (0.1, 1760, 0.09, 0.4, "bell")]),
}
ECHO = (0.085, 0.28)

HAND = [
    "....######......",
    "...#WWWWWW###...",
    "..#WWWWWWWWWW##.",
    "..#WWWWWWWWWWWW#",
    "..#WWWWWW######.",
    ".##WWWWWWW#.....",
    "#GWWWWWWWW#.....",
    "#GGWWWWWW#......",
    ".#GGWWWW#.......",
    "..######........",
]
INK = {"#": "#181830", "W": "#f8f8f8", "G": "#a0a0b8"}


STAND = [
    "....KKKKKKKK....",
    "...KHHHHHHHHK...",
    "..KHHHHHHHHHHK..",
    "..KHHHHHHHHHHK..",
    "..KHHSSSSSSHHK..",
    "..KHSSSSSSSSHK..",
    "..KSSESSSSESSK..",
    "..KSSESSSSESSK..",
    "...KSSSSSSSSK...",
    "....KKSSSSKK....",
    "...KCCCCCCCCK...",
    "..KCCCCCCCCCCK..",
    "..KSKCCCCCCKSK..",
    "..KSKCCDDCCKSK..",
    "...KKCCCCCCKK...",
    "....KCCCCCCK....",
    "....KCCKKCCK....",
    "....KBBKKBBK....",
    "...KBBBKKBBBK...",
    "...KKKK..KKKK...",
]
ARMS_UP = {
    6: ".KKSSESSSSESSKK.",
    7: "KSKSSESSSSESSKSK",
    8: "KSKKSSSSSSSSKKSK",
    9: "KCK.KKSSSSKK.KCK",
    10: "KCCKCCCCCCCCKCCK",
    11: ".KCCCCCCCCCCCCK.",
    12: "..KKCCCCCCCCKK..",
    13: "....KCCDDCCK....",
}
TENT = [
    ".......KK.......",
    "......KCCK......",
    ".....KCCCCK.....",
    "....KCCDCCCK....",
    "....KCCDCCCK....",
    "...KCCCDCCCCK...",
    "...KCCCDCCCCK...",
    "..KCCCKDKCCCCK..",
    "..KCCKKDKKCCCK..",
    ".KCCCKKDKKCCCCK.",
    ".KCCKKKDKKKCCCK.",
    "KKKKKKKKKKKKKKKK",
]
SKIN, OUTLINE = "#f8c8a0", "#181830"
HEROES = [
    ("#58c878", "#d84848", "#882828", "#704020"),
    ("#f0d060", "#4868d8", "#283890", "#503018"),
    ("#b070e0", "#f0f0f0", "#a0a0b8", "#383858"),
    ("#e07030", "#38a0a0", "#206868", "#403020"),
    ("#404058", "#e0b040", "#987020", "#602020"),
    ("#f0f0f8", "#983898", "#602060", "#282848"),
]


CANVAS, SCALE = 24, 6


def png(path, rows, colors):
    w, h = len(rows[0]), len(rows)
    assert all(len(r) == w for r in rows) and w <= CANVAS and h <= CANVAS, (w, h)
    left, top = (CANVAS - w) // 2, CANVAS - h
    rgba = {c: bytes.fromhex(v[1:]) + b"\xff" for c, v in colors.items()}
    lines = []
    for y in range(CANVAS):
        line = b""
        for x in range(CANVAS):
            inside = 0 <= y - top < h and 0 <= x - left < w
            c = rows[y - top][x - left] if inside else "."
            line += rgba.get(c, b"\0\0\0\0") * SCALE
        lines += [b"\0" + line] * SCALE
    side = CANVAS * SCALE

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"".join(lines)))
        + chunk(b"IEND", b"")
    )


def heroes():
    out = MOD / "art"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("hero-*.svg"):
        old.unlink()
    up = [ARMS_UP.get(i, row) for i, row in enumerate(STAND)]
    ko = ["".join(row[x] for row in reversed(STAND)).replace("E", "K") for x in range(len(STAND[0]))]
    for i, (hair, cloth, shade, boots) in enumerate(HEROES):
        if (out / f"hero-{i}.custom").exists():
            continue
        colors = {"K": OUTLINE, "H": hair, "S": SKIN, "E": OUTLINE, "C": cloth, "D": shade, "B": boots}
        step = STAND[1:] + ["." * len(STAND[0])]
        weak = STAND[:14] + STAND[17:]
        for pose, rows in (("stand", STAND), ("up", up), ("ko", ko), ("weak", weak), ("tent", TENT), ("walk", STAND), ("walk2", step), ("walk3", STAND)):
            png(out / f"hero-{i}-{pose}.png", rows, colors)


EFFECTS = {"sleep": (79, 3, 300), "poison": (31, 5, 110), "confuse": (15, 3, 160)}


def effects():
    from PIL import Image

    out = MOD / "art"
    for old in out.glob("hero-*-poison.png"):
        old.unlink()
    sheet = next(ROOT.glob("sheets/*Status Effects*.png"), None)
    if not sheet:
        return
    im = Image.open(sheet).convert("RGBA")
    bg = im.getpixel((0, 0))
    for name, (top, count, ms) in EFFECTS.items():
        frames = []
        for i in range(count):
            cell = im.crop((16 + 16 * i, top, 32 + 16 * i, top + 16))
            cell.putdata([(0, 0, 0, 0) if p == bg else p for p in cell.getdata()])
            frames.append(cell.resize((96, 96), Image.NEAREST))
        frames[0].save(out / f"fx-{name}.gif", save_all=True, append_images=frames[1:], duration=ms, loop=0, disposal=2)


def render(length, notes):
    buf = [0.0] * int(RATE * length)
    for start, freq, decay, volume, kind in notes:
        first = int(RATE * start)
        for i in range(first, len(buf)):
            time = (i - first) / RATE
            env = math.exp(-time / decay) * min(1, time * 800)
            if env < 0.001 and time > decay:
                break
            buf[i] += volume * env * sum(g * math.sin(2 * math.pi * freq * m * time) for m, g in PARTIALS[kind])
    delay, gain = int(RATE * ECHO[0]), ECHO[1]
    for i in range(delay, len(buf)):
        buf[i] += buf[i - delay] * gain
    low, out = 0.0, []
    for s in buf:
        low += 0.55 * (s - low)
        out.append(int(32767 * max(-1, min(1, low))))
    return out


def sounds():
    out = MOD / "sfx"
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for name, (length, notes) in SOUNDS.items():
            wav = next(iter(sorted((ROOT / "sounds").glob(f"{name}.*"))), None)
            if not wav:
                samples = render(length, notes)
                wav = Path(tmp) / f"{name}.wav"
                with wave.open(str(wav), "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(RATE)
                    w.writeframes(struct.pack(f"<{len(samples)}h", *samples))
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-af", f"volume={GAIN.get(name, 0)}dB", "-b:a", "128k", str(out / f"{name}.mp3")],
                check=True,
            )


def cursor():
    from PIL import Image, ImageDraw

    out = MOD / "art"
    out.mkdir(parents=True, exist_ok=True)
    (out / "cursor.svg").unlink(missing_ok=True)
    width, height = 256, 160
    custom = sorted(ROOT.glob("cursor.*"))
    if custom:
        im = Image.open(custom[0]).convert("RGBA")
        if im.getextrema()[3][0] == 255:
            for corner in ((0, 0), (im.width - 1, 0), (0, im.height - 1), (im.width - 1, im.height - 1)):
                ImageDraw.floodfill(im, corner, (0, 0, 0, 0), thresh=90)
        im = im.crop(im.getbbox())
        rows = [im.crop((0, y, im.width, y + 1)).getbbox() is not None for y in range(im.height)]
        if False in rows:
            im = im.crop((0, 0, im.width, rows.index(False)))
            im = im.crop(im.getbbox())
    else:
        im = Image.new("RGBA", (len(HAND[0]), len(HAND)), (0, 0, 0, 0))
        for y, row in enumerate(HAND):
            for x, c in enumerate(row):
                if c != ".":
                    im.putpixel((x, y), tuple(bytes.fromhex(INK[c][1:])) + (255,))
    scale = min(width / im.width, height / im.height)
    size = (max(1, round(im.width * scale)), max(1, round(im.height * scale)))
    im = im.resize(size, Image.NEAREST if scale >= 1 else Image.LANCZOS)
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    canvas.paste(im, ((width - size[0]) // 2, (height - size[1]) // 2))
    canvas.save(out / "cursor.png")


def preview():
    def box(x, y, w, h):
        return (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="url(#g)" stroke="#f4f4f4" stroke-width="4"/>'
        )

    lines = "".join(
        f'<rect x="{x}" y="{y}" width="{w}" height="10" fill="#f8f8f8"/>'
        for x, y, w in [(150, 150, 220), (150, 230, 180), (150, 310, 240), (700, 150, 120), (700, 190, 90), (700, 230, 110), (700, 270, 80)]
    )
    (ROOT / "layouts" / "jrpg-menu.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 600">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#5858d8"/><stop offset="1" stop-color="#000058"/></linearGradient></defs>'
        '<rect width="960" height="600" fill="#000030"/>'
        + box(40, 30, 880, 44) + box(40, 100, 600, 460) + box(660, 100, 260, 230) + box(660, 346, 260, 70) + box(660, 432, 260, 128)
        + lines + "</svg>\n"
    )


if __name__ == "__main__":
    sounds()
    cursor()
    heroes()
    effects()
    preview()
    made = sorted(p.name for p in (MOD / "sfx").glob("*.mp3"))
    assert made == sorted(f"{n}.mp3" for n in SOUNDS), made
    assert (MOD / "art" / "cursor.png").stat().st_size > 0
    assert len(list((MOD / "art").glob("hero-*.png"))) == 48
    print("built:", ", ".join(made), "cursor.png, jrpg-menu.svg", file=sys.stderr)
