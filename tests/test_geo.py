"""LAEA (EPSG:3035) und MapProjection."""

import unittest

from pipeline.core.geo import LAEA


class LaeaTest(unittest.TestCase):
    def test_guidance_note_example(self):
        """Rechenbeispiel „ETRS89 / ETRS-LAEA“ zur Methode EPSG 9820 (Lambert Azimuthal Equal Area).

        Fundstelle: EPSG-Methodenbeschreibung 9820, deren Formeln und Beispiel aus
        IOGP Guidance Note 7-2 übernommen sind, gelesen am 2026-11-26 über die
        Spiegelung https://epsg.io/9820-method (epsg.org selbst lieferte HTTP 403).
        Eingabe lat 50° N, lon 5° O; Sollwerte E = 3 962 799,45 m, N = 2 999 718,85 m.
        Zwischenwerte dort: qP = 1,995531087, qO = 1,569825704, q = 1,525832247,
        Rq = 6 371 007,181, βO = 0,905397517, β = 0,870458708, D = 1,000425395,
        B = 6 374 393,455 (test_guidance_note_intermediates prüft sie unabhängig nach).
        """
        e, n = LAEA()(5.0, 50.0)
        self.assertAlmostEqual(e, 3962799.45, places=2)
        self.assertAlmostEqual(n, 2999718.85, places=2)

    def test_guidance_note_intermediates(self):
        import math

        p = LAEA()
        phi = math.radians(50.0)
        self.assertAlmostEqual(p.qp, 1.995531087, places=9)
        self.assertAlmostEqual(p._q(math.radians(52.0)), 1.569825704, places=9)
        self.assertAlmostEqual(p._q(phi), 1.525832247, places=9)
        self.assertAlmostEqual(p.rq, 6371007.181, places=3)
        self.assertAlmostEqual(p.beta0, 0.905397517, places=9)
        self.assertAlmostEqual(math.asin(p._q(phi) / p.qp), 0.870458708, places=9)
        self.assertAlmostEqual(p.d, 1.000425395, places=9)

    def test_round_trip(self):
        for lon, lat in [(5.0, 50.0), (10.0, 52.0), (13.405, 52.52), (6.0, 47.3), (15.0, 55.0), (-9.0, 38.7)]:
            lo, la = LAEA().inverse(*LAEA()(lon, lat))
            self.assertAlmostEqual(lo, lon, places=7)
            self.assertAlmostEqual(la, lat, places=7)

    def test_origin(self):
        self.assertEqual(tuple(round(v, 6) for v in LAEA()(10.0, 52.0)), (4321000.0, 3210000.0))
        lo, la = LAEA().inverse(4321000.0, 3210000.0)
        self.assertAlmostEqual(lo, 10.0, places=9)
        self.assertAlmostEqual(la, 52.0, places=9)


if __name__ == "__main__":
    unittest.main()
