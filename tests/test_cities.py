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


if __name__ == "__main__":
    unittest.main()
