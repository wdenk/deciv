"""LAEA (EPSG:3035) und MapProjection."""

import unittest

from pipeline.core.geo import LAEA, MapProjection


class LaeaTest(unittest.TestCase):
    def test_guidance_note_example(self):
        """Rechenbeispiel „ETRS89 / ETRS-LAEA“ zur Methode EPSG 9820 (Lambert Azimuthal Equal Area).

        Fundstelle: IOGP Publication 373-7-2, Guidance Note 7-2 (September 2019), S. 77–78,
        Rechenbeispiel zu Lambert Azimuthal Equal Area (laut Review gegen das PDF geprüft).
        Selbst gelesen wurde dasselbe Beispiel der EPSG-Methode 9820 über die Spiegelung
        https://epsg.io/9820-method (2026-11-26; epsg.org lieferte HTTP 403).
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


class MapProjectionTest(unittest.TestCase):
    def test_laea_shift(self):
        p = MapProjection(4000.0, 3500.0, 64.0, kind="laea", params=None, epsg=3035)
        xn, yn = p.native(5.0, 50.0)
        self.assertAlmostEqual(xn, 3962.79945, places=5)
        x, y = p(5.0, 50.0)
        self.assertAlmostEqual(x, xn - 4000.0 + 64.0, places=9)
        self.assertAlmostEqual(y, 3500.0 - yn + 64.0, places=9)

    def test_inverse_and_dict_round_trip(self):
        for kind in ("laea", "albers_us"):
            p = MapProjection(10.0, 20.0, 5.0, kind=kind)
            q = MapProjection(**p.to_dict())
            self.assertEqual(p(9.0, 51.0), q(9.0, 51.0))
            lon, lat = q.inverse(*q(9.0, 51.0))
            self.assertAlmostEqual(lon, 9.0, places=6)
            self.assertAlmostEqual(lat, 51.0, places=6)

    def test_params_survive_dict_round_trip(self):
        params = {"lat0": 50.0, "lon0": 8.0, "false_easting": 0.0, "false_northing": 0.0,
                  "a": 6378137.0, "inv_f": 298.257222101}
        p = MapProjection(1.0, 2.0, 3.0, kind="laea", params=params, epsg=None)
        q = MapProjection(**p.to_dict())
        self.assertEqual(p(9.0, 51.0), q(9.0, 51.0))
        self.assertNotEqual(p(9.0, 51.0), MapProjection(1.0, 2.0, 3.0)(9.0, 51.0))

    def test_unknown_kind(self):
        with self.assertRaises(ValueError):
            MapProjection(0, 0, 0, kind="mercator")

    def test_to_dict_keys(self):
        self.assertEqual(set(MapProjection(0, 0, 0).to_dict()), {"min_x", "max_y", "margin", "kind", "params", "epsg"})

    def test_zensus_shift(self):  # Zellmitte x_mp_1km/y_mp_1km in Metern
        p = MapProjection(4000.0, 3500.0, 64.0)
        self.assertEqual(p.from_native(4321.5, 3210.5), (4321.5 - 4000.0 + 64.0, 3500.0 - 3210.5 + 64.0))


if __name__ == "__main__":
    unittest.main()
