"""Snapshot tests for core/render.py — covers card + buddy ANSI output.

SPEC §14.5 calls these out specifically: "渲染相关用 snapshot test."

How it works:
- Each test computes the rendered ANSI string and compares against a frozen
  snapshot file under `tests/snapshots/`. First run (or any time you set
  `BOTTLECAP_UPDATE_SNAPSHOTS=1`) regenerates the snapshot files.
- Snapshots are plain text containing ANSI escape sequences exactly as the
  renderer emits them. They're stable because the inputs (sticker file +
  the dataclasses below) are deterministic.

Why this layer matters: the render code mixes truecolor ANSI, half-block
characters, CJK/emoji width math, and rarity borders. Pure-function unit
tests can't catch a subtle off-by-one in the ANSI sequence or a width-
miscount that ships a misaligned card. Snapshots flag any byte change.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
SNAPSHOTS_DIR = Path(__file__).resolve().parent / "snapshots"
STICKER = REPO_ROOT / "assets" / "stickers" / "common" / "latte.png"

sys.path.insert(0, str(SCRIPTS_DIR))


def _assert_snapshot(test: unittest.TestCase, name: str, actual: str) -> None:
    """Compare `actual` to `tests/snapshots/<name>.txt`. With
    `BOTTLECAP_UPDATE_SNAPSHOTS=1`, write/overwrite the file instead."""
    SNAPSHOTS_DIR.mkdir(exist_ok=True)
    path = SNAPSHOTS_DIR / f"{name}.txt"
    if os.environ.get("BOTTLECAP_UPDATE_SNAPSHOTS") == "1" or not path.exists():
        path.write_text(actual, encoding="utf-8")
        return
    expected = path.read_text(encoding="utf-8")
    if actual != expected:
        # Show a short prefix of the diff so the failure is actionable.
        for i, (a, b) in enumerate(zip(actual, expected)):
            if a != b:
                head = max(0, i - 10)
                tail_a = actual[i:i + 30]
                tail_b = expected[i:i + 30]
                test.fail(
                    f"snapshot drift at byte {i} of {path.name}\n"
                    f"  actual:   ...{actual[head:i]!r} | {tail_a!r}\n"
                    f"  expected: ...{expected[head:i]!r} | {tail_b!r}\n"
                    "  rerun with BOTTLECAP_UPDATE_SNAPSHOTS=1 to refresh."
                )
        # Different lengths → fall through to the equality assertion.
        test.assertEqual(actual, expected)


class CardSnapshotTests(unittest.TestCase):
    """`render.render_card` outputs the bordered pixel art + footer line.
    Border style varies by rarity; we snapshot one per rarity."""

    @classmethod
    def setUpClass(cls) -> None:
        if not STICKER.exists():
            raise unittest.SkipTest(f"sticker missing: {STICKER}")
        from core import render  # noqa: E402
        from core.rarity import Rarity  # noqa: E402
        cls.render = render
        cls.Rarity = Rarity

    def _render(self, rarity_name: str) -> str:
        return self.render.render_card(
            STICKER,
            self.Rarity(rarity_name),
            drink_name="Latte",
            category="coffee",
            when="14:32",
            project_label="bottlecap@main",
        )

    def test_common_card(self) -> None:
        _assert_snapshot(self, "card_common_latte", self._render("common"))

    def test_silver_card(self) -> None:
        _assert_snapshot(self, "card_silver_latte", self._render("silver"))

    def test_gold_card(self) -> None:
        _assert_snapshot(self, "card_gold_latte", self._render("gold"))

    def test_legendary_card(self) -> None:
        _assert_snapshot(self, "card_legendary_latte", self._render("legendary"))


class BuddySnapshotTests(unittest.TestCase):
    """`render.render_buddy` emits the multi-row block that the statusline's
    `_combine` consumes. Snapshot the whole block — every byte matters."""

    @classmethod
    def setUpClass(cls) -> None:
        if not STICKER.exists():
            raise unittest.SkipTest(f"sticker missing: {STICKER}")
        from core import render  # noqa: E402
        from core.rarity import Rarity  # noqa: E402
        cls.render = render
        cls.Rarity = Rarity

    def test_common_buddy(self) -> None:
        out = self.render.render_buddy(
            STICKER,
            self.Rarity("common"),
            drink_name="Latte",
            category="coffee",
            when="14:32",
        )
        _assert_snapshot(self, "buddy_common_latte", out)

    def test_chinese_drink_name_alignment(self) -> None:
        """Wide-char (CJK) drink name exercises `_strip_ansi_len` /
        `_char_width`. A single-char width miscount shifts every row right."""
        out = self.render.render_buddy(
            STICKER,
            self.Rarity("common"),
            drink_name="拿铁",
            category="coffee",
            when="14:32",
        )
        _assert_snapshot(self, "buddy_common_chinese", out)


if __name__ == "__main__":
    unittest.main()
