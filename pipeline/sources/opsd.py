"""Open Power System Data: konventionelle Kraftwerke Deutschlands (Stand 2020-10-01), nur Kohle, Gas und Öl.

Der MaStR-Gesamtexport führt für Kohle-, Gas- und Ölanlagen ab 50 MW keine Koordinaten (Quelle `mastr`);
diese Liste (Bundesnetzagentur-Kraftwerksliste und Umweltbundesamt, von OPSD zusammengeführt) hat sie
dagegen für alle Zeilen. Nachteil: Der Datenstand ist 2020 und wird nicht mehr fortgeschrieben, seither
stillgelegte oder neu gebaute Blöcke sind nicht abgebildet. Das steht in `vintage`, in `stand` und in der
Quellenbeschreibung.

Verwendet wird das Feld `status`: nur `operating` zählt. Blöcke mit `reserve`, `seasonal_conservation`,
`special_case`, `shutdown_temporary` und `shutdown` (mit Stilllegungsjahr in `shutdown`) fallen weg; die
Zahl je Status steht in `stats`. Weitere Energieträger (Wasser, Kernenergie, Müll, Biomasse, sonstige) und
Zeilen außerhalb Deutschlands (die Datei enthält AT, LU, CH) werden nicht übernommen: Wasser, Biomasse
und Speicher kommen aus `mastr`, Kernkraft gibt es nicht mehr.

Die Zeilen sind Blöcke; sie werden je Kraftwerk (Name nach BNetzA und Koordinate) zu einer Anlage
zusammengefasst, `units` zählt Blöcke. Leistung ist die Nettonennleistung nach BNetzA
(`capacity_net_bnetza`); fehlt sie, gilt ersatzweise die Bruttoleistung nach UBA (Anzahl in `stats`).
"""

from __future__ import annotations

import csv
import re

from ..core.source import Source, SourceInfo

URL = "https://data.open-power-system-data.org/conventional_power_plants/2020-10-01/conventional_power_plants_DE.csv"
FILE = "conventional_power_plants_DE.csv"
STAND = "2020-10-01"
COUNTRY = "DE"

# `energy_source` -> Kategorie (00 §5.7.12). Braun- und Steinkohle sind beide `coal`.
ENERGY_SOURCE = {"Hard coal": "coal", "Lignite": "coal", "Natural gas": "gas", "Oil": "oil"}
OPERATING = "operating"


def dot_number(text: str | None) -> float | None:
    """Zahl der OPSD-Datei: Punkt als Dezimaltrenner ("294.0", "6.615041000000001"); leer ist None (nie 0).
    Ein Komma deutet auf ein anderes Format: ValueError statt stiller Fehllesung."""
    if text is None or text.strip() == "":
        return None
    text = text.strip()
    if "," in text:
        raise ValueError(f"Komma in einer Zahl der OPSD-Datei: {text!r} (Format geändert?)")
    return float(text)


def _year(text: str | None) -> int | None:
    """Jahr aus "2003.0" (die Datei führt Jahre als Gleitkommazahl)."""
    value = dot_number(text)
    return None if value is None else int(value)


def _name(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class Opsd(Source):
    info = SourceInfo(
        id="opsd",
        title="OPSD: konventionelle Kraftwerke Deutschland (Stand 2020-10-01, veraltet)",
        publisher="Open Power System Data (Primärdaten: Bundesnetzagentur, Umweltbundesamt)",
        homepage="https://data.open-power-system-data.org/conventional_power_plants/2020-10-01",
        license="Namensnennung laut OPSD-Datenpaket: „Open Power System Data. 2020. Data Package Conventional power "
        "plants. Version 2020-10-01. https://doi.org/10.25832/conventional_power_plants/2020-10-01“; "
        "Lizenztext der Daten nicht geprüft (Code des Repositorys: MIT)",
        description="Kohle-, Gas- und Ölkraftwerke in Betrieb (Status „operating“) mit Koordinate und Nettonennleistung "
        "je Block, zu Kraftwerken zusammengefasst. ACHTUNG, Datenstand 2020-10-01: Blöcke, die seither stillgelegt "
        "wurden (zum Beispiel beim Kohleausstieg), sind noch enthalten, Neubauten fehlen. Nur Kohle, Gas und Öl; "
        "Wasser, Biomasse, Speicher, Wind und Solar kommen aus dem Marktstammdatenregister.",
        used_for=["Kraftwerke auf der Karte: Kohle, Gas, Öl (Stand 2020)"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        plants: dict[tuple, dict] = {}
        stats = {"rows": 0, "not_operating": {}, "other_fuel": {}, "foreign": 0, "no_capacity": 0,
                 "gross_fallback_blocks": 0, "kept_blocks": 0}
        with open(self.raw_dir / FILE, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                stats["rows"] += 1
                if row["country"] != COUNTRY:
                    stats["foreign"] += 1
                    continue
                status = row["status"]
                if status != OPERATING:
                    stats["not_operating"][status] = stats["not_operating"].get(status, 0) + 1
                    continue
                cat = ENERGY_SOURCE.get(row["energy_source"])
                if cat is None:
                    stats["other_fuel"][row["energy_source"]] = stats["other_fuel"].get(row["energy_source"], 0) + 1
                    continue
                mw = dot_number(row["capacity_net_bnetza"])
                if mw is None:
                    mw = dot_number(row["capacity_gross_uba"])
                    if mw is not None:
                        stats["gross_fallback_blocks"] += 1
                if mw is None or mw <= 0:
                    stats["no_capacity"] += 1
                    continue
                lat, lon = dot_number(row["lat"]), dot_number(row["lon"])
                if lat is None or lon is None:
                    raise ValueError(f"{row['id']}: Koordinate fehlt (die Datei von 2020 hat sie sonst für alle Zeilen)")
                name = _name(row["name_bnetza"])
                a = plants.get((name, round(lat, 5), round(lon, 5)))
                if a is None:
                    a = plants[(name, round(lat, 5), round(lon, 5))] = {
                        "id": row["id"], "name": name, "operator": _name(row["company"]) or None,
                        "lon": round(lon, 6), "lat": round(lat, 6), "fuels": {}}
                v = a["fuels"].setdefault(cat, {"mw": 0.0, "units": 0, "y0": None, "y1": None})
                v["mw"] += mw
                v["units"] += 1
                y = _year(row["commissioned"])
                if y is not None:
                    v["y0"] = y if v["y0"] is None else min(v["y0"], y)
                    v["y1"] = y if v["y1"] is None else max(v["y1"], y)
                stats["kept_blocks"] += 1

        out = []
        mw_by_cat: dict[str, float] = {}
        for a in plants.values():
            fuels = {
                cat: {"mw": round(v["mw"], 3), "units": v["units"],
                      "years": [v["y0"], v["y1"]] if v["y0"] is not None else None}
                for cat, v in sorted(a["fuels"].items(), key=lambda kv: (-kv[1]["mw"], kv[0]))
            }
            for cat, v in fuels.items():
                mw_by_cat[cat] = mw_by_cat.get(cat, 0.0) + v["mw"]
            out.append({"id": a["id"], "name": a["name"], "operator": a["operator"], "lon": a["lon"], "lat": a["lat"],
                        "offshore": False, "fuels": fuels, "source": "opsd"})
        out.sort(key=lambda p: (-sum(v["mw"] for v in p["fuels"].values()), p["id"]))
        stats["plants"] = len(out)
        stats["mw_by_category"] = {c: round(v, 1) for c, v in sorted(mw_by_cat.items())}
        return {
            "stand": STAND,
            "mw_basis": "netto",
            "source": "opsd",
            "plants": out,
            "stats": stats,
            "vintage": f"OPSD, Stand {STAND} (veraltet: seither stillgelegte Blöcke können noch enthalten sein); "
            "nur Kohle, Gas und Öl",
            "_files": [FILE],
        }
