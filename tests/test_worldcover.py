import contextlib
import io
import json
import math
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from pipeline.core import fetch, profile, source
from pipeline.core.geo import LAEA
from pipeline.sources import worldcover
from pipeline.sources.worldcover import WorldCover

CODES = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
TEST_LEVEL = 1  # synthetische Kacheln: IFD 0 = 12 x 12 Pixel, IFD 1 = 6 x 6 Pixel (0,5° je Pixel), Kacheln 4 x 4
W = 6
DX = 3.0 / W
GRID_NAMES = ["N51E012", "N48E009", "N51E009"]  # absichtlich nicht aufsteigend


def code_at(offset: int, col: int, row: int) -> int:
    """Pixelwert der synthetischen Kachel: eindeutig je (col, row), je Kachel verschoben."""
    return CODES[(col + 3 * row + offset) % len(CODES)]


def build_cog(lon0: float, lat_top: float, offset: int, *, predictor: int = 1, zero_tile: bool = False) -> bytes:
    """Kleines COG: zwei IFDs (12x12 mit Geotags, 6x6 ohne), Kacheln 4x4, uint8, Deflate, EPSG:4326, PixelIsArea."""
    levels = []
    for width, geo in ((12, True), (W, False)):
        step = 3.0 / width
        ncols = -(-width // 4)
        blobs = []
        for ty in range(ncols):
            for tx in range(ncols):
                rows = []
                for r in range(4):
                    row = []
                    for c in range(4):
                        gc, gr = tx * 4 + c, ty * 4 + r
                        # Außerhalb des Bildes: Füllwert 10 (gültiger Code, muss ignoriert werden)
                        row.append(10 if gc >= width or gr >= width else
                                   (code_at(offset, gc, gr) if width == W else 10))
                    rows.append(row)
                if predictor == 2:
                    rows = [[(v - (r[i - 1] if i else 0)) & 255 for i, v in enumerate(r)] for r in rows]
                blob = zlib.compress(bytes(v for r in rows for v in r))
                blobs.append(b"" if zero_tile and width == W and (tx, ty) == (0, 1) else blob)
        e = [(256, 4, [width]), (257, 4, [width]), (258, 3, [8]), (259, 3, [8]), (277, 3, [1]),
             (317, 3, [predictor]), (322, 4, [4]), (323, 4, [4]), (324, 4, None), (325, 4, None)]
        if geo:
            e += [(33550, 12, [step, step, 0.0]), (33922, 12, [0.0, 0.0, 0.0, lon0, lat_top, 0.0]),
                  (34735, 3, [1, 1, 0, 3, 1024, 0, 1, 2, 1025, 0, 1, 1, 2048, 0, 1, 4326])]
        levels.append((sorted(e), blobs))
    base = 8 + sum(2 + 12 * len(e) + 4 for e, _ in levels)
    data = bytearray()

    def put(blob):
        off = base + len(data)
        data.extend(blob)
        return off

    out_ifds = []
    for e, blobs in levels:
        offs = [put(b) if b else 0 for b in blobs]
        cnts = [len(b) for b in blobs]
        raw = struct.pack("<H", len(e))
        for tag, typ, vals in e:
            vals = offs if tag == 324 else cnts if tag == 325 else vals
            payload = struct.pack(f"<{len(vals)}{ {3: 'H', 4: 'I', 12: 'd'}[typ] }", *vals)
            field = payload.ljust(4, b"\0") if len(payload) <= 4 else struct.pack("<I", put(payload))
            raw += struct.pack("<HHI", tag, typ, len(vals)) + field
        out_ifds.append(raw)
    out = b"II" + struct.pack("<HI", 42, 8)
    pos = 8
    for i, raw in enumerate(out_ifds):
        nxt = pos + len(raw) + 4 if i + 1 < len(out_ifds) else 0
        out += raw + struct.pack("<I", nxt)
        pos += len(raw) + 4
    return out + bytes(data)


def grid_json(names):
    return json.dumps({"type": "FeatureCollection",
                       "features": [{"type": "Feature", "properties": {"ll_tile": n}} for n in names]})


def tile_origin(name):
    return int(name[4:]), int(name[1:3]) + 3  # lon, lat der Pixelecke oben links


TILE_OFFSET = {"N51E009": 0, "N51E012": 5, "N48E009": 3}
TILES = {n: build_cog(*tile_origin(n), off) for n, off in TILE_OFFSET.items()}


def serve(blobs, root: Path):
    """Ersatz für fetch.download: schreibt (Teile von) `blobs` nach root/<quelle>/<rel>, ohne Netz."""
    calls = []

    def fake(source_id, url, rel_path, *, force=False, timeout=600, headers=None, expect_binary=False):
        calls.append((url, rel_path, (headers or {}).get("Range")))
        dest = root / source_id / rel_path
        if dest.exists() and not force:
            return dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        if url.endswith(".geojson"):
            dest.write_text(blobs["grid"])
            return dest
        name = url.rsplit("_", 2)[-2]
        o, e = headers["Range"].removeprefix("bytes=").split("-")
        dest.write_bytes(blobs[name][int(o):int(e) + 1])
        return dest

    fake.calls = calls
    return fake


class WorldCoverTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for target, value in ((source, "RAW"),):
            p = mock.patch.object(target, value, self.root)
            p.start()
            self.addCleanup(p.stop)
        for target, value in (("LEVEL", TEST_LEVEL), ("HEAD_SIZES", (64, 200, 1 << 20)),
                              ("window", lambda profile_=None: (8.0, 50.0, 16.0, 53.0))):
            p = mock.patch.object(worldcover, target, value)
            p.start()
            self.addCleanup(p.stop)
        self.blobs = {"grid": grid_json(GRID_NAMES), **TILES}

    def fetch_all(self, blobs=None):
        fake = serve(blobs or self.blobs, self.root)
        with mock.patch.object(fetch, "download", fake), contextlib.redirect_stdout(io.StringIO()):
            WorldCover().fetch()
        return fake.calls

    def process(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return WorldCover().process()

    @staticmethod
    def lookup(d, lon, lat):
        c, r = round((lon - d["x0"]) / d["dx"]), round((lat - d["y0"]) / d["dy"])
        if not (0 <= r < len(d["rows"]) and 0 <= c < d["cols"]):
            return None
        return d["legend"][d["rows"][r][c]]

    @staticmethod
    def expected(name, lon, lat):
        lon0, lat_top = tile_origin(name)
        return code_at(TILE_OFFSET[name], math.floor((lon - lon0) / DX), math.floor((lat_top - lat) / DX))

    def test_mosaic_two_tiles(self):
        self.fetch_all()
        d = self.process()
        self.assertEqual(d["scheme"], "worldcover")
        self.assertEqual(d["level"], TEST_LEVEL)
        self.assertLess(d["dy"], 0)
        self.assertEqual(d["dx"], -d["dy"])
        self.assertTrue(all(len(r) == d["cols"] for r in d["rows"]))
        # Fenster lon 8,0..16,0 / lat 50..53 auf dem 0,5°-Gitter: 16 Spalten, 6 Zeilen
        self.assertEqual((d["cols"], len(d["rows"])), (16, 6))
        # Punkte in beiden Kacheln, auch in den Randspalten/-zeilen (Pixel 4 und 5 liegen in der Teilkachel)
        for name, lon, lat in (("N51E009", 10.70, 51.75), ("N51E009", 11.99, 51.01), ("N48E009", 10.30, 50.40), ("N48E009", 11.90, 50.05), ("N51E009", 9.01, 52.99),
                               ("N51E012", 12.01, 52.99), ("N51E012", 13.90, 51.01), ("N51E012", 12.60, 52.30)):
            self.assertEqual(self.lookup(d, lon, lat), self.expected(name, lon, lat), (name, lon, lat))

    def test_every_pixel_matches_independent_formula(self):
        self.fetch_all()
        d = self.process()
        for r, row in enumerate(d["rows"]):
            for c, ch in enumerate(row):
                lon, lat = d["x0"] + c * d["dx"], d["y0"] + r * d["dy"]  # Pixelmitte
                name = f"N{math.floor(lat / 3) * 3:02d}E{math.floor(lon / 3) * 3:03d}"
                want = self.expected(name, lon, lat) if name in TILE_OFFSET else 0
                self.assertEqual(d["legend"][ch], want, (r, c, lon, lat))

    def test_missing_tile_is_nodata(self):
        self.fetch_all()
        d = self.process()
        # N51E006, N48E006, N48E012 und N51E015 stehen nicht in der Kachelliste (Meer/Ausland ohne Datei): Code 0, nicht 80
        for lon, lat in ((8.6, 52.0), (8.6, 50.5), (13.4, 50.2), (15.2, 52.0), (15.8, 52.9)):
            self.assertEqual(self.lookup(d, lon, lat), 0, (lon, lat))
        self.assertEqual(d["legend"]["."], 0)

    def test_center_of_pixel(self):
        self.fetch_all()
        d = self.process()
        # Fenster beginnt in Kachel-Spalte E006 bei 8,0 = 4 Pixel nach der Kachelecke 6,0: Pixelmitte 8,25
        self.assertAlmostEqual(d["x0"], 6.0 + 4 * DX + DX / 2, places=9)
        self.assertAlmostEqual(d["y0"], 54.0 - 2 * DX - DX / 2, places=9)  # lat 53 = zwei Pixel unter 54
        # Das Pixel der Kachelecke (9,0 | 54,0) von N51E009 deckt 9,0..9,5 und liegt in Spalte 2 des Mosaiks
        self.assertEqual(self.lookup(d, 9.05, 52.95), self.expected("N51E009", 9.05, 52.95))
        self.assertEqual(self.lookup(d, 9.45, 52.55), self.expected("N51E009", 9.05, 52.95))  # dasselbe Pixel
        self.assertNotEqual(self.lookup(d, 9.55, 52.55), self.expected("N51E009", 9.05, 52.95))  # Nachbarpixel

    def test_predictor_2_and_zero_size_tile(self):
        blobs = {"grid": grid_json(GRID_NAMES), "N48E009": TILES["N48E009"],
                 "N51E009": build_cog(*tile_origin("N51E009"), 0, predictor=2),
                 "N51E012": build_cog(*tile_origin("N51E012"), 5, zero_tile=True)}
        self.fetch_all(blobs)
        d = self.process()
        self.assertEqual(self.lookup(d, 10.70, 51.75), self.expected("N51E009", 10.70, 51.75))
        # Kachel (0, 1) von N51E012 (lon 12..14, lat 52..51) hat Länge 0 in der Datei: Pixel dort sind 0
        self.assertEqual(self.lookup(d, 12.6, 51.7), 0)
        self.assertEqual(self.lookup(d, 12.6, 52.8), self.expected("N51E012", 12.6, 52.8))

    def test_legend_is_complete_and_unique(self):
        codes = list(worldcover.LEGEND)
        self.assertEqual(codes, [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100])
        self.assertEqual(worldcover.LEGEND[0], ".")
        self.assertEqual(worldcover.LEGEND[80], "w")
        self.assertEqual(len(set(worldcover.LEGEND.values())), len(codes))
        self.fetch_all()
        self.assertEqual(self.process()["legend"], {ch: code for code, ch in worldcover.LEGEND.items()})

    def test_unknown_code_becomes_nodata_with_warning(self):
        self.fetch_all()
        known = {k: v for k, v in worldcover.LEGEND.items() if k != 100}
        out = io.StringIO()
        with mock.patch.object(worldcover, "LEGEND", known), contextlib.redirect_stdout(out):
            d = WorldCover().process()
        self.assertIn("100", out.getvalue())
        self.assertEqual(self.lookup(d, 10.70, 51.75), self.expected("N51E009", 10.70, 51.75)
                         if self.expected("N51E009", 10.70, 51.75) != 100 else 0)
        self.assertNotIn(100, d["legend"].values())

    def test_fetch_requests_ranges_only_for_listed_tiles(self):
        calls = self.fetch_all()
        urls = [u for u, _, _ in calls]
        self.assertTrue(any(u.endswith("esa_worldcover_grid.geojson") for u in urls))
        for _, rel, rng in calls:
            if rel.endswith(".bin"):
                self.assertTrue(rng.startswith("bytes="), rel)
        names = {rel.split("/")[1] for _, rel, _ in calls if rel.endswith(".bin")}
        self.assertEqual(names, set(GRID_NAMES))  # N51E006, N48E* usw. werden nicht angefragt
        # Kopf wuchs von 64 über 200 Bytes bis zum ausreichenden Bereich
        heads = sorted({rel for _, rel, _ in calls if "head_" in rel})
        self.assertTrue(any(h.endswith("head_64.bin") for h in heads))
        self.assertTrue(any(h.endswith("head_200.bin") for h in heads))
        # je 3°-Kachel 4 Datenkacheln der Stufe (2 x 2)
        data = [rel for _, rel, _ in calls if f"/L{TEST_LEVEL}_" in rel]
        self.assertEqual(len(data), 12)
        self.assertEqual(len(set(data)), 12)

    def test_process_without_fetch_names_the_command(self):
        with self.assertRaises(FileNotFoundError) as cm:
            self.process()
        self.assertIn("fetch worldcover", str(cm.exception))

    def test_process_reports_files_and_source_info(self):
        self.fetch_all()
        d = self.process()
        files = d["_files"]
        self.assertIn("esa_worldcover_grid.geojson", files)
        self.assertTrue(any(f.startswith("v200/N51E009/L1_") for f in files))
        info = WorldCover.info
        self.assertEqual(info.id, "worldcover")
        self.assertIn("CC BY 4.0", info.license)
        self.assertIn("Copernicus Sentinel", info.license)
        self.assertIn("ESA WorldCover project 2021", info.license)

    def test_inconsistent_tile_header_is_rejected(self):
        # Kachel N51E012 trägt (angeblich) den Ursprung einer anderen Kachel
        blobs = {"grid": grid_json(GRID_NAMES), "N51E009": TILES["N51E009"], "N48E009": TILES["N48E009"],
                 "N51E012": build_cog(15.0, 54.0, 5)}
        self.fetch_all(blobs)
        with self.assertRaises(ValueError):
            self.process()


class WindowTest(unittest.TestCase):
    """F13: das Fenster überdeckt den Kartenausschnitt samt Rand (aus dem Profil abgeleitet)."""

    def setUp(self):
        self.p = profile.get("de")
        self.win = worldcover.window(self.p)
        self.laea = LAEA(**self.p.projection_params)

    def inside(self, lon, lat):
        w = self.win
        return w[0] <= lon <= w[2] and w[1] <= lat <= w[3]

    def test_inside_profile_box(self):
        w, b = self.win, self.p.bbox_lonlat
        self.assertTrue(b[0] <= w[0] < w[2] <= b[2] and b[1] <= w[1] < w[3] <= b[3], (w, b))

    def test_covers_map_rectangle_with_margin(self):
        # Äußerste Punkte Deutschlands (W: Selfkant, O: Neißeaue, N: List/Sylt, S: Haldenwanger Eck)
        ex = {"W": (5.866, 51.05), "E": (15.042, 51.27), "N": (8.41, 55.059), "S": (10.17, 47.270)}
        xy = {k: self.laea(*v) for k, v in ex.items()}
        m = self.p.margin_km * 1000
        x0, x1 = xy["W"][0] - m, xy["E"][0] + m
        y0, y1 = xy["S"][1] - m, xy["N"][1] + m
        n = 24
        edge = []
        for i in range(n + 1):  # Kartenrand = Rechteck aus den äußersten Punkten plus Rand, in lon/lat zurückgerechnet
            t = i / n
            edge += [(x0 + t * (x1 - x0), y0), (x0 + t * (x1 - x0), y1), (x0, y0 + t * (y1 - y0)), (x1, y0 + t * (y1 - y0))]
        for e, nn in edge:
            lon, lat = self.laea.inverse(e, nn)
            self.assertTrue(self.inside(lon, lat), (lon, lat, self.win))
        # der Plan lud lon 5,0..16,0: der Westrand der Karte liegt bei etwa 4,9° (Rechnung in F13)
        self.assertLess(self.win[0], 4.92)
        self.assertGreater(self.win[2], 15.04 + 0.9)

    def test_covers_rectangle_from_gisco_nuts(self):
        # Kartenrechteck des Profils de, in P3a aus gisco_nuts + LAEA + 64 km Rand berechnet (Hinweis des Orchestrators)
        lon_min, lat_min, lon_max, lat_max = 4.41, 46.56, 16.56, 55.64
        w = self.win
        self.assertTrue(w[0] <= lon_min and w[1] <= lat_min and w[2] >= lon_max and w[3] >= lat_max, w)

    def test_larger_margin_widens_window(self):
        import dataclasses
        wide = dataclasses.replace(self.p, margin_factor=self.p.margin_factor + 4)  # P10c: nicht fest 16 (Profil 20)
        w2 = worldcover.window(wide)
        self.assertLessEqual(w2[0], self.win[0])
        self.assertGreater(w2[3], self.win[3])
        self.assertTrue(wide.bbox_lonlat[0] <= w2[0] and w2[2] <= wide.bbox_lonlat[2])  # nie über das Profilfenster

    def test_country_box_comes_from_the_profile(self):
        # P10d: das Landesrechteck steht im Profil (country_bbox_lonlat), nicht im Code
        import dataclasses
        self.assertFalse(hasattr(worldcover, "COUNTRY_BBOX"))
        none = dataclasses.replace(self.p, country_bbox_lonlat=None)
        self.assertEqual(worldcover.window(none), tuple(self.p.bbox_lonlat))
        small = dataclasses.replace(self.p, country_bbox_lonlat=(9.0, 50.0, 10.0, 51.0))
        w = worldcover.window(small)
        self.assertGreater(w[0], self.win[0])
        self.assertLess(w[3], self.win[3])

    def test_tile_names(self):
        names = worldcover.tile_names((4.0, 46.5, 17.1, 55.7))
        self.assertEqual(names[0], ("N45E003", 3, 45))
        self.assertIn(("N54E015", 15, 54), names)
        self.assertEqual(len(names), 5 * 4)  # lon 3..15 (5 Spalten), lat 45..54 (4 Zeilen)
        self.assertEqual(worldcover.tile_names((8.0, 50.0, 9.0, 51.0)), [("N48E006", 6, 48)])


if __name__ == "__main__":
    unittest.main()
