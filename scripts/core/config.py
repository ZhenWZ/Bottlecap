from __future__ import annotations

import os
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = PLUGIN_ROOT / "assets"
CATALOG_SEED = ASSETS_DIR / "catalog" / "default_drinks.json"
STICKERS_DIR = ASSETS_DIR / "stickers"
YEAR_HIGHLIGHTS = ASSETS_DIR / "year_highlights.yaml"
LEGENDARY_COMBOS = ASSETS_DIR / "legendary_combos.yaml"

# Tests / sandboxed runs override DATA_HOME via $BOTTLECAP_DATA_HOME so they
# don't clobber the user's real bottlecap.db.
_override = os.environ.get("BOTTLECAP_DATA_HOME")
DATA_HOME = (
    Path(_override).expanduser()
    if _override
    else Path.home() / ".claude" / "plugins" / "bottlecap" / "data"
)
DB_PATH = DATA_HOME / "bottlecap.db"


def ensure_data_home() -> Path:
    DATA_HOME.mkdir(parents=True, exist_ok=True)
    return DATA_HOME
