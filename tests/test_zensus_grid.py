import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from pipeline.sources import BY_ID
from pipeline.sources.zensus_grid import THEMES, ZensusGrid, read_grid_csv

FIX = Path(__file__).parent / "fixtures" / "P4c"
CSV_FOR = {  # Thema -> Fixture-CSV
    "population": "population.csv", "avg_age": "avg_age.csv", "foreign_share": "foreign_share.csv",
    "vacancy": "vacancy.csv", "owner_share": "owner_share.csv", "rent": "rent.csv", "religion": "religion.csv",
}


def make_zips(raw: Path) -> None:
    broken = (FIX / "broken_10km.csv").read_bytes()
    for theme, spec in THEMES.items():
        stem = spec["zip"].removesuffix(".zip")
        with zipfile.ZipFile(raw / spec["zip"], "w") as z:
            z.writestr(f"{stem}/Beschreibung.xlsx", b"PK")
            z.writestr(f"{stem}/{stem}_100m-Gitter.csv", broken)
            z.writestr(f"{stem}/{stem}_10km-Gitter.csv", broken)
            z.writestr(f"{stem}/{stem}_1km-Gitter.csv", (FIX / CSV_FOR[theme]).read_bytes())


class ZensusGridTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        raw = Path(cls._tmp.name)
        make_zips(raw)
        with mock.patch.object(ZensusGrid, "raw_dir", new=raw):
            cls.out = ZensusGrid().process()
        cls.t = cls.out["themes"]

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_registered_and_seven_themes(self):
        self.assertIn("zensus_grid", BY_ID)
        self.assertEqual(sorted(self.t), sorted(["population", "avg_age", "foreign_share", "vacancy",
                                                 "owner_share", "rent", "religion"]))
        self.assertEqual(self.out["stichtag"], "2022-05-15")

    def test_decimal_comma_and_secret(self):
        a = self.t["avg_age"]
        # "42,5" bleibt; KLAMMERN, "–" und die Zeile ohne Koordinate fehlen
        self.assertEqual(a["v"], [42.5])
        self.assertEqual(a["x"], [4321500])
        self.assertEqual(a["y"], [3210500])
        self.assertEqual(self.out["dropped"]["avg_age"], {"secret": 2, "no_coord": 1})

    def test_population_int_with_no_zero_for_missing(self):
        p = self.t["population"]
        self.assertEqual(p["v"], [1234, 57, 3])
        self.assertTrue(all(isinstance(v, int) for v in p["v"] + p["x"] + p["y"]))

    def test_percent_to_share(self):
        v = self.t["foreign_share"]["v"]
        self.assertEqual(len(v), 1)  # 100,00 KLAMMERN und "–" fehlen
        self.assertAlmostEqual(v[0], 0.123, places=9)
        self.assertEqual(v, [0.123])  # auf 4 Stellen gerundet (bewusste Rundung, siehe zensus_grid.SHARE_DIGITS)

    def test_zero_percent_is_kept_as_zero(self):
        # "0,00" ist ein echter Wert (kein Leerstand), "–" dagegen fehlt
        self.assertEqual(self.t["vacancy"]["v"], [0.0, 0.045])

    def test_owner_share_klammern_dropped(self):
        self.assertEqual(self.t["owner_share"]["v"], [0.5556])

    def test_rent_weights(self):
        r = self.t["rent"]
        self.assertEqual((r["v"], r["w"]), ([7.85, 9.48], [1234, 12]))  # "7,85", "1,234"; KLAMMERN-Zeile fehlt
        self.assertEqual(len(r["x"]), 2)

    def test_dwelling_count_comma_is_thousands_separator(self):
        # echte Datei: AnzahlWohnungen "1,243" = 1243 (nicht 1,243); Dezimalkomma bleibt bei durchschnMieteQM
        from pipeline.sources.zensus_grid import _count
        self.assertEqual([_count(s) for s in ("3", "999", "1,000", "13,520", "1.234", "–")],
                         [3, 999, 1000, 13520, 1234, None])
        with self.assertRaises(ValueError):
            _count("1,24")

    def test_religion_shares(self):
        rel = self.t["religion"]
        # nur Zellen, in denen alle drei Kategorien bekannt sind
        self.assertEqual(rel["x"], [4321500])
        self.assertAlmostEqual(rel["catholic"][0], 0.5)
        self.assertAlmostEqual(rel["protestant"][0], 0.3)
        self.assertAlmostEqual(rel["other"][0], 0.2)
        self.assertAlmostEqual(rel["catholic"][0] + rel["protestant"][0] + rel["other"][0], 1.0, places=3)
        self.assertEqual(self.out["dropped"]["religion"], {"secret": 2, "no_coord": 0})

    def test_lists_are_parallel(self):
        for name, th in self.t.items():
            n = len(th["x"])
            self.assertTrue(all(len(v) == n for v in th.values()), name)

    def test_only_1km_file_read(self):
        # die 10-km- und 100-m-Dateien im Fixture-ZIP sind Müll und stören nicht (sonst gäbe es ValueError/KeyError)
        self.assertEqual(self.t["population"]["x"], [4321500, 4322500, 4323500])

    def test_encoding_bom_and_cp1252(self):
        header = "GITTER_ID_1km;x_mp_1km;y_mp_1km;Einwohner\r\n"
        row = "1;4321500;3210500;5\r\n"
        for enc in ("utf-8-sig", "cp1252"):
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "a.zip"
                with zipfile.ZipFile(p, "w") as z:
                    z.writestr("a_1km-Gitter.csv", (header + row + "2;4322500;3210500;–\r\n").encode(enc))
                rows = list(read_grid_csv(p))
            self.assertEqual(len(rows), 2, enc)
            self.assertEqual(rows[0]["Einwohner"], "5")
            self.assertEqual(rows[1]["Einwohner"], "–")
            self.assertIn("GITTER_ID_1km", rows[0])  # BOM nicht am ersten Spaltennamen

    def test_missing_1km_member_raises(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.zip"
            with zipfile.ZipFile(p, "w") as z:
                z.writestr("a_10km-Gitter.csv", b"x")
            with self.assertRaises(ValueError):
                list(read_grid_csv(p))

    def test_source_info_german(self):
        info = ZensusGrid.info
        self.assertIn("15.05.2022", info.description + info.license)
        self.assertIn("Namensnennung", info.license)


if __name__ == "__main__":
    unittest.main()
