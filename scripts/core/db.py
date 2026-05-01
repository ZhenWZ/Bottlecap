from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from .config import DB_PATH, ensure_data_home

# Each entry is a list of DDL statements applied to bring schema_version
# from (index) → (index+1). Append new versions; never edit historical ones.
MIGRATIONS: list[list[str]] = [
    [
        """
        CREATE TABLE drinks_catalog (
          id              INTEGER PRIMARY KEY,
          canonical_name  TEXT NOT NULL UNIQUE,
          aliases         TEXT,
          category        TEXT NOT NULL,
          pinyin          TEXT,
          romanization    TEXT,
          is_custom       INTEGER NOT NULL DEFAULT 0,
          recipe_ingredients TEXT,
          recipe_notes    TEXT,
          tags            TEXT,
          created_at      TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE drink_logs (
          id              INTEGER PRIMARY KEY,
          drink_id        INTEGER NOT NULL REFERENCES drinks_catalog(id),
          raw_input       TEXT NOT NULL,
          logged_at       TEXT NOT NULL,
          project_path    TEXT,
          project_name    TEXT,
          git_branch      TEXT,
          weather_summary TEXT,
          location_city   TEXT,
          rarity          TEXT NOT NULL,
          sticker_id      INTEGER REFERENCES stickers(id),
          note            TEXT
        )
        """,
        """
        CREATE TABLE stickers (
          id              INTEGER PRIMARY KEY,
          drink_canonical_name TEXT NOT NULL,
          rarity          TEXT NOT NULL,
          art_path        TEXT NOT NULL,
          palette         TEXT,
          is_ai_generated INTEGER NOT NULL DEFAULT 0,
          created_at      TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE achievements (
          id              INTEGER PRIMARY KEY,
          name            TEXT NOT NULL,
          unlocked_at     TEXT NOT NULL,
          related_log_id  INTEGER REFERENCES drink_logs(id)
        )
        """,
        "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)",
        "CREATE INDEX idx_logs_logged_at ON drink_logs(logged_at)",
        "CREATE INDEX idx_logs_project ON drink_logs(project_name)",
        "CREATE INDEX idx_catalog_canonical ON drinks_catalog(canonical_name)",
    ],
]


def _current_version(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='meta'"
    ).fetchone()
    if not row:
        return 0
    row = conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
    return int(row[0]) if row else 0


def _apply_migrations(conn: sqlite3.Connection) -> None:
    version = _current_version(conn)
    for idx in range(version, len(MIGRATIONS)):
        for stmt in MIGRATIONS[idx]:
            conn.execute(stmt)
        conn.execute(
            "INSERT INTO meta(key, value) VALUES('schema_version', ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (str(idx + 1),),
        )
        conn.commit()


def get_meta(conn: sqlite3.Connection, key: str, default: str | None = None) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO meta(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )
    conn.commit()


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    ensure_data_home()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    try:
        _apply_migrations(conn)
        # Seed/upgrade the drink catalog so every command (today/month/recipe)
        # sees the latest defaults without each call site repeating the dance.
        # Hash-gated, so it's a no-op on the hot path (statusline) once seeded.
        from .catalog import seed_or_upgrade  # avoid import cycle at module load
        seed_or_upgrade(conn)
        yield conn
    finally:
        conn.close()
