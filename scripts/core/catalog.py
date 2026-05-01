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


def resolve(conn: sqlite3.Connection, user_input: str) -> ResolveResult:
    """Phase 0: exact match only against canonical_name / aliases / pinyin /
    romanization (all case-insensitive). Phase 1 will add rapidfuzz for the
    CONFIRM tier and pypinyin-based scoring."""
    needle = _normalize(user_input)
    if not needle:
        return ResolveResult(status=ResolveStatus.UNKNOWN)

    rows = conn.execute(
        "SELECT id, canonical_name, category, aliases, pinyin, romanization "
        "FROM drinks_catalog"
    ).fetchall()

    for row in rows:
        candidates = [row["canonical_name"]]
        if row["aliases"]:
            candidates.extend(json.loads(row["aliases"]))
        if row["pinyin"]:
            candidates.append(row["pinyin"])
        if row["romanization"]:
            candidates.append(row["romanization"])
        if any(_normalize(c) == needle for c in candidates):
            return ResolveResult(status=ResolveStatus.HIT, drink=_row_to_drink(row), score=100)

    return ResolveResult(status=ResolveStatus.UNKNOWN)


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
