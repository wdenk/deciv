"""Eurostat helpers: URLs, JSON-stat values and the bulk TSV download. No network access here."""

from __future__ import annotations

import gzip
import itertools
import urllib.parse
from pathlib import Path
from typing import Iterator

API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
BULK = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/"


def api_url(table: str, params: dict[str, str | list[str]]) -> str:
    pairs = [("format", "JSON"), ("lang", "de")]
    for key, value in params.items():
        for v in [value] if isinstance(value, str) else value:
            pairs.append((key, v))
    return API + table + "?" + urllib.parse.urlencode(pairs)


def bulk_url(table: str) -> str:
    return BULK + table + "?format=TSV&compressed=true"


def _categories(dim: dict) -> list[str]:
    """Category codes of a JSON-stat dimension, ordered by position."""
    index = dim["category"]["index"]
    if isinstance(index, dict):
        return sorted(index, key=index.__getitem__)
    return list(index)


def jsonstat_values(doc: dict) -> dict[tuple[str, ...], float | None]:
    """All cells of a JSON-stat 2.0 document, keyed by category codes in the order of doc["id"].

    `value` is either a list or a dict with sparse flat indices; absent cells (and ":") are None.
    """
    ids = doc["id"]
    cats = [_categories(doc["dimension"][d]) for d in ids]
    raw = doc["value"]
    out: dict[tuple[str, ...], float | None] = {}
    for flat, key in enumerate(itertools.product(*cats)):
        v = raw.get(str(flat)) if isinstance(raw, dict) else (raw[flat] if flat < len(raw) else None)
        out[key] = None if v is None or v == ":" else float(v)
    return out


def _cell(text: str) -> float | None:
    """"61234.5 p" -> 61234.5; ":" and ": c" -> None (the flag follows after a space)."""
    parts = text.split()
    if not parts or parts[0] == ":":
        return None
    return float(parts[0])


def read_bulk_tsv(path: Path) -> Iterator[tuple[dict[str, str], dict[str, float | None]]]:
    """Yield (dimension codes, {period: value}) per row of a Eurostat bulk TSV (gzip or plain)."""
    with open(path, "rb") as f:
        gzipped = f.read(2) == b"\x1f\x8b"
    opener = gzip.open if gzipped else open
    with opener(path, "rt", encoding="utf-8") as f:
        head = f.readline().rstrip("\r\n").split("\t")
        dims = [d.split("\\")[0] for d in head[0].split(",")]
        periods = [p.strip() for p in head[1:]]
        for line in f:
            line = line.rstrip("\r\n")
            if not line:
                continue
            cells = line.split("\t")
            codes = dict(zip(dims, cells[0].split(",")))
            yield codes, {p: _cell(c) for p, c in zip(periods, cells[1:])}
