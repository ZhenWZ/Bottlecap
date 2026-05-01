#!/usr/bin/env python3
"""/sip-year — GitHub-style heatmap + one rotating highlight line.

Layout (matches GitHub's contribution graph: month labels along the top,
only Mon/Wed/Fri labeled on the left, contiguous week columns):

  YYYY · N sip(s) · D days

       Jan    Feb    Mar  ...  Dec
  Mon  ████░▓▓·░·······································
       ·······················                ·······
  Wed  ················                       ·······
       ·······················                ·······
  Fri  ················                       ·······
       ·······················                ·······
       ·······················                ·······
  legend: · 0 ░ 1 ▒ 2-3 ▓ 4-6 █ 7+

  > <one Spotify-Wrapped-style highlight line, picked at random>

Re-run /sip-year and the highlight rotates.
"""
from __future__ import annotations

import calendar
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import db, recall  # noqa: E402
from core.config import YEAR_HIGHLIGHTS  # noqa: E402
from core.i18n import current_lang, t  # noqa: E402
from core.render import _strip_ansi_len as _visible_width  # noqa: E402

# Heatmap glyphs by daily count. Single char each → 1 col per day cell.
_HEAT_GLYPHS = ("·", "░", "▒", "▓", "█")


def _glyph_for(count: int) -> str:
    if count <= 0:
        return _HEAT_GLYPHS[0]
    if count == 1:
        return _HEAT_GLYPHS[1]
    if count <= 3:
        return _HEAT_GLYPHS[2]
    if count <= 6:
        return _HEAT_GLYPHS[3]
    return _HEAT_GLYPHS[4]


_WEEKDAY_LABELS_EN = ("Mon", "", "Wed", "", "Fri", "", "")
_WEEKDAY_LABELS_ZH = ("一", "", "三", "", "五", "", "")

# Month labels stay English in both locales — same convention as rarity
# labels (see CLAUDE.md). Wide CJK chars (`月`) misalign the column-per-week
# grid because each char takes 2 terminal cells, so the heatmap shifts under
# them. Keeping ASCII guarantees one cell per column.
_MONTH_LABELS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
                 "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _month_label_row(year: int, first_monday: date, total_weeks: int, label_w: int) -> str:
    """Build the top header row that places each month abbreviation at the
    column where that month's first day's containing-week starts.

    GitHub's contribution graph anchors `Feb` to the first column where Feb
    begins (the week containing Feb 1). We do the same. If the resulting
    label would collide with the previous label (e.g. months whose first-of
    is in adjacent weeks), the later one wins because we overwrite — that's
    fine for a 53-col grid since adjacent first-of-months are 4-5 weeks apart.
    """
    line = [" "] * total_weeks
    for month in range(1, 13):
        first = date(year, month, 1)
        # Find the column of the week containing this date.
        col = (first - first_monday).days // 7
        if col < 0 or col >= total_weeks:
            continue
        label = _MONTH_LABELS[month - 1]
        for i, ch in enumerate(label):
            if col + i < total_weeks:
                line[col + i] = ch
    # Two-space indent + weekday label slot + 2-space gutter to match the
    # heatmap rows below. Same prefix as rendered weekday rows.
    return "  " + " " * label_w + "  " + "".join(line).rstrip()


def _render_heatmap(report: recall.YearReport, lang: str) -> str:
    """Return a 7-row heatmap. Columns are weeks, ordered Jan→Dec. Rows are
    weekdays Monday-first to match /sip-month."""
    year = report.year
    jan1 = date(year, 1, 1)
    days_in_year = 366 if recall.calendar_isleap(year) else 365
    last_day = date(year, 12, 31)

    # Column index = ISO-week-aligned offset since Jan 1's Monday.
    first_monday = jan1 - timedelta(days=jan1.weekday())
    last_sunday = last_day + timedelta(days=(6 - last_day.weekday()))
    total_weeks = ((last_sunday - first_monday).days // 7) + 1

    # 7×N grid, default to space (out-of-year cells stay blank).
    grid: list[list[str]] = [[" "] * total_weeks for _ in range(7)]
    for d, count in report.by_day.items():
        if d.year != year:
            continue
        col = (d - first_monday).days // 7
        row = d.weekday()  # Mon = 0
        grid[row][col] = _glyph_for(count)
    # Fill in zero days inside the year that have no log → ·
    cur = jan1
    while cur <= last_day:
        col = (cur - first_monday).days // 7
        row = cur.weekday()
        if grid[row][col] == " ":
            grid[row][col] = _HEAT_GLYPHS[0]
        cur += timedelta(days=1)

    labels = _WEEKDAY_LABELS_ZH if lang == "zh" else _WEEKDAY_LABELS_EN
    # Pad by terminal-cell width: ZH `一` is one Python char but two cells, so
    # `str.ljust` on character count would visibly under-pad and shift the
    # heatmap rows under it.
    label_w = max(_visible_width(l) for l in labels)
    def _pad(label: str) -> str:
        return label + " " * (label_w - _visible_width(label))
    out: list[str] = []
    # Top: month abbreviations anchored to the column where each month begins.
    out.append(_month_label_row(year, first_monday, total_weeks, label_w))
    # Body: 7 contiguous rows of single-char glyphs, one column per ISO week.
    # Only Mon / Wed / Fri get a label — the other rows stay blank, matching
    # GitHub's contribution graph. The 5-week visual chunking the previous
    # version inserted is gone; the month-label row gives the eye anchors.
    for r, label in enumerate(labels):
        out.append(f"  {_pad(label)}  " + "".join(grid[r]))
    return "\n".join(out)


def _legend_line(lang: str) -> str:
    legend = t("year.legend")
    if legend == "year.legend":  # fall through to a built-in if i18n not set
        legend = "legend"
    return f"  {legend}: · 0  ░ 1  ▒ 2-3  ▓ 4-6  █ 7+"


def _matches_condition(when: str, report: recall.YearReport) -> bool:
    if when == "any":
        return True
    if when == "has_soulmate":
        return report.soulmate is not None
    if when == "has_streak":
        return report.longest_streak >= 3
    if when == "has_clean_run":
        return report.cleansed_days >= 30
    if when == "has_top_category":
        return bool(report.top_drinks) and (
            max(report.by_category.values(), default=0) >= 5 if report.by_category else False
        )
    return False


def _format_highlight(template: str, report: recall.YearReport) -> str:
    days_with = len(report.by_day)
    soulmate_drink, soulmate_project, soulmate_count = report.soulmate or ("", "", 0)
    top_category = max(report.by_category.items(), key=lambda kv: kv[1])[0] if report.by_category else ""
    top_category_count = report.by_category.get(top_category, 0)
    first = report.first_drink
    latest = report.latest_drink
    return template.format(
        year=report.year,
        total_drinks=report.total,
        total_days=days_with,
        soulmate_drink=soulmate_drink,
        soulmate_project=soulmate_project,
        soulmate_count=soulmate_count,
        top_category=top_category,
        top_category_count=top_category_count,
        streak_days=report.longest_streak,
        cleansed_days=report.cleansed_days,
        first_drink=first.drink_canonical if first else "",
        first_date=first.logged_at[:10] if first else "",
        latest_drink=latest.drink_canonical if latest else "",
        latest_date=latest.logged_at[:10] if latest else "",
    )


def _pick_highlight(report: recall.YearReport, lang: str, *, seed: int | None = None) -> str:
    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        return ""
    try:
        text = YEAR_HIGHLIGHTS.read_text(encoding="utf-8")
        entries = yaml.safe_load(text) or []
    except (OSError, yaml.YAMLError):
        return ""
    matches = [e for e in entries if _matches_condition(e.get("when", "any"), report)]
    if not matches:
        return ""
    rng = random.Random(seed) if seed is not None else random.Random()
    pick = rng.choice(matches)
    template = pick.get("text_zh" if lang == "zh" else "text_en", "")
    if not template:
        return ""
    return _format_highlight(template, report)


def _parse_args(argv: list[str]) -> tuple[int, int | None]:
    """Returns (year, highlight_index_or_None). Empty argv → current year."""
    year = datetime.now().year
    seed: int | None = None
    for a in argv:
        if a.startswith("--highlight="):
            try:
                seed = int(a.split("=", 1)[1])
            except ValueError:
                pass
        elif a.isdigit() and len(a) == 4:
            year = int(a)
    return year, seed


def main(argv: list[str]) -> int:
    if argv and argv[0] in ("-h", "--help"):
        print(t("year.usage"))
        return 0
    year, seed = _parse_args(argv)
    with db.connect() as conn:
        report = recall.build_year_report(conn, year)

    if report.total == 0:
        print(t("year.empty", year=year))
        return 0

    lang = current_lang()
    print(t("year.header",
            year=year, count=report.total, days=len(report.by_day)))
    print()
    print(_render_heatmap(report, lang))
    print()
    print(_legend_line(lang))
    highlight = _pick_highlight(report, lang, seed=seed)
    if highlight:
        print()
        print(f"  > {highlight}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
