import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline.sources.airports_eu import AirportsEu
from pipeline.sources.ports_eu import NE_FILE, PortsEu, locode_coord

FIXTURES = Path(__file__).parent / "fixtures" / "P4e"


class HubSourceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        patch = mock.patch("pipeline.core.source.RAW", self.tmp)
        patch.start()
        self.addCleanup(patch.stop)

    def put(self, source_id, fixture, rel):
        dest = self.tmp / source_id / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIXTURES / fixture, dest)

    def put_ports(self):
        self.put("ports_eu", "mar_go_aa.tsv", "mar_go_aa.tsv.gz")  # Klartext; der Leser erkennt gzip am Inhalt
        self.put("ports_eu", "code-list.csv", "code-list.csv")
        self.put("ports_eu", "ne_10m_ports.geojson", NE_FILE)

    def put_airports(self):
        self.put("airports_eu", "avia_paoa.tsv", "avia_paoa.tsv.gz")
        self.put("airports_eu", "avia_gooa.tsv", "avia_gooa.tsv.gz")
        self.put("airports_eu", "airports.csv", "airports.csv")


class PortsEuTest(HubSourceTest):
    def test_locode_coord(self):
        lon, lat = locode_coord("5331N 00956E")
        self.assertAlmostEqual(lat, 53.5167, places=4)
        self.assertAlmostEqual(lon, 9.9333, places=4)
        lon, lat = locode_coord("3351S 01826W")
        self.assertAlmostEqual(lat, -33.85, places=4)
        self.assertAlmostEqual(lon, -18.4333, places=4)
        self.assertIsNone(locode_coord(""))
        self.assertIsNone(locode_coord("n/a"))

    def test_process(self):
        self.put_ports()
        out = PortsEu().process()
        self.assertEqual(out["year"], 2024)
        p = {x["id"]: x for x in out["ports"]}
        # NL-Hafen, Pseudocodes (DE, DE_1, DE_1DE888), Kiel ohne Wert 2024, andere Messgrößen/Frequenzen fallen weg
        self.assertEqual(set(p), {"DEHAM", "DEBRV"})
        self.assertEqual(p["DEHAM"]["tons"], 61234500.0)  # THS_T x 1000
        self.assertEqual(p["DEHAM"]["inward"], 31234500.0)
        self.assertEqual(p["DEHAM"]["outward"], 30000000.0)
        self.assertEqual(p["DEHAM"]["name"], "Hamburg")
        self.assertEqual(p["DEHAM"]["coord_source"], "unlocode")
        self.assertAlmostEqual(p["DEHAM"]["lat"], 53.5167, places=4)
        self.assertIsNone(p["DEBRV"]["lon"])  # in der Fixture ohne Koordinate (auch NE-Punkt liegt nicht in Deutschland)
        self.assertIsNone(p["DEBRV"]["lat"])
        self.assertIsNone(p["DEBRV"]["coord_source"])
        self.assertIsNone(p["DEBRV"]["inward"])  # fehlt = null, nicht 0

    def test_ne_fallback_by_name(self):
        self.put_ports()
        # Kiel hat in der Fixture keine UN/LOCODE-Koordinate, aber einen Natural-Earth-Hafen gleichen Namens
        tsv = (self.tmp / "ports_eu" / "mar_go_aa.tsv.gz")
        tsv.write_text(tsv.read_text().replace("DE_2DEKEL\t5000 \t: c", "DE_2DEKEL\t5000 \t4000 "))
        p = {x["id"]: x for x in PortsEu().process()["ports"]}
        self.assertEqual(p["DEKEL"]["coord_source"], "ne")
        self.assertAlmostEqual(p["DEKEL"]["lon"], 10.1333, places=4)


class AirportsEuTest(HubSourceTest):
    def test_process(self):
        self.put_airports()
        out = AirportsEu().process()
        self.assertEqual(out["year"], 2024)
        a = {x["id"]: x for x in out["airports"]}
        self.assertEqual(set(a), {"EDDF", "EDDH"})  # FR_LFPG fremd, EDXX ohne OurAirports-Treffer
        self.assertEqual(a["EDDF"]["iata"], "FRA")
        self.assertEqual(a["EDDF"]["city"], "Frankfurt am Main")
        self.assertEqual(a["EDDF"]["passengers"], 63100559)  # PAS_CRD, TOTAL (nicht SCHED, nicht Monat)
        self.assertEqual(a["EDDF"]["passengers_prev"], 59260479)
        self.assertGreater(a["EDDF"]["passengers"], a["EDDF"]["passengers_prev"])
        self.assertEqual(a["EDDF"]["cargo_t"], 1950000.0)
        self.assertAlmostEqual(a["EDDF"]["lon"], 8.570556)
        self.assertAlmostEqual(a["EDDF"]["lat"], 50.033333)
        self.assertIsNone(a["EDDH"]["cargo_t"])  # ":" in 2024 -> null, nicht 0
        self.assertEqual(a["EDDH"]["passengers"], 14770495)


if __name__ == "__main__":
    unittest.main()
