"""P3a: Weltquellen (GISCO-Grenzen, GISCO-Länder, ETOPO, Natural Earth) – ohne Netz, mit Fixtures."""

import dataclasses
import math
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline.core import geo, profile
from pipeline.sources import etopo, gisco_countries, gisco_nuts, natural_earth
from pipeline.sources.etopo import Etopo, band_urls
from pipeline.sources.gisco_countries import GiscoCountries
from pipeline.sources.gisco_nuts import GiscoNuts, ring_centroid
from pipeline.sources.natural_earth import NaturalEarth

FIX = Path(__file__).parent / "fixtures" / "P3a"


class RawDirCase(unittest.TestCase):
    """Legt ein Temp-Verzeichnis als RAW an und kopiert Fixtures hinein."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        p = mock.patch("pipeline.core.source.RAW", self.tmp)
        p.start()
        self.addCleanup(p.stop)

    def put(self, source_id, rel, fixture):
        dest = self.tmp / source_id / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIX / fixture, dest)


class GiscoNutsTest(RawDirCase):
    def setUp(self):
        super().setUp()
        self.put("gisco_nuts", gisco_nuts.files()[1], "nuts_l1.geojson")
        self.put("gisco_nuts", gisco_nuts.files()[3], "nuts_l3.geojson")

    def test_process_filters_and_shapes(self):
        d = GiscoNuts().process()
        self.assertEqual([s["fips"] for s in d["states"]], ["DE1", "DE2"])
        self.assertEqual(d["states"][0]["abbr"], "BW")
        self.assertEqual(d["states"][0]["name"], "Baden-Württemberg")
        self.assertEqual({c["geoid"] for c in d["counties"]}, {"DE111", "DEF0A"})
        c = next(c for c in d["counties"] if c["geoid"] == "DE111")
        self.assertEqual(c["state_fips"], "DE1")
        self.assertEqual(c["name"], "Stuttgart, Stadtkreis")
        self.assertEqual(d["nuts_version"], 2024)
        self.assertEqual(d["vintage"], f"GISCO NUTS 2024, {gisco_nuts.scale_label()}")
        self.assertEqual(d["scale"], gisco_nuts.scale_label())  # P10d: die Linsen-Notiz nennt den Maßstab der Daten
        self.assertEqual(d["_files"], [gisco_nuts.files()[1], gisco_nuts.files()[3]])

    def test_centroid_uses_largest_ring(self):
        c = next(c for c in GiscoNuts().process()["counties"] if c["geoid"] == "DEF0A")
        self.assertAlmostEqual(c["lon"], 8.5, places=3)
        self.assertAlmostEqual(c["lat"], 54.5, places=3)
        self.assertEqual(len(c["rings"]), 2)

    def test_ring_centroid_square(self):
        self.assertEqual(ring_centroid([(0, 0), (2, 0), (2, 2), (0, 2), (0, 0)]), (1.0, 1.0))

    def test_ring_centroid_orientation_independent(self):
        self.assertEqual(ring_centroid([(0, 0), (0, 2), (2, 2), (2, 0), (0, 0)]), (1.0, 1.0))

    def test_ring_centroid_degenerate(self):
        self.assertEqual(ring_centroid([(1, 1), (3, 3), (1, 1)]), (2.0, 2.0))


class GiscoCountriesTest(RawDirCase):
    def setUp(self):
        super().setUp()
        self.put("gisco_countries", gisco_countries.file(), "countries.geojson")

    def test_window_and_without_home_country(self):
        d = GiscoCountries().process()
        self.assertEqual([c["id"] for c in d["countries"]], ["FR", "NL"])
        self.assertEqual(d["vintage"], f"GISCO Länder 2024, {gisco_nuts.scale_label()}")
        self.assertEqual(d["_files"], [gisco_countries.file()])

    def test_names_german_with_fallback(self):
        names = {c["id"]: c["name"] for c in GiscoCountries().process()["countries"]}
        self.assertEqual(names, {"FR": "Frankreich", "NL": "Netherlands"})

    def test_rings_only_those_in_window(self):
        fr = next(c for c in GiscoCountries().process()["countries"] if c["id"] == "FR")
        self.assertEqual(len(fr["rings"]), 1)


class GiscoScaleTest(unittest.TestCase):
    """P10c: ein Maßstab aus dem Profil für Kreise, Länder und Ausland (sonst Schlitze an der Grenze)."""

    def test_profile_scale_names_files(self):
        s = profile.get().gisco_scale
        self.assertEqual(gisco_nuts.files(), {1: f"NUTS_RG_{s}_2024_4326_LEVL_1.geojson",
                                              3: f"NUTS_RG_{s}_2024_4326_LEVL_3.geojson"})
        self.assertEqual(gisco_countries.file(), f"CNTR_RG_{s}_2024_4326.geojson")

    def test_other_scale(self):
        p = dataclasses.replace(profile.get(), gisco_scale="01M")
        self.assertEqual(gisco_nuts.files(p)[3], "NUTS_RG_01M_2024_4326_LEVL_3.geojson")
        self.assertEqual(gisco_countries.file(p), "CNTR_RG_01M_2024_4326.geojson")
        self.assertEqual(gisco_nuts.scale_label(p), "1:1 Mio.")

    def test_unknown_scale_raises(self):
        with self.assertRaises(ValueError):
            gisco_nuts.files(dataclasses.replace(profile.get(), gisco_scale="05M"))

    def test_vintage_and_title_name_the_scale(self):
        label = gisco_nuts.scale_label()
        self.assertIn(label, GiscoNuts.info.title)
        self.assertIn(label, GiscoCountries.info.title)


class EtopoTest(RawDirCase):
    def test_bands_cover_window(self):
        urls = band_urls((2.0, 45.0, 18.0, 57.0), 1)
        self.assertEqual(len(urls), 6)
        self.assertIn("altitude%5B(45.0):1:(47.0)%5D%5B(2.0):1:(18.0)%5D", urls[0][0])
        self.assertIn("altitude%5B(55.0):1:(57.0)%5D%5B(2.0):1:(18.0)%5D", urls[-1][0])
        self.assertTrue(urls[-1][1].endswith("_stride1.csv"))
        self.assertEqual(len({n for _, n in urls}), 6)

    def test_last_band_is_clipped_to_window(self):
        urls = band_urls((2.0, 45.0, 18.0, 56.0), 1)
        self.assertEqual(len(urls), 6)
        self.assertIn("(55.0):1:(56.0)", urls[-1][0])

    def test_bands_use_stride(self):
        self.assertIn(":5:", band_urls((2.0, 45.0, 18.0, 57.0), 5)[0][0])

    def test_window_comes_from_profile(self):
        self.assertEqual(profile.get().bbox_lonlat, (2.0, 45.0, 19.0, 57.0))
        urls = band_urls(profile.get().bbox_lonlat, profile.get().etopo_stride)
        self.assertEqual(len(urls), 6)

    def test_process_drops_band_duplicates(self):
        files = [("u", "etopo_a.csv"), ("u", "etopo_b.csv")]
        self.put("etopo", "etopo_a.csv", "etopo_a.csv")
        self.put("etopo", "etopo_b.csv", "etopo_b.csv")
        with mock.patch.object(etopo, "band_urls", return_value=files):
            d = Etopo().process()
        self.assertEqual(len(set(zip(d["lat"], d["lon"]))), len(d["lat"]))
        self.assertEqual(sorted(zip(d["lat"], d["lon"], d["alt"])), [(45.0, 2.0, 100), (47.0, 2.0, 150), (49.0, 2.0, -12)])
        self.assertEqual(d["_files"], ["etopo_a.csv", "etopo_b.csv"])

    def test_map_rectangle_inside_window(self):
        """F13: Der Kartenausschnitt samt Rand (margin_km) liegt im Quellfenster des Profils.

        Deutschland-Ausdehnung (gerundet, GISCO/Destatis): Länge 5,8–15,1, Breite 47,2–55,1
        (Sylt, Helgoland, Rügen eingeschlossen). Rechteck im LAEA-Netz plus Rand, Kanten zurückgerechnet.
        """
        p = profile.get()
        proj = geo.LAEA(**p.projection_params)
        pts = [proj(lo, la) for lo in (5.8, 10.0, 15.1) for la in (47.2, 51.0, 55.1)]
        m = p.margin_km * 1000
        x0, x1 = min(x for x, _ in pts) - m, max(x for x, _ in pts) + m
        y0, y1 = min(y for _, y in pts) - m, max(y for _, y in pts) + m
        n = 40
        edge = [(x0 + (x1 - x0) * i / n, y) for i in range(n + 1) for y in (y0, y1)]
        edge += [(x, y0 + (y1 - y0) * i / n) for i in range(n + 1) for x in (x0, x1)]
        lons, lats = zip(*(proj.inverse(x, y) for x, y in edge))
        bx0, by0, bx1, by1 = p.bbox_lonlat
        self.assertGreaterEqual(min(lons), bx0)
        self.assertLessEqual(max(lons), bx1)
        self.assertGreaterEqual(min(lats), by0)
        self.assertLessEqual(max(lats), by1)


class HexGridInWindowTest(unittest.TestCase):
    """P10c: Jedes Hex des Kartengitters samt Überhang (HexGrid.covering rundet auf und gibt eine Spalte/Zeile dazu)
    liegt mit allen Ecken im Quellfenster bbox_lonlat (ETOPO, Natural Earth, GISCO-Länder). Ohne das hätten Randhexe
    keine Höhenpunkte (Wasser würde zu -4000 m Tiefsee, Land flach)."""

    # Äußerste Punkte Deutschlands (W Selfkant, O Neißeaue, N List/Sylt, S Haldenwanger Eck), wie in test_worldcover
    EXTREMES = ((5.866, 51.05), (15.042, 51.27), (8.41, 55.059), (10.17, 47.270))

    def edge_corners(self, p):
        from pipeline.core.hexgrid import HexGrid
        probe = geo.MapProjection(0.0, 0.0, 0.0, kind=p.projection, params=p.projection_params, epsg=p.projection_epsg)
        xs, ys = zip(*(probe.native(lo, la) for lo, la in self.EXTREMES))
        m = p.margin_km
        proj = geo.MapProjection(min(xs), max(ys), m, kind=p.projection, params=p.projection_params,
                                 epsg=p.projection_epsg)
        grid = HexGrid.covering(max(xs) - min(xs) + 2 * m, max(ys) - min(ys) + 2 * m, p.radius_km)
        r = p.radius_km
        corners = [(r * math.cos(math.radians(30 + 60 * k)), r * math.sin(math.radians(30 + 60 * k))) for k in range(6)]
        for i in range(grid.size):
            col, row = grid.col_row(i)
            if col not in (0, grid.cols - 1) and row not in (0, grid.rows - 1):
                continue
            cx, cy = grid.center(col, row)
            for dx, dy in corners:
                yield proj.inverse(cx + dx, cy + dy)

    def test_every_edge_hex_inside_bbox(self):
        p = profile.get()
        b = p.bbox_lonlat
        pts = list(self.edge_corners(p))
        lons, lats = zip(*pts)
        self.assertGreaterEqual(min(lons), b[0])
        self.assertLessEqual(max(lons), b[2])
        self.assertGreaterEqual(min(lats), b[1])
        self.assertLessEqual(max(lats), b[3])

    def test_old_window_too_small_for_this_margin(self):
        # Gegenprobe: Mit dem alten Fenster (Ostkante 18°) reicht das Gitter bei 160 km Rand über den Rand hinaus.
        p = dataclasses.replace(profile.get(), margin_factor=20.0)
        self.assertGreater(max(lon for lon, _ in self.edge_corners(p)), 18.0)


class NaturalEarthTest(RawDirCase):
    FIXTURES = {
        "ne_10m_lakes": "ne_lakes.geojson",
        "ne_10m_lakes_europe": "ne_lakes_europe.geojson",
        "ne_10m_rivers_lake_centerlines": "ne_rivers.geojson",
        "ne_10m_rivers_europe": "ne_rivers_europe.geojson",
    }

    def setUp(self):
        super().setUp()
        for name, fixture in self.FIXTURES.items():
            self.put("natural_earth", f"{natural_earth.TAG}/{name}.geojson", fixture)

    def test_files_are_the_four_10m_layers(self):
        self.assertEqual(set(NaturalEarth.FILES), set(self.FIXTURES))

    def test_process_keys_and_window(self):
        d = NaturalEarth().process()
        self.assertEqual(set(d), {"lakes", "rivers", "vintage", "_files"})
        self.assertEqual([x["name"] for x in d["lakes"]], ["Bodensee", "Chiemsee"])
        self.assertEqual([x["name"] for x in d["rivers"]], ["Rhein", "Salzach", "Salzach"])
        self.assertEqual(len(d["_files"]), 4)

    def test_river_fields(self):
        r = NaturalEarth().process()["rivers"][0]
        self.assertEqual((r["name"], r["rank"], r["featurecla"]), ("Rhein", 3, "River"))
        self.assertEqual(len(r["line"]), 3)

    def test_multilinestring_gives_one_entry_per_line(self):
        self.assertEqual(sum(1 for r in NaturalEarth().process()["rivers"] if r["name"] == "Salzach"), 2)

    def test_bbox_from_profile(self):
        self.assertEqual(natural_earth.BBOX, profile.get().bbox_lonlat)


if __name__ == "__main__":
    unittest.main()
