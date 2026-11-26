"""Kreiswerte (P6b): Zensus-Raster → Kreise (gewichtet, Abdeckung, Geheimhaltung), AGS-Tabellen → NUTS 3."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline.build import kreiswerte, lenses
from pipeline.core import profile, store
from pipeline.core.geo import LAEA, MapProjection

try:
    from test_lenses import small_gisco, small_stats, small_world
except ImportError:  # python -m unittest tests.test_kreiswerte
    from tests.test_lenses import small_gisco, small_stats, small_world

PARAMS = profile.DE.projection_params
PROJ = MapProjection(4000.0, 3020.0, 0.0, "laea", PARAMS, 3035)
_LAEA = LAEA(**PARAMS)


def square(x0_km: float, y0_km: float, size_km: float = 10.0) -> list[list[float]]:
    """Quadrat in EPSG:3035-Kilometern als Ring aus [lon, lat]."""
    corners = [(x0_km, y0_km), (x0_km + size_km, y0_km), (x0_km + size_km, y0_km + size_km), (x0_km, y0_km + size_km)]
    return [list(_LAEA.inverse(x * 1000, y * 1000)) for x, y in corners]


# K1 = x 4000–4010 km, K2 = x 4010–4020 km, beide y 3000–3010 km.
GISCO = {"counties": [{"geoid": "DE111", "name": "K1", "rings": [square(4000, 3000)]},
                      {"geoid": "DE112", "name": "K2", "rings": [square(4010, 3000)]}]}

# Zellmitten in Metern; (4025500, …) liegt in keinem Kreis.
CELLS = [(4002500, 3002500), (4004500, 3002500), (4012500, 3002500), (4025500, 3002500)]


def theme(cells, **cols):
    return {"x": [c[0] for c in cells], "y": [c[1] for c in cells], **cols}


def zensus(**themes):
    base = {"population": theme(CELLS, v=[100, 300, 50, 20]),
            "avg_age": theme(CELLS, v=[40.0, 50.0, 30.0, 70.0])}
    base.update(themes)
    return {"stichtag": "2022-05-15", "dropped": {}, "themes": base}


class ZensusMeanTest(unittest.TestCase):
    def test_zensus_weighted_mean(self):
        v = kreiswerte.zensus_by_county(zensus(), GISCO, PROJ)
        self.assertAlmostEqual(v["DE111"]["age"], 47.5)  # (100·40 + 300·50) / 400, nicht der Zellenmittelwert 45
        self.assertEqual(v["DE112"]["age"], 30.0)
        self.assertEqual(v["DE111"]["raster_pop"], 400)

    def test_tiny_cell_outlier_only_counts_with_its_population(self):
        z = zensus(avg_age=theme(CELLS, v=[104.0, 40.0, 30.0, 70.0]), population=theme(CELLS, v=[1, 999, 50, 20]))
        self.assertAlmostEqual(kreiswerte.zensus_by_county(z, GISCO, PROJ)["DE111"]["age"], 40.064)

    def test_secret_cells_give_null(self):
        z = zensus(rent=theme(CELLS[:2], v=[10.0, 20.0], w=[1, 3]))  # K2 hat keine Zelle mit Miete
        v = kreiswerte.zensus_by_county(z, GISCO, PROJ)
        self.assertIsNone(v["DE112"]["rent"])
        self.assertEqual(v["DE112"]["rent_coverage"], 0.0)
        self.assertNotEqual(v["DE112"]["rent"], 0)

    def test_rent_is_weighted_by_dwellings_not_population(self):
        z = zensus(rent=theme(CELLS[:2], v=[10.0, 20.0], w=[1, 3]))
        self.assertAlmostEqual(kreiswerte.zensus_by_county(z, GISCO, PROJ)["DE111"]["rent"], 17.5)

    def test_missing_theme_gives_no_key(self):
        v = kreiswerte.zensus_by_county(zensus(), GISCO, PROJ)
        self.assertNotIn("rent", v["DE111"])


class CoverageTest(unittest.TestCase):
    def foreign(self):
        # Nur die Zelle mit 100 von 400 Einwohnern in K1 hat einen Wert (Rest geheim): Abdeckung 25 %.
        return zensus(foreign_share=theme(CELLS[:1], v=[0.30]))

    def test_coverage_is_the_population_share_of_cells_with_a_value(self):
        raw = kreiswerte.zensus_raw(self.foreign(), GISCO, PROJ)
        self.assertAlmostEqual(raw["DE111"]["foreign"]["coverage"], 0.25)
        self.assertAlmostEqual(raw["DE111"]["foreign"]["value"], 0.30)
        self.assertEqual(raw["DE112"]["foreign"]["coverage"], 0.0)

    def test_below_the_threshold_the_value_is_null_but_the_coverage_stays(self):
        v = kreiswerte.zensus_by_county(self.foreign(), GISCO, PROJ)
        self.assertLess(0.25, kreiswerte.COVERAGE_MIN)
        self.assertIsNone(v["DE111"]["foreign"])
        self.assertEqual(v["DE111"]["foreign_coverage"], 0.25)

    def test_value_above_the_threshold_is_kept(self):
        v = kreiswerte.zensus_by_county(self.foreign(), GISCO, PROJ, min_coverage=0.2)
        self.assertAlmostEqual(v["DE111"]["foreign"], 0.30)

    def test_threshold_is_a_named_constant_between_zero_and_one(self):
        self.assertTrue(0 < kreiswerte.COVERAGE_MIN < 1)


class ReligionTest(unittest.TestCase):
    def rel(self, shares):
        cols = {k: [s[i] for s in shares] for i, k in enumerate(kreiswerte.RELIGION_KEYS)}
        return zensus(religion=theme(CELLS[:2], **cols))

    def test_religion_category(self):
        # K1: 100 Einwohner (50 % kath.), 300 Einwohner (60 % kath.) → katholisch überwiegt
        z = self.rel([(0.5, 0.2, 0.3), (0.6, 0.1, 0.3)])
        self.assertEqual(kreiswerte.zensus_by_county(z, GISCO, PROJ)["DE111"]["religion"], 0)

    def test_the_largest_weighted_category_wins_not_the_largest_cell(self):
        # Zelle 1 (100 Einw.) ist evangelisch, Zelle 2 (300 Einw.) sonstige/keine: gewichtet gewinnt "sonstige"
        z = self.rel([(0.1, 0.8, 0.1), (0.1, 0.1, 0.8)])
        self.assertEqual(kreiswerte.zensus_by_county(z, GISCO, PROJ)["DE111"]["religion"], 2)

    def test_index_order_is_the_category_order_of_the_lens(self):
        """Befund F24: P6c rechnet den Index über LENS_DEFS[religion].categories in die Kategorie-id um."""
        defn = next(d for d in lenses.LENS_DEFS if d["id"] == "religion")
        self.assertEqual([c["id"] for c in defn["categories"]], list(kreiswerte.RELIGION_KEYS))

    def test_protestant_is_index_one_and_ids_follow_the_lens(self):
        z = self.rel([(0.1, 0.8, 0.1), (0.2, 0.6, 0.2)])
        v = kreiswerte.zensus_by_county(z, GISCO, PROJ)["DE111"]["religion"]
        self.assertEqual(kreiswerte.RELIGION_KEYS[v], "protestant")


class UnassignedTest(unittest.TestCase):
    def test_cells_outside_every_county_are_counted_not_assigned(self):
        report = {}
        v = kreiswerte.zensus_by_county(zensus(), GISCO, PROJ, report)
        self.assertEqual(report["unassigned_cells"], 1)
        self.assertEqual(report["unassigned_pop"], 20)
        self.assertEqual(report["total_pop"], 470)
        self.assertEqual(report["cells"], 4)
        self.assertEqual(v["DE111"]["raster_pop"] + v["DE112"]["raster_pop"], 450)  # die 20 gehen an keinen Kreis

    def test_theme_cell_without_population_cell_still_enters_the_rent_mean_but_not_the_coverage(self):
        extra = (4003500, 3004500)  # in K1, aber keine Bevölkerungszelle
        z = zensus(rent=theme(CELLS[:1] + [extra], v=[10.0, 30.0], w=[1, 1]))
        raw = kreiswerte.zensus_raw(z, GISCO, PROJ)
        self.assertAlmostEqual(raw["DE111"]["rent"]["value"], 20.0)
        self.assertAlmostEqual(raw["DE111"]["rent"]["coverage"], 0.25)


class AgsTest(unittest.TestCase):
    def test_ags_mapping(self):
        out = kreiswerte.ags_by_county({"08111": {"gigabit": 0.97}, "99999": {"gigabit": 0.5}}, {"08111": "DE111"},
                                       {"gigabit": "broadband"})
        self.assertEqual(out, {"DE111": {"broadband": 0.97}})

    def test_unmapped_ags_are_reported(self):
        report = {}
        kreiswerte.ags_by_county({"08111": {"gigabit": 0.97}, "99999": {"gigabit": 0.5}}, {"08111": "DE111"},
                                 {"gigabit": "broadband"}, report)
        self.assertEqual(report["unmapped"], ["99999"])

    def test_missing_value_stays_missing_not_zero(self):
        out = kreiswerte.ags_by_county({"08111": {"gigabit": None}, "08112": {"gigabit": 0.0}},
                                       {"08111": "DE111", "08112": "DE112"}, {"gigabit": "broadband"})
        self.assertNotIn("DE111", out)
        self.assertEqual(out["DE112"], {"broadband": 0.0})  # ein echter Wert 0 bleibt erhalten

    def test_city_states_and_x_codes_map_through_the_ags(self):
        lau = {"11000": "DE300", "02000": "DE600", "16051": "DEG01"}
        out = kreiswerte.ags_by_county({a: {"income_per_capita": 30000.0} for a in lau}, lau,
                                       {"income_per_capita": "income"})
        self.assertEqual(set(out), {"DE300", "DE600", "DEG01"})


class PopulationCheckTest(unittest.TestCase):
    def test_deviation_and_outliers(self):
        values = {"DE111": {"raster_pop": 95}, "DE112": {"raster_pop": 115}, "DE113": {"raster_pop": 5}}
        regions = {"DE111": {"population": 100}, "DE112": {"population": 100}, "DE113": {"population": None}}
        res = kreiswerte.population_check(values, regions)
        self.assertEqual(res["n"], 2)  # DE113 hat keine Referenz
        self.assertEqual(res["outliers"][0][0], "DE112")  # größte Abweichung zuerst
        self.assertAlmostEqual(res["min"], -0.05)
        self.assertAlmostEqual(res["max"], 0.15)
        self.assertEqual(res["over10"], 1)  # Gleitkomma: 0,05 und 0,15 nie auf Gleichheit prüfen (Befund F6)
        self.assertEqual(kreiswerte.population_check({}, {}), {"n": 0})


class ExtraValuesTest(unittest.TestCase):
    """extra_values() auf Interims in einem Temp-Verzeichnis."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = mock.patch.object(store, "INTERIM", Path(self.tmp.name))
        p.start()
        self.addCleanup(p.stop)
        store.save_interim("_world", {"projection": PROJ.to_dict()})
        store.save_interim("gisco_nuts", GISCO)

    def run_extra(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            res = kreiswerte.extra_values()
        self.out = out.getvalue()
        return res

    def save_all(self):
        store.save_interim("zensus_grid", zensus())
        store.save_interim("breitband", {"stand": "2026-06", "sheet": "x", "column": "y",
                                         "kreise": {"08111": {"gigabit": 0.9}, "08115": {"gigabit": 0.8}, "99999": {"gigabit": 0.1}}})
        store.save_interim("vgrdl", {"jahr": 2024, "table": "t", "kreise": {"08111": {"income_per_capita": 35000.0}}})
        store.save_interim("eurostat_lau", {"gemeinden": [], "kreise": {"08111": "DE111", "08115": "DE112"}})

    def test_everything_present(self):
        self.save_all()
        values, missing = self.run_extra()
        self.assertEqual(missing, [])
        self.assertAlmostEqual(values["DE111"]["age"], 47.5)
        self.assertEqual(values["DE111"]["broadband"], 0.9)
        self.assertEqual(values["DE111"]["income"], 35000.0)
        self.assertNotIn("income", values["DE112"])
        self.assertIn("1 Zellen in keinem Kreispolygon (20 Einwohner", self.out)
        self.assertIn("1 AGS ohne NUTS-3-Treffer: 99999", self.out)

    def test_without_breitband_only_broadband_is_missing(self):
        self.save_all()
        (Path(self.tmp.name) / "breitband.json").unlink()
        values, missing = self.run_extra()
        self.assertEqual(missing, ["breitband"])
        self.assertNotIn("broadband", values["DE111"])
        self.assertIn("income", values["DE111"])
        self.assertIn("age", values["DE111"])

    def test_without_zensus_the_raster_lenses_are_missing(self):
        self.save_all()
        (Path(self.tmp.name) / "zensus_grid.json").unlink()
        values, missing = self.run_extra()
        self.assertEqual(missing, ["zensus_grid"])
        self.assertNotIn("age", values["DE111"])
        self.assertIn("broadband", values["DE111"])

    def test_without_the_lau_bridge_both_ags_lenses_are_missing(self):
        self.save_all()
        (Path(self.tmp.name) / "eurostat_lau.json").unlink()
        values, missing = self.run_extra()
        self.assertEqual(missing, ["eurostat_lau"])
        self.assertNotIn("broadband", values["DE111"])
        self.assertNotIn("income", values["DE111"])

    def test_nothing_present(self):
        values, missing = self.run_extra()
        self.assertEqual(values, {})
        self.assertEqual(missing, ["breitband", "eurostat_lau", "vgrdl", "zensus_grid"])

    def test_source_stands(self):
        self.save_all()
        stands = kreiswerte.source_stands()
        self.assertEqual(stands["zensus_grid"], {"year": 2022, "text": "15.05.2022"})
        self.assertEqual(stands["breitband"], {"year": 2026, "text": "Juni 2026"})
        self.assertEqual(stands["vgrdl"], {"year": 2024, "text": "2024"})


class BuildP6bTest(unittest.TestCase):
    """lenses.build() auf der Mini-Welt aus test_lenses, dazu Fixtures für die vier Interims (Kreise A = DE111, B = DE112)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.web = root / "web"
        for p in (mock.patch.object(store, "INTERIM", root / "interim"), mock.patch.object(store, "WEB_DATA", self.web)):
            p.start()
            self.addCleanup(p.stop)
        self.world, self.centre = small_world()
        store.save_interim("_world", self.world)
        gisco = small_gisco()
        # Polygone in EPSG:3035-km um (4321, 3210): A links (x 4301–4321), B rechts (x 4321–4341)
        gisco["counties"][0]["rings"] = [self.rect(4301, 4321)]
        gisco["counties"][1]["rings"] = [self.rect(4321, 4341)]
        gisco["counties"][2]["rings"] = [self.rect(4343, 4345)]  # C: kleiner Kreis ohne Probenpunkt, ein eigener Zellenstreifen
        gisco["scale"] = "1:3 Mio."
        store.save_interim("gisco_nuts", gisco)
        store.save_interim("nuts_stats", small_stats(), vintage="Eurostat-Regionalstatistik: Bevölkerung 1.1.2025")
        self.cells = [(4310500, 3210500), (4312500, 3210500), (4330500, 3210500), (4332500, 3210500), (4344500, 3210500)]
        c = self.cells
        # A: 1.000 und 3.000 Einwohner; B: 1.000 und 3.000 Einwohner. Ausländeranteil in B nur für die kleine Zelle (25 %).
        store.save_interim("zensus_grid", {"stichtag": "2022-05-15", "dropped": {}, "themes": {
            "population": theme(c, v=[1000, 3000, 1000, 3000, 500]),
            "avg_age": theme(c, v=[40.0, 50.0, 35.0, 45.0, 42.0]),
            "foreign_share": theme([c[0], c[1], c[2], c[4]], v=[0.10, 0.20, 0.30, 0.15]),
            "owner_share": theme(c, v=[0.5, 0.5, 0.2, 0.2, 0.4]),
            "vacancy": theme(c, v=[0.02, 0.02, 0.06, 0.06, 0.03]),
            "rent": theme(c, v=[8.0, 10.0, 12.0, 14.0, 9.0], w=[100, 300, 200, 200, 50]),
            "religion": theme(c, catholic=[0.6, 0.6, 0.1, 0.1, 0.3], protestant=[0.2, 0.2, 0.1, 0.1, 0.3],
                              other=[0.2, 0.2, 0.8, 0.8, 0.4])}})
        store.save_interim("breitband", {"stand": "2026-06", "sheet": "s", "column": "c", "kreise": {
            "08111": {"gigabit": 0.9}, "08115": {"gigabit": 0.6}, "08116": {"gigabit": 0.3}}})
        store.save_interim("vgrdl", {"jahr": 2024, "table": "t", "kreise": {
            "08111": {"income_per_capita": 30000.0}, "08115": {"income_per_capita": 26000.0},
            "08116": {"income_per_capita": 28000.0}}})
        store.save_interim("eurostat_lau", {"gemeinden": [], "kreise": {"08111": "DE111", "08115": "DE112", "08116": "DE113"}})

    @staticmethod
    def rect(x0, x1):
        return [list(_LAEA.inverse(x * 1000, y * 1000)) for x, y in ((x0, 3198), (x1, 3198), (x1, 3222), (x0, 3222))]

    def build(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            lenses.build()
        self.out = out.getvalue()
        self.doc = json.loads((self.web / "lenses.json").read_text())
        self.by = {l["id"]: l for l in self.doc["lenses"]}
        return self.doc

    def test_the_eight_lenses_of_p6b_are_present(self):
        self.build()
        self.assertEqual(len(self.doc["lenses"]), 22)
        self.assertEqual([l["id"] for l in self.doc["lenses"]], list(profile.DE.lenses))
        raster = sorted(i for i, l in self.by.items() if l["resolution"] == "raster_1km")
        self.assertEqual(raster, ["age", "foreign", "homeownership", "religion", "rent", "vacancy"])
        self.assertEqual(self.by["broadband"]["resolution"], "nuts3")
        self.assertEqual(self.by["income"]["resolution"], "nuts3")

    def test_hex_values_are_the_weighted_county_means(self):
        self.build()
        self.assertEqual(self.by["age"]["values"][0], 47.5)   # Hex 0 gehört nur zu A
        self.assertEqual(self.by["age"]["values"][7], 42.5)   # Hex 7 nur zu B: (1000·35 + 3000·45) / 4000
        self.assertEqual(self.by["rent"]["values"][0], 9.5)   # (100·8 + 300·10) / 400
        self.assertEqual(self.by["rent"]["values"][7], 13.0)  # (200·12 + 200·14) / 400, gewichtet mit Wohnungen
        self.assertEqual(self.by["broadband"]["values"][0], 0.9)
        self.assertEqual(self.by["income"]["values"][7], 26000)

    def test_below_the_coverage_threshold_the_county_is_null_in_the_lens(self):
        self.build()
        foreign = self.by["foreign"]
        self.assertEqual(foreign["values"][0], 0.175)  # A: (1000·0,1 + 3000·0,2) / 4000, Abdeckung 100 %
        self.assertIsNone(foreign["values"][7])        # B: Abdeckung 25 % < Schwelle: kein Wert, nicht 0
        self.assertEqual((foreign["coverage"]["counties_with_value"], foreign["coverage"]["counties_null"]), (2, 1))
        self.assertEqual(foreign["coverage"]["by_county"]["DE112"], 0.25)
        self.assertEqual(foreign["coverage"]["by_county"]["DE111"], 1.0)
        self.assertIn("1 Kreis liegt unter der Schwelle von 50 % und zeigt keinen Wert.", foreign["description"])
        many = lenses.coverage_sentence({"median": 0.7344, "min": 0.34, "max": 0.99, "threshold": 0.5, "counties_null": 29})
        self.assertIn("73 % der Einwohner", many)
        self.assertIn("29 Kreise liegen unter der Schwelle von 50 % und zeigen keinen Wert.", many)

    def test_zensus_lenses_carry_the_caveat_the_coverage_and_the_year(self):
        self.build()
        for lid in ("age", "foreign", "religion", "homeownership", "rent", "vacancy"):
            l = self.by[lid]
            self.assertIn("Zensus-2022-Gitter", l["note"], lid)
            self.assertIn("15.05.2022", l["note"], lid)
            if lid == "age":  # das Durchschnittsalter hat keine geheimen Zellen
                self.assertNotIn("Geheim gehaltene Zellen fehlen", l["note"])
                self.assertIn("keine Zelle geheim gehalten", l["note"])
            else:
                self.assertIn("Geheim gehaltene Zellen fehlen", l["note"], lid)
                self.assertIn(f"weniger als {int(kreiswerte.COVERAGE_MIN * 100)} % der Einwohner", l["note"], lid)
            self.assertIn("hängt von der Genauigkeit der Kreisgrenzen ab", l["note"], lid)
            self.assertIn("können Zellen im falschen Kreis landen", l["note"], lid)
            self.assertIn("Abdeckung: Im Median der Kreise leben", l["description"], lid)
            self.assertIn("Spannweite", l["description"], lid)
            self.assertTrue(l["description"].startswith("Datenstand 15.05.2022: "), lid)
            self.assertEqual(l["year"], 2022, lid)
            self.assertEqual(l["source"], "zensus_grid")
            self.assertIn("1 Kreis ", l["note"], lid)  # Kreis ohne eigenes Hex (C) steht im Vorbehalt
        self.assertIn("eher zu niedrig", self.by["vacancy"]["note"])
        self.assertIn("Richtung der Verzerrung ist daher offen", self.by["foreign"]["note"])
        self.assertIn("Näherung", self.by["vacancy"]["note"])
        self.assertIn("vermieteten Wohnungen", self.by["rent"]["note"])

    def test_religion_is_a_category_lens(self):
        self.build()
        r = self.by["religion"]
        self.assertEqual(r["format"], "category")
        self.assertEqual([c["id"] for c in r["categories"]], ["catholic", "protestant", "other"])
        self.assertEqual([c["name"] for c in r["categories"]], ["römisch-katholisch", "evangelisch", "sonstige/keine"])
        self.assertEqual(r["ramp"], [c["color"] for c in r["categories"]])
        self.assertEqual((r["scale"], r["domain"]), ("linear", [0, 2]))
        self.assertEqual(r["values"][0], 0)  # A: katholisch
        self.assertEqual(r["values"][7], 2)  # B: sonstige/keine
        self.assertTrue(all(v is None or v in (0, 1, 2) for v in r["values"]))
        self.assertNotIn("Perzentil", r["description"])

    def test_hex_of_two_counties_takes_the_category_with_the_larger_population_weight(self):
        defn = next(d for d in lenses.LENS_DEFS if d["id"] == "religion")
        records = [{"religion": 0}, {"religion": 2}]
        weights = [[(0, 5.0), (1, 4.0)], [(0, 4.0), (1, 5.0)], [(0, 4.0), (1, 4.0)], []]  # Gleichstand: kleinerer Index
        self.assertEqual(lenses.county_lens_values(defn, records, weights), [0, 2, 0, None])

    def test_every_lens_has_a_machine_readable_year(self):
        self.build()
        want = {"density": 2025, "pop_change": 2024, "age65": 2025, "age": 2022, "foreign": 2022, "religion": 2022,
                "gdp_per_capita": 2023, "income": 2024, "unemployment": 2025, "poverty": 2025, "tertiary": 2025, "rd": 2023,
                "broadband": 2026, "homeownership": 2022, "rent": 2022, "vacancy": 2022, "tourism": 2025,
                "life_expectancy": 2024, "forest": 2021, "cropland": 2021, "grassland": 2021, "developed": 2021}
        self.assertEqual({i: l["year"] for i, l in self.by.items()}, want)
        self.assertIn("Datenstand Juni 2026: ", self.by["broadband"]["description"])
        self.assertIn("Datenstand 2024: ", self.by["income"]["description"])

    def test_pop_change_caveat_moved_to_the_note_without_a_cause(self):
        self.build()
        l = self.by["pop_change"]
        self.assertNotIn("Korrektur", l["description"])
        self.assertNotIn("Korrektur", l["note"])
        self.assertIn("vom 1. Januar 2024 zum 1. Januar 2025", l["note"])
        self.assertIn("Ursache aus den Daten nicht hervorgeht", l["note"])
        self.assertIn("Größte Ausschläge in diesem Datenstand: B −1,0 ‰, A +2,5 ‰.", l["note"])

    def test_vintage_names_every_source(self):
        self.build()
        v = self.doc["vintage"]
        for part in ("Eurostat", "Zensus 2022 (Stichtag 15.05.2022)", "Breitbandatlas, Stand Juni 2026", "VGR der Länder 2024",
                     "WorldCover"):
            self.assertIn(part, v)

    def test_without_breitband_only_that_lens_is_missing(self):
        (Path(self.tmp.name) / "interim" / "breitband.json").unlink()
        self.build()
        self.assertEqual(len(self.doc["lenses"]), 21)
        self.assertNotIn("broadband", self.by)
        self.assertIn("income", self.by)
        self.assertIn("age", self.by)
        notes = [m for lv, m in lenses.check(self.web) if lv == "NOTE" and m.startswith("Linse ") and "fehlt" in m]
        self.assertEqual(notes, ["Linse broadband fehlt (Quelle breitband)"])

    def test_without_zensus_the_six_lenses_are_missing(self):
        (Path(self.tmp.name) / "interim" / "zensus_grid.json").unlink()
        self.build()
        self.assertEqual(len(self.doc["lenses"]), 16)
        for lid in ("age", "foreign", "religion", "homeownership", "rent", "vacancy"):
            self.assertNotIn(lid, self.by)

    def test_a_lens_with_most_counties_below_the_threshold_is_not_built_and_the_check_says_so(self):
        z = store.load_interim("zensus_grid")
        z["themes"]["foreign_share"] = theme(self.cells[:1], v=[0.10])  # A 25 %, B 0 %: kein Kreis erreicht die Schwelle
        store.save_interim("zensus_grid", z)
        self.build()
        self.assertNotIn("foreign", self.by)
        self.assertIn("foreign", self.doc["skipped"])
        self.assertIn("Linse foreign nicht gebaut", self.out)
        notes = [m for lv, m in lenses.check(self.web) if lv == "NOTE" and m.startswith("Linse foreign")]
        self.assertEqual(len(notes), 1)
        self.assertIn("Abdeckungsschwelle", notes[0])

    def test_check_reports_the_coverage_and_has_no_failures(self):
        self.build()
        lines = lenses.check(self.web)
        self.assertEqual([m for lv, m in lines if lv == "FAIL"], [])
        notes = [m for lv, m in lines if lv == "NOTE" and "Abdeckung (Einwohner in Zellen mit Wert)" in m]
        self.assertEqual(len(notes), 6)
        self.assertTrue(any(m.startswith("22 Linsen mit resolution: ") for lv, m in lines if lv == "PASS"))

    def test_check_fails_without_coverage_on_a_raster_lens(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "lenses.json").write_text(json.dumps({"vintage": "x", "groups": [], "lenses": [
                {"id": "age", "resolution": "raster_1km", "note": "n", "values": []}]}))
            fails = [m for lv, m in lenses.check(Path(tmp)) if lv == "FAIL"]
        self.assertTrue(any("age" in m and "coverage" in m for m in fails), fails)

    def test_below_threshold_county_keeps_its_coverage_in_the_records(self):
        extra, _ = kreiswerte.extra_values()
        self.assertIsNone(extra["DE112"]["foreign"])  # nicht 0
        self.assertEqual(extra["DE112"]["foreign_coverage"], 0.25)
        self.assertEqual(extra["DE112"]["raster_pop"], 4000)

    def test_polygon_defect_is_in_the_note_with_computed_numbers_and_in_the_data(self):
        self.build()
        rc = self.doc["raster_check"]
        self.assertEqual((rc["n"], rc["eurostat_year"], rc["limit"]), (3, 2025, 0.1))
        self.assertEqual(rc["over_limit"], 3)  # Raster 4.000 / 4.000 / 500 gegen 600.000 / 400.000 / 50.000
        self.assertEqual(rc["outliers"][0]["name"], "A")
        self.assertEqual(rc["outliers"][0]["deviation"], round(4000 / 600000 - 1, 6))
        note = self.by["rent"]["note"]
        self.assertIn(f"Bei {rc['over_limit']} von {rc['n']} Kreisen weicht die Rasterbevölkerung", note)
        self.assertIn("um mehr als 10 % von der Eurostat-Bevölkerung (2025) ab", note)
        self.assertIn("A (−99 %)", note)
        self.assertNotIn("falschen Kreis", self.by["broadband"].get("note", ""))  # nur Raster-Linsen

    def test_note_names_the_scale_of_the_boundary_data(self):
        # P10d: der Maßstab kommt aus dem gisco_nuts-Interim, nicht aus dem Code (hier ein anderer als im Profil).
        g = store.load_interim("gisco_nuts")
        g["scale"] = "1:1 Mio."
        store.save_interim("gisco_nuts", g)
        self.build()
        self.assertEqual(self.doc["raster_check"]["boundary_scale"], "1:1 Mio.")
        for lid in ("age", "rent", "vacancy"):
            self.assertIn("Maßstab 1:1 Mio.", self.by[lid]["note"], lid)
            self.assertNotIn("1:10 Mio.", self.by[lid]["note"], lid)
            self.assertNotIn("1:3 Mio.", self.by[lid]["note"], lid)
        notes = [m for lv, m in lenses.check(self.web) if lv == "NOTE" and m.startswith("Rasterbevölkerung (Zensus 2022)")]
        self.assertIn("Kreisgrenzen 1:1 Mio.", notes[0])

    def test_an_old_gisco_interim_without_scale_says_what_to_run(self):
        # Korrekturrunde 1: ein gisco_nuts-Interim von vor P10d hat kein `scale`; die Meldung nennt den Befehl
        g = store.load_interim("gisco_nuts")
        del g["scale"]
        store.save_interim("gisco_nuts", g)
        with self.assertRaisesRegex(ValueError, r"pipeline process gisco_nuts"):
            self.build()

    def test_without_counties_over_the_limit_the_note_states_the_number_not_a_defect(self):
        s = store.load_interim("nuts_stats")
        for geoid, pop in (("DE111", 4000), ("DE112", 4000), ("DE113", 500)):  # = Rasterbevölkerung
            s["regions"][geoid]["population"] = pop
        store.save_interim("nuts_stats", s)
        self.build()
        self.assertEqual(self.doc["raster_check"]["over_limit"], 0)
        note = self.by["rent"]["note"]
        self.assertIn("Bei keinem der 3 Kreise weicht die Rasterbevölkerung (Zensus 2022) um mehr als 10 % von der "
                      "Eurostat-Bevölkerung (2025) ab", note)
        self.assertIn("über die Kreisgrenzen im Maßstab 1:3 Mio.", note)
        self.assertNotIn("falschen Kreis", note)
        notes = [m for lv, m in lenses.check(self.web) if lv == "NOTE" and m.startswith("Rasterbevölkerung (Zensus 2022)")]
        self.assertIn("0 von 3 Kreisen weichen um mehr als ±10 % ab", notes[0])
        self.assertNotIn("grobe", notes[0])
        self.assertNotIn("tauschen Zellen", notes[0])

    def test_check_has_the_population_note_with_the_five_largest_deviations(self):
        self.build()
        notes = [m for lv, m in lenses.check(self.web) if lv == "NOTE" and m.startswith("Rasterbevölkerung (Zensus 2022)")]
        self.assertEqual(len(notes), 1)
        self.assertIn("3 von 3 Kreisen weichen um mehr als ±10 % ab", notes[0])
        self.assertIn("größte Abweichungen: A −99,3 %", notes[0])

    def test_county_records_carry_the_ratio_raster_to_eurostat(self):
        extra, _ = kreiswerte.extra_values()
        self.assertEqual(extra["DE111"]["raster_ratio"], round(4000 / 600000, 4))
        self.assertEqual(extra["DE113"]["raster_ratio"], 0.01)

    def test_ratio_without_reference_population_is_null(self):
        values = {"DE111": {"raster_pop": 100}, "DE112": {"raster_pop": 5}, "DE113": {}}
        kreiswerte.add_population_ratio(values, {"DE111": {"population": 80}, "DE112": {"population": None}})
        self.assertEqual(values["DE111"]["raster_ratio"], 1.25)
        self.assertIsNone(values["DE112"]["raster_ratio"])
        self.assertNotIn("raster_ratio", values["DE113"])

    def test_check_validates_the_year_field(self):
        def run(l):
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "lenses.json").write_text(json.dumps({"vintage": "x", "groups": [], "lenses": [
                    {"id": "density", "resolution": "nuts3", "values": [], **l}]}))
                return lenses.check(Path(tmp))
        self.assertEqual([m for lv, m in run({"year": 2025}) if lv == "FAIL"], [])
        self.assertEqual([m for lv, m in run({"year": None}) if lv == "FAIL"], [])
        for bad in ("2025", 2025.5, True):
            self.assertTrue(any("year" in m for lv, m in run({"year": bad}) if lv == "FAIL"), bad)
        self.assertTrue(any("year fehlt" in m for lv, m in run({}) if lv == "FAIL"))  # P10d: Pflichtfeld, früher NOTE


if __name__ == "__main__":
    unittest.main()
