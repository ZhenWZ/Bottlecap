#!/usr/bin/env python3
"""Phase 0 one-shot: generate the placeholder 32×32 latte sticker.

Hand-laying a coffee cup pixel-by-pixel keeps the result deterministic — no
external image inputs, regenerable from source. Phase 1 will replace this with
hand-drawn assets per category. Run once:

    python3 scripts/_gen_phase0_sticker.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

STICKERS = Path(__file__).resolve().parents[1] / "assets" / "stickers" / "common"
OUT = STICKERS / "latte.png"
OUT_BUDDY = STICKERS / "latte_buddy.png"

W = H = 32

# Palette
BG       = (0, 0, 0, 0)         # transparent
SAUCER   = (140, 90, 60, 255)   # dark wood saucer
CUP      = (245, 245, 240, 255) # cream porcelain
CUP_RIM  = (200, 200, 195, 255)
CUP_SHAD = (210, 205, 195, 255)
COFFEE   = (90, 55, 30, 255)    # espresso base
CREMA    = (175, 130, 90, 255)  # latte foam
FOAM_HI  = (240, 220, 195, 255) # latte art highlight
STEAM    = (180, 180, 180, 200)
HANDLE   = (235, 230, 225, 255)


def gen() -> None:
    img = Image.new("RGBA", (W, H), BG)
    px = img.load()

    # Steam wisps (rows 1–6)
    for x, y in [
        (12, 1), (13, 2), (12, 3), (13, 4),
        (16, 1), (17, 2), (16, 3), (17, 4),
        (20, 1), (19, 2), (20, 3), (19, 4),
    ]:
        px[x, y] = STEAM

    # Cup body: rows 9..23, cols 6..25
    for y in range(9, 24):
        for x in range(6, 26):
            # cup outer wall
            if x == 6 or x == 25:
                px[x, y] = CUP_RIM
            else:
                px[x, y] = CUP

    # Top rim band (rows 9–10)
    for x in range(6, 26):
        px[x, 9] = CUP_RIM
        px[x, 10] = CUP_RIM

    # Coffee surface inside cup (rows 11–13)
    for y in range(11, 14):
        for x in range(8, 24):
            px[x, y] = COFFEE

    # Crema/foam (row 11 highlight + latte art rosetta)
    for x in range(8, 24):
        px[x, 11] = CREMA
    # Simple leaf rosetta on top
    rosetta = [
        (15, 11), (16, 11),
        (14, 12), (15, 12), (16, 12), (17, 12),
        (13, 13), (14, 13), (17, 13), (18, 13),
        (15, 14), (16, 14),
    ]
    for x, y in rosetta:
        if 0 <= x < W and 0 <= y < H:
            px[x, y] = FOAM_HI

    # Cup handle on right side (rows 13–18)
    handle_pixels = [
        (26, 13), (27, 13), (28, 14), (28, 15),
        (28, 16), (28, 17), (27, 18), (26, 18),
    ]
    for x, y in handle_pixels:
        px[x, y] = HANDLE

    # Cup bottom curve (rows 22–24)
    for x in range(7, 25):
        px[x, 23] = CUP_SHAD
    for x in range(8, 24):
        px[x, 24] = CUP_SHAD

    # Saucer (rows 25–27)
    for x in range(3, 29):
        px[x, 25] = SAUCER
    for x in range(2, 30):
        px[x, 26] = SAUCER
    for x in range(4, 28):
        px[x, 27] = SAUCER

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT)
    print(f"wrote {OUT} ({W}x{H})")


def gen_buddy() -> None:
    """Hand-crafted 8×8 cup for the statusline buddy.

    The 32×32 latte downscaled via thumbnail loses too much detail and leaves
    stray steam pixels floating; this version is tuned to look right at the
    target size — 4 character rows of half-block art.
    """
    bw = bh = 8
    img = Image.new("RGBA", (bw, bh), BG)
    px = img.load()

    rim = (200, 200, 195, 255)
    body = (245, 245, 240, 255)
    coffee = (90, 55, 30, 255)
    crema = (175, 130, 90, 255)
    saucer = (140, 90, 60, 255)

    # Row 0: cup rim (full width inside)
    for x in range(1, 7):
        px[x, 0] = rim
    # Row 1: crema (coffee surface)
    for x in range(1, 7):
        px[x, 1] = crema
    # Row 2: cup body
    for x in range(1, 7):
        px[x, 2] = body
    # Row 3: cup body w/ inner shadow
    px[1, 3] = rim
    for x in range(2, 6):
        px[x, 3] = body
    px[6, 3] = rim
    # Row 4: cup base (taper)
    for x in range(2, 6):
        px[x, 4] = body
    # Row 5: bottom of cup
    for x in range(2, 6):
        px[x, 5] = coffee
    # Row 6: saucer
    for x in range(0, 8):
        px[x, 6] = saucer
    # Row 7: saucer shadow
    for x in range(1, 7):
        px[x, 7] = saucer

    OUT_BUDDY.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT_BUDDY)
    print(f"wrote {OUT_BUDDY} ({bw}x{bh})")


if __name__ == "__main__":
    gen()
    gen_buddy()
