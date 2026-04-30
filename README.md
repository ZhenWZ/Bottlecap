# Bottlecap

> 程序员的像素瓶盖收藏簿。
> Pixel cap, every sip.

一个 Claude Code 插件 — 在终端里给程序员**无感记录每一杯饮料**，把"喝什么 × 写什么项目 × 什么时候"绑在一起，生成像素风像章卡片。

完整产品方案见 [`SPEC.md`](./SPEC.md)。

---

## 当前状态：Phase 0

Phase 0 只是**最小验证闭环**。目的是先消除技术不确定性（plugin 加载 / 数据库 / 终端渲染），不追求功能完整。

**Phase 0 已实现**

- `/sip <饮料>` 主打卡命令
- 5 条预置饮料：拿铁、美式、可乐、IPA、Negroni（含中英文别名）
- SQLite 自动建表 + 写入打卡记录
- 32×32 像素卡 ANSI 半块渲染（透明像素自动让出终端背景，浅色 / 深色主题都好看）
- 稀有度 3 档：COMMON / SILVER（≥23:00 或 4h+ session）/ GOLD（凌晨 3–5 点）
- 项目归因：自动绑定 `cwd` 仓库名 + git 分支

**Buddy（feat/buddy 分支，实验中）**

- `/sip-buddy-setup` 把 buddy 接到 `~/.claude/settings.json` 的 `statusLine`（一次性，可 `--remove` 卸；检测到已有 statusLine 如 claude-hud 会拒绝覆盖）
- `/sip-buddy on|off|toggle|status` 控制 buddy 是否常驻
- statusline 自动展示**最近一杯**：12×12 缩放像素杯 + 饮料名 / 项目 / 时间，每次按键刷新

**Phase 0 不做（留给后续阶段）**

- 模糊匹配（rapidfuzz / 拼音）—— 现在只接受精确匹配 + 别名
- 完整饮料库（300 项）
- SessionStart hook
- `/sip-today`、`/sip-month`、`/sip-rec`、`/sip-recipe`、`/sip-export`
- 月度回顾、卡片墙、PNG 导出
- 神秘卡 / 限定卡
- iTerm2 / Kitty inline image 协议（已为兜底渲染保留扩展点）
- 天气接入

---

## 安装与本地加载

### 1. 依赖

```bash
python3 -m pip install --user --break-system-packages Pillow
```

Phase 0 只用到 `Pillow`。`pyproject.toml` 里也声明了 `rapidfuzz` / `pypinyin` / `pyyaml`，是给 Phase 1+ 准备的，Phase 0 不需要装。

### 2. 在 Claude Code 里加载这个 plugin

把仓库 clone 到本地，然后在 Claude Code 里用 `/plugin` 加载本目录（具体方式以你版本的 Claude Code 为准；常见做法是把仓库目录加到 plugin marketplace 或直接 install from path）。

加载后输入 `/sip 拿铁`，应该能看到一张像素咖啡卡 + 一行 metadata：

```
☕ 拿铁 · COMMON · 22:24 · Bottlecap@main
  └─ logged #1
```

### 3. 启用 buddy（feat/buddy 分支）

Buddy 把"最近一杯"常驻到底部 statusline，每次按键刷新：

```text
/sip-buddy-setup       # 一次性把 statusLine 写入 ~/.claude/settings.json
/sip-buddy on          # 打开 buddy
/bottlecap:sip latte   # 喝一杯，buddy 自动更新（开启时不再在对话里打印大卡，只输出一行确认）
/sip-buddy off         # 暂停（不卸 statusLine，也恢复对话里的大卡输出）
/sip-buddy-setup --remove   # 彻底卸（如曾 wrap 别的 statusLine，会恢复回去）
```

**和 `claude-hud` 等共存（wrap 模式）**：

如果你已经在用别的 statusline，可以用 `--wrap` 让两者**叠在一行**——别人的输出在左边，buddy 像素卡在右边对齐：

```text
/sip-buddy-setup --wrap     # 把现有 statusLine.command 存成 upstream，包一层
/sip-buddy on
/reload-plugins
```

效果（终端宽度 ≥ 110 列推荐）：

```
[Sonnet 4.6 | Max]                                                  ▄▀         ☕ 拿铁 · SILVER
Context ░░░░░░░░░░ 0% | Usage █████░░░░░ 54% (1h 22m / 5h)             ▄▄▄▄▄▄▄▄    Bottlecap@feat/buddy
1 MCPs                                                              ▀▀▀▀▀▀▀▀▄   logged 23:08
                                                                    ▀▀▀▀▀▀▀▀▀
                                                                   ▄▀▀▀▀▀▀▀▀▄
```

终端窄于 100 列时上游可能换行，buddy 仍按"对齐到最长 upstream 行 + 两格 GAP"显示。`--remove` 会把原 statusLine 还回 `~/.claude/settings.json`。

### 4. 也可以脱离 Claude Code 直接跑（用于调试 / 验证渲染）

```bash
python3 scripts/cmd_sip.py 拿铁
python3 scripts/cmd_sip.py latte 写完今天最后一个 PR
python3 scripts/cmd_sip.py negroni
```

---

## 数据存储

所有打卡数据本地落 SQLite：

```
~/.claude/plugins/bottlecap/data/bottlecap.db
```

不上传任何外部服务（spec §5.5）。

**备份**：直接拷贝这个文件即可。

```bash
cp ~/.claude/plugins/bottlecap/data/bottlecap.db ~/Backups/bottlecap-$(date +%F).db
```

**查看记录**（任何 SQLite 客户端均可）：

```bash
sqlite3 ~/.claude/plugins/bottlecap/data/bottlecap.db \
  "SELECT id, raw_input, project_name, git_branch, rarity, datetime(logged_at) FROM drink_logs ORDER BY id DESC LIMIT 20;"
```

**重置**：删除 `bottlecap.db`，下次打卡会自动重建（包括重新 seed 5 条预置饮料）。

---

## 卸载

1. 在 Claude Code 里卸载 plugin（具体命令以你版本为准）。
2. 删除数据：`rm -rf ~/.claude/plugins/bottlecap/`
3. 删除仓库本身。

---

## 终端渲染验证清单（Phase 0 通过标准）

Phase 0 的硬指标：以下环境跑一次 `/sip 拿铁`，卡片必须可读：

- [x] macOS iTerm2
- [x] macOS Terminal.app
- [x] VS Code 集成终端
- [ ] Linux 桌面终端（GNOME Terminal / Alacritty 任一）
- [x] tmux 内
- [ ] SSH 远程到 Linux 后再开 tmux
- [ ] Windows Terminal（如有 WSL）

任何一个环境下卡片不可读，请提 issue。

调试技巧：透明像素现在保留终端原色。如果你的终端不支持 24-bit truecolor，颜色会退化为 8-bit 近似 — 大多数现代终端都已支持，tmux 用户记得：

```bash
# ~/.tmux.conf
set -g default-terminal "tmux-256color"
set -ga terminal-overrides ",xterm-256color:Tc,*256col*:Tc"
```

---

## 目录布局

```
.
├── .claude-plugin/plugin.json    # plugin manifest
├── commands/sip.md               # /sip slash command（调用下面的 Python）
├── scripts/
│   ├── core/                     # 业务逻辑：catalog / context / rarity / render / db / config
│   ├── cmd_sip.py                # /sip 入口
│   └── _gen_phase0_sticker.py    # 一次性生成 latte.png 的脚本
├── assets/
│   ├── catalog/default_drinks.json
│   └── stickers/common/latte.png
├── pyproject.toml
├── SPEC.md                       # 产品宪法
└── README.md                     # 你正在看的这份
```

---

**Pixel cap, every sip. 🍾**
