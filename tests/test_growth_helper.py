"""Population growth helper (pipeline/build/growth.py). No active builder imports it in A1; it stays for the time series
of a later stage, and this test keeps it working."""

import unittest
from unittest import mock

from pipeline.build import growth

YEARS = [2020, 2021, 2022, 2023, 2024, 2025]
# Chicago-Naperville-Elgin (16980), PEP vintage 2025. On the 2023 borders (Kenosha County, WI,
# is no longer part of it) the metro grew 2021→2025. Comparing ACS 2025 (9,433,437, new borders)
# with ACS 2021 (9,510,390, old borders incl. Kenosha) showed -0.81%: the bug this replaces.
CHICAGO_COUNTIES = ["17031", "17037", "17043", "17063", "17089", "17093", "17097", "17111", "17197",
                    "18073", "18089", "18111", "18127"]
PEP = {
    "year": 2025,
    "years": YEARS,
    "nation": [331578104, 332100166, 333996304, 336755052, 340003797, 341784857],
    "states": {"17": [12800000, 12700000, 12600000, 12550000, 12700000, 12710000]},
    "cbsa": {
        "16980": {"name": "Chicago-Naperville-Elgin, IL-IN", "counties": CHICAGO_COUNTIES,
                  "pop": [9435971, 9365495, 9303151, 9335921, 9411198, 9434123]},
        "99999": {"name": "Boomtown", "counties": ["48001"], "pop": [100, 100, 110, 120, 130, 140]},
    },
}


class RateTest(unittest.TestCase):
    def test_rate(self):
        self.assertEqual(growth.rate(110, 100), 0.1)
        self.assertEqual(growth.rate(95, 100), -0.05)
        self.assertIsNone(growth.rate(None, 100))
        self.assertIsNone(growth.rate(100, 0))
        self.assertIsNone(growth.rate(126, 100), "more than 25% is an artefact, not growth")
        self.assertIsNone(growth.rate(70, 100))
        self.assertEqual(growth.rate(125, 100), 0.25)


class GrowthTest(unittest.TestCase):
    def setUp(self):
        self.g = growth.Growth(PEP, 2025)

    def test_window(self):
        self.assertEqual(self.g.years, [2021, 2025])
        self.assertEqual(self.g.nation(), 0.0292)
        self.assertEqual(self.g.state("17"), round(12710000 / 12700000 - 1, 4))
        self.assertIsNone(self.g.state("99"))

    def test_chicago_is_like_for_like(self):
        g, why = self.g.cbsa("16980", CHICAGO_COUNTIES)
        self.assertIsNone(why)
        self.assertEqual(g, 0.0073)  # growth on one footprint, not the -0.81% of mixed borders
        self.assertGreater(g, 0)

    def test_county_list_must_match_delineation(self):
        with_kenosha = CHICAGO_COUNTIES + ["55059"]
        self.assertEqual(self.g.cbsa("16980", with_kenosha), (None, "estimates use a different county list"))
        self.assertEqual(self.g.cbsa("16980", None)[0], 0.0073)  # no delineation list: trust PEP's

    def test_missing_and_capped(self):
        self.assertEqual(self.g.cbsa("12345", ["01001"]), (None, "not in population estimates"))
        g, why = self.g.cbsa("99999", ["48001"])  # +40%
        self.assertIsNone(g)
        self.assertIn("25%", why)

    def test_window_follows_acs_year(self):
        self.assertEqual(growth.Growth(PEP, 2024).years, [2021, 2024])
        with mock.patch("builtins.print"):
            g = growth.Growth(PEP, 2026)  # PEP behind ACS: ends at PEP's last year (check flags it)
        self.assertEqual(g.years, [2021, 2025])

    def test_no_estimates(self):
        g = growth.Growth(None, 2025)
        self.assertIsNone(g.years)
        self.assertIsNone(g.nation())
        self.assertEqual(g.cbsa("16980", CHICAGO_COUNTIES), (None, "no population estimates"))


class NoPepTest(unittest.TestCase):
    """PEP is switched off in profile de: cities.py and states.py call Growth(None, year)."""

    def test_missing_data_stays_null_never_zero(self):
        g = growth.Growth(None, 2025)
        self.assertIsNone(g.years)
        self.assertIsNone(g.nation())
        self.assertIsNone(g.state("17"))
        self.assertEqual(g.cbsa("16980", CHICAGO_COUNTIES), (None, "no population estimates"))
        self.assertEqual(g.cbsa("16980", None), (None, "no population estimates"))


if __name__ == "__main__":
    unittest.main()
