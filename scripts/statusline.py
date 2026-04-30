#!/usr/bin/env python3
"""Bottlecap buddy — statusline renderer.

Claude Code calls this every few hundred ms while the user is in a session,
piping a JSON blob to stdin (we ignore it). Whatever this prints to stdout
becomes the bottom statusline. Errors must never escape — Claude Code keeps
the previous statusline if we exit non-zero, but a noisy traceback on stderr
clutters the user's terminal. So: best effort, fail silent.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

EMPTY_STATUS_HINT = "🍾  bottlecap ready — try /bottlecap:sip <drink>"


def _render() -> Optional[str]:
    from core import db, render  # local import: keeps cold-start tiny on disabled path
    from core.config import STICKERS_DIR
    from core.rarity import Rarity

    with db.connect() as conn:
        if db.get_meta(conn, "buddy_enabled", "0") != "1":
            return None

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
        return EMPTY_STATUS_HINT

    sticker = STICKERS_DIR / "common" / "latte.png"
    if not sticker.exists():
        return EMPTY_STATUS_HINT

    project = row["project_name"] or ""
    if row["git_branch"] and row["git_branch"] != "HEAD":
        project = f"{project}@{row['git_branch']}"

    when = row["logged_at"]
    # Trim ISO timestamp to HH:MM for compactness.
    if "T" in when and len(when) >= 16:
        when = when[11:16]

    try:
        rarity = Rarity(row["rarity"])
    except ValueError:
        rarity = Rarity.COMMON

    return render.render_buddy(
        sticker,
        rarity,
        drink_name=row["canonical_name"],
        category=row["category"],
        when=when,
        project_label=project,
    )


def main() -> int:
    try:
        # Drain stdin so Claude Code's pipe doesn't block.
        try:
            sys.stdin.read()
        except Exception:
            pass
        out = _render()
        if out:
            sys.stdout.write(out)
    except Exception:
        # Fail silent — statusline must never break the host TUI.
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
