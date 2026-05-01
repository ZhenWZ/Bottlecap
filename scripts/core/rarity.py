from __future__ import annotations

import functools
import json
from enum import Enum
from typing import Any, Iterable, Optional

from .catalog import Drink
from .config import LEGENDARY_COMBOS
from .context import Context


class Rarity(str, Enum):
    COMMON = "common"
    SILVER = "silver"
    GOLD = "gold"
    LIMITED = "limited"
    LEGENDARY = "legendary"


@functools.lru_cache(maxsize=1)
def _load_combos() -> list[dict[str, Any]]:
    """Load and validate legendary_combos.yaml. Cached so we don't re-read on
    every keystroke (statusline). Cache cleared automatically on process exit;
    edits to the YAML take effect on next process spawn."""
    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        return []
    try:
        text = LEGENDARY_COMBOS.read_text(encoding="utf-8")
    except OSError:
        return []
    try:
        data = yaml.safe_load(text) or []
    except yaml.YAMLError:
        return []
    if not isinstance(data, list):
        return []
    return [c for c in data if isinstance(c, dict) and isinstance(c.get("conditions"), dict)]


def _hour_in_range(hour: int, lo: int, hi: int) -> bool:
    """Range is [lo, hi). Values >= 24 wrap past midnight, e.g. [22, 26] is
    22:00–01:59 the next day. Useful for "Friday night" type combos."""
    if hi <= lo:
        return False
    if hi <= 24:
        return lo <= hour < hi
    return lo <= hour < 24 or 0 <= hour < (hi - 24)


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _drink_tags(drink: Drink) -> list[str]:
    # Drink dataclass doesn't carry tags directly today (Phase 0 schema fetch
    # didn't pull them); the column is in the DB but resolve() doesn't load
    # it. Return [] until we widen the resolver — combos using drink_tag will
    # simply not trigger.
    return []


def _matches_combo(combo: dict[str, Any], drink: Drink, ctx: Context) -> bool:
    cond = combo["conditions"]

    # weather_contains is reserved for Phase 3. Treat any combo that requires
    # it as non-matching for now so authors can future-proof YAML without
    # accidentally hard-failing legendary picks.
    if "weather_contains" in cond and not ctx.weather_summary:
        return False
    if "weather_contains" in cond:
        weather = (ctx.weather_summary or "").lower()
        if not any(str(w).lower() in weather for w in _as_list(cond["weather_contains"])):
            return False

    if "hour_between" in cond:
        rng = cond["hour_between"]
        if not (isinstance(rng, list) and len(rng) == 2 and _hour_in_range(ctx.hour, *rng)):
            return False

    if "weekday" in cond:
        wanted = {int(w) for w in _as_list(cond["weekday"])}
        if ctx.now.weekday() not in wanted:
            return False

    if "drink_category" in cond:
        cats = {str(c).lower() for c in _as_list(cond["drink_category"])}
        if drink.category.lower() not in cats:
            return False

    if "drink_tag" in cond:
        wanted_tags = {str(t).lower() for t in _as_list(cond["drink_tag"])}
        drink_tags = {t.lower() for t in _drink_tags(drink)}
        if not (wanted_tags & drink_tags):
            return False

    if "session_hours_min" in cond:
        if ctx.session_hours < float(cond["session_hours_min"]):
            return False

    return True


def matches_legendary_combo(drink: Drink, ctx: Context) -> Optional[str]:
    """Return the name of the matched combo (for surfacing in UI / footer) or
    None if no combo matched."""
    for combo in _load_combos():
        if _matches_combo(combo, drink, ctx):
            return str(combo.get("name", "Legendary"))
    return None


def matches_limited(drink: Drink, ctx: Context) -> bool:
    """Phase 1 placeholder: limited cards trigger off recent-history signals
    (streaks, project soulmates, festivals). Those signals require the
    Context to carry pre-computed counters which the recall layer will fill
    in Phase 2. Until then, limited is reserved."""
    return False


def compute_rarity(drink: Drink, ctx: Context) -> Rarity:
    """Priority ladder per SPEC §8.2. First match wins."""
    if matches_legendary_combo(drink, ctx) is not None:
        return Rarity.LEGENDARY
    if matches_limited(drink, ctx):
        return Rarity.LIMITED
    hour = ctx.hour
    if 3 <= hour < 5:
        return Rarity.GOLD
    if hour >= 23 or ctx.session_hours >= 4:
        return Rarity.SILVER
    return Rarity.COMMON


def reset_combo_cache() -> None:
    """Test hook — clears the combo cache so YAML edits take effect."""
    _load_combos.cache_clear()
