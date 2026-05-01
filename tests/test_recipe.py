"""Tests for /sip-recipe — bartender output shape + privacy guard."""
from __future__ import annotations

import io
import os
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))


class BartenderTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        os.environ["BOTTLECAP_DATA_HOME"] = self._tmp.name
        for mod in list(sys.modules):
            if mod.startswith("core") or mod == "cmd_recipe":
                del sys.modules[mod]
        import cmd_recipe  # noqa: E402
        self.cmd_recipe = cmd_recipe

    def tearDown(self) -> None:
        os.environ.pop("BOTTLECAP_DATA_HOME", None)
        self._tmp.cleanup()
        for mod in list(sys.modules):
            if mod.startswith("core") or mod == "cmd_recipe":
                del sys.modules[mod]

    def _run(self, argv: list[str]) -> str:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = self.cmd_recipe.main(argv)
        self.assertEqual(rc, 0)
        return buf.getvalue()

    def test_output_starts_with_sentinel(self) -> None:
        out = self._run(["bartender"])
        self.assertTrue(
            out.startswith("BARTENDER:"),
            f"expected BARTENDER: prefix, got: {out[:60]!r}",
        )

    def test_block_carries_minimal_context_fields(self) -> None:
        out = self._run(["bartender"])
        for key in ("time:", "weekday:", "project:", "branch:", "recent:",
                    "available_categories:", "ask:"):
            self.assertIn(key, out, f"missing field {key!r}\n{out}")

    def test_mood_and_style_flags_propagate(self) -> None:
        out = self._run(["bartender", "--mood", "post-deploy", "--style", "low abv"])
        self.assertIn("mood: post-deploy", out)
        self.assertIn("style: low abv", out)

    def test_no_privacy_leaks_in_block(self) -> None:
        """SPEC §5.5: no git log, no diff content, no absolute project paths.
        Run a regex that would match leakage shapes if any slipped in."""
        out = self._run(["bartender"])
        leaks = [
            r"/home/[^\s]+",      # absolute home paths
            r"\bcommit [0-9a-f]{7,}",  # git sha references
            r"\bdiff\s+--git",    # diff hunks
            r"^\s*[+-]{1,3}\s+",  # diff lines
        ]
        for pat in leaks:
            self.assertIsNone(
                re.search(pat, out, re.MULTILINE),
                f"privacy leak — pattern {pat!r} matched:\n{out}",
            )

    def test_recent_field_lists_actual_logs(self) -> None:
        # Seed two logs, check they show up in the recent: list.
        from core import db  # noqa: E402
        with db.connect() as conn:
            for canonical in ("拿铁", "Vesper"):
                drink_id = conn.execute(
                    "SELECT id FROM drinks_catalog WHERE canonical_name = ?",
                    (canonical,),
                ).fetchone()["id"]
                conn.execute(
                    """
                    INSERT INTO drink_logs(drink_id, raw_input, logged_at,
                                           project_name, rarity)
                    VALUES (?, ?, datetime('now'), 'p', 'common')
                    """,
                    (drink_id, canonical),
                )
            conn.commit()
        out = self._run(["bartender"])
        # Both drinks should appear in the recent list.
        recent_match = re.search(r"recent: \[(.*?)\]", out)
        self.assertIsNotNone(recent_match, f"no recent list found:\n{out}")
        recent_str = recent_match.group(1)
        self.assertIn("拿铁", recent_str)
        self.assertIn("Vesper", recent_str)


if __name__ == "__main__":
    unittest.main()
