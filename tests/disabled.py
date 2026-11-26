"""Hilfe für Testdateien abgeschalteter Module (Profil de, A1): überspringen statt löschen.

ACHTUNG: Diese Tests laufen seit A1 nicht mehr, und mindestens drei der sieben übersprungenen Module wären beim
Wiedereinschalten ROT (der Schlussreview hat es ausgeführt: test_county_lenses 1 Fehlschlag und 6 Fehler, weil
`lenses.amenities_by_county` nicht mehr existiert; test_military 1; test_wonders 1). test_citizens, test_districts,
test_growth und test_trade sind grün, prüfen aber US-Fixtures. Wer ein Modul wieder einschaltet, muss seine Tests
anpassen; die Skip-Meldung sagt es.
"""

import unittest

from pipeline.core import profile


def skip_if_disabled(name: str, *, source: bool = False) -> None:
    """Überspringt die ganze Testdatei, wenn das Modul (bzw. die Quelle) im Profil abgeschaltet ist.

    Muss vor den Importen des abgeschalteten Moduls aufgerufen werden.
    """
    off = profile.is_disabled_source(name) if source else profile.is_disabled(name)
    if off:
        raise unittest.SkipTest(f"{name}: in Profil de abgeschaltet (A1); Test beim Wiedereinschalten anpassen (läuft nicht mehr, kann rot sein)")
