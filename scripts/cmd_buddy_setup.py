#!/usr/bin/env python3
"""/sip-buddy-setup — wire bottlecap's statusline into ~/.claude/settings.json.

Plugins can't ship a statusline directly (Claude Code's plugin manifest doesn't
expose `statusLine`). The community pattern is a one-shot setup command that
edits the user's settings.json. We follow claude-hud:setup's lead.

Modes:
  install (default)   write statusLine if absent / exit 4 (conflict) if foreign,
                      so the slash command can prompt the user via AskUserQuestion
  --force             overwrite an existing foreign statusline (no upstream stash)
  --wrap              run alongside an existing statusline (claude-hud, etc.):
                      stash its command, install ours, render buddy on the right
  --remove            uninstall. If we wrapped a foreign command, restore it.

Exit codes:
  0   ok
  1   benign error (no upstream to remove, foreign on remove, etc.)
  2   usage error
  3   settings.json not valid JSON
  4   conflict: a foreign statusLine exists; caller should ask the user how
      to handle it (overwrite / wrap / cancel) and re-invoke with --force or
      --wrap accordingly
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import db  # noqa: E402
from core.config import PLUGIN_ROOT  # noqa: E402
from core.i18n import t  # noqa: E402

SETTINGS_PATH = Path.home() / ".claude" / "settings.json"
STATUSLINE_SCRIPT = PLUGIN_ROOT / "scripts" / "statusline.py"


def _statusline_block() -> dict:
    return {
        "type": "command",
        "command": f'python3 "{STATUSLINE_SCRIPT}"',
        "padding": 0,
    }


def _backup(path: Path) -> Path:
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    bak = path.with_suffix(path.suffix + f".bak.bottlecap-{ts}")
    shutil.copy2(path, bak)
    return bak


def _load(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(t("setup.invalid_json", path=path, err=e), file=sys.stderr)
        sys.exit(3)


def _save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _is_ours(sl: dict | None) -> bool:
    if not isinstance(sl, dict):
        return False
    return str(STATUSLINE_SCRIPT) in str(sl.get("command", ""))


def _set_upstream(cmd: str | None) -> None:
    with db.connect() as conn:
        if cmd is None:
            conn.execute("DELETE FROM meta WHERE key='upstream_statusline_cmd'")
            conn.commit()
        else:
            db.set_meta(conn, "upstream_statusline_cmd", cmd)


def _get_upstream() -> str | None:
    with db.connect() as conn:
        return db.get_meta(conn, "upstream_statusline_cmd")


def _set_wrap_priority(priority: str | None) -> None:
    """Persist meta.wrap_priority. Valid values: 'buddy', 'hud', or None to
    clear (defaults back to 'buddy' at read time)."""
    with db.connect() as conn:
        if priority is None:
            conn.execute("DELETE FROM meta WHERE key='wrap_priority'")
            conn.commit()
        else:
            db.set_meta(conn, "wrap_priority", priority)


def install(force: bool = False) -> int:
    data = _load(SETTINGS_PATH)
    existing = data.get("statusLine")

    if _is_ours(existing):
        data["statusLine"] = _statusline_block()
        if SETTINGS_PATH.exists():
            _backup(SETTINGS_PATH)
        _save(SETTINGS_PATH, data)
        print(t("setup.updated", path=STATUSLINE_SCRIPT))
        return 0

    if existing and not force:
        # Signal a conflict to the caller (the slash command markdown turns
        # this into a 3-choice AskUserQuestion: overwrite / wrap / cancel).
        # These two lines are a machine-readable protocol — keep them English
        # so the .md handler doesn't have to localize its parser.
        print("CONFLICT: existing statusLine detected")
        print("EXISTING: " + json.dumps(existing, ensure_ascii=False))
        return 4

    if SETTINGS_PATH.exists():
        bak = _backup(SETTINGS_PATH)
        print(t("setup.backup", path=bak))
    data["statusLine"] = _statusline_block()
    # Force-overwrite must not leave a stale upstream from a prior --wrap.
    if force:
        _set_upstream(None)
    _save(SETTINGS_PATH, data)
    if existing and force:
        print(t("setup.overwritten", path=SETTINGS_PATH))
    else:
        print(t("setup.installed", path=SETTINGS_PATH))
    print(t("setup.next_step"))
    return 0


def wrap(priority: str | None = None) -> int:
    data = _load(SETTINGS_PATH)
    existing = data.get("statusLine")

    if _is_ours(existing):
        upstream = _get_upstream()
        if upstream:
            short = upstream if len(upstream) <= 80 else upstream[:80] + "…"
            print(t("setup.already_wrap", upstream=short))
        else:
            print(t("setup.already_ours"))
        if priority in ("buddy", "hud"):
            _set_wrap_priority(priority)
        return 0

    if not existing or not isinstance(existing, dict) or not existing.get("command"):
        print(t("setup.no_existing_to_wrap"))
        return 1

    upstream_cmd = existing["command"]
    _set_upstream(upstream_cmd)
    if priority in ("buddy", "hud"):
        _set_wrap_priority(priority)

    if SETTINGS_PATH.exists():
        bak = _backup(SETTINGS_PATH)
        print(t("setup.backup", path=bak))
    data["statusLine"] = _statusline_block()
    _save(SETTINGS_PATH, data)
    short = upstream_cmd if len(upstream_cmd) <= 80 else upstream_cmd[:77] + "…"
    print(t("setup.wrapped"))
    print(t("setup.wrapped_upstream", cmd=short))
    print(t("setup.wrapped_bc", path=STATUSLINE_SCRIPT))
    print(t("setup.wrapped_next"))
    return 0


def remove() -> int:
    if not SETTINGS_PATH.exists():
        print(t("setup.no_settings", path=SETTINGS_PATH))
        _set_upstream(None)
        _set_wrap_priority(None)
        return 0
    data = _load(SETTINGS_PATH)
    sl = data.get("statusLine")
    if not _is_ours(sl):
        print(t("setup.foreign_no_action"))
        if sl:
            print(t("setup.foreign_current", json=json.dumps(sl, ensure_ascii=False)))
        return 1

    bak = _backup(SETTINGS_PATH)
    upstream = _get_upstream()
    if upstream:
        # Restore the wrapped statusline.
        data["statusLine"] = {
            "type": "command",
            "command": upstream,
            "padding": 0,
        }
        _save(SETTINGS_PATH, data)
        _set_upstream(None)
        _set_wrap_priority(None)
        print(t("setup.restored", bak=bak))
    else:
        data.pop("statusLine", None)
        _save(SETTINGS_PATH, data)
        _set_wrap_priority(None)
        print(t("setup.removed", bak=bak))
    return 0


def _parse_args(argv: list[str]) -> tuple[str, str | None]:
    """Returns (mode, priority). mode ∈ {install, force, wrap, remove,
    usage}; priority is 'buddy', 'hud', or None."""
    mode: str | None = None
    priority: str | None = None
    for a in argv:
        s = a.strip().lower()
        if s in ("--remove", "remove", "uninstall"):
            mode = "remove"
        elif s in ("--wrap", "wrap"):
            mode = "wrap"
        elif s in ("--force", "force", "--overwrite"):
            mode = "force"
        elif s in ("", "install", "--install"):
            if mode is None:
                mode = "install"
        elif s.startswith("--wrap-priority="):
            value = s.split("=", 1)[1].strip()
            if value in ("buddy", "hud"):
                priority = value
            else:
                return "usage", None
        elif s in ("--wrap-priority",):
            # Bare flag without a value — usage error.
            return "usage", None
        else:
            return "usage", None
    return (mode or "install"), priority


def main(argv: list[str]) -> int:
    mode, priority = _parse_args(argv)
    if mode == "usage":
        print(t("setup.usage"), file=sys.stderr)
        return 2
    if mode == "remove":
        return remove()
    if mode == "wrap":
        return wrap(priority=priority)
    if mode == "force":
        return install(force=True)
    if mode == "install":
        return install(force=False)
    print(t("setup.usage"), file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
