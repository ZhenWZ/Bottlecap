#!/usr/bin/env python3
"""/sip-recipe — view a recipe, create a custom drink, or ask the bartender.

Subcommands (no nested menus per SPEC §11 — every flow is a single command):

  /sip-recipe <name>
      Show the recipe (ingredients + notes) for a drink, fuzzy-resolved like
      /sip. Falls back to "no recipe yet" for non-custom catalog entries.

  /sip-recipe new <name> --category <cat>
                        [--alias <a>]... [--ingredient <i>]...
                        [--notes <text>] [--tag <t>]... [--drink]
      Create a custom drink (`is_custom=1`). With `--drink`, immediately log
      it via the same path as /sip <name>.

  /sip-recipe list
      List user-created custom recipes.

  /sip-recipe bartender [--mood <mood>] [--style <style>]
      "Ask the bartender." Emits a `BARTENDER:` context block to stdout
      (time / weekday / project / branch / recent sips). The companion
      command markdown tells Claude to read that block and compose ONE
      drink suggestion in plain text. Per SPEC §5.5 privacy rule the
      block carries no git log, no diff content, no project paths —
      only project_name + branch (already in the DB).
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import catalog, context, db  # noqa: E402
from core.i18n import current_lang, t  # noqa: E402

BARTENDER_SENTINEL = "BARTENDER:"

VALID_CATEGORIES = {
    "coffee", "tea", "milktea", "soda", "beer",
    "spirit", "cocktail", "wine", "other",
}


def _print_usage() -> None:
    print(t("recipe.usage"))


def _show_recipe(conn: sqlite3.Connection, name: str) -> int:
    result = catalog.resolve(conn, name)
    if result.status == catalog.ResolveStatus.CONFIRM and result.drink is not None:
        print(
            t("recipe.confirm",
              candidate=catalog.display_name(result.drink, current_lang()),
              score=result.score or 0),
            file=sys.stderr,
        )
        return 4
    if result.status != catalog.ResolveStatus.HIT or result.drink is None:
        print(t("recipe.unknown", name=name), file=sys.stderr)
        return 1
    drink = result.drink
    row = conn.execute(
        "SELECT recipe_ingredients, recipe_notes, is_custom, tags "
        "FROM drinks_catalog WHERE id=?",
        (drink.id,),
    ).fetchone()
    label = catalog.display_name(drink, current_lang())
    print(t("recipe.header", name=label, category=drink.category))
    if drink.aliases:
        print(t("recipe.aliases", aliases=", ".join(drink.aliases)))
    ingredients_raw = row["recipe_ingredients"] if row else None
    if ingredients_raw:
        try:
            for item in json.loads(ingredients_raw):
                print(f"    • {item}")
        except json.JSONDecodeError:
            pass
    if row and row["recipe_notes"]:
        print(t("recipe.notes", notes=row["recipe_notes"]))
    if not (ingredients_raw or (row and row["recipe_notes"])):
        print(t("recipe.no_recipe"))
    return 0


def _list_custom(conn: sqlite3.Connection) -> int:
    rows = conn.execute(
        "SELECT canonical_name, category, recipe_ingredients, recipe_notes "
        "FROM drinks_catalog WHERE is_custom=1 ORDER BY id"
    ).fetchall()
    if not rows:
        print(t("recipe.list_empty"))
        return 0
    print(t("recipe.list_header", count=len(rows)))
    for r in rows:
        suffix = ""
        if r["recipe_ingredients"]:
            try:
                ingredients = json.loads(r["recipe_ingredients"])
                if ingredients:
                    suffix = f" — {', '.join(ingredients)}"
            except json.JSONDecodeError:
                pass
        print(f"  • {r['canonical_name']:<14} [{r['category']}]{suffix}")
    return 0


def _parse_new_args(argv: list[str]) -> Optional[dict]:
    """Light flag parser — keeps us framework-free per SPEC §11.
    Positional first arg is the canonical name. Repeating flags collect into
    lists. Unknown flag → return None so the caller prints usage."""
    if not argv:
        return None
    parsed: dict = {
        "canonical_name": argv[0],
        "category": None,
        "aliases": [],
        "ingredients": [],
        "tags": [],
        "notes": None,
        "log_immediately": False,
    }
    i = 1
    while i < len(argv):
        flag = argv[i]
        if flag == "--drink":
            parsed["log_immediately"] = True
            i += 1
            continue
        if i + 1 >= len(argv):
            return None  # flag missing value
        value = argv[i + 1]
        if flag == "--category":
            parsed["category"] = value
        elif flag == "--alias":
            parsed["aliases"].append(value)
        elif flag in ("--ingredient", "--ing"):
            parsed["ingredients"].append(value)
        elif flag == "--notes":
            parsed["notes"] = value
        elif flag == "--tag":
            parsed["tags"].append(value)
        else:
            return None
        i += 2
    if not parsed["category"]:
        return None
    return parsed


def _new_recipe(conn: sqlite3.Connection, argv: list[str]) -> int:
    parsed = _parse_new_args(argv)
    if parsed is None:
        _print_usage()
        return 2
    if parsed["category"] not in VALID_CATEGORIES:
        print(
            t("recipe.bad_category",
              category=parsed["category"],
              valid=", ".join(sorted(VALID_CATEGORIES))),
            file=sys.stderr,
        )
        return 2

    drink_id = catalog.add_custom_drink(
        conn,
        canonical_name=parsed["canonical_name"],
        category=parsed["category"],
        aliases=parsed["aliases"] or None,
        recipe_ingredients=parsed["ingredients"] or None,
        recipe_notes=parsed["notes"],
        tags=parsed["tags"] or None,
    )
    if drink_id <= 0:
        print(t("recipe.create_failed", name=parsed["canonical_name"]), file=sys.stderr)
        return 3

    print(
        t("recipe.created",
          name=parsed["canonical_name"],
          category=parsed["category"]),
    )
    if parsed["log_immediately"]:
        # Hand off to cmd_sip's main() with the canonical name. It'll do its
        # own catalog resolve (HIT, since we just inserted) plus the full
        # render / log flow — no logic duplication.
        from cmd_sip import main as sip_main  # noqa: WPS433
        return sip_main([parsed["canonical_name"]])
    return 0


def _recent_logs(conn: sqlite3.Connection, *, days: int = 7, limit: int = 7) -> list[str]:
    """Last few drink names from `drink_logs`. Names only — the bartender
    block is intentionally narrow (per SPEC §5.5 privacy: no notes, no
    timestamps beyond what's already in the context dump)."""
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


def _parse_bartender_args(argv: list[str]) -> dict:
    """Lightweight kv parser — `--mood <m>`, `--style <s>`. Unknown flags
    are dropped silently (the bartender's a chill conversationalist)."""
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


def _bartender(conn: sqlite3.Connection, argv: list[str]) -> int:
    """Compose a context dump for Claude to use as bartender input. The
    output is intentionally machine-tagged with a sentinel + indented YAML
    so the .md instruction can branch on it without parsing tricks."""
    parsed = _parse_bartender_args(argv)
    ctx = context.gather()
    recent = _recent_logs(conn)

    weekday = ctx.now.strftime("%A")
    time_str = ctx.now.strftime("%H:%M")
    branch = ctx.git_branch if ctx.git_branch and ctx.git_branch != "HEAD" else "-"
    project = ctx.project_name or "-"

    # Available drink categories so the bartender can stay within the
    # catalog's vocabulary if it wants to (the .md leaves "tweak / improvise"
    # explicitly on the table — this is a hint, not a constraint).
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
    lines.append("    Pick ONE drink that fits this moment — either an entry from")
    lines.append("    the catalog or a small twist on one. Reply in two short")
    lines.append("    paragraphs: name + why-this-fits, then how-to-make.")
    lines.append("    End with one line hinting `/sip <name>` to log it.")
    print("\n".join(lines))
    return 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        _print_usage()
        return 0 if argv and argv[0] in ("-h", "--help") else 2

    sub = argv[0]
    rest = argv[1:]

    with db.connect() as conn:
        if sub == "new":
            return _new_recipe(conn, rest)
        if sub == "list":
            return _list_custom(conn)
        if sub == "bartender":
            return _bartender(conn, rest)
        # Default: treat the first arg as a drink name to look up.
        return _show_recipe(conn, " ".join(argv).strip())


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
