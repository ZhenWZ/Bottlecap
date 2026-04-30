---
description: 给当前正在喝的饮料打卡，绑定 cwd / git branch / 时间，渲染像素瓶盖卡。
argument-hint: <饮料名> [备注…]
---

Run the script below. Pass `$ARGUMENTS` through verbatim.

The script's stdout contains ANSI escape sequences for the pixel card; the
bash tool's own output display already renders it for the user. **Do not
re-print, paraphrase, summarize, or comment on the output** — your reply after
the tool call should be empty.

If the script exits non-zero, surface the stderr message in one short line and
do not retry.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cmd_sip.py" "$ARGUMENTS"
```
