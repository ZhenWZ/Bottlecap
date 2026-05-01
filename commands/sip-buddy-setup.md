---
description: One-shot install — wire the buddy into ~/.claude/settings.json's statusLine. `--remove` uninstalls; `--wrap` coexists with an existing statusline.
argument-hint: [--wrap | --force | --remove]
---

Run the script below, passing `$ARGUMENTS` through verbatim.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cmd_buddy_setup.py" "$ARGUMENTS"
```

## How to handle the result

- **Exit 0**: success. Stay silent (the script already printed what the user needs).
- **Exit 4 (conflict)**: a foreign statusLine already exists. The script's stdout has two lines:
  - `CONFLICT: ...`
  - `EXISTING: <json of the existing statusLine>`

  Show the existing config to the user (one short line) and call `AskUserQuestion` with these three options:

  1. **Overwrite the existing statusline with sip-buddy** — re-run the script with `--force`
  2. **Wrap sip-buddy alongside the existing statusline** — re-run the script with `--wrap` (then ask the wrap-priority follow-up below)
  3. **Cancel** — do nothing further

  After the user picks, invoke the script once more with the corresponding flag (or skip for option 3). Don't ask any other question; don't loop.

- **Exit 1, 2, or 3**: surface the stderr/stdout message in one short line. Do not retry.

## Wrap-priority follow-up (only when wrap was just chosen)

Whenever you re-invoke the script with `--wrap` (whether triggered by the conflict prompt or because the user typed `/sip-buddy-setup --wrap` directly), and the script exited 0, call `AskUserQuestion` exactly once with this question:

> "If the terminal gets too narrow to fit both the buddy and the existing statusline, which should win?"

- **Keep the buddy visible (hide the existing statusline)** — re-run the script as `--wrap --wrap-priority=buddy`
- **Keep the existing statusline visible (hide the buddy)** — re-run the script as `--wrap --wrap-priority=hud`

The default if the user dismisses the question is `buddy`. The follow-up only runs once per setup; do not loop.

For all paths: do not paraphrase or re-print the script's normal stdout — the user already sees it.
