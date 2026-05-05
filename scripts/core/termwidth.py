from __future__ import annotations

import re
import unicodedata

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
RESET = "\x1b[0m"


def char_width(ch: str) -> int:
    if unicodedata.combining(ch):
        return 0
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    cp = ord(ch)
    if 0x2600 <= cp <= 0x27BF or 0x1F300 <= cp <= 0x1FAFF:
        return 2
    return 1


def visible_width(line: str) -> int:
    return sum(char_width(ch) for ch in ANSI_RE.sub("", line))


def _tokenize(line: str) -> list[tuple[str, bool]]:
    out: list[tuple[str, bool]] = []
    pos = 0
    while pos < len(line):
        m = ANSI_RE.match(line, pos)
        if m:
            out.append((m.group(0), True))
            pos = m.end()
            continue
        ch = line[pos]
        if out and (not out[-1][1]):
            out[-1] = (out[-1][0] + ch, False)
        else:
            out.append((ch, False))
        pos += 1
    return out


def truncate_right(line: str, max_width: int) -> str:
    if max_width <= 0:
        return ""
    tokens = _tokenize(line)
    out: list[str] = []
    width = 0
    full = visible_width(line)
    need_ellipsis = full > max_width
    budget = max_width - 1 if need_ellipsis and max_width > 0 else max_width
    for tok, is_ansi in tokens:
        if is_ansi:
            out.append(tok)
            continue
        for ch in tok:
            cw = char_width(ch)
            if width + cw > budget:
                if need_ellipsis:
                    out.append("…")
                out.append(RESET)
                return "".join(out)
            out.append(ch)
            width += cw
    out.append(RESET)
    return "".join(out)


def truncate_left(line: str, max_width: int) -> str:
    if max_width <= 0:
        return ""
    if visible_width(line) <= max_width:
        return line
    plain = ANSI_RE.sub("", line)
    keep = max(0, max_width - 1)
    chars: list[str] = []
    w = 0
    for ch in reversed(plain):
        cw = char_width(ch)
        if w + cw > keep:
            break
        chars.append(ch)
        w += cw
    return "…" + "".join(reversed(chars)) + RESET
