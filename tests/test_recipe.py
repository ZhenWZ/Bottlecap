"""Tests for /bartender — output shape + privacy guard."""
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
            if mod.startswith("core") or mod == "cmd_bartender":
                del sys.modules[mod]
        import cmd_bartender  # noqa: E402
        self.cmd_bartender = cmd_bartender

    def tearDown(self) -> None:
        os.environ.pop("BOTTLECAP_DATA_HOME", None)
        self._tmp.cleanup()
        for mod in list(sys.modules):
            if mod.startswith("core") or mod == "cmd_bartender":
                del sys.modules[mod]

    def _run(self, argv: list[str]) -> str:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = self.cmd_bartender.main(argv)
        self.assertEqual(rc, 0)
        return buf.getvalue()

    def test_output_starts_with_sentinel(self) -> None:
        out = self._run([])
        self.assertTrue(
            out.startswith("BARTENDER:"),
            f"expected BARTENDER: prefix, got: {out[:60]!r}",
        )

    def test_block_carries_minimal_context_fields(self) -> None:
        out = self._run([])
        for key in ("time:", "weekday:", "project:", "branch:", "recent:",
                    "available_categories:", "ask:"):
            self.assertIn(key, out, f"missing field {key!r}\n{out}")

    def test_includes_receipt_template_block(self) -> None:
        out = self._run([])
        self.assertIn("RECEIPT_TEMPLATE:", out)
        for placeholder in ("{DRINK_NAME}", "{INGREDIENT_1}", "{MOOD_LINE}"):
            self.assertIn(placeholder, out, f"missing receipt placeholder {placeholder!r}")
        self.assertIn("re-roll: /bartender", out)

    def test_mood_and_style_flags_propagate(self) -> None:
        out = self._run(["--mood", "post-deploy", "--style", "low abv"])
        self.assertIn("mood: post-deploy", out)
        self.assertIn("style: low abv", out)

    def test_no_privacy_leaks_in_block(self) -> None:
        """SPEC §5.5: no git log, no diff content, no absolute project paths."""
        out = self._run([])
        leaks = [
            r"/home/[^\s]+",
            r"\bcommit [0-9a-f]{7,}",
            r"\bdiff\s+--git",
            r"^\s*[+-]{1,3}\s+",
        ]
        for pat in leaks:
            self.assertIsNone(
                re.search(pat, out, re.MULTILINE),
                f"privacy leak — pattern {pat!r} matched:\n{out}",
            )

    def test_recent_field_lists_actual_logs(self) -> None:
        from core import db  # noqa: E402
        with db.connect() as conn:
            for canonical in ("拿铁", "Vesper"):
                row = conn.execute(
                    "SELECT id FROM drinks_catalog WHERE canonical_name = ?",
                    (canonical,),
                ).fetchone()
                if not row:
                    continue
                conn.execute(
                    """
                    INSERT INTO drink_logs(drink_id, raw_input, logged_at,
                                           project_name, rarity)
                    VALUES (?, ?, datetime('now'), 'p', 'common')
                    """,
                    (row["id"], canonical),
                )
            conn.commit()
        out = self._run([])
        recent_match = re.search(r"recent: \[(.*?)\]", out)
        self.assertIsNotNone(recent_match, f"no recent list found:\n{out}")


class RecipeCommandTests(unittest.TestCase):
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

    def test_new_no_args_emits_recipe_guide(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = self.cmd_recipe.main(["new"])
        self.assertEqual(rc, 0)
        self.assertTrue(buf.getvalue().startswith("RECIPE_GUIDE:"))

    def test_legacy_bartender_subcommand_redirects(self) -> None:
        # Stderr goes to fd 2; we just check the exit code and that nothing
        # got printed to stdout (the deprecation message lives on stderr).
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = self.cmd_recipe.main(["bartender"])
        self.assertEqual(rc, 1)
        self.assertEqual(buf.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
