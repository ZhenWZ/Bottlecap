from __future__ import annotations

import unittest

from scripts.core.formatters import format_logged_time
from scripts.core.termwidth import truncate_left, truncate_right, visible_width


class TermWidthTests(unittest.TestCase):
    def test_visible_width_handles_wide_chars(self) -> None:
        self.assertEqual(visible_width("A拿"), 3)

    def test_truncate_right_tiny_width(self) -> None:
        self.assertEqual(truncate_right("abc", 0), "")

    def test_truncate_right_adds_ellipsis(self) -> None:
        out = truncate_right("abcdef", 4)
        self.assertIn("…", out)

    def test_truncate_left_tiny_width(self) -> None:
        self.assertEqual(truncate_left("abcdef", 0), "")

    def test_truncate_left_keeps_right_side(self) -> None:
        out = truncate_left("abcdef", 4)
        self.assertTrue(out.startswith("…"))
        self.assertIn("def", out)


class FormatterTests(unittest.TestCase):
    def test_short(self) -> None:
        self.assertEqual(format_logged_time("2026-05-05T13:42:11", detail="short"), "13:42")

    def test_medium(self) -> None:
        self.assertEqual(format_logged_time("2026-05-05T13:42:11", detail="medium"), "05-05 13:42")


if __name__ == "__main__":
    unittest.main()
