---
description: Toggle the buddy that pins your latest sip to the statusline.
argument-hint: on|off|toggle|status
---

Run the script below. Pass `$ARGUMENTS` through verbatim. **Do not re-print,
paraphrase, or summarize the output** — your reply after the tool call should
be empty. If the script exits non-zero, surface the stderr message in one
short line.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cmd_buddy.py" "$ARGUMENTS"
```
