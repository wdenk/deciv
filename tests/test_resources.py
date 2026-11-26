"""Builder-Helfer von resources.py: Kraftwerke, Schwellen, Namen, Quellen (reine Funktionen auf kleinen Eingaben)."""

import dataclasses
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline.build import resources
from pipeline.core import profile
from pipeline.core.geo import MapProjection
from pipeline.core.hexgrid import HexGrid

PROJ = MapProjection(min_x=4000.0, max_y=3600.0, margin=64.0)
GRID = HexGrid(radius=8.0, cols=10, rows=10)


def lonlat(col, row, dx=0.0):
    """lon/lat der Mitte der Zelle (col, row), um dx km nach Osten verschoben."""
    x, y = GRID.center(col, row)
    return PROJ.inverse(x + dx, y)


def world(water=()):
    """10 × 10 Zellen, alles Land des Landes NI, außer den Zellen in `water` (-1)."""
    owner = [0] * GRID.size
    for col, row in water:
        owner[GRID.index(col, row)] = -1
    return {"projection": PROJ.to_dict(), "grid": GRID.to_dict(), "owner": owner, "county": [0] * GRID.size,
            "counties": ["DE111"], "states": ["DE9"], "state_abbr": ["NI"]}


def plant(id, col, row, fuels, source="mastr", name=None, operator=None, offshore=False, dx=0.0):
    lon, lat = lonlat(col, row, dx)
    return {"id": id, "name": name or id, "operator": operator, "lon": lon, "lat": lat, "offshore": offshore,
            "fuels": {k: {"mw": float(mw), "units": 1, "years": [2010, 2012]} for k, mw in fuels.items()},
            "source": source}


def run(plants, water=(), prof=None):
    prof = prof or profile.get()
    place = resources.Placer(world(water))
    return resources.power_plants(place, plants, resources.thresholds(prof), prof.offshore_rings)


class TypesTest(unittest.TestCase):
    def test_types_ids_and_internal_fields(self):
        self.assertEqual([t["id"] for t in resources.TYPES],
                         ["hydro", "coal_plant", "gas_plant", "oil_plant", "pumped_storage", "geothermal", "wind",
                          "solar", "battery", "biomass"])
        self.assertNotIn("nuclear", resources.BY_ID)  # keine Kernkraft: 0 Einheiten in Betrieb

    def test_thresholds_from_profile(self):
        t = resources.thresholds(profile.get())
        self.assertEqual({k: t[k] for k in ("hydro", "coal_plant", "gas_plant", "pumped_storage")},
                         {"hydro": 100, "coal_plant": 500, "gas_plant": 500, "pumped_storage": 300})
        self.assertEqual({k: t[k] for k in ("wind", "solar", "battery", "geothermal")},
                         {"wind": 51, "solar": 51, "battery": 41, "geothermal": 10})

    def test_oil_and_biomass_have_no_profile_key_and_follow_gas_and_wind(self):
        t = resources.thresholds(profile.get())
        self.assertEqual((t["oil_plant"], t["biomass"]), (500, 51))
        own = dataclasses.replace(profile.get(), plant_min_mw={**profile.get().plant_min_mw, "oil": 300},
                                  cluster_min_base_mw={**profile.get().cluster_min_base_mw, "biomass": 1000})
        t = resources.thresholds(own)
        self.assertEqual((t["oil_plant"], t["biomass"]), (300, 102))  # 1000 × (8/25)²

    def test_thresholds_follow_the_radius(self):
        big = dataclasses.replace(profile.get(), radius_km=25.0)
        self.assertEqual(resources.thresholds(big)["wind"], 500)


class NamesTest(unittest.TestCase):
    def test_tidy_german_names(self):
        self.assertEqual(resources._tidy("Windpark Nordsee Ost GmbH & Co. KG"), "Nordsee Ost")
        self.assertEqual(resources._tidy("Natürlich Südpfalz GmbH ＆ Co.KG"), "Natürlich Südpfalz")
        self.assertEqual(resources._tidy("SILUX Solarpark 1 GmbH ＆ Co. KG"), "SILUX 1")
        self.assertEqual(resources._tidy("Solarpark Alttrebbin AG"), "Alttrebbin")
        self.assertEqual(resources._tidy("  Windpark   Hohe See "), "Hohe See")
        self.assertEqual(resources._tidy("WKN Windkraft Nord GmbH &Co. Apensen"), "WKN Windkraft Nord Apensen")
        self.assertEqual(resources._tidy("LHI SolarWind Euerwang GmbH & Co. KG (Erweiterung)"),
                         "LHI SolarWind Euerwang (Erweiterung)")
        self.assertEqual(resources._tidy("Müller & Cohen"), "Müller & Cohen")

    def test_tidy_drops_building_stage_and_project_numbers(self):
        self.assertEqual(resources._tidy("Altmannstein-Winden - P22-617 - Teil 10.999,11 kWp SOL23-2/042"),
                         "Altmannstein-Winden")
        self.assertEqual(resources._tidy("Seubersdorf V P23-554"), "Seubersdorf V")

    def test_tidy_keeps_a_name_that_is_only_filler_or_legal_form(self):
        self.assertEqual(resources._tidy("Solarpark"), "Solarpark")
        self.assertEqual(resources._tidy("GmbH"), "GmbH")

    def test_tidy_strips_machine_designators_but_not_park_numbers(self):
        self.assertEqual(resources._tidy("KW Wehr MS A9"), "KW Wehr")
        self.assertEqual(resources._tidy("PSW Goldisthal PSS A"), "PSW Goldisthal")
        self.assertEqual(resources._tidy("Waldeck 2 F1"), "Waldeck 2")
        self.assertEqual(resources._tidy("Walchenseekraftwerk D F1"), "Walchenseekraftwerk")
        self.assertEqual(resources._tidy("TögingNeu MS1"), "TögingNeu")
        self.assertEqual(resources._tidy("Borkum Riffgrund 3"), "Borkum Riffgrund 3")
        self.assertEqual(resources._tidy("Gode Wind 1"), "Gode Wind 1")

    def test_group_name(self):
        def m(name, mw):
            return ({"name": name}, {"mw": mw}, 0, 0)

        self.assertEqual(resources.group_name([m("KW Wehr MS A9", 635), m("KW Wehr MS B9", 227)]), "KW Wehr")
        self.assertEqual(resources.group_name([m("Alta Wind V", 300), m("Alta Wind X", 200), m("Anderer Park", 50)]),
                         "Alta Wind")
        self.assertEqual(resources.group_name([m("Kraftwerk Mitte", 498), m("Kraftwerk Süd", 410)]),
                         "Kraftwerk Mitte (+1)")

    def test_group_name_adds_the_operator_to_an_all_purpose_name(self):
        lead = ({"name": "Süd", "operator": "SWM Services GmbH"}, {"mw": 128}, 0, 0)
        self.assertEqual(resources.group_name([lead, ({"name": "Anderes Werk", "operator": None}, {"mw": 98}, 0, 0)]),
                         "Süd, SWM Services (+1)")
        self.assertEqual(resources.group_name([({"name": "Süd", "operator": None}, {"mw": 1}, 0, 0)]), "Süd")

    def test_german_number_output(self):
        self.assertEqual(resources._de(29809.4), "29.809")
        self.assertEqual(resources._de(1234.5, 1), "1.234,5")
        self.assertEqual(resources._de(0), "0")


SOURCES = {
    "mastr": {"stand": "2026-11-26", "mw_basis": "netto", "source": "mastr",
              "stats": {"in_operation": {"wind": {"units": 100, "mw": 1000.0}, "solar": {"units": 900, "mw": 5000.0},
                                         "coal_hard": {"units": 5, "mw": 1500.0}, "coal_lignite": {"units": 4, "mw": 1400.0},
                                         "gas": {"units": 500, "mw": 3600.0}, "oil": {"units": 80, "mw": 700.0}},
                        "mapped": {"wind": {"units": 90, "mw": 990.5, "plants": 40}}},
              "plants": [plant("W1", 2, 2, {"wind": 60}), plant("O1", 2, 3, {"other": 5}),
                         plant("C1", 2, 4, {"coal": 900})]},  # Kohle gehört im MaStR nicht zur Karte
    "opsd": {"stand": "2020-10-01", "mw_basis": "netto", "source": "opsd",
             "plants": [plant("K1", 3, 3, {"coal": 800, "gas": 100}, source="opsd", operator="RWE Power AG"),
                        plant("B1", 3, 4, {"hydro": 50}, source="opsd")]},  # Wasser gehört nicht zu OPSD
}


class LoadTest(unittest.TestCase):
    def test_load_merges_both_sources_and_keeps_only_their_fuels(self):
        plants, vintage = resources.load_plants(SOURCES)
        self.assertEqual([p["id"] for p in plants], ["W1", "K1"])
        self.assertEqual({p["source"] for p in plants}, {"mastr", "opsd"})
        self.assertTrue(vintage.startswith("MaStR, Stand 2026-11-26; OPSD, Stand 2020-10-01"))
        self.assertIn("seither stillgelegte Blöcke", vintage)

    def test_load_sources_reads_both_interims(self):
        seen = []
        with mock.patch.object(resources, "load_interim", side_effect=lambda n: seen.append(n) or {"stand": n}):
            self.assertEqual(resources.load_sources(), {"mastr": {"stand": "mastr"}, "opsd": {"stand": "opsd"}})
        self.assertEqual(seen, ["mastr", "opsd"])


class PowerPlantsTest(unittest.TestCase):
    def test_cluster_threshold_from_profile(self):
        items, _ = run([plant("A", 4, 4, {"wind": 30}), plant("B", 4, 4, {"wind": 25}, dx=1.0)])
        self.assertEqual([(i["type"], i["value"], i["cell"]) for i in items], [("wind", 55, GRID.index(4, 4))])
        items, _ = run([plant("A", 4, 4, {"wind": 40})])
        self.assertEqual(items, [])  # 40 < 51
        items, _ = run([plant("A", 4, 4, {"wind": 51})])
        self.assertEqual(len(items), 1)  # die Schwelle selbst zählt

    def test_cluster_in_other_cell_is_separate(self):
        items, _ = run([plant("A", 4, 4, {"wind": 30}), plant("B", 5, 4, {"wind": 30})])
        self.assertEqual(items, [])

    def test_hybrid_counts_in_every_cluster(self):
        items, _ = run([plant("H", 4, 4, {"wind": 60, "battery": 45})])
        self.assertEqual(sorted((i["type"], i["value"]) for i in items), [("battery", 45), ("wind", 60)])

    def test_site_pools_the_machines_of_one_power_station(self):
        items, _ = run([plant("A", 4, 4, {"pumped_storage": 227.5}, name="KW Wehr MS B9"),
                        plant("B", 4, 4, {"pumped_storage": 227.5}, name="KW Wehr MS B10", dx=0.5)])
        self.assertEqual([(i["type"], i["name"], i["value"]) for i in items], [("pumped_storage", "KW Wehr", 455)])
        items, _ = run([plant("A", 4, 4, {"pumped_storage": 150})])
        self.assertEqual(items, [])  # unter 300 MW

    def test_one_icon_for_a_plant_with_several_qualifying_fuels(self):
        both = plant("S", 4, 4, {"gas": 572, "coal": 510}, source="opsd")  # Staudinger: Gas ist größer
        items, _ = run([both])
        self.assertEqual([(i["type"], i["value"]) for i in items], [("gas_plant", 572)])
        items, _ = run([plant("W", 4, 4, {"coal": 1961, "gas": 400}, source="opsd")])  # Weisweiler: Gas unter 500
        self.assertEqual([(i["type"], i["value"]) for i in items], [("coal_plant", 1961)])
        self.assertIn("auch Gas 400 MW", items[0]["detail"])

    def test_other_fuels_of_a_site_do_not_block_it_when_the_main_fuel_falls_short(self):
        items, _ = run([plant("X", 4, 4, {"gas": 480, "oil": 300}, source="opsd")])
        self.assertEqual(items, [])

    def test_oil_uses_the_gas_threshold(self):
        items, _ = run([plant("I", 4, 4, {"oil": 772}, source="opsd"), plant("M", 6, 4, {"oil": 426}, source="opsd")])
        self.assertEqual([(i["type"], i["value"]) for i in items], [("oil_plant", 772)])

    def test_detail_is_german_and_omits_a_missing_operator(self):
        items, _ = run([plant("K", 4, 4, {"coal": 800}, source="opsd", operator="RWE Power AG"),
                        plant("A", 6, 4, {"wind": 80})])
        coal = next(i for i in items if i["type"] == "coal_plant")
        wind = next(i for i in items if i["type"] == "wind")
        self.assertEqual(coal["detail"], "1 Block, Inbetriebnahme 2010–2012, RWE Power AG")
        self.assertEqual(wind["detail"], "1 Einheit, Inbetriebnahme 2010–2012")  # operator ist im MaStR immer null
        self.assertNotIn("None", wind["detail"])
        self.assertEqual({i["source"] for i in items}, {"opsd", "mastr"})

    def test_offshore_lands_on_the_nearest_coast_cell(self):
        water = [(c, r) for c in range(10) for r in range(0, 4)]  # Nordsee oben
        offshore = plant("O", 4, 1, {"wind": 400}, offshore=True)  # 3 Reihen vor dem Land
        items, dropped = run([offshore], water=water)
        self.assertEqual(len(items), 1)
        self.assertEqual(dropped["offshore"], 0)
        self.assertEqual(world(water)["owner"][items[0]["cell"]], 0)  # eine Landzelle
        self.assertIn("auf See", items[0]["detail"])

    def test_offshore_beyond_reach_is_dropped_and_counted(self):
        water = [(c, r) for c in range(10) for r in range(0, 9)]
        far = plant("O", 4, 0, {"wind": 400}, offshore=True)
        prof = dataclasses.replace(profile.get(), offshore_reach_km=20.0)  # 2 Ringe
        items, dropped = run([far], water=water, prof=prof)
        self.assertEqual(items, [])
        self.assertEqual(dropped["offshore"], 1)
        items, dropped = run([far], water=water)  # 10 Ringe reichen
        self.assertEqual((len(items), dropped["offshore"]), (1, 0))

    def test_plant_on_land_in_the_sea_cell_with_no_land_in_ring_one_is_dropped(self):
        water = [(c, r) for c in range(10) for r in range(0, 9)]
        items, dropped = run([plant("A", 4, 0, {"wind": 400})], water=water)
        self.assertEqual((items, dropped["land"]), ([], 1))

    def test_settle_puts_points_off_their_cell_on_its_centre(self):
        water = [(c, r) for c in range(10) for r in range(0, 4)]
        items, _ = run([plant("O", 4, 1, {"wind": 400}, offshore=True)], water=water)
        moved = resources._settle(items, GRID)
        self.assertEqual(moved, 1)
        self.assertEqual(GRID.cell_at(items[0]["x"], items[0]["y"]), items[0]["cell"])


class LocateSummaryTest(unittest.TestCase):
    def test_locate_state_and_city(self):
        w = world()
        w["owner"][5] = 1
        w["state_abbr"] = ["NI", "TH"]
        items = [{"cell": 4}, {"cell": 5}]
        resources.locate(items, w, [{"id": "DE001MC", "counties": ["DE111"]}])
        self.assertEqual([(i["state"], i["cbsa"]) for i in items], [("NI", "DE001MC"), ("TH", "DE001MC")])
        w["county"][4] = -1
        resources.locate(items, w, [{"id": "DE001MC", "counties": ["DE111"]}])
        self.assertIsNone(items[0]["cbsa"])

    def test_summary(self):
        types = [{"id": "wind", "unit": "MW"}, {"id": "coal_plant", "unit": "MW"}, {"id": "solar", "unit": "MW"}]
        items = [{"type": "wind", "value": 500, "state": "NI"}, {"type": "wind", "value": 700.4, "state": "NI"},
                 {"type": "wind", "value": 600, "state": "SH"}, {"type": "coal_plant", "value": 900, "state": "NI"}]
        s = resources.summarize(items, types)
        self.assertEqual(s["national"]["wind"], {"count": 3, "value": 1800, "unit": "MW"})
        self.assertEqual(s["national"]["solar"], {"count": 0, "value": 0, "unit": "MW"})
        self.assertEqual(list(s["states"]), ["NI", "SH"])
        self.assertEqual(s["states"]["NI"]["wind"]["value"], 1200)
        self.assertNotIn("solar", s["states"]["NI"])
        self.assertTrue(s["note"])


class TypeDocsTest(unittest.TestCase):
    def setUp(self):
        self.plants, _ = resources.load_plants(SOURCES)
        self.types = {t["id"]: t for t in resources.build_types(profile.get(), resources.thresholds(), SOURCES, self.plants)}

    def test_all_types_with_source_and_vintage_even_without_sites(self):
        self.assertEqual(list(self.types), [t["id"] for t in resources.TYPES])
        for t in self.types.values():
            self.assertIn(t["source"], ("mastr", "opsd"))
            self.assertRegex(t["vintage"], r"Stand \d{4}-\d{2}-\d{2}")
            self.assertNotIn("fuel", t)
        self.assertEqual(self.types["wind"]["vintage"], "MaStR, Stand 2026-11-26")
        self.assertEqual(self.types["coal_plant"]["vintage"], "OPSD, Stand 2020-10-01")

    def test_coverage_names_mapped_and_in_operation_separately(self):
        wind = self.types["wind"]
        self.assertEqual(wind["in_operation"], {"mw": 1000.0, "units": 100, "source": "mastr", "vintage": "MaStR, Stand 2026-11-26"})
        self.assertEqual(wind["mapped"]["mw"], 990.5)
        self.assertEqual(wind["mapped"]["plants"], 40)
        self.assertIsNone(self.types["solar"]["mapped"])  # in den Test-Statistiken nicht geführt
        self.assertIsNone(self.types["hydro"]["in_operation"])
        self.assertIn("990 MW von 1.000 MW", wind["description"])

    def test_conventional_types_carry_the_2020_caveat_and_todays_federal_value(self):
        coal = self.types["coal_plant"]
        self.assertEqual(coal["in_operation"]["mw"], 2900.0)  # Stein + Braun laut MaStR
        self.assertEqual(coal["mapped"]["mw"], 800.0)
        self.assertIn("Stand 2020-10-01", coal["description"])
        self.assertIn("2.900 MW Kohle in Betrieb", coal["description"])
        self.assertIn("Steinkohle 1.500", coal["description"])
        self.assertIn("seither stillgelegt", coal["description"])
        for tid in ("gas_plant", "oil_plant"):
            self.assertIn("seither stillgelegt", self.types[tid]["description"])
        self.assertIn("3.600 MW in Betrieb", self.types["gas_plant"]["description"])
        self.assertIn("700 MW in Betrieb", self.types["oil_plant"]["description"])

    def test_descriptions_state_thresholds_and_never_call_the_mapped_sum_the_stock(self):
        self.assertIn("ab 500 MW", self.types["coal_plant"]["description"])
        self.assertIn("mindestens 51 MW", self.types["wind"]["description"])
        self.assertIn("10 Hexfelder", self.types["wind"]["description"])
        for t in self.types.values():
            self.assertNotIn("Gesamtbestand", t["description"])
            self.assertNotRegex(t["description"], r"\b(?:the|plant|and)\b")  # keine englischen Reste


def synthetic_interim(name):
    return {"_world": world(), "mastr": SOURCES["mastr"], "opsd": SOURCES["opsd"]}[name]


class BuildTest(unittest.TestCase):
    def test_build_writes_resources_json_from_synthetic_data(self):
        """Liest nichts Echtes: WEB_DATA wird dort gepatcht, wo resources.py den Namen bindet (cities.json)."""
        wrote = {}
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "cities.json").write_text(json.dumps([{"id": "DE001MC", "counties": ["DE111"]}]))
            with mock.patch.object(resources, "WEB_DATA", Path(tmp)), \
                    mock.patch.object(resources, "load_interim", side_effect=synthetic_interim), \
                    mock.patch.object(resources, "write_web", side_effect=lambda n, d: wrote.update({n: d})), \
                    mock.patch("builtins.print"):
                resources.build()
        doc = wrote["resources.json"]
        self.assertEqual(len(doc["types"]), 10)
        self.assertIn("MaStR, Stand 2026-11-26", doc["vintage"])
        self.assertIn("OPSD, Stand 2020-10-01", doc["vintage"])
        self.assertEqual(sorted(i["type"] for i in doc["items"]), ["coal_plant", "wind"])
        self.assertEqual({(i["state"], i["cbsa"]) for i in doc["items"]}, {("NI", "DE001MC")})
        self.assertEqual(doc["summary"]["national"]["coal_plant"]["value"], 800)
        self.assertEqual(doc["summary"]["national"]["solar"]["count"], 0)
        json.dumps(doc, allow_nan=False)  # serialisierbar


class CheckTest(unittest.TestCase):
    def check(self, doc):
        with tempfile.TemporaryDirectory() as tmp:
            if doc is not None:
                (Path(tmp) / "resources.json").write_text(json.dumps(doc))
            return resources.check(Path(tmp))

    def doc(self, vintage="MaStR, Stand 2026-11-26; OPSD, Stand 2020-10-01 (Kohle, Gas, Öl)", **types):
        return {"vintage": vintage,
                "types": [{"id": "wind", "source": "mastr", "vintage": "MaStR, Stand 2026-11-26",
                           "in_operation": {"mw": 1000}, "mapped": {"mw": 900}},
                          {"id": "biomass", "source": "mastr", "vintage": "MaStR, Stand 2026-11-26"}],
                "items": [{"type": "wind", "source": "mastr", "name": "A"}]}

    def test_missing_file_is_a_note(self):
        self.assertEqual(self.check(None), [("NOTE", "resources.json fehlt")])

    def test_vintage_with_a_date_passes(self):
        rows = self.check(self.doc())
        self.assertIn(("PASS", "Datenstand im vintage: MaStR, Stand 2026-11-26; OPSD, Stand 2020-10-01 (Kohle, Gas, Öl)"), rows)
        self.assertFalse([r for r in rows if r[0] == "FAIL"])

    def test_vintage_without_a_date_or_stand_fails(self):
        self.assertEqual([r[0] for r in self.check(self.doc(vintage="aktuell")) if r[0] == "FAIL"], ["FAIL"])
        self.assertEqual([r[0] for r in self.check(self.doc(vintage=5)) if r[0] == "FAIL"], ["FAIL"])
        self.assertFalse([r for r in self.check(self.doc(vintage="Stand 2026")) if r[0] == "FAIL"])

    def test_file_without_vintage_key_is_only_a_note(self):
        """Fassungen anderer Herkunft (etwa die Prüffixtur von pipeline.check) haben kein vintage: kein FAIL."""
        d = self.doc()
        del d["vintage"]
        rows = self.check(d)
        self.assertIn(("NOTE", "resources.json hat kein vintage"), rows)
        self.assertFalse([r for r in rows if r[0] in ("FAIL", "WARN")])

    def test_type_without_sites_is_a_note_and_coverage_is_reported(self):
        rows = self.check(self.doc())
        self.assertIn(("NOTE", "biomass: 0 Standorte"), rows)
        self.assertTrue(any(r[0] == "NOTE" and "wind: kartiert 900 von 1.000 MW" in r[1] for r in rows))

    def test_item_without_source_is_not_judged(self):
        d = self.doc()
        del d["items"][0]["source"]
        self.assertFalse([r for r in self.check(d) if r[0] == "FAIL"])

    def test_item_with_the_wrong_source_fails(self):
        d = self.doc()
        d["items"][0]["source"] = "opsd"
        self.assertTrue(any(r[0] == "FAIL" and "source" in r[1] for r in self.check(d)))

    def test_type_with_an_undated_vintage_fails(self):
        d = self.doc()
        d["types"][0]["vintage"] = "aktuell"
        self.assertTrue(any(r[0] == "FAIL" and "wind" in r[1] for r in self.check(d)))


if __name__ == "__main__":
    unittest.main()
