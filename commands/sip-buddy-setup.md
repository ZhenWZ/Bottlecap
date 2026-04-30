---
description: 一次性把 buddy 接到 ~/.claude/settings.json 的 statusLine（可加 --remove 卸载，--wrap 与现有 statusline 共存）。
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

  1. **用 sip-buddy 覆盖原有 statusline** — re-run the script with `--force`
  2. **把 sip-buddy 与原 statusline 叠在一起（wrap）** — re-run the script with `--wrap`
  3. **放弃** — do nothing further

  After the user picks, invoke the script once more with the corresponding flag (or skip for option 3). Don't ask any other question; don't loop.

- **Exit 1, 2, or 3**: surface the stderr/stdout message in one short line. Do not retry.

For all paths: do not paraphrase or re-print the script's normal stdout — the user already sees it.
