---
description: View / create / list drink recipes, or `bartender` to ask the LLM to compose one.
argument-hint: "<name> | new <name> --category <cat> [...flags] | list | bartender [--mood ..] [--style ..]"
---

Run the script below. Pass `$ARGUMENTS` through verbatim.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cmd_recipe.py" "$ARGUMENTS"
```

## How to handle the script's output

- **If stdout starts with `BARTENDER:`** — the user asked the bartender for a
  suggestion. Read the indented YAML block (time / weekday / project /
  branch / recent / available_categories / mood / style). Compose **one**
  drink choice and reply with it directly in chat:
  - Two short paragraphs only: name + why-this-fits, then how-to-make.
  - Plain text — no tables, no headers, no code fences.
  - End with one line hinting the user can run `/sip <name>` to log it.
  - Stay inside the catalog's `available_categories` unless the suggestion
    is clearly a small variation on a classic. Don't invent obscure drinks.

- **Otherwise** (view / new / list output) — stdout is the user's view. **Do
  not re-print, paraphrase, or summarize it.** Reply with a single `🍾` and
  nothing else so Claude Code refreshes the statusline. If the script exits
  non-zero, surface the stderr message in one short line and do not retry.
