from __future__ import annotations

from enum import Enum

from .catalog import Drink
from .context import Context


class Rarity(str, Enum):
    COMMON = "common"
    SILVER = "silver"
    GOLD = "gold"
    LIMITED = "limited"
    LEGENDARY = "legendary"


def compute_rarity(drink: Drink, ctx: Context) -> Rarity:
    """Phase 0: hour-only ladder. Phase 1+ wires legendary combos & limited cards.

    Priority order is fixed so future additions just slot in above the time-of-day rules.
    """
    hour = ctx.hour
    if 3 <= hour < 5:
        return Rarity.GOLD
    if hour >= 23 or ctx.session_hours >= 4:
        return Rarity.SILVER
    return Rarity.COMMON
