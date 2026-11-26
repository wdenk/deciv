"""Quelle nuts_stats: Eurostat-Regionalstatistik. Ohne Netz; Fixtures sind gekürzte echte Antworten (Stand 2026-11-26).

tests/fixtures/P4a/make_fixtures.py erzeugt sie aus dem echten Abruf. Regionen der Fixtures: DE, DE1, DE3, DEG,
DE11, DE30, DEG0, DE111, DE300, DE600, DEG0Q, DEG0T, DEG0F (nur Thüringen 2021) und je Ebene eine österreichische
Region. `DEZZZ` ist als einziger Wert erfunden (Extra-Regio, soll wegfallen).
"""

import contextlib
import gzip
import io
import json
import shutil
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from pipeline.core import eurostat, fetch, nuts
from pipeline.sources import BY_ID
from pipeline.sources import nuts_stats as ns
from pipeline.sources.nuts_stats import NACE, NutsStats, TABLES

FIX = Path(__file__).parent / "fixtures" / "P4a"


class RawCase(unittest.TestCase):
    """Eigenes data/raw in einem Temp-Ordner; `put_fixtures` kopiert die echten (gekürzten) Antworten hinein."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raw = Path(self.tmp.name)
        for p in (mock.patch.object(fetch, "RAW", self.raw), mock.patch("pipeline.core.source.RAW", self.raw)):
            p.start()
            self.addCleanup(p.stop)
        self.dir = self.raw / "nuts_stats"
        self.dir.mkdir()

    def put_fixtures(self, *, skip: tuple[str, ...] = (), bulk: tuple[str, ...] = ()):
        for f in FIX.glob("*_L[0-3].json"):
            if not f.name.startswith(skip):
                shutil.copy(f, self.dir / f.name)
        for t in bulk:
            shutil.copy(FIX / f"{t}.tsv.gz", self.dir / f"{t}.tsv.gz")


class RegionsTest(RawCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            raw = Path(t)
            (raw / "nuts_stats").mkdir()
            for f in FIX.glob("*_L[0-3].json"):
                shutil.copy(f, raw / "nuts_stats" / f.name)
            with mock.patch("pipeline.core.source.RAW", raw):
                cls.out = NutsStats().process()
        cls.r = cls.out["regions"]

    def test_regions_shape(self):
        r = self.r
        self.assertEqual(sorted(r), ["DE", "DE1", "DE11", "DE111", "DE3", "DE30", "DE300", "DE600",
                                     "DEG", "DEG0", "DEG0Q", "DEG0T"])
        self.assertEqual([r[c]["level"] for c in ("DE", "DE1", "DE11", "DE111")], [0, 1, 2, 3])
        self.assertEqual(r["DE111"]["name"], "Stuttgart, Stadtkreis")
        self.assertEqual(r["DE"]["name"], "Deutschland")
        self.assertEqual(self.out["nuts_version"], 2024)
        self.assertEqual(r["DE111"]["population"], 612663)
        self.assertEqual(r["DE111"]["pop_65plus"], 112905)
        self.assertEqual(r["DE111"]["area_km2"], 206.0)  # Landfläche (TOTAL wäre 207)
        self.assertEqual(r["DE111"]["employed"], 548450)  # 548,45 THS
        self.assertEqual(r["DE111"]["jobs"]["TOTAL"], 548450)
        self.assertEqual(r["DE111"]["jobs"]["A"], 760)
        self.assertEqual(r["DE111"]["gdp"], 72331040000.0)  # MIO_EUR × 10^6
        self.assertEqual(r["DE111"]["nights"], 4488145)

    def test_every_record_has_all_keys(self):
        want = {"level", "name", "population", "pop_65plus", "area_km2", "pop_change", "gdp", "gdp_per_capita",
                "employed", "jobs", "nights", "tertiary", "unemployment", "poverty", "rd", "life_expectancy"}
        for code, rec in self.r.items():
            self.assertEqual(set(rec), want, code)
            self.assertEqual(list(rec["jobs"]), list(NACE), code)

    def test_jobs_on_nuts3_missing_groups_are_null(self):
        """Entwurf §6.5: für Kreise nur A, B-E, C, F, G-J, K-N, O-U; J, M_N, R-U fehlen, in Stadtstaaten und auf NUTS 0/1 da."""
        for code in ("DE111", "DEG0Q", "DEG0T"):
            jobs = self.r[code]["jobs"]
            self.assertTrue(all(jobs[n] is None for n in ("J", "M_N", "R-U")), code)
            self.assertTrue(all(jobs[n] is not None for n in ("TOTAL", "A", "B-E", "C", "F", "G-J", "K-N", "O-U")), code)
        for code in ("DE300", "DE600", "DE3", "DE1", "DE"):
            self.assertTrue(all(v is not None for v in self.r[code]["jobs"].values()), code)
        self.assertGreater(self.r["DE1"]["jobs"]["M_N"], 100_000)

    def test_thueringen_uses_2024_codes_only(self):
        """DEG0Q hat Werte, DEG0F (2021) keine und steht nicht im Interim; Werte werden nicht übersetzt."""
        self.assertNotIn("DEG0F", self.r)
        self.assertIn("DEG0Q", self.r)
        self.assertEqual(self.r["DEG0Q"]["gdp"], 4089100000.0)
        self.assertEqual(self.r["DEG0Q"]["employed"], 57340)
        self.assertTrue(set(nuts.NUTS2021_TO_2024).isdisjoint(self.r))

    def test_extra_regio_and_foreign_regions_dropped(self):
        self.assertNotIn("DEZZZ", self.r)
        self.assertFalse([c for c in self.r if not c.startswith("DE")])

    def test_year_choice(self):
        years = self.out["years"]
        self.assertEqual(years["employment"], 2023)  # 2024 hat nur Berlin und Hamburg
        self.assertEqual(years["gdp"], 2023)
        self.assertEqual(years["population"], 2025)
        self.assertEqual(years["area"], 2026)
        self.assertEqual(years["pop_change"], 2024)
        self.assertEqual(years["tourism"], 2025)
        self.assertEqual(set(years), {"population", "employment", "gdp", "area", "pop_change", "tourism",
                                      "tertiary", "unemployment", "poverty", "life_expectancy", "rd"})
        self.assertEqual(self.out["vintage"], "Eurostat-Regionalstatistik: Bevölkerung 1.1.2025, Erwerbstätige und BIP 2023")

    def test_nuts2_indicators_only_on_levels_0_to_2(self):
        r = self.r
        for key in ("tertiary", "unemployment", "poverty", "rd", "life_expectancy"):
            self.assertIsNone(r["DE111"][key], key)
            self.assertIsNone(r["DEG0Q"][key], key)
            self.assertIsNotNone(r["DE11"][key], key)
            self.assertIsNotNone(r["DE"][key], key)
        self.assertEqual(r["DE11"]["tertiary"], 0.38)  # 38 % → Anteil
        self.assertEqual(r["DE"]["unemployment"], 0.038)
        self.assertEqual(r["DE"]["life_expectancy"], 81.2)
        self.assertEqual(r["DE"]["rd"], 0.031)

    def test_nights_come_from_nin2_below_nuts3(self):
        """tour_occ_nin3 kennt NUTS 0–2 nur für 2020/21; NUTS 0–2 kommen aus tour_occ_nin2 im selben Jahr."""
        self.assertEqual(self.r["DE"]["nights"], 440187561)
        self.assertEqual(self.r["DE11"]["nights"], 12903537)
        self.assertEqual(self.r["DE111"]["nights"], 4488145)

    def test_no_zero_for_missing(self):
        for code, rec in self.r.items():
            for key in ("population", "area_km2", "gdp", "employed"):
                self.assertNotEqual(rec[key], 0, (code, key))


class FlagsAndFormatsTest(RawCase):
    def _doc(self, values: dict, status: dict) -> dict:
        return {"version": "2.0", "class": "dataset", "id": ["freq", "unit", "geo", "time"], "size": [1, 2, 3, 1],
                "dimension": {"freq": {"label": "f", "category": {"index": {"A": 0}}},
                              "unit": {"label": "u", "category": {"index": {"MIO_EUR": 0, "EUR_HAB": 1}}},
                              "geo": {"label": "g", "category": {"index": {"DE111": 0, "DE112": 1, "DE113": 2},
                                                                  "label": {"DE111": "Stuttgart", "DE112": "Böblingen",
                                                                            "DE113": "Esslingen"}}},
                              "time": {"label": "t", "category": {"index": {"2023": 0}}}},
                "value": values, "status": status}

    def test_json_flag_p_counts_and_confidential_is_null(self):
        # Eurostat: Wert mit Flagge p (vorläufig) steht in `value`; vertraulich hat Status "|C" ohne Wert.
        doc = self._doc({"0": 51234.5, "1": 4321.0}, {"0": "p", "1": "e", "2": "|C"})
        (self.dir / "nama_10r_3gdp_L3.json").write_text(json.dumps(doc), encoding="utf-8")
        names: dict = {}
        cells, rel = NutsStats()._rows("nama_10r_3gdp", 3, names)
        self.assertEqual(rel, "nama_10r_3gdp_L3.json")
        self.assertEqual(cells[(("MIO_EUR",), "DE111", 2023)], 51234.5)  # p
        self.assertEqual(cells[(("MIO_EUR",), "DE112", 2023)], 4321.0)  # e
        self.assertIsNone(cells[(("MIO_EUR",), "DE113", 2023)])  # c
        self.assertEqual(names["DE112"], "Böblingen")

    def test_bulk_flags(self):
        tsv = ("freq,unit,geo\\TIME_PERIOD\t2022 \t2023 \t2024 \n"
               "A,MIO_EUR,DE111\t61234.5 p\t: c\t12.3 bp\n"
               "A,MIO_EUR,DE112\t: @C\t45000.0\t:\n"
               "A,MIO_EUR,AT130\t1.0\t2.0\t3.0\n"
               "A,EUR_HAB,DE111\t1.0\t2.0\t3.0\n")
        (self.dir / "nama_10r_3gdp.tsv.gz").write_bytes(gzip.compress(tsv.encode()))
        cells, rel = NutsStats()._rows("nama_10r_3gdp", 3, {})
        self.assertEqual(rel, "nama_10r_3gdp.tsv.gz")
        self.assertEqual(cells[(("MIO_EUR",), "DE111", 2022)], 61234.5)
        self.assertIsNone(cells[(("MIO_EUR",), "DE111", 2023)])
        self.assertEqual(cells[(("MIO_EUR",), "DE111", 2024)], 12.3)
        self.assertIsNone(cells[(("MIO_EUR",), "DE112", 2022)])
        self.assertEqual(cells[(("MIO_EUR",), "DE112", 2023)], 45000.0)
        self.assertEqual(cells[(("EUR_HAB",), "DE111", 2023)], 2.0)
        self.assertFalse([k for k in cells if k[1].startswith("AT")])

    def test_bulk_header_other_than_geo_time(self):
        """F17: der Kopf `<dim>\\TIME_PERIOD` wird nicht fest als `geo` gelesen; hier fehlt `geo` bewusst."""
        tsv = "freq,unit,rep_mar\\TIME_PERIOD\t2023 \nA,MIO_EUR,DEHAM\t1.0\n"
        (self.dir / "nama_10r_3gdp.tsv.gz").write_bytes(gzip.compress(tsv.encode()))
        cells, _ = NutsStats()._rows("nama_10r_3gdp", 3, {})
        self.assertEqual(cells, {})  # keine Zeile hat `geo`: nichts gelesen, kein Fehler

    def test_unknown_dimension_code_raises(self):
        doc = self._doc({"0": 1.0}, {})
        del doc["dimension"]["unit"]["category"]["index"]["EUR_HAB"]
        (self.dir / "nama_10r_3gdp_L3.json").write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, r"unit.*EUR_HAB"):
            NutsStats()._rows("nama_10r_3gdp", 3, {})

    def test_missing_raw_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            NutsStats()._rows("nama_10r_3gdp", 3, {})


class YearChoiceTest(unittest.TestCase):
    CODES = {f"DE{i:03d}" for i in range(10)}
    KEY = ("T",)

    def cells(self, n_2024: int, n_2023: int = 10) -> dict:
        out = {}
        for i, g in enumerate(sorted(self.CODES)):
            out[(self.KEY, g, 2024)] = 1.0 if i < n_2024 else None
            out[(self.KEY, g, 2023)] = 1.0 if i < n_2023 else None
        return out

    def test_ninety_percent_threshold(self):
        self.assertEqual(NutsStats._choose_year(self.cells(9), self.KEY, self.CODES, "t"), 2024)  # 9 von 10 = 90 %
        self.assertEqual(NutsStats._choose_year(self.cells(8), self.KEY, self.CODES, "t"), 2023)

    def test_no_year_raises(self):
        with self.assertRaisesRegex(RuntimeError, "kein Jahr"):
            NutsStats._choose_year(self.cells(5, 5), self.KEY, self.CODES, "t")


class BulkFallbackTest(RawCase):
    def test_process_from_bulk_equals_process_from_json(self):
        self.put_fixtures()
        want = NutsStats().process()
        for f in self.dir.glob("nama_10r_3gdp_L*.json"):
            f.unlink()
        shutil.copy(FIX / "nama_10r_3gdp.tsv.gz", self.dir / "nama_10r_3gdp.tsv.gz")
        got = NutsStats().process()
        for code, rec in want["regions"].items():
            self.assertEqual(got["regions"][code]["gdp"], rec["gdp"], code)
            self.assertEqual(got["regions"][code]["gdp_per_capita"], rec["gdp_per_capita"], code)
        self.assertIn("nama_10r_3gdp.tsv.gz", got["_files"])
        self.assertNotIn("nama_10r_3gdp_L3.json", got["_files"])

    def test_fetch_falls_back_to_bulk_on_413(self):
        calls: list[tuple[str, str]] = []

        def fake_download(self_, url, rel, *, force=False, headers=None, expect_binary=False):
            calls.append((url, rel))
            dest = self_.raw_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if rel.startswith("nama_10r_3gdp_L") and rel.endswith("L1.json"):
                raise urllib.error.HTTPError(url, 413, "Payload Too Large", {}, io.BytesIO(b""))
            src = FIX / rel
            shutil.copy(src, dest)
            return dest

        with mock.patch.object(NutsStats, "download", fake_download), contextlib.redirect_stdout(io.StringIO()):
            NutsStats().fetch()
        gdp = [rel for _url, rel in calls if rel.startswith("nama_10r_3gdp")]
        self.assertEqual(gdp, ["nama_10r_3gdp_L0.json", "nama_10r_3gdp_L1.json", "nama_10r_3gdp.tsv.gz"])
        self.assertIn(eurostat.bulk_url("nama_10r_3gdp"), [url for url, _rel in calls])

    def test_other_http_errors_propagate(self):
        def fake_download(self_, url, rel, **kw):
            raise urllib.error.HTTPError(url, 500, "Server Error", {}, io.BytesIO(b""))

        with mock.patch.object(NutsStats, "download", fake_download):
            with self.assertRaises(urllib.error.HTTPError) as cm:
                NutsStats().fetch()
            cm.exception.close()

    def test_non_jsonstat_answer_is_discarded(self):
        def fake_download(self_, url, rel, **kw):
            dest = self_.raw_dir / rel
            dest.write_text("<html>Wartung</html>", encoding="utf-8")
            return dest

        with mock.patch.object(NutsStats, "download", fake_download), \
                mock.patch.object(NutsStats, "discard") as discard:
            with self.assertRaisesRegex(RuntimeError, "JSON-stat"):
                NutsStats().fetch()
        discard.assert_called_once_with("demo_r_pjanaggr3_L0.json")


class QueryTest(unittest.TestCase):
    def test_urls(self):
        s = NutsStats()
        u0 = eurostat.api_url("demo_r_pjanaggr3", s._params("demo_r_pjanaggr3", 0))
        self.assertEqual(u0, eurostat.API + "demo_r_pjanaggr3?format=JSON&lang=de&geo=DE&sinceTimePeriod=2015"
                         "&sex=T&unit=NR&age=TOTAL&age=Y_GE65")
        u3 = eurostat.api_url("nama_10r_3gdp", s._params("nama_10r_3gdp", 3))
        self.assertEqual(u3, eurostat.API + "nama_10r_3gdp?format=JSON&lang=de&geoLevel=nuts3&sinceTimePeriod=2015"
                         "&unit=MIO_EUR&unit=EUR_HAB")
        self.assertLess(max(len(eurostat.api_url(t, s._params(t, lv))) for t in TABLES for lv in TABLES[t]["levels"]), 400)

    def test_tables_are_consistent(self):
        keys = set()
        for table, spec in TABLES.items():
            for target, (sel, conv) in spec["targets"].items():
                if target != "jobs":  # jobs wählt die NACE-Gruppe selbst
                    ns._key(table, sel)  # jede mehrwertige Dimension ist gewählt
                self.assertIn(conv, ns.CONVERT)
                self.assertLessEqual(set(sel), set(spec["dims"]))
                keys.add(target)
            self.assertTrue(set(spec["levels"]) <= {0, 1, 2, 3})
        self.assertEqual(keys - {"jobs"}, set(ns.SCALAR_KEYS))
        self.assertEqual(TABLES["nama_10r_3empers"]["dims"]["nace_r2"], list(NACE))
        self.assertEqual(set(ns.GROUPS), {spec["group"] for spec in TABLES.values()})

    def test_registered_with_german_info(self):
        info = BY_ID["nuts_stats"].info
        self.assertEqual(info.homepage, "https://ec.europa.eu/eurostat")
        self.assertEqual(info.license, "CC BY 4.0 (Eurostat-Standard, auf der Datenseite nicht gesondert geprüft)")
        self.assertIn("Bevölkerung", info.description)


if __name__ == "__main__":
    unittest.main()
