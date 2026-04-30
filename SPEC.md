# Bottlecap

> 程序员的像素瓶盖收藏簿。
> Pixel cap, every sip.

一个 Claude Code 插件。在终端里给程序员**无感记录每一杯饮料**，把"喝什么 × 写什么项目 × 什么时候"绑在一起，生成像素风像章卡片，每月回望那段被饮料陪伴的代码岁月。

> 这是 Bottlecap 的产品宪法。已敲定的决策（尤其 §5）不允许执行者二次设计，编码时直接执行。

-----

## 1. 项目背景与定位

程序员有喝酒/咖啡/奶茶/碳酸饮料 coding 的强习惯，但没有任何 app 能把"那一杯"和"那段代码"绑在一起。普通饮料 app（Untappd 等）只记录"喝了什么"——脱离了 coding 上下文，它们留下的是流水账，而不是故事。

**核心 thesis**：只有 Claude Code 插件能零摩擦拿到 `cwd` / `git branch` / 项目名这些信息。终端原生才是这个产品成立的前提，手机 app 做不出来。

**情感内核**：通过饮料的回顾，让程序员联想起一段时间内 coding 的日日夜夜，触及心灵。

-----

## 2. 目标用户

- 使用 Claude Code 写代码的开发者
- 有日常饮料习惯（咖啡 / 茶 / 奶茶 / 碳酸 / 啤酒 / 烈酒 / 调酒 / 鸡尾酒）
- 喜欢像素风、复古、集卡这种轻量游戏化元素
- 希望低摩擦、不打扰 flow

-----

## 3. 三个核心卖点

### 3.1 零摩擦的项目级记录

一行命令打卡，自动绑定当前 `cwd` / git 分支 / 时间。Session 启动时如果距上次记录已超 4h，由 hook 触发主动询问，让 Claude 在自然对话里顺嘴问一句——而不是粗暴弹窗。

### 3.2 集卡：情境决定稀有度

同一杯美式，凌晨喝、深夜喝、暴雨夜喝是完全不同的卡。**不是饮料品类决定稀有度，而是"那一刻的故事"决定稀有度**：

- **普通卡**：常规时段
- **银卡**：23:00 后 / 连续 coding 4h+
- **金卡**：凌晨 3–5 点（鬼火时段）
- **限定卡**：节日 / 连续打卡 7 天 / 项目专属
- **神秘卡**：罕见组合触发，例如"暴雨夜 + 凌晨 + 威士忌 = 海明威之夜"

集到的卡按月组成"卡片墙"，可导出 PNG 分享。

### 3.4 常驻 buddy（statusline）

§3.1 让"打卡"零摩擦，但单条像素卡很快被消息流冲走，少了"陪伴感"。Buddy 把**最近一杯**渲染成一个紧凑像素块（12×12 缩放），常驻在 Claude Code 底部 statusline，每次按键刷新。

- `/sip-buddy on|off|toggle|status` 控制是否启用（状态存 `meta.buddy_enabled`）。
- `/sip-buddy-setup` 把 statusline 接到 `~/.claude/settings.json` —— Claude Code plugin 不能直接 ship statusline，需要写用户全局配置（参考 `claude-hud:setup` 范式）。检测到已有 statusLine 时**拒绝覆盖**。
- 渲染走 `scripts/statusline.py`，read-only 一条 `drink_logs JOIN drinks_catalog` 查询，目标 < 100ms。失败一律 fail-silent，不能阻塞 host TUI。
- buddy 开启时 `/sip <饮料>` 不再把大像素卡 dump 到对话流里——statusline 已经在显示了，再打印一份是噪音。改为输出单行确认 `☕ {drink} · {RARITY} · {HH:MM} · {project} · #{id}`。关闭 buddy 时回到 Phase 0 的大卡行为。

### 3.3 触及心灵的月度回顾

LLM 生成一份带固定栏目结构的 narrative slides（参考 Spotify Wrapped 的可期待仪式感）：

- **最晚的那一杯**：当月最晚记录 + 当时的 git log，"3 月 17 日凌晨 3:42，一杯 Negroni，那晚你在 debug auth 的 token 过期问题"
- **陪伴最久的搭档**：饮料 × 项目最高频组合，"咖啡是你 redis-cluster 项目的灵魂伴侣，47 杯"
- **情绪暗线**：咖啡因 vs 酒精比例的月间变化，"二月你以咖啡为主，三月切换到威士忌"——只触发回忆，不下结论
- **消失的项目**：曾经常喝着 X 写的项目，本月一杯都没——这个项目你弃坑了吗？

-----

## 4. 功能 / 命令清单

总共 6 条命令，全部以 `/sip` 为前缀（短动词，配合"啜饮"语义）：

| 命令 | 功能 |
|---|---|
| `/sip <名字>` | 主打卡命令。模糊匹配饮料库，绑定项目上下文，渲染像素卡 |
| `/sip-today` | 当日记录回看 |
| `/sip-month [YYYY-MM]` | 月度回顾 slides，省略参数即上月 |
| `/sip-rec` | 推荐：基于历史 + 时间 + 天气，给 3 个候选 + 一个"调酒师模式"（LLM 即兴一杯）|
| `/sip-recipe <名字>` | 配方查看；`new` 子命令创建自定义配方；`new --drink` 创建并立即打卡 |
| `/sip-export [last\|YYYY-MM]` | 把卡片墙 / 月度回顾导出 PNG，路径自动复制到剪贴板 |
| `/sip-buddy on\|off\|toggle\|status` | 控制 buddy 是否常驻 statusline |
| `/sip-buddy-setup [--wrap\|--remove]` | 写入 / wrap / 移出 `~/.claude/settings.json` 的 statusLine。`--wrap` 把已有 statusline（如 claude-hud）放在左侧，buddy 在右侧 |

外加一个被动 hook：

- **SessionStart**：检查 `last_log_at`，若 > 4h，注入一行温和上下文给 Claude，让 Claude 在第一轮回复时顺嘴问一句"刚才那段时间喝了啥？"

-----

## 5. 关键产品决策（已敲定，请勿二次设计）

下面这些已经在产品讨论中明确，编码时**直接执行**：

1. **主动唤起方式**：MVP 只做 SessionStart hook（> 4h 才提示）+ 用户主动 `/sip`。不做键盘静默检测、不做定时弹窗。
2. **稀有度**：MVP 只做 3 档（普通 / 银 / 金）+ 限定 + 神秘。不再增加层级。
3. **空白日**：不补卡，"清醒日"是月度回顾的一栏数据，不是缺失。
4. **项目归因**：以 `cwd` 为准，是 git 仓库就用仓库名，否则用目录名。不做更复杂的检测。
5. **隐私**：所有数据本地 SQLite。AI 生成贴纸的 prompt 只含饮料名 + 稀有度，**不带 git log、不带项目路径、不带任何用户内容**。月度回顾的 LLM 调用走 Claude Code 自身。
6. **天气接入**：用户在 `config.yaml` 填 city，调 wttr.in（无需 key）并缓存当天。没配置就跳过，不做系统级位置授权。
7. **分享 / 导出**：必须做 PNG 导出，集卡的成就感需要释放出口。
8. **像素风格**：预设贴纸为主（保证质感），AI 生成只在罕见饮料时兜底。AI 兜底用**强约束的 32×32 色块矩阵 JSON 输出**，不让模型自由生成图，确保风格收敛。
9. **菜单 / 输错矫正**：绝不做嵌套菜单。模糊匹配 score ≥ 90 直接命中并自动学别名；70–90 一句 y/n 确认；< 70 走"没听过，归到哪个类别"一行问。
10. **调酒功能**：合并到 `/sip-recipe`，不另开命令。

-----

## 6. 数据模型（SQLite）

数据库位置：`~/.claude/plugins/bottlecap/data/bottlecap.db`

```sql
-- 饮料知识库：预置 + 用户自定义合并存放
CREATE TABLE drinks_catalog (
  id              INTEGER PRIMARY KEY,
  canonical_name  TEXT NOT NULL UNIQUE,    -- 规范名，如 "拿铁"
  aliases         TEXT,                    -- JSON 数组: ["latte","拿提","拿铁咖啡"]
  category        TEXT NOT NULL,           -- coffee/tea/milktea/soda/beer/spirit/cocktail/other
  pinyin          TEXT,                    -- 加速中文模糊匹配
  romanization    TEXT,                    -- 英文/拼音规范化
  is_custom       INTEGER NOT NULL DEFAULT 0,
  recipe_ingredients TEXT,                 -- 自定义配方时填，JSON
  recipe_notes    TEXT,
  tags            TEXT,                    -- JSON: ["sweet","strong","hot","cold"]
  created_at      TEXT NOT NULL
);

-- 打卡记录
CREATE TABLE drink_logs (
  id              INTEGER PRIMARY KEY,
  drink_id        INTEGER NOT NULL REFERENCES drinks_catalog(id),
  raw_input       TEXT NOT NULL,           -- 用户原始输入，便于调试
  logged_at       TEXT NOT NULL,           -- ISO8601
  project_path    TEXT,
  project_name    TEXT,
  git_branch      TEXT,
  weather_summary TEXT,                    -- 例如 "rain 18°C"
  location_city   TEXT,
  rarity          TEXT NOT NULL,           -- common/silver/gold/legendary/limited
  sticker_id      INTEGER REFERENCES stickers(id),
  note            TEXT
);

-- 贴纸库
CREATE TABLE stickers (
  id              INTEGER PRIMARY KEY,
  drink_canonical_name TEXT NOT NULL,
  rarity          TEXT NOT NULL,
  art_path        TEXT NOT NULL,           -- PNG 路径或 ANSI 缓存路径
  palette         TEXT,                    -- JSON 调色板
  is_ai_generated INTEGER NOT NULL DEFAULT 0,
  created_at      TEXT NOT NULL
);

-- 成就
CREATE TABLE achievements (
  id              INTEGER PRIMARY KEY,
  name            TEXT NOT NULL,
  unlocked_at     TEXT NOT NULL,
  related_log_id  INTEGER REFERENCES drink_logs(id)
);

-- 配置元数据 (kv 表，存 last_session_check_at, schema_version 等)
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);

CREATE INDEX idx_logs_logged_at ON drink_logs(logged_at);
CREATE INDEX idx_logs_project ON drink_logs(project_name);
CREATE INDEX idx_catalog_canonical ON drinks_catalog(canonical_name);
```

迁移策略：用 `meta.schema_version` 标识版本，在 `db.py` 里维护一个 DDL 列表按序执行。**不要引入 alembic / sqlalchemy**。

-----

## 7. 项目结构

```
bottlecap/
├── .claude-plugin/
│   └── plugin.json                  # manifest
├── commands/                        # 6 个 slash command 各一个 md
│   ├── sip.md
│   ├── sip-today.md
│   ├── sip-month.md
│   ├── sip-rec.md
│   ├── sip-recipe.md
│   └── sip-export.md
├── hooks/
│   └── hooks.json                   # SessionStart
├── scripts/
│   ├── core/
│   │   ├── __init__.py
│   │   ├── db.py                    # SQLite 访问层 + 迁移
│   │   ├── catalog.py               # 饮料库 CRUD + 模糊匹配
│   │   ├── rarity.py                # 稀有度纯函数
│   │   ├── context.py               # 抓 cwd / git / 时间 / 天气
│   │   ├── render.py                # 终端像素渲染
│   │   ├── recall.py                # 月度回顾数据聚合
│   │   ├── recommend.py             # 推荐规则引擎
│   │   └── config.py                # ~/.claude/plugins/bottlecap/config.yaml
│   ├── cmd_sip.py                   # /sip 入口
│   ├── cmd_today.py
│   ├── cmd_month.py
│   ├── cmd_rec.py
│   ├── cmd_recipe.py
│   ├── cmd_export.py
│   └── session_start.py             # hook 入口
├── assets/
│   ├── catalog/
│   │   └── default_drinks.json      # 预置 ~300 种饮料 + 别名 + 拼音
│   ├── stickers/
│   │   ├── common/
│   │   ├── silver/
│   │   ├── gold/
│   │   └── legendary/
│   └── legendary_combos.yaml        # 神秘卡组合规则
├── tests/
│   ├── test_catalog.py
│   ├── test_rarity.py
│   ├── test_render.py
│   └── ...
├── pyproject.toml                   # 依赖声明
└── README.md
```

> **Phase 0 修正（spec §13.2）**：原 spec 写的是 `skills/<name>/SKILL.md`，但 Claude Code 中**用户主动输入的 `/sip` 必须放在 `commands/<name>.md`**（skills 是 description-triggered，不是 slash 触发）。本 SPEC 已更新为 `commands/`。

每个 `commands/*.md` 文件**只负责告诉 Claude 何时触发、参数怎么解析**，实际逻辑全在 Python 里。文件末尾用 bash 调用 `python ${CLAUDE_PLUGIN_ROOT}/scripts/cmd_xxx.py "$ARGUMENTS"`。

-----

## 8. 核心模块设计

### 8.1 `catalog.py` — 饮料库与模糊匹配

```python
def resolve(user_input: str) -> ResolveResult:
    """
    返回 ResolveResult:
      - HIT (drink_id): 精确匹配 / 高分模糊命中
      - CONFIRM (candidate, score): 中等分数,需 y/n 确认
      - UNKNOWN: 找不到,需走"新增"流程
    """
    # 1. 规范化输入(小写 + 去空格)
    # 2. 精确匹配 canonical_name / aliases → HIT
    # 3. rapidfuzz 在 (canonical_name + aliases + pinyin + romanization) 上算 token_set_ratio
    #    - score >= 90: HIT,自动把 user_input 写入 aliases(下次精确命中)
    #    - 70 <= score < 90: CONFIRM
    #    - score < 70: UNKNOWN

def add_alias(drink_id: int, alias: str) -> None:
    """学习用户的纠错。"""

def add_custom_drink(name, category, recipe=None) -> int:
    """新增自定义饮料,返回 id。"""
```

### 8.2 `rarity.py` — 稀有度纯函数

```python
def compute_rarity(drink: Drink, ctx: Context) -> Rarity:
    # 优先级匹配,命中即返回(避免规则冲突):
    if matches_legendary_combo(drink, ctx):    return LEGENDARY
    if matches_limited(drink, ctx):            return LIMITED
    if 3 <= ctx.hour < 5:                      return GOLD
    if ctx.hour >= 23 or ctx.session_hours >= 4: return SILVER
    return COMMON
```

神秘卡组合存在 `assets/legendary_combos.yaml`，格式：

```yaml
- name: 海明威之夜
  conditions:
    weather_contains: ["rain","storm"]
    hour_between: [0, 5]
    drink_category: ["spirit","cocktail"]
- name: 周五深夜啤酒局
  conditions:
    weekday: 5
    hour_between: [22, 26]   # 26 表示跨天到 02:00
    drink_category: ["beer"]
```

加新组合改 YAML 不动代码。

### 8.3 `context.py` — 上下文采集

```python
def gather(cwd: str) -> Context:
    return Context(
        now=datetime.now(),
        project_name=detect_project(cwd),     # git remote / repo name / dir name
        git_branch=detect_branch(cwd),
        weather=fetch_weather_cached(),       # wttr.in,当天缓存
        session_hours=hours_since_last_log(),
        recent_logs=get_recent_logs(days=30),
    )
```

### 8.4 `render.py` — 终端渲染（关键风险点，见 §9）

```python
def render_card(sticker_path, rarity) -> str:
    cap = detect_terminal_capability()
    if cap == "iterm2":  return render_iterm2_inline(sticker_path)
    if cap == "kitty":   return render_kitty_graphics(sticker_path)
    return render_ansi_halfblock(sticker_path, rarity)  # 兜底,所有终端可用

def render_card_wall(sticker_paths: list) -> str:
    """月度回顾的卡片墙,自适应终端宽度排列。"""
```

### 8.5 `recall.py` — 月度回顾数据聚合

```python
def build_month_report(year, month) -> MonthReport:
    return {
        "latest_drink": sql_latest_with_git(year, month),
        "soulmate":     sql_drink_project_pair(year, month),
        "vanished":     sql_disappeared_projects(year, month),
        "mood_curve":   sql_caffeine_vs_alcohol(year, month),
        "card_wall":    sql_unlocked_stickers(year, month),
        "stats":        sql_aggregate_stats(year, month),
    }
```

`cmd_month.py` 把 report 喂给 Claude，prompt 模板要求**每个 moment 写一段 ≤ 80 字的 narrative**，然后按 slides 顺序输出。

### 8.6 `recommend.py` — 推荐

MVP 用规则引擎，**不必每次调 LLM**：

```python
def recommend(ctx: Context) -> list[Recommendation]:
    candidates = []
    # 1. 当前时段 30 天最高频饮料
    candidates += top_by_hour_window(ctx.hour, days=30, limit=2)
    # 2. 当前项目搭子(同 project 历史最高频)
    candidates += top_for_project(ctx.project_name, limit=1)
    # 3. 当前天气下的偏好
    candidates += top_by_weather(ctx.weather, limit=1)
    # 4. 加一个调酒师模式入口(让 LLM 即兴一杯)
    return dedupe(candidates)[:3] + [BARTENDER_MODE]
```

调酒师模式触发时才调 Claude，让它根据 ctx 编一杯，可以是已有配方的变种。

-----

## 9. 终端渲染策略（最大技术风险）

**这是 Phase 0 必须先验证的事**。不同终端对图像协议支持差异巨大，产品要在最差环境下也能用。

### 9.1 兼容性兜底：ANSI 半块

任何 truecolor 终端（几乎所有现代终端）都支持。32×32 像素图变成 32 列 × 16 行字符块，每行用半块字符 `▀` 配前景色 + 背景色：

```
\x1b[38;2;{R1};{G1};{B1}m\x1b[48;2;{R2};{G2};{B2}m▀\x1b[0m
```

`R1G1B1` 是上半像素，`R2G2B2` 是下半像素。这样能在 SSH / tmux / VS Code 集成终端 / mobile SSH client 全部渲染。

稀有度通过外框区分：

- COMMON：无边
- SILVER：细灰边 `─│┌┐└┘`
- GOLD：加粗双边 `═║╔╗╚╝` + 角落金色高亮
- LEGENDARY：专属 ASCII 外框 + 闪烁（`\x1b[5m`，部分终端不支持但不影响主体）

### 9.2 高级兜底：inline image 协议

检测到 iTerm2 / Kitty / WezTerm 时，优先用 inline image 协议显示真 PNG，质感更好。检测方式：

- iTerm2: `$TERM_PROGRAM == "iTerm.app"`
- Kitty: `$KITTY_WINDOW_ID` 存在
- WezTerm: `$TERM_PROGRAM == "WezTerm"`

走不通的回退到 ANSI 半块，行为完全一致，只是清晰度差一些。

### 9.3 验证清单

Phase 0 必须在以下环境实测同一张卡的渲染：

- [ ] macOS iTerm2
- [ ] macOS Terminal.app
- [ ] VS Code 集成终端
- [ ] Linux 桌面终端（GNOME Terminal / Alacritty 任一）
- [ ] tmux 内
- [ ] SSH 远程到 Linux 后再开 tmux（套娃）
- [ ] Windows Terminal（若有 WSL 用户）

任何一个环境下卡片不可读，就要调整渲染策略。

-----

## 10. 分阶段实施路径

### Phase 0：验证核心循环（目标 4–8 小时）

最小闭环，**主要为了消除技术不确定性**：

- 写 `plugin.json` + `/sip` 单个 command
- `db.py` 建表 + 灌 5 条预置饮料
- 写一张 32×32 写死的像素卡（用 PIL 生成 PNG）
- `render.py` 实现 ANSI 半块兜底，确保 §9.3 清单全部通过
- `cmd_sip.py` 跑通：`/sip 拿铁` → 终端出卡 → 数据进库
- 编写 README 说明如何在 Claude Code 中本地加载这个 plugin 进行测试

**Phase 0 通过的标准：5 个终端环境下卡片都好看，数据正确写入。**

### Phase 1：MVP（1–2 周）

- 完整饮料库：300 项预置（咖啡 / 茶 / 奶茶 / 啤酒 / 烈酒 / 鸡尾酒 / 软饮 / 国产白酒 / 日韩清酒等），含中英文别名 + 拼音
- `catalog.resolve()` 模糊匹配三档，自动学习 alias
- `rarity.compute_rarity()` 三档 + 限定 + 神秘
- SessionStart hook
- `/sip-today` 简易实现
- `/sip-month` 基础版（只展示统计，不带 LLM narrative）
- `/sip-recipe` 配方 CRUD，含调酒
- 10 套手绘预设卡面（每饮料类别 1 套）

**Phase 1 通过的标准：能流畅使用一周，模糊匹配错误率可接受，卡片不重复出现明显 bug。**

### Phase 2：灵魂功能（1 周）

- `/sip-month` 接 LLM 生成 4 个 wow moment narrative
- 卡片墙 ANSI 渲染
- `/sip-export` PNG 导出 + 路径复制到剪贴板
- `legendary_combos.yaml` 配置体系完成
- 成就解锁通知：稀有度变化 / 连续打卡 / 首次某类别等

**Phase 2 通过的标准：月度回顾读起来"有故事感"，不像流水账；导出图能直接发朋友圈。**

### Phase 3：增强（按兴趣可选）

- `/sip-rec` 推荐 + 调酒师模式
- 天气接入 wttr.in
- AI 兜底贴纸生成（强约束：让 LLM 输出 32×32 色块矩阵 JSON，palette 限制在预设调色板里，再用 PIL 转 PNG。**绝对不要让 LLM 自由生成图像**，会毁掉整体风格）

-----

## 11. 不做的事（明确边界）

为防止过度设计，以下功能**明确不做**，即使看起来"顺手就能加"：

- 不做云同步、不做账号系统
- 不做摄像头识别 / OCR 拍照打卡
- 不做社交关注 / 好友卡片墙
- 不做嵌套菜单 UI（所有交互都在一行内完成）
- 不做强提醒 / 定时弹窗
- 不引入 ORM（sqlalchemy）、CLI 框架（click）、TUI 框架（rich/textual）；保持依赖最少
- 不做用户行为分析、不上报任何遥测
- 不做付费 / 解锁 / 内购机制
- 不做酒精摄入量计算或健康提醒（超出产品定位）

-----

## 12. 技术依赖

```toml
# pyproject.toml 依赖只允许这些
[project]
dependencies = [
  "rapidfuzz>=3.0",   # 模糊匹配
  "pypinyin>=0.50",   # 中文拼音规范化
  "Pillow>=10.0",     # 图像处理 / PNG 导出
  "pyyaml>=6.0",      # 神秘卡组合配置
]
```

最低 Python 版本：3.10。

-----

## 13. 待 Claude Code 验证 / 决策的几个问题

下面是产品讨论中**没有完全确定**的问题，实施时请按提示验证后做选择：

1. **SessionStart hook 输出注入方式**：Claude Code 文档说 `command` 类型 hook 的 stdout 会被 Claude 看到，但具体作为 system message 还是 user message 不明确。Phase 0 时做一次最小验证。如果效果不理想，**退回到完全被动的 `/sip` 模式**（用户主动触发），不影响其他功能。
2. **Plugin 命名空间**：Claude Code 装 plugin 后命令是否需要 `bottlecap:sip` 还是直接 `/sip`，验证后再定。如果必须带 namespace 前缀，所有命令文档同步更新。
   - **Phase 0 决议**：使用 `commands/sip.md` 而非 `skills/sip/SKILL.md`（slash 命令必须放在 `commands/`）。命名空间靠 plugin 安装方式决定。
3. **AI 生成贴纸的可行性**：Phase 3 才做，但实施时先用纯 LLM 输出 32×32 字符画测试效果，不行就放弃这个功能。**宁可只有预设卡也不要风格混乱的 AI 生成卡**。
4. **wttr.in 网络可用性**：在中国大陆部分网络环境下访问可能不稳。如果不稳就把"天气"功能整体降级为可选项，默认关闭。

-----

## 14. 给执行者的工作守则

1. **先 Phase 0，再 Phase 1**。Phase 0 卡住意味着技术路线不通，要重新选，不要硬上。
2. **每个 Phase 自带验证标准**（见 §10），通过了再进下一阶段。
3. **遇到产品决策类问题**，请优先参考 §5 已敲定的决策。如果 §5 没覆盖，选择最简单、最少依赖、最不打扰用户的那个方案。
4. **代码风格**：函数尽量纯函数化（尤其 `rarity.py` / `recall.py`），便于 unit test。
5. **测试覆盖**：`catalog.resolve` / `rarity.compute_rarity` / `recall.build_month_report` 必须有单元测试。渲染相关用 snapshot test。
6. **README 要写**：用户怎么本地加载、怎么备份数据、怎么导出导入、怎么卸载。
7. **每完成一个 Phase 提一个 commit**，commit message 描述清楚做了什么、跳过了什么。

-----

## 附录 A：示例交互

```text
$ /sip 拿提
你是想说 拿铁 吗?(y/n)
> y
[ANSI 像素卡]
☕ 拿铁 · COMMON · 14:32 · redis-cluster
"已记下'拿提'作为你对拿铁的私人叫法。"

$ /sip negroni
[ANSI 像素卡 GOLD]
🍸 Negroni · GOLD · 03:42 · auth-service@feat/token-refresh
"鬼火时段达成。这是你本周第三杯,辛苦了。"

$ /sip-month
[Slide 1/5] 三月,你喝了 47 杯
[Slide 2/5] 最晚的那一杯:3 月 17 日 03:42,Negroni
            那晚你在 auth-service 上写 token refresh,commit 是 "finally"
[Slide 3/5] 灵魂搭子:咖啡 × redis-cluster,陪你 23 杯
...
[最后一屏:本月卡片墙]
导出 PNG?(y/n)
```

## 附录 B：示例预置饮料 JSON

```json
{
  "canonical_name": "拿铁",
  "aliases": ["latte", "caffe latte", "鲜奶咖啡"],
  "category": "coffee",
  "pinyin": "natie",
  "romanization": "latte",
  "tags": ["hot","sweet","milk"]
}
```

预置词库需要覆盖至少：

- 咖啡类：美式 / 拿铁 / 卡布奇诺 / 摩卡 / 澳白 / 手冲 / 冷萃 / Espresso 等
- 茶类：绿茶 / 红茶 / 普洱 / 乌龙 / 抹茶 / 大麦茶 等
- 奶茶类：珍珠奶茶 / 杨枝甘露 / 鸭屎香 / 芝士奶盖 等
- 软饮：可乐 / 雪碧 / 芬达 / 气泡水 / 红牛 等
- 啤酒：IPA / Lager / Stout / Wheat / Pilsner 等
- 烈酒：威士忌 / 伏特加 / 金酒 / 朗姆 / 龙舌兰 / 白兰地 / 茅台 / 二锅头 / 清酒 / 烧酒
- 鸡尾酒：Negroni / Old Fashioned / Manhattan / Martini / Mojito / Margarita / Highball 等

-----

**Bottlecap 项目 spec 完。Pixel cap, every sip. 🍾**
