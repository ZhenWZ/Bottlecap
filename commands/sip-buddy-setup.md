---
description: 一次性把 buddy 接到 ~/.claude/settings.json 的 statusLine（可加 --remove 卸载）。
argument-hint: [--remove]
---

Run the script below. Pass `$ARGUMENTS` through verbatim. **Do not re-print,
paraphrase, or summarize the output** — your reply after the tool call should
be empty. If the script exits non-zero, surface the stderr message in one
short line.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cmd_buddy_setup.py" "$ARGUMENTS"
```
