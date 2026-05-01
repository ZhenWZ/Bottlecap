from __future__ import annotations

import functools
import hashlib
import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from .config import CATALOG_SEED


class ResolveStatus(str, Enum):
    HIT = "HIT"
    CONFIRM = "CONFIRM"
    UNKNOWN = "UNKNOWN"


@dataclass
class Drink:
    id: int
    canonical_name: str
    category: str
    aliases: list[str]
    romanization: Optional[str] = None
    # display_en is hydrated from the seed JSON side-table, not the DB schema —
    # keeps Phase 0 migration-free. Custom drinks added at runtime will have
    # display_en=None and fall back to romanization.title() / canonical_name.
    display_en: Optional[str] = None


@dataclass
class ResolveResult:
    status: ResolveStatus
    drink: Optional[Drink] = None
    score: Optional[int] = None


def _normalize(s: str) -> str:
    return s.strip().lower()


@functools.lru_cache(maxsize=1)
def _seed_display_en() -> dict[str, str]:
    """canonical_name → display_en lookup table, loaded once from seed JSON."""
    try:
        with CATALOG_SEED.open(encoding="utf-8") as f:
            seeds = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}
    return {
        d["canonical_name"]: d["display_en"]
        for d in seeds
        if d.get("display_en")
    }


def _row_to_drink(row: sqlite3.Row) -> Drink:
    aliases = json.loads(row["aliases"]) if row["aliases"] else []
    canonical = row["canonical_name"]
    return Drink(
        id=row["id"],
        canonical_name=canonical,
        category=row["category"],
        aliases=aliases,
        romanization=row["romanization"] if "romanization" in row.keys() else None,
        display_en=_seed_display_en().get(canonical),
    )


def display_name(drink: Drink, lang: str) -> str:
    """Localized display name for a drink. ZH always returns canonical_name;
    EN prefers display_en → title-cased romanization → canonical_name."""
    if lang == "zh":
        return drink.canonical_name
    if drink.display_en:
        return drink.display_en
    if drink.romanization:
        return drink.romanization.title()
    return drink.canonical_name


def _seed_hash() -> str:
    """sha256 of the seed file. Cheap to compute (<1ms for ~30KB) and gives us
    a stable "is the seed catalog up to date?" check without storing the
    whole catalog twice."""
    try:
        return hashlib.sha256(CATALOG_SEED.read_bytes()).hexdigest()
    except OSError:
        return ""


def seed_or_upgrade(conn: sqlite3.Connection) -> int:
    """Insert any seed drinks not yet in the DB. Idempotent: skips work when
    the seed file's hash matches `meta.catalog_seed_hash`. Custom drinks
    (`is_custom=1`) added at runtime are never touched. Returns row count."""
    digest = _seed_hash()
    cur = conn.execute("SELECT value FROM meta WHERE key='catalog_seed_hash'").fetchone()
    if cur and cur[0] == digest and digest:
        return conn.execute("SELECT COUNT(*) FROM drinks_catalog").fetchone()[0]

    try:
        with CATALOG_SEED.open(encoding="utf-8") as f:
            seeds = json.load(f)
    except (OSError, json.JSONDecodeError):
        return conn.execute("SELECT COUNT(*) FROM drinks_catalog").fetchone()[0]

    now = datetime.now(timezone.utc).isoformat()
    for d in seeds:
        conn.execute(
            """
            INSERT INTO drinks_catalog(
              canonical_name, aliases, category, pinyin, romanization,
              is_custom, tags, created_at
            ) VALUES (?, ?, ?, ?, ?, 0, ?, ?)
            ON CONFLICT(canonical_name) DO NOTHING
            """,
            (
                d["canonical_name"],
                json.dumps(d.get("aliases", []), ensure_ascii=False),
                d["category"],
                d.get("pinyin"),
                d.get("romanization"),
                json.dumps(d.get("tags", []), ensure_ascii=False),
                now,
            ),
        )
    if digest:
        conn.execute(
            "INSERT INTO meta(key, value) VALUES('catalog_seed_hash', ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (digest,),
        )
    conn.commit()
    _seed_display_en.cache_clear()
    return conn.execute("SELECT COUNT(*) FROM drinks_catalog").fetchone()[0]


# Back-compat shim: cmd_sip.py and tests still call seed_if_empty.
seed_if_empty = seed_or_upgrade


HIT_THRESHOLD = 90
CONFIRM_THRESHOLD = 70


def _all_search_keys(row: sqlite3.Row) -> list[str]:
    keys = [row["canonical_name"]]
    if row["aliases"]:
        keys.extend(json.loads(row["aliases"]))
    if row["pinyin"]:
        keys.append(row["pinyin"])
    if row["romanization"]:
        keys.append(row["romanization"])
    return keys


def _pinyin_for(text: str) -> str:
    """Normalized pinyin for a Chinese (or mixed) string. ASCII passes through
    so EN→EN comparisons aren't disturbed."""
    if not any("一" <= ch <= "鿿" for ch in text):
        return _normalize(text)
    try:
        from pypinyin import lazy_pinyin
    except ImportError:
        return _normalize(text)
    return "".join(lazy_pinyin(text)).lower()


def resolve(conn: sqlite3.Connection, user_input: str) -> ResolveResult:
    """Three-tier match per SPEC §5.9 / §8.1.

    1. Exact (case-insensitive) match on canonical_name / aliases / pinyin /
       romanization → HIT with score=100.
    2. rapidfuzz `token_set_ratio` over the same keys + the user's input
       projected through pinyin so 拿铁/natie/latte cross-match cleanly.
       - score ≥ 90: HIT, the user input is auto-learned as a new alias.
       - 70 ≤ score < 90: CONFIRM, return best candidate for y/n.
       - score < 70: UNKNOWN.
    """
    from rapidfuzz import fuzz

    needle = _normalize(user_input)
    if not needle:
        return ResolveResult(status=ResolveStatus.UNKNOWN)
    needle_pinyin = _pinyin_for(user_input)

    rows = conn.execute(
        "SELECT id, canonical_name, category, aliases, pinyin, romanization "
        "FROM drinks_catalog"
    ).fetchall()

    # Pass 1: exact match (case-insensitive). Always wins so already-known
    # aliases don't accidentally fall into the fuzzy/confirm tier.
    for row in rows:
        if any(_normalize(c) == needle for c in _all_search_keys(row)):
            return ResolveResult(status=ResolveStatus.HIT, drink=_row_to_drink(row), score=100)

    # Pass 2: fuzzy. Score each row as the best of (input vs each search key).
    best_row = None
    best_score = 0
    for row in rows:
        candidates = _all_search_keys(row)
        if not candidates:
            continue
        norm_candidates = [_normalize(c) for c in candidates]
        # Both raw and pinyin-projected needle so 拿铁→natie can match `latte`-only aliases via pinyin overlap.
        score = max(
            max(fuzz.token_set_ratio(needle, c) for c in norm_candidates),
            max(fuzz.token_set_ratio(needle_pinyin, c) for c in norm_candidates) if needle_pinyin != needle else 0,
        )
        if score > best_score:
            best_score = score
            best_row = row

    if best_row is None or best_score < CONFIRM_THRESHOLD:
        return ResolveResult(status=ResolveStatus.UNKNOWN, score=best_score or None)

    drink = _row_to_drink(best_row)
    if best_score >= HIT_THRESHOLD:
        # Auto-learn: remember this spelling for next time. Idempotent.
        add_alias(conn, drink.id, user_input)
        return ResolveResult(status=ResolveStatus.HIT, drink=drink, score=int(best_score))
    return ResolveResult(status=ResolveStatus.CONFIRM, drink=drink, score=int(best_score))


def add_alias(conn: sqlite3.Connection, drink_id: int, alias: str) -> None:
    """Append `alias` to the drink's alias list if not already present.
    Lowercased for storage to keep matching consistent."""
    norm = _normalize(alias)
    if not norm:
        return
    row = conn.execute(
        "SELECT canonical_name, aliases FROM drinks_catalog WHERE id=?",
        (drink_id,),
    ).fetchone()
    if not row:
        return
    existing = json.loads(row["aliases"]) if row["aliases"] else []
    if norm == _normalize(row["canonical_name"]) or any(_normalize(a) == norm for a in existing):
        return
    existing.append(alias)
    conn.execute(
        "UPDATE drinks_catalog SET aliases=? WHERE id=?",
        (json.dumps(existing, ensure_ascii=False), drink_id),
    )
    conn.commit()


def add_custom_drink(
    conn: sqlite3.Connection,
    *,
    canonical_name: str,
    category: str,
    aliases: Optional[list[str]] = None,
    recipe_ingredients: Optional[list[str]] = None,
    recipe_notes: Optional[str] = None,
    tags: Optional[list[str]] = None,
) -> int:
    """Insert a user-defined drink. `is_custom=1` so future seed upgrades
    leave it alone. Returns the new row id (or the existing one if the
    canonical_name already exists)."""
    now = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        """
        INSERT INTO drinks_catalog(
          canonical_name, aliases, category, pinyin, romanization,
          is_custom, recipe_ingredients, recipe_notes, tags, created_at
        ) VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?, ?)
        ON CONFLICT(canonical_name) DO NOTHING
        """,
        (
            canonical_name,
            json.dumps(aliases or [], ensure_ascii=False),
            category,
            _pinyin_for(canonical_name),
            None,
            json.dumps(recipe_ingredients) if recipe_ingredients else None,
            recipe_notes,
            json.dumps(tags or [], ensure_ascii=False),
            now,
        ),
    )
    conn.commit()
    if cur.lastrowid:
        return cur.lastrowid
    row = conn.execute(
        "SELECT id FROM drinks_catalog WHERE canonical_name=?",
        (canonical_name,),
    ).fetchone()
    return row["id"] if row else -1


def list_canonical_names(conn: sqlite3.Connection) -> list[str]:
    return [r["canonical_name"] for r in conn.execute(
        "SELECT canonical_name FROM drinks_catalog ORDER BY id"
    ).fetchall()]


def list_drinks(conn: sqlite3.Connection) -> list[Drink]:
    rows = conn.execute(
        "SELECT id, canonical_name, category, aliases, romanization "
        "FROM drinks_catalog ORDER BY id"
    ).fetchall()
    return [_row_to_drink(r) for r in rows]
