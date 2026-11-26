"""Breitbandatlas der Bundesnetzagentur (Gigabit-Grundbuch): Gigabit-Versorgung der Privathaushalte je Kreis.

Die Datei `bba_06_2026.xlsx` hat mehrzeilige Köpfe (Blatt "Privathaushalte", am 2026-11-26 gesichtet):
Zeile 3 trägt die Gruppen ("alle Technologien" ab Spalte G, "FTTB/H" ab Spalte N, ...), Zeile 4 die Klassen
("≥ 16 Mbit/s" ... "≥ 1000 Mbit/s"). Der Kopf "≥ 1000 Mbit/s" kommt je Technologie vor, also wird die Spalte über
Gruppe und Kopf bestimmt, nicht über den Kopf allein. Bund, Länder, Kreise und Gemeinden stehen untereinander;
die Spalte "Verwaltungsebene" nennt "3 - Kreis" (400 Zeilen, AGS 5-stellig).
"""

from __future__ import annotations

import re

from ..core.denum import parse_de_number
from ..core.source import Source, SourceInfo
from ..core.xlsx import num, xlsx_rows

URL = "https://data.bundesnetzagentur.de/Bundesnetzagentur/GIGA/DE/Breitbandatlas/Downloads/bba_06_2026.xlsx"
FILE = "bba_06_2026.xlsx"
SHEET = "Privathaushalte"
GROUP = "alle Technologien"  # Festnetz, alle Technologien zusammen
HEADER = "≥ 1000 Mbit/s"  # Gigabit
_STAND = re.compile(r"^Festnetz:\s*(\d{2})\.(\d{4})$")
_KREIS_LEVEL = re.compile(r"^3\s*-\s*Kreis$")
_AGS5 = re.compile(r"^\d{5}$")


def _col_index(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n


def _percent(text: str | None) -> float | None:
    """Prozentwert 0..100. Zellen aus der XLSX sind Zahlen mit Punkt ("97.3"); eine Textzelle im deutschen
    Format ("95,1") geht über denum. Sperrzeichen und leere Zellen sind None (nie 0), alles andere ist ein Fehler."""
    if text is None:
        return None
    value = num(text)
    if value is None:
        value = parse_de_number(text)  # ValueError bei unbekanntem Format
    if value is not None and not 0 <= value <= 100:
        raise ValueError(f"kein Prozentwert: {text!r}")
    return value


class Breitband(Source):
    info = SourceInfo(
        id="breitband",
        title="Breitbandatlas (Gigabit-Grundbuch), Privathaushalte je Kreis",
        publisher="Bundesnetzagentur / Bundesministerium für Digitales und Staatsmodernisierung",
        homepage="https://gigabitgrundbuch.bund.de/GIGA/DE/Breitbandatlas/Downloads/start.html",
        license="Datenlizenz Deutschland – Namensnennung – Version 2.0 (laut Impressum des Gigabit-Grundbuchs für "
        "xlsx-Dateien, sofern nicht anders gekennzeichnet; Prüfung der einzelnen Datei offen)",
        description="Anteil der Privathaushalte mit Festnetz-Anschluss von mindestens 1000 Mbit/s (alle Technologien), "
        "je Landkreis und kreisfreier Stadt.",
        used_for=["Linse Gigabit-Versorgung"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        rows = list(xlsx_rows(self.raw_dir / FILE, SHEET))
        stand = None
        header_i = None
        for i, row in enumerate(rows):
            for v in row.values():
                m = _STAND.match(v)
                if m and stand is None:
                    stand = f"{m.group(2)}-{m.group(1)}"
            if row.get("A") == "AGS":
                header_i = i
                break
        if stand is None or header_i is None:
            raise ValueError(f"{FILE}, Blatt {SHEET!r}: Datenstand 'Festnetz: MM.JJJJ' oder Kopfzeile 'AGS' nicht gefunden")
        header = rows[header_i]

        group_row = next((r for r in reversed(rows[:header_i]) if GROUP in r.values()), None)
        if group_row is None:
            raise ValueError(f"Gruppenzeile {GROUP!r} nicht gefunden")
        start = next(_col_index(c) for c, v in group_row.items() if v == GROUP)
        end = min((_col_index(c) for c, v in group_row.items() if v and _col_index(c) > start), default=10**6)
        cols = [c for c, v in header.items() if v == HEADER and start <= _col_index(c) < end]
        if len(cols) != 1:
            raise ValueError(f"Spalte {GROUP!r} / {HEADER!r} nicht eindeutig: {cols}")
        col = cols[0]
        # Überschrift der Spaltengruppe: nächste nichtleere Zelle in Spalte der Gruppe über der Gruppenzeile.
        start_letter = next(c for c, v in group_row.items() if v == GROUP)
        top = next((r[start_letter] for r in reversed(rows[:header_i]) if r.get(start_letter) and r[start_letter] != GROUP), None)
        column = " / ".join(x for x in (top, GROUP, HEADER) if x)

        kreise: dict[str, dict] = {}
        for row in rows[header_i + 1 :]:
            if not _KREIS_LEVEL.match(row.get("C", "")):
                continue
            ags = row.get("A", "")
            if not _AGS5.match(ags):
                raise ValueError(f"Kreiszeile mit unerwartetem AGS {ags!r}")
            if ags in kreise:
                raise ValueError(f"AGS doppelt: {ags}")
            value = _percent(row.get(col))
            if value is not None:
                kreise[ags] = {"gigabit": round(value / 100, 6)}
        return {
            "vintage": f"Breitbandatlas, Festnetz Stand {stand[5:]}.{stand[:4]}",
            "_files": [FILE],
            "stand": stand,
            "sheet": SHEET,
            "column": column,
            "kreise": kreise,
        }
