---
description: Roll-up of a month's sips — counts by category & rarity, top drinks, soulmate project.
argument-hint: "[YYYY-MM]"
---

Run the script below. Pass `$ARGUMENTS` through verbatim — empty defaults to
last month per SPEC §4.

The script's stdout is the user's view. **Do not re-print, paraphrase, or
summarize it.** Reply with a single `🍾` and nothing else. If the script
exits non-zero, surface the stderr message in one short line and do not retry.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cmd_month.py" "$ARGUMENTS"
```
