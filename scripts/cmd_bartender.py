#!/usr/bin/env python3
"""/bartender — top-level "ask the bartender" command.

Emits two machine-tagged sections to stdout:

  BARTENDER:
    <indented YAML context: time / weekday / project / branch / recent /
     available_categories / mood? / style? / ask>

  RECEIPT_TEMPLATE:
    <ASCII paper-receipt skeleton with {DRINK_NAME}, {INGREDIENT_n} +
     {AMOUNT_n}, {MOOD_LINE} placeholders>

The companion `commands/bartender.md` instructs Claude to read both blocks,
pick exactly one drink, and reply only with the rendered receipt — no
preamble, no reasoning, no "Here is…". Per SPEC §5.5 privacy, the YAML
carries no diff content, no notes, no paths beyond project_name + branch.
"""
from __future__ import annotations

import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import context, db  # noqa: E402

BARTENDER_SENTINEL = "BARTENDER:"
RECEIPT_SENTINEL = "RECEIPT_TEMPLATE:"


def _recent_logs(conn: sqlite3.Connection, *, days: int = 7, limit: int = 7) -> list[str]:
    cutoff = (datetime.now() - timedelta(days=days)).isoformat(timespec="seconds")
    rows = conn.execute(
        """
        SELECT c.canonical_name
        FROM drink_logs l
        JOIN drinks_catalog c ON c.id = l.drink_id
        WHERE l.logged_at >= ?
        ORDER BY l.logged_at DESC
        LIMIT ?
        """,
        (cutoff, limit),
    ).fetchall()
    return [r["canonical_name"] for r in rows]


def _parse_args(argv: list[str]) -> dict:
    parsed: dict = {"mood": None, "style": None}
    i = 0
    while i + 1 < len(argv):
        flag, value = argv[i], argv[i + 1]
        if flag == "--mood":
            parsed["mood"] = value
        elif flag == "--style":
            parsed["style"] = value
        i += 2
    return parsed


_RECEIPT_TEMPLATE = """\
       *  BOTTLECAP BAR  *
  ──────────────────────────
   {DRINK_NAME}
  ──────────────────────────
   {INGREDIENT_1} ............ {AMOUNT_1}
   {INGREDIENT_2} ............ {AMOUNT_2}
   {INGREDIENT_3} ............ {AMOUNT_3}
  ──────────────────────────
   "{MOOD_LINE}"
  ──────────────────────────
   re-roll: /bartender"""


def main(argv: list[str]) -> int:
    parsed = _parse_args(argv)
    ctx = context.gather()
    weekday = ctx.now.strftime("%A")
    time_str = ctx.now.strftime("%H:%M")
    branch = ctx.git_branch if ctx.git_branch and ctx.git_branch != "HEAD" else "-"
    project = ctx.project_name or "-"

    with db.connect() as conn:
        recent = _recent_logs(conn)
        cats = [r["category"] for r in conn.execute(
            "SELECT DISTINCT category FROM drinks_catalog ORDER BY category"
        ).fetchall()]

    lines = [BARTENDER_SENTINEL]
    lines.append(f"  time: {time_str}")
    lines.append(f"  weekday: {weekday}")
    lines.append(f"  project: {project}")
    lines.append(f"  branch: {branch}")
    if parsed["mood"]:
        lines.append(f"  mood: {parsed['mood']}")
    if parsed["style"]:
        lines.append(f"  style: {parsed['style']}")
    lines.append("  recent: [" + ", ".join(recent) + "]")
    lines.append("  available_categories: [" + ", ".join(cats) + "]")
    lines.append("  ask: |")
    lines.append("    Pick ONE drink that fits this moment — catalog entry or")
    lines.append("    small twist on a classic. Render the receipt template")
    lines.append("    below, filling every placeholder with concrete content.")
    lines.append("    Reply with ONLY the rendered receipt — no preamble.")
    lines.append("")
    lines.append(RECEIPT_SENTINEL)
    for line in _RECEIPT_TEMPLATE.split("\n"):
        lines.append("  " + line)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
