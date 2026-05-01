---
description: View / create / list drink recipes. `new --drink` creates and immediately logs.
argument-hint: "<name> | new <name> --category <cat> [...flags] | list"
---

Run the script below. Pass `$ARGUMENTS` through verbatim.

The script's stdout is the user's view. **Do not re-print, paraphrase, or
summarize it.** Reply with a single `🍾` and nothing else. If the script
exits non-zero, surface the stderr message in one short line and do not retry.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cmd_recipe.py" "$ARGUMENTS"
```
