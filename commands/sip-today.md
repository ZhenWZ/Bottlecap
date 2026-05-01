---
description: Show today's drink log — one compact line per sip.
---

Run the script below. Pass `$ARGUMENTS` through verbatim.

The script's stdout is the user's view. **Do not re-print, paraphrase, or
summarize it.** Reply with a single `🍾` and nothing else so Claude Code
refreshes the statusline. If the script exits non-zero, surface the stderr
message in one short line and do not retry.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cmd_today.py" "$ARGUMENTS"
```
