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


YEARS = {"population": 2025, "employment": 2023, "gdp": 2023}
K1 = {"level": 3, "population": 600000, "employed": 500000, "gdp": 5.0e10, "jobs": {**FULL}}
K2 = {"level": 3, "population": 400000, "employed": None, "gdp": 2.0e10, "jobs": {**FULL, "A": None, "F": None}}
L1 = {"level": 1, "population": 1e7, "employed": 6e6, "gdp": 6e11,
      "jobs": {**FULL, "J": 50, "M_N": 120, "R-U": 40}}
NULL_IN_A1 = ("median_income", "median_rent", "home_value", "unemployment", "rent_burden", "growth", "growth_years",
              "gdp_by_industry", "gdp_undisclosed", "gdp_estimated", "pop_series")


class EconomyTest(unittest.TestCase):
    """Ertragsabbildung an einer Fixture (Entwurf §6.14)."""

    def test_county_without_sv(self):
        e = yields.economy(K1, None, YEARS, None)
        self.assertEqual(e["yields"], {"food": 10, "production": 360, "gold": 5.0e10, "science": None, "culture": None})
        self.assertEqual((e["gdp_year"], e["employment_year"], e["sv_employed"]), (2023, 2023, None))
        self.assertEqual((e["sv_year"], e["sv_jobs"], e["derived"]), (None, None, None))
        for k in NULL_IN_A1:
            self.assertIsNone(e[k], k)

    def test_county_with_sv(self):
        e = yields.economy(K1, {"total": 420000, "J": 30000, "M": 40000, "R": 5000}, YEARS, 2025)
        self.assertEqual((e["yields"]["science"], e["yields"]["culture"]), (70000, 5000))
        self.assertEqual((e["sv_employed"], e["sv_year"]), (420000, 2025))
        self.assertEqual(e["sv_jobs"], {"J": 30000, "M": 40000, "R": 5000})

    def test_state_fallback_eurostat(self):
        e = yields.economy(L1, None, YEARS, None)
        self.assertEqual((e["yields"]["science"], e["yields"]["culture"]), (170, 40))
        self.assertEqual((e["sv_employed"], e["sv_year"], e["sv_jobs"]), (None, None, None))

    def test_nation_fallback_eurostat(self):
        e = yields.economy({**L1, "level": 0}, None, YEARS, None)
        self.assertEqual((e["yields"]["science"], e["yields"]["culture"]), (170, 40))

    def test_state_fallback_needs_both_groups(self):
        e = yields.economy({**L1, "jobs": {**L1["jobs"], "M_N": None}}, None, YEARS, None)
        self.assertIsNone(e["yields"]["science"])
        self.assertEqual(e["yields"]["culture"], 40)

    def test_city_state_county_with_full_rows_stays_null(self):
        # Berlin (DE300) und Hamburg (DE600) haben im Interim J, M_N, R-U; Kreise bleiben trotzdem null (Vertrag v3)
        e = yields.economy({**L1, "level": 3}, None, YEARS, None)
        self.assertEqual((e["yields"]["science"], e["yields"]["culture"]), (None, None))

    def test_city_sum_null_if_member_null(self):
        s = yields.sum_regions(["K1", "K2"], {"K1": K1, "K2": K2})
        self.assertEqual(s["population"], 1000000)
        self.assertEqual(s["gdp"], 7.0e10)
        self.assertEqual(s["level"], 3)
        e = yields.economy(s, None, YEARS, None)
        self.assertIsNone(e["yields"]["food"])
        self.assertIsNone(e["yields"]["production"])
        self.assertEqual(e["yields"]["gold"], 7.0e10)
        self.assertIsNone(e["jobs"]["agriculture"])
        self.assertEqual(e["jobs"]["trade_transport_ict"], 500)

    def test_city_sum_missing_member_is_null(self):
        s = yields.sum_regions(["K1", "DE999"], {"K1": K1})
        self.assertIsNone(s["population"])
        self.assertIsNone(s["gdp"])
        self.assertIsNone(yields.economy(s, None, YEARS, None)["yields"]["gold"])

    def test_city_sum_fills_members_first(self):
        # je Kreis fehlt eine andere Gruppe: jede folgt im Kreis exakt, die Stadt ist vollständig und "abgeleitet"
        a = {**K1, "jobs": {**FULL, "A": None}}
        b = {**K1, "jobs": {**FULL, "B-E": None}}
        s = yields.sum_regions(["a", "b"], {"a": a, "b": b})
        e = yields.economy(s, None, YEARS, None)
        self.assertEqual((e["yields"]["food"], e["yields"]["production"]), (20, 720))
        self.assertEqual(e["derived"], ["agriculture", "industry_other"])
        self.assertEqual(e["employed"], 2000)

    def test_city_derived_only_non_null_groups(self):
        # Kreis a: A folgt exakt; Kreis b: A und F fehlen → Stadtwert A null, also nicht "abgeleitet"
        a = {**K1, "jobs": {**FULL, "A": None}}
        b = {**K1, "jobs": {**FULL, "A": None, "F": None}}
        e = yields.economy(yields.sum_regions(["a", "b"], {"a": a, "b": b}), None, YEARS, None)
        self.assertIsNone(e["jobs"]["agriculture"])
        self.assertIsNone(e["yields"]["food"])
        self.assertIsNone(e["derived"])

    def test_city_derived_null_if_member_missing(self):
        a = {**K1, "jobs": {**FULL, "A": None}}
        e = yields.economy(yields.sum_regions(["a", "DE999"], {"a": a}), None, YEARS, None)
        self.assertIsNone(e["jobs"]["agriculture"])
        self.assertIsNone(e["derived"])

    def test_derived_lists_jobs_groups(self):
        e = yields.economy({**K1, "jobs": {**FULL, "F": None}}, None, YEARS, None)
        self.assertEqual(e["derived"], ["construction"])
        self.assertEqual((e["jobs"]["construction"], e["yields"]["production"]), (60, 360))

    def test_employed_from_jobs_total(self):
        self.assertEqual(yields.economy(K1, None, YEARS, None)["employed"], 1000)
        no_jobs = {**K1, "jobs": {k: None for k in FULL}}
        self.assertEqual(yields.economy(no_jobs, None, YEARS, None)["employed"], 500000)

    def test_missing_stays_null_not_zero(self):
        empty = {"level": 3, "population": None, "employed": None, "gdp": None, "jobs": {k: None for k in FULL}}
        e = yields.economy(empty, None, YEARS, None)
        self.assertEqual(set(e["yields"].values()), {None})
        self.assertEqual(set(e["jobs"].values()), {None})
        self.assertIsNone(e["population"])

    def test_sum_sv(self):
        self.assertEqual(yields.sum_sv(["a", "b"], {"a": {"total": 1, "J": 1, "M": 1, "R": None},
                                                    "b": {"total": 2, "J": 2, "M": 2, "R": 3}}),
                         {"total": 3, "J": 3, "M": 3, "R": None})
        self.assertIsNone(yields.sum_sv(["a", "x"], {"a": {"total": 1, "J": 1, "M": 1, "R": 1}}))

    def test_yield_defs(self):
        for sv in (True, False):
            d = yields.yield_defs(sv)
            self.assertEqual([y["key"] for y in d], ["food", "production", "gold", "science", "culture"])
            self.assertEqual({y["unit"] for y in d}, {"workers", "eur"})
            self.assertEqual(d[1]["industries"], ["industry_other", "manufacturing", "construction"])
            self.assertEqual((d[3]["industries"], d[4]["industries"]), ([], []))
            self.assertEqual([y["label"] for y in d], ["Nahrung", "Produktion", "Gold", "Wissenschaft", "Kultur"])
            for y in d:
                self.assertEqual(set(y), {"key", "icon", "emoji", "label", "color", "unit", "description", "industries"})
                if y["unit"] == "workers":
                    self.assertIn("Arbeitsort", y["description"], y["key"])
                if y["key"] in ("food", "production") or (not sv and y["unit"] == "workers"):
                    # Eurostat-Erwerbstätige: Rundungshinweis (BA-Werte sind nicht gerundet)
                    self.assertIn("auf 10 Personen gerundet", y["description"], y["key"])
        self.assertIn("sozialversicherungspflichtig", yields.yield_defs(True)[3]["description"])
        self.assertIn("Arbeitsort", yields.yield_defs(False)[0]["description"])
        self.assertIn("nur für Länder und Bund", yields.yield_defs(False)[3]["description"])
        self.assertEqual(yields.yield_defs(False)[2]["unit"], "eur")

    def test_texts_without_us_terms(self):
        from pipeline.check import US_TERMS
        texts = [y[k] for sv in (True, False) for y in yields.yield_defs(sv) for k in ("label", "description")]
        texts += list(yields.INDUSTRIES.values())
        self.assertEqual([t for t in texts if US_TERMS.search(t)], [])


if __name__ == "__main__":
    unittest.main()
