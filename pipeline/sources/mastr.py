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

Wind steht in `stats.in_operation`, `mapped` und `not_mapped` zusätzlich getrennt als `wind_onshore` und `wind_offshore`
(`wind` bleibt die Summe; Einheiten exakt, MW auf Rundung, beim Verarbeiten geprüft). Offshore ist eine Einheit mit
„Windenergie auf See“, Seelage oder Bundesland AWZ (wie das Anlagenkennzeichen `offshore`); Einheiten ganz ohne Lageangabe
werden an Land gebucht und in `stats.wind_unclear` gezählt.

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
    "2407": "Steinkohle",
    "2408": "Braunkohle",
    "2409": "Mineralölprodukte",
    "2410": "Erdgas",
    "2494": "Kernenergie",
}
IN_OPERATION = "35"
GERMANY = "84"
OFFSHORE_WIND = "889"  # WindAnLandOderAufSee
ONSHORE_WIND = "888"  # WindAnLandOderAufSee: „Windenergie an Land“
WIND_PARTS = ("wind_onshore", "wind_offshore")  # Teilsummen von `wind` in stats.in_operation, mapped und not_mapped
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
# Nur für die Statistik `stats.in_operation` gelesen, nie als Anlagen: Kohle, Gas und Öl haben im Export ab 50 MW
# keine Koordinaten (Anlagen dafür: Quelle `opsd`), Kernkraft hat keine Einheit in Betrieb.
STATS_ONLY_GROUPS = ("EinheitenVerbrennung", "EinheitenKernkraft")
STATS_ONLY_CARRIER: dict[str, str] = {
    "2407": "coal_hard", "2408": "coal_lignite", "2410": "gas", "2411": "gas", "2409": "oil",
    "2494": "nuclear", "2412": "other", "2413": "other", "3030": "other",  # Abfall, Wärme, Wasserstoff
}
NOT_MAPPED_STATS_ONLY = "nicht kartiert (Koordinaten fehlen im Export, Anlagen siehe Quelle opsd)"
CATALOG_FILE = "Katalogwerte.xml"

COVERAGE_NOTE = (
    "Die Karte zeigt nur Anlagen mit veröffentlichter Koordinate und ab 1 MW je Lokation; die Summen der kartierten "
    "Anlagen (Anlagenliste, stats.mw_by_category, stats.mapped) sind nicht die installierte Gesamtleistung. Die "
    "Bundessummen aller Einheiten in Betrieb stehen in stats.in_operation, der nicht kartierte Rest mit Gründen in "
    "stats.not_mapped."
)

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
        "ohne Koordinate und Lokationen unter 1 MW sind nicht enthalten. " + COVERAGE_NOTE + " Das Feld operator "
        "ist bei dieser Quelle immer leer: Betreiberangaben sind bei Kleinanlagen Namen von Privatpersonen und "
        "werden deshalb nicht gelesen.",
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
        stats = {"units_read": 0, "dropped": {}, "brutto_fallback_units": 0, "in_operation": {}, "not_mapped": {}}
        drop = stats["dropped"]

        def dropped(reason: str) -> None:
            drop[reason] = drop.get(reason, 0) + 1

        with zipfile.ZipFile(zip_path) as z:
            self._check_catalog(z)
            names = z.namelist()
            for group in GROUPS + STATS_ONLY_GROUPS:
                members = group_members(names, group)
                if not members:
                    raise ValueError(f"{zip_path.name}: keine Datei der Gruppe {group} (Export umgebaut?)")
                for member in members:
                    with z.open(member) as f:
                        for u in iter_records(f):
                            stats["units_read"] += 1
                            self._add_unit(u, locs, stats, dropped, group in STATS_ONLY_GROUPS)

        plants = []
        mapped: dict[str, dict] = {}
        for loc, a in locs.items():
            total = sum(v["mw"] for v in a["fuels"].values())
            if total < MIN_PLANT_MW:
                dropped("Lokationen unter 1 MW (Anzahl Lokationen)")
                for cat, v in [*a["fuels"].items(), *a["parts"].items()]:
                    _reject(stats, cat, "Lokation unter 1 MW", v["mw"], v["units"], locations=1)
                continue
            for cat, v in [*a["fuels"].items(), *a["parts"].items()]:
                m = mapped.setdefault(cat, {"units": 0, "mw": 0.0, "plants": 0})
                m["units"] += v["units"]
                m["mw"] += v["mw"]
                m["plants"] += 1
            fuels = {
                cat: {"mw": round(v["mw"], 3), "units": v["units"],
                      "years": [v["y0"], v["y1"]] if v["y0"] is not None else None}
                for cat, v in sorted(a["fuels"].items(), key=lambda kv: (-kv[1]["mw"], kv[0]))
            }
            plants.append({
                "id": loc,
                "name": a["name"],
                # Immer null: Betreiberangaben sind bei Kleinanlagen Namen von Privatpersonen (Quelle liest sie nicht).
                "operator": None,
                "lon": round(a["lon"] / a["n"], 6),
                "lat": round(a["lat"] / a["n"], 6),
                "offshore": a["offshore"],
                "fuels": fuels,
                "source": "mastr",
            })
        plants.sort(key=lambda p: (-sum(v["mw"] for v in p["fuels"].values()), p["id"]))

        # Abdeckung: je Kategorie in_operation = kartiert + not_mapped (Selbstprüfung vor dem Runden)
        for cat, inop in stats["in_operation"].items():
            nm = stats["not_mapped"].get(cat, {"units": 0, "mw": 0.0})
            mp = mapped.get(cat, {"units": 0, "mw": 0.0})
            if inop["units"] != mp["units"] + nm["units"] or abs(inop["mw"] - mp["mw"] - nm["mw"]) > 1e-6 * max(1.0, inop["mw"]):
                raise ValueError(f"Abdeckung {cat}: in Betrieb {inop} != kartiert {mp} + nicht kartiert {nm}")
        for cat in mapped:
            if cat not in stats["in_operation"]:
                raise ValueError(f"Abdeckung {cat}: kartiert, aber nicht in Betrieb gezählt")
        # Wind ist die Summe aus Land und See: Einheiten exakt, MW auf Rundung (je Tabelle)
        for name, table in (("in_operation", stats["in_operation"]), ("mapped", mapped), ("not_mapped", stats["not_mapped"])):
            w, on, off = (table.get(k, {"units": 0, "mw": 0.0}) for k in ("wind", *WIND_PARTS))
            if w["units"] != on["units"] + off["units"] or abs(w["mw"] - on["mw"] - off["mw"]) > 1e-6 * max(1.0, w["mw"]):
                raise ValueError(f"{name}: wind {w} != wind_onshore {on} + wind_offshore {off}")
        stats["in_operation"] = _rounded(stats["in_operation"])
        stats["not_mapped"] = _rounded(stats["not_mapped"])
        stats["mapped"] = _rounded(mapped)
        if "wind_unclear" in stats:
            stats["wind_unclear"] = {"units": stats["wind_unclear"]["units"], "mw": round(stats["wind_unclear"]["mw"], 3)}
        else:
            stats["wind_unclear"] = {"units": 0, "mw": 0.0}
        stats["plants"] = len(plants)
        # je Kategorie (ohne die Teilsummen von Wind, die wind schon enthält)
        stats["plants_by_category"] = {c: m["plants"] for c, m in sorted(mapped.items()) if c not in WIND_PARTS}
        stats["mw_by_category"] = {c: round(m["mw"], 1) for c, m in sorted(mapped.items()) if c not in WIND_PARTS}
        return {
            "stand": stand,
            "mw_basis": "netto",
            "source": "mastr",
            "coverage_note": COVERAGE_NOTE,
            "plants": plants,
            "stats": stats,
            "vintage": f"MaStR-Gesamtdatenexport, Stand {stand}; Kohle, Gas und Öl nicht enthalten (siehe OPSD)",
            "_files": [zip_path.name],
        }

    @staticmethod
    def _add_unit(u: dict, locs: dict, stats: dict, dropped, stats_only: bool = False) -> None:
        if u.get("EinheitBetriebsstatus") != IN_OPERATION:
            return  # in Planung, vorübergehend oder endgültig stillgelegt: keine Zählung, kein Verwerfen
        if u.get("Land") != GERMANY:
            dropped("Ausland")
            return
        code = u.get("Energietraeger", "")
        carrier = None if stats_only else ENERGIETRAEGER.get(code)
        if stats_only:
            cat = STATS_ONLY_CARRIER.get(code, "other")
        elif carrier is None:
            cat = "other"
        else:
            cat = STORAGE_TECHNOLOGIE.get(u.get("Technologie", ""), "other") if carrier == "storage" else carrier
        kw = dot_number(u.get("Nettonennleistung"))
        fallback = False
        if kw is None:
            kw = dot_number(u.get("Bruttoleistung"))
            fallback = kw is not None
        mw = kw / 1000.0 if kw is not None and kw > 0 else 0.0  # der Export führt kW
        part = None  # Wind: zusätzlich unter wind_onshore / wind_offshore gezählt (`wind` bleibt die Summe)
        if cat == "wind":
            part, unclear = wind_part(u)
            if unclear:
                _tally(stats.setdefault("wind_unclear", {"units": 0, "mw": 0.0}), None, mw)
        cats = (cat, part) if part else (cat,)
        for c in cats:
            _tally(stats["in_operation"], c, mw)  # Bundessumme: unabhängig von Koordinate und Mindestgröße

        def reject(reason: str) -> None:
            for c in cats:
                _reject(stats, c, reason, mw)

        if stats_only:
            reject(NOT_MAPPED_STATS_ONLY)
            return
        if carrier is None:
            dropped("Energieträger nicht abgebildet")
            reject("Energieträger nicht abgebildet")
            return
        if mw <= 0:
            dropped("ohne Leistung")
            reject("ohne Leistung")
            return
        lon, lat = dot_number(u.get("Laengengrad")), dot_number(u.get("Breitengrad"))
        if lon is None or lat is None:
            dropped("ohne Koordinate")
            reject("ohne Koordinate")
            return
        if not (LON_RANGE[0] <= lon <= LON_RANGE[1] and LAT_RANGE[0] <= lat <= LAT_RANGE[1]):
            dropped("Koordinate außerhalb Deutschlands")
            reject("fehlerhafte Koordinate (außerhalb Deutschlands)")
            return
        key = u.get("LokationMaStRNummer") or u.get("EinheitMastrNummer")
        if not key:
            dropped("ohne Lokation und Nummer")
            reject("ohne Lokation und Nummer")
            return
        if fallback:
            stats["brutto_fallback_units"] += 1
        a = locs.get(key)
        if a is None:
            a = locs[key] = {"lon": 0.0, "lat": 0.0, "n": 0, "fuels": {}, "parts": {}, "offshore": False, "best": -1.0,
                             "name": ""}
        if part:
            pt = a["parts"].setdefault(part, {"mw": 0.0, "units": 0})
            pt["mw"] += mw
            pt["units"] += 1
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
        if mw > a["best"]:  # Name der größten Einheit der Lokation
            a["best"] = mw
            a["name"] = u.get("NameWindpark") or u.get("NameStromerzeugungseinheit") or u.get("Ort") or ""


def wind_part(u: dict) -> tuple[str, bool]:
    """(Teilkategorie, Lage unklar) einer Windeinheit. Auf See, wenn `WindAnLandOderAufSee` „auf See“ nennt, eine
    `Seelage` gesetzt ist oder das Bundesland die Ausschließliche Wirtschaftszone ist (dieselbe Regel wie für das
    Anlagenkennzeichen `offshore`). Fehlt jede Lageangabe (weder „an Land“ noch „auf See“ noch Seelage/AWZ), ist die Lage
    unklar: die Einheit wird an Land gebucht (die große Mehrheit; Parks auf See sind immer mit 889 eingetragen), aber in
    `stats.wind_unclear` gezählt, damit die Annahme sichtbar bleibt."""
    if u.get("WindAnLandOderAufSee") == OFFSHORE_WIND or u.get("Seelage") or u.get("Bundesland") == AWZ:
        return "wind_offshore", False
    return "wind_onshore", u.get("WindAnLandOderAufSee") != ONSHORE_WIND


def _tally(table: dict, cat: str | None, mw: float, units: int = 1) -> None:
    t = table if cat is None else table.setdefault(cat, {"units": 0, "mw": 0.0})
    t["units"] += units
    t["mw"] += mw


def _reject(stats: dict, cat: str, reason: str, mw: float, units: int = 1, locations: int = 0) -> None:
    """Einheiten in Betrieb, die nicht im Interim stehen: je Kategorie und Grund (Einheiten und MW)."""
    table = stats["not_mapped"]
    _tally(table, cat, mw, units)
    r = table[cat].setdefault("reason", {}).setdefault(reason, {"units": 0, "mw": 0.0})
    r["units"] += units
    r["mw"] += mw
    if locations:
        r["locations"] = r.get("locations", 0) + locations


def _rounded(table: dict) -> dict:
    """Tabelle mit mw auf 3 Stellen gerundet, Kategorien sortiert (rekursiv über „reason“)."""
    def fix(v):
        out = {k: (round(x, 3) if k == "mw" else (fix(x) if isinstance(x, dict) else x)) for k, x in v.items()}
        return out
    return {cat: fix(v) for cat, v in sorted(table.items())}
