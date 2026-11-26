"""Builder helpers of states.py: state land shares (pure functions on tiny inputs)."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline.build import states
from pipeline.core import profile, store


class StateLandTest(unittest.TestCase):
    def test_land_shares(self):
        keys = states.PCT_KEYS
        world = {"owner": [0, 0, 0, 1], "cover": [1, 7, 0, 1],
                 "pct": {k: ([100, 50, 0, 10] if k == "forest" else [0, 50, 0, 0] if k == "crop" else [0] * 4) for k in keys}}
        land = states.land_shares(world, 0)  # cell 2 has no land-cover samples: left out
        self.assertEqual(land["forest"], 0.75)
        self.assertEqual(land["crop"], 0.25)
        self.assertIsNone(states.land_shares(world, 5))


def jobs(total, a, be, c, f, gj, j, kn, mn, ou, ru):
    return {"TOTAL": total, "A": a, "B-E": be, "C": c, "F": f, "G-J": gj, "J": j, "K-N": kn, "M_N": mn, "O-U": ou, "R-U": ru}


class RankTest(unittest.TestCase):
    def test_ranks_null_and_ties(self):
        def st(pop, food, gold):
            y = {"food": food, "production": 1, "gold": gold, "science": None, "culture": 1}
            return {"population": pop, "yields": y}
        ss = [st(10, 5, 1.0), st(30, None, 1.0), st(20, 9, 2.0), st(5, 5, None)]
        states.rank_states(ss)
        self.assertEqual([s["ranks"]["food"] for s in ss], [2, None, 1, 3])  # Gleichstand 5: mehr Einwohner zuerst
        self.assertEqual([s["ranks"]["gold"] for s in ss], [3, 2, 1, None])
        self.assertEqual([s["ranks"]["science"] for s in ss], [None] * 4)


class BuildSyntheticTest(unittest.TestCase):
    """Zwei Länder auf einem kleinen Gitter, ohne BA, ohne resources.json (WEB_DATA dort gepatcht, wo states es bindet)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.web = root / "web"
        for target, val in [(store, "INTERIM"), (store, "WEB_DATA"), (states, "WEB_DATA")]:
            p = mock.patch.object(target, val, root / "interim" if val == "INTERIM" else self.web)
            p.start()
            self.addCleanup(p.stop)
        cols, rows = 6, 6
        owner = [0 if c < 3 else 1 for r in range(rows) for c in range(cols)]
        owner[0] = -1
        world = {"grid": {"radius": 8.0, "cols": cols, "rows": rows}, "owner": owner, "states": ["DE1", "DE3"],
                 "state_abbr": ["BW", "BE"], "cover": None, "pct": None}
        store.save_interim("_world", world)
        store.save_interim("gisco_nuts", {"states": [{"fips": "DE1", "name": "Baden-Württemberg"},
                                                     {"fips": "DE3", "name": "Berlin"}]})
        reg = {"DE1": {"level": 1, "population": 11000000, "gdp": 6.0e11, "employed": 6000000,
                       "jobs": jobs(6000000, 100000, 1500000, 1400000, 400000, 1000000, 200000, 900000, 700000, 2100000, 300000)},
               "DE3": {"level": 1, "population": 3800000, "gdp": 2.0e11, "employed": 2000000,
                       "jobs": jobs(2000000, 3000, 150000, 100000, 80000, 600000, 150000, 400000, 300000, 767000, 200000)}}
        store.save_interim("nuts_stats", {"regions": reg, "years": {"employment": 2023, "gdp": 2023, "population": 2025}})

    def run_build(self):
        states.build()
        return json.loads((self.web / "states.json").read_text())

    def test_profile_from_eurostat_nuts1(self):
        s = self.run_build()
        self.assertEqual([x["fips"] for x in s], ["DE1", "DE3"])
        self.assertEqual([x["abbr"] for x in s], ["BW", "BE"])
        self.assertEqual(s[0]["yields"]["gold"], 6.0e11)
        self.assertEqual(s[0]["yields"]["food"], 100000)
        self.assertEqual(s[0]["yields"]["production"], 1900000)
        self.assertEqual(s[0]["yields"]["science"], 900000)  # J + M_N aus der Länderzeile
        self.assertEqual(s[0]["yields"]["culture"], 300000)
        self.assertEqual([x["ranks"]["gold"] for x in s], [1, 2])
        self.assertIsNone(s[0]["sv_employed"])
        self.assertIsNone(s[0]["sv_jobs"])
        self.assertIsNone(s[0]["growth"])
        self.assertIsNone(s[0]["energy"])  # keine resources.json
        self.assertIsNone(s[0]["land"])

    def test_labels_within_profile_range(self):
        s = self.run_build()
        lo, hi = profile.get().label_km
        labels = [x["label"] for x in s]
        self.assertTrue(all(labels))
        self.assertTrue(all(lo <= l["size"] <= hi for l in labels))

    def test_energy_from_the_plants_with_coordinates_not_the_symbols(self):
        # Korrekturrunde 1 (P10d): energy summiert mapped.by_state (Anlagen mit veröffentlichter Koordinate) und hängt
        # nicht an der Symbolschwelle; Wind auf See gehört zu keinem Land.
        res = {"types": [{"id": "wind", "unit": "MW", "mapped": {"mw": 2350.0, "plants": 51, "no_state": {"plants": 1, "mw": 50.0},
                                                                  "by_state": {"DE1": {"plants": 50, "mw": 2300.4}}}},
                         {"id": "wind_offshore", "unit": "MW", "mapped": {"mw": 900.0, "plants": 3, "by_state": {},
                                                                           "no_state": {"plants": 3, "mw": 900.0}}},
                         {"id": "solar", "unit": "MW", "mapped": None}],
               "items": []}  # kein einziges Symbol: energy bleibt trotzdem gefüllt
        (self.web).mkdir(parents=True, exist_ok=True)
        (self.web / "resources.json").write_text(json.dumps(res))
        s = self.run_build()
        bw, be = s[0]["energy"], s[1]["energy"]
        self.assertEqual(bw["by_type"], {"wind": 2300, "wind_offshore": 0, "solar": 0})
        self.assertEqual(bw["plants"], {"wind": 50, "wind_offshore": 0, "solar": 0})
        self.assertEqual(bw["total"], 2300)
        self.assertEqual(be["total"], 0)
        self.assertIn("veröffentlicht", bw["note"])
        self.assertNotIn("sites", bw)

if __name__ == "__main__":
    unittest.main()
