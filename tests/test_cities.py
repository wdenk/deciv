"""cities.py: Metropolregionen und Kreisbanner, Namen, Position, Zellen, Ränge, Bau und Builder-Prüfung."""

import dataclasses
import unittest
from unittest import mock

from pipeline.build import cities
from pipeline.core import profile


class DisplayNameTest(unittest.TestCase):
    def test_display_name(self):
        self.assertEqual(cities.display_name("Frankfurt am Main, Stadt"), "Frankfurt am Main")
        self.assertEqual(cities.display_name("Halle (Saale), Stadt"), "Halle (Saale)")

    def test_suffixes_of_the_lau_file(self):
        for lau, want in [("Stuttgart, Landeshauptstadt", "Stuttgart"), ("Berlin, Stadt", "Berlin"),
                          ("Weilheim i.OB, St", "Weilheim i.OB"), ("Neumarkt i.d.OPf., GKSt", "Neumarkt i.d.OPf."),
                          ("Wittenberg, Lutherstadt", "Wittenberg"), ("Kühlungsborn, Ostseebad, Stadt", "Kühlungsborn"),
                          ("Seebad , Stadt", "Seebad"), ("Weiden i.d.OPf.", "Weiden i.d.OPf."),
                          ("Herxheim bei Landau/ Pfalz", "Herxheim bei Landau/Pfalz"), ("  Lindau  (Bodensee) ", "Lindau (Bodensee)")]:
            self.assertEqual(cities.display_name(lau), want, lau)

    def test_base_name_for_matching(self):
        for name, want in [("Weilheim i.OB", "weilheim"), ("Neustadt b.Coburg", "neustadt"),
                           ("Limburg a. d. Lahn", "limburg"), ("Vilshofen an der Donau", "vilshofen"),
                           ("Weilheim in Oberbayern", "weilheim"), ("Lüchow (Wendland)", "lüchow"),
                           ("Cottbus/Chóśebuz", "cottbus"), ("St. Wendel", "sankt wendel"), ("Sankt Wendel", "sankt wendel"),
                           ("Bad Neustadt a.d.Saale", "bad neustadt"), ("Frankfurt am Main", "frankfurt"),
                           ("Großenhain", "grossenhain")]:
            self.assertEqual(cities.base_name(name), want, name)

    def test_norm_keeps_qualifiers(self):
        self.assertEqual(cities.norm("Frankfurt (Oder)"), "frankfurt (oder)")
        self.assertEqual(cities.norm("St. Wendel"), cities.norm("Sankt  Wendel"))
        self.assertEqual(cities.norm("Herxheim bei Landau/ Pfalz"), cities.norm("Herxheim bei Landau/Pfalz"))


class CountyNameTest(unittest.TestCase):
    """Korrekturrunde 1: Kreisname, Kreisart und Bannername der Kreisbanner (GISCO-Muster des echten Datensatzes)."""

    def test_clean_county_name(self):
        for gisco, want in [("Passau, Landkreis", "Passau"), ("Passau, Kreisfreie Stadt", "Passau"),
                            ("Baden-Baden, Stadtkreis", "Baden-Baden"), ("Friesland (DE)", "Friesland"),
                            ("Prignitz", "Prignitz"), ("Weiden i. d. Opf, Kreisfreie Stadt", "Weiden i. d. Opf"),
                            ("Kempten (Allgäu), Kreisfreie Stadt", "Kempten (Allgäu)"), ("Rotenburg (Wümme)", "Rotenburg (Wümme)"),
                            ("Landkreis Rostock", "Landkreis Rostock"), ("Rhein-Sieg-Kreis", "Rhein-Sieg-Kreis")]:
            self.assertEqual(cities.clean_county_name(gisco), want, gisco)

    def test_kind_by_name_and_by_count(self):
        self.assertEqual(cities.kind_by_name("Passau, Kreisfreie Stadt"), "kreisfrei")
        self.assertEqual(cities.kind_by_name("Baden-Baden, Stadtkreis"), "kreisfrei")
        self.assertEqual(cities.kind_by_name("Passau, Landkreis"), "landkreis")
        self.assertEqual(cities.kind_by_name("Prignitz"), "landkreis")
        self.assertEqual(cities.kind_by_count(1), "kreisfrei")
        self.assertEqual(cities.kind_by_count(38), "landkreis")

    def test_has_genus(self):
        for name in ("Rhein-Sieg-Kreis", "Region Hannover", "Städteregion Aachen", "Regionalverband Saarbrücken",
                     "Landkreis Rostock", "Märkischer Kreis", "Eifelkreis Bitburg-Prüm", "Ostalbkreis"):
            self.assertTrue(cities.has_genus(name), name)
        for name in ("Prignitz", "Passau", "Friesland", "Rotenburg (Wümme)"):
            self.assertFalse(cities.has_genus(name), name)

    def test_full_name(self):
        self.assertEqual(cities.full_name("Prignitz", "landkreis"), "Landkreis Prignitz")
        self.assertEqual(cities.full_name("Passau", "kreisfrei"), "Kreisfreie Stadt Passau")
        self.assertEqual(cities.full_name("Rhein-Sieg-Kreis", "landkreis"), "Rhein-Sieg-Kreis")
        self.assertEqual(cities.full_name("Region Hannover", "landkreis"), "Region Hannover")

    def banner(self, id, place, county_name, kind):
        return {"id": id, "metro": False, "name": None, "place": place, "county_name": county_name, "county_kind": kind}

    def test_banner_names_and_collisions(self):
        cs = [{"id": "DE003M", "metro": True, "name": "Kassel", "place": "Kassel", "county_name": None, "county_kind": None},
              self.banner("DE222", "Passau", "Passau", "kreisfrei"),
              self.banner("DE228", "Vilshofen an der Donau", "Passau", "landkreis"),
              self.banner("DE734", "Baunatal", "Kassel", "landkreis"),  # collides with a metro name
              self.banner("DE92X", "Wittenberge", "Prignitz", "landkreis"),
              self.banner("DEA2C", "Troisdorf", "Rhein-Sieg-Kreis", "landkreis"),
              self.banner("DE80K", "Güstrow", "Landkreis Rostock", "landkreis")]
        cities.banner_names(cs)
        self.assertEqual([c["name"] for c in cs],
                         ["Kassel", "Passau", "Lkr. Passau", "Lkr. Kassel", "Prignitz", "Rhein-Sieg-Kreis", "Landkreis Rostock"])

    def test_spell_one_form_for_abbreviations(self):
        # P10d: nach jedem Abkürzungspunkt ein Leerzeichen, gleich aus welcher Quelle (LAU „i.d.OPf.“, GISCO „a.d. Donau“)
        for raw, want in (("Weiden i.d.OPf.", "Weiden i. d. OPf."), ("Dillingen a.d. Donau", "Dillingen a. d. Donau"),
                          ("Neustadt b.Coburg", "Neustadt b. Coburg"), ("Mühldorf a. Inn", "Mühldorf a. Inn"),
                          ("Lkr. Passau", "Lkr. Passau"), ("St. Wendel", "St. Wendel"), ("Frankfurt (Oder)", "Frankfurt (Oder)"),
                          ("Neumarkt i. d. OPf.", "Neumarkt i. d. OPf.")):
            self.assertEqual(cities.spell(raw), want, raw)

    def test_county_display_name_one_rule_for_banner_and_table(self):
        # kreisfreie Stadt mit genau einer Gemeinde: amtlicher LAU-Name; GISCO schreibt Weiden „i. d. Opf“
        self.assertEqual(cities.county_display_name("Weiden i. d. Opf, Kreisfreie Stadt", ["Weiden i.d.OPf."]),
                         "Weiden i. d. OPf.")
        # Zweitname nach "/" entfällt, wenn GISCO nur den Teil davor führt (wie place_of)
        self.assertEqual(cities.county_display_name("Cottbus, Kreisfreie Stadt", ["Cottbus/Chóśebuz, Stadt"]), "Cottbus")
        self.assertEqual(cities.county_display_name("Dillingen a.d. Donau, Landkreis", ["Dillingen a.d.Donau, GKSt", "X"]),
                         "Dillingen a. d. Donau")
        self.assertEqual(cities.county_display_name("Passau, Landkreis", []), "Passau")
        self.assertEqual(cities.county_display_name("Erfurt, Kreisfreie Stadt", []), "Erfurt")  # ohne LAU: GISCO

    def test_bracket_suffix_dropped_while_the_stem_stays_unique(self):
        # P10d: „Oldenburg (Oldenburg)“ → „Oldenburg“; „Frankfurt (Oder)“ bleibt neben „Frankfurt am Main“
        cs = [{"id": "DE520M", "metro": True, "name": "Oldenburg (Oldenburg)", "place": "Oldenburg (Oldenburg)",
               "county_name": None, "county_kind": None},
              {"id": "DE005M", "metro": True, "name": "Frankfurt am Main", "place": "Frankfurt am Main",
               "county_name": None, "county_kind": None},
              self.banner("DE403", "Frankfurt (Oder)", "Frankfurt (Oder)", "kreisfrei"),
              self.banner("DE927", "Nienburg (Weser)", "Nienburg (Weser)", "landkreis"),
              self.banner("DE273", "Kempten (Allgäu)", "Kempten (Allgäu)", "kreisfrei")]
        cities.banner_names(cs)
        self.assertEqual([c["name"] for c in cs], ["Oldenburg", "Frankfurt am Main", "Frankfurt (Oder)", "Nienburg", "Kempten"])

    def test_banner_names_unique_or_error(self):
        cs = [self.banner("DE001", "Adorf", "Adorf", "kreisfrei"), self.banner("DE002", "Adorf", "Adorf", "kreisfrei")]
        with self.assertRaises(ValueError):
            cities.banner_names(cs)


class StateCapitalTest(unittest.TestCase):
    """P10d: die 16 Landeshauptstädte im Profil (NUTS-3-Code des Kreises und Ortsname), state_capital je Stadt."""

    def test_profile_lists_sixteen_one_per_land(self):
        caps = profile.DE.state_capitals
        self.assertEqual(len(caps), 16)
        self.assertEqual(sorted(g[:3] for g, _ in caps),
                         ["DE1", "DE2", "DE3", "DE4", "DE5", "DE6", "DE7", "DE8", "DE9", "DEA", "DEB", "DEC", "DED", "DEE",
                          "DEF", "DEG"])
        self.assertIn(("DE300", "Berlin"), caps)
        self.assertIn(("DE929", "Hannover"), caps)  # Region Hannover: der Kreis, in dem die Stadt liegt

    def test_match_against_the_gemeinden(self):
        gem = {"DE929": ["Hannover, Landeshauptstadt", "Laatzen, Stadt"], "DE423": ["Potsdam, Stadt"],
               "DE111": ["Stuttgart, Landeshauptstadt"]}
        self.assertEqual(cities.state_capital_problems((("DE929", "Hannover"), ("DE423", "Potsdam")), gem), [])
        self.assertEqual(cities.state_capital_problems((("DE111", "Hannover"),), gem),
                         ["DE111 Hannover: 0 Gemeinden dieses Namens im Kreis"])
        self.assertEqual(cities.state_capital_problems((("DE999", "Kiel"),), gem), ["DE999 Kiel: 0 Gemeinden dieses Namens im Kreis"])

    def test_flag_on_the_city_named_after_the_capital(self):
        caps = (("DE300", "Berlin"), ("DE423", "Potsdam"), ("DE929", "Hannover"), ("DE212", "München"))
        cs = [{"id": "DE001MC", "name": "Berlin", "metro": True, "counties": ["DE300", "DE423", "DE40A"]},
              {"id": "DE013M", "name": "Hannover", "metro": True, "counties": ["DE929", "DE922"]},
              {"id": "DE038M", "name": "Ruhrgebiet", "metro": True, "counties": ["DEA11"]},
              {"id": "DE212", "name": "München", "metro": False, "counties": ["DE212"]},
              {"id": "DE21H", "name": "Lkr. München", "metro": False, "counties": ["DE21H"]}]
        cities.mark_state_capitals(cs, caps)
        self.assertEqual([c["state_capital"] for c in cs], [True, True, False, True, False])
        # Potsdam liegt in der Metropolregion Berlin, die nach Berlin heißt: keine eigene Markierung


class MembersTest(unittest.TestCase):
    def test_members_cover_all_counties_once(self):
        metros = {"DE001MC": {"name": "Berlin", "members": ["DE300"]}, "DE032M": {"name": "Erfurt", "members": ["DEG01", "DEG0T"]}}
        m = cities.city_members(metros, ["DE300", "DEG01", "DEG0T", "DEG0R"])
        self.assertEqual(set(m), {"DE001MC", "DE032M", "DEG0R"})
        self.assertEqual(m["DEG0R"], {"metro": False, "name": None, "members": ["DEG0R"]})
        self.assertEqual(m["DE032M"], {"metro": True, "name": "Erfurt", "members": ["DEG01", "DEG0T"]})

    def test_member_in_two_metros_raises(self):
        with self.assertRaises(ValueError):
            cities.city_members({"A": {"name": "a", "members": ["DE111"]}, "B": {"name": "b", "members": ["DE111"]}}, ["DE111"])

    def test_no_county_banners_in_metro_only_profile(self):
        p = dataclasses.replace(profile.DE, county_banners=False)
        with mock.patch.object(profile, "get", return_value=p):
            m = cities.city_members({"DE032M": {"name": "Erfurt", "members": ["DEG01"]}}, ["DEG01", "DEG0R"])
        self.assertEqual(set(m), {"DE032M"})

    def test_select_metros(self):
        metros = {"CH003M": {"name": "Basel", "members": ["DE139"]},
                  "DE001MC": {"name": "Berlin", "members": ["DE300"]},
                  "DE999M": {"name": "Nirgendwo", "members": ["DE300", "DEZZZ"]}}
        kept, dropped = cities.select_metros(metros, ["DE139", "DE300"])
        self.assertEqual(set(kept), {"DE001MC"})
        self.assertEqual(sorted(i for i, _ in dropped), ["CH003M", "DE999M"])
        why = dict(dropped)
        self.assertIn("außerhalb", why["CH003M"])
        self.assertIn("DEZZZ", why["DE999M"])

    def test_city_of_county(self):
        self.assertEqual(cities.city_of_county([{"id": "DE032M", "counties": ["DEG01", "DEG0T"]}, {"id": "DEG0R", "counties": ["DEG0R"]}]),
                         {"DEG01": "DE032M", "DEG0T": "DE032M", "DEG0R": "DEG0R"})

    def test_city_of_county_rejects_a_county_twice(self):
        with self.assertRaises(ValueError):
            cities.city_of_county([{"id": "A", "counties": ["DE111"]}, {"id": "B", "counties": ["DE111"]}])


class FootprintTest(unittest.TestCase):
    def test_majority_of_samples(self):
        world = {
            "owner": [0, 0, 0, -1],
            "counties": ["01001", "01003", "01005"],
            # cell 0: 4 of 7 in city A → A; cell 1: 3 A + 3 B + 1 none → nobody; cell 2: all B; cell 3: water
            "county_samples": [[0, 0, 1, 1, -1, 0, 0], [0, 0, 0, 2, 2, 2, -1], [2] * 7, []],
        }
        members = {"A": ["01001", "01003"], "B": ["01005"]}
        # samples in 01001 or 01003 count for A: cell 0 has 6, cell 1 has 3
        self.assertEqual(cities.footprints(world, members), {"A": {0}, "B": {2}})

    def test_water_cell_never_in_footprint(self):
        world = {"owner": [-1], "counties": ["01001"], "county_samples": [[0] * 7]}
        self.assertEqual(cities.footprints(world, {"A": ["01001"]}), {})


class RanksTest(unittest.TestCase):
    def city(self, id, pop, gdp, growth, food):
        return {"id": id, "population": pop, "gdp": gdp, "growth": growth,
                "yields": {"food": food, "production": 1, "gold": gdp, "science": None, "culture": 1}}

    def test_ranks_and_peers(self):
        cs = [self.city("A", 1000, 100.0, 0.01, 5), self.city("B", 500, 100.0, None, 9),
              self.city("C", 450, None, 0.05, 1), self.city("D", 100, 1.0, 0.02, 1)]
        cities.add_ranks(cs)
        r = {c["id"]: c["ranks"] for c in cs}
        self.assertEqual([r[i]["population"] for i in "ABCD"], [1, 2, 3, 4])
        self.assertEqual([r[i]["gdp_per_capita"] for i in "ABCD"], [2, 1, None, 3])
        self.assertEqual([r[i]["growth"] for i in "ABCD"], [3, None, 1, 2])
        self.assertEqual([r[i]["food"] for i in "ABCD"], [2, 1, 3, 4])  # tie C/D keeps population order
        self.assertIsNone(r["A"]["science"])
        self.assertEqual(set(r["A"]), set(cities.RANK_KEYS))
        self.assertEqual(cs[1]["peers"][:2], ["C", "A"])  # by ratio: 450/500 is closer than 1000/500
        self.assertTrue(all(c["id"] not in c["peers"] and len(c["peers"]) == 3 for c in cs))

    def test_rank_keys_follow_the_yield_definitions(self):
        self.assertEqual(cities.RANK_KEYS, ["population", "gdp", "gdp_per_capita", "growth",
                                            "food", "production", "gold", "science", "culture"])


# --- position: largest place, GeoNames, URAU, county centre ---------------------------------------------------
# Four counties side by side along 48° N (lon/lat boxes); a fifth and sixth only for the fallbacks.
BOXES = {"DE111": (9.0, 48.0, 9.2, 48.2), "DE112": (9.2, 48.0, 9.6, 48.2), "DE113": (9.6, 48.0, 9.8, 48.2),
         "DE114": (9.8, 48.0, 10.0, 48.2), "DE115": (10.0, 48.0, 10.2, 48.2), "DE116": (10.2, 48.0, 10.4, 48.2)}
# GISCO names in the forms of the real file: ", Kreisfreie Stadt", ", Landkreis", plain name
GISCO_NAMES = {"DE111": "Aastadt, Kreisfreie Stadt", "DE112": "Bedorfer Kreis", "DE113": "Dedorfer Land",
               "DE114": "Eheim, Landkreis", "DE115": "Fstadt, Kreisfreie Stadt", "DE116": "Fstadt, Landkreis"}
POP = {"DE111": 700_000, "DE112": 300_000, "DE113": 100_000, "DE114": 200_000, "DE115": 30_000, "DE116": 60_000}


def rect(box):
    x0, y0, x1, y1 = box
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]


def gisco():
    return {"nuts_version": 2024,
            "states": [{"fips": "DE1", "abbr": "BW", "name": "Baden-Württemberg", "rings": [rect((9.0, 48.0, 10.4, 48.2))]}],
            "counties": [{"geoid": g, "name": GISCO_NAMES[g], "state_fips": "DE1", "rings": [rect(b)],
                          "lon": (b[0] + b[2]) / 2, "lat": (b[1] + b[3]) / 2} for g, b in BOXES.items()]}


def lau():
    gem = [("08111000", "Aastadt, Landeshauptstadt", "DE111", 600_000),
           ("08112001", "Bedorf, Stadt", "DE112", 90_000), ("08112002", "Cehausen", "DE112", 30_000),
           ("08113001", "Dedorf/Dedno, Stadt", "DE113", 40_000), ("08113002", "Klein Dedorf", "DE113", 2_000),
           ("08114001", "Eheim, Stadt", "DE114", 70_000), ("08115001", "Fstadt, Stadt", "DE115", 20_000),
           ("08116001", "Gdorf", "DE116", 10_000), ("08116002", "Hdorf", "DE116", 5_000)]
    return {"gemeinden": [{"ags": a, "name": n, "nuts3": g, "population": p, "area_km2": 10.0, "city_id": None}
                          for a, n, g, p in gem],
            "kreise": {a[:5]: g for a, _, g, _ in gem}}


def geonames():
    return {"cities": [{"name": "Bedorf", "asciiname": "Bedorf", "lon": 9.4, "lat": 48.1, "population": 90_000},
                       {"name": "Bedorf", "asciiname": "Bedorf", "lon": 9.1, "lat": 48.05, "population": 5_000},  # in DE111
                       {"name": "Fstadt", "asciiname": "Fstadt", "lon": 9.1, "lat": 48.15, "population": 20_000}],  # wrong county
            "postal": [{"plz": "70001", "ort": "Aastadt", "kreis_ags": "08111", "lon": 9.10, "lat": 48.10},
                       {"plz": "70002", "ort": "Aastadt", "kreis_ags": "08111", "lon": 9.12, "lat": 48.12},
                       {"plz": "70003", "ort": "Agentur für Arbeit Aastadt", "kreis_ags": "08111", "lon": 9.5, "lat": 48.5},
                       {"plz": "70999", "ort": "Bedorf", "kreis_ags": "08999", "lon": 5.0, "lat": 5.0},  # same name, other Kreis
                       {"plz": "71001", "ort": "Dedorf", "kreis_ags": "08113", "lon": 9.70, "lat": 48.10},
                       {"plz": "71002", "ort": "Klein Dedorf", "kreis_ags": "08113", "lon": 9.75, "lat": 48.15}]}


def urau():
    return {"cities": [{"urau_code": "DE900C", "name": "Eheim", "nuts3": "DE114", "lon": 9.9, "lat": 48.1},
                       {"urau_code": "DE901C", "name": "Gdorf", "nuts3": "DE111", "lon": 9.0, "lat": 48.0}]}


class PlaceTest(unittest.TestCase):
    def setUp(self):
        self.idx = cities.PlaceIndex(lau(), geonames(), urau(), gisco())

    def place(self, members):
        return self.idx.place_of(members, POP)

    def test_postal_rows_of_the_kreis_are_averaged(self):
        lon, lat, name, src = self.place(["DE111", "DE112"])  # a metro: the largest place of its members
        self.assertEqual((name, src), ("Aastadt", "geonames"))
        self.assertAlmostEqual(lon, 9.11)
        self.assertAlmostEqual(lat, 48.11)

    def test_geonames_city_must_lie_in_a_member_county(self):
        # the postal "Bedorf" sits in another Kreis, a GeoNames "Bedorf" lies in DE111: only the one in DE112 counts
        self.assertEqual(self.place(["DE112"]), (9.4, 48.1, "Bedorf", "geonames"))

    def test_second_name_after_slash_dropped_when_geonames_knows_the_first(self):
        self.assertEqual(self.place(["DE113"]), (9.7, 48.1, "Dedorf", "geonames"))

    def test_urau_then_county_centre(self):
        self.assertEqual(self.place(["DE114"]), (9.9, 48.1, "Eheim", "urau"))
        # Fstadt: GeoNames point outside the county, no URAU → centre of the most populous member county
        self.assertEqual(self.place(["DE115"]), (10.1, 48.1, "Fstadt", "kreismitte"))
        lon, lat, name, src = self.place(["DE115", "DE116"])
        self.assertEqual((round(lon, 6), round(lat, 6), name, src), (10.3, 48.1, "Fstadt", "kreismitte"))

    def test_urau_only_inside_the_members(self):
        self.assertEqual(self.place(["DE116"])[3], "kreismitte")  # URAU Gdorf is coded DE111

    def test_base_name_match_with_most_rows(self):
        lau_ = {"gemeinden": [{"ags": "09190150", "name": "Weilheim i.OB, St", "nuts3": "DE21N", "population": 23_000,
                               "area_km2": 1.0, "city_id": None}], "kreise": {"09190": "DE21N"}}
        geo = {"cities": [], "postal": [
            {"plz": "82362", "ort": "Weilheim in Oberbayern", "kreis_ags": "09190", "lon": 11.1, "lat": 47.8},
            {"plz": "82363", "ort": "Weilheim in Oberbayern", "kreis_ags": "09190", "lon": 11.2, "lat": 47.9},
            {"plz": "82364", "ort": "Weilheim (Ort)", "kreis_ags": "09190", "lon": 12.0, "lat": 48.0},
            {"plz": "82365", "ort": "Polizeidirektion Weilheim", "kreis_ags": "09190", "lon": 13.0, "lat": 49.0}]}
        idx = cities.PlaceIndex(lau_, geo, {"cities": []}, {"counties": []})
        lon, lat, name, src = idx.place_of(["DE21N"], {})
        self.assertEqual((round(lon, 6), round(lat, 6), name, src), (11.15, 47.85, "Weilheim i.OB", "geonames"))

    def test_hyphenated_merger_falls_back_to_its_first_part(self):
        lau_ = {"gemeinden": [{"ags": "14521035", "name": "Aue-Bad Schlema, Stadt", "nuts3": "DED42", "population": 19_000,
                               "area_km2": 1.0, "city_id": None}], "kreise": {"14521": "DED42"}}
        geo = {"cities": [], "postal": [{"plz": "08280", "ort": "Aue", "kreis_ags": "14521", "lon": 12.7, "lat": 50.6}]}
        idx = cities.PlaceIndex(lau_, geo, {"cities": []}, {"counties": []})
        self.assertEqual(idx.place_of(["DED42"], {}), (12.7, 50.6, "Aue-Bad Schlema", "geonames"))


# --- banner cells ----------------------------------------------------------------------------------------------
class AssignCellsTest(unittest.TestCase):
    """Grid 4×3 (cells 0–11, row 1 = 4–7); cell 3 is water; DE111 owns every land hex but 10 and 11 (DE114);
    DE112 and DE113 own no hex: cell 5 samples both, cell 6 samples DE112."""

    def setUp(self):
        from pipeline.core.hexgrid import HexGrid

        self.grid = HexGrid(8.0, 4, 3)
        county = [0] * 12
        county[3], county[10], county[11] = -1, 3, 3
        samples = [[k] * 7 if k >= 0 else [] for k in county]
        samples[5] = [0, 0, 1, 2, 0, 0, 0]
        samples[6] = [0, 1, 0, 0, 0, 0, 0]
        owner = [0] * 12
        owner[3] = -1
        self.world = {"owner": owner, "county": county, "county_samples": samples,
                      "counties": ["DE111", "DE112", "DE113", "DE114"]}

    def city(self, name, county, cell, pop):
        x, y = self.grid.center(*self.grid.col_row(cell))
        return {"id": county, "name": name, "counties": [county], "x": x, "y": y, "population": pop}

    def test_free_place_hex_then_own_samples_then_shared(self):
        cs = [self.city("A", "DE111", 5, 900), self.city("B", "DE112", 5, 500), self.city("C", "DE113", 5, 400),
              self.city("D", "DE114", 3, 300)]
        rep = cities.assign_cells(cs, self.world, self.grid)
        self.assertEqual([c["cell"] for c in cs], [5, 6, 5, 11])
        self.assertEqual(rep["shared"], {5: ["A", "C"]})
        self.assertEqual(sorted(rep["foreign"]), ["B", "C"])  # banners on a hex of another county
        self.assertEqual(rep["moved"], ["B", "D"])  # not on the hex of their place

    def test_taken_place_hex_moves_to_a_free_hex_of_the_county(self):
        cs = [self.city("A", "DE111", 9, 900), self.city("A2", "DE111", 9, 800)]
        rep = cities.assign_cells(cs, self.world, self.grid)
        self.assertEqual(cs[0]["cell"], 9)
        self.assertIn(cs[1]["cell"], self.grid.neighbours(9))
        self.assertEqual(self.world["county"][cs[1]["cell"]], 0)
        self.assertEqual(rep["shared"], {})


# --- synthetic build --------------------------------------------------------------------------------------------
def jobs(total):
    # Eurostat for German NUTS 3: J, M_N and R-U are not published; B-E is suppressed in DE113 (derived)
    return {"TOTAL": total, "A": total // 50, "B-E": total // 5, "C": total // 6, "F": total // 20,
            "G-J": total // 4, "J": None, "K-N": total // 5, "M_N": None,
            "O-U": total - total // 50 - total // 5 - total // 20 - total // 4 - total // 5, "R-U": None}


def nuts_stats():
    def rec(level, pop, name):
        j = jobs(pop // 2)
        return {"level": level, "name": name, "population": pop, "pop_65plus": pop // 5, "area_km2": 300.0,
                "pop_change": 1.0, "gdp": pop * 40_000.0, "gdp_per_capita": 40_000.0, "employed": j["TOTAL"],
                "nights": pop, "tertiary": None, "unemployment": None, "poverty": None, "rd": None,
                "life_expectancy": None, "jobs": j}
    regions = {g: rec(3, p, f"Kreis {g}") for g, p in POP.items()}
    regions["DE113"]["jobs"]["B-E"] = None
    total = sum(POP.values())
    regions["DE1"] = rec(1, total, "Baden-Württemberg")
    regions["DE"] = rec(0, total, "Deutschland")
    for r in (regions["DE1"], regions["DE"]):
        r["jobs"].update({"J": 1000, "M_N": 2000, "R-U": 3000})
    years = {"population": 2025, "employment": 2023, "gdp": 2023, "area": 2026, "pop_change": 2024, "tourism": 2025,
             "tertiary": 2025, "unemployment": 2025, "poverty": 2025, "life_expectancy": 2024, "rd": 2023}
    return {"nuts_version": 2024, "years": years, "regions": regions}


def mini_world():
    from pipeline.core.geo import MapProjection, Shape
    from pipeline.core.hexgrid import HexGrid

    params = profile.DE.projection_params
    plane = MapProjection(0.0, 0.0, 0.0, "laea", params, 3035)
    corners = [plane.native(lon, lat) for lon in (9.0, 10.4) for lat in (48.0, 48.2)]
    margin = 8.0
    min_x, max_x = min(x for x, _ in corners), max(x for x, _ in corners)
    min_y, max_y = min(y for _, y in corners), max(y for _, y in corners)
    proj = MapProjection(min_x, max_y, margin, "laea", params, 3035)
    grid = HexGrid.covering(max_x - min_x + 2 * margin, max_y - min_y + 2 * margin, 8.0)
    geoids = sorted(BOXES)
    shapes = [Shape([rect(BOXES[g])]) for g in geoids]
    owner, county, samples = [], [], []
    for i in range(grid.size):
        lon, lat = proj.inverse(*grid.center(*grid.col_row(i)))
        k = next((j for j, s in enumerate(shapes) if s.contains(lon, lat)), -1)
        owner.append(0 if k >= 0 else -1)
        county.append(k)
        samples.append([k] * 7 if k >= 0 else [])
    n = grid.size
    return {"grid": grid.to_dict(), "projection": proj.to_dict(), "owner": owner, "county": county,
            "county_samples": samples, "states": ["DE1"], "state_abbr": ["BW"], "counties": geoids,
            "water": [0 if o >= 0 else 1 for o in owner], "cover": [0] * n,
            "pct": {k: [0] * n for k in ("forest", "crop", "pasture", "grass", "shrub", "wetland", "developed")}}


METROS = {"DE001MC": {"name": "Berlin", "members": ["DE111", "DE112"]}, "DE002M": {"name": "Eheim", "members": ["DE114"]},
          "CH003M": {"name": "Basel", "members": ["DE113"]}}


def write_interims():
    from pipeline.core import store

    store.save_interim("_world", mini_world())
    store.save_interim("gisco_nuts", gisco())
    store.save_interim("nuts_stats", nuts_stats(), vintage="Eurostat-Regionalstatistik: Bevölkerung 1.1.2025, "
                                                           "Erwerbstätige und BIP 2023")
    store.save_interim("eurostat_metro", {"metros": METROS})
    store.save_interim("eurostat_lau", lau())
    store.save_interim("geonames", geonames())
    store.save_interim("gisco_urau", urau())


class BuildSyntheticTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import contextlib
        import io
        import json
        import os
        import tempfile
        from pathlib import Path

        from pipeline.core import store

        # die Testwelt hat die echten Kreiscodes, aber erfundene Orte: eine Landeshauptstadt passend dazu (P10d)
        prof = dataclasses.replace(profile.DE, state_capitals=(("DE115", "Fstadt"),))
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, {profile.ENV: "de"}), \
                mock.patch.dict(profile.PROFILES, {"de": prof}), \
                mock.patch.object(store, "INTERIM", Path(tmp) / "interim"), \
                mock.patch.object(store, "WEB_DATA", Path(tmp) / "web"):
            write_interims()
            (Path(tmp) / "web").mkdir()
            (Path(tmp) / "web" / "world.json").write_text(json.dumps(
                {"counties": [{"geoid": g, "name": f"Kreis {g}"} for g in sorted(BOXES)], **{
                    k: v for k, v in mini_world().items() if k in ("grid", "owner", "county")}}))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                cities.build()
            cls.log = out.getvalue()
            cls.cities = json.loads((Path(tmp) / "web" / "cities.json").read_text())
            cls.nation = json.loads((Path(tmp) / "web" / "nation.json").read_text())
            cls.check = cities.check(Path(tmp) / "web")
        cls.by_id = {c["id"]: c for c in cls.cities}

    def test_metros_and_banners(self):
        self.assertEqual([c["id"] for c in self.cities], ["DE001MC", "DE002M", "DE113", "DE116", "DE115"])
        self.assertEqual([c["metro"] for c in self.cities], [True, True, False, False, False])
        self.assertNotIn("CH003M", self.by_id)  # foreign metro: its German county gets a banner
        self.assertIn("CH003M", self.log)
        self.assertEqual([c["capital"] for c in self.cities], [True, False, False, False, False])
        self.assertEqual([c["state_capital"] for c in self.cities], [False, False, False, False, True])

    def test_names_full_states(self):
        b = self.by_id["DE113"]
        self.assertEqual((b["name"], b["place"], b["full"], b["county_name"], b["county_kind"], b["counties"], b["states"]),
                         ("Dedorfer Land", "Dedorf", "Landkreis Dedorfer Land", "Dedorfer Land", "landkreis", ["DE113"], ["BW"]))
        k = self.by_id["DE115"]  # kreisfreie Stadt: named after the town
        self.assertEqual((k["name"], k["place"], k["full"], k["county_name"], k["county_kind"]),
                         ("Fstadt", "Fstadt", "Kreisfreie Stadt Fstadt", "Fstadt", "kreisfrei"))
        lk = self.by_id["DE116"]  # Landkreis of the same name: prefix
        self.assertEqual((lk["name"], lk["place"], lk["full"], lk["county_name"], lk["county_kind"]),
                         ("Lkr. Fstadt", "Gdorf", "Landkreis Fstadt", "Fstadt", "landkreis"))
        m = self.by_id["DE001MC"]  # metros unchanged, place = largest place
        self.assertEqual((m["name"], m["full"], m["counties"], m["place"], m["county_name"], m["county_kind"]),
                         ("Berlin", "Berlin (Metropolregion)", ["DE111", "DE112"], "Aastadt", None, None))
        self.assertEqual(len({c["name"] for c in self.cities}), len(self.cities))
        self.assertIn("Kreisart nach Name und Gemeindezahl gleich: 3 von 3", self.log)

    def test_position_and_place_source(self):
        self.assertEqual({c["id"]: c["place_source"] for c in self.cities},
                         {"DE001MC": "geonames", "DE002M": "urau", "DE113": "geonames", "DE116": "kreismitte",
                          "DE115": "kreismitte"})
        from pipeline.core.geo import MapProjection

        x, y = MapProjection(**mini_world()["projection"])(9.11, 48.11)
        self.assertEqual((self.by_id["DE001MC"]["x"], self.by_id["DE001MC"]["y"]), (round(x, 1), round(y, 1)))

    def test_cells_on_land_and_footprints(self):
        w = mini_world()
        for c in self.cities:
            self.assertGreaterEqual(w["owner"][c["cell"]], 0, c["id"])
            self.assertIn(c["cell"], c["footprint"])
        self.assertEqual(len({c["cell"] for c in self.cities}), len(self.cities))

    def test_economy(self):
        m = self.by_id["DE001MC"]
        self.assertEqual(m["population"], 1_000_000)
        self.assertEqual(m["gdp"], 4e10)
        self.assertEqual((m["employment_year"], m["gdp_year"]), (2023, 2023))
        for c in self.cities:
            self.assertIsNone(c["yields"]["science"])
            self.assertIsNone(c["yields"]["culture"])
            self.assertIsNone(c["growth"])
            self.assertIsNone(c["growth_years"])
            self.assertIsNone(c["pop_series"])
            self.assertIsNone(c["gdp_by_industry"])
            self.assertIsNone(c["sv_employed"])
        self.assertEqual(self.by_id["DE113"]["derived"], ["industry_other"])
        self.assertEqual(self.by_id["DE113"]["yields"]["production"], 50_000 // 5 + 50_000 // 20)

    def test_ranks_and_peers(self):
        self.assertEqual([c["ranks"]["population"] for c in self.cities], [1, 2, 3, 4, 5])
        self.assertTrue(all(c["ranks"]["science"] is None for c in self.cities))
        self.assertTrue(all(len(c["peers"]) == 4 for c in self.cities))

    def test_city_of_county_covers_every_county(self):
        self.assertEqual(set(cities.city_of_county(self.cities)), set(BOXES))

    def test_nation(self):
        n = self.nation
        self.assertEqual(n["year"], 2025)
        self.assertEqual(n["vintage"], "Eurostat-Regionalstatistik: Bevölkerung 1.1.2025, Erwerbstätige und BIP 2023")
        self.assertEqual(n["gdp_vintage"], "Eurostat nama_10r_3gdp, 2023")
        self.assertEqual(n["yields"][2]["unit"], "eur")
        self.assertEqual(sorted(n["industries"]), sorted(["agriculture", "manufacturing", "industry_other", "construction",
                                                          "trade_transport_ict", "finance_business", "public_other"]))
        self.assertEqual(n["gdp_industries"], {})
        self.assertEqual(n["nation"]["population"], sum(POP.values()))
        self.assertEqual(n["nation"]["yields"]["science"], 3000)  # J + M_N of the NUTS 0 row
        self.assertEqual(n["nation"]["yields"]["culture"], 3000)  # R-U
        self.assertIsNone(n["nation"]["growth"])

    def test_check_on_the_build(self):
        self.assertIn(("PASS", "6 Kreise, je genau einer Stadt zugeordnet"), self.check)
        self.assertIn(("NOTE", "2 Städte an der Kreismitte platziert (kein Ortstreffer): Lkr. Fstadt, Fstadt"), self.check)
        self.assertIn(("PASS", "5 Bannernamen, alle verschieden"), self.check)
        self.assertIn(("NOTE", "Science: 0 von 5 Städten mit Wert; Culture: 0 von 5 Städten mit Wert"), self.check)
        self.assertIn(("NOTE", "2 Metropolregionen, 3 Kreisbanner"), self.check)
        self.assertIn(("NOTE", "1 Städte mit state_capital (Landeshauptstadt): Fstadt"), self.check)
        self.assertFalse([m for lv, m in self.check if lv in ("FAIL", "WARN")], self.check)


# --- builder check --------------------------------------------------------------------------------------------
class CheckTest(unittest.TestCase):
    def run_check(self, cities_doc, world_counties=("DE111", "DE112", "DE113"), county=None, write_world=True):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            web = Path(tmp)
            if cities_doc is not None:
                (web / "cities.json").write_text(json.dumps(cities_doc))
            if write_world:
                (web / "world.json").write_text(json.dumps({
                    "counties": [{"geoid": g, "name": g} for g in world_counties],
                    "county": county if county is not None else list(range(len(world_counties)))}))
            return cities.check(web)

    def city(self, id, counties, metro=True, source="geonames", cell=0, science=None):
        return {"id": id, "name": id.lower(), "metro": metro, "counties": counties, "place_source": source, "cell": cell,
                "state_capital": False,
                "yields": {"food": 1, "production": 1, "gold": 1.0, "science": science, "culture": None}}

    def test_state_capital_must_be_boolean(self):
        a, b = self.city("DE001MC", ["DE111", "DE112"]), self.city("DE113", ["DE113"], False, cell=2)
        a["state_capital"] = True
        out = self.run_check([a, b])
        self.assertIn(("NOTE", "1 Städte mit state_capital (Landeshauptstadt): de001mc"), out)
        del b["state_capital"]
        self.assertTrue(any(lv == "FAIL" and "state_capital" in m for lv, m in self.run_check([a, b])))

    def test_missing_file_is_a_note(self):
        self.assertEqual(self.run_check(None), [("NOTE", "cities.json fehlt")])

    def test_every_county_exactly_once(self):
        out = self.run_check([self.city("DE001MC", ["DE111", "DE112"]), self.city("DE113", ["DE113"], False, cell=2)])
        self.assertIn(("PASS", "3 Kreise, je genau einer Stadt zugeordnet"), out)
        self.assertFalse([m for lv, m in out if lv in ("FAIL", "WARN")], out)

    def test_county_twice_or_in_no_city_fails(self):
        out = self.run_check([self.city("DE001MC", ["DE111", "DE112"]), self.city("DE002M", ["DE112", "DE999"])])
        fails = [m for lv, m in out if lv == "FAIL"]
        self.assertEqual(len(fails), 1, out)
        for code in ("DE113", "DE112", "DE999"):
            self.assertIn(code, fails[0])

    def test_no_banners_profile_allows_counties_without_city(self):
        p = dataclasses.replace(profile.DE, county_banners=False)
        with mock.patch.object(profile, "get", return_value=p):
            out = self.run_check([self.city("DE001MC", ["DE111", "DE112"])])
        self.assertFalse([m for lv, m in out if lv == "FAIL"], out)
        self.assertTrue(any(lv == "NOTE" and "DE113" in m for lv, m in out), out)

    def test_place_source_and_yield_notes(self):
        out = self.run_check([self.city("DE001MC", ["DE111", "DE112"], science=5),
                              self.city("DE113", ["DE113"], False, source="kreismitte", cell=2)])
        self.assertIn(("NOTE", "1 Städte an der Kreismitte platziert (kein Ortstreffer): de113"), out)
        self.assertIn(("NOTE", "Science: 1 von 2 Städten mit Wert; Culture: 0 von 2 Städten mit Wert"), out)
        bad = self.run_check([self.city("DE001MC", ["DE111", "DE112", "DE113"], source="irgendwo")])
        self.assertTrue(any(lv == "FAIL" and "place_source" in m for lv, m in bad), bad)

    def test_duplicate_names_and_bad_county_kind_fail(self):
        a, b = self.city("DE001MC", ["DE111", "DE112"]), self.city("DE113", ["DE113"], False, cell=2)
        b["name"] = a["name"]
        out = self.run_check([a, b])
        self.assertTrue(any(lv == "FAIL" and "Bannernamen" in m and a["name"] in m for lv, m in out), out)
        b["name"], b["county_kind"] = "anders", "stadt"
        out = self.run_check([a, b])
        self.assertTrue(any(lv == "FAIL" and "county_kind" in m for lv, m in out), out)

    def test_banner_on_a_hex_of_another_county_is_counted(self):
        out = self.run_check([self.city("DE001MC", ["DE111", "DE112"]), self.city("DE113", ["DE113"], False, cell=0)])
        self.assertIn(("NOTE", "1 Banner auf dem Hex eines anderen Kreises: de113"), out)


class SharedCellCheckTest(unittest.TestCase):
    """pipeline.check: a cell shared because a county banner's county has no hex of its own is a NOTE (P5b)."""

    def run_check(self, web, interim):
        import json
        import tempfile
        from pathlib import Path

        from pipeline import check

        with tempfile.TemporaryDirectory() as tmp:
            wd, idir = Path(tmp) / "web", Path(tmp) / "interim"
            wd.mkdir()
            idir.mkdir()
            for name, doc in web.items():
                (wd / name).write_text(json.dumps(doc))
            for name, doc in interim.items():
                (idir / f"{name}.json").write_text(json.dumps(doc))
            return check.run(wd, idir, quiet=True, builder_checks_=[])

    def dataset(self):
        try:  # discover -s tests puts tests/ on sys.path; "python -m unittest tests.test_cities" does not
            from test_check import dataset
        except ImportError:
            from tests.test_check import dataset
        web, interim = dataset()
        web["cities.json"][1]["cell"] = 0  # Small (county banner DE112) shares Big's cell
        web["cities.json"][1]["footprint"] = [0, 3, 4]
        return web, interim

    def test_banner_without_own_hex_is_a_note(self):
        web, interim = self.dataset()
        web["world.json"]["county"] = [0, 0, -1, 0, 0, -1]  # DE112 owns no hex
        rep = self.run_check(web, interim)
        warns = [m for lv, m in rep.lines if lv == "WARN"]
        self.assertFalse([m for m in warns if "more than one city" in m], warns)
        self.assertIn(("NOTE", "cells shared because a county banner's county has no hex of its own: 1 (Big+Small)"), rep.lines)
        self.assertIn(("PASS", "cells holding more than one city: 0"), rep.lines)

    def test_banner_with_own_hex_stays_a_warn(self):
        web, interim = self.dataset()
        rep = self.run_check(web, interim)
        self.assertIn(("WARN", "cells holding more than one city: 1 (Big+Small)"), rep.lines)


if __name__ == "__main__":
    unittest.main()
