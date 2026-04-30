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

EMPTY_STATUS_HINT = "🍾  bottlecap ready — try /bottlecap:sip <drink>"
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
RESET = "\x1b[0m"
GAP = 2                  # min spaces between upstream column and buddy column.
RIGHT_MARGIN = 20        # leave room for Claude Code's own UI overlays (token
                         # counter, auto-mode hint) that sit on the right edge.
STATUS_RESERVE_ROWS = 2  # blank trailing rows so Claude Code paints its
                         # status (tokens / auto-mode hint) on dedicated rows
                         # instead of overlapping the buddy.


def _visible_width(line: str) -> int:
    """ANSI-stripped, wide-char-aware column width. CJK chars and emoji
    occupy 2 cells in most terminals; `len()` undercounts and breaks the
    right-edge alignment math."""
    stripped = ANSI_RE.sub("", line)
    width = 0
    for ch in stripped:
        if unicodedata.east_asian_width(ch) in ("W", "F"):
            width += 2
        elif 0x2600 <= ord(ch) <= 0x27BF or 0x1F300 <= ord(ch) <= 0x1FAFF:
            width += 2
        else:
            width += 1
    return width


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
    from core import db, render
    from core.config import STICKERS_DIR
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
        return EMPTY_STATUS_HINT, upstream

    sticker = STICKERS_DIR / "common" / "latte.png"
    if not sticker.exists():
        return EMPTY_STATUS_HINT, upstream

    project = row["project_name"] or ""
    if row["git_branch"] and row["git_branch"] != "HEAD":
        project = f"{project}@{row['git_branch']}"

    when = row["logged_at"]
    if "T" in when and len(when) >= 16:
        when = when[11:16]

    try:
        rarity = Rarity(row["rarity"])
    except ValueError:
        rarity = Rarity.COMMON

    buddy = render.render_buddy(
        sticker,
        rarity,
        drink_name=row["canonical_name"],
        category=row["category"],
        when=when,
        project_label=project,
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
    """Merge upstream's output (left) with buddy (right), line by line.

    All buddy lines are anchored to the same column so the art stays aligned
    even when upstream rows have wildly different widths. The anchor column is
    `max(longest upstream line, width - buddy_width - GAP)` — picks "fit
    inside terminal" when there's room, and "don't overlap upstream" when
    upstream is too wide (terminal will wrap that line, which is the lesser
    evil vs. mangling ANSI by truncating mid-sequence).
    """
    up_lines = upstream_out.rstrip("\n").split("\n") if upstream_out else [""]
    bud_lines = buddy.split("\n") if buddy else []
    if not bud_lines:
        return upstream_out.rstrip("\n")

    bud_width = max((_visible_width(l) for l in bud_lines), default=0)
    width = _terminal_width() - RIGHT_MARGIN
    longest_up = max((_visible_width(l) for l in up_lines), default=0)
    target_left = max(longest_up, width - bud_width - GAP)

    n = max(len(up_lines), len(bud_lines))
    out: list[str] = []
    for i in range(n):
        up = up_lines[i] if i < len(up_lines) else ""
        bud = bud_lines[i] if i < len(bud_lines) else ""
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
