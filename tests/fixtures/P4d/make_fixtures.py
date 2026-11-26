"""Erzeugt die Mini-Fixtures breitband_mini.xlsx und vgrdl_mini.xlsx (Aufruf: python3 make_fixtures.py).

Aufbau nach den echten Dateien (am 2026-11-26 gesichtet):
* Breitbandatlas `bba_06_2026.xlsx`, Blatt "Privathaushalte": Titelzeilen, Gruppenzeile ("alle Technologien", "FTTB/H"),
  Kopfzeile mit mehrfach vorkommendem "≥ 1000 Mbit/s", Zeilen für Bund, Land, Kreis, Gemeinde; Werte als Zahl mit Punkt.
* VGR der Länder `vgrdl_r2b3_bs2025.xlsx`, Blatt "2.4": Titelzeilen, Kopfzeile "Regional-schlüssel", "NUTS 3", Jahre;
  Berlin und Hamburg tragen den zweistelligen Landesschlüssel.
Zusätzlich je eine Textzelle im deutschen Format ("95,1" bzw. "24.512 1)"), die die echten Dateien nicht enthalten.
"""

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
RNS = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _sheet(rows):
    """rows: Liste von {Spaltenbuchstabe: str | int | float}; str wird Textzelle, Zahl wird numerische Zelle."""
    out = []
    for i, row in enumerate(rows, 1):
        cells = []
        for col, v in row.items():
            ref = f"{col}{i}"
            if isinstance(v, str):
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(v)}</t></is></c>')
            else:
                cells.append(f'<c r="{ref}"><v>{v}</v></c>')
        out.append(f'<row r="{i}">{"".join(cells)}</row>')
    return f'<worksheet {NS}><sheetData>{"".join(out)}</sheetData></worksheet>'


def write_xlsx(path: Path, sheets: dict) -> None:
    names = list(sheets)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("xl/workbook.xml", f'<workbook {NS} {RNS}><sheets>' + "".join(
            f'<sheet name="{escape(n)}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(names, 1)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(
                       f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(names) + 1))
                   + "</Relationships>")
        for i, n in enumerate(names, 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", _sheet(sheets[n]))


def breitband() -> dict:
    classes = ["≥ 16 Mbit/s", "≥ 30 Mbit/s", "≥ 50 Mbit/s", "≥ 100 Mbit/s", "≥ 200 Mbit/s", "≥ 400 Mbit/s", "≥ 1000 Mbit/s"]
    head = {"A": "AGS", "B": "Name", "C": "Verwaltungsebene", "D": "Land", "E": "Kreis", "F": "Raumkategorie"}
    head.update({LETTERS[6 + i]: c for i, c in enumerate(classes)})   # G..M: alle Technologien
    head["N"] = "≥ 1000 Mbit/s"                                       # FTTB/H, gleicher Kopftext wie M

    def row(ags, name, level, m, n="40.5", land="Land Baden-Württemberg"):
        r = {"A": ags, "B": name, "C": level, "D": land, "E": name}
        r.update({LETTERS[6 + i]: 90 for i in range(6)})
        r["M"], r["N"] = m, n
        return r

    rows = [
        {"B": "Privathaushalte", "C": "Datenstand", "G": "Angaben zur Verfügbarkeit in Prozent der Privathaushalte"},
        {"C": "Mobilfunk: 06.2026", "G": "Festnetzverfügbarkeit für Privathaushalte", "AF": "Mobilfunkverfügbarkeit für Privathaushalte (Indoor)"},
        {"B": "Zurück zur Übersicht", "C": "Festnetz: 06.2026", "G": "alle Technologien", "H": "", "N": "FTTB/H"},
        head,
        row("0", "Bundesrepublik Deutschland", "1 - Bund", 81.98),
        row("08", "Land Baden-Württemberg", "2 - Land", 79.41),
        row("08111", "Stuttgart, Landeshauptstadt", "3 - Kreis", 97.3),
        row("01001", "Kreisfreie Stadt Flensburg", "3 - Kreis", "95,1", land="Land Schleswig-Holstein"),   # Textzelle
        row("01002", "Kreisfreie Stadt Kiel", "3 - Kreis", "", land="Land Schleswig-Holstein"),            # fehlend
        row("08111000", "Stadt Stuttgart", "4 - Gemeinde", 11.1),
        row("01001000", "Stadt Flensburg", "4 - Gemeinde", 22.2, land="Land Schleswig-Holstein"),
        {}, {},
    ]
    return {"Erläuterungen": [{"B": "Daten zur statistischen Auswertung der Breitbandverfügbarkeit"}], "Privathaushalte": rows}


def vgrdl() -> dict:
    head = {"A": "Lfd. Nr.", "B": "EU-Code", "C": "Regional-schlüssel", "D": "Land", "E": "NUTS 1", "F": "NUTS 2",
            "G": "NUTS 3", "H": "Gebietseinheit", "I": "2021", "J": "2022", "K": "2023"}
    title = "2.4 Verfügbares Einkommen der privaten Haushalte einschl. der privaten Organisationen ohne Erwerbszweck je Einwohnerin bzw. Einwohner"

    def row(nr, eu, key, name, vals, level="3"):
        r = {"A": str(nr), "B": eu, "C": key, "D": "XX", "H": name}
        if level:
            r["G"] = level
        r.update(dict(zip("IJK", vals)))
        return r

    rows = [
        {"A": "2   Verfügbares Einkommen der privaten Haushalte einschl. der privaten Organisationen ohne Erwerbszweck"},
        {"A": title},
        {"A": "in EUR"},
        {"H": "Zurück zum Inhaltsverzeichnis"},
        head,
        {"C": ""},
        row(1, "DE1", "08", "Baden-Württemberg", [30000, 31000, 32000], level=""),
        row(3, "DE111", "08111", "Stuttgart, Landeshauptstadt, Stadtkreis", [27000, 28000, 28910]),
        row(4, "DE919", "01001", "Flensburg, Kreisfreie Stadt", [23000, 24000, "24.512 1)"]),          # Textzelle mit Fußnote
        row(5, "DE3", "11", "Berlin", [26000, 27000, 27595]),                                           # Landesschlüssel
        row(6, "DEXXX", "99999", "Kreis ohne Wert", [1, 2, "."]),                                         # Sperrzeichen
        {"A": "444", "B": "DE", "C": "17", "H": "Deutschland", "K": 30069},
    ]
    return {"Impressum": [{"A": "Impressum"}], "2.1": [{"A": "2.1 andere Tabelle"}], "2.4": rows}


if __name__ == "__main__":
    here = Path(__file__).parent
    write_xlsx(here / "breitband_mini.xlsx", breitband())
    write_xlsx(here / "vgrdl_mini.xlsx", vgrdl())
