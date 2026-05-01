"""Aggregation queries for /sip-today and /sip-month.

Phase 1 ships statistics only — Phase 2 will feed the same dataclasses to
an LLM prompt for narrative generation, so the shapes here are the contract
the prompt template (cmd_month.py) will rely on. Keep them stable.
"""
from __future__ import annotations

import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional


@dataclass
class LogEntry:
    id: int
    drink_canonical: str
    drink_category: str
    rarity: str
    logged_at: str  # ISO8601
    project_name: Optional[str]
    git_branch: Optional[str]
    note: Optional[str]


@dataclass
class MonthReport:
    year: int
    month: int
    total: int
    by_category: dict[str, int] = field(default_factory=dict)
    by_rarity: dict[str, int] = field(default_factory=dict)
    soulmate: Optional[tuple[str, str, int]] = None  # (drink, project, count)
    latest_drink: Optional[LogEntry] = None
    cleansed_days: int = 0  # days in month with zero logs ("清醒日")
    top_drinks: list[tuple[str, int]] = field(default_factory=list)


def _row_to_log(row: sqlite3.Row) -> LogEntry:
    return LogEntry(
        id=row["id"],
        drink_canonical=row["canonical_name"],
        drink_category=row["category"],
        rarity=row["rarity"],
        logged_at=row["logged_at"],
        project_name=row["project_name"],
        git_branch=row["git_branch"],
        note=row["note"],
    )


def today_logs(conn: sqlite3.Connection, *, today: Optional[date] = None) -> list[LogEntry]:
    """Return today's logs in chronological order. `today` arg is for testing."""
    today = today or datetime.now().date()
    start = datetime.combine(today, datetime.min.time()).isoformat(timespec="seconds")
    end = datetime.combine(today + timedelta(days=1), datetime.min.time()).isoformat(timespec="seconds")
    rows = conn.execute(
        """
        SELECT l.id, l.logged_at, l.rarity, l.project_name, l.git_branch, l.note,
               c.canonical_name, c.category
        FROM drink_logs l
        JOIN drinks_catalog c ON c.id = l.drink_id
        WHERE l.logged_at >= ? AND l.logged_at < ?
        ORDER BY l.logged_at ASC
        """,
        (start, end),
    ).fetchall()
    return [_row_to_log(r) for r in rows]


def _month_bounds(year: int, month: int) -> tuple[str, str]:
    start = datetime(year, month, 1)
    if month == 12:
        end = datetime(year + 1, 1, 1)
    else:
        end = datetime(year, month + 1, 1)
    return start.isoformat(timespec="seconds"), end.isoformat(timespec="seconds")


def _previous_month(today: date) -> tuple[int, int]:
    """SPEC §4: `/sip-month` with no arg defaults to the previous month."""
    if today.month == 1:
        return today.year - 1, 12
    return today.year, today.month - 1


def resolve_month(arg: Optional[str], *, today: Optional[date] = None) -> tuple[int, int]:
    """Parse `YYYY-MM` or default to the previous month."""
    today = today or datetime.now().date()
    if not arg:
        return _previous_month(today)
    parts = arg.strip().split("-")
    if len(parts) != 2:
        raise ValueError(f"expected YYYY-MM, got {arg!r}")
    year = int(parts[0])
    month = int(parts[1])
    if not 1 <= month <= 12:
        raise ValueError(f"month out of range: {month}")
    return year, month


@dataclass
class YearReport:
    """A whole-year snapshot used by /sip-year. Fields are intentionally
    aligned with MonthReport for consistency; the heatmap helper below
    consumes `by_day` directly."""
    year: int
    total: int
    by_day: dict[date, int] = field(default_factory=dict)             # day → count
    primary_category_per_day: dict[date, str] = field(default_factory=dict)
    by_category: dict[str, int] = field(default_factory=dict)
    by_rarity: dict[str, int] = field(default_factory=dict)
    top_drinks: list[tuple[str, int]] = field(default_factory=list)
    soulmate: Optional[tuple[str, str, int]] = None
    first_drink: Optional[LogEntry] = None
    latest_drink: Optional[LogEntry] = None
    cleansed_days: int = 0
    longest_streak: int = 0


def build_year_report(conn: sqlite3.Connection, year: int) -> YearReport:
    start = datetime(year, 1, 1).isoformat(timespec="seconds")
    end = datetime(year + 1, 1, 1).isoformat(timespec="seconds")
    rows = conn.execute(
        """
        SELECT l.id, l.logged_at, l.rarity, l.project_name, l.git_branch, l.note,
               c.canonical_name, c.category
        FROM drink_logs l
        JOIN drinks_catalog c ON c.id = l.drink_id
        WHERE l.logged_at >= ? AND l.logged_at < ?
        ORDER BY l.logged_at ASC
        """,
        (start, end),
    ).fetchall()
    days_in_year = 366 if calendar_isleap(year) else 365
    if not rows:
        return YearReport(year=year, total=0, cleansed_days=days_in_year)

    logs = [_row_to_log(r) for r in rows]
    by_day: Counter[date] = Counter()
    cat_per_day: dict[date, Counter[str]] = {}
    for l in logs:
        d = datetime.fromisoformat(l.logged_at).date()
        by_day[d] += 1
        cat_per_day.setdefault(d, Counter())[l.drink_category] += 1
    primary_per_day = {d: c.most_common(1)[0][0] for d, c in cat_per_day.items()}

    by_category = Counter(l.drink_category for l in logs)
    by_rarity = Counter(l.rarity for l in logs)
    top_drinks = Counter(l.drink_canonical for l in logs).most_common(5)

    pair_counter: Counter[tuple[str, str]] = Counter()
    for l in logs:
        if l.project_name:
            pair_counter[(l.drink_canonical, l.project_name)] += 1
    soulmate = None
    if pair_counter:
        (drink, project), count = pair_counter.most_common(1)[0]
        soulmate = (drink, project, count)

    cleansed = days_in_year - len(by_day)

    # Longest streak of consecutive days with at least one log.
    longest = current = 0
    prev: Optional[date] = None
    for d in sorted(by_day.keys()):
        if prev is not None and (d - prev).days == 1:
            current += 1
        else:
            current = 1
        longest = max(longest, current)
        prev = d

    return YearReport(
        year=year,
        total=len(logs),
        by_day=dict(by_day),
        primary_category_per_day=primary_per_day,
        by_category=dict(by_category),
        by_rarity=dict(by_rarity),
        top_drinks=top_drinks,
        soulmate=soulmate,
        first_drink=logs[0],
        latest_drink=logs[-1],
        cleansed_days=cleansed,
        longest_streak=longest,
    )


def calendar_isleap(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


@dataclass
class DayPick:
    """Per-day "primary" drink for the calendar grid in /sip-month. The pick
    is the drink with the most logs that day; ties are broken by latest
    timestamp."""
    drink_canonical: str
    drink_category: str
    rarity: str
    count: int


def day_pick(conn: sqlite3.Connection, year: int, month: int) -> dict[date, DayPick]:
    """Return one DayPick per logged day in the given month.

    Strategy: pull every log in the month, group by date, then pick the
    most-common drink per day with timestamp as tiebreaker. Doing the work
    in Python keeps the SQL trivial and avoids window-function flavor drift
    across SQLite versions."""
    start, end = _month_bounds(year, month)
    rows = conn.execute(
        """
        SELECT l.logged_at, l.rarity, c.canonical_name, c.category
        FROM drink_logs l
        JOIN drinks_catalog c ON c.id = l.drink_id
        WHERE l.logged_at >= ? AND l.logged_at < ?
        ORDER BY l.logged_at ASC
        """,
        (start, end),
    ).fetchall()
    by_day: dict[date, list[sqlite3.Row]] = {}
    for r in rows:
        d = datetime.fromisoformat(r["logged_at"]).date()
        by_day.setdefault(d, []).append(r)
    out: dict[date, DayPick] = {}
    for d, day_rows in by_day.items():
        counter: Counter[str] = Counter()
        last_seen: dict[str, sqlite3.Row] = {}
        for r in day_rows:
            counter[r["canonical_name"]] += 1
            last_seen[r["canonical_name"]] = r  # later iterations win — rows are ASC
        # Sort by (count, last-seen-time) descending. Counter.most_common
        # tiebreaks by insertion order, which isn't what we want.
        ranked = sorted(
            counter.items(),
            key=lambda kv: (kv[1], last_seen[kv[0]]["logged_at"]),
            reverse=True,
        )
        winner_name, winner_count = ranked[0]
        winner_row = last_seen[winner_name]
        out[d] = DayPick(
            drink_canonical=winner_name,
            drink_category=winner_row["category"],
            rarity=winner_row["rarity"],
            count=winner_count,
        )
    return out


def build_month_report(conn: sqlite3.Connection, year: int, month: int) -> MonthReport:
    """Phase 1: numerical stats only. Phase 2 feeds the same dataclass to an
    LLM prompt for narrative slides, so adding fields here is forward-
    compatible — never remove ones the prompt template depends on."""
    start, end = _month_bounds(year, month)
    rows = conn.execute(
        """
        SELECT l.id, l.logged_at, l.rarity, l.project_name, l.git_branch, l.note,
               c.canonical_name, c.category
        FROM drink_logs l
        JOIN drinks_catalog c ON c.id = l.drink_id
        WHERE l.logged_at >= ? AND l.logged_at < ?
        ORDER BY l.logged_at ASC
        """,
        (start, end),
    ).fetchall()

    logs = [_row_to_log(r) for r in rows]
    if not logs:
        # Even an empty month gets a report so /sip-month always renders.
        if month == 12:
            days_in_month = 31
        else:
            days_in_month = (datetime(year, month + 1, 1) - datetime(year, month, 1)).days
        return MonthReport(year=year, month=month, total=0, cleansed_days=days_in_month)

    by_category = Counter(l.drink_category for l in logs)
    by_rarity = Counter(l.rarity for l in logs)
    top_drinks = Counter(l.drink_canonical for l in logs).most_common(5)

    # Soulmate: drink × project pair with the highest count.
    pair_counter: Counter[tuple[str, str]] = Counter()
    for l in logs:
        if l.project_name:
            pair_counter[(l.drink_canonical, l.project_name)] += 1
    soulmate = None
    if pair_counter:
        (drink, project), count = pair_counter.most_common(1)[0]
        soulmate = (drink, project, count)

    # Latest = newest entry (rows are ordered ASC, so it's the last one).
    latest = logs[-1]

    # Cleansed days = days in the month with zero logs.
    if month == 12:
        days_in_month = 31
    else:
        days_in_month = (datetime(year, month + 1, 1) - datetime(year, month, 1)).days
    days_with_logs = {datetime.fromisoformat(l.logged_at).date() for l in logs}
    cleansed = days_in_month - len(days_with_logs)

    return MonthReport(
        year=year,
        month=month,
        total=len(logs),
        by_category=dict(by_category),
        by_rarity=dict(by_rarity),
        soulmate=soulmate,
        latest_drink=latest,
        cleansed_days=cleansed,
        top_drinks=top_drinks,
    )
