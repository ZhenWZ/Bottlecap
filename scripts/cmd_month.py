#!/usr/bin/env python3
"""/sip-month entry point — Phase 1 ships statistical roll-up only.

Phase 2 will pipe `recall.MonthReport` into an LLM narrative; the dataclass
shape there is the contract.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import db, recall  # noqa: E402
from core.i18n import t  # noqa: E402


def main(argv: list[str]) -> int:
    arg = argv[0].strip() if argv else ""
    if arg in ("-h", "--help"):
        print(t("month.usage"))
        return 0
    try:
        year, month = recall.resolve_month(arg or None)
    except ValueError as exc:
        print(t("month.bad_arg", err=str(exc)), file=sys.stderr)
        return 2

    with db.connect() as conn:
        report = recall.build_month_report(conn, year, month)

    if report.total == 0:
        print(t("month.empty", year=year, month=month))
        return 0

    print(t("month.header", year=year, month=month, count=report.total))

    # Top drinks
    if report.top_drinks:
        print(t("month.top_drinks_label"))
        for name, count in report.top_drinks:
            print(f"    {name:<12} {count}")

    # By category
    if report.by_category:
        print(t("month.by_category_label"))
        for cat, count in sorted(report.by_category.items(), key=lambda x: -x[1]):
            print(f"    {cat:<10} {count}")

    # By rarity
    if report.by_rarity:
        rarity_summary = " · ".join(
            f"{r.upper()}={n}" for r, n in sorted(report.by_rarity.items(), key=lambda x: -x[1])
        )
        print(t("month.by_rarity_label", summary=rarity_summary))

    # Soulmate
    if report.soulmate:
        drink, project, count = report.soulmate
        print(t("month.soulmate", drink=drink, project=project, count=count))

    # Latest with git
    if report.latest_drink:
        l = report.latest_drink
        when = datetime.fromisoformat(l.logged_at).strftime("%m-%d %H:%M")
        branch = f"@{l.git_branch}" if l.git_branch and l.git_branch != "HEAD" else ""
        project = f"{l.project_name or '—'}{branch}"
        print(t("month.latest", when=when, drink=l.drink_canonical,
                rarity=l.rarity.upper(), project=project))

    if report.cleansed_days:
        print(t("month.cleansed", days=report.cleansed_days))

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
