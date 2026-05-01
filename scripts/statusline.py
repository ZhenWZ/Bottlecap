#!/usr/bin/env python3
"""Bottlecap buddy — statusline renderer.

Claude Code calls this every few hundred ms while the user is in a session,
piping a JSON blob to stdin. Whatever this prints to stdout becomes the
bottom statusline. Errors must never escape — Claude Code keeps the previous
statusline if we exit non-zero, but a noisy traceback on stderr clutters the
user's terminal. So: best effort, fail silent.

Two modes:
  - solo:  output our buddy art + meta.
  - wrap:  meta.upstream_statusline_cmd is set (e.g. claude-hud). Run it with
           the same stdin, then merge buddy on the right of each line.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.i18n import t  # noqa: E402
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
RESET = "\x1b[0m"
GAP = 2                  # min spaces between upstream column and buddy column.
RIGHT_MARGIN = 0         # hug the terminal right edge. Claude Code's overlays
                         # (token counter, auto-mode hint) get out of the way
                         # via STATUS_RESERVE_ROWS below — they paint on the
                         # blank trailing rows, not on the buddy rows.
STATUS_RESERVE_ROWS = 2  # blank trailing rows so Claude Code paints its
                         # status (tokens / auto-mode hint) on dedicated rows
                         # instead of overlapping the buddy.


def _char_width(ch: str) -> int:
    """Visual cell width of a single char. CJK / emoji ≈ 2 in most modern
    terminals; everything else is 1."""
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    cp = ord(ch)
    if 0x2600 <= cp <= 0x27BF or 0x1F300 <= cp <= 0x1FAFF:
        return 2
    return 1


def _visible_width(line: str) -> int:
    """ANSI-stripped, wide-char-aware column width."""
    return sum(_char_width(ch) for ch in ANSI_RE.sub("", line))


def _truncate_visible(line: str, max_width: int) -> str:
    """Cut `line` to at most `max_width` visible columns. ANSI escape sequences
    pass through unchanged. If anything was dropped, append `…` (1 col) to
    signal truncation. Always ends with RESET so we don't leak SGR state into
    the buddy column."""
    if max_width <= 0:
        return RESET
    out: list[str] = []
    width = 0
    pos = 0
    truncated = False
    while pos < len(line):
        m = ANSI_RE.match(line, pos)
        if m:
            out.append(m.group(0))
            pos = m.end()
            continue
        ch = line[pos]
        cw = _char_width(ch)
        # Reserve 1 col for the ellipsis if we end up truncating.
        if width + cw > max_width - 1:
            truncated = True
            break
        out.append(ch)
        width += cw
        pos += 1
    if truncated:
        out.append("…")
    out.append(RESET)
    return "".join(out)


def _terminal_width(default: int = 120) -> int:
    # Claude Code invokes the statusline with stdout piped, so
    # shutil.get_terminal_size() can't read stdout's TTY size and silently
    # returns the fallback (default=120). On narrower terminals (a typical
    # WSL pane is 80 cols) that overestimate makes us compose lines wider
    # than the terminal can show, and the buddy column wraps off-screen.
    # Try every fd, then /dev/tty (the controlling terminal — works even
    # when all three stdio fds are piped, which we've seen on WSL).
    for fd in (2, 1, 0):
        try:
            cols = os.get_terminal_size(fd).columns
            if cols > 0:
                return cols
        except OSError:
            pass
    try:
        tty_fd = os.open("/dev/tty", os.O_RDONLY | os.O_NOCTTY)
        try:
            cols = os.get_terminal_size(tty_fd).columns
            if cols > 0:
                return cols
        finally:
            os.close(tty_fd)
    except OSError:
        pass
    cols = os.environ.get("COLUMNS")
    if cols and cols.isdigit():
        n = int(cols)
        if n > 0:
            return n
    try:
        cols = shutil.get_terminal_size((default, 24)).columns
        return cols if cols > 0 else default
    except Exception:
        return default


class _BuddyVariants:
    """Three pre-rendered buddy layouts so `_combine` can pick whichever fits."""

    __slots__ = ("full", "vertical", "icon_only")

    def __init__(self, full: str, vertical: str, icon_only: str) -> None:
        self.full = full
        self.vertical = vertical
        self.icon_only = icon_only


def _render_buddy() -> tuple[Optional["_BuddyVariants | str"], str | None, str]:
    """Returns (buddy, upstream_cmd, wrap_priority).

    `buddy` is one of:
      - None       : buddy disabled
      - str        : empty-state hint (rendered as-is, never decomposed)
      - _BuddyVariants : full / vertical / icon-only ready to merge

    `wrap_priority` is "buddy" (default) or "hud", read from
    meta.wrap_priority. Controls the tie-break when neither layout fits.
    """
    from core import catalog, db, render
    from core.config import STICKERS_DIR
    from core.i18n import current_lang
    from core.rarity import Rarity

    with db.connect() as conn:
        upstream = db.get_meta(conn, "upstream_statusline_cmd")
        wrap_priority = db.get_meta(conn, "wrap_priority", "buddy") or "buddy"
        if wrap_priority not in ("buddy", "hud"):
            wrap_priority = "buddy"
        if db.get_meta(conn, "buddy_enabled", "0") != "1":
            return None, upstream, wrap_priority

        row = conn.execute(
            """
            SELECT l.logged_at, l.project_name, l.git_branch, l.rarity,
                   c.canonical_name, c.category
            FROM drink_logs l
            JOIN drinks_catalog c ON c.id = l.drink_id
            ORDER BY l.logged_at DESC
            LIMIT 1
            """
        ).fetchone()

    if row is None:
        return t("buddy.empty_hint"), upstream, wrap_priority

    # Pick the sticker the same way cmd_sip._select_sticker does so the buddy
    # mirrors the card art: bespoke → category fallback → latte placeholder.
    canonical = row["canonical_name"]
    category = row["category"]
    for candidate in (
        STICKERS_DIR / row["rarity"] / f"{canonical}.png",
        STICKERS_DIR / "common" / f"{canonical}.png",
        STICKERS_DIR / "common" / f"{category}.png",
        STICKERS_DIR / "common" / "latte.png",
    ):
        if candidate.exists():
            sticker = candidate
            break
    else:
        return t("buddy.empty_hint"), upstream, wrap_priority

    when = row["logged_at"]
    if "T" in when and len(when) >= 16:
        when = when[11:16]

    try:
        rarity = Rarity(row["rarity"])
    except ValueError:
        rarity = Rarity.COMMON

    drink_label = catalog.display_name(
        catalog.Drink(
            id=0,
            canonical_name=row["canonical_name"],
            category=row["category"],
            aliases=[],
            display_en=catalog._seed_display_en().get(row["canonical_name"]),
        ),
        current_lang(),
    )
    variants = _BuddyVariants(
        full=render.render_buddy(
            sticker, rarity,
            drink_name=drink_label, category=row["category"], when=when,
        ),
        vertical=render.render_buddy_vertical(
            sticker, rarity,
            drink_name=drink_label, category=row["category"], when=when,
        ),
        icon_only=render.render_buddy_icon_only(sticker),
    )
    return variants, upstream, wrap_priority


def _run_upstream(cmd: str, stdin_data: str, timeout: float = 2.0) -> str:
    try:
        p = subprocess.run(
            cmd,
            shell=True,
            input=stdin_data,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return p.stdout or ""
    except Exception:
        return ""


def _bud_width(buddy: str) -> int:
    return max((_visible_width(l) for l in buddy.split("\n")), default=0)


def _merge_lines(upstream_out: str, buddy: str, *, width: int, gap: int = GAP) -> str:
    """Right-anchor `buddy` in a `width`-cell column with `upstream_out` on
    the left, truncating upstream when needed. Each buddy variant is
    pre-padded to a uniform width, so we just compute one `target_left`.

    `gap` is the spacer between upstream and buddy. The caller in `_combine`
    shrinks it from the default 2 down to 0 on narrow terminals so the
    full buddy variant stays visible longer before we drop to a smaller form."""
    up_lines = upstream_out.rstrip("\n").split("\n") if upstream_out else [""]
    bud_lines = buddy.split("\n")
    bud_w = _bud_width(buddy)
    target_left = max(0, width - bud_w - gap)

    n = max(len(up_lines), len(bud_lines))
    out: list[str] = []
    for i in range(n):
        up = up_lines[i] if i < len(up_lines) else ""
        bud = bud_lines[i] if i < len(bud_lines) else ""
        if _visible_width(up) > target_left:
            up = _truncate_visible(up, target_left)
        if target_left == 0:
            line = bud
        else:
            pad = max(0, target_left - _visible_width(up))
            line = f"{up}{RESET}{' ' * pad}{' ' * gap}{bud}"
        if _visible_width(line) > width:
            line = _truncate_visible(line, width)
        out.append(line)
    return "\n".join(out)


def _combine(
    upstream_out: str,
    buddy: "_BuddyVariants | str | None",
    *,
    wrap_priority: str = "buddy",
) -> str:
    """Pick the widest buddy variant that fits next to upstream; if none
    fits, drop one side based on `wrap_priority` ("buddy" → drop upstream,
    "hud" → drop buddy).

    Ladder (in feasibility order):
      1. side-by-side full           → bud_full + gap + min_upstream <= width
      2. side-by-side vertical       → bud_vertical_w + gap + min_upstream <= width
      3. side-by-side icon-only      → bud_icon_w + gap + min_upstream <= width
      4. tie-break:
         - wrap_priority == "buddy" : drop upstream, show widest buddy
                                       form that fits in `width`
         - wrap_priority == "hud"   : show upstream as-is (no buddy row)

    `gap` is adaptive: at each tier we use `min(GAP, width - bud_w - 1)`,
    so the full buddy holds onto the row even when the spacer has to
    collapse to 0. Showing the buddy intact matters more than the
    decorative gap.
    """
    width = max(0, _terminal_width() - RIGHT_MARGIN - 1)

    # No buddy at all — pass upstream through.
    if buddy is None:
        return upstream_out.rstrip("\n")

    # Empty-state hint (string) — same right-anchoring math as a one-line buddy.
    if isinstance(buddy, str):
        return _merge_lines(upstream_out, buddy, width=width)

    min_upstream = 1  # guarantee at least `…` of upstream when we keep it.
    full_w = _bud_width(buddy.full)
    vertical_w = _bud_width(buddy.vertical)
    icon_w = _bud_width(buddy.icon_only)

    # 1–3: try side-by-side variants from richest to leanest. Gap shrinks
    # from GAP down to 0 as needed — keeping the full buddy on screen at
    # narrow widths beats the visual breathing room of a 2-cell spacer.
    for variant in (buddy.full, buddy.vertical, buddy.icon_only):
        bud_w = _bud_width(variant)
        slack = width - bud_w - min_upstream
        if slack >= 0:
            gap = min(GAP, slack)
            return _merge_lines(upstream_out, variant, width=width, gap=gap)

    # 4: tie-break.
    if wrap_priority == "hud":
        # Drop the buddy entirely; pass upstream through verbatim.
        return upstream_out.rstrip("\n")

    # buddy priority: show whichever variant fits across the full width.
    for variant in (buddy.full, buddy.vertical, buddy.icon_only):
        if _bud_width(variant) <= width:
            # Right-anchor with no upstream.
            return _merge_lines("", variant, width=width)

    # Even icon-only doesn't fit — render icon-only flush left and let the
    # terminal handle whatever truncation it does. Better than nothing.
    return _merge_lines("", buddy.icon_only, width=max(width, icon_w))


def main() -> int:
    stdin_data = ""
    try:
        try:
            stdin_data = sys.stdin.read()
        except Exception:
            pass

        buddy, upstream_cmd, wrap_priority = _render_buddy()

        if upstream_cmd:
            up_out = _run_upstream(upstream_cmd, stdin_data)
            sys.stdout.write(_combine(up_out, buddy, wrap_priority=wrap_priority))
            sys.stdout.write("\n" * STATUS_RESERVE_ROWS)
        elif buddy:
            # Solo mode: no upstream, so wrap_priority is irrelevant. The
            # _combine path with empty upstream still handles right-anchoring.
            sys.stdout.write(_combine("", buddy, wrap_priority=wrap_priority))
            sys.stdout.write("\n" * STATUS_RESERVE_ROWS)
        # else: no upstream, no buddy → empty stdout (statusline blanks out).
    except Exception:
        # Fail silent — statusline must never break the host TUI.
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
