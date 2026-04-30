"""Tests for the i18n layer + drink display-name resolution."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from core import catalog  # noqa: E402
from core import i18n  # noqa: E402


class LangDetectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self._saved = {
            k: os.environ.get(k)
            for k in ("BOTTLECAP_LANG", "LC_ALL", "LANG", "LANGUAGE")
        }
        for k in ("BOTTLECAP_LANG", "LC_ALL", "LANG", "LANGUAGE"):
            os.environ.pop(k, None)
        i18n.reset_cache()

    def tearDown(self) -> None:
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        i18n.reset_cache()

    def _detect(self) -> str:
        i18n.reset_cache()
        return i18n.current_lang()

    def test_zh_locale(self) -> None:
        os.environ["LANG"] = "zh_CN.UTF-8"
        self.assertEqual(self._detect(), "zh")

    def test_en_locale(self) -> None:
        os.environ["LANG"] = "en_US.UTF-8"
        self.assertEqual(self._detect(), "en")

    def test_empty_locale_falls_back_to_en(self) -> None:
        os.environ["LANG"] = ""
        self.assertEqual(self._detect(), "en")

    def test_override_beats_locale(self) -> None:
        os.environ["LANG"] = "zh_CN.UTF-8"
        os.environ["BOTTLECAP_LANG"] = "en"
        self.assertEqual(self._detect(), "en")

    def test_override_zh(self) -> None:
        os.environ["LANG"] = "en_US.UTF-8"
        os.environ["BOTTLECAP_LANG"] = "zh"
        self.assertEqual(self._detect(), "zh")


class FormatterTests(unittest.TestCase):
    def setUp(self) -> None:
        self._saved = os.environ.get("BOTTLECAP_LANG")
        i18n.reset_cache()

    def tearDown(self) -> None:
        if self._saved is None:
            os.environ.pop("BOTTLECAP_LANG", None)
        else:
            os.environ["BOTTLECAP_LANG"] = self._saved
        i18n.reset_cache()

    def test_t_en_substitution(self) -> None:
        os.environ["BOTTLECAP_LANG"] = "en"
        i18n.reset_cache()
        msg = i18n.t("sip.unknown", name="x", available="latte, americano")
        self.assertIn("Didn't recognize", msg)
        self.assertIn("\"x\"", msg)
        self.assertIn("latte, americano", msg)

    def test_t_zh_substitution(self) -> None:
        os.environ["BOTTLECAP_LANG"] = "zh"
        i18n.reset_cache()
        msg = i18n.t("sip.unknown", name="x", available="拿铁、美式")
        self.assertIn("没认出", msg)
        self.assertIn("「x」", msg)
        self.assertIn("拿铁、美式", msg)

    def test_missing_key_returns_key(self) -> None:
        self.assertEqual(i18n.t("nope.absent"), "nope.absent")


class DisplayNameTests(unittest.TestCase):
    def _drink(self, **overrides) -> catalog.Drink:
        defaults = dict(
            id=1,
            canonical_name="拿铁",
            category="coffee",
            aliases=["latte"],
            romanization="latte",
            display_en="Latte",
        )
        defaults.update(overrides)
        return catalog.Drink(**defaults)

    def test_zh_returns_canonical(self) -> None:
        self.assertEqual(catalog.display_name(self._drink(), "zh"), "拿铁")

    def test_en_prefers_display_en(self) -> None:
        self.assertEqual(catalog.display_name(self._drink(), "en"), "Latte")

    def test_en_falls_back_to_romanization_titlecase(self) -> None:
        d = self._drink(display_en=None, romanization="americano")
        self.assertEqual(catalog.display_name(d, "en"), "Americano")

    def test_en_final_fallback_to_canonical(self) -> None:
        d = self._drink(display_en=None, romanization=None, canonical_name="云南小粒")
        self.assertEqual(catalog.display_name(d, "en"), "云南小粒")

    def test_seed_table_loaded(self) -> None:
        table = catalog._seed_display_en()
        self.assertEqual(table.get("拿铁"), "Latte")
        self.assertEqual(table.get("美式"), "Americano")


class CmdSipSmokeTest(unittest.TestCase):
    """Run cmd_sip.py against a tmp DATA_HOME under each language and
    sanity-check the output."""

    def _run(self, lang: str) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            env = os.environ.copy()
            env["BOTTLECAP_DATA_HOME"] = tmp
            env["BOTTLECAP_LANG"] = lang
            result = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "cmd_sip.py"), "latte"],
                env=env,
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            return result.stdout

    def test_en_output_uses_english_drink_name(self) -> None:
        out = self._run("en")
        self.assertIn("Latte", out)
        self.assertIn("logged #", out)
        self.assertNotIn("拿铁", out)

    def test_zh_output_uses_chinese_drink_name(self) -> None:
        out = self._run("zh")
        self.assertIn("拿铁", out)
        self.assertIn("已记录 #", out)
        self.assertNotIn("Latte", out)


if __name__ == "__main__":
    unittest.main()
