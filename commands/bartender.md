---
description: Ask the bartender — composes one drink for this moment, served as a paper receipt.
argument-hint: [--mood <mood>] [--style <style>]
---

Run the script below. Pass `$ARGUMENTS` through verbatim.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cmd_bartender.py" "$ARGUMENTS"
```

## How to handle the script's output

The script always emits two indented blocks:

1. `BARTENDER:` — YAML-ish context (time / weekday / project / branch / recent / available_categories / mood? / style? / ask).
2. `RECEIPT_TEMPLATE:` — an ASCII receipt skeleton with placeholders.

### Your job

Pick **exactly one** drink that fits the moment — either a catalog entry from `available_categories` or a small twist on a classic. Then render the receipt by filling every placeholder:

- `{DRINK_NAME}` — the chosen drink, centered (don't add quotes).
- `{INGREDIENT_n}` / `{AMOUNT_n}` — three rows, dotted-leader aligned. Drop the row entirely (delete the line) if the drink has fewer than three ingredients.
- `{MOOD_LINE}` — one short sentence (≤ 14 words) reflecting the moment back at the user. No clichés like "enjoy" or "cheers". Match the user's recent pattern (e.g. if they've been drinking coffee all day, the mood line acknowledges that).

### Strict response rules

- Reply with **only the rendered receipt** — no preamble, no "Here is…", no reasoning, no follow-up question.
- Keep the dotted-leader alignment — total receipt width should be ~30 cols.
- End with the literal `re-roll: /bartender` hint line that's already in the template.
- If the script exits non-zero, surface the stderr message in one short line and do not retry.
