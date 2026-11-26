"""Erträge aus nuts_stats ohne Schätzung (build/yields.py, Entwurf §6.5, §6.14)."""

import unittest

from pipeline.build import yields

FULL = {"TOTAL": 1000, "A": 10, "B-E": 300, "C": 250, "F": 60, "G-J": 250, "J": None, "K-N": 180, "M_N": None,
        "O-U": 200, "R-U": None}
# Eurostat rundet auf 10 Personen: die sechs Teile ergeben hier 1020 statt 1000 (wie in 20 Regionen des Interims).
ROUNDED = {**FULL, "TOTAL": 980}
TOLERANCE = 10 * len(yields.NACE_PARTS)  # höchstens 10 Personen je Summand, Differenz wird nicht verteilt


class FillJobsTest(unittest.TestCase):
    def test_one_unknown_is_derived(self):
        jobs, derived = yields.fill_jobs({**FULL, "B-E": None})
        self.assertEqual(jobs["B-E"], 300)
        self.assertEqual(derived, ["B-E"])

    def test_total_derived(self):
        jobs, derived = yields.fill_jobs({**FULL, "TOTAL": None})
        self.assertEqual((jobs["TOTAL"], derived), (1000, ["TOTAL"]))

    def test_two_unknowns_stay_null(self):
        jobs, derived = yields.fill_jobs({**FULL, "A": None, "F": None})
        self.assertIsNone(jobs["A"])
        self.assertIsNone(jobs["F"])
        self.assertEqual(derived, [])

    def test_complete_row_unchanged(self):
        jobs, derived = yields.fill_jobs(FULL)
        self.assertEqual((jobs, derived), (FULL, []))

    def test_input_not_modified(self):
        row = {**FULL, "A": None}
        yields.fill_jobs(row)
        self.assertIsNone(row["A"])

    def test_negative_derived_stays_null(self):
        # inkonsistente Zeile: der Rest wäre negativ, also keine Ergänzung
        jobs, derived = yields.fill_jobs({**FULL, "TOTAL": 500, "A": None})
        self.assertIsNone(jobs["A"])
        self.assertEqual(derived, [])

    def test_rounded_row_derivation_within_tolerance(self):
        # gerundete Zeile: die ergänzte Gruppe trägt die Rundungsdifferenz, sie wird nicht verteilt
        jobs, derived = yields.fill_jobs({**ROUNDED, "B-E": None})
        self.assertEqual(derived, ["B-E"])
        self.assertLessEqual(abs(jobs["B-E"] - FULL["B-E"]), TOLERANCE)


class PartitionTest(unittest.TestCase):
    def test_partition_sums_to_total(self):
        p = yields.job_partition(yields.fill_jobs(FULL)[0])
        self.assertEqual(list(p), ["agriculture", "manufacturing", "industry_other", "construction",
                                   "trade_transport_ict", "finance_business", "public_other"])
        self.assertEqual(sum(p.values()), 1000)
        self.assertEqual(p["industry_other"], 50)

    def test_rounded_partition_within_tolerance(self):
        p = yields.job_partition(ROUNDED)
        self.assertLessEqual(abs(sum(p.values()) - ROUNDED["TOTAL"]), TOLERANCE)

    def test_negative_remainder_is_null(self):
        self.assertIsNone(yields.job_partition({**FULL, "C": 400})["industry_other"])

    def test_missing_groups_are_null(self):
        p = yields.job_partition({**FULL, "C": None, "F": None})
        self.assertIsNone(p["manufacturing"])
        self.assertIsNone(p["industry_other"])
        self.assertIsNone(p["construction"])
        self.assertEqual(p["agriculture"], 10)

    def test_industries_cover_job_keys(self):
        self.assertEqual(list(yields.INDUSTRIES), list(yields.JOB_KEYS))
        self.assertEqual(yields.INDUSTRIES["agriculture"], "Land- und Forstwirtschaft, Fischerei")
        self.assertEqual(yields.NACE_PARTS, ["A", "B-E", "F", "G-J", "K-N", "O-U"])


if __name__ == "__main__":
    unittest.main()
