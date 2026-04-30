from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from PIL import Image

from .i18n import t
from .rarity import Rarity

# ANSI helpers
RESET = "\x1b[0m"
HALF_UPPER = "▀"  # fg = top pixel, bg = bottom pixel.
HALF_LOWER = "▄"  # fg = bottom pixel, bg = top pixel.

# Per-rarity border glyphs and accent colors. COMMON has no border.
_BORDERS = {
    Rarity.SILVER: {
        "tl": "┌", "tr": "┐", "bl": "└", "br": "┘",
        "h": "─", "v": "│",
        "color": (160, 160, 160),
    },
    Rarity.GOLD: {
        "tl": "╔", "tr": "╗", "bl": "╚", "br": "╝",
        "h": "═", "v": "║",
        "color": (212, 175, 55),
    },
    Rarity.LEGENDARY: {
        "tl": "╔", "tr": "╗", "bl": "╚", "br": "╝",
        "h": "═", "v": "║",
        "color": (255, 100, 200),
    },
    Rarity.LIMITED: {
        "tl": "┏", "tr": "┓", "bl": "┗", "br": "┛",
        "h": "━", "v": "┃",
        "color": (100, 200, 255),
    },
}


def detect_terminal_capability() -> str:
    """Phase 0: always return "ansi" — we only ship the half-block fallback,
    per spec §9.3. Detection logic stays here so Phase 1+ can swap in iTerm2 /
    Kitty inline-image protocols without touching callers."""
    if os.environ.get("BOTTLECAP_FORCE_RENDER"):
        return os.environ["BOTTLECAP_FORCE_RENDER"]
    return "ansi"


def _fg(r: int, g: int, b: int) -> str:
    return f"\x1b[38;2;{r};{g};{b}m"


def _bg(r: int, g: int, b: int) -> str:
    return f"\x1b[48;2;{r};{g};{b}m"


def _is_opaque(px: tuple) -> bool:
    return len(px) < 4 or px[3] > 0


def _rgb(px: tuple) -> tuple[int, int, int]:
    return px[0], px[1], px[2]


def _render_pixel_grid(img: Image.Image) -> list[str]:
    """Convert RGBA image to ANSI half-block lines.

    Transparent pixels emit no color code so the terminal's own background
    shows through — the card looks correct on both light and dark themes.
    """
    img = img.convert("RGBA")
    w, h = img.size
    if h % 2 == 1:
        new = Image.new("RGBA", (w, h + 1), (0, 0, 0, 0))
        new.paste(img, (0, 0))
        img = new
        h += 1
    pixels = img.load()
    lines: list[str] = []
    for y in range(0, h, 2):
        parts: list[str] = []
        for x in range(w):
            top, bot = pixels[x, y], pixels[x, y + 1]
            t_op, b_op = _is_opaque(top), _is_opaque(bot)
            if not t_op and not b_op:
                parts.append(RESET + " ")
            elif t_op and b_op:
                parts.append(_fg(*_rgb(top)) + _bg(*_rgb(bot)) + HALF_UPPER)
            elif t_op and not b_op:
                # Solid top half, transparent bottom: fg=top, no bg.
                parts.append(RESET + _fg(*_rgb(top)) + HALF_UPPER)
            else:
                # Solid bottom half, transparent top: use ▄ with fg=bottom, no bg.
                parts.append(RESET + _fg(*_rgb(bot)) + HALF_LOWER)
        parts.append(RESET)
        lines.append("".join(parts))
    return lines


def _wrap_with_border(lines: list[str], rarity: Rarity, inner_width: int) -> list[str]:
    style = _BORDERS.get(rarity)
    if style is None:
        return lines
    color = _fg(*style["color"])
    h_bar = style["h"] * inner_width
    top = f"{color}{style['tl']}{h_bar}{style['tr']}{RESET}"
    bot = f"{color}{style['bl']}{h_bar}{style['br']}{RESET}"
    bordered = [top]
    for ln in lines:
        bordered.append(f"{color}{style['v']}{RESET}{ln}{color}{style['v']}{RESET}")
    bordered.append(bot)
    return bordered


_CATEGORY_GLYPH = {
    "coffee": "☕",
    "tea": "🍵",
    "milktea": "🧋",
    "soda": "🥤",
    "beer": "🍺",
    "spirit": "🥃",
    "cocktail": "🍸",
    "other": "🍶",
}


def render_card(
    sticker_path: Path,
    rarity: Rarity,
    *,
    drink_name: str,
    category: str,
    when: str,
    project_label: Optional[str],
) -> str:
    """Compose the full card: bordered pixel art + metadata line."""
    img = Image.open(sticker_path)
    grid = _render_pixel_grid(img)
    bordered = _wrap_with_border(grid, rarity, inner_width=img.size[0])

    glyph = _CATEGORY_GLYPH.get(category, "🍶")
    rarity_label = rarity.value.upper()
    project_chunk = f" · {project_label}" if project_label else ""
    footer = f"{glyph} {drink_name} · {rarity_label} · {when}{project_chunk}"

    return "\n".join([*bordered, footer])


# Buddy: smaller layout meant to live in a multi-line statusline. We downscale
# the source 32×32 sticker (NEAREST keeps the pixel-art look) and place 3 lines
# of metadata to the right of the art column.
BUDDY_PIXEL_SIZE = 8    # → 8 cols × 4 rows of half-block characters.
BUDDY_ART_PAD = 2       # spaces between art and metadata.
BUDDY_FIXED_ROWS = 4    # always emit exactly this many rows so the statusline
                        # height stays stable as content shifts.


def _strip_ansi_len(s: str) -> int:
    """Visual column width: ANSI-stripped, wide-char-aware.

    CJK characters and most emoji render in 2 cells in modern terminals, so
    `len()` undercounts. Without this, buddy art and meta misalign whenever
    the drink name has Chinese characters.
    """
    import re
    import unicodedata
    stripped = re.sub(r"\x1b\[[0-9;]*m", "", s)
    width = 0
    for ch in stripped:
        if unicodedata.east_asian_width(ch) in ("W", "F"):
            width += 2
        elif 0x2600 <= ord(ch) <= 0x27BF or 0x1F300 <= ord(ch) <= 0x1FAFF:
            # Misc symbols + emoji blocks; most terminals render as 2 cells.
            width += 2
        else:
            width += 1
    return width


def render_buddy(
    sticker_path: Path,
    rarity: Rarity,
    *,
    drink_name: str,
    category: str,
    when: str,
) -> str:
    img = Image.open(sticker_path).convert("RGBA")
    # BOX averages each 4×4 source block; NEAREST picked only the top-left
    # pixel and dropped features that didn't land on the sample grid (notably
    # the saucer in the bottom row). Threshold alpha back to {0, 255} so the
    # result keeps a crisp pixel-art look — only the *color* is averaged.
    img.thumbnail((BUDDY_PIXEL_SIZE, BUDDY_PIXEL_SIZE), Image.BOX)
    px = img.load()
    for y in range(img.size[1]):
        for x in range(img.size[0]):
            r, g, b, a = px[x, y]
            px[x, y] = (0, 0, 0, 0) if a < 64 else (r, g, b, 255)
    # Promote half-block cells to full blocks. Each char row pairs two pixel
    # rows; when only one is opaque the cell renders as ▀ or ▄, which Warp
    # and some other terminals draw with a sub-pixel horizontal offset
    # relative to the full block █ — that's the "buddy last row shifted left"
    # effect the user reported. Copying the opaque half into the empty half
    # makes every cell a full block, killing the disparity.
    for cy in range(BUDDY_FIXED_ROWS):
        top_y, bot_y = cy * 2, cy * 2 + 1
        if bot_y >= img.size[1]:
            break
        for x in range(img.size[0]):
            top, bot = px[x, top_y], px[x, bot_y]
            if top[3] == 255 and bot[3] == 0:
                px[x, bot_y] = top
            elif bot[3] == 255 and top[3] == 0:
                px[x, top_y] = bot
    art_lines = _render_pixel_grid(img)
    art_width = img.size[0]
    # Drop leading fully-transparent char rows so the visible cup starts on
    # the same row as the drink name. Sprites like the latte have an empty
    # top row (steam area) that otherwise pushes the cup down one line
    # below the meta. We trim instead of resizing so the art shape is
    # preserved exactly — just shifted up.
    import re as _re
    def _is_blank_row(s: str) -> bool:
        return not _re.sub(r"\x1b\[[0-9;]*m", "", s).strip()
    while art_lines and _is_blank_row(art_lines[0]):
        art_lines = art_lines[1:]

    glyph = _CATEGORY_GLYPH.get(category, "🍶")
    rarity_label = rarity.value.upper()
    meta_lines = [
        f"{glyph} {drink_name} · {rarity_label}",
        t("buddy.logged_at", time=when),
    ]
    # Right-pad each meta line to a common width so every output row ends at
    # the same column. Without this, rows with short / empty meta look "shifted
    # left" relative to the longest meta row.
    meta_pad_target = max((_strip_ansi_len(m) for m in meta_lines), default=0)

    pad_target = art_width + BUDDY_ART_PAD
    out: list[str] = []
    for i in range(BUDDY_FIXED_ROWS):
        art = art_lines[i] if i < len(art_lines) else ""
        visible = _strip_ansi_len(art)
        spacer = " " * max(0, pad_target - visible)
        meta = meta_lines[i] if i < len(meta_lines) else ""
        meta = meta + " " * max(0, meta_pad_target - _strip_ansi_len(meta))
        out.append(f"{art}{RESET}{spacer}{meta}")
    return "\n".join(out)
