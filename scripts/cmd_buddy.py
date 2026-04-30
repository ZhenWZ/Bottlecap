#!/usr/bin/env python3
"""/sip-buddy on|off|toggle|status — control whether the buddy renders in the statusline."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import db  # noqa: E402

VALID = {"on", "off", "toggle", "status", ""}


def _state_label(value: str | None) -> str:
    return "on" if value == "1" else "off"


def main(argv: list[str]) -> int:
    sub = (argv[0].strip().lower() if argv else "status")
    if sub == "":
        sub = "status"
    if sub not in VALID:
        print(f"用法: /sip-buddy on|off|toggle|status", file=sys.stderr)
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
    if sub == "status":
        print(f"buddy: {label}")
    elif new == cur:
        print(f"buddy 已经是 {label}（无变化）")
    else:
        suffix = " — 按任意键 statusline 会刷新" if new == "1" else ""
        print(f"buddy → {label}{suffix}")

    if latest:
        when = latest["logged_at"]
        if "T" in when and len(when) >= 16:
            when = when[5:16].replace("T", " ")
        print(f"  最近一杯: {latest['canonical_name']} · {latest['rarity']} · {when} · {latest['project_name'] or '-'}")
    else:
        print("  还没有打卡记录 — 试试 /bottlecap:sip 拿铁")

    if sub != "status" and new == "1":
        # First-run nudge if statusline is not wired up.
        from core.config import PLUGIN_ROOT  # noqa: WPS433
        settings = Path.home() / ".claude" / "settings.json"
        if not _settings_points_at_us(settings, PLUGIN_ROOT):
            print("  提示: 还没接 statusline，运行 /sip-buddy-setup 一次性配置。")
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
