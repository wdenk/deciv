"""ESA WorldCover 2021 (v200): Landbedeckung, 10 m, als Überblicksstufe eines Cloud-Optimized GeoTIFF.

Je 3°-Kachel liegt auf AWS eine COG-Datei (rund 100 MB, Stufe 0 = 10 m). Gelesen werden nur der
Dateikopf (alle IFDs samt Kachel-Offsets) und die Datenkacheln einer Überblicksstufe per HTTP-Range.
Die Überblicksstufen enthalten Klassencodes (Modus der feineren Pixel, kein Mittelwert; Machbarkeit
M1, docs/research/machbarkeit-worldcover.md). Das Mosaik der Kacheln im Fenster des Profils wird als
Zeichenraster gespeichert (Format wie NLCD, 00 §5.7.5).
"""

from __future__ import annotations

import json
import math

from ..core import profile as profile_mod
from ..core import tiff
from ..core.geo import LAEA
from ..core.source import Source, SourceInfo

BASE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021"
GRID_URL = f"{BASE}/esa_worldcover_grid.geojson"
GRID_FILE = "esa_worldcover_grid.geojson"
TILE_DEG = 3

# IFD-Index der Überblicksstufe. Stufe 5 = 1125 x 1125 Pixel je 3°-Kachel (0,297 km N-S, 0,187 km
# O-W bei 51° N; Entwurf §6.7). Gröbere Stufen unterschätzen bebaute Flächen (M1, Tabelle 2f): auf
# Stufe 6 ist der Bebaut-Anteil rund ein Fünftel kleiner als auf Stufe 3.
LEVEL = 5

# Kopfabruf: erst 64 kB, bei Bedarf mehr (alle IFDs samt Offset-Tabellen lagen bei M1 in 256 kB).
HEAD_SIZES = (65536, 262144, 1048576)

# Klassencode -> ein Zeichen (Speicher: eine Rasterzeile = ein kurzer String). 0 = keine Daten
# (fehlende Kachel, offene See ohne Beobachtung); küstennah steht 80 (Wasser).
LEGEND = {0: ".", 10: "t", 20: "s", 30: "g", 40: "c", 50: "b", 60: "k", 70: "i",
          80: "w", 90: "f", 95: "m", 100: "l"}
CLASSES = {
    0: "Keine Daten", 10: "Baumbedeckung", 20: "Strauchland", 30: "Grasland", 40: "Ackerland",
    50: "Bebaut", 60: "Vegetationsarm/Kahlfläche", 70: "Schnee und Eis", 80: "Dauerhaftes Gewässer",
    90: "Krautiges Feuchtgebiet", 95: "Mangroven", 100: "Moos und Flechten",
}

# Äußerste Punkte je Land (lon_min, lat_min, lon_max, lat_max): Selfkant, Haldenwanger Eck, Neißeaue,
# List auf Sylt. Aus ihnen und dem Profil (Projektion, Kartenrand) folgt das Abrufgebiet.
COUNTRY_BBOX = {"DE": (5.866, 47.270, 15.042, 55.059)}


def window(prof: profile_mod.Profile | None = None) -> tuple[float, float, float, float]:
    """(lon_min, lat_min, lon_max, lat_max) des Abrufgebiets: das Kartenrechteck samt Rand.

    Das Land (Rechteck aus COUNTRY_BBOX) wird in die Kartenprojektion gebracht, um `margin_km`
    erweitert und der Rand des so entstehenden Rechtecks zurück nach lon/lat gerechnet; die
    Ecken der Karte liegen wegen der Projektion weiter außen als die Kantenmitten. Nach außen auf
    0,01° gerundet und nie größer als `bbox_lonlat` des Profils. Ohne bekanntes Landesrechteck oder
    Projektion gilt `bbox_lonlat`.
    """
    prof = prof or profile_mod.get()
    box = COUNTRY_BBOX.get(prof.country)
    if box is None or prof.projection != "laea":
        return tuple(prof.bbox_lonlat)
    proj = LAEA(**prof.projection_params)
    n = 48

    def boundary(b):
        for i in range(n + 1):
            t = i / n
            x, y = b[0] + t * (b[2] - b[0]), b[1] + t * (b[3] - b[1])
            yield x, b[1]
            yield x, b[3]
            yield b[0], y
            yield b[2], y

    pts = [proj(lon, lat) for lon, lat in boundary(box)]
    m = prof.margin_km * 1000
    x0, x1 = min(p[0] for p in pts) - m, max(p[0] for p in pts) + m
    y0, y1 = min(p[1] for p in pts) - m, max(p[1] for p in pts) + m
    ll = [proj.inverse(e, nn) for e, nn in boundary((x0, y0, x1, y1))]
    b = prof.bbox_lonlat
    lon_min = max(b[0], math.floor(min(p[0] for p in ll) * 100) / 100)
    lat_min = max(b[1], math.floor(min(p[1] for p in ll) * 100) / 100)
    lon_max = min(b[2], math.ceil(max(p[0] for p in ll) * 100) / 100)
    lat_max = min(b[3], math.ceil(max(p[1] for p in ll) * 100) / 100)
    return lon_min, lat_min, lon_max, lat_max


def tile_name(lon0: int, lat0: int) -> str:
    """Kachelname aus der Südwestecke: N51E009, S03W060."""
    return f"{'N' if lat0 >= 0 else 'S'}{abs(lat0):02d}{'E' if lon0 >= 0 else 'W'}{abs(lon0):03d}"


def tile_names(win: tuple[float, float, float, float]) -> list[tuple[str, int, int]]:
    """Alle 3°-Kacheln, die das Fenster schneiden: [(Name, lon0, lat0)], Süd nach Nord, West nach Ost."""
    lon_min, lat_min, lon_max, lat_max = win
    out = []
    lat0 = math.floor(lat_min / TILE_DEG) * TILE_DEG
    while lat0 < lat_max:
        lon0 = math.floor(lon_min / TILE_DEG) * TILE_DEG
        while lon0 < lon_max:
            out.append((tile_name(lon0, lat0), lon0, lat0))
            lon0 += TILE_DEG
        lat0 += TILE_DEG
    return out


def tile_url(name: str) -> str:
    return f"{BASE}/map/ESA_WorldCover_10m_2021_v200_{name}_Map.tif"


def head_rel(name: str, size: int) -> str:
    return f"v200/{name}/head_{size}.bin"


def data_rel(name: str, level: int, k: int) -> str:
    return f"v200/{name}/L{level}_{k}.bin"


def _range(offset: int, length: int) -> dict:
    return {"Range": f"bytes={offset}-{offset + length - 1}"}


class _NeedMore(Exception):
    """Der gelesene Kopf reicht nicht bis zum angeforderten Byte."""


def _parse_head(data: bytes) -> list[tiff.Ifd]:
    def read(offset: int, length: int) -> bytes:
        if offset + length > len(data):
            raise _NeedMore
        return data[offset:offset + length]

    return tiff.read_ifds(read)


class WorldCover(Source):
    info = SourceInfo(
        id="worldcover",
        title="ESA WorldCover 2021 (v200), Landbedeckung 10 m",
        publisher="Europäische Weltraumorganisation (ESA), WorldCover-Konsortium",
        homepage="https://esa-worldcover.org/",
        license=(
            "CC BY 4.0 (Namensnennung erforderlich). © ESA WorldCover project 2021 / Contains modified "
            "Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. "
            "Zanaga, D. et al., 2022, ESA WorldCover 10 m 2021 v200, doi:10.5281/zenodo.7254221"
        ),
        description=(
            "Weltweite Landbedeckungskarte aus Sentinel-1- und Sentinel-2-Daten (10 m, 11 Klassen). Verwendet wird "
            f"die Überblicksstufe {LEVEL} der Cloud-Optimized-GeoTIFF-Kacheln (rund 0,3 km je Pixel, "
            "geographische Koordinaten WGS84, der häufigste Klassencode je Übersichtspixel) für Deutschland "
            "samt Kartenrand. Aus den Pixeln unter jedem Sechseck folgen Waldanteil, Ackerland, Grünland, "
            "Bebauung und das Biom des Feldes."
        ),
        used_for=["Landbedeckung der Felder (Biome)", "Anteile Wald, Acker, Grünland und Bebauung"],
    )

    # ---- Abruf -------------------------------------------------------------------------------
    def fetch(self, force=False):
        grid = self.download(GRID_URL, GRID_FILE, force=force)
        existing = _grid_tiles(grid)
        for name, _, _ in tile_names(window()):
            if name not in existing:
                print(f"    {name}: keine Kachel in der WorldCover-Liste (See/Ausland), übersprungen")
                continue
            ifds = self._fetch_head(name, force)
            ifd = self._level(ifds, name)
            for k, count in enumerate(ifd.counts):
                if count:
                    self.download(tile_url(name), data_rel(name, LEVEL, k), force=force,
                                  headers=_range(ifd.offsets[k], count), expect_binary=True)

    def _fetch_head(self, name: str, force: bool) -> list[tiff.Ifd]:
        for size in HEAD_SIZES:
            path = self.download(tile_url(name), head_rel(name, size), force=force,
                                 headers=_range(0, size), expect_binary=True)
            try:
                return _parse_head(path.read_bytes())
            except _NeedMore:
                continue
        raise ValueError(f"{name}: IFDs liegen nicht in den ersten {HEAD_SIZES[-1]} Bytes")

    # ---- Verarbeitung ------------------------------------------------------------------------
    def _load_head(self, name: str) -> tuple[list[tiff.Ifd], str]:
        for size in HEAD_SIZES:
            path = self.raw_dir / head_rel(name, size)
            if path.exists():
                try:
                    return _parse_head(path.read_bytes()), head_rel(name, size)
                except _NeedMore:
                    continue
        raise FileNotFoundError(f"{name}: Kopf nicht im Cache – run: uv run python -m pipeline fetch worldcover")

    @staticmethod
    def _level(ifds: list[tiff.Ifd], name: str) -> tiff.Ifd:
        if len(ifds) <= LEVEL:
            raise ValueError(f"{name}: nur {len(ifds)} Bildstufen, Stufe {LEVEL} fehlt")
        return ifds[LEVEL]

    def process(self):
        grid = self.raw_dir / GRID_FILE
        if not grid.exists():
            raise FileNotFoundError(f"{GRID_FILE} fehlt – run: uv run python -m pipeline fetch worldcover")
        existing = _grid_tiles(grid)
        win = window()
        tiles = tile_names(win)
        lon_w = min(t[1] for t in tiles)
        lat_n = max(t[2] for t in tiles) + TILE_DEG
        ncols = (max(t[1] for t in tiles) + TILE_DEG - lon_w) // TILE_DEG
        nrows = (lat_n - min(t[2] for t in tiles)) // TILE_DEG

        files = [GRID_FILE]
        heads = {}
        size = None
        for name, lon0, lat0 in tiles:
            if name not in existing:
                continue
            ifds, head_file = self._load_head(name)
            files.append(head_file)
            ifd = self._level(ifds, name)
            if size is None:
                size = ifd.width
            if not (ifd.width == ifd.height == size):
                raise ValueError(f"{name}: Stufe {LEVEL} hat {ifd.width} x {ifd.height} Pixel, erwartet {size} x {size}")
            self._check_geo(name, lon0, lat0, ifds[0], ifd)
            heads[name] = ifd
        if size is None:
            raise ValueError("keine WorldCover-Kachel im Fenster " + repr(win))

        dx = TILE_DEG / size
        mosaic = [bytearray(ncols * size) for _ in range(nrows * size)]
        for name, lon0, lat0 in tiles:
            if name not in heads:
                continue  # Kachel existiert nicht: bleibt 0 = keine Daten
            ifd = heads[name]
            ox = (lon0 - lon_w) // TILE_DEG * size  # Versatz aus dem Namen, nicht aus der Ladereihenfolge
            oy = (lat_n - (lat0 + TILE_DEG)) // TILE_DEG * size
            for ty in range(tiff.tiles_down(ifd)):
                for tx in range(tiff.tiles_across(ifd)):
                    k = tiff.tile_index(ifd, tx, ty)
                    if not ifd.counts[k]:
                        continue  # nie belegte Kachel: 0
                    rel = data_rel(name, LEVEL, k)
                    path = self.raw_dir / rel
                    if not path.exists():
                        raise FileNotFoundError(f"{rel} fehlt – run: uv run python -m pipeline fetch worldcover")
                    files.append(rel)
                    px = tiff.decode_tile(path.read_bytes(), ifd)
                    vw = min(ifd.tile_w, ifd.width - tx * ifd.tile_w)  # Randkachel: nur der belegte Teil
                    vh = min(ifd.tile_h, ifd.height - ty * ifd.tile_h)
                    for r in range(vh):
                        row = mosaic[oy + ty * ifd.tile_h + r]
                        c0 = ox + tx * ifd.tile_w
                        row[c0:c0 + vw] = px[r * ifd.tile_w:r * ifd.tile_w + vw]

        eps = 1e-9
        ca = max(0, math.floor((win[0] - lon_w) / dx + eps))
        cb = min(ncols * size, math.ceil((win[2] - lon_w) / dx - eps))
        ra = max(0, math.floor((lat_n - win[3]) / dx + eps))
        rb = min(nrows * size, math.ceil((lat_n - win[1]) / dx - eps))

        table = bytearray(b"." * 256)
        for code, ch in LEGEND.items():
            table[code] = ord(ch)
        unknown: set[int] = set()
        rows = []
        for r in range(ra, rb):
            row = bytes(mosaic[r][ca:cb])
            unknown |= set(row) - LEGEND.keys()
            rows.append(row.translate(bytes(table)).decode("ascii"))
        if unknown:
            print(f"    warning: unbekannte WorldCover-Codes als 'keine Daten' behandelt: {sorted(unknown)}")
        return {
            "vintage": "ESA WorldCover 2021 (v200), Überblicksstufe %d" % LEVEL,
            "_files": files,
            "scheme": "worldcover",
            "level": LEVEL,
            "crs": "EPSG:4326",
            # Mitte von Pixel (0, 0); die Dateien geben die Pixelecke an (PixelIsArea), daher + dx / 2.
            "x0": round(lon_w + ca * dx + dx / 2, 9),
            "y0": round(lat_n - ra * dx - dx / 2, 9),
            "dx": round(dx, 12),
            "dy": -round(dx, 12),
            "cols": cb - ca,
            "legend": {ch: code for code, ch in LEGEND.items()},
            "classes": {str(c): n for c, n in CLASSES.items()},
            "rows": rows,
        }

    @staticmethod
    def _check_geo(name: str, lon0: int, lat0: int, base: tiff.Ifd, ifd: tiff.Ifd) -> None:
        """Georeferenz der Datei gegen den Kachelnamen prüfen (Pixelecke, WGS84, PixelIsArea)."""
        keys = base.geokeys or {}
        if keys.get(2048) != 4326 or keys.get(1025) != 1:
            raise ValueError(f"{name}: erwartet EPSG:4326 und RasterPixelIsArea, gefunden {keys}")
        if base.tiepoint is None or base.scale is None:
            raise ValueError(f"{name}: Stufe 0 ohne Tiepoint/Pixelgröße")
        i, j, _k, x, y, _z = base.tiepoint
        if (i, j) != (0, 0) or abs(x - lon0) > 1e-6 or abs(y - (lat0 + TILE_DEG)) > 1e-6:
            raise ValueError(f"{name}: Tiepoint {base.tiepoint} passt nicht zur Kachel ({lon0}, {lat0 + TILE_DEG})")
        step = base.scale[0] * base.width / ifd.width  # Pixelgröße der Stufe
        if abs(step * ifd.width - TILE_DEG) > 1e-6 or abs(base.scale[1] * base.height / ifd.height - step) > 1e-9:
            raise ValueError(f"{name}: Stufe {LEVEL} deckt nicht genau {TILE_DEG}° (Pixelgröße {step})")


def _grid_tiles(path) -> set[str]:
    doc = json.loads(path.read_text())
    return {f["properties"]["ll_tile"] for f in doc["features"]}
