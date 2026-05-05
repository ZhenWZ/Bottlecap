#!/usr/bin/env python3
"""/sip-buddy on|off|toggle|status — control whether the buddy renders in the statusline."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import db  # noqa: E402
from core.formatters import format_logged_time  # noqa: E402
from core.i18n import current_lang, t  # noqa: E402

VALID = {"on", "off", "toggle", "status", ""}

# `/sip-buddy` shows an example drink in the empty-state hint. Picking the one
# that exists in seed data and reads naturally in each language; resolving via
# display_name keeps a single source of truth.
_EXAMPLE_DRINK = {"en": "latte", "zh": "拿铁"}


def _state_label(value: str | None) -> str:
    return "on" if value == "1" else "off"


def main(argv: list[str]) -> int:
    sub = (argv[0].strip().lower() if argv else "status")
    if sub == "":
        sub = "status"
    if sub not in VALID:
        print(t("buddy.usage"), file=sys.stderr)
        return 2

    with db.connect() as conn:
        cur = db.get_meta(conn, "buddy_enabled", "0")
        if sub == "on":
            new = "1"
        elif sub == "off":
            new = "0"
        elif sub == "toggle":
            new = "0" if cur == "1" else "1"
        else:
            new = cur

        if sub != "status" and new != cur:
            db.set_meta(conn, "buddy_enabled", new)

        latest = conn.execute(
            """
            SELECT l.logged_at, l.project_name, l.rarity, c.canonical_name
            FROM drink_logs l
            JOIN drinks_catalog c ON c.id = l.drink_id
            ORDER BY l.logged_at DESC
            LIMIT 1
            """
        ).fetchone()

    label = _state_label(new)
    lang = current_lang()
    if sub == "status":
        print(t("buddy.status_line", state=label))
    elif new == cur:
        print(t("buddy.no_change", state=label))
    else:
        suffix = t("buddy.refresh_hint") if new == "1" else ""
        print(t("buddy.changed", state=label, suffix=suffix))

    if latest:
        when = format_logged_time(latest["logged_at"], detail="medium")
        from core import catalog  # noqa: WPS433
        # Reconstruct just enough of a Drink to localize the name.
        drink_label = catalog.display_name(
            catalog.Drink(
                id=0,
                canonical_name=latest["canonical_name"],
                category="",
                aliases=[],
                display_en=catalog._seed_display_en().get(latest["canonical_name"]),
            ),
            lang,
        )
        print(t(
            "buddy.latest",
            name=drink_label,
            rarity=latest["rarity"],
            when=when,
            project=latest["project_name"] or "-",
        ))
    else:
        print(t("buddy.no_logs", example=_EXAMPLE_DRINK[lang]))

    if sub != "status" and new == "1":
        # First-run nudge if statusline is not wired up.
        from core.config import PLUGIN_ROOT  # noqa: WPS433
        settings = Path.home() / ".claude" / "settings.json"
        if not _settings_points_at_us(settings, PLUGIN_ROOT):
            print(t("buddy.statusline_hint"))
    return 0


def _settings_points_at_us(settings: Path, plugin_root: Path) -> bool:
    if not settings.exists():
        return False
    try:
        import json
        data = json.loads(settings.read_text(encoding="utf-8"))
    except Exception:
        return False
    sl = (data or {}).get("statusLine")
    if not isinstance(sl, dict):
        return False
    cmd = sl.get("command", "")
    return str(plugin_root / "scripts" / "statusline.py") in cmd


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
