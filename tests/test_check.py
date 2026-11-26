"""pipeline.check on a tiny synthetic v3 dataset (a 3×2 grid, German NUTS codes)."""

import copy
import json
import math
import tempfile
import unittest
from pathlib import Path

from pipeline import check
from pipeline.core import profile
from pipeline.core.geo import MapProjection

YIELDS = {"food": 10, "production": 20, "gold": 3.5e9, "science": 5, "culture": None}
ECON = {"population": 1000, "employed": 500, "yields": YIELDS, "jobs": {"agriculture": 10, "manufacturing": None},
        "median_income": 60000, "median_rent": 1200, "home_value": 300000, "unemployment": 0.05, "rent_burden": 0.3,
        "gdp": 3.5e9, "gdp_year": 2023, "growth": 0.031, "growth_years": [2021, 2025],
        "employment_year": 2023, "sv_employed": 400, "sv_year": 2024, "sv_jobs": {"J": 20, "M": 30, "R": None},
        "derived": None}
HEX_AREA = 1.5 * math.sqrt(3) * 25.0**2
TEXT_COLUMNS = {"geoid", "name", "state", "cbsa", "cell"}  # counties.json columns with resolution null


def dataset():
    """Grid 3×2: cells 0, 1, 3, 4 are state 0 (counties 0/1), cell 2 is sea, cell 5 abroad."""
    owner = [0, 0, -1, 0, 0, -2]
    world = {
        "version": 3, "grid": {"radius": 25.0, "cols": 3, "rows": 2}, "width": 120.0, "height": 60.0, "margin": 0,
        "projection": MapProjection(0.0, 0.0, 0.0).to_dict(), "profile": profile.DE.web_dict(),
        "owner": owner, "county": [0, 0, -1, 1, 1, -1], "elev": [10, 20, -50, 30, 40, 100],
        "water": [0, 0, 1, 0, 0, 0], "relief": [0, 1, 0, 0, 2, 1], "cover": [1, 7, 0, 9, 5, 0],
        "pct": {k: [50 if k == "forest" and o >= 0 else 0 for o in owner] for k in check.PCT_KEYS},
        "tables": {
            "water": [{"id": i, "name": n} for i, n in enumerate(["Land", "Meer", "Küste", "See"])],
            "relief": [{"id": i, "name": n} for i, n in enumerate(["Flach", "Hügel", "Gebirge", "Gipfel"])],
            "cover": [{"id": 0, "key": "none", "name": "Keine"}]
            + [{"id": i, "key": k, "name": k, "color": "#123456", "worldcover": [10]}
               for i, k in enumerate(check.COVER_KEYS) if i],
        },
        "states": [{"fips": "DE1", "abbr": "BW", "name": "Baden-Württemberg"}, {"fips": "DE2", "abbr": "BY", "name": "Bayern"}],
        "counties": [{"geoid": "DE111", "name": "Stuttgart, Stadtkreis"}, {"geoid": "DE112", "name": "Böblingen"}],
        "rivers": [{"name": "Neckar", "rank": 1, "pts": [1.0, 1.0, 50.0, 30.0]}],
    }
    # Ranks: equal values keep population order; Small has the higher GDP per person (same GDP, fewer people).
    city_ranks = {"population": 1, "gdp": 1, "gdp_per_capita": 2, "growth": 1,
                  **{k: (None if v is None else 1) for k, v in YIELDS.items()}}
    cities = [
        {"id": "DE001MC", "name": "Big", "full": "Big, BW", "states": ["BW"], "metro": True, "capital": True,
         "x": 1.0, "y": 1.0, "cell": 0, "place_source": "geonames", "state_capital": True, **ECON, "counties": ["DE111"], "footprint": [0, 1],
         "pop_series": {"2020": 990, "2021": 995, "2025": 1020}, "ranks": city_ranks, "peers": ["DE112"]},
        {"id": "DE112", "name": "Small", "full": "Small, BW", "states": ["BW"], "metro": False, "capital": False,
         "x": 40.0, "y": 40.0, "cell": 4, "place_source": "geonames", "state_capital": False, **ECON, "population": 10, "counties": ["DE112"],
         "footprint": [3, 4],
         "pop_series": None, "ranks": {k: (None if v is None else (1 if k == "gdp_per_capita" else 2))
                                       for k, v in city_ranks.items()}, "peers": ["DE001MC"]},
    ]
    # Two states, so ranks have an order to check. Yields: BW > BY except culture (null in both).
    ranks = {k: (None if v is None else 1) for k, v in YIELDS.items()}
    small = {k: (None if v is None else v / 2) for k, v in YIELDS.items()}
    land = {k: (0.5 if k == "forest" else 0.0) for k in check.PCT_KEYS}
    energy = {"unit": "MW", "total": 100, "by_type": {"nuclear": 100}, "plants": {"nuclear": 1}, "note": "nur kartierte Standorte"}
    states = [{"fips": "DE1", "abbr": "BW", "name": "Baden-Württemberg", **ECON, "ranks": ranks,
               "label": {"x": 10, "y": 10, "angle": 0, "size": 12}, "land": land, "energy": energy},
              {"fips": "DE2", "abbr": "BY", "name": "Bayern", **ECON, "yields": small,
               "ranks": {k: (None if v is None else 2) for k, v in ranks.items()}, "land": None,
               "energy": {**energy, "total": 0, "by_type": {"nuclear": 0}, "plants": {"nuclear": 0}}}]
    nation = {"vintage": "Eurostat 2025", "year": 2025, "gdp_vintage": None, "nation": ECON,
              "industries": {"agriculture": "Land- und Forstwirtschaft"},
              "yields": [{"key": k, "icon": f"y-{k}", "emoji": "*", "label": k, "color": "#7fbf3f",
                          "unit": "eur" if k == "gold" else "workers", "description": "d"}
                         for k in check.YIELD_KEYS]}
    # Population 2000 + 1000 spread as density over full-land cells → conserves exactly.
    d0, d1 = 1000 / (2 * HEX_AREA), 2000 / (2 * HEX_AREA)
    lenses = {"vintage": "Eurostat 2025", "groups": [{"id": "people", "name": "Menschen"}],
              "lenses": [{"id": "density", "group": "people", "name": "Bevölkerungsdichte", "icon": "l-people", "emoji": "*",
                          "unit": "Einw. / km²", "format": "float", "scale": "log", "domain": [1, 2000],
                          "ramp": ["#000000", "#ffffff"], "higher_is": "neutral", "source": "nuts_stats", "description": "d",
                          "resolution": "nuts3", "year": 2025, "values": [d0, d0, None, d1, d1, None]}]}
    sources = [{"id": "nuts_stats", "title": "Eurostat", "publisher": "Eurostat", "homepage": "h", "license": "cc-by",
                "description": "d", "used_for": ["lenses"], "vintage": "2025",
                "files": [{"file": "a", "url": "u", "retrieved": "t", "sha256": "s", "bytes": 1}]}]
    resources = {"vintage": "Eurostat, Stand 2025-06-30",
                 "types": [{"id": "nuclear", "name": "Kernkraft", "category": "energy", "emoji": "*", "icon": "r-n", "color": "#e8d44d",
                            "unit": "MW", "description": "≥ 1 MW", "source": "nuts_stats", "vintage": "Eurostat, Stand 2025-06-30"}],
                 "items": [{"type": "nuclear", "name": "P", "x": 5.0, "y": 5.0, "cell": 0, "value": 100, "detail": "",
                            "state": "BW", "cbsa": "DE001MC", "source": "nuts_stats"}],
                 "summary": {"note": "nur kartierte Standorte", "national": {"nuclear": {"count": 1, "value": 100, "unit": "MW"}},
                             "states": {"BW": {"nuclear": {"count": 1, "value": 100, "unit": "MW"}}}}}
    county_fields = [{"key": k, "label": label, "format": f, "unit": None, "higher_is": "neutral", "source": "nuts_stats",
                      "description": "d", "resolution": None if k in TEXT_COLUMNS else "nuts3"}
                     for k, label, f in [("geoid", "NUTS-Code", "text"), ("name", "Name", "text"), ("state", "Land", "text"),
                                         ("population", "Einwohner", "int"), ("land_km2", "Landfläche", "km2"),
                                         ("density", "Dichte", "float"), ("poverty", "Armutsgefährdung", "pct"),
                                         ("cbsa", "Metropolregion", "text")]]
    county_fields[6].update(resolution="nuts2", note="Wert der NUTS-2-Region")
    counties = {"vintage": "Eurostat 2025", "fields": county_fields, "columns": [f["key"] for f in county_fields],
                "rows": [["DE111", "Stuttgart, Stadtkreis", "BW", 1000, 100.0, 10.0, 0.12, "DE001MC"],
                         ["DE112", "Böblingen", "BW", 2000, 50.0, 40.0, None, None]],
                "quality": {g: {"raster_ratio": None, "own_hex": True, "coverage": {}} for g in ("DE111", "DE112")}}
    interim = {
        "_world": {"data": {"counties": ["DE111", "DE112"], "county_samples": [[0] * 7, [0] * 7, [], [1] * 7, [1] * 7, []]}},
        "nuts_stats": {"data": {"nuts_version": 2024, "regions": {
            "DE111": {"level": 3, "name": "Stuttgart, Stadtkreis", "population": 1000},
            "DE112": {"level": 3, "name": "Böblingen", "population": 2000}}}},
        "gisco_nuts": {"data": {"nuts_version": 2024, "states": [], "counties": [
            {"geoid": "DE111", "name": "Stuttgart, Stadtkreis", "state_fips": "DE1", "lon": 9.18, "lat": 48.78},
            {"geoid": "DE112", "name": "Böblingen", "state_fips": "DE1", "lon": 8.95, "lat": 48.65}]}},
    }
    return {"world.json": world, "cities.json": cities, "states.json": states, "nation.json": nation,
            "lenses.json": lenses, "sources.json": sources, "resources.json": resources, "counties.json": counties}, interim


class CheckTest(unittest.TestCase):
    def run_check(self, web, interim):
        with tempfile.TemporaryDirectory() as tmp:
            wd, idir = Path(tmp) / "web", Path(tmp) / "interim"
            wd.mkdir()
            idir.mkdir()
            for name, doc in web.items():
                if doc is not None:
                    (wd / name).write_text(json.dumps(doc))
            for name, doc in interim.items():
                (idir / f"{name}.json").write_text(json.dumps(doc))
            return check.run(wd, idir, quiet=True)

    def levels(self, rep, level):
        return [m for lv, m in rep.lines if lv == level]

    def test_clean_dataset_passes(self):
        rep = self.run_check(*dataset())
        self.assertEqual(self.levels(rep, "FAIL"), [])
        self.assertEqual(self.levels(rep, "WARN"), [])
        self.assertTrue(any("density conservation" in m and "100.00%" in m for m in self.levels(rep, "PASS")))

    def test_missing_optional_is_a_note(self):
        web, interim = dataset()
        web["resources.json"] = None
        web["counties.json"] = None
        for s in web["states.json"]:
            s["energy"] = None  # what states.py writes when resources.json is not built
        rep = self.run_check(web, interim)
        self.assertFalse(rep.failed)
        notes = " | ".join(self.levels(rep, "NOTE"))
        self.assertIn("resources.json", notes)
        self.assertIn("counties.json", notes)

    def test_oil_summary_value_is_null(self):
        web, interim = dataset()
        res = web["resources.json"]
        res["types"].append({**res["types"][0], "id": "oil", "unit": "km² play area"})
        res["items"].append({**res["items"][0], "type": "oil", "value": 5000})
        res["summary"]["national"]["oil"] = {"count": 1, "value": None, "unit": "km² play area"}
        res["summary"]["states"]["BW"]["oil"] = {"count": 1, "value": None, "unit": "km² play area"}
        self.assertFalse(self.run_check(web, interim).failed)
        res["summary"]["national"]["oil"]["value"] = 5000
        self.assertTrue(self.run_check(web, interim).failed)

    def test_power_plants_from_two_sources_without_nuclear(self):
        """A1 mix: mastr (renewables, storage) and opsd (coal, gas, oil) per type and item, no nuclear type.
        An oil *plant* type in MW is additive (only the v2 oil/gas play areas have a null summary value)."""
        web, interim = dataset()
        web["sources.json"] += [{**web["sources.json"][0], "id": sid, "title": sid} for sid in ("mastr", "opsd")]
        res = web["resources.json"]
        base = res["types"][0]
        res["types"] = [{**base, "id": t, "source": src, "vintage": v}
                        for t, src, v in (("wind", "mastr", "MaStR, Stand 2026-10-31"), ("oil", "opsd", "OPSD 2020-10-01"))]
        res["items"] = [{**res["items"][0], "type": "wind", "value": 60, "source": "mastr"},
                        {**res["items"][0], "type": "oil", "value": 40, "source": "opsd"}]
        mw = lambda n, v: {"count": n, "value": v, "unit": "MW"}
        res["summary"]["national"] = {"wind": mw(1, 60), "oil": mw(1, 40)}
        res["summary"]["states"] = {"BW": {"wind": mw(1, 60), "oil": mw(1, 40)}}
        energy = {"unit": "MW", "total": 100, "by_type": {"wind": 60, "oil": 40}, "plants": {"wind": 1, "oil": 1}, "note": "n"}
        web["states.json"][0]["energy"] = energy
        web["states.json"][1]["energy"] = {**energy, "total": 0, "by_type": {"wind": 0, "oil": 0}, "plants": {"wind": 0, "oil": 0}}
        rep = self.run_check(web, interim)
        self.assertEqual(self.levels(rep, "FAIL"), [])
        self.assertTrue(any(m.startswith("resources.json: 2 types") for m in self.levels(rep, "PASS")))

    def test_missing_required_fails(self):
        web, interim = dataset()
        web["states.json"] = None
        self.assertTrue(self.run_check(web, interim).failed)

    def test_v1_world_fails(self):
        web, interim = dataset()
        del web["world.json"]["version"]
        rep = self.run_check(web, interim)
        self.assertTrue(any("version" in m for m in self.levels(rep, "FAIL")))

    def test_contract_violations(self):
        cases = {
            "lens value on water": lambda w: w["lenses.json"]["lenses"][0]["values"].__setitem__(2, 5.0),
            "lens wrong length": lambda w: w["lenses.json"]["lenses"][0]["values"].pop(),
            "owner out of range": lambda w: w["world.json"]["owner"].__setitem__(0, 7),
            "relief on water": lambda w: w["world.json"]["relief"].__setitem__(2, 2),
            "pct over 100": lambda w: w["world.json"]["pct"]["crop"].__setitem__(0, 90),
            "cities unsorted": lambda w: w["cities.json"].reverse(),
            "duplicate city id": lambda w: w["cities.json"][1].__setitem__("id", "DE001MC"),
            "bad yield key": lambda w: w["cities.json"][0].__setitem__("yields", {"food": 1}),
            "unemployment as percent": lambda w: w["states.json"][0].__setitem__("unemployment", 5.0),
            "state order": lambda w: w["states.json"].reverse(),
            "bad resource type": lambda w: w["resources.json"]["items"][0].__setitem__("type", "unicorn"),
            "sources without sha": lambda w: w["sources.json"][0]["files"][0].pop("sha256"),
            "rank too big": lambda w: w["states.json"][0]["ranks"].__setitem__("food", 9),
            "string population": lambda w: w["nation.json"]["nation"].__setitem__("population", "1000"),
            "water above sea level": lambda w: w["world.json"]["elev"].__setitem__(2, 500),
            "state missing econ fields": lambda w: [w["states.json"][0].pop(k) for k in ("gdp", "median_income", "unemployment")],
            "ranks missing yield keys": lambda w: w["states.json"][0].__setitem__("ranks", {"food": 1}),
            "ranks not a permutation": lambda w: w["states.json"][1]["ranks"].__setitem__("food", 1),
            "ranks against yield order": lambda w: (w["states.json"][0]["ranks"].__setitem__("gold", 2),
                                                   w["states.json"][1]["ranks"].__setitem__("gold", 1)),
            "rank on null yield": lambda w: w["states.json"][0]["ranks"].__setitem__("culture", 1),
            "nation missing econ fields": lambda w: [w["nation.json"]["nation"].pop(k) for k in ("population", "gdp", "median_income")],
            "pct lens as percent": lambda w: w["lenses.json"]["lenses"].append(
                {**w["lenses.json"]["lenses"][0], "id": "share", "format": "pct", "scale": "linear",
                 "values": [50.0, 20.0, None, 10.0, 5.0, None]}),
            "city in unknown state": lambda w: w["cities.json"][0].__setitem__("states", ["ZZ"]),
            "metro not a bool": lambda w: w["cities.json"][0].__setitem__("metro", "yes"),
            "capital not a bool": lambda w: w["cities.json"][1].__setitem__("capital", 0),
            "river rank not int": lambda w: w["world.json"]["rivers"][0].__setitem__("rank", "x"),
            "pct on a cell outside the area": lambda w: w["world.json"]["pct"]["forest"].__setitem__(5, 30),
            "growth over 25%": lambda w: w["cities.json"][0].__setitem__("growth", 0.4),
            "growth as percent": lambda w: w["states.json"][0].__setitem__("growth", 3.1),
            "growth_years reversed": lambda w: w["cities.json"][0].__setitem__("growth_years", [2025, 2021]),
            "growth without years": lambda w: w["nation.json"]["nation"].__setitem__("growth_years", None),
            "city missing growth": lambda w: w["cities.json"][1].pop("growth"),
            "state growth null within a window": lambda w: w["states.json"][0].__setitem__("growth", None),
            "nation growth null within a window": lambda w: w["nation.json"]["nation"].__setitem__("growth", None),
            "growth window ends before nation year": lambda w: [
                o.__setitem__("growth_years", [2021, 2024])
                for o in (*w["cities.json"], *w["states.json"], w["nation.json"]["nation"])],
            "growth windows differ": lambda w: w["cities.json"][1].__setitem__("growth_years", [2020, 2025]),
            # City view
            "footprint without own cell": lambda w: w["cities.json"][0].__setitem__("footprint", [1]),
            "footprint unsorted": lambda w: w["cities.json"][0].__setitem__("footprint", [1, 0]),
            "footprint on water": lambda w: w["cities.json"][0].__setitem__("footprint", [0, 2]),
            "city missing footprint": lambda w: w["cities.json"][0].pop("footprint"),
            "county geoid not a string": lambda w: w["cities.json"][0].__setitem__("counties", [111]),
            "pop_series negative": lambda w: w["cities.json"][0]["pop_series"].__setitem__("2021", -5),
            "pop_series bad year": lambda w: w["cities.json"][0]["pop_series"].__setitem__("y2", 5),
            "peer is self": lambda w: w["cities.json"][0].__setitem__("peers", ["DE001MC"]),
            "unknown peer": lambda w: w["cities.json"][0].__setitem__("peers", ["DE999"]),
            "city ranks missing key": lambda w: w["cities.json"][0]["ranks"].pop("gdp_per_capita"),
            "city ranks against value": lambda w: (w["cities.json"][0]["ranks"].__setitem__("gdp_per_capita", 1),
                                                   w["cities.json"][1]["ranks"].__setitem__("gdp_per_capita", 2)),
            "city rank on null yield": lambda w: w["cities.json"][0]["ranks"].__setitem__("culture", 1),
            # states land / energy
            "land as percent": lambda w: w["states.json"][0]["land"].__setitem__("forest", 50),
            "land missing key": lambda w: w["states.json"][0]["land"].pop("crop"),
            "energy total wrong": lambda w: w["states.json"][0]["energy"].__setitem__("total", 999),
            "energy without note": lambda w: w["states.json"][0]["energy"].pop("note"),
            "energy plants disagree": lambda w: w["states.json"][0]["energy"]["plants"].__setitem__("nuclear", 0),
            # resources state / cbsa / summary
            "resource unknown state": lambda w: w["resources.json"]["items"][0].__setitem__("state", "ZZ"),
            "resource unknown cbsa": lambda w: w["resources.json"]["items"][0].__setitem__("cbsa", "DE999"),
            "resource missing cbsa": lambda w: w["resources.json"]["items"][0].pop("cbsa"),
            "summary missing": lambda w: w["resources.json"].pop("summary"),
            "summary count off": lambda w: w["resources.json"]["summary"]["national"]["nuclear"].__setitem__("count", 2),
            "summary value off": lambda w: w["resources.json"]["summary"]["states"]["BW"]["nuclear"].__setitem__("value", 5),
            "summary missing state": lambda w: w["resources.json"]["summary"].__setitem__("states", {}),
            # counties.json
            "county columns vs fields": lambda w: w["counties.json"]["columns"].reverse(),
            "county row too short": lambda w: w["counties.json"]["rows"][0].pop(),
            "county pct as percent": lambda w: w["counties.json"]["rows"][0].__setitem__(6, 12.0),
            "county unknown cbsa": lambda w: w["counties.json"]["rows"][1].__setitem__(7, "DE999"),
            "county order": lambda w: w["counties.json"]["rows"].reverse(),
            "county bad format": lambda w: w["counties.json"]["fields"][3].__setitem__("format", "weird"),
            # v3
            "world version 2": lambda w: w["world.json"].__setitem__("version", 2),
            "world without projection": lambda w: w["world.json"].pop("projection"),
            "projection missing a key": lambda w: w["world.json"]["projection"].pop("epsg"),
            "projection of unknown kind": lambda w: w["world.json"]["projection"].__setitem__("kind", "mercator"),
            "world without profile": lambda w: w["world.json"].pop("profile"),
            "profile missing a key": lambda w: w["world.json"]["profile"].pop("terms"),
            "cover without worldcover codes": lambda w: w["world.json"]["tables"]["cover"][1].pop("worldcover"),
            "city id 5-digit CBSA": lambda w: w["cities.json"][1].__setitem__("id", "10001"),
            "city county 5-digit GEOID": lambda w: w["cities.json"][1].__setitem__("counties", ["01003"]),
            "yield unit usd": lambda w: w["nation.json"]["yields"][2].__setitem__("unit", "usd"),
            "city missing sv_jobs": lambda w: w["cities.json"][0].pop("sv_jobs"),
            "sv_jobs wrong keys": lambda w: w["states.json"][0].__setitem__("sv_jobs", {"J": 1}),
            "sv_employed not int": lambda w: w["nation.json"]["nation"].__setitem__("sv_employed", "400"),
            "employment_year null": lambda w: w["cities.json"][0].__setitem__("employment_year", None),
            "derived not a list": lambda w: w["states.json"][0].__setitem__("derived", "C"),
            "lens without resolution": lambda w: w["lenses.json"]["lenses"][0].pop("resolution"),
            "lens resolution unknown": lambda w: w["lenses.json"]["lenses"][0].__setitem__("resolution", "county"),
            "lens format usd": lambda w: w["lenses.json"]["lenses"][0].__setitem__("format", "usd"),
            "raster lens with empty note": lambda w: w["lenses.json"]["lenses"][0].update(resolution="raster_1km", note=" "),
            "county column without resolution": lambda w: w["counties.json"]["fields"][3].pop("resolution"),
            "county column resolution null": lambda w: w["counties.json"]["fields"][3].__setitem__("resolution", None),
            "county text column with resolution": lambda w: w["counties.json"]["fields"][0].__setitem__("resolution", "nuts3"),
            "county nuts2 column without note": lambda w: w["counties.json"]["fields"][6].pop("note"),
            "county geoid 5-digit": lambda w: w["counties.json"]["rows"][0].__setitem__(0, "01001"),
        }
        for label, mutate in cases.items():
            web, interim = dataset()
            web = copy.deepcopy(web)
            mutate(web)
            with self.subTest(label):
                self.assertTrue(self.run_check(web, interim).failed, label)

    def test_published_zero_is_a_note(self):
        """A zero the source published as 0 is a NOTE; run() passes no published values in v3, so a zero is a WARN."""
        rows = [{"id": "DE001MC", "yields": {**YIELDS, "food": 0}}]
        rep = check.Report(quiet=True)
        check.quality_null_yields(rep, "cities", rows, {"DE001MC": {"food": 0}})
        self.assertEqual(self.levels(rep, "WARN"), [])
        self.assertTrue(any("published as 0" in m for m in self.levels(rep, "NOTE")))
        rep = check.Report(quiet=True)
        check.quality_null_yields(rep, "cities", rows)
        self.assertTrue(any("exactly 0" in m for m in self.levels(rep, "WARN")))

    def test_capital_is_the_profile_id(self):
        """The capital is found by id (profile.capital), not by name; a wrong one is a WARN, not a FAIL."""
        web, interim = dataset()
        web["cities.json"][0]["capital"], web["cities.json"][1]["capital"] = False, True
        rep = self.run_check(web, interim)
        self.assertFalse(rep.failed)
        self.assertTrue(any("capital" in m and profile.DE.capital in m for m in self.levels(rep, "WARN")))
        web, interim = dataset()
        web["cities.json"][0]["name"] = "Berlin"  # the name does not matter
        self.assertFalse(any("capital" in m for m in self.levels(self.run_check(web, interim), "WARN")))

    def test_counties_outside_the_area_are_not_counted(self):
        """Population is summed only over counties of the profile's area (in_area), not over foreign codes."""
        web, interim = dataset()
        web["world.json"]["counties"].append({"geoid": "AT130", "name": "Wien"})
        interim["nuts_stats"]["data"]["regions"]["AT130"] = {"level": 3, "name": "Wien", "population": 5000}
        rep = self.run_check(web, interim)
        self.assertTrue(any("density conservation" in m and "100.00%" in m for m in self.levels(rep, "PASS")))
        self.assertFalse(any("hit by no sample" in m for lv, m in rep.lines))

    # ------------------------------------------------ v3: NUTS 2024 and leftover US terms

    def test_county_not_in_nuts_2024_fails(self):
        web, interim = dataset()
        old = "DEG0F"  # Thüringen, NUTS 2021 (DEG0T in 2024)
        web["world.json"]["counties"][1]["geoid"] = old
        web["counties.json"]["rows"][1][0] = old
        web["cities.json"][1]["counties"] = [old]
        interim["_world"]["data"]["counties"][1] = old
        rep = self.run_check(web, interim)
        self.assertTrue(any("NUTS 2024" in m and old in m for m in self.levels(rep, "FAIL")))

    def test_nuts_version_other_than_2024_fails(self):
        web, interim = dataset()
        interim["gisco_nuts"]["data"]["nuts_version"] = 2021
        self.assertTrue(any("NUTS 2024" in m for m in self.levels(self.run_check(web, interim), "FAIL")))

    def test_nuts_version_passes(self):
        rep = self.run_check(*dataset())
        self.assertIn("all 2 geoids in NUTS 2024 (gisco_nuts)", self.levels(rep, "PASS"))

    def test_nuts_version_note_without_interim(self):
        web, interim = dataset()
        del interim["gisco_nuts"]
        rep = self.run_check(web, interim)
        self.assertFalse(rep.failed)
        self.assertTrue(any("gisco_nuts" in m for m in self.levels(rep, "NOTE")))

    def test_missing_nuts_stats_is_a_note(self):
        web, interim = dataset()
        del interim["nuts_stats"]
        rep = self.run_check(web, interim)
        self.assertFalse(rep.failed)
        self.assertTrue(any("nuts_stats" in m for m in self.levels(rep, "NOTE")))

    def test_us_terms_warn(self):
        web, interim = dataset()
        web["lenses.json"]["lenses"][0]["description"] = "Residents per county (ACS)"
        warns = self.levels(self.run_check(web, interim), "WARN")
        self.assertTrue(any("US-Restbegriffe" in m and "lenses.json" in m for m in warns))
        self.assertFalse(any("US-Restbegriffe" in m and "counties.json" in m for m in warns))

    def test_us_terms_are_whole_words(self):
        web, interim = dataset()
        web["nation.json"]["vintage"] = "Faacs, Censuses, U.S.-Daten, the United States"
        warns = [m for m in self.levels(self.run_check(web, interim), "WARN") if "US-Restbegriffe" in m]
        self.assertEqual(len(warns), 1)
        self.assertIn("nation.json: 2", warns[0])  # U.S. and United States; not Faacs or Censuses

    def test_keys_are_not_scanned(self):
        """F8: field names stay (fips, geoid, cbsa as JSON keys, and "cbsa" as a counties.json column/field key)."""
        web, interim = dataset()
        self.assertIn("cbsa", web["counties.json"]["columns"])
        self.assertIn("cbsa", [f["key"] for f in web["counties.json"]["fields"]])
        rep = self.run_check(web, interim)
        self.assertFalse(any("US-Restbegriffe" in m for m in self.levels(rep, "WARN")))
        # the same word as text (a label) is reported
        web["counties.json"]["fields"][7]["label"] = "CBSA"
        warns = self.levels(self.run_check(web, interim), "WARN")
        self.assertTrue(any("US-Restbegriffe in counties.json: 1" in m for m in warns))

    def test_nuts2_lens_needs_note(self):
        web, interim = dataset()
        web["lenses.json"]["lenses"][0]["resolution"] = "nuts2"
        self.assertTrue(any("note" in m for m in self.levels(self.run_check(web, interim), "FAIL")))
        web["lenses.json"]["lenses"][0]["note"] = "Wert der NUTS-2-Region"
        self.assertFalse(self.run_check(web, interim).failed)

    def test_null_growth_is_fine(self):
        web, interim = dataset()
        web["cities.json"][1] = {**web["cities.json"][1], "growth": None}
        web["cities.json"][1]["ranks"] = {**web["cities.json"][1]["ranks"], "growth": None}
        web["states.json"][1] = {**web["states.json"][1], "growth": None, "growth_years": None}
        rep = self.run_check(web, interim)
        self.assertFalse(rep.failed)
        self.assertTrue(any("cities growth 2021→2025: 1 of 2" in m for m in self.levels(rep, "NOTE")))
        self.assertTrue(any(m.startswith("growth: one window 2021→2025") for m in self.levels(rep, "PASS")))

    def test_quality_warnings(self):
        web, interim = dataset()
        web["cities.json"][1]["cell"] = 0  # shares Big's cell
        web["cities.json"][1]["footprint"] = [0, 3, 4]
        web["lenses.json"]["lenses"][0]["values"][0] *= 3  # breaks conservation
        web["world.json"]["rivers"].append({"name": "Lost", "rank": 5, "pts": [-500.0, -500.0, -400.0, -450.0]})
        web["cities.json"][0]["yields"] = {**YIELDS, "food": 0}
        web["cities.json"][0]["ranks"] = {**web["cities.json"][0]["ranks"], "food": 2}
        web["cities.json"][1]["ranks"] = {**web["cities.json"][1]["ranks"], "food": 1}
        rep = self.run_check(web, interim)
        warns = " | ".join(self.levels(rep, "WARN"))
        self.assertFalse(rep.failed)
        for text in ("density conservation", "more than one city", "outside the map", "exactly 0"):
            self.assertIn(text, warns)

    def test_city_on_water_and_null_lens_share(self):
        web, interim = dataset()
        web["cities.json"][1]["cell"] = 2
        web["cities.json"][1]["footprint"] = [2, 3, 4]
        web["lenses.json"]["lenses"][0]["values"][3] = None
        rep = self.run_check(web, interim)
        warns = " | ".join(self.levels(rep, "WARN"))
        self.assertIn("non-land cells: 1", warns)
        self.assertIn("lens density: 25.0%", warns)

    def test_missing_lens_year_fails(self):
        # P10d: year ist Pflicht (Vertrag v3: ganze Zahl oder null), früher NOTE
        web, interim = dataset()
        del web["lenses.json"]["lenses"][0]["year"]
        rep = self.run_check(web, interim)
        self.assertTrue(any("year" in m and "density" in m for m in self.levels(rep, "FAIL")), self.levels(rep, "FAIL"))
        web["lenses.json"]["lenses"][0]["year"] = None  # null ist erlaubt
        self.assertFalse(self.run_check(web, interim).failed)

    def test_missing_county_quality_fails(self):
        # P10d: quality ist Pflicht (Vertrag v3), früher NOTE
        web, interim = dataset()
        del web["counties.json"]["quality"]
        rep = self.run_check(web, interim)
        self.assertTrue(any("quality fehlt" in m for m in self.levels(rep, "FAIL")), self.levels(rep, "FAIL"))

    def test_clean_dataset_has_no_contract_notes(self):
        rep = self.run_check(*dataset())
        notes = " | ".join(self.levels(rep, "NOTE"))
        for text in ("quality fehlt", "year fehlt", "ohne place_source"):
            self.assertNotIn(text, notes)

    def raster_lens(self, web, by_county, values):
        lens = web["lenses.json"]["lenses"][0]
        lens.update(resolution="raster_1km", note="n", values=values,
                    coverage={"threshold": 0.5, "median": 0.7, "min": 0.2, "max": 0.9, "counties_with_value": 1,
                              "counties_null": sum(1 for v in by_county.values() if v < 0.5), "by_county": by_county})

    def test_lens_nulls_from_the_coverage_threshold_are_a_note(self):
        # P10d: Nullen der Kreise unter der Abdeckungsschwelle (coverage.counties_null) sind gewollt: NOTE mit Zahl
        web, interim = dataset()
        self.raster_lens(web, {"DE111": 0.2, "DE112": 0.9}, [None, None, None, 5.0, 5.0, None])  # Zellen 0, 1: DE111
        rep = self.run_check(web, interim)
        self.assertFalse(any("lens density" in m for m in self.levels(rep, "WARN")), self.levels(rep, "WARN"))
        notes = [m for m in self.levels(rep, "NOTE") if m.startswith("lens density")]
        self.assertEqual(len(notes), 1, self.levels(rep, "NOTE"))
        self.assertIn("50.0% of 4 land cells are null", notes[0])
        self.assertIn("all 2 in counties below the coverage threshold", notes[0])

    def test_lens_nulls_not_explained_by_the_threshold_warn(self):
        web, interim = dataset()
        self.raster_lens(web, {"DE111": 0.2, "DE112": 0.9}, [None, None, None, None, 5.0, None])  # Zelle 3: DE112
        rep = self.run_check(web, interim)
        warns = [m for m in self.levels(rep, "WARN") if m.startswith("lens density")]
        self.assertEqual(len(warns), 1)
        self.assertIn("1 of them (25.0%) not explained by the coverage threshold", warns[0])

    def test_partial_land_share(self):
        """Cells half covered by county samples count half their area."""
        web, interim = dataset()
        interim["_world"]["data"]["county_samples"][0] = [0, 0, 0, -1, -1, -1, 0]  # 4/7 land
        rep = self.run_check(web, interim)
        self.assertTrue(any("density conservation" in m for m in self.levels(rep, "WARN")))

    def _add_unsampled_county(self, web, interim, pop):
        interim["_world"]["data"]["counties"].append("DE113")
        web["world.json"]["counties"].append({"geoid": "DE113", "name": "Esslingen"})
        interim["nuts_stats"]["data"]["regions"]["DE113"] = {"level": 3, "name": "Esslingen", "population": pop}
        interim["gisco_nuts"]["data"]["counties"].append(
            {"geoid": "DE113", "name": "Esslingen", "state_fips": "DE1", "lon": 9.3, "lat": 48.7})

    def test_unsampled_county_placed_is_noted(self):
        """The lens carries the unsampled county's people (ratio exactly 1), so the line is only a NOTE."""
        web, interim = dataset()
        self._add_unsampled_county(web, interim, 1000.0)
        web["lenses.json"]["lenses"][0]["values"][0] *= 2  # cells 0/1 now carry 2000 = counties 01001 + 01005
        web["lenses.json"]["lenses"][0]["values"][1] *= 2
        rep = self.run_check(web, interim)
        self.assertTrue(any("hit by no sample" in m and "consistent" in m for m in self.levels(rep, "NOTE")))

    def test_dropped_unsampled_county_warns(self):
        """A county dropped by the builders: the ratio is short by exactly its share, so the check can't vouch for it."""
        web, interim = dataset()
        self._add_unsampled_county(web, interim, 5.0)  # 0.17%: inside CONSERVATION_TOLERANCE, so only this line can tell
        rep = self.run_check(web, interim)
        self.assertTrue(any("density conservation" in m for m in self.levels(rep, "PASS")))
        self.assertTrue(any("hit by no sample" in m for m in self.levels(rep, "WARN")))


if __name__ == "__main__":
    unittest.main()
