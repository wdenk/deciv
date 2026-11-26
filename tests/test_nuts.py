import unittest

from pipeline.core import nuts


class NutsTest(unittest.TestCase):
    def test_abbr_table(self):
        self.assertEqual(list(nuts.NUTS1_ABBR.items()), [("DE1", "BW"), ("DE2", "BY"), ("DE3", "BE"), ("DE4", "BB"),
            ("DE5", "HB"), ("DE6", "HH"), ("DE7", "HE"), ("DE8", "MV"), ("DE9", "NI"), ("DEA", "NW"), ("DEB", "RP"),
            ("DEC", "SL"), ("DED", "SN"), ("DEE", "ST"), ("DEF", "SH"), ("DEG", "TH")])
        self.assertTrue(all(len(a) <= 3 for a in nuts.NUTS1_ABBR.values()))  # render/map.js:597

    def test_ags_land(self):
        self.assertEqual(nuts.AGS_LAND_TO_NUTS1["08"], "DE1")
        self.assertEqual(nuts.AGS_LAND_TO_NUTS1["16"], "DEG")
        self.assertEqual(len(nuts.AGS_LAND_TO_NUTS1), 16)
        self.assertEqual(set(nuts.AGS_LAND_TO_NUTS1.values()), set(nuts.NUTS1_ABBR))

    def test_thuringia(self):
        self.assertEqual(nuts.to_2024("DEG0F"), "DEG0T")
        self.assertEqual(nuts.to_2024("DE111"), "DE111")
        self.assertEqual(nuts.codes_to_2024(["DEG0P", "DEG0N", "DEG01"]), ["DEG01", "DEG0R"])
        self.assertEqual(len(nuts.NUTS2021_TO_2024), 7)
        self.assertEqual(nuts.NUTS2021_TO_2024, {"DEG04": "DEG0S", "DEG0B": "DEG0Q", "DEG0F": "DEG0T",
            "DEG0H": "DEG0V", "DEG0I": "DEG0U", "DEG0N": "DEG0R", "DEG0P": "DEG0R"})

    def test_level_parent_patterns(self):
        self.assertEqual([nuts.level(c) for c in ("DE", "DE1", "DE11", "DE111")], [0, 1, 2, 3])
        self.assertEqual(nuts.parent("DE111", 1), "DE1")
        self.assertTrue(nuts.NUTS3_RE.match("DEG0Q"))
        self.assertFalse(nuts.NUTS3_RE.match("01001"))
        for ok in ("DE001MC", "DE038M", "DE111"):
            self.assertTrue(nuts.CITY_ID_RE.match(ok))
        self.assertFalse(nuts.CITY_ID_RE.match("47900"))


if __name__ == "__main__":
    unittest.main()
