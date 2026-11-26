"""Kreistabelle (P6c): Spalten aus den Linsen, Zeilen mit denselben Werten, Auflösung je Spalte, Stadt, Namen."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline.build import counties, lenses
from tests.test_lenses import small_gisco, small_stats, small_world

COLUMNS = ["geoid", "name", "state", "population", "land_km2", "density",
           "pop_change", "age65", "age", "foreign", "religion", "gdp_per_capita", "income", "unemployment", "poverty",
           "tertiary", "rd", "broadband", "homeownership", "rent", "vacancy", "tourism", "life_expectancy",
           "forest", "crop", "pasture", "developed", "cbsa", "cell"]
TEXT = {"geoid", "name", "state", "cbsa", "cell"}


class CountyFieldsTest(unittest.TestCase):
    def test_fields_cover_requested_metrics(self):
        keys = [f["key"] for f in counties.fields()]
        self.assertEqual(keys, COLUMNS)
        self.assertEqual(len(keys), len(set(keys)))

    def test_labels_are_german(self):
        label = {f["key"]: f["label"] for f in counties.fields()}
        for key, want in {"geoid": "NUTS", "name": "Kreis", "state": "Land", "population": "Einwohner", "land_km2": "Fläche",
                          "density": "Dichte", "cbsa": "Stadt", "cell": "Kartenzelle", "forest": "Wald", "crop": "Acker",
                          "pasture": "Grünland", "developed": "Bebauung"}.items():
            self.assertEqual(label[key], want)

    def test_resolution_on_every_field(self):
        for f in counties.fields():
            if f["key"] in TEXT:
                self.assertIsNone(f["resolution"], f["key"])
            else:
                self.assertIn(f["resolution"], {"hex", "raster_1km", "nuts3", "nuts2"}, f["key"])
            if f["resolution"] in {"raster_1km", "nuts2"}:
                self.assertTrue(f["note"], f["key"])

    def test_resolution_follows_the_lens_of_the_same_key(self):
        res = {f["key"]: f["resolution"] for f in counties.fields()}
        for d in lenses.LENS_DEFS:
            self.assertEqual(res[d["key"]], d["resolution"], d["id"])

    def test_texts_are_german_and_without_hex_except_land_and_cell(self):
        for f in counties.fields():
            text = f["description"] + (f.get("note") or "")
            if f["key"] not in counties.LAND_KEYS and f["key"] != "cell":
                self.assertNotIn("hex", text.lower(), f["key"])
            self.assertNotRegex(f["description"], r"NLCD|ACS|Forest|Cropland|[Ww]eighted", f["key"])

    def test_land_texts_follow_the_worldcover_rule(self):
        d = {f["key"]: f for f in counties.fields()}
        self.assertIn("WorldCover", d["forest"]["description"])
        self.assertIn("Baumbedeckung, nicht Waldfläche", d["forest"]["description"])
        self.assertIn("Landfläche des Kreises", d["crop"]["description"])
        self.assertEqual(d["religion"]["format"], "text")

    def test_land_area_says_it_is_land(self):
        d = {f["key"]: f for f in counties.fields()}
        self.assertIn("Landfläche", d["land_km2"]["description"])
        self.assertIn("nicht die Gesamtfläche", d["land_km2"]["description"])

    def test_year_comes_from_the_lens(self):
        years = {"age": 2022, "gdp_per_capita": 2023}
        d = {f["key"]: f for f in counties.fields(years=years, pop_year=2025)}
        self.assertEqual((d["age"]["year"], d["gdp_per_capita"]["year"], d["population"]["year"]), (2022, 2023, 2025))

    def test_county_text_drops_the_hex_weighting(self):
        self.assertEqual(counties.county_text("Anteil (Eurostat), je Hex nach Einwohnern gewichtet gemittelt."), "Anteil (Eurostat).")
        self.assertEqual(counties.county_text("Alter, je Kreis gemittelt und je Hex nach Einwohnern gewichtet."),
                         "Alter, je Kreis gemittelt.")
        self.assertEqual(counties.county_text("Veränderung. Je Hex der gewichtete Mittelwert der Kreise."), "Veränderung.")


class CountyNamesTest(unittest.TestCase):
    def test_raw_forms_are_cleaned(self):
        self.assertEqual(counties.county_names(["Friesland (DE)", "Stuttgart, Stadtkreis", "Landkreis Rostock",
                                                "Erfurt, Kreisfreie Stadt"]),
                         ["Friesland", "Stuttgart", "Landkreis Rostock", "Erfurt"])

    def test_a_landkreis_sharing_the_name_of_a_city_gets_the_prefix(self):
        self.assertEqual(counties.county_names(["Passau, Kreisfreie Stadt", "Passau, Landkreis", "Hof, Landkreis"]),
                         ["Passau", "Lkr. Passau", "Hof"])


EXTRA = {"DE111": {"religion": 0, "age": 43.21, "age_coverage": 0.9, "raster_pop": 612000, "raster_ratio": 1.0,
                   "foreign": 0.241, "foreign_coverage": 0.95},
         "DE112": {"religion": 1, "age": 45.0, "age_coverage": 0.8, "raster_pop": 380000, "raster_ratio": 0.95,
                   "foreign": 0.1, "foreign_coverage": 0.9},
         "DE113": {"religion": None, "age": None, "age_coverage": 0.3, "raster_pop": 20000, "raster_ratio": 0.4,
                   "foreign": None, "foreign_coverage": 0.2}}
CITIES = [{"id": "DE001M", "counties": ["DE111", "DE112"]}, {"id": "DE113", "counties": ["DE113"]}]


class BuildSyntheticTest(unittest.TestCase):
    """build() auf einer Mini-Welt: Interims, kreiswerte und WEB_DATA dort gepatcht, wo counties.py die Namen bindet."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.web = Path(self.tmp.name)
        (self.web / "cities.json").write_text(json.dumps(CITIES), encoding="utf-8")
        self.world, _ = small_world()
        self.gisco = small_gisco()
        for c, name in zip(self.gisco["counties"], ["A, Stadtkreis", "B (DE)", "A, Landkreis"]):
            c["name"] = name
        stats = small_stats()
        self.written = {}
        interims = {"_world": self.world, "gisco_nuts": self.gisco}
        for p in (mock.patch.object(counties, "WEB_DATA", self.web),
                  mock.patch.object(counties, "load_interim", side_effect=lambda n: interims[n]),
                  mock.patch.object(counties, "load_interim_payload", side_effect=lambda n: {"data": stats, "vintage": "Eurostat 2025"}),
                  mock.patch.object(counties, "write_web", side_effect=lambda n, d: self.written.update({n: d})),
                  mock.patch.object(counties.kreiswerte, "extra_values", return_value=(EXTRA, ["breitband", "vgrdl"])),
                  mock.patch.object(counties.kreiswerte, "source_stands",
                                    return_value={"zensus_grid": {"year": 2022, "text": "15.05.2022"}})):
            p.start()
            self.addCleanup(p.stop)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            counties.build()
        self.out = out.getvalue()
        self.doc = self.written["counties.json"]
        self.cols = self.doc["columns"]

    def row(self, geoid):
        return dict(zip(self.cols, next(r for r in self.doc["rows"] if r[0] == geoid)))

    def test_rows_follow_the_world_order(self):
        self.assertEqual([r[0] for r in self.doc["rows"]], ["DE111", "DE112", "DE113"])
        self.assertEqual([f["key"] for f in self.doc["fields"]], self.cols)
        self.assertTrue(all(len(r) == len(self.cols) for r in self.doc["rows"]))

    def test_every_county_has_a_city(self):
        self.assertEqual([self.row(g)["cbsa"] for g in ("DE111", "DE112", "DE113")], ["DE001M", "DE001M", "DE113"])

    def test_religion_is_the_category_id(self):
        self.assertEqual(self.row("DE111")["religion"], "catholic")
        self.assertEqual(self.row("DE112")["religion"], "protestant")
        self.assertIsNone(self.row("DE113")["religion"])

    def test_values_are_the_lens_values(self):
        r = self.row("DE111")
        self.assertEqual((r["population"], r["land_km2"], r["density"]), (600000, 300.0, 2000))
        self.assertEqual(r["age"], 43.2)
        self.assertEqual(r["age65"], 0.2)
        self.assertEqual(r["gdp_per_capita"], 90000)
        self.assertEqual(r["unemployment"], 0.034)  # NUTS 2, vererbt

    def test_missing_stays_null_never_zero(self):
        r = self.row("DE113")
        self.assertIsNone(r["age"])
        self.assertIsNone(r["gdp_per_capita"])

    def test_names_are_cleaned_and_a_shared_name_is_marked(self):
        self.assertEqual([self.row(g)["name"] for g in ("DE111", "DE112", "DE113")], ["A", "B", "Lkr. A"])

    def test_state_is_the_abbreviation(self):
        self.assertEqual(self.row("DE111")["state"], "BW")

    def test_columns_of_missing_sources_are_dropped(self):
        for k in ("broadband", "income"):
            self.assertNotIn(k, self.cols)
        self.assertIn("age", self.cols)
        self.assertIn("breitband", self.out)

    def test_land_shares_and_unsampled_county(self):
        r = self.row("DE111")
        self.assertIsNotNone(r["forest"])
        self.assertIsNone(self.row("DE113")["forest"])  # kein Probenpunkt

    def test_cell_of_a_county_without_own_hex(self):
        self.assertGreaterEqual(self.row("DE113")["cell"], 0)
        self.assertEqual(self.doc["quality"]["own_hex"], [True, True, False])

    def test_quality_has_coverage_and_raster_ratio_per_county(self):
        q = self.doc["quality"]
        self.assertEqual(q["raster_ratio"], [1.0, 0.95, 0.4])
        self.assertEqual(q["coverage"]["age"], [0.9, 0.8, 0.3])
        self.assertEqual(q["coverage"]["foreign"], [0.95, 0.9, 0.2])
        self.assertTrue(all(len(v) == 3 for v in q["coverage"].values()))

    def test_year_of_a_raster_column(self):
        f = {f["key"]: f for f in self.doc["fields"]}
        self.assertEqual(f["age"]["year"], 2022)
        self.assertEqual(f["population"]["year"], 2025)
        self.assertIn("Zensus 2022", self.doc["vintage"])

    def test_resolution_on_every_built_field(self):
        for f in self.doc["fields"]:
            self.assertEqual(f["resolution"] is None, f["key"] in TEXT, f["key"])


class NoLegacyTest(unittest.TestCase):
    def test_no_us_leftovers(self):
        text = (Path(counties.__file__)).read_text(encoding="utf-8")
        for bad in ("0500000US", "acs_5yr", "census_gazetteer", "cbsa_delineation", "NLCD", "usps"):
            self.assertNotIn(bad, text)


if __name__ == "__main__":
    unittest.main()
