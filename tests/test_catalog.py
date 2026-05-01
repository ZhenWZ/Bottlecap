"""Tests for catalog.resolve fuzzy tiers + auto-learn + add_custom_drink."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))


class ResolveTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        os.environ["BOTTLECAP_DATA_HOME"] = self._tmp.name
        # Force re-import so DB_PATH picks up the new env var.
        for mod in list(sys.modules):
            if mod.startswith("core"):
                del sys.modules[mod]
        from core import catalog, db  # noqa: E402
        self.catalog = catalog
        self.db = db

    def tearDown(self) -> None:
        os.environ.pop("BOTTLECAP_DATA_HOME", None)
        self._tmp.cleanup()
        for mod in list(sys.modules):
            if mod.startswith("core"):
                del sys.modules[mod]

    def test_exact_chinese_hits(self) -> None:
        with self.db.connect() as conn:
            result = self.catalog.resolve(conn, "拿铁")
        self.assertEqual(result.status, self.catalog.ResolveStatus.HIT)
        self.assertEqual(result.drink.canonical_name, "拿铁")
        self.assertEqual(result.score, 100)

    def test_exact_english_alias_hits(self) -> None:
        with self.db.connect() as conn:
            result = self.catalog.resolve(conn, "latte")
        self.assertEqual(result.status, self.catalog.ResolveStatus.HIT)
        self.assertEqual(result.drink.canonical_name, "拿铁")

    def test_typo_high_score_auto_learns(self) -> None:
        with self.db.connect() as conn:
            # "Lattee" is one extra char — should fuzz-match Latte ≥ 90.
            result = self.catalog.resolve(conn, "Lattee")
            self.assertEqual(result.status, self.catalog.ResolveStatus.HIT)
            self.assertEqual(result.drink.canonical_name, "拿铁")
            self.assertGreaterEqual(result.score, 90)
            # Re-resolving should now be exact (alias was persisted).
            again = self.catalog.resolve(conn, "Lattee")
            self.assertEqual(again.score, 100)

    def test_mid_score_returns_confirm(self) -> None:
        with self.db.connect() as conn:
            # "拿提" / "拿铁" is the SPEC §A canonical CONFIRM example. Score
            # should land in [70, 90).
            result = self.catalog.resolve(conn, "拿提")
        self.assertEqual(result.status, self.catalog.ResolveStatus.CONFIRM)
        self.assertEqual(result.drink.canonical_name, "拿铁")
        self.assertTrue(70 <= result.score < 90)

    def test_nonsense_returns_unknown(self) -> None:
        with self.db.connect() as conn:
            result = self.catalog.resolve(conn, "qzqzqzqz123")
        self.assertEqual(result.status, self.catalog.ResolveStatus.UNKNOWN)
        self.assertIsNone(result.drink)

    def test_pinyin_match(self) -> None:
        with self.db.connect() as conn:
            # natie is the pinyin column for 拿铁 — exact match.
            result = self.catalog.resolve(conn, "natie")
        self.assertEqual(result.status, self.catalog.ResolveStatus.HIT)
        self.assertEqual(result.drink.canonical_name, "拿铁")

    def test_add_custom_drink_is_resolvable(self) -> None:
        with self.db.connect() as conn:
            new_id = self.catalog.add_custom_drink(
                conn,
                canonical_name="冰美式特调",
                category="coffee",
                aliases=["my custom americano"],
                tags=["custom"],
            )
            self.assertGreater(new_id, 0)
            result = self.catalog.resolve(conn, "冰美式特调")
        self.assertEqual(result.status, self.catalog.ResolveStatus.HIT)
        self.assertEqual(result.drink.canonical_name, "冰美式特调")

    def test_add_custom_drink_idempotent(self) -> None:
        with self.db.connect() as conn:
            id1 = self.catalog.add_custom_drink(
                conn, canonical_name="custom test", category="other"
            )
            id2 = self.catalog.add_custom_drink(
                conn, canonical_name="custom test", category="other"
            )
        self.assertEqual(id1, id2)


if __name__ == "__main__":
    unittest.main()
