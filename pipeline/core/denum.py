"""Parsing of German-formatted numbers ("1.234,56").

The dot is always a thousands separator, the comma always the decimal separator. Blocked or missing
values (SECRET, values in parentheses) are None, never 0. Anything else unknown raises ValueError so
that a format change in a source file does not go unnoticed.
"""

from __future__ import annotations

import re

SECRET = frozenset({"", "-", "–", "—", "KLAMMERN", ".", "x", "X", "/", "...", "…"})

_NUMBER_RE = re.compile(r"^-?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?$")


def parse_de_number(text: str | None) -> float | None:
    if text is None:
        return None
    s = text.strip()
    if s in SECRET or (s.startswith("(") and s.endswith(")")):
        return None
    if not _NUMBER_RE.match(s):
        raise ValueError(f"not a German number: {text!r}")
    return float(s.replace(".", "").replace(",", "."))


def parse_de_int(text: str | None) -> int | None:
    value = parse_de_number(text)
    if value is None:
        return None
    if not value.is_integer():
        raise ValueError(f"not an integer: {text!r}")
    return int(value)
