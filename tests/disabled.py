"""Hilfe für Testdateien abgeschalteter Module (Profil de, A1): überspringen statt löschen."""

import unittest

from pipeline.core import profile


def skip_if_disabled(name: str, *, source: bool = False) -> None:
    """Überspringt die ganze Testdatei, wenn das Modul (bzw. die Quelle) im Profil abgeschaltet ist.

    Muss vor den Importen des abgeschalteten Moduls aufgerufen werden.
    """
    off = profile.is_disabled_source(name) if source else profile.is_disabled(name)
    if off:
        raise unittest.SkipTest(f"{name}: in Profil de abgeschaltet (A1)")
