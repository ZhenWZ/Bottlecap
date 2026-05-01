---
description: A year of sips as a heatmap, with a Spotify-Wrapped-style highlight that rotates each run.
argument-hint: "[YYYY] [--highlight=<seed>]"
---

Run the script below. Pass `$ARGUMENTS` through verbatim.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cmd_year.py" "$ARGUMENTS"
```

Stdout is the user's view. **Do not re-print, paraphrase, or summarize it.** Reply with a single `🍾` and nothing else so Claude Code refreshes the statusline. If the script exits non-zero, surface the stderr message in one short line and do not retry.
