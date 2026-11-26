"""VGR der Länder, Reihe 2 Band 3 (R2B3): verfügbares Einkommen der privaten Haushalte je Einwohner, je Kreis.

Die Arbeitsmappe `vgrdl_r2b3_bs2025.xlsx` (Berechnungsstand August 2025, gesichtet am 2026-11-26) hat je Tabelle ein
Blatt. Gesucht ist Blatt "2.4" ("Verfügbares Einkommen der privaten Haushalte einschl. der privaten Organisationen
ohne Erwerbszweck je Einwohnerin bzw. Einwohner", in EUR); 2.1 ist das Einkommen insgesamt, 1.4 das Primäreinkommen
je Einwohner. Kopfzeile: Lfd. Nr., EU-Code, Regional-schlüssel, Land, NUTS 1, NUTS 2, NUTS 3, Gebietseinheit, dann je
Jahr eine Spalte (1995 bis 2024). Kreise sind die Zeilen mit "3" in der Spalte "NUTS 3". Der Regionalschlüssel ist der
AGS (5-stellig); Berlin und Hamburg tragen den zweistelligen Landesschlüssel ("11", "02") und werden mit "000" aufgefüllt.
"""

from __future__ import annotations

import re

from ..core.denum import parse_de_number
from ..core.source import Source, SourceInfo
from ..core.xlsx import num, xlsx_rows

URL = "https://www.statistikportal.de/sites/default/files/2026-11/vgrdl_r2b3_bs2025.xlsx"
FILE = "vgrdl_r2b3_bs2025.xlsx"
SHEET = "2.4"
TITLE_END = "je Einwohnerin bzw. Einwohner"
_FOOTNOTE = re.compile(r"^(\S+) \d\)$")  # "24.512 1)" -> "24.512"
_THOUSANDS = re.compile(r"^-?\d{1,3}(?:\.\d{3})+(?:,\d+)?$")  # "24.512", "1.234,5"
_YEAR = re.compile(r"^\d{4}$")


def _norm(label: str) -> str:
    return re.sub(r"[\s\-­]", "", label).lower()


def _eur(text: str | None) -> float | None:
    """EUR-Wert einer Zelle. Zahlenzellen der XLSX haben Punkt-Dezimal ("28910"), Textzellen deutsches Format
    ("24.512", "1.234,5", mit Komma). Ein Fußnotenzeichen (Zahl, Leerzeichen, Ziffer und ")") wird abgeschnitten.
    Sperrzeichen sind None (nie 0); jedes andere Format ist ein ValueError."""
    if text is None:
        return None
    s = text.strip()
    m = _FOOTNOTE.match(s)
    if m:
        s = m.group(1)
    if "," in s or _THOUSANDS.match(s):
        return parse_de_number(s)
    value = num(s)
    return value if value is not None else parse_de_number(s)


def _ags(key: str) -> str:
    if re.fullmatch(r"\d{2}", key):  # Stadtstaat: Landesschlüssel
        return key + "000"
    if re.fullmatch(r"\d{4}", key):  # führende Null verloren
        return "0" + key
    if re.fullmatch(r"\d{5}", key):
        return key
    raise ValueError(f"Regionalschlüssel nicht als AGS lesbar: {key!r}")


class Vgrdl(Source):
    info = SourceInfo(
        id="vgrdl",
        title="VGR der Länder: Verfügbares Einkommen der privaten Haushalte je Einwohner, Kreise",
        publisher="Arbeitskreis Volkswirtschaftliche Gesamtrechnungen der Länder (Statistische Ämter des Bundes und der Länder)",
        homepage="https://www.statistikportal.de/de/vgrdl",
        license="Vervielfältigung und Verbreitung, auch auszugsweise, mit Quellenangabe gestattet "
        "(laut Impressum der Datei; keine förmliche Lizenz genannt)",
        description="Verfügbares Einkommen der privaten Haushalte einschließlich der privaten Organisationen ohne "
        "Erwerbszweck je Einwohnerin bzw. Einwohner in Euro, je Landkreis und kreisfreier Stadt.",
        used_for=["Linse Verfügbares Einkommen"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        rows = list(xlsx_rows(self.raw_dir / FILE, SHEET))
        title = next((r["A"] for r in rows if r.get("A", "").startswith(SHEET + " ")), None)
        if title is None or not title.endswith(TITLE_END):
            raise ValueError(f"Blatt {SHEET!r}: Titel '{SHEET} … {TITLE_END}' nicht gefunden (gefunden: {title!r})")
        header_i = next((i for i, r in enumerate(rows) if "nuts3" in {_norm(v) for v in r.values()}), None)
        if header_i is None:
            raise ValueError(f"Blatt {SHEET!r}: Kopfzeile mit 'NUTS 3' nicht gefunden")
        header = {_norm(v): c for c, v in rows[header_i].items() if v}
        try:
            key_col, level_col = header["regionalschlüssel"], header["nuts3"]
        except KeyError as e:
            raise ValueError(f"Blatt {SHEET!r}: Kopfspalte {e} fehlt") from None
        years = {int(v): c for c, v in rows[header_i].items() if _YEAR.match(v)}

        kreis_rows = [r for r in rows[header_i + 1 :] if r.get(level_col) == "3"]
        # jüngstes Jahr mit mindestens einem Kreiswert (die jüngste Spalte kann noch leer sein)
        for jahr in sorted(years, reverse=True):
            if any(_eur(r.get(years[jahr])) is not None for r in kreis_rows):
                break
        else:
            raise ValueError(f"Blatt {SHEET!r}: keine Jahresspalte mit Kreiswerten")
        kreise: dict[str, dict] = {}
        for r in kreis_rows:
            ags = _ags(r.get(key_col, ""))
            if ags in kreise:
                raise ValueError(f"AGS doppelt: {ags}")
            value = _eur(r.get(years[jahr]))
            if value is not None:
                kreise[ags] = {"income_per_capita": value}
        return {
            "vintage": f"VGR der Länder, Reihe 2 Band 3, Berechnungsstand August 2025, Jahr {jahr}",
            "_files": [FILE],
            "jahr": jahr,
            "table": title,
            "kreise": kreise,
        }
