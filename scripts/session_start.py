#!/usr/bin/env python3
"""SessionStart hook — gently nudge Claude to ask about drinks if it's been
> 4 hours since the last `/sip`. Per SPEC §4 / §10:

  "SessionStart：检查 last_log_at，若 > 4h，注入一行温和上下文给 Claude，
   让 Claude 在第一轮回复时顺嘴问一句"刚才那段时间喝了啥？""

The script writes one of two things to stdout:
- A short context hint (plain text) when a nudge is warranted.
- A JSON control block so Claude Code's hook layer doesn't surface anything
  to the user when there's nothing to nudge about.

We always exit 0; this hook is best-effort and must never fail a session.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

NUDGE_HOURS = 4


def _hours_since_last_log() -> float | None:
    """Return hours since the most recent drink_log, or None if there's no
    history. Fail-silent on any DB error — a broken hook should never break
    Claude Code startup."""
    try:
        from core import db  # type: ignore[import-not-found]
    except Exception:
        return None
    try:
        with db.connect() as conn:
            row = conn.execute(
                "SELECT logged_at FROM drink_logs ORDER BY logged_at DESC LIMIT 1"
            ).fetchone()
    except Exception:
        return None
    if row is None:
        return None
    try:
        last = datetime.fromisoformat(row["logged_at"])
    except (TypeError, ValueError):
        return None
    delta = datetime.now(last.tzinfo) - last if last.tzinfo else datetime.now() - last
    return max(0.0, delta.total_seconds() / 3600.0)


def main() -> int:
    hours = _hours_since_last_log()
    if hours is None or hours < NUDGE_HOURS:
        # Nothing to nudge about — keep the hook silent.
        sys.stdout.write(json.dumps({"continue": True, "suppressOutput": True}))
        return 0

    # Plain text on stdout becomes additional system context. Keep it short
    # and observational so Claude can weave it in naturally instead of
    # robotically asking. The user-facing principle from SPEC §3.1: "让
    # Claude 在自然对话里顺嘴问一句——而不是粗暴弹窗."
    if hours >= 24:
        gap = f"{hours / 24:.1f} days"
    else:
        gap = f"{hours:.1f} hours"
    sys.stdout.write(
        f"It's been about {gap} since the user logged a drink with /sip. "
        "If the conversation calls for it, naturally ask what they sipped on "
        "during that gap — don't force it.\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
