#!/usr/bin/env python3
"""/sip-buddy-setup — wire bottlecap's statusline into ~/.claude/settings.json.

Plugins can't ship a statusline directly (Claude Code's plugin manifest doesn't
expose `statusLine`). The community pattern is a one-shot setup command that
edits the user's settings.json. We follow claude-hud:setup's lead.

Modes:
  install (default)   write statusLine if absent / refuse if foreign
  --wrap              run alongside an existing statusline (claude-hud, etc.):
                      stash its command, install ours, render buddy on the right
  --remove            uninstall. If we wrapped a foreign command, restore it.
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
        print(f"⚠️  {path} 不是合法 JSON: {e}", file=sys.stderr)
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


def install() -> int:
    data = _load(SETTINGS_PATH)
    existing = data.get("statusLine")

    if _is_ours(existing):
        data["statusLine"] = _statusline_block()
        if SETTINGS_PATH.exists():
            _backup(SETTINGS_PATH)
        _save(SETTINGS_PATH, data)
        print(f"✓ buddy statusline 已更新（指向 {STATUSLINE_SCRIPT}）")
        return 0

    if existing:
        print("⚠️  已检测到现有 statusLine 配置：")
        print("    " + json.dumps(existing, ensure_ascii=False))
        print("    bottlecap 不会自动覆盖。可选：")
        print("    1) /sip-buddy-setup --wrap   # 把它放在左边，buddy 在右边")
        print("    2) 删除现有 statusLine 后再跑 /sip-buddy-setup")
        return 1

    if SETTINGS_PATH.exists():
        bak = _backup(SETTINGS_PATH)
        print(f"  备份: {bak}")
    data["statusLine"] = _statusline_block()
    _save(SETTINGS_PATH, data)
    print(f"✓ buddy statusline 已写入 {SETTINGS_PATH}")
    print("  下一步: 运行 /sip-buddy on 打开 buddy，然后 /reload-plugins 或重启 Claude Code")
    return 0


def wrap() -> int:
    data = _load(SETTINGS_PATH)
    existing = data.get("statusLine")

    if _is_ours(existing):
        upstream = _get_upstream()
        if upstream:
            print(f"✓ 已经在 wrap 模式（upstream: {upstream[:80]}{'…' if len(upstream) > 80 else ''}）")
        else:
            print("✓ 已经是 bottlecap 的 statusline，没有上游需要 wrap")
        return 0

    if not existing or not isinstance(existing, dict) or not existing.get("command"):
        print("没找到现有 statusLine，没什么可 wrap 的。直接跑 /sip-buddy-setup 即可。")
        return 1

    upstream_cmd = existing["command"]
    _set_upstream(upstream_cmd)

    if SETTINGS_PATH.exists():
        bak = _backup(SETTINGS_PATH)
        print(f"  备份: {bak}")
    data["statusLine"] = _statusline_block()
    _save(SETTINGS_PATH, data)
    short = upstream_cmd if len(upstream_cmd) <= 80 else upstream_cmd[:77] + "…"
    print(f"✓ 已 wrap 现有 statusline")
    print(f"  upstream: {short}")
    print(f"  bottlecap statusline: {STATUSLINE_SCRIPT}")
    print("  下一步: /sip-buddy on，然后 /reload-plugins 或重启 Claude Code")
    return 0


def remove() -> int:
    if not SETTINGS_PATH.exists():
        print(f"  {SETTINGS_PATH} 不存在 — 没有要移除的内容")
        _set_upstream(None)
        return 0
    data = _load(SETTINGS_PATH)
    sl = data.get("statusLine")
    if not _is_ours(sl):
        print("⚠️  当前 statusLine 不是 bottlecap 的，不动")
        if sl:
            print("    现状: " + json.dumps(sl, ensure_ascii=False))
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
        print(f"✓ 已恢复原 statusLine（备份: {bak}）")
    else:
        data.pop("statusLine", None)
        _save(SETTINGS_PATH, data)
        print(f"✓ 已移除 buddy statusline（备份: {bak}）")
    return 0


def main(argv: list[str]) -> int:
    arg = (argv[0] if argv else "").strip().lower()
    if arg in ("--remove", "remove", "uninstall"):
        return remove()
    if arg in ("--wrap", "wrap"):
        return wrap()
    if arg in ("", "install", "--install"):
        return install()
    print("用法: /sip-buddy-setup [--wrap | --remove]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
