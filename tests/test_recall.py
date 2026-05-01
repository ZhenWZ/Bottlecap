"""Tests for recall.today_logs and recall.build_month_report."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))


class RecallTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        os.environ["BOTTLECAP_DATA_HOME"] = self._tmp.name
        for mod in list(sys.modules):
            if mod.startswith("core"):
                del sys.modules[mod]
        from core import db, recall  # noqa: E402
        self.db = db
        self.recall = recall

    def tearDown(self) -> None:
        os.environ.pop("BOTTLECAP_DATA_HOME", None)
        self._tmp.cleanup()
        for mod in list(sys.modules):
            if mod.startswith("core"):
                del sys.modules[mod]

    def _insert(self, conn, *, drink_id: int, when: datetime,
                project: str = "p", branch: str = "main",
                rarity: str = "common") -> None:
        conn.execute(
            """
            INSERT INTO drink_logs(drink_id, raw_input, logged_at, project_name,
                                   git_branch, rarity)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (drink_id, "test", when.isoformat(timespec="seconds"),
             project, branch, rarity),
        )

    def test_today_logs_chronological(self) -> None:
        with self.db.connect() as conn:
            today = datetime(2026, 5, 1)
            self._insert(conn, drink_id=1, when=today.replace(hour=14))
            self._insert(conn, drink_id=2, when=today.replace(hour=9))
            self._insert(conn, drink_id=1, when=today.replace(hour=22))
            # Yesterday — should be filtered out.
            self._insert(conn, drink_id=1, when=today.replace(day=30, month=4, hour=10))
            conn.commit()
            logs = self.recall.today_logs(conn, today=today.date())
        self.assertEqual(len(logs), 3)
        hours = [datetime.fromisoformat(l.logged_at).hour for l in logs]
        self.assertEqual(hours, [9, 14, 22])

    def test_today_logs_empty(self) -> None:
        with self.db.connect() as conn:
            logs = self.recall.today_logs(conn, today=date(2026, 5, 1))
        self.assertEqual(logs, [])

    def test_resolve_month_default_is_previous(self) -> None:
        # On Mar 15 2026, "default" should resolve to 2026-02.
        y, m = self.recall.resolve_month(None, today=date(2026, 3, 15))
        self.assertEqual((y, m), (2026, 2))

    def test_resolve_month_january_wraps_year(self) -> None:
        y, m = self.recall.resolve_month(None, today=date(2026, 1, 5))
        self.assertEqual((y, m), (2025, 12))

    def test_resolve_month_explicit(self) -> None:
        self.assertEqual(self.recall.resolve_month("2025-07"), (2025, 7))

    def test_resolve_month_invalid(self) -> None:
        with self.assertRaises(ValueError):
            self.recall.resolve_month("nope")
        with self.assertRaises(ValueError):
            self.recall.resolve_month("2026-13")

    def test_month_report_shape(self) -> None:
        with self.db.connect() as conn:
            t1 = datetime(2026, 4, 5, 9, 0)
            t2 = datetime(2026, 4, 5, 14, 0)
            t3 = datetime(2026, 4, 12, 22, 0)
            self._insert(conn, drink_id=1, when=t1, project="p1")
            self._insert(conn, drink_id=2, when=t2, project="p1")
            self._insert(conn, drink_id=1, when=t3, project="p1", rarity="silver")
            self._insert(conn, drink_id=1, when=datetime(2026, 5, 1, 9, 0))  # outside
            conn.commit()
            report = self.recall.build_month_report(conn, 2026, 4)
        self.assertEqual(report.total, 3)
        self.assertEqual(report.by_rarity.get("common"), 2)
        self.assertEqual(report.by_rarity.get("silver"), 1)
        # Soulmate is the (drink, project) pair with highest count.
        self.assertEqual(report.soulmate, ("拿铁", "p1", 2))
        self.assertIsNotNone(report.latest_drink)
        self.assertEqual(report.latest_drink.logged_at, t3.isoformat(timespec="seconds"))
        self.assertEqual(report.cleansed_days, 30 - 2)  # April has 30 days, 2 dated entries.

    def test_month_report_empty_month(self) -> None:
        with self.db.connect() as conn:
            report = self.recall.build_month_report(conn, 2026, 4)
        self.assertEqual(report.total, 0)
        self.assertEqual(report.cleansed_days, 30)
        self.assertIsNone(report.soulmate)


if __name__ == "__main__":
    unittest.main()
