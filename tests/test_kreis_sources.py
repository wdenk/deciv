"""Tests für die Kreisquellen `breitband` und `vgrdl` (P4d) mit Mini-Fixtures nach dem Aufbau der echten Dateien."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline.core import fetch
from pipeline.sources import breitband, vgrdl
from pipeline.sources.breitband import Breitband
from pipeline.sources.vgrdl import Vgrdl

FIX = Path(__file__).parent / "fixtures" / "P4d"


class KreisSourceTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raw = Path(self.tmp.name)
        for p in (mock.patch.object(fetch, "RAW", self.raw), mock.patch("pipeline.core.source.RAW", self.raw)):
            p.start()
            self.addCleanup(p.stop)

    def put(self, source_id: str, fixture: str, rel: str) -> None:
        dest = self.raw / source_id / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIX / fixture, dest)


class BreitbandTest(KreisSourceTestCase):
    def setUp(self):
        super().setUp()
        self.put("breitband", "breitband_mini.xlsx", breitband.FILE)

    def test_gigabit_je_kreis(self):
        d = Breitband().process()
        # Bund, Land und Gemeinden fehlen, der Kreis ohne Wert (leere Zelle) bekommt keinen Eintrag (kein 0).
        self.assertEqual(set(d["kreise"]), {"08111", "01001"})
        self.assertAlmostEqual(d["kreise"]["08111"]["gigabit"], 0.973)
        self.assertEqual(d["stand"], "2026-06")

    def test_textzelle_mit_dezimalkomma(self):
        d = Breitband().process()
        self.assertAlmostEqual(d["kreise"]["01001"]["gigabit"], 0.951)

    def test_spalte_alle_technologien_nicht_fttb(self):
        # Spalte M (alle Technologien) trägt denselben Kopf "≥ 1000 Mbit/s" wie Spalte N (FTTB/H, im Fixture 40,5).
        d = Breitband().process()
        self.assertNotAlmostEqual(d["kreise"]["08111"]["gigabit"], 0.405)
        self.assertEqual(d["sheet"], "Privathaushalte")
        self.assertEqual(d["column"], "Festnetzverfügbarkeit für Privathaushalte / alle Technologien / ≥ 1000 Mbit/s")

    def test_interim_felder(self):
        d = Breitband().process()
        self.assertEqual(d["_files"], [breitband.FILE])
        self.assertIn("2026", d["vintage"])

    def test_unbekanntes_zahlenformat_faellt_auf(self):
        with self.assertRaises(ValueError):
            breitband._percent("abc")
        with self.assertRaises(ValueError):
            breitband._percent("120")      # kein Prozentwert

    def test_sperrzeichen_bleiben_null(self):
        for s in ("", "-", "x", "."):
            self.assertIsNone(breitband._percent(s))
        self.assertAlmostEqual(breitband._percent("95,1"), 95.1)
        self.assertAlmostEqual(breitband._percent("76.959999999999994"), 76.96)


class VgrdlTest(KreisSourceTestCase):
    def setUp(self):
        super().setUp()
        self.put("vgrdl", "vgrdl_mini.xlsx", vgrdl.FILE)

    def test_juengstes_jahr_und_werte(self):
        d = Vgrdl().process()
        self.assertEqual(d["jahr"], 2023)
        self.assertEqual(d["kreise"]["08111"]["income_per_capita"], 28910.0)

    def test_fussnote_und_deutsches_tausenderformat(self):
        d = Vgrdl().process()
        self.assertEqual(d["kreise"]["01001"]["income_per_capita"], 24512.0)

    def test_nur_kreise_und_landesschluessel_von_stadtstaaten(self):
        d = Vgrdl().process()
        # NUTS-3-Zeilen: 08111, 01001, Berlin ("11" -> 11000); Land (08), Bund (17) und die Zeile mit "." fehlen.
        self.assertEqual(set(d["kreise"]), {"08111", "01001", "11000"})
        self.assertEqual(d["kreise"]["11000"]["income_per_capita"], 27595.0)

    def test_tabelle_wortlaut(self):
        d = Vgrdl().process()
        self.assertTrue(d["table"].startswith("2.4 Verfügbares Einkommen der privaten Haushalte"))
        self.assertTrue(d["table"].endswith("je Einwohnerin bzw. Einwohner"))
        self.assertEqual(d["_files"], [vgrdl.FILE])

    def test_zellenparser(self):
        p = vgrdl._eur
        self.assertEqual(p("28910"), 28910.0)
        self.assertEqual(p("28910.5"), 28910.5)
        self.assertEqual(p("24.512 1)"), 24512.0)
        self.assertEqual(p("24.512"), 24512.0)
        self.assertEqual(p("1.234,5"), 1234.5)
        self.assertEqual(p("24512 3)"), 24512.0)    # nur Ziffer + ")" ist ein Fußnotenzeichen
        for s in ("", ".", "-", "x"):
            self.assertIsNone(p(s))
        for s in ("24512 abc", "24512 12)", "24512 (3)"):
            with self.assertRaises(ValueError):
                p(s)


if __name__ == "__main__":
    unittest.main()
