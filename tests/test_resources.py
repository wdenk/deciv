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


def gisco_states():
    """Ein Land (DE9, NI), dessen Umriss die linke Hälfte des Gitters deckt (Spalten 0–4); rechts liegt kein Umriss,
    dort gilt das Land der Landzelle (Rückfall wie bei den Symbolen)."""
    x1 = GRID.center(4, 0)[0] + 6.0
    ring = [PROJ.inverse(x, y) for x, y in ((-20.0, -20.0), (x1, -20.0), (x1, 200.0), (-20.0, 200.0), (-20.0, -20.0))]
    return {"states": [{"fips": "DE9", "abbr": "NI", "name": "Niedersachsen", "rings": [[list(p) for p in ring]]}],
            "counties": []}


def plant(id, col, row, fuels, source="mastr", name=None, operator=None, offshore=False, dx=0.0):
    lon, lat = lonlat(col, row, dx)
    return {"id": id, "name": name or id, "operator": operator, "lon": lon, "lat": lat, "offshore": offshore,
            "fuels": {k: {"mw": float(mw), "units": 1, "years": [2010, 2012]} for k, mw in fuels.items()},
            "source": source}


# Die Fixtures prüfen den Mechanismus mit Bündelschwelle 51 MW für Wind und Solar (Basis 500 bei R = 8 km), unabhängig
# vom kalibrierten Profilwert (P10d: 1000 → 102 MW); test_thresholds_from_profile prüft den Profilwert selbst.
PROF51 = dataclasses.replace(profile.DE, cluster_min_base_mw={**profile.DE.cluster_min_base_mw, "wind": 500, "solar": 500})


def run(plants, water=(), prof=None):
    prof = prof or PROF51
    place = resources.Placer(world(water))
    return resources.power_plants(place, plants, resources.thresholds(prof))


class TypesTest(unittest.TestCase):
    def test_types_ids_and_internal_fields(self):
        self.assertEqual([t["id"] for t in resources.TYPES],
                         ["hydro", "coal_plant", "gas_plant", "oil_plant", "pumped_storage", "geothermal", "wind",
                          "wind_offshore", "solar", "battery", "biomass"])
        self.assertNotIn("nuclear", resources.BY_ID)  # keine Kernkraft: 0 Einheiten in Betrieb

    def test_thresholds_from_profile(self):
        t = resources.thresholds(profile.get())
        self.assertEqual({k: t[k] for k in ("hydro", "coal_plant", "gas_plant", "pumped_storage")},
                         {"hydro": 100, "coal_plant": 500, "gas_plant": 500, "pumped_storage": 300})
        self.assertEqual({k: t[k] for k in ("wind", "solar", "battery", "geothermal")},
                         {"wind": 82, "solar": 92, "battery": 41, "geothermal": 10})
        self.assertEqual(t["wind_offshore"], 102)

    def test_oil_and_biomass_have_their_own_profile_keys(self):
        # P10d: eigene Profilschlüssel statt FALLBACK_KEY (Öl wie Gas, Biomasse wie bisher 500 MW Basis)
        self.assertFalse(hasattr(resources, "FALLBACK_KEY"))
        self.assertEqual(profile.DE.plant_min_mw["oil"], 500)
        self.assertEqual(profile.DE.cluster_min_base_mw["biomass"], 500)
        t = resources.thresholds(profile.get())
        self.assertEqual((t["oil_plant"], t["biomass"]), (500, 51))
        own = dataclasses.replace(profile.get(), plant_min_mw={**profile.get().plant_min_mw, "oil": 300},
                                  cluster_min_base_mw={**profile.get().cluster_min_base_mw, "biomass": 1000})
        t = resources.thresholds(own)
        self.assertEqual((t["oil_plant"], t["biomass"]), (300, 102))  # 1000 × (8/25)²

    def test_missing_profile_key_stops_with_its_name(self):
        own = dataclasses.replace(profile.get(), plant_min_mw={k: v for k, v in profile.get().plant_min_mw.items()
                                                               if k != "oil"})
        with self.assertRaisesRegex(ValueError, "plant_min_mw.*oil"):
            resources.thresholds(own)

    def test_thresholds_follow_the_radius(self):
        big = dataclasses.replace(profile.get(), radius_km=25.0)
        self.assertEqual(resources.thresholds(big)["wind"], 800)

    def test_wind_at_sea_has_its_own_key(self):
        # Korrekturrunde 1: die Schwelle für Wind an Land zieht die Parks auf See nicht mit
        self.assertEqual(resources.BY_ID["wind_offshore"]["key"] if "key" in resources.BY_ID["wind_offshore"] else
                         [t for t in resources.TYPES if t["id"] == "wind_offshore"][0]["key"], "wind_offshore")
        high = dataclasses.replace(profile.get(), cluster_min_base_mw={**profile.get().cluster_min_base_mw, "wind": 5000})
        self.assertEqual(resources.thresholds(high)["wind_offshore"], resources.thresholds()["wind_offshore"])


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
                         "Kraftwerk Mitte u. a.")

    def test_group_name_adds_the_operator_to_an_all_purpose_name(self):
        lead = ({"name": "Süd", "operator": "SWM Services GmbH"}, {"mw": 128}, 0, 0)
        self.assertEqual(resources.group_name([lead, ({"name": "Anderes Werk", "operator": None}, {"mw": 98}, 0, 0)]),
                         "Süd, SWM Services u. a.")
        self.assertEqual(resources.group_name([({"name": "Süd", "operator": None}, {"mw": 1}, 0, 0)]), "Süd")

    def test_german_number_output(self):
        self.assertEqual(resources._de(29809.4), "29.809")
        self.assertEqual(resources._de(1234.5, 1), "1.234,5")
        self.assertEqual(resources._de(0), "0")


SOURCES = {
    "mastr": {"stand": "2026-11-26", "mw_basis": "netto", "source": "mastr",
              "stats": {"in_operation": {"wind": {"units": 110, "mw": 1300.0}, "wind_onshore": {"units": 100, "mw": 1000.0},
                                         "wind_offshore": {"units": 10, "mw": 300.0}, "solar": {"units": 900, "mw": 5000.0},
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

    def test_offshore_park_stands_on_its_own_water_cell_as_its_own_type(self):
        water = [(c, r) for c in range(10) for r in range(0, 4)]  # Nordsee oben
        items, dropped = run([plant("O", 4, 1, {"wind": 400}, offshore=True), plant("L", 4, 6, {"wind": 80})], water=water)
        sea = next(i for i in items if i["type"] == "wind_offshore")
        self.assertEqual((sea["cell"], sea["value"]), (GRID.index(4, 1), 400))  # nicht an Land verschoben
        self.assertEqual(world(water)["owner"][sea["cell"]], -1)
        self.assertIn("auf See", sea["detail"])
        self.assertEqual([i["type"] for i in items if i["type"] != "wind_offshore"], ["wind"])  # Land bleibt "wind"
        self.assertEqual(dropped["offshore"], 0)

    def test_offshore_park_not_on_a_water_cell_is_dropped_and_counted(self):
        water = [(c, r) for c in range(10) for r in range(0, 4)]
        items, dropped = run([plant("A", 4, 6, {"wind": 400}, offshore=True)], water=water)  # Zelle ist Land
        self.assertEqual((items, dropped["offshore"]), ([], 1))
        outside = dict(plant("B", 4, 1, {"wind": 400}, offshore=True), lon=-20.0, lat=40.0)  # außerhalb des Gitters
        items, dropped = run([outside], water=water)
        self.assertEqual((items, dropped["offshore"]), ([], 1))

    def test_offshore_plant_shows_only_its_wind_not_other_fuels(self):
        water = [(c, r) for c in range(10) for r in range(0, 4)]
        items, _ = run([plant("O", 4, 1, {"wind": 400, "battery": 100}, offshore=True)], water=water)
        self.assertEqual([i["type"] for i in items], ["wind_offshore"])

    def test_locate_gives_offshore_neither_state_nor_city(self):
        water = [(c, r) for c in range(10) for r in range(0, 4)]
        items, _ = run([plant("O", 4, 1, {"wind": 400}, offshore=True)], water=water)
        resources.locate(items, world(water), [{"id": "DE001MC", "counties": ["DE111"]}])
        w = world(water)
        w["county"][items[0]["cell"]] = -1
        resources.locate(items, w, [{"id": "DE001MC", "counties": ["DE111"]}])
        self.assertEqual((items[0]["state"], items[0]["cbsa"]), (None, None))

    def test_detail_names_the_largest_plants_of_a_bundle(self):
        plants = [plant(f"P{i}", 4, 4, {"wind": 10 + i}, name=f"Windpark Nord {i}") for i in range(8)]
        items, _ = run(plants)
        (it,) = items
        self.assertEqual(it["name"], "Nord 7 u. a.")  # größte Anlage; "Nord" allein ist als Projektname zu allgemein
        self.assertIn("8 Anlagen: Nord 7 17 MW, Nord 6 16 MW, Nord 5 15 MW, Nord 4 14 MW, Nord 3 13 MW und 3 weitere (33 MW)",
                      it["detail"])

    def test_detail_merges_the_machines_of_one_plant(self):
        items, _ = run([plant("A", 4, 4, {"pumped_storage": 227.5}, name="KW Wehr MS B9"),
                        plant("B", 4, 4, {"pumped_storage": 227.5}, name="KW Wehr MS B10"),
                        plant("C", 4, 4, {"pumped_storage": 100}, name="Anderes Werk")])
        self.assertTrue(items[0]["detail"].startswith("3 Anlagen: KW Wehr 455 MW, Anderes Werk 100 MW"))
        self.assertEqual(items[0]["name"], "KW Wehr u. a.")

    def test_plant_on_land_in_the_sea_cell_with_no_land_in_ring_one_is_dropped(self):
        water = [(c, r) for c in range(10) for r in range(0, 9)]
        items, dropped = run([plant("A", 4, 0, {"wind": 400})], water=water)
        self.assertEqual((items, dropped["land"]), ([], 1))

    def test_settle_puts_points_off_their_cell_on_its_centre(self):
        cx, cy = GRID.center(4, 4)
        items = [{"cell": GRID.index(4, 4), "x": cx + 0.04, "y": cy}, {"cell": GRID.index(4, 4), "x": cx + 50, "y": cy}]
        self.assertEqual(resources._settle(items, GRID), 1)
        self.assertEqual((items[0]["x"], items[1]["x"]), (round(cx + 0.04, 1), round(cx, 1)))
        self.assertEqual(GRID.cell_at(items[1]["x"], items[1]["y"]), GRID.index(4, 4))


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
    WATER = [(c, r) for c in range(10) for r in range(0, 2)]

    def setUp(self):
        self.plants, _ = resources.load_plants(SOURCES)
        self.plants += [plant("OW", 4, 0, {"wind": 300}, offshore=True),  # Park auf See, Wasserhex
                        plant("W2", 6, 6, {"wind": 30})]  # unter der Bündelschwelle (51 MW)
        self.items, _ = run(self.plants, water=self.WATER)
        resources.plant_states(self.plants, resources.Placer(world(self.WATER)), world(self.WATER), gisco_states())
        resources.locate(self.items, world(self.WATER), [{"id": "DE001MC", "counties": ["DE111"]}])
        self.types = {t["id"]: t for t in resources.build_types(PROF51, resources.thresholds(PROF51), SOURCES,
                                                                self.plants, self.items)}

    def test_mapped_by_state_sums_to_mapped(self):
        # Korrekturrunde 1 (P10d): je Typ die Anlagen mit Koordinate nach Land (NUTS 1), auf See unter no_state
        for t in self.types.values():
            m = t["mapped"]
            if not m:
                continue
            parts = list(m["by_state"].values()) + ([m["no_state"]] if m["no_state"] else [])
            self.assertEqual(sum(x["plants"] for x in parts), m["plants"], t["id"])
            self.assertAlmostEqual(sum(x["mw"] for x in parts), m["mw"], delta=0.05 * len(parts) + 1e-9)
        wind, sea = self.types["wind"]["mapped"], self.types["wind_offshore"]["mapped"]
        self.assertEqual(wind["by_state"], {"DE9": {"plants": 2, "mw": 90.0}})
        self.assertIsNone(wind["no_state"])
        self.assertEqual(sea["by_state"], {})
        self.assertEqual(sea["no_state"], {"plants": 1, "mw": 300.0})

    def test_plant_state_from_the_outline_else_the_land_cell(self):
        inside, outside, sea = plant("A", 2, 5, {"wind": 5}), plant("B", 8, 5, {"wind": 5}), \
            plant("S", 2, 0, {"wind": 5}, offshore=True)
        w = world(self.WATER)
        resources.plant_states([inside, outside, sea], resources.Placer(w), w, gisco_states())
        self.assertEqual((inside["state"], outside["state"], sea["state"]), ("DE9", "DE9", None))
        w["owner"] = [-1] * GRID.size  # außerhalb des Umrisses und ohne Landzelle: kein Land
        resources.plant_states([outside], resources.Placer(w), w, gisco_states())
        self.assertIsNone(outside["state"])

    def test_all_types_with_source_and_vintage_even_without_sites(self):
        self.assertEqual(list(self.types), [t["id"] for t in resources.TYPES])
        for t in self.types.values():
            self.assertIn(t["source"], ("mastr", "opsd"))
            self.assertRegex(t["vintage"], r"Stand \d{4}-\d{2}-\d{2}")
            self.assertNotIn("fuel", t)
            self.assertNotIn("offshore", t)
        self.assertEqual(self.types["wind"]["vintage"], "MaStR, Stand 2026-11-26")
        self.assertEqual(self.types["coal_plant"]["vintage"], "OPSD, Stand 2020-10-01")

    def test_three_stages_are_separate_and_named(self):
        wind, sea = self.types["wind"], self.types["wind_offshore"]
        self.assertEqual((wind["in_operation"]["mw"], wind["in_operation"]["units"]), (1000.0, 100))
        self.assertEqual((wind["mapped"]["mw"], wind["mapped"]["plants"]), (90.0, 2))  # W1 60 + W2 30 (ohne See)
        self.assertEqual((wind["shown"]["mw"], wind["shown"]["sites"]), (60, 1))  # W2 liegt unter der Schwelle
        self.assertEqual((sea["mapped"]["mw"], sea["mapped"]["plants"]), (300.0, 1))
        self.assertEqual((sea["shown"]["mw"], sea["shown"]["sites"]), (300, 1))
        self.assertEqual((sea["in_operation"]["mw"], sea["in_operation"]["units"]), (300.0, 10))  # getrennt, nicht 1.300
        self.assertNotIn("scope", wind["in_operation"])
        for stage in (wind["in_operation"], wind["mapped"], wind["shown"]):
            self.assertTrue(stage["label"])
        self.assertIsNone(self.types["hydro"]["mapped"])
        self.assertIsNone(self.types["hydro"]["in_operation"])
        self.assertEqual(self.types["hydro"]["shown"]["sites"], 0)

    def test_shown_never_exceeds_mapped_and_mapped_never_the_federal_total(self):
        for t in self.types.values():
            if t["mapped"]:
                self.assertLessEqual(t["shown"]["mw"], t["mapped"]["mw"], t["id"])
            if t["mapped"] and t["in_operation"] and t["mapped"]["source"] == t["in_operation"]["source"]:
                self.assertLessEqual(t["mapped"]["mw"], t["in_operation"]["mw"], t["id"])
        # OPSD (2020) und MaStR (heute) sind verschiedene Stände: bei Kohle darf `mapped` über `in_operation` liegen
        self.assertNotEqual(self.types["coal_plant"]["mapped"]["source"], self.types["coal_plant"]["in_operation"]["source"])

    def test_in_operation_over_all_types_of_one_source_does_not_count_twice(self):
        stats = SOURCES["mastr"]["stats"]["in_operation"]
        federal = sum(v["mw"] for k, v in stats.items() if k != "wind")  # `wind` ist die Summe von Land und See
        total = sum(t["in_operation"]["mw"] for t in self.types.values() if t["in_operation"])
        self.assertEqual(total, federal)
        self.assertEqual(self.types["wind"]["in_operation"]["mw"] + self.types["wind_offshore"]["in_operation"]["mw"],
                         stats["wind"]["mw"])

    def test_shown_equals_the_national_summary(self):
        summary = resources.summarize(self.items, list(self.types.values()))["national"]
        for tid, t in self.types.items():
            self.assertEqual((t["shown"]["sites"], t["shown"]["mw"]), (summary[tid]["count"], summary[tid]["value"]), tid)

    def test_description_names_the_shown_power_and_says_the_rest_is_below_the_threshold(self):
        d = self.types["wind"]["description"]
        self.assertIn("Bundesweit sind 1.000 MW in Betrieb", d)
        self.assertIn("Bundesweit sind 300 MW in Betrieb", self.types["wind_offshore"]["description"])
        self.assertIn("davon haben 90 MW eine veröffentlichte Koordinate", d)
        self.assertIn("Als Symbol gezeigt werden 60 MW in 1 Standort", d)
        self.assertIn("liegt unter der Schwelle von 51 MW", d)
        self.assertIn("Wasserhex", self.types["wind_offshore"]["description"])
        self.assertIn("Als Symbol gezeigt wird nichts", self.types["solar"]["description"])

    def test_conventional_types_carry_the_2020_caveat_and_todays_federal_value(self):
        coal = self.types["coal_plant"]
        self.assertEqual(coal["in_operation"]["mw"], 2900.0)  # Stein + Braun laut MaStR
        self.assertEqual(coal["mapped"]["mw"], 800.0)
        self.assertIn("In den Quelldaten (OPSD, Stand 2020-10-01): 800 MW", coal["description"])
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
        for t in self.types.values():
            self.assertNotIn("Gesamtbestand", t["description"])
            self.assertNotRegex(t["description"], r"\b(?:the|plant|and)\b")  # keine englischen Reste


def synthetic_interim(name):
    return {"_world": world(), "mastr": SOURCES["mastr"], "opsd": SOURCES["opsd"], "gisco_nuts": gisco_states()}[name]


class BuildTest(unittest.TestCase):
    def test_build_writes_resources_json_from_synthetic_data(self):
        """Liest nichts Echtes: WEB_DATA wird dort gepatcht, wo resources.py den Namen bindet (cities.json)."""
        wrote = {}
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "cities.json").write_text(json.dumps([{"id": "DE001MC", "counties": ["DE111"]}]))
            with mock.patch.object(resources, "WEB_DATA", Path(tmp)), \
                    mock.patch.dict(profile.PROFILES, {"de": PROF51}), \
                    mock.patch.object(resources, "load_interim", side_effect=synthetic_interim), \
                    mock.patch.object(resources, "write_web", side_effect=lambda n, d: wrote.update({n: d})), \
                    mock.patch("builtins.print"):
                resources.build()
        doc = wrote["resources.json"]
        self.assertEqual(len(doc["types"]), 11)
        self.assertIn("MaStR, Stand 2026-11-26", doc["vintage"])
        self.assertIn("OPSD, Stand 2020-10-01", doc["vintage"])
        self.assertEqual(sorted(i["type"] for i in doc["items"]), ["coal_plant", "wind"])
        self.assertEqual({(i["state"], i["cbsa"]) for i in doc["items"]}, {("NI", "DE001MC")})
        self.assertEqual(doc["summary"]["national"]["coal_plant"]["value"], 800)
        self.assertEqual(doc["summary"]["national"]["solar"]["count"], 0)
        by = {t["id"]: t for t in doc["types"]}
        self.assertEqual(by["wind"]["mapped"]["by_state"], {"DE9": {"plants": 1, "mw": 60.0}})
        self.assertEqual(by["coal_plant"]["mapped"]["by_state"], {"DE9": {"plants": 1, "mw": 800.0}})
        json.dumps(doc, allow_nan=False)  # serialisierbar


class CheckTest(unittest.TestCase):
    def check(self, doc, owner=None):
        with tempfile.TemporaryDirectory() as tmp:
            if doc is not None:
                (Path(tmp) / "resources.json").write_text(json.dumps(doc))
            if owner is not None:
                (Path(tmp) / "world.json").write_text(json.dumps({"owner": owner}))
            return resources.check(Path(tmp))

    def doc(self, vintage="MaStR, Stand 2026-11-26; OPSD, Stand 2020-10-01 (Kohle, Gas, Öl)"):
        v = "MaStR, Stand 2026-11-26"
        return {"vintage": vintage,
                "types": [{"id": "wind", "source": "mastr", "vintage": v, "in_operation": {"mw": 1000, "source": "mastr"},
                           "mapped": {"mw": 900, "plants": 5, "source": "mastr",
                                      "by_state": {"DE9": {"plants": 4, "mw": 850.0}}, "no_state": {"plants": 1, "mw": 50.0}},
                           "shown": {"mw": 600, "sites": 3}},
                          {"id": "wind_offshore", "source": "mastr", "vintage": v},
                          {"id": "biomass", "source": "mastr", "vintage": v}],
                "items": [{"type": "wind", "source": "mastr", "name": "A", "cell": 1, "state": "NI", "cbsa": "DE001MC"},
                          {"type": "wind_offshore", "source": "mastr", "name": "S", "cell": 0, "state": None, "cbsa": None}]}

    def fails(self, rows):
        return [r[1] for r in rows if r[0] == "FAIL"]

    def test_missing_file_is_a_note(self):
        self.assertEqual(self.check(None), [("NOTE", "resources.json fehlt")])

    def test_vintage_with_a_date_passes(self):
        rows = self.check(self.doc())
        self.assertIn(("PASS", "Datenstand im vintage: MaStR, Stand 2026-11-26; OPSD, Stand 2020-10-01 (Kohle, Gas, Öl)"), rows)
        self.assertEqual(self.fails(rows), [])

    def test_vintage_without_a_date_or_stand_fails(self):
        self.assertEqual(len(self.fails(self.check(self.doc(vintage="aktuell")))), 1)
        self.assertEqual(len(self.fails(self.check(self.doc(vintage=5)))), 1)
        self.assertEqual(self.fails(self.check(self.doc(vintage="Stand 2026"))), [])

    def test_file_without_vintage_key_fails(self):
        d = self.doc()
        del d["vintage"]
        self.assertTrue(any("vintage" in m for m in self.fails(self.check(d))))

    def test_type_without_sites_is_a_note_and_the_three_stages_are_reported(self):
        rows = self.check(self.doc())
        self.assertIn(("NOTE", "biomass: 0 Standorte"), rows)
        self.assertTrue(any(r[0] == "NOTE" and "wind: in Betrieb 1.000 MW, mit Koordinate 900 MW, als Symbol gezeigt "
                            "600 MW (3 Standorte); der Rest liegt unter der Bündelschwelle" in r[1] for r in rows))
        self.assertFalse(any("85 %" in r[1] or "%" in r[1] for r in rows))

    def test_shown_above_mapped_or_mapped_above_the_same_sources_total_fails(self):
        d = self.doc()
        d["types"][0]["shown"] = {"mw": 950, "sites": 3}
        self.assertTrue(any("gezeigt" in m for m in self.fails(self.check(d))))
        d = self.doc()
        d["types"][0]["mapped"]["mw"] = 1200
        self.assertTrue(any("mit Koordinate" in m for m in self.fails(self.check(d))))
        d["types"][0]["mapped"]["source"] = "opsd"  # anderer Datenstand (Kohle: OPSD 2020 gegen MaStR heute): erlaubt
        self.assertFalse(any("mit Koordinate" in m for m in self.fails(self.check(d))))

    def test_type_without_source_or_vintage_fails(self):
        d = self.doc()
        del d["types"][2]["source"]
        self.assertTrue(any("biomass" in m for m in self.fails(self.check(d))))
        d = self.doc()
        d["types"][0]["vintage"] = "aktuell"
        self.assertTrue(any("wind" in m for m in self.fails(self.check(d))))

    def test_item_without_source_or_with_the_wrong_one_fails(self):
        d = self.doc()
        del d["items"][0]["source"]
        self.assertTrue(any("source" in m for m in self.fails(self.check(d))))
        d = self.doc()
        d["items"][0]["source"] = "opsd"
        self.assertTrue(any("source" in m for m in self.fails(self.check(d))))

    def test_offshore_on_water_and_all_others_on_land(self):
        rows = self.check(self.doc(), owner=[-1, 0])
        self.assertIn(("PASS", "Offshore-Symbole auf Wasser, alle anderen auf Land"), rows)
        self.assertEqual(self.fails(rows), [])

    def test_offshore_on_land_or_other_type_on_water_fails(self):
        self.assertTrue(any("Offshore" in m for m in self.fails(self.check(self.doc(), owner=[0, 0]))))
        self.assertTrue(any("wind auf Zelle 1" in m for m in self.fails(self.check(self.doc(), owner=[-1, -1]))))
        d = self.doc()
        d["items"][1]["state"] = "NI"  # Offshore hat kein Land
        self.assertTrue(any("Offshore" in m for m in self.fails(self.check(d, owner=[-1, 0]))))

    def test_mapped_by_state_must_add_up(self):
        rows = self.check(self.doc())
        self.assertIn(("PASS", "mapped je Land: Summe über die Länder und ohne Land = mapped bei 1 Typen"), rows)
        d = self.doc()
        d["types"][0]["mapped"]["by_state"]["DE9"]["mw"] = 800.0
        self.assertTrue(any("wind" in m and "Summe" in m for m in self.fails(self.check(d))))
        d = self.doc()
        d["types"][0]["mapped"]["no_state"] = None
        self.assertTrue(any("wind" in m and "Summe" in m for m in self.fails(self.check(d))))
        d = self.doc()
        del d["types"][0]["mapped"]["by_state"]
        self.assertTrue(any("by_state" in m for m in self.fails(self.check(d))))

    def test_a_land_with_much_mapped_power_but_no_symbol_warns(self):
        # Korrekturrunde 1: ein Land mit >= cluster_state_min_mw MW mit Koordinate eines Typs zeigt mindestens ein Symbol
        def run_with(by_state, items):
            d = self.doc()
            d["types"][0]["mapped"].update(mw=sum(v["mw"] for v in by_state.values()) + 50.0,
                                           plants=sum(v["plants"] for v in by_state.values()) + 1, by_state=by_state)
            d["items"] = items
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "resources.json").write_text(json.dumps(d))
                (Path(tmp) / "world.json").write_text(json.dumps({"owner": [0, 0], "states": [
                    {"fips": "DE1", "abbr": "BW", "name": "BW"}, {"fips": "DE9", "abbr": "NI", "name": "NI"}]}))
                return resources.check(Path(tmp))
        big = {"DE1": {"plants": 40, "mw": 2300.0}, "DE9": {"plants": 90, "mw": 14000.0}}
        ni = {"type": "wind", "source": "mastr", "name": "A", "cell": 1, "state": "NI", "cbsa": None}
        rows = run_with(big, [ni])
        warns = [m for lv, m in rows if lv == "WARN"]
        self.assertEqual(len(warns), 1, rows)
        self.assertIn("wind", warns[0])
        self.assertIn("BW (2.300 MW)", warns[0])
        rows = run_with(big, [ni, {**ni, "state": "BW", "name": "B"}])
        self.assertFalse([m for lv, m in rows if lv == "WARN"], rows)
        self.assertTrue(any(lv == "PASS" and "wind: jedes Land ab 1.000 MW" in m for lv, m in rows), rows)

    def test_state_energy_must_equal_mapped_by_state(self):
        def run_with(energy):
            d = self.doc()
            d["types"][0]["unit"] = "MW"
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "resources.json").write_text(json.dumps(d))
                (Path(tmp) / "states.json").write_text(json.dumps([{"fips": "DE9", "abbr": "NI", "energy": energy}]))
                return resources.check(Path(tmp))
        ok = run_with({"by_type": {"wind": 850}, "plants": {"wind": 4}})
        self.assertIn(("PASS", "states.json energy = mapped.by_state für 1 Länder"), ok)
        bad = run_with({"by_type": {"wind": 600}, "plants": {"wind": 3}})  # die Symbole statt der Anlagen
        self.assertTrue(any("mapped.by_state" in m for m in self.fails(bad)))

    def test_missing_world_is_a_note(self):
        self.assertIn(("NOTE", "world.json fehlt, Lage der Symbole (Wasser/Land) nicht geprüft"), self.check(self.doc()))


if __name__ == "__main__":
    unittest.main()
