---
description: Log a drink — bind it to cwd / git branch / time and render a pixel bottlecap card.
argument-hint: <drink-name> [note...]
---

Run the script below. Pass `$ARGUMENTS` through verbatim.

The script's stdout contains ANSI escape sequences for the pixel card; the
bash tool's own output display already renders it for the user. **Do not
re-print, paraphrase, summarize, or comment on the output.** Reply with a
single `🍾` and nothing else — Claude Code only refreshes the statusline on
assistant message completion, so an empty reply leaves the buddy showing the
previous sip until the next keystroke.

If the script exits non-zero, surface the stderr message in one short line and
do not retry.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cmd_sip.py" "$ARGUMENTS"
```
