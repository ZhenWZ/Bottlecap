from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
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


@dataclass
class ResolveResult:
    status: ResolveStatus
    drink: Optional[Drink] = None
    score: Optional[int] = None


def _normalize(s: str) -> str:
    return s.strip().lower()


def _row_to_drink(row: sqlite3.Row) -> Drink:
    aliases = json.loads(row["aliases"]) if row["aliases"] else []
    return Drink(
        id=row["id"],
        canonical_name=row["canonical_name"],
        category=row["category"],
        aliases=aliases,
    )


def seed_if_empty(conn: sqlite3.Connection) -> int:
    """Load default_drinks.json into drinks_catalog if empty. Returns row count."""
    count = conn.execute("SELECT COUNT(*) FROM drinks_catalog").fetchone()[0]
    if count > 0:
        return count

    with CATALOG_SEED.open(encoding="utf-8") as f:
        seeds = json.load(f)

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
    conn.commit()
    return conn.execute("SELECT COUNT(*) FROM drinks_catalog").fetchone()[0]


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
