"""Linsen (P6a): Kreisdatensätze aus Eurostat, NUTS-2-Vererbung, Hex-Verteilung, lenses.json, Builder-Prüfung."""

import contextlib
import dataclasses
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline.build import lenses
from pipeline.core import profile, store
from pipeline.core.geo import MapProjection
from pipeline.core.hexgrid import HexGrid

NUTS2_NOTE = "Wert der NUTS-2-Region (Regierungsbezirk bzw. Land), für alle ihre Kreise gleich"

STATS = {"regions": {"DE111": {"level": 3, "population": 600000, "pop_65plus": 120000, "pop_change": 2.5, "gdp_per_capita": 90000.0, "nights": 3000000},
                     "DE112": {"level": 3, "population": 400000, "pop_65plus": None, "pop_change": -1.0, "gdp_per_capita": 40000.0, "nights": None},
                     "DE11": {"level": 2, "unemployment": 0.034, "poverty": 0.12, "tertiary": 0.36, "rd": 0.062, "life_expectancy": 82.1}}}


class CountyRecordsTest(unittest.TestCase):
    def test_county_records(self):
        r = lenses.county_records({"counties": ["DE111", "DE112"]}, {"counties": []}, STATS)
        self.assertEqual(r[0]["pop"], 600000)
        self.assertAlmostEqual(r[0]["age65"], 0.2)
        self.assertIsNone(r[1]["age65"])
        self.assertAlmostEqual(r[0]["tourism"], 5.0)
        self.assertIsNone(r[1]["tourism"])
        self.assertEqual(r[1]["unemployment"], 0.034)  # vom NUTS-2-Elter geerbt

    def test_nuts2_values_are_inherited_by_every_county(self):
        r = lenses.county_records({"counties": ["DE111", "DE112"]}, {"counties": []}, STATS)
        for rec in r:
            self.assertEqual((rec["poverty"], rec["tertiary"], rec["rd"], rec["life_expectancy"]), (0.12, 0.36, 0.062, 82.1))

    def test_missing_stays_none_never_zero(self):
        stats = {"regions": {"DE111": {"level": 3, "population": 100, "pop_65plus": None, "nights": None, "gdp_per_capita": None},
                             "DE11": {"level": 2, "unemployment": None}}}
        (rec,) = lenses.county_records({"counties": ["DE111"]}, {"counties": []}, stats)
        for key in ("age65", "tourism", "gdp_per_capita", "pop_change", "unemployment", "poverty", "life_expectancy"):
            self.assertIsNone(rec[key], key)

    def test_no_population_means_no_record(self):
        stats = {"regions": {"DE111": {"level": 3, "population": None}, "DE112": {"level": 3}}}
        self.assertEqual(lenses.county_records({"counties": ["DE111", "DE112", "DE999"]}, {"counties": []}, stats), [None, None, None])

    def test_zero_population_gives_no_ratio(self):
        stats = {"regions": {"DE111": {"level": 3, "population": 0, "pop_65plus": 0, "nights": 5}}}
        self.assertEqual(lenses.county_records({"counties": ["DE111"]}, {"counties": []}, stats), [None])

    def test_density_uses_land_area(self):
        stats = {"regions": {"DE111": {"level": 3, "population": 1000, "area_km2": 50.0}}}
        (rec,) = lenses.county_records({"counties": ["DE111"]}, {"counties": []}, stats)
        self.assertEqual(rec["land_km2"], 50.0)
        self.assertAlmostEqual(rec["density"], 20.0)

    def test_gisco_centre_and_extra(self):
        gisco = {"counties": [{"geoid": "DE111", "name": "x", "lon": 9.1, "lat": 48.7}]}
        r = lenses.county_records({"counties": ["DE111", "DE112"]}, gisco, STATS, extra={"DE111": {"income": 31000.0}})
        self.assertEqual((r[0]["lon"], r[0]["lat"]), (9.1, 48.7))
        self.assertEqual(r[0]["income"], 31000.0)
        self.assertNotIn("income", r[1])
        self.assertIsNone(r[1].get("lon"))


class DefsTest(unittest.TestCase):
    def test_defs_match_overview(self):
        d = {x["id"]: x for x in lenses.LENS_DEFS}
        self.assertEqual(d["unemployment"]["resolution"], "nuts2")
        self.assertEqual(d["unemployment"]["note"], NUTS2_NOTE)
        self.assertEqual(d["gdp_per_capita"]["format"], "eur")
        self.assertEqual(d["pop_change"]["resolution"], "nuts3")
        self.assertTrue(all(x["group"] in {"people", "prosperity", "knowledge", "life", "land"} for x in lenses.LENS_DEFS))

    def test_every_def_is_complete(self):
        keys = {"id", "key", "group", "name", "icon", "emoji", "unit", "format", "scale", "ramp", "higher_is", "source",
                "resolution", "description"}
        for x in lenses.LENS_DEFS:
            self.assertLessEqual(keys, x.keys(), x["id"])
            self.assertIn(x["resolution"], {"hex", "nuts3", "nuts2", "raster_1km"}, x["id"])
            if x["resolution"] in {"nuts2", "raster_1km"}:
                self.assertTrue(x.get("note", "").strip(), x["id"])

    def test_table_of_the_contract(self):
        """Gruppe, Quelle, resolution, Format und Icon je Linse nach 00 §5.11 / Datenvertrag v3."""
        want = {
            "density": ("people", "nuts_stats", "nuts3", "int", "l-people"),
            "pop_change": ("people", "nuts_stats", "nuts3", "float", "l-people"),
            "age65": ("people", "nuts_stats", "nuts3", "pct", "l-age"),
            "age": ("people", "zensus_grid", "raster_1km", "years", "l-age"),
            "foreign": ("people", "zensus_grid", "raster_1km", "pct", "l-foreign-born"),
            "religion": ("people", "zensus_grid", "raster_1km", "category", "l-faith-tradition"),
            "gdp_per_capita": ("prosperity", "nuts_stats", "nuts3", "eur", "l-income"),
            "income": ("prosperity", "vgrdl", "nuts3", "eur", "l-income"),
            "unemployment": ("prosperity", "nuts_stats", "nuts2", "pct", "l-poverty"),
            "poverty": ("prosperity", "nuts_stats", "nuts2", "pct", "l-poverty"),
            "tertiary": ("knowledge", "nuts_stats", "nuts2", "pct", "l-degrees"),
            "rd": ("knowledge", "nuts_stats", "nuts2", "pct", "l-degrees"),
            "broadband": ("knowledge", "breitband", "nuts3", "pct", "l-broadband"),
            "homeownership": ("life", "zensus_grid", "raster_1km", "pct", "l-homeownership"),
            "rent": ("life", "zensus_grid", "raster_1km", "float", "l-home"),
            "vacancy": ("life", "zensus_grid", "raster_1km", "pct", "l-home"),
            "tourism": ("life", "nuts_stats", "nuts3", "float", "l-amenities"),
            "life_expectancy": ("life", "nuts_stats", "nuts2", "years", "l-uninsured"),
            "forest": ("land", "worldcover", "hex", "pct", "l-forest"),
            "cropland": ("land", "worldcover", "hex", "pct", "l-farmland"),
            "grassland": ("land", "worldcover", "hex", "pct", "l-farmland"),
            "developed": ("land", "worldcover", "hex", "pct", "l-developed"),
        }
        got = {x["id"]: (x["group"], x["source"], x["resolution"], x["format"], x["icon"]) for x in lenses.LENS_DEFS}
        self.assertEqual(got, want)

    def test_land_lens_keys_follow_the_contract(self):
        """Befund F11: Linse cropland/grassland, Kreisspalte/Weltschlüssel crop/pasture."""
        d = {x["id"]: x["key"] for x in lenses.LENS_DEFS}
        self.assertEqual((d["cropland"], d["grassland"], d["forest"], d["developed"]), ("crop", "pasture", "forest", "developed"))
        for lid in ("density", "pop_change", "age65", "gdp_per_capita", "unemployment", "tourism"):
            self.assertEqual(d[lid], lid)

    def test_order_follows_the_profile(self):
        ids = [x["id"] for x in lenses.LENS_DEFS]
        self.assertEqual(ids, [i for i in profile.DE.lenses if i in ids])

    def test_texts_are_german_and_gdp_names_the_workplace(self):
        d = {x["id"]: x for x in lenses.LENS_DEFS}
        self.assertIn("BIP am Arbeitsort je Einwohner am Wohnort – kreisfreie Städte mit vielen Einpendlern liegen deshalb hoch",
                      d["gdp_per_capita"]["description"])
        for x in lenses.LENS_DEFS:
            for field in ("name", "unit", "description"):
                self.assertNotRegex(x[field], r"\b(share|people|the|of|county|counties)\b", f"{x['id']}.{field}")

    def test_land_texts_state_the_worldcover_limits(self):
        d = {x["id"]: x for x in lenses.LENS_DEFS}
        text = d["forest"]["description"] + " " + d["forest"]["note"]
        self.assertIn("Baumbedeckung", text)
        self.assertIn("nicht Waldfläche", text)
        self.assertIn("Laub- und Nadelwald", text)
        self.assertIn("Acker und Grünland zusammen", text)  # Gruppenregel seit P3d
        self.assertIn("Grasland", d["grassland"]["description"] + d["grassland"]["note"])
        self.assertIn("unterschätzt", d["developed"]["description"] + d["developed"]["note"])


class HelperTest(unittest.TestCase):
    def test_round_value(self):
        self.assertIsNone(lenses.round_value(None, "pct"))
        self.assertEqual(lenses.round_value(0.123456, "pct"), 0.1235)
        self.assertEqual(lenses.round_value(81.234, "years"), 81.2)
        self.assertEqual(lenses.round_value(31234.6, "eur"), 31235)
        self.assertEqual(lenses.round_value(12.3456, "float"), 12.35)
        self.assertEqual(lenses.round_value(1234.56, "float"), 1235)

    def test_domain_of_a_lens_with_few_values_does_not_collapse(self):
        vals = [None] + [0.034] * 30 + [0.05] * 8
        lo, hi = lenses.percentile_domain(vals, False)
        self.assertLess(lo, hi)
        lo, hi = lenses.percentile_domain([0.04] * 5, False)  # lauter gleiche Werte
        self.assertLess(lo, hi)
        lo, hi = lenses.percentile_domain([12.0] * 5, True)
        self.assertGreater(lo, 0)
        self.assertLess(lo, hi)
        self.assertIsNone(lenses.percentile_domain([None, None], False))

    def test_homeless_counties(self):
        stats = {"regions": {"DE111": {"population": 600000}, "DE112": {"population": 400000}, "DE113": {"population": 50000}}}
        codes, pop = lenses.counties_without_hex(["DE111", "DE112", "DE113"], [0, 0, 1, -1, 1], stats)
        self.assertEqual((codes, pop), (["DE113"], 50000))

    def test_caveat_names_the_real_numbers_in_german(self):
        text = lenses.kreis_vorbehalt(["DE113", "DE114"], 3_914_194)
        self.assertIn("2 Kreise", text)
        self.assertIn("3,9 Mio. Einwohner", text)
        self.assertIn("kein eigenes Hex", text)
        self.assertEqual(lenses.kreis_vorbehalt([], 0), "")
        self.assertIn("1 Kreis ", lenses.kreis_vorbehalt(["DE113"], 50000))


def small_world():
    """12 Hexe (4 × 3, Radius 8 km): Kreis A (DE111) links, B (DE112) rechts, C (DE113, 50.000 Einwohner) ohne
    Probenpunkt; sein Mittelpunkt liegt auf dem Hex `centre`."""
    params = profile.DE.projection_params
    native = MapProjection(0.0, 0.0, 0.0, "laea", params, 3035).native(10.0, 52.0)
    proj = MapProjection(native[0] - 20.0, native[1] + 12.0, 0.0, "laea", params, 3035)
    grid = HexGrid(8.0, 4, 3)
    centre = grid.cell_at(*proj(10.0, 52.0))
    owner = [0] * 9 + [-1] * 3
    samples = [[0] * 7, [0] * 7, [0, 0, 0, 0, 1, 1, 1], [1] * 7, [1, 1, 1, 1, 1, 0, -1], [0] * 6 + [-1],
               [1] * 7, [1] * 7, [1, 1, 1, -1, -1, -1, -1], [], [], []]
    n = grid.size
    pct = {k: [0] * n for k in ("forest", "crop", "pasture", "grass", "shrub", "wetland", "developed")}
    pct["forest"][0], pct["pasture"][0], pct["crop"][1], pct["developed"][2] = 40, 25, 60, 10
    cover = [7, 7, 7, 3, 3, 3, 0, 3, 3, 0, 0, 0]  # Hex 6: keine Landbedeckung
    county = [0, 0, 0, 1, 1, 0, 1, 1, 1, -1, -1, -1]
    return {"grid": grid.to_dict(), "projection": proj.to_dict(), "owner": owner, "county": county, "county_samples": samples,
            "states": ["DE1"], "state_abbr": ["BW"], "counties": ["DE111", "DE112", "DE113"], "water": [0] * n,
            "cover": cover, "pct": pct}, centre


def small_gisco():
    return {"nuts_version": 2024, "states": [], "counties": [
        {"geoid": "DE111", "name": "A", "state_fips": "DE1", "rings": [], "lon": 9.0, "lat": 51.9},
        {"geoid": "DE112", "name": "B", "state_fips": "DE1", "rings": [], "lon": 11.0, "lat": 52.1},
        {"geoid": "DE113", "name": "C", "state_fips": "DE1", "rings": [], "lon": 10.0, "lat": 52.0}]}


def small_stats():
    regions = {"DE111": {"level": 3, "name": "A", "population": 600000, "pop_65plus": 120000, "pop_change": 2.5,
                         "gdp_per_capita": 90000.0, "nights": 3000000, "area_km2": 300.0},
               "DE112": {"level": 3, "name": "B", "population": 400000, "pop_65plus": 100000, "pop_change": -1.0,
                         "gdp_per_capita": 40000.0, "nights": 400000, "area_km2": 500.0},
               "DE113": {"level": 3, "name": "C", "population": 50000, "pop_65plus": 10000, "pop_change": 0.5,
                         "gdp_per_capita": None, "nights": 100000, "area_km2": 40.0},
               "DE11": {"level": 2, "name": "Region", "unemployment": 0.034, "poverty": 0.12, "tertiary": 0.36, "rd": 0.062,
                        "life_expectancy": 82.1}}
    return {"nuts_version": 2024, "years": {"population": 2025, "gdp": 2023, "unemployment": 2025, "pop_change": 2024,
                                            "tourism": 2025, "tertiary": 2025, "poverty": 2025, "life_expectancy": 2024,
                                            "rd": 2023}, "regions": regions}


class BuildSyntheticTest(unittest.TestCase):
    """Echter build() auf einer Mini-Welt in einem Temp-Verzeichnis (store.INTERIM / store.WEB_DATA gepatcht)."""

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
        store.save_interim("gisco_nuts", small_gisco())
        store.save_interim("nuts_stats", small_stats(), vintage="Eurostat-Regionalstatistik: Bevölkerung 1.1.2025, "
                                                                 "Erwerbstätige und BIP 2023")
        self.assertGreaterEqual(self.world["owner"][self.centre], 0)  # der Mittelpunkt von C liegt auf Land

    def build(self, prof=None):
        patch = mock.patch.object(profile, "get", return_value=prof) if prof else contextlib.nullcontext()
        with patch, contextlib.redirect_stdout(io.StringIO()) as out:
            lenses.build()
        self.out = out.getvalue()
        return json.loads((self.web / "lenses.json").read_text())

    def test_density_is_conserved_with_an_unsampled_county(self):
        doc = self.build()
        dens = next(l for l in doc["lenses"] if l["id"] == "density")
        self.assertEqual(dens["resolution"], "nuts3")
        grid = HexGrid(**self.world["grid"])
        hex_area = 1.5 * 3 ** 0.5 * grid.radius ** 2
        total = 0.0
        for i, v in enumerate(dens["values"]):
            if v is None:
                continue
            s = self.world["county_samples"][i]
            total += v * hex_area * sum(1 for k in s if k >= 0) / len(s)
        self.assertAlmostEqual(total / 1_050_000, 1.0, delta=0.005)

    def test_unsampled_county_lands_on_its_centre_hex(self):
        doc = self.build()
        dens = next(l for l in doc["lenses"] if l["id"] == "density")
        # das Mittelpunkt-Hex trägt die 50.000 Einwohner von C zusätzlich: dichter als ohne sie
        base = next(l for l in self.build_without_c() if l["id"] == "density")
        self.assertGreater(dens["values"][self.centre], base["values"][self.centre])

    def build_without_c(self):
        stats = small_stats()
        stats["regions"]["DE113"]["population"] = None
        store.save_interim("nuts_stats", stats)
        return self.build()["lenses"]

    def test_every_lens_has_resolution_and_nuts2_has_note(self):
        doc = self.build()
        self.assertEqual(len(doc["lenses"]), 14)
        for l in doc["lenses"]:
            self.assertIn(l["resolution"], {"hex", "nuts3", "nuts2"}, l["id"])
            self.assertNotIn("key", l)
            if l["resolution"] == "nuts2":
                self.assertTrue(l["note"].startswith(NUTS2_NOTE + ". Vorbehalt: "), l["id"])
            self.assertLess(l["domain"][0], l["domain"][1], l["id"])
        self.assertEqual([g["id"] for g in doc["groups"]], ["people", "prosperity", "knowledge", "life", "land"])
        self.assertIn("Eurostat", doc["vintage"])

    def test_land_lenses(self):
        doc = self.build()
        by = {l["id"]: l for l in doc["lenses"]}
        self.assertIn("grassland", by)
        self.assertEqual(by["forest"]["values"][0], 0.4)
        self.assertEqual(by["grassland"]["values"][0], 0.25)
        self.assertEqual(by["cropland"]["values"][1], 0.6)
        self.assertEqual(by["developed"]["values"][2], 0.1)
        self.assertEqual(by["forest"]["resolution"], "hex")
        self.assertIsNone(by["forest"]["values"][6])  # cover 0: keine Daten, nicht 0 %
        self.assertIsNone(by["forest"]["values"][9])  # außerhalb

    def test_missing_values_are_null_not_zero(self):
        doc = self.build()
        gdp = next(l for l in doc["lenses"] if l["id"] == "gdp_per_capita")
        # Hex 7 besteht nur aus Kreis B (DE112, 40.000 €): Wert vorhanden; C hat keinen BIP-Wert und zählt nicht mit
        self.assertEqual(gdp["values"][7], 40000)
        self.assertNotIn(0, [v for v in gdp["values"] if v is not None])
        self.assertIsNone(gdp["values"][9])

    def test_counties_without_a_value_are_dropped_from_the_mean(self):
        doc = self.build()
        gdp = next(l for l in doc["lenses"] if l["id"] == "gdp_per_capita")
        self.assertEqual(gdp["values"][self.centre] is None, False)
        self.assertGreater(gdp["values"][self.centre], 0)

    def test_age65_and_tourism_ratios(self):
        doc = self.build()
        by = {l["id"]: l for l in doc["lenses"]}
        self.assertEqual(by["age65"]["values"][0], 0.2)  # Hex 0: nur A, 120.000 / 600.000
        self.assertEqual(by["tourism"]["values"][0], 5.0)
        self.assertEqual(by["tourism"]["values"][7], 1.0)  # nur B: 400.000 / 400.000

    def test_caveat_for_counties_without_a_hex(self):
        doc = self.build()
        by = {l["id"]: l for l in doc["lenses"]}
        for lid in ("density", "age65", "unemployment"):
            self.assertIn("1 Kreis ", by[lid]["note"], lid)
            self.assertIn("kein eigenes Hex", by[lid]["note"], lid)
        self.assertNotIn("kein eigenes Hex", by["forest"].get("note", ""))  # Landlinsen: pro Hex gemessen
        self.assertIn("Kreise ohne eigenes Hex", self.out)

    def test_year_is_in_the_description(self):
        doc = self.build()
        by = {l["id"]: l for l in doc["lenses"]}
        self.assertIn("2023", by["gdp_per_capita"]["description"])
        self.assertTrue(by["density"]["description"].startswith("Datenstand 2025: "))
        self.assertIn("2024", by["pop_change"]["description"])
        self.assertIn("2021", by["forest"]["description"])

    def test_domain_note_is_german(self):
        doc = self.build()
        for l in doc["lenses"]:
            self.assertIn("Perzentil", l["description"], l["id"])
            self.assertNotIn("percentile", l["description"])

    def test_active_lenses_come_from_the_profile(self):
        prof = dataclasses.replace(profile.DE, lenses=tuple(i for i in profile.DE.lenses if i != "tourism"))
        ids = [l["id"] for l in self.build(prof)["lenses"]]
        self.assertNotIn("tourism", ids)
        self.assertIn("density", ids)

    def test_without_land_cover_the_land_lenses_are_skipped(self):
        world = dict(self.world)
        del world["pct"]
        store.save_interim("_world", world)
        ids = [l["id"] for l in self.build()["lenses"]]
        self.assertNotIn("forest", ids)
        self.assertIn("density", ids)

    def test_check_reports_the_lenses_of_p6b_as_notes(self):
        self.build()
        lines = lenses.check(self.web)
        notes = [m for lv, m in lines if lv == "NOTE" and m.startswith("Linse ")]
        missing = {"age", "foreign", "religion", "income", "broadband", "homeownership", "rent", "vacancy"}
        self.assertEqual({m.split()[1] for m in notes}, missing)
        self.assertIn("Linse age fehlt (Quelle zensus_grid)", notes)
        self.assertEqual([lv for lv, _ in lines if lv in ("FAIL", "WARN")], [])
        passes = [m for lv, m in lines if lv == "PASS"]
        self.assertTrue(any(m.startswith("14 Linsen mit resolution: ") and "nuts2 ×" in m for m in passes), passes)

    def test_check_reports_counties_without_a_hex_with_numbers(self):
        self.build()
        # world.json für die Prüfung: C (Index 2) besitzt in `county` kein Hex
        (self.web / "world.json").write_text(json.dumps({"counties": [{"geoid": g} for g in self.world["counties"]],
                                                         "county": self.world["county"]}))
        lines = lenses.check(self.web)
        hit = [m for lv, m in lines if lv == "NOTE" and "ohne eigenes Hex" in m]
        self.assertEqual(len(hit), 1)
        self.assertIn("1 Kreis", hit[0])
        self.assertIn("50.000 Einwohner", hit[0])


class CheckTest(unittest.TestCase):
    def lens(self, **kw):
        base = {"id": "density", "resolution": "nuts3", "values": []}
        return {**base, **kw}

    def run_check(self, lens_list, **kw):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "lenses.json").write_text(json.dumps({"vintage": "x", "groups": [], "lenses": lens_list}))
            return lenses.check(Path(tmp), **kw)

    def test_missing_file_is_a_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual({lv for lv, _ in lenses.check(Path(tmp))}, {"NOTE"})

    def test_missing_resolution_or_note_fails(self):
        lines = self.run_check([{"id": "density", "values": []}, self.lens(id="unemployment", resolution="nuts2")])
        fails = [m for lv, m in lines if lv == "FAIL"]
        self.assertTrue(any("density" in m and "resolution" in m for m in fails), fails)
        self.assertTrue(any("unemployment" in m and "note" in m for m in fails), fails)


if __name__ == "__main__":
    unittest.main()
