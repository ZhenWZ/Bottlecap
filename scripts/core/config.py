from __future__ import annotations

from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = PLUGIN_ROOT / "assets"
CATALOG_SEED = ASSETS_DIR / "catalog" / "default_drinks.json"
STICKERS_DIR = ASSETS_DIR / "stickers"

DATA_HOME = Path.home() / ".claude" / "plugins" / "bottlecap" / "data"
DB_PATH = DATA_HOME / "bottlecap.db"


def ensure_data_home() -> Path:
    DATA_HOME.mkdir(parents=True, exist_ok=True)
    return DATA_HOME
