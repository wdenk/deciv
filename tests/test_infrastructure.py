"""infrastructure builder: hex rasterisation of lines, site placement rules and its check()."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline.build import infrastructure as infra
from pipeline.core import profile
from pipeline.core.hexgrid import HexGrid

GRID = HexGrid(10.0, 12, 10)


class IdentityProj:
    """lon/lat are already map km in these tests."""

    def __call__(self, lon, lat):
        return lon, lat


class NoForeign:
    """Kein ausländisches Gebiet."""

    def locate(self, _x, _y):
        return -1


class ForeignEast:
    """Ausland ab x > 60 (Polygon-Ersatz)."""

    def locate(self, x, _y):
        return 0 if x > 60 else -1


def centre(cell):
    return GRID.center(*GRID.col_row(cell))


class HexLineTest(unittest.TestCase):
    def test_walk_steps_are_neighbours_and_ends_are_kept(self):
        for a, b in [(0, GRID.size - 1), (13, 58), (5, 5), (40, 41), (GRID.index(11, 0), GRID.index(0, 9))]:
            path = infra.hex_walk(GRID, a, b)
            self.assertEqual(path[0], a)
            self.assertEqual(path[-1], b)
            self.assertEqual(len(path), infra.hex_distance(GRID, a, b) + 1)
            for u, v in zip(path, path[1:]):
                self.assertIn(v, GRID.neighbours(u))

    def test_straighten_drops_corner_clips(self):
        # Row 2 → row 3 → row 2 along a row boundary: the row-3 cell only clips a corner.
        a, b, c = GRID.index(2, 2), GRID.index(2, 3), GRID.index(3, 2)
        self.assertIn(c, GRID.neighbours(a))
        self.assertEqual(infra.straighten(GRID, [a, b, c]), [a, c])

    def test_horizontal_line_along_row_boundary_does_not_zigzag(self):
        # y halfway between rows 2 and 3: plain sampling alternates between the two rows.
        y = (centre(GRID.index(0, 2))[1] + centre(GRID.index(0, 3))[1]) / 2
        runs = infra.sample_cells(GRID, [(1.0, y), (180.0, y)])
        links = {l for run in runs for l in infra.links_of(GRID, run)}
        cells = {c for l in links for c in l}
        rows = [GRID.col_row(c)[1] for c in cells]
        self.assertGreater(len(links), 5)
        # Each column is crossed once: no up-down sawtooth.
        self.assertLessEqual(len(links), len(cells) - 1)
        self.assertTrue(set(rows) <= {2, 3})

    def test_keep_breaks_runs(self):
        y = centre(GRID.index(0, 4))[1]
        runs = infra.sample_cells(GRID, [(1.0, y), (180.0, y)], keep=lambda x, _: not 80 < x < 110)
        self.assertEqual(len(runs), 2)


class RoadsTest(unittest.TestCase):
    def test_route_names(self):
        self.assertEqual([infra._route_name(n) for n in ("A7", "A 7", "BAB 7", "B1", "E45", None, "")],
                         ["A 7", "A 7", "A 7", "B 1", None, None, None])
        self.assertEqual(sorted(["B 1", "A 10", "A 7", "A 1"], key=infra._route_key), ["A 1", "A 7", "A 10", "B 1"])

    def test_road_class_rule(self):
        def f(**kw):
            return {"type": "Road", "name": None, "expressway": 0, "scalerank": 9, **kw}

        self.assertEqual(infra.road_class(f(expressway=1)), 0)
        self.assertEqual(infra.road_class(f(name="A7")), 0, "Autobahnnummer ohne expressway-Flag")
        self.assertEqual(infra.road_class(f(name="B3")), 1)
        self.assertEqual(infra.road_class(f(name="B3", expressway=1)), 1, "Bundesstraßennummer ist nie Autobahn")
        self.assertEqual(infra.road_class(f(type="Major Highway")), 1)
        self.assertEqual(infra.road_class(f(scalerank=infra.MAJOR_MAX_SCALERANK)), 1)
        self.assertIsNone(infra.road_class(f(scalerank=infra.MAJOR_MAX_SCALERANK + 1)))
        self.assertIsNone(infra.road_class(f(scalerank=None)))

    def test_classes_names_and_land_rules(self):
        owner = [0] * GRID.size
        foreign = GRID.index(9, 5)
        owner[foreign] = -2
        y = centre(GRID.index(0, 5))[1]
        y2 = centre(GRID.index(0, 7))[1]
        y1 = centre(GRID.index(0, 1))[1]
        ne = {"roads": [
            {"type": "Major Highway", "name": "A7", "expressway": 1, "scalerank": 3, "lines": [[(1.0, y), (190.0, y)]]},
            {"type": "Secondary Highway", "name": "B1", "expressway": 0, "scalerank": 5,
             "lines": [[(1.0, y), (60.0, y)], [(1.0, y2), (100.0, y2)]]},
            {"type": "Road", "name": None, "expressway": 0, "scalerank": 9, "lines": [[(1.0, y1), (150.0, y1)]]},
        ]}
        roads = infra.build_roads(GRID, IdentityProj(), owner, ne, NoForeign())
        pairs = [(a, b) for a, b, *_ in roads]
        self.assertEqual(len(pairs), len(set(pairs)))
        self.assertEqual({r[2] for r in roads}, {0, 1})
        for a, b, cls, name in roads:
            self.assertLess(a, b)
            self.assertIn(b, GRID.neighbours(a))
            self.assertNotIn(foreign, (a, b), "kein Zellende im Ausland")
            self.assertEqual(name, {0: "A 7", 1: "B 1"}[cls])
        row5 = [r for r in roads if GRID.col_row(r[0])[1] == 5 and GRID.col_row(r[1])[1] == 5]
        self.assertTrue(row5 and all(r[2] == 0 for r in row5), "Autobahn gewinnt gegen die Fernstraße auf geteilten Links")
        self.assertTrue(any(r[2] == 1 for r in roads))
        self.assertFalse(any(GRID.col_row(r[0])[1] == 1 for r in roads), "Straßen niedrigen Ranges fehlen")

    def test_german_part_of_a_mostly_foreign_road_stays(self):
        """Ein Objekt beginnt in Deutschland und läuft überwiegend im Ausland weiter (A 6 bei Waidhaus): der deutsche
        Teil bleibt, der ausländische entfällt; die Entscheidung fällt je Abtastpunkt, nicht je Objekt."""
        owner = [0] * GRID.size  # die Hexe selbst gelten als deutsch; nur das Polygon entscheidet
        y = centre(GRID.index(0, 5))[1]
        ne = {"roads": [{"type": "Major Highway", "name": "A6", "expressway": 1, "scalerank": 3,
                         "lines": [[(1.0, y), (190.0, y)]]}]}
        roads = infra.build_roads(GRID, IdentityProj(), owner, ne, ForeignEast())
        self.assertTrue(roads, "der deutsche Teil bleibt")
        self.assertTrue(all(max(centre(r[0])[0], centre(r[1])[0]) < 75 for r in roads), "kein Link im Ausland")
        self.assertEqual({r[3] for r in roads}, {"A 6"})

    def test_road_only_abroad_has_no_links(self):
        owner = [0] * GRID.size
        y = centre(GRID.index(0, 5))[1]
        ne = {"roads": [{"type": "Major Highway", "name": "A10", "expressway": 1, "scalerank": 3,
                         "lines": [[(70.0, y), (190.0, y)]]}]}
        self.assertEqual(infra.build_roads(GRID, IdentityProj(), owner, ne, ForeignEast()), [])

    def test_a_road_ending_in_a_water_hex_loses_that_link_a_road_through_one_keeps_it(self):
        # P10d: Sackgasse im Wasser (Fähranleger, Hafen, Insel ohne Landhex) entfällt; ein Wasser-Hex, das die
        # Straße zwischen zwei Landhexen durchquert (Brücke, Damm, Uferstraße), bleibt.
        owner = [0] * GRID.size
        dead, through = GRID.index(6, 3), GRID.index(6, 6)
        owner[dead] = owner[through] = -1
        y3, y6 = centre(dead)[1], centre(through)[1]
        ne = {"roads": [
            {"type": "Major Highway", "name": "A1", "expressway": 1, "scalerank": 3, "lines": [[(1.0, y3), (centre(dead)[0], y3)]]},
            {"type": "Major Highway", "name": "B9", "expressway": 0, "scalerank": 5, "lines": [[(1.0, y6), (115.0, y6)]]},
        ], "rail": [{"scalerank": 4, "category": 2, "lines": [[(1.0, y3), (centre(dead)[0], y3)]]}]}
        roads = infra.build_roads(GRID, IdentityProj(), owner, ne, NoForeign())
        self.assertFalse(any(dead in r[:2] for r in roads), "Sackgasse im Wasser entfällt")
        self.assertTrue(any(r[3] == "A 1" for r in roads), "der Rest der Straße bleibt")
        self.assertEqual(sum(1 for r in roads if through in r[:2]), 2, "Durchgang bleibt")
        rail = infra.build_rail(GRID, IdentityProj(), owner, ne, NoForeign())
        self.assertTrue(rail)
        self.assertFalse(any(dead in r[:2] for r in rail), "auch bei der Bahn")

    def test_drop_water_dead_ends(self):
        owner = [0] * GRID.size
        w = GRID.index(4, 4)
        owner[w] = -1
        n = GRID.neighbours(w)
        links = [[min(w, n[0]), max(w, n[0]), 0], [min(n[0], n[1]), max(n[0], n[1]), 0]]
        self.assertEqual(infra.drop_water_dead_ends(links, owner), [links[1]])
        links.append([min(w, n[3]), max(w, n[3]), 1])  # zweite Verbindung: Durchgang, beide bleiben
        self.assertEqual(infra.drop_water_dead_ends(links, owner), links)

    def test_rules_name_the_water_rule(self):
        for key in ("roads", "rail"):
            self.assertIn("Wasser-Hex", infra.RULES[key])
            self.assertIn("Zahl seiner Verbindungen", infra.RULES[key])  # Korrekturrunde 1: wie erkannt wird

    def test_rail_stops_at_foreign_land(self):
        owner = [0] * GRID.size
        y = centre(GRID.index(0, 4))[1]
        ne = {"rail": [{"scalerank": 4, "category": 2, "lines": [[(1.0, y), (180.0, y)]]},
                       {"scalerank": infra.RAIL_MAX_SCALERANK + 1, "category": 2, "lines": [[(1.0, y), (60.0, y)]]}]}
        class Foreign:
            def locate(self, x, _y):
                return 0 if 80 < x < 110 else -1

        rail = infra.build_rail(GRID, IdentityProj(), owner, ne, Foreign())
        none = type("Nowhere", (), {"locate": lambda self, x, y: -1})()
        unclipped = infra.build_rail(GRID, IdentityProj(), owner, ne, none)
        self.assertTrue(rail)
        self.assertEqual({t for _a, _b, t in rail}, {0}, "Rang 4 ist Stufe 0, Rang über dem Grenzwert fehlt")
        inside = lambda r: [l for l in r if 85 < centre(l[0])[0] < 105 and 85 < centre(l[1])[0] < 105]
        self.assertTrue(inside(unclipped))
        self.assertEqual(inside(rail), [], "im Ausland keine Schiene")


class SitesTest(unittest.TestCase):
    def locator(self, owner=None, cities=None):
        owner = owner if owner is not None else [0] * GRID.size
        world = {"owner": owner, "county": [0] * GRID.size, "counties": ["DE111"], "state_abbr": ["BW"]}
        cities = cities if cities is not None else [{"id": "DE007M", "counties": ["DE111"]}]
        return infra.Locator(world, GRID, IdentityProj(), cities)

    def test_airport_class(self):
        cl = profile.DE.airport_classes
        self.assertEqual([infra.airport_class(p, cl) for p in (60_000_000, 10_000_000, 3_000_000, 500_000, 50_000, 0, None)],
                         ["L", "L", "M", "S", "N", None, None])

    def test_hubs_match_the_profile_classes(self):
        self.assertEqual(set(infra.HUBS), {cid for cid, _ in profile.DE.airport_classes})

    def test_german_airport_names(self):
        for src, want in [("Munich Airport", "Flughafen München"), ("Cologne Bonn Airport", "Flughafen Köln Bonn"),
                          ("Nuremberg Airport", "Flughafen Nürnberg"), ("Memmingen Allgau Airport", "Flughafen Memmingen Allgäu"),
                          ("Bodensee Airport Friedrichshafen", "Flughafen Bodensee Friedrichshafen"),
                          ("Weeze (Niederrhein) Airport", "Flughafen Weeze (Niederrhein)"),
                          ("Leipzig/Halle Airport", "Flughafen Leipzig/Halle"), ("Hannover", "Hannover")]:
            self.assertEqual(infra.de_airport_name(src), want)
        self.assertEqual([infra.de_city(c) for c in ("Köln (Cologne)", "Munich", "Nuremberg", "Greven", None)],
                         ["Köln", "München", "Nürnberg", "Greven", None])

    def test_ports_without_coordinate_are_listed_not_guessed(self):
        x, y = centre(GRID.index(4, 4))
        ports = {"year": 2025, "ports": [
            {"id": "A", "name": "Groß", "tons": 9e7, "inward": 5e7, "outward": 4e7, "lon": x, "lat": y},
            {"id": "B", "name": "Ohne Ort", "tons": 5e7, "inward": None, "outward": None, "lon": None, "lat": None},
            {"id": "C", "name": "Klein", "tons": 0.0, "inward": 0.0, "outward": 0.0, "lon": x + 20, "lat": y},
        ]}
        out, unmapped = infra.build_ports(self.locator(), ports)
        self.assertEqual([(p["id"], p["rank"], p["type"]) for p in out], [("A", 1, "see"), ("C", 3, "see")])
        self.assertEqual(out[1]["tons"], 0.0, "0 t ist ein Wert, kein fehlender Wert")
        self.assertEqual(out[0]["cbsa"], "DE007M")
        self.assertEqual(out[0]["state"], "BW")
        self.assertEqual(unmapped, [{"id": "B", "name": "Ohne Ort", "tons": 5e7, "rank": 2, "reason": "no_coordinate"}])

    def test_port_on_water_moves_to_land_or_is_unmapped(self):
        owner = [0] * GRID.size
        sea = GRID.index(4, 4)
        owner[sea] = -1
        ports = {"year": 2025, "ports": [{"id": "A", "name": "Hafen", "tons": 1e6, "inward": None, "outward": None,
                                          "lon": centre(sea)[0], "lat": centre(sea)[1]}]}
        out, unmapped = infra.build_ports(self.locator(owner), ports)
        self.assertEqual(len(out), 1)
        self.assertGreaterEqual(owner[out[0]["cell"]], 0)
        self.assertEqual(out[0]["x"], round(centre(sea)[0], 1), "x/y bleiben der wahre Ort")
        far = [-1] * GRID.size
        out, unmapped = infra.build_ports(self.locator(far), ports)
        self.assertEqual((out, [u["reason"] for u in unmapped]), ([], ["no_land_cell"]))

    def test_airports_keep_freight_only_fields_null(self):
        x, y = centre(GRID.index(4, 4))
        data = {"year": 2025, "airports": [
            {"id": "EDDF", "iata": "FRA", "name": "Frankfurt Main Airport", "city": "Frankfurt am Main",
             "passengers": 63_100_559, "passengers_prev": 61_475_563, "cargo_t": 2026695.1, "lon": x, "lat": y},
            {"id": "EDXX", "iata": None, "name": "Fracht Airport", "city": None, "passengers": None,
             "passengers_prev": None, "cargo_t": 12.0, "lon": x + 20, "lat": y},
            {"id": "EDYY", "iata": None, "name": "Leer Airport", "city": None, "passengers": None,
             "passengers_prev": None, "cargo_t": None, "lon": x + 40, "lat": y},
        ]}
        out, unplaced = infra.build_airports(self.locator(), data, profile.DE.airport_classes)
        self.assertEqual([a["id"] for a in out], ["EDDF", "EDXX"], "ohne Fluggäste und ohne Fracht: kein Standort")
        self.assertEqual((out[0]["hub"], out[0]["name"]), ("L", "Flughafen Frankfurt Main"))
        self.assertEqual((out[1]["hub"], out[1]["passengers"], out[1]["cargo_t"]), (None, None, 12.0))
        self.assertEqual(unplaced, [])


class CorridorTest(unittest.TestCase):
    def test_connectivity_counts_joined_pairs(self):
        row = [GRID.index(c, 4) for c in range(6)]
        links = [[min(a, b), max(a, b), 0] for a, b in zip(row[:3], row[1:3])]      # Zellen 0-1-2 verbunden
        links += [[min(row[4], row[5]), max(row[4], row[5]), 1]]                   # 4-5: Klasse 1
        cells = {"A": row[0], "B": row[2], "C": row[5], "D": GRID.index(0, 9)}
        pairs = [("A", "B"), ("A", "C"), ("B", "D"), ("A", "X")]
        self.assertEqual(infra.corridor_connectivity(GRID, links, cells, pairs), (1, 3, ["A–C", "B–D"]))
        self.assertEqual(infra.corridor_connectivity(GRID, links, cells, [("A", "B")], max_class=0), (1, 1, []))
        self.assertEqual(infra.corridor_connectivity(GRID, [], cells, pairs)[:2], (0, 3), "ohne Netz nichts verbunden")

    def test_border_point_needs_the_last_hexes(self):
        """Ein Grenzpunkt zählt nur mit Anschluss im Radius `rings`: fehlen die letzten zwei Hexe der Achse, ist das
        Paar bei rings=1 nicht verbunden (die Autobahn A 6 bei Waidhaus hatte genau dieses Loch)."""
        row = [GRID.index(c, 4) for c in range(6)]
        links = [[min(a, b), max(a, b), 0] for a, b in zip(row[:4], row[1:4])]     # Netz bis Zelle 3
        cells = {"A": row[0], "Grenze": row[5]}                                    # Punkt 2 Hexe hinter dem Ende
        self.assertEqual(infra.corridor_connectivity(GRID, links, cells, [("A", "Grenze")], rings=2)[:2], (1, 1))
        self.assertEqual(infra.corridor_connectivity(GRID, links, cells, [("A", "Grenze")], rings=1)[:2], (0, 1))
        self.assertIn(("Nürnberg", "Waidhaus"), infra.CORRIDORS)
        self.assertIn("Waidhaus", infra.BORDER_POINTS)

    def test_check_reports_corridors_as_note(self):
        doc = good_doc()
        with tempfile.TemporaryDirectory() as tmp:
            web = Path(tmp)
            write_world(web)
            (web / "cities.json").write_text(json.dumps([{"id": "DE007M", "name": "Hamburg", "cell": doc["roads"][0][0]},
                                                          {"id": "DE001MC", "name": "Hannover", "cell": doc["roads"][0][1]}]))
            (web / "infrastructure.json").write_text(json.dumps(doc))
            lines = infra.check(web)
        notes = [m for lv, m in lines if lv == "NOTE" and "corridors" in m]
        self.assertEqual(len(notes), 1, lines)
        self.assertIn("Autobahn 1/1", notes[0])
        self.assertNotIn("FAIL", {lv for lv, _ in lines})


class BuildTest(unittest.TestCase):
    """build() mit Synthetikdaten: weder echte Interims noch echte web/data-Dateien (F10)."""

    def test_build_writes_the_contract(self):
        x, y = centre(GRID.index(4, 4))
        owner = [0] * GRID.size
        world = {"grid": GRID.to_dict(), "projection": {}, "owner": owner, "county": [0] * GRID.size,
                 "counties": ["DE111"], "state_abbr": ["BW"]}
        yy = centre(GRID.index(0, 5))[1]
        payloads = {
            "natural_earth_roads": {"vintage": "NE", "data": {"roads": [
                {"type": "Major Highway", "name": "A7", "expressway": 1, "scalerank": 3, "lines": [[(1.0, yy), (150.0, yy)]]}],
                "rail": [{"scalerank": 4, "category": 2, "lines": [[(1.0, yy), (150.0, yy)]]}]}},
            "ports_eu": {"vintage": "P", "data": {"year": 2025, "ports": [
                {"id": "A", "name": "Hafen", "tons": 1e6, "inward": 1.0, "outward": 2.0, "lon": x, "lat": y},
                {"id": "B", "name": "Ohne", "tons": 2e6, "inward": None, "outward": None, "lon": None, "lat": None}]}},
            "airports_eu": {"vintage": "F", "data": {"year": 2025, "airports": [
                {"id": "EDDM", "iata": "MUC", "name": "Munich Airport", "city": "Munich", "passengers": 43_366_310,
                 "passengers_prev": 41_535_931, "cargo_t": 340714.7, "lon": x + 20, "lat": y}]}},
        }
        written = {}
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "cities.json").write_text(json.dumps([{"id": "DE007M", "counties": ["DE111"]}]))
            with mock.patch.object(infra, "WEB_DATA", Path(tmp)), \
                    mock.patch.object(infra, "MapProjection", lambda **_kw: IdentityProj()), \
                    mock.patch.object(infra, "load_interim", lambda n: world if n == "_world" else
                                      payloads[n]["data"] if n != "gisco_countries" else {"countries": []}), \
                    mock.patch.object(infra, "load_interim_payload", lambda n: payloads[n]), \
                    mock.patch.object(infra, "write_web", lambda name, doc: written.update({name: doc})), \
                    contextlib.redirect_stdout(io.StringIO()):
                infra.build()
        doc = written["infrastructure.json"]
        self.assertEqual(doc["sources"], ["natural_earth_roads", "ports_eu", "airports_eu"])
        self.assertEqual([c["id"] for c in doc["road_classes"]], ["autobahn", "major"])
        self.assertTrue(doc["roads"] and doc["rail"])
        self.assertEqual([p["id"] for p in doc["ports"]], ["A"])
        self.assertEqual(doc["ports"][0]["rank"], 2)
        self.assertEqual([p["id"] for p in doc["ports_unmapped"]], ["B"])
        self.assertEqual((doc["airports"][0]["hub"], doc["airports"][0]["name"], doc["airports"][0]["city"]),
                         ("L", "Flughafen München", "München"))
        for text in doc["rules"].values():
            self.assertNotRegex(text, r"Interstate|USACE|FAA|short tons|enplanement")


def write_world(web, owner=None):
    owner = owner if owner is not None else [0] * GRID.size
    (web / "world.json").write_text(json.dumps({
        "grid": GRID.to_dict(), "owner": owner, "counties": [{"geoid": "DE111", "name": "A"}]}))
    (web / "cities.json").write_text(json.dumps([{"id": "DE007M"}]))


def good_doc():
    a = GRID.index(3, 3)
    b = GRID.neighbours(a)[0]
    x, y = centre(a)
    return {
        "version": 1, "vintage": {"roads": "v"}, "sources": ["natural_earth_roads"],
        "road_classes": infra.ROAD_CLASSES, "rail_tiers": infra.RAIL_TIERS, "hubs": infra.HUBS,
        "roads": [[min(a, b), max(a, b), 0, "A 1"]], "rail": [[min(a, b), max(a, b), 1]],
        "ports": [{"id": "1", "name": "P", "tons": 5, "inward": 3, "outward": None, "rank": 1,
                   "x": x, "y": y, "cell": a, "county": "DE111", "cbsa": "DE007M"}],
        "ports_unmapped": [{"id": "2", "name": "Lübeck", "tons": 15_817_000.0, "rank": 2, "reason": "no_coordinate"}],
        "airports": [{"id": "AAA", "hub": "L", "passengers": 10, "passengers_prev": None, "cargo_t": None,
                      "x": x + 3, "y": y, "cell": a, "county": None, "cbsa": None}],
    }


class CheckTest(unittest.TestCase):
    def run_check(self, doc, owner=None):
        with tempfile.TemporaryDirectory() as tmp:
            web = Path(tmp)
            write_world(web, owner)
            if doc is not None:
                (web / "infrastructure.json").write_text(json.dumps(doc))
            return infra.check(web)

    def levels(self, lines):
        return {lv for lv, _ in lines}

    def test_missing_file_is_a_note(self):
        lines = self.run_check(None)
        self.assertEqual(self.levels(lines), {"NOTE"})

    def test_good_file_passes(self):
        lines = self.run_check(good_doc())
        self.assertNotIn("FAIL", self.levels(lines), lines)
        self.assertIn("PASS", self.levels(lines))

    def test_violations_fail(self):
        def non_neighbour(d):
            d["roads"][0][1] = d["roads"][0][0] + 5

        def dup(d):
            d["rail"].append(list(d["rail"][0]))

        def water_site(d):
            d["ports"][0]["cell"] = 0

        def bad_cbsa(d):
            d["airports"][0]["cbsa"] = "99999"

        def missing_key(d):
            del d["airports"]

        def no_unmapped_list(d):
            del d["ports_unmapped"]

        def unknown_hub(d):
            d["airports"][0]["hub"] = "X"

        owner = [0] * GRID.size
        owner[0] = -1
        for change in (non_neighbour, dup, water_site, bad_cbsa, missing_key, no_unmapped_list, unknown_hub):
            doc = good_doc()
            change(doc)
            with self.subTest(change.__name__):
                self.assertIn("FAIL", self.levels(self.run_check(doc, owner)))

    def test_link_into_foreign_land_fails(self):
        doc = good_doc()
        owner = [0] * GRID.size
        owner[doc["roads"][0][1]] = -2
        self.assertIn("FAIL", self.levels(self.run_check(doc, owner)))

    def test_links_with_a_water_end_are_counted_as_note(self):
        doc = good_doc()
        owner = [0] * GRID.size
        a, b = doc["roads"][0][:2]
        owner[b] = -1
        lines = self.run_check(doc, owner)
        notes = [m for lv, m in lines if lv == "NOTE" and "Wasser-Ende" in m]
        self.assertEqual(len(notes), 1, lines)
        self.assertIn("roads 1 (1 Sackgasse", notes[0])
        self.assertIn("rail 1 (1 Sackgasse", notes[0])
        owner[b] = 0
        notes = [m for lv, m in self.run_check(doc, owner) if lv == "NOTE" and "Wasser-Ende" in m]
        self.assertEqual(notes, ["infrastructure.json Verbindungen mit Wasser-Ende: roads 0, rail 0"])

    def test_unmapped_ports_are_reported_as_note(self):
        lines = self.run_check(good_doc())
        notes = [m for lv, m in lines if lv == "NOTE" and "not on the map" in m]
        self.assertEqual(len(notes), 1, lines)
        self.assertIn("1 of 2 sea ports", notes[0])
        self.assertIn("Lübeck 15,8 Mio. t", notes[0])
        self.assertIn("1 without coordinate, 0 without a land hex", notes[0])

    def test_german_tonnes(self):
        self.assertEqual([infra._de_t(v) for v in (15_817_000.0, 190_000.0, 33_000.0, 0.0, None, 1_234_567.0)],
                         ["15,8 Mio. t", "190 Tsd. t", "33 Tsd. t", "0 t", "–", "1,2 Mio. t"])


if __name__ == "__main__":
    unittest.main()
