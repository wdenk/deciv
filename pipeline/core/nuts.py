"""NUTS tables for Germany: state abbreviations, AGS state keys, the 2021 -> 2024 code translation.

The translation is applied to identifiers only, never to values.
"""

from __future__ import annotations

import re
from typing import Iterable

NUTS1_ABBR: dict[str, str] = {
    "DE1": "BW", "DE2": "BY", "DE3": "BE", "DE4": "BB", "DE5": "HB", "DE6": "HH", "DE7": "HE", "DE8": "MV",
    "DE9": "NI", "DEA": "NW", "DEB": "RP", "DEC": "SL", "DED": "SN", "DEE": "ST", "DEF": "SH", "DEG": "TH",
}

AGS_LAND_TO_NUTS1: dict[str, str] = {
    "01": "DEF", "02": "DE6", "03": "DE9", "04": "DE5", "05": "DEA", "06": "DE7", "07": "DEB", "08": "DE1",
    "09": "DE2", "10": "DEC", "11": "DE3", "12": "DE4", "13": "DE8", "14": "DED", "15": "DEE", "16": "DEG",
}

NUTS2021_TO_2024: dict[str, str] = {
    "DEG04": "DEG0S", "DEG0B": "DEG0Q", "DEG0F": "DEG0T", "DEG0H": "DEG0V", "DEG0I": "DEG0U",
    "DEG0N": "DEG0R", "DEG0P": "DEG0R",
}

NUTS3_RE = re.compile(r"^[A-Z]{2}[0-9A-Z]{3}$")
CITY_ID_RE = re.compile(r"^(?:[A-Z]{2}\d{3}MC?|[A-Z]{2}[0-9A-Z]{3})$")


def to_2024(code: str) -> str:
    """NUTS 2024 code for a 2021 code (unchanged if it was not renamed). Identifiers only."""
    return NUTS2021_TO_2024.get(code, code)


def codes_to_2024(codes: Iterable[str]) -> list[str]:
    """Translate, drop duplicates (merged regions), sort."""
    return sorted({to_2024(c) for c in codes})


def level(code: str) -> int:
    """NUTS level: "DE" -> 0, "DE1" -> 1, "DE11" -> 2, "DE111" -> 3."""
    return len(code) - 2


def parent(code: str, lvl: int) -> str:
    return code[: lvl + 2]
