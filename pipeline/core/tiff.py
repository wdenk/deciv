"""Kleiner GeoTIFF-Leser (nur Standardbibliothek).

Liest die IFD-Kette eines klassischen TIFF (kein BigTIFF) aus Bytes und dekodiert einzelne
Kacheln (Compression 1 oder 8/32946 Deflate, Predictor 1 oder 2, 8 Bit, 1 Band). Der Leser holt
Bytes nie selbst: `read_ifds` bekommt eine Funktion `read(offset, length) -> bytes`. So lässt sich
dieselbe Logik auf einer Datei im Speicher (Tests), einer Datei auf der Platte oder einem
HTTP-Range-Abruf (Cloud-Optimized GeoTIFF) betreiben.

Georeferenz: `tiepoint` (Tag 33922), `scale` (33550) und `geokeys` (34735) werden roh geliefert.
Bei RasterPixelIsArea (GeoKey 1025 = 1) bezieht sich der Tiepoint auf die Pixelecke oben links,
nicht auf die Pixelmitte; diese Umrechnung ist Sache des Aufrufers. Überblicks-IFDs eines COG
tragen meist keine eigenen Geotags (dann sind `tiepoint`, `scale`, `geokeys` None).
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from itertools import accumulate
from typing import Callable

T_WIDTH, T_HEIGHT, T_BITS, T_COMPRESSION = 256, 257, 258, 259
T_SAMPLES, T_PREDICTOR = 277, 317
T_TILE_W, T_TILE_H, T_TILE_OFFSETS, T_TILE_COUNTS = 322, 323, 324, 325
T_SCALE, T_TIEPOINT, T_GEOKEYS = 33550, 33922, 34735

_WANTED = {T_WIDTH, T_HEIGHT, T_BITS, T_COMPRESSION, T_SAMPLES, T_PREDICTOR,
           T_TILE_W, T_TILE_H, T_TILE_OFFSETS, T_TILE_COUNTS, T_SCALE, T_TIEPOINT, T_GEOKEYS}

# TIFF-Feldtyp -> (struct-Zeichen, Größe in Bytes); 5/10 (Brüche) braucht die Anwendung hier nicht.
_TYPES = {1: ("B", 1), 2: ("s", 1), 3: ("H", 2), 4: ("I", 4), 6: ("b", 1), 7: ("B", 1),
          8: ("h", 2), 9: ("i", 4), 11: ("f", 4), 12: ("d", 8)}

DEFLATE = (8, 32946)


@dataclass
class Ifd:
    width: int
    height: int
    tile_w: int
    tile_h: int
    offsets: list[int]
    counts: list[int]
    compression: int
    predictor: int
    tiepoint: tuple[float, ...] | None
    scale: tuple[float, ...] | None
    geokeys: dict[int, int] | None
    bits: int = 8
    samples: int = 1


def _exact(read: Callable[[int, int], bytes], offset: int, length: int) -> bytes:
    raw = read(offset, length)
    if len(raw) != length:
        raise ValueError(f"TIFF gekürzt: {len(raw)} statt {length} Bytes ab {offset}")
    return raw


def _values(bo: str, typ: int, count: int, field: bytes, read: Callable[[int, int], bytes]):
    if typ not in _TYPES:
        raise NotImplementedError(f"TIFF-Feldtyp {typ} wird nicht unterstützt")
    fmt, size = _TYPES[typ]
    total = size * count
    raw = field[:total] if total <= 4 else _exact(read, struct.unpack(bo + "I", field)[0], total)
    if typ == 2:
        return raw
    return struct.unpack(f"{bo}{count}{fmt}", raw)


def read_ifds(read: Callable[[int, int], bytes]) -> list[Ifd]:
    """Liest alle IFDs der Kette. `read(offset, length)` liefert genau `length` Bytes."""
    head = _exact(read, 0, 8)
    if head[:2] == b"II":
        bo = "<"
    elif head[:2] == b"MM":
        bo = ">"
    else:
        raise ValueError(f"kein TIFF (Kopf {head[:2]!r})")
    magic = struct.unpack(bo + "H", head[2:4])[0]
    if magic != 42:
        raise NotImplementedError(f"TIFF-Magic {magic} (BigTIFF?) wird nicht unterstützt")
    offset = struct.unpack(bo + "I", head[4:8])[0]
    ifds: list[Ifd] = []
    seen: set[int] = set()
    while offset and offset not in seen:
        seen.add(offset)
        n = struct.unpack(bo + "H", _exact(read, offset, 2))[0]
        raw = _exact(read, offset + 2, 12 * n + 4)
        tags: dict[int, tuple] = {}
        for i in range(n):
            tag, typ, count = struct.unpack(bo + "HHI", raw[12 * i:12 * i + 8])
            if tag in _WANTED:
                tags[tag] = _values(bo, typ, count, raw[12 * i + 8:12 * i + 12], read)
        ifds.append(_make_ifd(tags))
        offset = struct.unpack(bo + "I", raw[12 * n:12 * n + 4])[0]
    return ifds


def _make_ifd(tags: dict[int, tuple]) -> Ifd:
    for tag in (T_WIDTH, T_HEIGHT, T_TILE_W, T_TILE_H, T_TILE_OFFSETS, T_TILE_COUNTS):
        if tag not in tags:
            raise ValueError(f"TIFF-Tag {tag} fehlt (nur gekachelte TIFFs werden gelesen)")
    geokeys = None
    if T_GEOKEYS in tags:
        d = tags[T_GEOKEYS]
        n = d[3]
        # Jeder Eintrag: (KeyID, TIFFTagLocation, Count, Value/Offset). Nur Einträge mit
        # Location 0 tragen den Wert selbst (alle hier gebrauchten Schlüssel sind SHORT).
        geokeys = {d[4 + 4 * i]: d[7 + 4 * i] for i in range(n) if d[5 + 4 * i] == 0}
    return Ifd(
        width=tags[T_WIDTH][0], height=tags[T_HEIGHT][0],
        tile_w=tags[T_TILE_W][0], tile_h=tags[T_TILE_H][0],
        offsets=list(tags[T_TILE_OFFSETS]), counts=list(tags[T_TILE_COUNTS]),
        compression=tags.get(T_COMPRESSION, (1,))[0], predictor=tags.get(T_PREDICTOR, (1,))[0],
        tiepoint=tuple(tags[T_TIEPOINT]) if T_TIEPOINT in tags else None,
        scale=tuple(tags[T_SCALE]) if T_SCALE in tags else None,
        geokeys=geokeys,
        bits=tags.get(T_BITS, (1,))[0], samples=tags.get(T_SAMPLES, (1,))[0],
    )


def tiles_across(ifd: Ifd) -> int:
    return -(-ifd.width // ifd.tile_w)


def tiles_down(ifd: Ifd) -> int:
    return -(-ifd.height // ifd.tile_h)


def tile_index(ifd: Ifd, tx: int, ty: int) -> int:
    """Index der Kachel (Spalte tx, Zeile ty) in `offsets`/`counts` (zeilenweise)."""
    if not (0 <= tx < tiles_across(ifd) and 0 <= ty < tiles_down(ifd)):
        raise IndexError(f"Kachel ({tx}, {ty}) außerhalb von {tiles_across(ifd)} x {tiles_down(ifd)}")
    return ty * tiles_across(ifd) + tx


def decode_tile(data: bytes, ifd: Ifd) -> bytes:
    """Dekodiert eine Kachel zu tile_w * tile_h Bytes (8 Bit, 1 Band, zeilenweise).

    Randkacheln sind in der Datei auf die volle Kachelgröße aufgefüllt; die gültige Teilfläche
    wählt der Aufrufer (min(tile_w, width - tx * tile_w) usw.).
    """
    if ifd.bits != 8 or ifd.samples != 1:
        raise NotImplementedError(f"nur 8 Bit und 1 Band (gefunden: {ifd.bits} Bit, {ifd.samples} Bänder)")
    if ifd.compression == 1:
        raw = data
    elif ifd.compression in DEFLATE:
        raw = zlib.decompress(data)
    else:
        raise NotImplementedError(f"Compression {ifd.compression} wird nicht unterstützt")
    w, h = ifd.tile_w, ifd.tile_h
    if len(raw) != w * h:
        raise ValueError(f"Kachel hat {len(raw)} Bytes, erwartet {w * h}")
    if ifd.predictor == 2:  # horizontale Differenzen je Zeile rückgängig machen
        raw = b"".join(bytes(v & 255 for v in accumulate(raw[r * w:(r + 1) * w])) for r in range(h))
    elif ifd.predictor != 1:
        raise NotImplementedError(f"Predictor {ifd.predictor} wird nicht unterstützt")
    return raw
