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


def render_icon(sticker_path: Path, *, size: int = BUDDY_PIXEL_SIZE) -> list[str]:
    """Downscale a sticker to a square `size`×`size` icon and return its
    half-block lines (height = ceil(size/2), width = size cols).

    Crisp-pixel-art conventions: BOX averages each block's color, alpha is
    thresholded to {0, 255}, and same-column half-block pairs are promoted to
    full blocks so terminals (notably Warp) don't add a sub-pixel offset
    between ▀ and ▄. Transparent rows at the top are trimmed so the visible
    sprite anchors to the top of the returned lines."""
    img = Image.open(sticker_path).convert("RGBA")
    img.thumbnail((size, size), Image.BOX)
    px = img.load()
    for y in range(img.size[1]):
        for x in range(img.size[0]):
            r, g, b, a = px[x, y]
            px[x, y] = (0, 0, 0, 0) if a < 64 else (r, g, b, 255)
    rows = (img.size[1] + 1) // 2
    for cy in range(rows):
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
    import re as _re
    def _is_blank_row(s: str) -> bool:
        return not _re.sub(r"\x1b\[[0-9;]*m", "", s).strip()
    while art_lines and _is_blank_row(art_lines[0]):
        art_lines = art_lines[1:]
    return art_lines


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


def _buddy_meta_lines(drink_name: str, category: str, rarity: Rarity, when: str) -> list[str]:
    glyph = _CATEGORY_GLYPH.get(category, "🍶")
    rarity_label = rarity.value.upper()
    return [
        f"{glyph} {drink_name} · {rarity_label}",
        t("buddy.logged_at", time=when),
    ]


def render_buddy(
    sticker_path: Path,
    rarity: Rarity,
    *,
    drink_name: str,
    category: str,
    when: str,
) -> str:
    """Side-by-side buddy: 8×8 art on the left, meta lines on the right.
    Always returns BUDDY_FIXED_ROWS lines so the statusline height is stable."""
    art_lines = render_icon(sticker_path, size=BUDDY_PIXEL_SIZE)
    art_width = BUDDY_PIXEL_SIZE  # half-block cols match pixel cols
    meta_lines = _buddy_meta_lines(drink_name, category, rarity, when)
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


def render_buddy_vertical(
    sticker_path: Path,
    rarity: Rarity,
    *,
    drink_name: str,
    category: str,
    when: str,
) -> str:
    """Stacked buddy: 8×8 art on top, meta lines below. Used when the
    terminal is too narrow for the side-by-side layout. All rows are right-
    padded to a common width so wrap-mode width math stays consistent."""
    art_lines = render_icon(sticker_path, size=BUDDY_PIXEL_SIZE)
    meta_lines = _buddy_meta_lines(drink_name, category, rarity, when)
    common_width = max(
        max((_strip_ansi_len(a) for a in art_lines), default=0),
        max((_strip_ansi_len(m) for m in meta_lines), default=0),
        BUDDY_PIXEL_SIZE,
    )
    out: list[str] = []
    for line in art_lines:
        pad = " " * max(0, common_width - _strip_ansi_len(line))
        out.append(f"{line}{RESET}{pad}")
    for line in meta_lines:
        pad = " " * max(0, common_width - _strip_ansi_len(line))
        out.append(f"{line}{pad}")
    return "\n".join(out)


# Stamp / envelope / seal / chop borders for the small icons used by
# /sip-today. Each row in cmd_today picks one randomly (seeded by log_id) so
# the page reads as a sticker book — same data, varied frames.
_STAMP_STYLES: dict[str, dict[str, str]] = {
    "postage":  {"tl": "·", "tr": "·", "bl": "·", "br": "·", "h": "·", "v": "·"},
    "wax":      {"tl": "╭", "tr": "╮", "bl": "╰", "br": "╯", "h": "┄", "v": "┊"},
    "envelope": {"tl": "┌", "tr": "┐", "bl": "└", "br": "┘", "h": "─", "v": "│"},
    "seal":     {"tl": "✦", "tr": "✦", "bl": "✦", "br": "✦", "h": "━", "v": "┃"},
    "chop":     {"tl": "╬", "tr": "╬", "bl": "╬", "br": "╬", "h": "═", "v": "║"},
    "dotted":   {"tl": "┌", "tr": "┐", "bl": "└", "br": "┘", "h": "┈", "v": "┊"},
}
STAMP_STYLE_NAMES: tuple[str, ...] = tuple(_STAMP_STYLES.keys())


def render_stamp(art_lines: list[str], style: str = "envelope") -> list[str]:
    """Wrap pre-rendered icon lines in one of the decorative border styles
    above. Inner width is taken from the widest art line; shorter lines are
    right-padded with spaces so the right border lines up."""
    s = _STAMP_STYLES.get(style, _STAMP_STYLES["envelope"])
    inner_width = max((_strip_ansi_len(line) for line in art_lines), default=0)
    h_bar = s["h"] * inner_width
    out = [f"{s['tl']}{h_bar}{s['tr']}"]
    for line in art_lines:
        pad = " " * max(0, inner_width - _strip_ansi_len(line))
        out.append(f"{s['v']}{line}{RESET}{pad}{s['v']}")
    out.append(f"{s['bl']}{h_bar}{s['br']}")
    return out


def render_buddy_icon_only(sticker_path: Path) -> str:
    """Last-resort buddy: just the 8×8 art, no meta. Same width as full buddy
    art so layout math doesn't change."""
    art_lines = render_icon(sticker_path, size=BUDDY_PIXEL_SIZE)
    common_width = max(
        max((_strip_ansi_len(a) for a in art_lines), default=0),
        BUDDY_PIXEL_SIZE,
    )
    out: list[str] = []
    for line in art_lines:
        pad = " " * max(0, common_width - _strip_ansi_len(line))
        out.append(f"{line}{RESET}{pad}")
    return "\n".join(out)
