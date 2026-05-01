"""Tiny i18n string table — no gettext / no extra deps (SPEC §12).

Detection order (first hit wins):
  1. ``BOTTLECAP_LANG=en|zh`` env override (testing / explicit user pref).
  2. ``LC_ALL`` / ``LANG`` / ``LANGUAGE`` env (matches what users intuit when
     they run ``LANG=zh_CN.UTF-8 …`` — env wins over the process-wide
     ``setlocale`` snapshot, which CPython inherits at startup and doesn't
     re-read on env mutation).
  3. ``locale.getlocale()[0]`` as a last resort.
  4. Fallback: English.

Anything starting with ``zh`` (zh, zh_CN, zh_TW, zh-Hans, ...) → Chinese; everything
else → English.

Rarity labels (``COMMON`` / ``SILVER`` / ``GOLD`` / ``LIMITED`` / ``LEGENDARY``)
are intentionally **not** localized — they're treated as the card's "stamp" and
stay uppercase English in both modes, the same way TCG rarities do.
"""
from __future__ import annotations

import functools
import locale
import os
from typing import Literal

Lang = Literal["en", "zh"]


@functools.lru_cache(maxsize=1)
def current_lang() -> Lang:
    override = os.environ.get("BOTTLECAP_LANG", "").strip().lower()
    if override in ("en", "zh"):
        return override  # type: ignore[return-value]

    candidate = (
        os.environ.get("LC_ALL")
        or os.environ.get("LANG")
        or os.environ.get("LANGUAGE")
        or ""
    )
    if not candidate:
        try:
            candidate = locale.getlocale()[0] or ""
        except Exception:
            candidate = ""

    return "zh" if candidate.lower().startswith("zh") else "en"


def reset_cache() -> None:
    """Test hook — clears the lru_cache so monkeypatched env vars take effect."""
    current_lang.cache_clear()


# ---- Message table ----------------------------------------------------------
# Keep keys grouped by the script that emits them. When adding a new string,
# define it here first; do not inline literals at the call site.
MESSAGES: dict[str, dict[Lang, str]] = {
    # cmd_sip.py
    "sip.usage": {
        "en": "Usage: /sip <drink> [note...]",
        "zh": "用法: /sip <饮料名> [备注…]",
    },
    "sip.unknown": {
        "en": "Didn't recognize \"{name}\". Try the canonical name, or add it via /sip-recipe new.",
        "zh": "没认出「{name}」。换个常见叫法，或用 /sip-recipe new 自定义一个。",
    },
    "sip.confirm": {
        "en": "Did you mean \"{candidate}\" (score {score})? Run /sip {candidate} to log it.",
        "zh": "你是想说「{candidate}」吗（相似度 {score}）？回 /sip {candidate} 即可记录。",
    },
    "sip.learned_alias": {
        "en": "  └─ learned \"{alias}\" as a new way to spell {canonical}",
        "zh": "  └─ 已记下「{alias}」作为{canonical}的新叫法",
    },

    # cmd_today.py
    "today.usage": {
        "en": "Usage: /sip-today",
        "zh": "用法: /sip-today",
    },
    "today.empty": {
        "en": "No sips logged on {date}.",
        "zh": "{date} 还没有打卡。",
    },
    "today.header": {
        "en": "Today ({date}) · {count} sip(s)",
        "zh": "今日（{date}）· 共 {count} 杯",
    },

    # cmd_month.py
    "month.usage": {
        "en": "Usage: /sip-month [YYYY-MM]   (defaults to last month)",
        "zh": "用法: /sip-month [YYYY-MM]   （默认上月）",
    },
    "month.bad_arg": {
        "en": "Bad month argument: {err}",
        "zh": "月份参数错误: {err}",
    },
    "month.empty": {
        "en": "No sips logged in {year}-{month:02d}.",
        "zh": "{year}-{month:02d} 没有打卡记录。",
    },
    "month.header": {
        "en": "{year}-{month:02d} · {count} sip(s)",
        "zh": "{year}-{month:02d} · 共 {count} 杯",
    },
    "month.top_drinks_label": {
        "en": "  top drinks:",
        "zh": "  常喝:",
    },
    "month.by_category_label": {
        "en": "  by category:",
        "zh": "  按类别:",
    },
    "month.by_rarity_label": {
        "en": "  rarities: {summary}",
        "zh": "  稀有度: {summary}",
    },
    "month.soulmate": {
        "en": "  soulmate pair: {drink} × {project} · {count} sip(s)",
        "zh": "  灵魂搭子: {drink} × {project} · {count} 杯",
    },
    "month.latest": {
        "en": "  latest: {when}  {drink} · {rarity} · {project}",
        "zh": "  最近一杯: {when}  {drink} · {rarity} · {project}",
    },
    "month.cleansed": {
        "en": "  clean days: {days}",
        "zh": "  清醒日: {days}",
    },

    # cmd_recipe.py
    "recipe.usage": {
        "en": (
            "Usage:\n"
            "  /sip-recipe <name>\n"
            "  /sip-recipe new <name> --category <cat> "
            "[--alias A]... [--ingredient I]... [--notes N] [--tag T]... [--drink]\n"
            "  /sip-recipe list"
        ),
        "zh": (
            "用法:\n"
            "  /sip-recipe <名字>\n"
            "  /sip-recipe new <名字> --category <类别> "
            "[--alias 别名]… [--ingredient 配料]… [--notes 备注] [--tag 标签]… [--drink]\n"
            "  /sip-recipe list"
        ),
    },
    "recipe.unknown": {
        "en": "Didn't recognize \"{name}\". Try /sip-recipe list to see custom recipes.",
        "zh": "没认出「{name}」。试试 /sip-recipe list 看看自定义配方。",
    },
    "recipe.confirm": {
        "en": "Did you mean \"{candidate}\" (score {score})? Run /sip-recipe {candidate}.",
        "zh": "你是想说「{candidate}」吗（相似度 {score}）？回 /sip-recipe {candidate} 即可。",
    },
    "recipe.header": {
        "en": "{name} · {category}",
        "zh": "{name} · {category}",
    },
    "recipe.aliases": {
        "en": "  aliases: {aliases}",
        "zh": "  别名: {aliases}",
    },
    "recipe.notes": {
        "en": "  notes: {notes}",
        "zh": "  备注: {notes}",
    },
    "recipe.no_recipe": {
        "en": "  (no recipe stored — built-in catalog entry)",
        "zh": "  （没有配方 — 预置饮料）",
    },
    "recipe.bad_category": {
        "en": "Invalid --category {category!r}. Valid: {valid}",
        "zh": "--category {category!r} 不合法。可选: {valid}",
    },
    "recipe.created": {
        "en": "✓ saved custom drink \"{name}\" [{category}]",
        "zh": "✓ 已保存自定义饮料「{name}」[{category}]",
    },
    "recipe.create_failed": {
        "en": "Could not save \"{name}\".",
        "zh": "保存「{name}」失败。",
    },
    "recipe.list_empty": {
        "en": "No custom recipes yet — create one with /sip-recipe new.",
        "zh": "还没有自定义配方 — 用 /sip-recipe new 创建一个。",
    },
    "recipe.list_header": {
        "en": "Custom recipes ({count}):",
        "zh": "自定义配方（{count}）:",
    },
    "sip.no_sticker": {
        "en": "Sticker asset missing — run scripts/_gen_phase0_sticker.py first.",
        "zh": "缺少贴纸资源，先跑 scripts/_gen_phase0_sticker.py 生成。",
    },
    "sip.logged_footer": {
        "en": "  └─ logged #{id}",
        "zh": "  └─ 已记录 #{id}",
    },

    # cmd_buddy.py
    "buddy.usage": {
        "en": "Usage: /sip-buddy on|off|toggle|status",
        "zh": "用法: /sip-buddy on|off|toggle|status",
    },
    "buddy.status_line": {
        "en": "buddy: {state}",
        "zh": "buddy: {state}",
    },
    "buddy.no_change": {
        "en": "buddy is already {state} (no change)",
        "zh": "buddy 已经是 {state}（无变化）",
    },
    "buddy.changed": {
        "en": "buddy → {state}{suffix}",
        "zh": "buddy → {state}{suffix}",
    },
    "buddy.refresh_hint": {
        "en": " — press any key to refresh the statusline",
        "zh": " — 按任意键 statusline 会刷新",
    },
    "buddy.latest": {
        "en": "  latest sip: {name} · {rarity} · {when} · {project}",
        "zh": "  最近一杯: {name} · {rarity} · {when} · {project}",
    },
    "buddy.no_logs": {
        "en": "  no logs yet — try /bottlecap:sip {example}",
        "zh": "  还没有打卡记录 — 试试 /bottlecap:sip {example}",
    },
    "buddy.statusline_hint": {
        "en": "  hint: statusline isn't wired up yet — run /sip-buddy-setup once.",
        "zh": "  提示: 还没接 statusline，运行 /sip-buddy-setup 一次性配置。",
    },
    "buddy.empty_hint": {
        "en": "🍾  bottlecap ready — try /bottlecap:sip <drink>",
        "zh": "🍾  bottlecap 已就绪 — 试试 /bottlecap:sip <饮料>",
    },
    "buddy.logged_at": {
        "en": "logged {time}",
        "zh": "记录 {time}",
    },

    # cmd_buddy_setup.py
    "setup.invalid_json": {
        "en": "⚠️  {path} is not valid JSON: {err}",
        "zh": "⚠️  {path} 不是合法 JSON: {err}",
    },
    "setup.updated": {
        "en": "✓ buddy statusline updated (points at {path})",
        "zh": "✓ buddy statusline 已更新（指向 {path}）",
    },
    "setup.backup": {
        "en": "  backup: {path}",
        "zh": "  备份: {path}",
    },
    "setup.overwritten": {
        "en": "✓ overwrote existing statusLine, wrote buddy to {path}",
        "zh": "✓ 已覆盖原 statusLine，写入 buddy 到 {path}",
    },
    "setup.installed": {
        "en": "✓ buddy statusline written to {path}",
        "zh": "✓ buddy statusline 已写入 {path}",
    },
    "setup.next_step": {
        "en": "  next: run /sip-buddy on, then /reload-plugins or restart Claude Code",
        "zh": "  下一步: 运行 /sip-buddy on 打开 buddy，然后 /reload-plugins 或重启 Claude Code",
    },
    "setup.already_wrap": {
        "en": "✓ already in wrap mode (upstream: {upstream})",
        "zh": "✓ 已经在 wrap 模式（upstream: {upstream}）",
    },
    "setup.already_ours": {
        "en": "✓ already bottlecap's statusline; nothing upstream to wrap",
        "zh": "✓ 已经是 bottlecap 的 statusline，没有上游需要 wrap",
    },
    "setup.no_existing_to_wrap": {
        "en": "No existing statusLine found — nothing to wrap. Run /sip-buddy-setup directly.",
        "zh": "没找到现有 statusLine，没什么可 wrap 的。直接跑 /sip-buddy-setup 即可。",
    },
    "setup.wrapped": {
        "en": "✓ wrapped existing statusline",
        "zh": "✓ 已 wrap 现有 statusline",
    },
    "setup.wrapped_upstream": {
        "en": "  upstream: {cmd}",
        "zh": "  upstream: {cmd}",
    },
    "setup.wrapped_bc": {
        "en": "  bottlecap statusline: {path}",
        "zh": "  bottlecap statusline: {path}",
    },
    "setup.wrapped_next": {
        "en": "  next: /sip-buddy on, then /reload-plugins or restart Claude Code",
        "zh": "  下一步: /sip-buddy on，然后 /reload-plugins 或重启 Claude Code",
    },
    "setup.no_settings": {
        "en": "  {path} doesn't exist — nothing to remove",
        "zh": "  {path} 不存在 — 没有要移除的内容",
    },
    "setup.foreign_no_action": {
        "en": "⚠️  current statusLine isn't bottlecap's; leaving it alone",
        "zh": "⚠️  当前 statusLine 不是 bottlecap 的，不动",
    },
    "setup.foreign_current": {
        "en": "    current: {json}",
        "zh": "    现状: {json}",
    },
    "setup.restored": {
        "en": "✓ restored original statusLine (backup: {bak})",
        "zh": "✓ 已恢复原 statusLine（备份: {bak}）",
    },
    "setup.removed": {
        "en": "✓ removed buddy statusline (backup: {bak})",
        "zh": "✓ 已移除 buddy statusline（备份: {bak}）",
    },
    "setup.usage": {
        "en": "Usage: /sip-buddy-setup [--wrap [--wrap-priority=buddy|hud] | --force | --remove]",
        "zh": "用法: /sip-buddy-setup [--wrap [--wrap-priority=buddy|hud] | --force | --remove]",
    },
    "setup.wrap_priority_set": {
        "en": "  wrap priority: {priority} (when terminal is too narrow, {behavior})",
        "zh": "  wrap 优先级: {priority}（终端过窄时{behavior}）",
    },

    # cmd_recipe.py
    "recipe.bartender_moved": {
        "en": "bartender moved to its own command — try /bartender",
        "zh": "bartender 已独立为单独命令 — 请使用 /bartender",
    },

    # cmd_today.py — caption phrases. Pick is deterministic by log_id, so
    # captions stay stable across re-renders of the same data.
    "today.cap.morning_1":      {"en": "the day starts here.",                       "zh": "一天就从这一杯开始。"},
    "today.cap.morning_2":      {"en": "first warmth, first commit.",                 "zh": "第一缕热气，第一次提交。"},
    "today.cap.afternoon_1":    {"en": "the slump found its cure.",                   "zh": "下午的困意被它治好了。"},
    "today.cap.afternoon_2":    {"en": "halfway through, a small reward.",            "zh": "走到一半，给自己一点奖励。"},
    "today.cap.evening_1":      {"en": "the screen dims, the cup stays.",             "zh": "屏幕变暗了，杯子还在。"},
    "today.cap.evening_2":      {"en": "almost time to call it a day.",               "zh": "差不多该收工了。"},
    "today.cap.silver_1":       {"en": "still going. one more lap.",                  "zh": "还在写。再来一轮。"},
    "today.cap.silver_2":       {"en": "the long session has its mascot.",            "zh": "长会话需要一个吉祥物。"},
    "today.cap.silver_late_1":  {"en": "past 23:00 and still here.",                  "zh": "23 点之后还醒着。"},
    "today.cap.silver_late_2":  {"en": "the hours bend around this drink.",           "zh": "时间围着这一杯转。"},
    "today.cap.gold_1":         {"en": "witching hour. the rare one.",                "zh": "鬼火时段。这一杯不一般。"},
    "today.cap.gold_2":         {"en": "between 3 and 5, only ghosts and you.",       "zh": "3 到 5 点之间，只剩鬼和你。"},
    "today.cap.default_1":      {"en": "logged. quietly counted.",                    "zh": "已记。悄悄收藏。"},
    "today.cap.default_2":      {"en": "another bottle cap for the album.",           "zh": "又一枚瓶盖，归档。"},

    # cmd_year.py
    "year.usage": {
        "en": "Usage: /sip-year [YYYY] [--highlight=<seed>]",
        "zh": "用法: /sip-year [YYYY] [--highlight=<seed>]",
    },
    "year.empty": {
        "en": "{year} · no sips logged yet.",
        "zh": "{year} 年还没有打卡记录。",
    },
    "year.header": {
        "en": "{year} · {count} sip(s) · {days} day(s)",
        "zh": "{year} 年 · 共 {count} 杯 · {days} 天",
    },
    "year.legend": {
        "en": "legend",
        "zh": "图例",
    },
}


def t(key: str, /, **fmt: object) -> str:
    """Look up *key* for the current language and apply ``str.format`` substitutions.

    Missing keys return the key itself — loud-but-safe so dev catches typos
    instead of silently falling back to English.
    """
    entry = MESSAGES.get(key)
    if entry is None:
        return key
    template = entry.get(current_lang()) or entry.get("en") or key
    if not fmt:
        return template
    try:
        return template.format(**fmt)
    except (KeyError, IndexError):
        return template
