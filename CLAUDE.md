# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Product constitution: read SPEC.md first

`SPEC.md` is the product constitution. Decisions in **§5 (关键产品决策)**, **§11 (不做的事)**, and **§12 (技术依赖)** are settled — do not re-design them. Notable hard constraints:

- **No ORM** (sqlalchemy), **no CLI framework** (click), **no TUI framework** (rich/textual). Keep dependencies minimal — runtime deps so far are `Pillow` only; `rapidfuzz` / `pypinyin` / `pyyaml` are declared in `pyproject.toml` for Phase 1+ but not yet used.
- **All data is local SQLite.** No cloud sync, no telemetry, no account system.
- **AI sticker generation must be strongly constrained** (32×32 color-block matrix JSON → PIL → PNG). Never let an LLM free-generate images.
- **Phase 0 is intentionally minimal.** Don't add Phase 1+ features (rapidfuzz fuzzy matching, full 300-drink catalog, SessionStart hook, `/sip-today|month|rec|recipe|export`, monthly recall) unless explicitly working on that phase. Many `core/` modules listed in SPEC §7 (`recall.py`, `recommend.py`) are not yet created — that's expected.

## Architecture

This is a **Claude Code plugin**, not a standalone Python package. Entry points are slash commands; logic is plain Python invoked via subprocess.

### Layers

```
commands/*.md           → thin dispatcher: declares description, parses $ARGUMENTS,
                          shells out to scripts/cmd_*.py
scripts/cmd_*.py        → command entry points (cmd_sip, cmd_buddy, cmd_buddy_setup)
scripts/statusline.py   → buddy renderer (called by Claude Code on every keystroke)
scripts/core/           → pure-ish business logic, imported by all entry points
   ├── config.py        → path constants (PLUGIN_ROOT, DATA_HOME, DB_PATH)
   ├── db.py            → sqlite3 connect() context manager + append-only MIGRATIONS list
   ├── catalog.py       → drinks_catalog seed + resolve() (Phase 0: exact match only)
   ├── context.py       → cwd / git / time gathering
   ├── rarity.py        → pure function: (drink, ctx) → Rarity
   └── render.py        → ANSI half-block pixel renderer (card + buddy variants)
assets/catalog/         → default_drinks.json (5 drinks in Phase 0)
assets/stickers/        → PNG sticker art organized by rarity
```

Entry-point scripts use `sys.path.insert(0, scripts_dir)` so `from core import ...` works regardless of CWD — preserve this when adding new commands.

### Data lifecycle

- DB lives at `~/.claude/plugins/bottlecap/data/bottlecap.db`, **outside the repo**, created lazily on first `db.connect()`.
- Schema migrations are an append-only `MIGRATIONS: list[list[str]]` in `scripts/core/db.py`. **Never edit historical entries** — only append a new inner list. `meta.schema_version` tracks applied count.
- `catalog.seed_if_empty()` runs on every `connect()` and seeds `default_drinks.json` only when the table is empty. Resetting state = `rm bottlecap.db`.

### Buddy / statusline (special discipline)

`scripts/statusline.py` is hot path — Claude Code invokes it on every keystroke. Rules:

- **Fail silent.** All exceptions are swallowed; never let a traceback hit stderr or non-zero exit, or it clobbers the host TUI.
- Read-only: a single `drink_logs JOIN drinks_catalog` query, target < 100ms.
- Two modes governed by `meta.upstream_statusline_cmd`:
  - **solo**: just print the buddy art, anchored to the right edge.
  - **wrap**: run the upstream statusline command (e.g. `claude-hud`) with the same stdin, then merge buddy on the right of each line. Width math is ANSI-aware and CJK-aware (see `_visible_width`, `_truncate_visible`).
- `STATUS_RESERVE_ROWS = 2` blank trailing rows let Claude Code paint its own overlays (token counter, auto-mode hint) without overlapping the buddy.
- When `meta.buddy_enabled = "1"`, `cmd_sip.py` suppresses the big card and prints a single confirmation line — the statusline is already showing it; printing twice is noise.

`cmd_buddy_setup.py` writes `~/.claude/settings.json` (user-global, outside the plugin). Exit codes are part of the contract:
- `0` ok, `2` usage, `3` invalid JSON, **`4` foreign statusLine conflict** (caller is expected to ask the user via `AskUserQuestion` and re-invoke with `--force` or `--wrap`). See `commands/sip-buddy-setup.md` for the prompt-handling protocol.

### Slash command output discipline

`commands/*.md` files instruct Claude to **not re-print, paraphrase, or summarize** the script's stdout — the bash tool already shows it to the user. Preserve this when adding new commands. Surface stderr in one short line on non-zero exit; do not retry.

`commands/sip.md` additionally requires a one-character ack reply (`🍾`). Reason: Claude Code refreshes the statusline only on **assistant message completion** ([statusline docs](https://code.claude.com/docs/en/statusline.md)); an empty reply skips the refresh, so the buddy keeps showing the previous sip until the next keystroke. Any non-empty assistant message is enough to trigger the repaint.

## Commands

```bash
# Generate the Phase 0 latte sticker (one-shot; output is committed under assets/stickers/common/)
python3 scripts/_gen_phase0_sticker.py

# Run /sip outside Claude Code for rendering / DB debugging
python3 scripts/cmd_sip.py 拿铁
python3 scripts/cmd_sip.py latte 写完今天最后一个 PR

# Buddy controls (writes meta.buddy_enabled)
python3 scripts/cmd_buddy.py status
python3 scripts/cmd_buddy.py on

# Inspect DB
sqlite3 ~/.claude/plugins/bottlecap/data/bottlecap.db \
  "SELECT id, raw_input, project_name, git_branch, rarity, datetime(logged_at) \
   FROM drink_logs ORDER BY id DESC LIMIT 20;"

# Reset DB (next run re-seeds 5 default drinks)
rm ~/.claude/plugins/bottlecap/data/bottlecap.db

# Run against a sandboxed DB (useful when iterating; doesn't pollute the real one)
BOTTLECAP_DATA_HOME=/tmp/bc-test python3 scripts/cmd_sip.py latte

# Force a render path (useful when adding iTerm2/Kitty inline-image fallback later)
BOTTLECAP_FORCE_RENDER=ansi python3 scripts/cmd_sip.py latte

# Force a language (overrides system locale)
BOTTLECAP_LANG=en python3 scripts/cmd_sip.py 拿铁
BOTTLECAP_LANG=zh python3 scripts/cmd_sip.py latte

# Run tests
python3 -m unittest discover tests
```

A test suite exists for the i18n layer (`tests/test_i18n.py`). SPEC §14.5 also calls for unit tests on `catalog.resolve` / `rarity.compute_rarity` / `recall.build_month_report` and snapshot tests for rendering — add those alongside Phase 1+ work.

## Localization

The plugin is bilingual at runtime — output language follows the system locale (zh* → Chinese, anything else → English).

- **All user-facing strings live in `scripts/core/i18n.py`.** Don't inline literals at call sites; add a key to `MESSAGES` and use `t("key", **fmt)`. Missing keys return the key itself, which is loud-but-safe for catching typos.
- **Detection precedence**: `BOTTLECAP_LANG=en|zh` env override → `LC_ALL` / `LANG` / `LANGUAGE` → `locale.getlocale()` → English. Env wins over `locale.getlocale()` on purpose: CPython snapshots the setlocale value at startup and doesn't re-read it when users change `LANG`.
- **Drink display name** is resolved via `catalog.display_name(drink, lang)`. ZH always returns `canonical_name`. EN prefers `display_en` from the seed JSON → title-cased `romanization` → `canonical_name`. Cross-language input still resolves: `resolve()` matches against canonical_name + aliases + pinyin + romanization regardless of mode.
- **Rarity labels stay English** in both modes (`COMMON` / `SILVER` / `GOLD`) — they're treated as the card's stamp, like TCG rarities.
- **Static surfaces are English-only** because Claude Code reads them once and can't pick a language at runtime: `commands/*.md` frontmatter, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `pyproject.toml` description.
- **Protocol bytes stay English regardless of locale.** The `CONFLICT:` / `EXISTING:` lines emitted on exit code 4 by `cmd_buddy_setup.py` are parsed by `commands/sip-buddy-setup.md`; do not localize them.

## Conventions worth preserving

- **Pure functions where the spec calls for it** — especially `rarity.py` and (future) `recall.py` / `recommend.py`. Easy to unit-test, easy to reason about.
- **Phase markers in code.** Comments like `# Phase 0: …` / `# Phase 1+ will …` flag where placeholders deliberately stand in for richer behavior. Don't silently "improve" them — either implement the next phase fully or leave the marker.
- **Terminal rendering is the headline risk** (SPEC §9). The half-block ANSI fallback in `render.py` is the contract; iTerm2 / Kitty inline-image is an opportunistic upgrade that must degrade cleanly. The verification matrix in SPEC §9.3 / README is the acceptance bar.
- **Wide-char width math** (`_strip_ansi_len`, `_char_width`, `_visible_width`) lives in both `render.py` and `statusline.py`. CJK characters and emoji in drink names will misalign columns if you bypass these helpers.
