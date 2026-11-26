"""build/world.py: relief and land-cover rules from the profile, and a synthetic build."""

import unittest
from collections import Counter

from pipeline.build import world
from pipeline.build.world import is_valley_floor
from pipeline.core import profile


class ValleyFloorTest(unittest.TestCase):
    def test_flat_lowland_with_a_range_at_the_edge(self):
        self.assertTrue(is_valley_floor([20, 25, 30, 35, 40, 45, 50, 900, 1500, 2200]))

    def test_real_mountains(self):
        self.assertFalse(is_valley_floor([800, 1100, 1400, 1700, 2000, 2300, 2600, 2900]))

    def test_too_few_samples(self):
        self.assertFalse(is_valley_floor([10, 20, 1500]))

    def test_uses_profile_values(self):
        r = profile.DE.relief
        low = [r.valley_max_alt_m - 10] * r.valley_min_samples
        self.assertTrue(is_valley_floor(low, r))
        self.assertFalse(is_valley_floor(low[:-1], r))  # one sample short of valley_min_samples
        self.assertFalse(is_valley_floor([r.valley_max_alt_m + 1] * r.valley_min_samples, r))


class ClassificationTest(unittest.TestCase):
    def test_relief_uses_profile(self):
        r = profile.DE.relief
        self.assertEqual(world.classify_relief(300, r.hills_std_m - 1), world.FLAT)
        self.assertEqual(world.classify_relief(300, r.hills_std_m), world.HILLS)
        self.assertEqual(world.classify_relief(300, r.mountains_std_m), world.MOUNTAINS)
        self.assertEqual(world.classify_relief(r.mountains_mean_m, 0), world.MOUNTAINS)
        self.assertEqual(world.classify_relief(r.peaks_mean_m, 0), world.PEAKS)

    def test_worldcover_dominant(self):
        self.assertEqual(world.dominant_cover(Counter({40: 60, 10: 40}), 100), 7)
        self.assertEqual(world.dominant_cover(Counter({50: profile.DE.urban_min_pct, 40: 70}), 100), 9)
        self.assertEqual(world.dominant_cover(Counter({50: profile.DE.urban_min_pct - 1, 40: 71}), 100), 7)
        self.assertEqual(world.dominant_cover(Counter({10: 51, 30: 49}), 100), 3)
        self.assertEqual(world.dominant_cover(Counter({90: 30, 95: 30, 40: 40}), 100), 8)
        self.assertEqual(world.dominant_cover(Counter(), 0), 0)

    def test_urban_threshold_argument(self):
        self.assertEqual(world.dominant_cover(Counter({50: 20, 40: 80}), 100, urban_min_pct=20), 9)
        self.assertEqual(world.dominant_cover(Counter({50: 20, 40: 80}), 100, urban_min_pct=21), 7)

    def test_cover_table_ids_and_codes(self):
        scheme = world.COVER_SCHEMES["worldcover"]
        ids = [c[0] for c in scheme["cover"]]
        self.assertEqual(ids, list(range(1, 12)))
        codes = {c[0]: c[4] for c in scheme["cover"]}
        self.assertEqual(codes, {1: [], 2: [], 3: [10], 4: [20], 5: [100], 6: [30], 7: [40], 8: [90, 95],
                                 9: [50], 10: [60], 11: [70]})
        self.assertEqual(scheme["ignore"], (0, 80))
        self.assertEqual(scheme["urban"], (50,))
        self.assertEqual(scheme["pct"], {"forest": (10,), "crop": (40,), "pasture": (30,), "grass": (100,),
                                         "shrub": (20,), "wetland": (90, 95), "developed": (50,)})

    def test_each_worldcover_code_alone(self):
        expected = {10: 3, 20: 4, 30: 6, 40: 7, 50: 9, 60: 10, 70: 11, 90: 8, 95: 8, 100: 5}
        for code, cid in expected.items():
            with self.subTest(code=code):
                self.assertEqual(world.dominant_cover(Counter({code: 100}), 100), cid)

    def test_keys_and_colours_unchanged(self):
        keys = [c[1] for c in world.COVER_SCHEMES["worldcover"]["cover"]]
        self.assertEqual(keys, ["forest_deciduous", "forest_evergreen", "forest_mixed", "scrub", "grassland",
                                "pasture", "cropland", "wetland", "urban", "barren", "ice"])
        colours = [c[3] for c in world.COVER_SCHEMES["worldcover"]["cover"]]
        self.assertEqual(colours, ["#4f7a35", "#2f5a3a", "#43703f", "#c9b07a", "#a9b35a", "#8fb04e", "#c2b84e",
                                   "#4f8a6e", "#8a8378", "#bfae95", "#e8eef2"])


if __name__ == "__main__":
    unittest.main()
