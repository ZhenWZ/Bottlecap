#!/usr/bin/env python3
"""Phase 1 — generate one fallback sticker per drink category.

Each category gets a 32×32 pixel-art motif (vessel + liquid + accent) so a
drink that doesn't have its own bespoke artwork still renders something
distinct instead of always falling back to the latte placeholder. The
images stay deterministic (no external inputs) and regenerable from this
source. Run once:

    python3 scripts/_gen_category_stickers.py

Output layout:
    assets/stickers/common/<category>.png    for category ∈ {tea, milktea,
        soda, beer, spirit, cocktail, wine, other}
The pre-existing `common/latte.png` is reused as the coffee fallback by
copying it to `common/coffee.png`.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from PIL import Image

STICKERS_DIR = Path(__file__).resolve().parents[1] / "assets" / "stickers" / "common"
W = H = 32
BG = (0, 0, 0, 0)


def _new() -> tuple[Image.Image, "Image.PixelAccess"]:
    img = Image.new("RGBA", (W, H), BG)
    return img, img.load()


def _fill_rect(px, x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int, int]) -> None:
    for y in range(y0, y1):
        for x in range(x0, x1):
            px[x, y] = color


def _save(img: Image.Image, name: str) -> None:
    out = STICKERS_DIR / f"{name}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(f"wrote {out}")


# -------- coffee: alias of the existing latte sticker --------------------------
def gen_coffee() -> None:
    src = STICKERS_DIR / "latte.png"
    dst = STICKERS_DIR / "coffee.png"
    if not src.exists():
        print(f"skip coffee: {src} missing — run _gen_phase0_sticker.py first")
        return
    shutil.copyfile(src, dst)
    print(f"wrote {dst} (copied from {src.name})")


# -------- tea: small cup with steam, green liquid -----------------------------
def gen_tea() -> None:
    img, px = _new()
    cup = (235, 230, 220, 255)
    rim = (190, 185, 175, 255)
    leaf = (90, 140, 70, 255)
    leaf_hi = (140, 180, 110, 255)
    saucer = (160, 130, 100, 255)
    steam = (200, 200, 200, 200)
    handle = (210, 205, 195, 255)

    # Steam wisps
    for x, y in [(13, 1), (14, 2), (13, 3), (17, 1), (18, 2), (17, 3)]:
        px[x, y] = steam
    # Cup body — narrower than the latte
    for y in range(10, 22):
        for x in range(9, 23):
            px[x, y] = cup
    # Rim
    for x in range(9, 23):
        px[x, 10] = rim
        px[x, 11] = rim
    # Tea surface (green)
    for y in range(12, 14):
        for x in range(10, 22):
            px[x, y] = leaf
    for x in range(11, 21):
        px[x, 12] = leaf_hi
    # Tiny floating leaf
    for x, y in [(15, 12), (16, 12), (16, 13)]:
        px[x, y] = leaf_hi
    # Handle on right
    for y in range(13, 18):
        px[24, y] = handle
    px[25, 14] = handle
    px[25, 16] = handle
    # Bottom curve
    for x in range(10, 22):
        px[x, 22] = rim
    # Saucer
    for x in range(5, 27):
        px[x, 23] = saucer
    for x in range(4, 28):
        px[x, 24] = saucer
    _save(img, "tea")


# -------- milktea: tall cup with straw + boba ---------------------------------
def gen_milktea() -> None:
    img, px = _new()
    cup = (250, 245, 235, 255)
    rim = (210, 205, 195, 255)
    tea = (200, 165, 130, 255)
    boba = (60, 40, 20, 255)
    straw = (240, 80, 80, 255)
    straw_dark = (180, 50, 50, 255)
    lid = (220, 215, 205, 255)

    # Lid
    _fill_rect(px, 8, 5, 24, 7, lid)
    _fill_rect(px, 9, 4, 23, 5, lid)
    # Straw
    for y in range(2, 12):
        px[14, y] = straw
        px[15, y] = straw_dark
    # Cup body — tall trapezoid-ish
    for y in range(7, 27):
        # narrow at top, wider at bottom
        offset = max(0, (y - 7) // 6)
        for x in range(9 - offset, 23 + offset):
            if 0 <= x < W:
                px[x, y] = cup
    # Rim
    for x in range(9, 23):
        px[x, 7] = rim
    # Milktea surface
    for y in range(9, 21):
        offset = max(0, (y - 7) // 6)
        for x in range(10 - offset, 22 + offset):
            if 0 <= x < W:
                px[x, y] = tea
    # Boba pearls clustered at the bottom
    for x, y in [
        (12, 22), (13, 22), (14, 22), (15, 22), (16, 22), (17, 22), (18, 22), (19, 22),
        (11, 23), (12, 23), (15, 23), (16, 23), (19, 23), (20, 23),
        (13, 24), (16, 24), (17, 24),
    ]:
        if 0 <= x < W and 0 <= y < H:
            px[x, y] = boba
    # Bottom edge
    for x in range(7, 25):
        px[x, 26] = rim
    _save(img, "milktea")


# -------- soda: can silhouette with bubbles -----------------------------------
def gen_soda() -> None:
    img, px = _new()
    can = (220, 50, 50, 255)
    can_hi = (255, 130, 130, 255)
    can_top = (180, 180, 180, 255)
    bubble = (220, 230, 255, 220)
    label = (250, 250, 250, 255)

    # Can top
    _fill_rect(px, 9, 4, 23, 6, can_top)
    _fill_rect(px, 10, 3, 22, 4, can_top)
    # Can body
    _fill_rect(px, 9, 6, 23, 27, can)
    # Highlight stripe
    _fill_rect(px, 10, 8, 12, 25, can_hi)
    # Label band
    _fill_rect(px, 9, 14, 23, 18, label)
    # Tab on top
    _fill_rect(px, 14, 5, 18, 6, (140, 140, 140, 255))
    # Bottom rim
    _fill_rect(px, 9, 27, 23, 28, can_top)
    # Bubbles drifting up
    for x, y in [(6, 6), (5, 9), (7, 12), (25, 7), (26, 11), (24, 14)]:
        px[x, y] = bubble
    _save(img, "soda")


# -------- beer: mug with foam head + handle -----------------------------------
def gen_beer() -> None:
    img, px = _new()
    foam = (250, 245, 220, 255)
    foam_sh = (220, 215, 190, 255)
    beer = (230, 175, 60, 255)
    beer_hi = (250, 215, 110, 255)
    glass = (200, 200, 210, 200)
    handle = (200, 200, 210, 255)

    # Foam head (rows 5..9)
    foam_pixels = [
        (10, 5), (11, 5), (13, 5), (15, 5), (16, 5), (18, 5), (20, 5), (21, 5),
        (9, 6), (10, 6), (11, 6), (12, 6), (13, 6), (14, 6), (15, 6), (16, 6),
        (17, 6), (18, 6), (19, 6), (20, 6), (21, 6), (22, 6),
        (9, 7), (10, 7), (11, 7), (12, 7), (13, 7), (14, 7), (15, 7), (16, 7),
        (17, 7), (18, 7), (19, 7), (20, 7), (21, 7), (22, 7),
    ]
    for x, y in foam_pixels:
        px[x, y] = foam
    # Foam shadow
    for x in range(9, 23):
        px[x, 8] = foam_sh
    # Beer body
    _fill_rect(px, 9, 9, 23, 26, beer)
    # Highlight stripe
    _fill_rect(px, 10, 10, 12, 24, beer_hi)
    # Glass edges
    for y in range(9, 26):
        px[9, y] = glass
        px[22, y] = glass
    # Handle
    handle_pixels = [
        (23, 11), (24, 11), (25, 12), (25, 13), (25, 14),
        (25, 15), (25, 16), (25, 17), (25, 18),
        (24, 19), (23, 19),
    ]
    for x, y in handle_pixels:
        if 0 <= x < W:
            px[x, y] = handle
    # Bottom
    for x in range(9, 23):
        px[x, 26] = glass
    _save(img, "beer")


# -------- spirit: rocks glass with amber liquid + ice cube --------------------
def gen_spirit() -> None:
    img, px = _new()
    glass = (220, 220, 230, 220)
    glass_dark = (180, 180, 195, 255)
    amber = (180, 110, 40, 255)
    amber_hi = (220, 150, 70, 255)
    ice = (240, 250, 255, 220)

    # Rocks glass body
    _fill_rect(px, 9, 13, 23, 26, glass)
    # Glass walls darker
    for y in range(13, 26):
        px[9, y] = glass_dark
        px[22, y] = glass_dark
    # Amber liquid
    _fill_rect(px, 10, 17, 22, 25, amber)
    # Highlight
    _fill_rect(px, 11, 17, 13, 22, amber_hi)
    # Ice cube
    _fill_rect(px, 14, 14, 18, 18, ice)
    px[14, 14] = (255, 255, 255, 255)
    px[15, 14] = (255, 255, 255, 255)
    # Bottom
    for x in range(9, 23):
        px[x, 26] = glass_dark
    _save(img, "spirit")


# -------- cocktail: martini glass triangle ------------------------------------
def gen_cocktail() -> None:
    img, px = _new()
    glass = (220, 220, 235, 220)
    glass_dark = (180, 180, 200, 255)
    drink = (255, 100, 130, 255)
    drink_hi = (255, 160, 180, 255)
    olive = (130, 170, 50, 255)
    stem = (200, 200, 220, 255)

    # Triangle bowl outlined
    triangle = [
        (8, 6), (9, 6), (10, 6), (11, 6), (12, 6), (13, 6), (14, 6), (15, 6),
        (16, 6), (17, 6), (18, 6), (19, 6), (20, 6), (21, 6), (22, 6), (23, 6),
        (9, 7), (22, 7),
        (10, 8), (21, 8),
        (11, 9), (20, 9),
        (12, 10), (19, 10),
        (13, 11), (18, 11),
        (14, 12), (17, 12),
        (15, 13), (16, 13),
    ]
    for x, y in triangle:
        px[x, y] = glass_dark
    # Drink fill — pink, narrowing as triangle does
    for y, (lo, hi) in enumerate([(10, 21), (11, 20), (12, 19), (13, 18), (14, 17)], start=7):
        for x in range(lo, hi + 1):
            px[x, y] = drink
    # Highlight on left
    for y, x in [(7, 11), (8, 12), (9, 13), (10, 14)]:
        px[x, y] = drink_hi
    # Olive
    px[16, 7] = olive
    px[16, 8] = olive
    # Stem
    for y in range(13, 24):
        px[15, y] = stem
        px[16, y] = stem
    # Base
    _fill_rect(px, 11, 24, 21, 26, glass_dark)
    _save(img, "cocktail")


# -------- wine: stem glass with red wine --------------------------------------
def gen_wine() -> None:
    img, px = _new()
    glass = (210, 210, 225, 220)
    glass_dark = (170, 170, 190, 255)
    wine = (140, 30, 50, 255)
    wine_hi = (200, 60, 80, 255)
    stem = (200, 200, 220, 255)

    # Bowl outline
    bowl_outline = [
        (12, 4), (13, 4), (18, 4), (19, 4),
        (11, 5), (20, 5),
        (10, 6), (21, 6),
        (10, 7), (21, 7),
        (10, 8), (21, 8),
        (10, 9), (21, 9),
        (10, 10), (21, 10),
        (11, 11), (20, 11),
        (12, 12), (19, 12),
        (13, 13), (14, 13), (15, 13), (16, 13), (17, 13), (18, 13),
    ]
    for x, y in bowl_outline:
        px[x, y] = glass_dark
    # Wine fill
    _fill_rect(px, 11, 7, 21, 12, wine)
    # Highlight
    _fill_rect(px, 12, 7, 14, 9, wine_hi)
    # Top open rim
    _fill_rect(px, 14, 4, 18, 5, glass)
    # Stem
    for y in range(13, 25):
        px[15, y] = stem
        px[16, y] = stem
    # Base
    _fill_rect(px, 11, 25, 21, 27, glass_dark)
    _save(img, "wine")


# -------- other: bottle silhouette --------------------------------------------
def gen_other() -> None:
    img, px = _new()
    bottle = (60, 110, 80, 255)
    bottle_hi = (90, 150, 110, 255)
    cap = (170, 110, 50, 255)
    cap_dark = (120, 80, 30, 255)
    label = (240, 240, 230, 255)
    label_text = (90, 60, 40, 255)

    # Cap
    _fill_rect(px, 13, 3, 19, 7, cap)
    _fill_rect(px, 13, 7, 19, 8, cap_dark)
    # Neck
    _fill_rect(px, 13, 8, 19, 12, bottle)
    # Body shoulders (slope outward)
    px[12, 11] = bottle
    px[20, 11] = bottle
    px[11, 12] = bottle
    px[21, 12] = bottle
    # Bottle body
    _fill_rect(px, 10, 12, 22, 27, bottle)
    # Highlight stripe
    _fill_rect(px, 11, 13, 12, 25, bottle_hi)
    # Label
    _fill_rect(px, 11, 17, 21, 22, label)
    _fill_rect(px, 13, 19, 19, 20, label_text)
    # Bottom
    _fill_rect(px, 10, 27, 22, 28, cap_dark)
    _save(img, "other")


GENERATORS = [
    gen_coffee, gen_tea, gen_milktea, gen_soda, gen_beer,
    gen_spirit, gen_cocktail, gen_wine, gen_other,
]


def main() -> None:
    for fn in GENERATORS:
        fn()
    print(f"\ngenerated {len(GENERATORS)} category stickers in {STICKERS_DIR}/")


if __name__ == "__main__":
    main()
