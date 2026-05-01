#!/usr/bin/env python3
"""/sip-today entry point — show today's drinks in a compact list."""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import db, recall  # noqa: E402
from core.i18n import t  # noqa: E402


CATEGORY_GLYPH = {
    "coffee": "☕",
    "tea": "🍵",
    "milktea": "🧋",
    "soda": "🥤",
    "beer": "🍺",
    "spirit": "🥃",
    "cocktail": "🍸",
    "wine": "🍷",
    "other": "🍶",
}


def main(argv: list[str]) -> int:
    if argv and argv[0] in ("-h", "--help"):
        print(t("today.usage"))
        return 0

    today = datetime.now().date()
    with db.connect() as conn:
        logs = recall.today_logs(conn, today=today)

    if not logs:
        print(t("today.empty", date=today.isoformat()))
        return 0

    print(t("today.header", date=today.isoformat(), count=len(logs)))
    for log in logs:
        when = datetime.fromisoformat(log.logged_at).strftime("%H:%M")
        glyph = CATEGORY_GLYPH.get(log.drink_category, "🍶")
        project = log.project_name or "—"
        if log.git_branch and log.git_branch != "HEAD":
            project = f"{project}@{log.git_branch}"
        print(
            f"  {when}  {glyph} {log.drink_canonical:<8}  "
            f"{log.rarity.upper():<8}  {project}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
