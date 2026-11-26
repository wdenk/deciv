"""Zensus 2022, Gitterdaten 1 km (Statistisches Bundesamt).

Je Thema eine ZIP mit CSV-Dateien für 10 km, 1 km und 100 m. Gelesen wird nur die 1-km-Datei
(Semikolon, Dezimalkomma, Koordinaten x_mp_1km/y_mp_1km = Zellmitte in EPSG:3035-Metern).

Geheimhaltung: "–" (Wert unterdrückt) und die Markierung "KLAMMERN" in der Spalte
werterlaeuternde_Zeichen (Wert mit eingeschränkter Aussagekraft) lassen die Zelle im Thema
wegfallen. Fehlend heißt fehlend, nie 0; ein echtes "0,00" bleibt 0.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from pathlib import Path

from ..core import denum
from ..core.source import Source, SourceInfo

BASE = "https://www.destatis.de/static/DE/zensus/gitterdaten/"
STICHTAG = "2022-05-15"
FLAG_COL = "werterlaeuternde_Zeichen"
FLAGGED = frozenset({"KLAMMERN"})
X_COL, Y_COL = "x_mp_1km", "y_mp_1km"
MEMBER_1KM = re.compile(r"[_-]1km-Gitter\.csv$")

# Prozentwerte werden zu Anteilen 0..1 und auf 4 Stellen gerundet (hält das Interim klein und
# macht die Gleitkomma-Darstellung eindeutig: 12,3 % -> 0.123, nicht 0.12300000000000001).
SHARE_DIGITS = 4
VALUE_DIGITS = 2  # Durchschnittsalter, Miete in €/m²

# Thema -> ZIP, Spalten je Ausgabeliste ("int", "count", "num" oder "pct") und Quelle der Werte
THEMES: dict[str, dict] = {
    "population": {"zip": "Zensus2022_Bevoelkerungszahl.zip", "cols": {"v": ("Einwohner", "int")}},
    "avg_age": {"zip": "Durchschnittsalter_in_Gitterzellen.zip", "cols": {"v": ("Durchschnittsalter", "num")}},
    "foreign_share": {"zip": "Auslaenderanteil_in_Gitterzellen.zip", "cols": {"v": ("AnteilAuslaender", "pct")}},
    "vacancy": {"zip": "Leerstandsquote_in_Gitterzellen.zip", "cols": {"v": ("Leerstandsquote", "pct")}},
    "owner_share": {"zip": "Eigentuemerquote_in_Gitterzellen.zip", "cols": {"v": ("Eigentuemerquote", "pct")}},
    "rent": {
        "zip": "Durchschnittliche_Nettokaltmiete_und_Anzahl_der_Wohnungen.zip",
        "cols": {"v": ("durchschnMieteQM", "num"), "w": ("AnzahlWohnungen", "count")},
    },
    # Anzahlen je Konfession; Anteil = Kategorie / Summe der drei Kategorien (Spalte „Insgesamt“
    # weicht in der Rasterdatei wegen der Geheimhaltungsrundung häufig von der Summe ab).
    "religion": {
        "zip": "Religion.zip",
        "shares": {"catholic": "Roemisch_katholisch", "protestant": "Evangelisch", "other": "Sonstige_keine_ohneAngabe"},
    },
}


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def read_grid_csv(zip_path: Path):
    """Zeilen (dict je Spaltenname) der 1-km-CSV in `zip_path`; andere Auflösungen bleiben ungelesen."""
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if MEMBER_1KM.search(n)]
        if len(names) != 1:
            raise ValueError(f"{zip_path.name}: erwartet genau eine 1-km-CSV, gefunden {names}")
        text = _decode(z.read(names[0]))
    yield from csv.DictReader(io.StringIO(text, newline=""), delimiter=";")


_THOUSANDS_COMMA = re.compile(r"^\d{1,3}(?:,\d{3})+$")


def _count(text: str | None) -> int | None:
    """Wohnungszahl. Abweichend vom Rest der Datei steht in AnzahlWohnungen das Komma als Tausendertrenner
    ("1,243" = 1243 Wohnungen; Befund an der echten Datei: nur 3-stellige Gruppen nach dem Komma, Höchstwert
    13,520, keine ungetrennte Zahl ab 1000). Der Punkt als Tausendertrenner bleibt über denum erlaubt."""
    if text is not None and _THOUSANDS_COMMA.match(text.strip()):
        return int(text.strip().replace(",", ""))
    return denum.parse_de_int(text)


def _num(text: str | None, kind: str):
    if kind == "count":
        return _count(text)
    v = denum.parse_de_int(text) if kind == "int" else denum.parse_de_number(text)
    if v is None:
        return None
    if kind == "pct":
        return round(v / 100, SHARE_DIGITS)
    if kind == "num":
        return round(v, VALUE_DIGITS)
    return v


def _coord(row: dict) -> tuple[int, int] | None:
    x, y = denum.parse_de_int(row.get(X_COL)), denum.parse_de_int(row.get(Y_COL))
    return None if x is None or y is None else (x, y)


def read_theme(zip_path: Path, spec: dict) -> tuple[dict, dict]:
    """(Listen des Themas, Zähler {"secret", "no_coord"})."""
    shares = spec.get("shares")
    keys = list(shares) if shares else list(spec["cols"])
    out: dict[str, list] = {"x": [], "y": [], **{k: [] for k in keys}}
    secret = no_coord = 0
    for row in read_grid_csv(zip_path):
        xy = _coord(row)
        if xy is None:
            no_coord += 1
            continue
        if row.get(FLAG_COL, "").strip() in FLAGGED:
            secret += 1
            continue
        if shares:
            counts = [denum.parse_de_int(row[c]) for c in shares.values()]
            total = sum(c for c in counts if c is not None)
            if any(c is None for c in counts) or total <= 0:
                secret += 1
                continue
            vals = [round(c / total, SHARE_DIGITS) for c in counts]
        else:
            vals = [_num(row[col], kind) for col, kind in spec["cols"].values()]
            if any(v is None for v in vals):
                secret += 1
                continue
        out["x"].append(xy[0])
        out["y"].append(xy[1])
        for k, v in zip(keys, vals):
            out[k].append(v)
    return out, {"secret": secret, "no_coord": no_coord}


class ZensusGrid(Source):
    info = SourceInfo(
        id="zensus_grid",
        title="Zensus 2022: Gitterdaten, 1-km-Raster",
        publisher="Statistische Ämter des Bundes und der Länder (Zensus 2022)",
        homepage="https://www.zensus2022.de/DE/Ergebnisse-des-Zensus/gitterzellen.html",
        license="Freie Nutzung mit Namensnennung laut Zensus-Seite (Quelle: Zensus 2022, Stichtag 15.05.2022)",
        description="Einwohner, Durchschnittsalter, Ausländeranteil, Leerstandsquote, Eigentümerquote, "
        "Nettokaltmiete und Religion je Gitterzelle von 1 km Kantenlänge (Zellmitte in EPSG:3035), Stichtag "
        "15.05.2022. Geheim gehaltene Zellen („–“, „KLAMMERN“) fehlen; für sie wird nichts geschätzt.",
        used_for=["Kreislinsen: Alter, Ausländeranteil, Leerstand, Eigentümerquote, Miete, Konfession",
                  "Einwohner je Kreis (Plausibilitätsprüfung)"],
    )

    def fetch(self, force=False):
        for spec in THEMES.values():
            self.download(BASE + spec["zip"], spec["zip"], force=force, expect_binary=True)

    def process(self):
        themes, dropped = {}, {}
        for name, spec in THEMES.items():
            themes[name], dropped[name] = read_theme(self.raw_dir / spec["zip"], spec)
        return {
            "vintage": "Zensus 2022 (Stichtag 15.05.2022), Gitter 1 km",
            "stichtag": STICHTAG,
            "_files": [s["zip"] for s in THEMES.values()],
            "dropped": dropped,
            "themes": themes,
        }
