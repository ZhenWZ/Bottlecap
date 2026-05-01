---
description: View / list drink recipes, or guide the user through creating a new one.
argument-hint: "<name> | new [<name> --category <cat> ...flags] | list"
---

Run the script below. Pass `$ARGUMENTS` through verbatim.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cmd_recipe.py" "$ARGUMENTS"
```

## How to handle the script's output

### `RECIPE_GUIDE:` — guided creation flow

If stdout starts with `RECIPE_GUIDE:`, the user typed `/sip-recipe new` with no flags. Walk them through a multi-turn chat:

1. Ask in plain chat: **"What's the drink called?"** — wait for the user's reply.
2. Call `AskUserQuestion` once for category, with these nine options (single-select): coffee, tea, milktea, soda, beer, spirit, cocktail, wine, other.
3. Ask in plain chat: **"What goes in it? Send one ingredient per line. Reply with `done` (or empty) when you're finished."** Keep accumulating ingredients across the user's replies until they say `done` or send an empty line.
4. Ask in plain chat: **"Any notes? (Reply `-` to skip.)"**

After every answer is gathered, re-invoke the script with the assembled flag form:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cmd_recipe.py" new "<name>" --category <cat> --ingredient "..." --ingredient "..." --notes "..."
```

If the user says `--drink` at any point, append `--drink` so the script logs it immediately after creating. After the script exits 0, reply with a single `🍾` so the statusline refreshes.

### Plain output (view / list / flag-form new)

Stdout is the user's view. **Do not re-print, paraphrase, or summarize it.** Reply with a single `🍾` and nothing else so Claude Code refreshes the statusline. If the script exits non-zero, surface the stderr message in one short line and do not retry.

The legacy `bartender` subcommand has moved to `/bartender` — if a user types `/sip-recipe bartender`, point them there.
