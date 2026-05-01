#!/usr/bin/env python3
"""/sip entry point. See SPEC.md §4 / §8."""
from __future__ import annotations

import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

# Allow `python scripts/cmd_sip.py` to import `core.*` regardless of CWD.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import catalog, context, db, render  # noqa: E402
from core.config import STICKERS_DIR  # noqa: E402
from core.i18n import current_lang, t  # noqa: E402
from core.rarity import Rarity, compute_rarity  # noqa: E402


def _select_sticker(canonical_name: str, rarity: Rarity) -> Optional[Path]:
    """Phase 0: every drink falls back to the latte placeholder. Phase 1 will
    look up `stickers` table by (canonical_name, rarity) with proper artwork."""
    candidate = STICKERS_DIR / rarity.value / f"{canonical_name}.png"
    if candidate.exists():
        return candidate
    fallback = STICKERS_DIR / "common" / "latte.png"
    return fallback if fallback.exists() else None


def _insert_log(
    conn: sqlite3.Connection,
    *,
    drink_id: int,
    raw_input: str,
    when: datetime,
    ctx: context.Context,
    rarity: Rarity,
    note: Optional[str],
) -> int:
    cur = conn.execute(
        """
        INSERT INTO drink_logs(
          drink_id, raw_input, logged_at, project_path, project_name,
          git_branch, weather_summary, location_city, rarity, sticker_id, note
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
        """,
        (
            drink_id,
            raw_input,
            when.isoformat(timespec="seconds"),
            ctx.project_path,
            ctx.project_name,
            ctx.git_branch,
            ctx.weather_summary,
            ctx.location_city,
            rarity.value,
            note,
        ),
    )
    conn.commit()
    return cur.lastrowid


def main(argv: list[str]) -> int:
    if not argv:
        print(t("sip.usage"), file=sys.stderr)
        return 2

    raw_input_str = " ".join(argv).strip()
    # Phase 0: first token is the drink name; remaining tokens become a free-form note.
    drink_name_input = argv[0].strip()
    note = " ".join(argv[1:]).strip() or None

    with db.connect() as conn:
        result = catalog.resolve(conn, drink_name_input)

        if result.status == catalog.ResolveStatus.CONFIRM and result.drink is not None:
            lang = current_lang()
            print(
                t(
                    "sip.confirm",
                    candidate=catalog.display_name(result.drink, lang),
                    score=result.score or 0,
                ),
                file=sys.stderr,
            )
            return 4
        if result.status != catalog.ResolveStatus.HIT or result.drink is None:
            print(
                t("sip.unknown", name=drink_name_input),
                file=sys.stderr,
            )
            return 1

        drink = result.drink
        learned_alias = (
            drink_name_input
            if result.score is not None and result.score < 100
            and catalog._normalize(drink_name_input)
            != catalog._normalize(drink.canonical_name)
            else None
        )
        ctx = context.gather()
        rarity = compute_rarity(drink, ctx)
        sticker_path = _select_sticker(drink.canonical_name, rarity)
        if sticker_path is None:
            print(t("sip.no_sticker"), file=sys.stderr)
            return 3

        log_id = _insert_log(
            conn,
            drink_id=drink.id,
            raw_input=raw_input_str,
            when=ctx.now,
            ctx=ctx,
            rarity=rarity,
            note=note,
        )
        buddy_on = db.get_meta(conn, "buddy_enabled", "0") == "1"

    project_label = ctx.project_name
    if ctx.git_branch and ctx.git_branch != "HEAD":
        project_label = f"{project_label}@{ctx.git_branch}"

    lang = current_lang()
    drink_label = catalog.display_name(drink, lang)

    if buddy_on:
        # Buddy will repaint the statusline on the next keystroke — no need to
        # also dump the big card into the conversation log.
        print(
            f"☕ {drink_label} · {rarity.value.upper()} · "
            f"{ctx.now.strftime('%H:%M')} · {project_label} · #{log_id}"
        )
        return 0

    card = render.render_card(
        sticker_path,
        rarity,
        drink_name=drink_label,
        category=drink.category,
        when=ctx.now.strftime("%H:%M"),
        project_label=project_label,
    )
    print(card)
    print(t("sip.logged_footer", id=log_id))
    if learned_alias:
        print(t("sip.learned_alias", alias=learned_alias, canonical=drink_label))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
