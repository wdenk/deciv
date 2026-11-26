"""Builder helpers of resources.py: resource summaries (pure functions on tiny inputs)."""

import unittest

from pipeline.build import resources


class ResourceSummaryTest(unittest.TestCase):
    def test_summary(self):
        types = [{"id": "wind", "unit": "MW"}, {"id": "oil", "unit": "km² play area"}, {"id": "gold", "unit": "employees"}]
        items = [{"type": "wind", "value": 500, "state": "TX"}, {"type": "wind", "value": 700.4, "state": "TX"},
                 {"type": "wind", "value": 600, "state": "IA"}, {"type": "oil", "value": 9000, "state": "TX"},
                 {"type": "oil", "value": 9000, "state": "TX"}]
        s = resources.summarize(items, types)
        self.assertEqual(s["national"]["wind"], {"count": 3, "value": 1800, "unit": "MW"})
        self.assertEqual(s["national"]["oil"], {"count": 2, "value": None, "unit": "km² play area"})
        self.assertEqual(s["national"]["gold"], {"count": 0, "value": 0, "unit": "employees"})
        self.assertEqual(list(s["states"]), ["IA", "TX"])
        self.assertEqual(s["states"]["TX"]["wind"]["value"], 1200)
        self.assertNotIn("gold", s["states"]["TX"])
        self.assertTrue(s["note"])


if __name__ == "__main__":
    unittest.main()
