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

OUT = Path(__file__).resolve().parents[1] / "assets" / "stickers" / "common" / "latte.png"
BUDDY_OUT = Path(__file__).resolve().parents[1] / "assets" / "stickers" / "common" / "latte_buddy.png"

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
    """8×8 buddy: a tiny but recognizable cup with steam.

    Hand-tuned because PIL.thumbnail of the 32×32 source compresses the
    sparse steam pixels into nothing. Half-block rendering pairs rows 0+1,
    2+3, 4+5, 6+7 — so we lay out 4 visual rows worth of detail:

      row 0  steam wisp  (pixel rows 0–1)
      row 1  rim + body  (pixel rows 2–3)
      row 2  body + handle (pixel rows 4–5)
      row 3  base + saucer (pixel rows 6–7)
    """
    bw = bh = 8
    img = Image.new("RGBA", (bw, bh), BG)
    px = img.load()

    # Steam wisps at the very top.
    px[2, 0] = STEAM
    px[5, 0] = STEAM
    px[3, 1] = STEAM
    px[4, 1] = STEAM

    # Cup rim (row 2): full width minus saucer overhang.
    for x in range(1, 7):
        px[x, 2] = CUP_RIM

    # Coffee surface inside cup (row 3).
    for x in range(2, 6):
        px[x, 3] = COFFEE
    px[3, 3] = CREMA
    px[4, 3] = CREMA

    # Cup body (rows 4–5) + handle on right.
    for y in (4, 5):
        for x in range(1, 7):
            px[x, y] = CUP
        px[1, y] = CUP_RIM
        px[6, y] = CUP_RIM
    # Handle (one pixel sticking out on the right).
    px[7, 4] = HANDLE
    px[7, 5] = HANDLE

    # Cup base (row 6).
    for x in range(2, 6):
        px[x, 6] = CUP_SHAD

    # Saucer (row 7).
    for x in range(0, 8):
        px[x, 7] = SAUCER

    BUDDY_OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(BUDDY_OUT)
    print(f"wrote {BUDDY_OUT} ({bw}x{bh})")


if __name__ == "__main__":
    gen()
    gen_buddy()
