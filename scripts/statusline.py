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


def _truncate_visible_left(line: str, max_width: int) -> str:
    """Like `_truncate_visible` but drops columns from the *left*, keeping the
    rightmost `max_width` visible columns. Used when the buddy needs to shrink
    to fit a narrow terminal — the meta text on the right is more important
    than the pixel art on the left, so we trim the art side first.

    If anything was dropped, prepend `…` (1 col). All preceding ANSI sequences
    are dropped along with their characters, and the kept tail is preceded by
    a RESET so we start with a clean SGR state."""
    if max_width <= 0:
        return RESET
    if _visible_width(line) <= max_width:
        return line
    # Walk left-to-right, recording (start_pos, visible_col) for each text
    # char. Then pick the smallest start_pos whose remaining visible width
    # fits in (max_width - 1) so we have room for the leading `…`.
    chars: list[tuple[int, int, int]] = []  # (pos, end_pos, char_width)
    pos = 0
    while pos < len(line):
        m = ANSI_RE.match(line, pos)
        if m:
            pos = m.end()
            continue
        ch = line[pos]
        chars.append((pos, pos + 1, _char_width(ch)))
        pos += 1
    total = sum(cw for _, _, cw in chars)
    keep = max_width - 1  # leave 1 col for the leading `…`
    cumulative = 0
    keep_from = len(line)
    for start, _, cw in chars:
        if total - cumulative <= keep:
            keep_from = start
            break
        cumulative += cw
    return "…" + RESET + line[keep_from:]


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
    """Merge upstream (left) with buddy (right). Buddy meta is always
    anchored to the terminal's right edge; upstream rows that don't fit get
    ANSI-aware truncated with `…`. When the terminal is too narrow for both
    at full size, the buddy art shrinks (truncated from the left, keeping the
    rightmost meta columns) before upstream is dropped — claude-hud always
    keeps at least 1 column with `…`, so neither side disappears."""
    up_lines = upstream_out.rstrip("\n").split("\n") if upstream_out else [""]
    bud_lines = buddy.split("\n") if buddy else []
    if not bud_lines:
        return upstream_out.rstrip("\n")

    bud_width = max((_visible_width(l) for l in bud_lines), default=0)
    # `width - 1` keeps one safety column: some terminals wrap when content
    # reaches column N exactly, and a wrap pushes the row below the visible
    # statusline area, which is what makes the buddy "disappear" at narrow
    # widths. Leaving 1 column free avoids that across xterm / Windows
    # Terminal / iTerm2 alike.
    width = max(0, _terminal_width() - RIGHT_MARGIN - 1)
    min_upstream = 1  # guarantee claude-hud keeps at least `…`.
    if width >= bud_width + GAP + min_upstream:
        target_left = width - bud_width - GAP
        bud_target = bud_width
    elif width > GAP + min_upstream:
        # Cramped: buddy art shrinks to make room for at least 1 col of
        # upstream. The buddy is truncated from the *left*, keeping the
        # rightmost meta columns flush against the right edge.
        target_left = min_upstream
        bud_target = max(0, width - GAP - min_upstream)
    else:
        # Microscopic terminal — drop upstream as a last resort.
        target_left = 0
        bud_target = max(0, width)

    n = max(len(up_lines), len(bud_lines))
    out: list[str] = []
    for i in range(n):
        up = up_lines[i] if i < len(up_lines) else ""
        bud = bud_lines[i] if i < len(bud_lines) else ""
        if _visible_width(up) > target_left:
            up = _truncate_visible(up, target_left)
        if bud and _visible_width(bud) > bud_target:
            bud = _truncate_visible_left(bud, bud_target)
        if target_left == 0 and bud:
            line = " " * max(0, width - _visible_width(bud)) + bud
        elif bud:
            pad = max(0, target_left - _visible_width(up))
            line = f"{up}{RESET}{' ' * pad}{' ' * GAP}{bud}"
        else:
            line = f"{up}{RESET}"
        # Final guard: claude-hud's own ANSI sequences can carry zero-width
        # metadata that surprises grapheme counters. Hard-truncate the
        # composed line to width as a last resort.
        if _visible_width(line) > width:
            line = _truncate_visible(line, width)
        out.append(line)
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
