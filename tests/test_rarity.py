"""Tests for rarity.compute_rarity and the YAML combo matcher."""
from __future__ import annotations

import sys
import unittest
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from core import rarity  # noqa: E402
from core.catalog import Drink  # noqa: E402
from core.context import Context  # noqa: E402


def _ctx(hour: int, *, weekday: int = 1, session_hours: float = 0.0,
         weather: str | None = None) -> Context:
    """Build a Context positioned at the given hour/weekday for testing.
    Mon=0..Sun=6; we pick 2026-05-04 (Mon) as the base so weekday math is
    deterministic regardless of when the test runs."""
    base_date = datetime(2026, 5, 4)  # Monday
    when = base_date.replace(day=4 + weekday).replace(hour=hour, minute=0)
    return Context(
        now=when,
        cwd=Path.cwd(),
        project_path=None,
        project_name="test",
        git_branch=None,
        weather_summary=weather,
        location_city=None,
        session_hours=session_hours,
    )


def _drink(name: str = "拿铁", category: str = "coffee") -> Drink:
    return Drink(id=1, canonical_name=name, category=category, aliases=[])


class HourLadderTests(unittest.TestCase):
    def setUp(self) -> None:
        rarity.reset_combo_cache()

    def test_common_default_window(self) -> None:
        self.assertEqual(rarity.compute_rarity(_drink(), _ctx(15)), rarity.Rarity.COMMON)

    def test_silver_late_night(self) -> None:
        self.assertEqual(rarity.compute_rarity(_drink(), _ctx(23)), rarity.Rarity.SILVER)

    def test_silver_long_session(self) -> None:
        self.assertEqual(
            rarity.compute_rarity(_drink(), _ctx(15, session_hours=4.5)),
            rarity.Rarity.SILVER,
        )

    def test_gold_pre_dawn(self) -> None:
        self.assertEqual(rarity.compute_rarity(_drink(), _ctx(4)), rarity.Rarity.GOLD)


class HourRangeTests(unittest.TestCase):
    def test_in_range_simple(self) -> None:
        self.assertTrue(rarity._hour_in_range(2, 0, 5))

    def test_out_of_range(self) -> None:
        self.assertFalse(rarity._hour_in_range(5, 0, 5))

    def test_wraps_past_midnight(self) -> None:
        # [22, 26] = 22:00 → 01:59 next day.
        self.assertTrue(rarity._hour_in_range(23, 22, 26))
        self.assertTrue(rarity._hour_in_range(1, 22, 26))
        self.assertFalse(rarity._hour_in_range(2, 22, 26))


class LegendaryComboTests(unittest.TestCase):
    def setUp(self) -> None:
        rarity.reset_combo_cache()

    def test_friday_beer_run_matches(self) -> None:
        # Friday (weekday=4) at 23:00, drinking beer.
        result = rarity.matches_legendary_combo(
            _drink("IPA", category="beer"),
            _ctx(23, weekday=4),
        )
        self.assertEqual(result, "Friday Night Beer Run")

    def test_friday_beer_run_skipped_other_day(self) -> None:
        # Same hour + drink, but Tuesday → no match.
        result = rarity.matches_legendary_combo(
            _drink("IPA", category="beer"),
            _ctx(23, weekday=1),
        )
        self.assertIsNone(result)

    def test_espresso_marathon_via_session_hours(self) -> None:
        result = rarity.matches_legendary_combo(
            _drink("拿铁", category="coffee"),
            _ctx(15, session_hours=8),
        )
        self.assertEqual(result, "Espresso Marathon")

    def test_compute_rarity_returns_legendary(self) -> None:
        ctx = _ctx(15, session_hours=8)
        self.assertEqual(
            rarity.compute_rarity(_drink("拿铁", category="coffee"), ctx),
            rarity.Rarity.LEGENDARY,
        )

    def test_weather_combo_skipped_without_data(self) -> None:
        # Hemingway's Night requires weather=rain/storm; no weather data
        # present so it should NOT match (we don't want false positives).
        result = rarity.matches_legendary_combo(
            _drink("Negroni", category="cocktail"),
            _ctx(2),
        )
        self.assertIsNone(result)

    def test_weather_combo_matches_when_data_present(self) -> None:
        result = rarity.matches_legendary_combo(
            _drink("Negroni", category="cocktail"),
            _ctx(2, weather="rain 12C"),
        )
        self.assertEqual(result, "Hemingway's Night")


if __name__ == "__main__":
    unittest.main()
