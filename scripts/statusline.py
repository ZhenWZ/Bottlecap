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
    cols = os.environ.get("COLUMNS")
    if cols and cols.isdigit():
        return int(cols)
    try:
        return shutil.get_terminal_size((default, 24)).columns
    except Exception:
        return default


def _render_buddy() -> tuple[Optional[str], str | None]:
    """Returns (buddy_text, upstream_cmd). buddy_text is None when buddy is off."""
    from core import catalog, db, render
    from core.config import STICKERS_DIR
    from core.i18n import current_lang
    from core.rarity import Rarity

    with db.connect() as conn:
        upstream = db.get_meta(conn, "upstream_statusline_cmd")
        if db.get_meta(conn, "buddy_enabled", "0") != "1":
            return None, upstream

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
        return t("buddy.empty_hint"), upstream

    sticker = STICKERS_DIR / "common" / "latte.png"
    if not sticker.exists():
        return t("buddy.empty_hint"), upstream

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
    buddy = render.render_buddy(
        sticker,
        rarity,
        drink_name=drink_label,
        category=row["category"],
        when=when,
    )
    return buddy, upstream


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


def _combine(upstream_out: str, buddy: str | None) -> str:
    """Merge upstream (left) with buddy (right). Buddy is always anchored at
    the right edge of the usable area (`width - bud_width - GAP`); upstream
    rows that are too wide get ANSI-aware truncated with `…` so the buddy
    column stays clean."""
    up_lines = upstream_out.rstrip("\n").split("\n") if upstream_out else [""]
    bud_lines = buddy.split("\n") if buddy else []
    if not bud_lines:
        return upstream_out.rstrip("\n")

    bud_width = max((_visible_width(l) for l in bud_lines), default=0)
    width = _terminal_width() - RIGHT_MARGIN
    target_left = max(0, width - bud_width - GAP)

    n = max(len(up_lines), len(bud_lines))
    out: list[str] = []
    for i in range(n):
        up = up_lines[i] if i < len(up_lines) else ""
        bud = bud_lines[i] if i < len(bud_lines) else ""
        if _visible_width(up) > target_left:
            up = _truncate_visible(up, target_left)
        pad = max(0, target_left - _visible_width(up))
        # RESET before spacer wipes any leftover bg from upstream.
        out.append(f"{up}{RESET}{' ' * pad}{' ' * GAP}{bud}")
    return "\n".join(out)


def main() -> int:
    stdin_data = ""
    try:
        try:
            stdin_data = sys.stdin.read()
        except Exception:
            pass

        buddy, upstream_cmd = _render_buddy()

        if upstream_cmd:
            up_out = _run_upstream(upstream_cmd, stdin_data)
            sys.stdout.write(_combine(up_out, buddy))
            sys.stdout.write("\n" * STATUS_RESERVE_ROWS)
        elif buddy:
            # Solo mode: still anchor buddy to the right edge so it sits in the
            # same place users expect from wrap mode. _combine with empty
            # upstream handles the math.
            sys.stdout.write(_combine("", buddy))
            sys.stdout.write("\n" * STATUS_RESERVE_ROWS)
        # else: no upstream, no buddy → empty stdout (statusline blanks out).
    except Exception:
        # Fail silent — statusline must never break the host TUI.
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
