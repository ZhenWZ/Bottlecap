from __future__ import annotations


def format_logged_time(iso_ts: str, *, detail: str = "short") -> str:
    """Format an ISO timestamp from DB logs.

    detail='short' -> HH:MM
    detail='medium' -> MM-DD HH:MM
    """
    if "T" not in iso_ts:
        return iso_ts
    if detail == "medium" and len(iso_ts) >= 16:
        return iso_ts[5:16].replace("T", " ")
    if len(iso_ts) >= 16:
        return iso_ts[11:16]
    return iso_ts
