#!/usr/bin/env python3
"""/sip-today — sticker-book view: stamped icons + captions, one per sip."""
from __future__ import annotations

import random
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import catalog, db, recall, render  # noqa: E402
from core.config import STICKERS_DIR  # noqa: E402
from core.i18n import current_lang, t  # noqa: E402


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

# Caption keys; each key picks a 1-line phrase keyed by (rarity, hour-bucket).
# We pick deterministically by hash(log_id) % len(candidates) so the captions
# vary across the page but stay stable on re-renders.
_CAPTION_TABLE = {
    # rarity_bucket → list of i18n keys to pick from
    ("common", "morning"):  ["today.cap.morning_1", "today.cap.morning_2"],
    ("common", "afternoon"): ["today.cap.afternoon_1", "today.cap.afternoon_2"],
    ("common", "evening"):  ["today.cap.evening_1", "today.cap.evening_2"],
    ("silver", "evening"):  ["today.cap.silver_1", "today.cap.silver_2"],
    ("silver", "late"):     ["today.cap.silver_late_1", "today.cap.silver_late_2"],
    ("gold", "witching"):   ["today.cap.gold_1", "today.cap.gold_2"],
}
_DEFAULT_CAPTIONS = ["today.cap.default_1", "today.cap.default_2"]

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _hour_bucket(hour: int) -> str:
    if 3 <= hour < 5:
        return "witching"
    if 22 <= hour or hour < 3:
        return "late"
    if 18 <= hour < 22:
        return "evening"
    if 12 <= hour < 18:
        return "afternoon"
    return "morning"


def _pick_caption(rarity: str, hour: int, log_id: int) -> str:
    candidates = _CAPTION_TABLE.get((rarity, _hour_bucket(hour))) or _DEFAULT_CAPTIONS
    key = candidates[abs(hash(log_id)) % len(candidates)]
    return t(key)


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


def _char_width(ch: str) -> int:
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    cp = ord(ch)
    if 0x2600 <= cp <= 0x27BF or 0x1F300 <= cp <= 0x1FAFF:
        return 2
    return 1


def _visible_width(s: str) -> int:
    return sum(_char_width(c) for c in ANSI_RE.sub("", s))


def _render_entry(log: recall.LogEntry, lang: str) -> str:
    drink_label = catalog.display_name(
        catalog.Drink(
            id=0,
            canonical_name=log.drink_canonical,
            category=log.drink_category,
            aliases=[],
            display_en=catalog._seed_display_en().get(log.drink_canonical),
        ),
        lang,
    )
    sticker = _select_sticker(log.drink_canonical, log.rarity, log.drink_category)
    icon = render.render_icon(sticker, size=8)
    style = render.STAMP_STYLE_NAMES[abs(hash(log.id)) % len(render.STAMP_STYLE_NAMES)]
    stamp = render.render_stamp(icon, style)

    when = datetime.fromisoformat(log.logged_at)
    project = log.project_name or "—"
    if log.git_branch and log.git_branch != "HEAD":
        project = f"{project}@{log.git_branch}"
    glyph = CATEGORY_GLYPH.get(log.drink_category, "🍶")
    caption = _pick_caption(log.rarity, when.hour, log.id)

    meta_lines = [
        when.strftime("%H:%M"),
        f"{glyph} {drink_label} · {log.rarity.upper()}",
        project,
        caption,
    ]
    # Compose: stamp on the left (5 rows), meta on the right.
    out: list[str] = []
    stamp_width = max(_visible_width(s) for s in stamp)
    pad_target = stamp_width + 2  # 2-col gap between stamp and caption
    for i in range(max(len(stamp), len(meta_lines))):
        s = stamp[i] if i < len(stamp) else ""
        m = meta_lines[i] if i < len(meta_lines) else ""
        spacer = " " * max(0, pad_target - _visible_width(s))
        out.append(f"{s}{spacer}{m}")
    return "\n".join(out)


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

    lang = current_lang()
    print(t("today.header", date=today.isoformat(), count=len(logs)))
    print()
    for log in logs:
        print(_render_entry(log, lang))
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
