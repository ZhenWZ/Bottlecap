#!/usr/bin/env python3
"""/sip-month — calendar-grid view of a month's sips.

Default view: 7-col × N-row grid where each cell is a 4×4 mini-icon for the
day's primary drink (most-logged drink that day; ties → latest timestamp).
Empty days render as a faint dot. Pass `--stats` to fall back to the Phase 1
text rollup (kept for power users and as the contract Phase 2 narrative
generation will consume — `recall.build_month_report` is unchanged).
"""
from __future__ import annotations

import calendar
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import db, recall, render  # noqa: E402
from core.config import STICKERS_DIR  # noqa: E402
from core.i18n import t  # noqa: E402


_CELL_PIXEL_SIZE = 8   # → 8 cols art × 4 char rows. Matches the buddy
                       # icon size; a 4×4 thumbnail averaged each output
                       # pixel over an 8×8 source block, which dissolved the
                       # silhouette. 8×8 averages 4×4 source blocks instead
                       # so the drink stays recognizable in the calendar.
_CELL_GAP = 2          # spaces between cells
_CELL_HEIGHT = 5       # date row + 4 art rows (8 px ÷ 2 half-block rows)
_CELL_ART_ROWS = _CELL_HEIGHT - 1
_DOT_GLYPH = "·"


def _select_sticker(canonical: str, rarity: str, category: str) -> Path:
    for c in (
        STICKERS_DIR / rarity / f"{canonical}.png",
        STICKERS_DIR / "common" / f"{canonical}.png",
        STICKERS_DIR / "common" / f"{category}.png",
        STICKERS_DIR / "common" / "latte.png",
    ):
        if c.exists():
            return c
    return STICKERS_DIR / "common" / "latte.png"


def _render_cell(day_num: int | None, pick: recall.DayPick | None) -> list[str]:
    """Return a `_CELL_HEIGHT`-line cell of width _CELL_PIXEL_SIZE.
    day_num=None means the day belongs to a neighboring month → blank cell."""
    width = _CELL_PIXEL_SIZE
    if day_num is None:
        return [" " * width] * _CELL_HEIGHT
    date_label = f"{day_num:>2d}".ljust(width)
    if pick is None:
        # Empty day — faint dot centered in the art block.
        body = [" " * width] * _CELL_ART_ROWS
        body[_CELL_ART_ROWS // 2] = _DOT_GLYPH.center(width)
        return [date_label, *body]
    sticker = _select_sticker(pick.drink_canonical, pick.rarity, pick.drink_category)
    icon = render.render_icon(sticker, size=_CELL_PIXEL_SIZE)
    # render_icon returns half-block lines; for size=8 we expect up to 4
    # rows but it may trim leading-blank rows of the sprite, so pad to fixed.
    while len(icon) < _CELL_ART_ROWS:
        icon.append(" " * width)
    return [date_label, *icon[:_CELL_ART_ROWS]]


def _render_calendar_grid(year: int, month: int, picks: dict[date, recall.DayPick]) -> str:
    cal = calendar.Calendar(firstweekday=0)  # Monday-first
    weeks = cal.monthdatescalendar(year, month)
    out: list[str] = []
    # Header row of weekday labels.
    weekday_labels = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
    header_cells = [label.ljust(_CELL_PIXEL_SIZE) for label in weekday_labels]
    out.append((" " * _CELL_GAP).join(header_cells))
    for week in weeks:
        cell_rows = [
            _render_cell(
                d.day if d.month == month else None,
                picks.get(d) if d.month == month else None,
            )
            for d in week
        ]
        # Flip rows-major: print row 0 of every cell, then row 1, then row 2.
        for r in range(_CELL_HEIGHT):
            row_text = (" " * _CELL_GAP).join(cell[r] for cell in cell_rows)
            out.append(row_text)
        out.append("")  # blank row between weeks
    return "\n".join(out).rstrip()


def _print_stats(report: recall.MonthReport) -> None:
    """The legacy Phase 1 stat dump, behind --stats. Mirrors the original
    cmd_month layout so power users still have the data view."""
    print(t("month.header", year=report.year, month=report.month, count=report.total))
    if report.top_drinks:
        print(t("month.top_drinks_label"))
        for name, count in report.top_drinks:
            print(f"    {name:<12} {count}")
    if report.by_category:
        print(t("month.by_category_label"))
        for cat, count in sorted(report.by_category.items(), key=lambda x: -x[1]):
            print(f"    {cat:<10} {count}")
    if report.by_rarity:
        rarity_summary = " · ".join(
            f"{r.upper()}={n}" for r, n in sorted(report.by_rarity.items(), key=lambda x: -x[1])
        )
        print(t("month.by_rarity_label", summary=rarity_summary))
    if report.soulmate:
        drink, project, count = report.soulmate
        print(t("month.soulmate", drink=drink, project=project, count=count))
    if report.latest_drink:
        l = report.latest_drink
        when = datetime.fromisoformat(l.logged_at).strftime("%m-%d %H:%M")
        branch = f"@{l.git_branch}" if l.git_branch and l.git_branch != "HEAD" else ""
        project = f"{l.project_name or '—'}{branch}"
        print(t("month.latest", when=when, drink=l.drink_canonical,
                rarity=l.rarity.upper(), project=project))
    if report.cleansed_days:
        print(t("month.cleansed", days=report.cleansed_days))


def main(argv: list[str]) -> int:
    show_stats = False
    pos: list[str] = []
    for a in argv:
        if a in ("-h", "--help"):
            print(t("month.usage"))
            return 0
        if a == "--stats":
            show_stats = True
            continue
        pos.append(a)

    arg = pos[0].strip() if pos else ""
    try:
        year, month = recall.resolve_month(arg or None)
    except ValueError as exc:
        print(t("month.bad_arg", err=str(exc)), file=sys.stderr)
        return 2

    with db.connect() as conn:
        report = recall.build_month_report(conn, year, month)
        picks = recall.day_pick(conn, year, month)

    if show_stats:
        if report.total == 0:
            print(t("month.empty", year=year, month=month))
            return 0
        _print_stats(report)
        return 0

    # Default: calendar grid + a small header line.
    print(t("month.header", year=year, month=month, count=report.total))
    print()
    print(_render_calendar_grid(year, month, picks))
    if report.cleansed_days:
        print()
        print(t("month.cleansed", days=report.cleansed_days))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
