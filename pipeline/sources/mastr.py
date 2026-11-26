"""Marktstammdatenregister (MaStR), Gesamtdatenexport: Kraftwerke mit Koordinaten (Bundesnetzagentur).

Gelesen werden die Einheiten-Dateien für Wind (an Land und auf See), Solar, Wasser, Biomasse, Speicher
(Batterie und Pumpspeicher) sowie Geothermie/Grubengas. Nicht gelesen werden `EinheitenVerbrennung`
(Kohle, Gas, Öl: im Export bei Anlagen ab 50 MW ohne Koordinaten, dafür dient die Quelle `opsd`) und
`EinheitenKernkraft` (laut Export 0 Einheiten in Betrieb; es entsteht keine Kategorie `nuclear`).

Das Gesamt-ZIP (rund 3,3 GB) wird einmal geladen. Die Download-Adresse enthält eine nicht erratbare
Versionsnummer (`Gesamtdatenexport_<JJJJMMTT>_<Version>.zip`) und steht im statischen HTML der Seite
„Datendownload“. Der Datenstand ist das Datum im Dateinamen.

Aufbau der XML-Dateien (am echten Export vom 2026-11-26 geprüft): UTF-16 mit BOM, Wurzel `Einheiten…`,
je Einheit ein Kindelement mit flachen Feldern; Betriebsstatus, Land, Energieträger, Technologie und
Seelage sind Zahlencodes (Klartext in `Katalogwerte.xml`, vor dem Lesen gegen `EXPECTED_CODES`
geprüft); Leistungen in kW mit Punkt als Dezimaltrenner ("3000.000"), Koordinaten in Dezimalgrad mit Punkt.

Eine Anlage ist eine Lokation (`LokationMaStRNummer`): alle Einheiten mit derselben Lokation, auch aus
verschiedenen Dateien (Windpark mit Batteriespeicher), bilden eine Anlage mit mehreren `fuels`. Nur Einheiten
in Betrieb, in Deutschland (`Land` 84; der Export enthält auch österreichische, Schweizer und luxemburgische
Anlagen) und mit Koordinate zählen mit (Kleinanlagen führen aus Datenschutzgründen oft keine). Lokationen
mit weniger als 1 MW Summe fallen weg.

XML-Sicherheit: Gelesen wird mit dem Expat-Parser aus der Standardbibliothek (`xml.parsers.expat`)
unmittelbar, ohne Baum. Jede DOCTYPE-Deklaration (und damit jede Entity-Definition) bricht mit einem
Fehler ab; externe Entities werden nie aufgelöst, die Dateien des Exports haben keinen DOCTYPE.
"""

from __future__ import annotations

import re
import zipfile
from datetime import datetime
from pathlib import Path
from xml.parsers import expat

from ..core.fetch import UnexpectedContentError, url_exists
from ..core.source import Source, SourceInfo

PAGE = "https://www.marktstammdatenregister.de/MaStR/Datendownload"
PAGE_FILE = "Datendownload.html"
# Die Stichtags-Archive liegen unter /Stichtag/ und passen absichtlich nicht.
LINK_RE = re.compile(r"https://download\.marktstammdatenregister\.de/Gesamtdatenexport_(\d{8})_([\d.]+)\.zip")
ZIP_RE = re.compile(r"^Gesamtdatenexport_(\d{8})_([\d.]+)\.zip$")
MIN_ZIP_BYTES = 1_000_000_000  # der Export hat über 3 GB; eine kleine Datei wäre eine Fehlerseite

# Kategorien nach 00 §5.7.12. `Energietraeger` (Code) -> Kategorie; Speicher (2496) trennt `STORAGE_TECHNOLOGIE`.
ENERGIETRAEGER: dict[str, str] = {
    "2497": "wind",
    "2495": "solar",
    "2498": "hydro",
    "2493": "bio",
    "2403": "geothermal",
    "2404": "other",  # Solarthermie
    "2405": "other",  # Klärschlamm
    "2406": "other",  # Grubengas
    "2957": "other",  # Druck aus Gasleitungen
    "2958": "other",  # Druck aus Wasserleitungen
    "2496": "storage",  # Speicher: Kategorie über Technologie
}
STORAGE_TECHNOLOGIE: dict[str, str] = {"1537": "pumped_storage", "524": "battery"}  # sonst "other" (Druckluft, Schwungrad …)

# Codes, auf die dieses Modul baut, mit dem erwarteten Klartext aus Katalogwerte.xml. Weicht der Export ab
# (neu durchnummeriert), bricht process() ab, statt falsch zuzuordnen.
EXPECTED_CODES: dict[str, str] = {
    "35": "In Betrieb",
    "84": "Deutschland",
    "889": "Windenergie auf See",
    "2493": "Biomasse",
    "2495": "Solare Strahlungsenergie",
    "2496": "Speicher",
    "2497": "Wind",
    "2498": "Wasser",
    "2403": "Geothermie",
    "1537": "Pumpspeicher",
    "524": "Batterie",
}
IN_OPERATION = "35"
GERMANY = "84"
OFFSHORE_WIND = "889"  # WindAnLandOderAufSee
AWZ = "1416"  # Bundesland „Ausschließliche Wirtschaftszone“

# Gruppe (Dateiname ohne _<n>.xml) -> Pflichtgruppe. Verbrennung und Kernkraft fehlen mit Absicht.
GROUPS = (
    "EinheitenWind",
    "EinheitenSolar",
    "EinheitenWasser",
    "EinheitenBiomasse",
    "EinheitenStromSpeicher",
    "EinheitenGeothermieGrubengasDruckentspannung",
)
CATALOG_FILE = "Katalogwerte.xml"

MIN_PLANT_MW = 1.0
# Plausibles Fenster für Deutschland samt Ausschließlicher Wirtschaftszone (Nord- und Ostsee).
LON_RANGE = (5.0, 15.6)
LAT_RANGE = (47.0, 56.0)

WANTED = frozenset({
    "EinheitMastrNummer", "LokationMaStRNummer", "Breitengrad", "Laengengrad", "Bruttoleistung",
    "Nettonennleistung", "EinheitBetriebsstatus", "Land", "Bundesland", "Inbetriebnahmedatum",
    "Energietraeger", "Technologie", "Seelage", "WindAnLandOderAufSee", "NameWindpark",
    "NameStromerzeugungseinheit", "Ort",
})


def find_export_url(html: str) -> str:
    """Adresse des aktuellen Gesamtexports im HTML der Download-Seite (bei mehreren der neueste)."""
    found = {m.group(0): (m.group(1), m.group(2)) for m in LINK_RE.finditer(html)}
    if not found:
        raise UnexpectedContentError(f"{PAGE}: keine Gesamtdatenexport-Adresse im HTML (Seite umgebaut?)")
    return max(found, key=lambda url: (found[url], url))


def export_stand(name: str) -> str:
    """Datenstand (JJJJ-MM-TT) aus dem Dateinamen des Exports."""
    m = ZIP_RE.match(name)
    if not m:
        raise ValueError(f"kein MaStR-Gesamtexport: {name!r}")
    return datetime.strptime(m.group(1), "%Y%m%d").date().isoformat()


def dot_number(text: str | None) -> float | None:
    """Zahl aus dem Export: Punkt als Dezimaltrenner ("3000.000", "51.270068"); leer ist None (nie 0).

    Ein Komma bedeutet, dass das Format gewechselt hat (deutsches "1.234,5" ließe sich sonst falsch lesen):
    ValueError statt stiller Fehllesung.
    """
    if text is None or text.strip() == "":
        return None
    text = text.strip()
    if "," in text:
        raise ValueError(f"Komma in einer Zahl des MaStR-Exports: {text!r} (Format geändert?)")
    return float(text)


def iter_records(stream, wanted=WANTED, chunk=1 << 20):
    """Einheiten (dict Feld -> Text, nur `wanted`) einer Export-XML, ohne den Baum aufzubauen.

    Wurzel = Tiefe 1, Einheit = Tiefe 2, Feld = Tiefe 3. DOCTYPE/Entity-Definitionen sind verboten.
    """
    parser = expat.ParserCreate()  # Kodierung aus BOM/Deklaration (UTF-16)
    parser.buffer_text = True
    depth = 0
    cur: dict[str, str] = {}
    field: str | None = None
    buf: list[str] = []
    out: list[dict[str, str]] = []

    def reject(*_args):
        raise ValueError("DOCTYPE/Entity im MaStR-Export: nicht erlaubt")

    def start(name, _attrs):
        nonlocal depth, cur, field, buf
        depth += 1
        if depth == 2:
            cur = {}
        elif depth == 3:
            field = name if name in wanted else None
            buf = []

    def text(data):
        if field is not None and depth == 3:
            buf.append(data)

    def end(_name):
        nonlocal depth, field
        if depth == 3:
            if field is not None:
                cur[field] = "".join(buf).strip()
            field = None
        elif depth == 2:
            out.append(cur)
        depth -= 1

    parser.StartDoctypeDeclHandler = reject
    parser.EntityDeclHandler = reject
    parser.StartElementHandler = start
    parser.CharacterDataHandler = text
    parser.EndElementHandler = end
    while True:
        data = stream.read(chunk)
        parser.Parse(data, not data)
        yield from out
        out.clear()
        if not data:
            return


def _member_order(name: str) -> int:
    m = re.search(r"_(\d+)\.xml$", name)
    return int(m.group(1)) if m else 0


def group_members(names: list[str], group: str) -> list[str]:
    rx = re.compile(re.escape(group) + r"(_\d+)?\.xml")
    return sorted((n for n in names if rx.fullmatch(n)), key=_member_order)


def _year(text: str | None) -> int | None:
    if text and re.match(r"\d{4}-\d{2}-\d{2}", text):
        return int(text[:4])
    return None


class Mastr(Source):
    info = SourceInfo(
        id="mastr",
        title="Marktstammdatenregister: Kraftwerke (Wind, Solar, Wasser, Biomasse, Speicher, Geothermie)",
        publisher="Bundesnetzagentur (Marktstammdatenregister)",
        homepage="https://www.marktstammdatenregister.de/MaStR/Datendownload",
        license="Datenlizenz Deutschland – Namensnennung – Version 2.0 (laut Download-Seite; Quellenvermerk "
        "„Bundesnetzagentur, Marktstammdatenregister, Stand JJJJ-MM-TT, DL-DE/BY-2.0, verändert“)",
        description="Einheiten in Betrieb mit Koordinate aus dem täglich aktualisierten Gesamtdatenexport, zu Anlagen "
        "(Lokationen) zusammengefasst, mit Nettonennleistung je Energieträger. Datenstand ist das Datum des "
        "geladenen Exports (Erstlauf: 2026-11-26). Kohle, Gas und Öl fehlen hier: der Export führt für Anlagen "
        "ab 50 MW keine Koordinaten (siehe Quelle OPSD). Kernkraft: keine Einheit in Betrieb. Kleinanlagen "
        "ohne Koordinate und Lokationen unter 1 MW sind nicht enthalten; Betreibernamen werden nicht gelesen.",
        used_for=["Kraftwerke auf der Karte: Wind (an Land und auf See), Solar, Wasser, Pumpspeicher, Batterie, "
                  "Biomasse, Geothermie"],
    )

    # -- Abruf ------------------------------------------------------------------------------------------

    def cached_exports(self) -> list[Path]:
        """Zwischengespeicherte Exporte, der neueste zuletzt."""
        found = [p for p in self.raw_dir.glob("Gesamtdatenexport_*.zip") if ZIP_RE.match(p.name)]
        return sorted(found, key=lambda p: ZIP_RE.match(p.name).groups())

    def fetch(self, force=False):
        """Lädt den Export, falls kein zwischengespeicherter da ist (dann ohne jede Netzabfrage).

        `force` liest die Seite neu, lädt den dort genannten Export und löscht ältere. Die Seite selbst wird
        mit in den Zwischenspeicher gelegt, damit im Manifest steht, woher die Adresse stammt.
        """
        if self.cached_exports() and not force:
            return
        page = self.download(PAGE, PAGE_FILE, force=True)  # --offline ohne Zwischenspeicher: OfflineError
        url = find_export_url(page.read_text("utf-8", errors="replace"))
        if not url_exists(url):  # HEAD, sonst Range-GET über 1 Byte
            raise UnexpectedContentError(f"{url} ist nicht abrufbar (HEAD und Range-GET ohne Erfolg)")
        name = url.rsplit("/", 1)[1]
        path = self.download(url, name, force=force, expect_binary=True)
        size = path.stat().st_size
        if size < MIN_ZIP_BYTES:
            self.discard(name)  # sonst bliebe die Fehlerseite als „Export“ im Zwischenspeicher
            raise UnexpectedContentError(f"{name}: nur {size} Byte, erwartet über 3 GB")
        for old in self.cached_exports():
            if old.name != name:
                self.discard(old.name)

    # -- Verarbeitung -------------------------------------------------------------------------------------

    @staticmethod
    def _check_catalog(z: zipfile.ZipFile) -> None:
        with z.open(CATALOG_FILE) as f:
            texts = {r.get("Id"): r.get("Wert") for r in iter_records(f, wanted={"Id", "Wert"})}
        wrong = {c: (want, texts.get(c)) for c, want in EXPECTED_CODES.items() if texts.get(c) != want}
        if wrong:
            raise ValueError(f"{CATALOG_FILE}: Codes anders als erwartet {wrong} (Export umnummeriert?)")

    def process(self):
        exports = self.cached_exports()
        if not exports:
            raise FileNotFoundError("kein MaStR-Export im Zwischenspeicher – erst: python -m pipeline fetch mastr")
        zip_path = exports[-1]
        stand = export_stand(zip_path.name)
        locs: dict[str, dict] = {}
        stats = {"units_read": 0, "dropped": {}, "brutto_fallback_units": 0, "units_kept": {}}
        drop = stats["dropped"]

        def dropped(reason: str) -> None:
            drop[reason] = drop.get(reason, 0) + 1

        with zipfile.ZipFile(zip_path) as z:
            self._check_catalog(z)
            names = z.namelist()
            for group in GROUPS:
                members = group_members(names, group)
                if not members:
                    raise ValueError(f"{zip_path.name}: keine Datei der Gruppe {group} (Export umgebaut?)")
                for member in members:
                    with z.open(member) as f:
                        for u in iter_records(f):
                            stats["units_read"] += 1
                            self._add_unit(u, locs, stats, dropped)

        plants = []
        mw_by_cat: dict[str, float] = {}
        plants_by_cat: dict[str, int] = {}
        for loc, a in locs.items():
            total = sum(v["mw"] for v in a["fuels"].values())
            if total < MIN_PLANT_MW:
                dropped("Lokationen unter 1 MW (Anzahl Lokationen)")
                continue
            fuels = {
                cat: {"mw": round(v["mw"], 3), "units": v["units"],
                      "years": [v["y0"], v["y1"]] if v["y0"] is not None else None}
                for cat, v in sorted(a["fuels"].items(), key=lambda kv: (-kv[1]["mw"], kv[0]))
            }
            for cat, v in fuels.items():
                mw_by_cat[cat] = mw_by_cat.get(cat, 0.0) + v["mw"]
                plants_by_cat[cat] = plants_by_cat.get(cat, 0) + 1
            plants.append({
                "id": loc,
                "name": a["name"],
                "operator": None,
                "lon": round(a["lon"] / a["n"], 6),
                "lat": round(a["lat"] / a["n"], 6),
                "offshore": a["offshore"],
                "fuels": fuels,
                "source": "mastr",
            })
        plants.sort(key=lambda p: (-sum(v["mw"] for v in p["fuels"].values()), p["id"]))
        stats["plants"] = len(plants)
        stats["plants_by_category"] = dict(sorted(plants_by_cat.items()))
        stats["mw_by_category"] = {c: round(v, 1) for c, v in sorted(mw_by_cat.items())}
        return {
            "stand": stand,
            "mw_basis": "netto",
            "source": "mastr",
            "plants": plants,
            "stats": stats,
            "vintage": f"MaStR-Gesamtdatenexport, Stand {stand}; Kohle, Gas und Öl nicht enthalten (siehe OPSD)",
            "_files": [zip_path.name],
        }

    @staticmethod
    def _add_unit(u: dict, locs: dict, stats: dict, dropped) -> None:
        if u.get("EinheitBetriebsstatus") != IN_OPERATION:
            return  # in Planung, vorübergehend oder endgültig stillgelegt: keine Zählung, kein Verwerfen
        if u.get("Land") != GERMANY:
            dropped("Ausland")
            return
        lon, lat = dot_number(u.get("Laengengrad")), dot_number(u.get("Breitengrad"))
        if lon is None or lat is None:
            dropped("ohne Koordinate")
            return
        if not (LON_RANGE[0] <= lon <= LON_RANGE[1] and LAT_RANGE[0] <= lat <= LAT_RANGE[1]):
            dropped("Koordinate außerhalb Deutschlands")
            return
        carrier = ENERGIETRAEGER.get(u.get("Energietraeger", ""))
        if carrier is None:
            dropped("Energieträger nicht abgebildet")
            return
        cat = STORAGE_TECHNOLOGIE.get(u.get("Technologie", ""), "other") if carrier == "storage" else carrier
        kw = dot_number(u.get("Nettonennleistung"))
        if kw is None:
            kw = dot_number(u.get("Bruttoleistung"))
            if kw is not None:
                stats["brutto_fallback_units"] += 1
        if kw is None or kw <= 0:
            dropped("ohne Leistung")
            return
        mw = kw / 1000.0  # der Export führt kW
        key = u.get("LokationMaStRNummer") or u.get("EinheitMastrNummer")
        if not key:
            dropped("ohne Lokation und Nummer")
            return
        a = locs.get(key)
        if a is None:
            a = locs[key] = {"lon": 0.0, "lat": 0.0, "n": 0, "fuels": {}, "offshore": False, "best": -1.0, "name": ""}
        a["lon"] += lon
        a["lat"] += lat
        a["n"] += 1
        if (u.get("WindAnLandOderAufSee") == OFFSHORE_WIND or u.get("Seelage") or u.get("Bundesland") == AWZ):
            a["offshore"] = True
        f = a["fuels"].get(cat)
        if f is None:
            f = a["fuels"][cat] = {"mw": 0.0, "units": 0, "y0": None, "y1": None}
        f["mw"] += mw
        f["units"] += 1
        y = _year(u.get("Inbetriebnahmedatum"))
        if y is not None:
            f["y0"] = y if f["y0"] is None else min(f["y0"], y)
            f["y1"] = y if f["y1"] is None else max(f["y1"], y)
        stats["units_kept"][cat] = stats["units_kept"].get(cat, 0) + 1
        if mw > a["best"]:  # Name der größten Einheit der Lokation
            a["best"] = mw
            a["name"] = u.get("NameWindpark") or u.get("NameStromerzeugungseinheit") or u.get("Ort") or ""
