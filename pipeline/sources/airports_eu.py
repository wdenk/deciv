"""Deutsche Flughäfen: Fluggäste und Fracht (Eurostat avia_paoa, avia_gooa) mit Koordinaten aus OurAirports."""

from __future__ import annotations

import csv
import re

from ..core import eurostat
from ..core.source import Source, SourceInfo

PAOA_FILE = "avia_paoa.tsv.gz"
GOOA_FILE = "avia_gooa.tsv.gz"
AIRPORTS_FILE = "airports.csv"
AIRPORTS_URL = "https://davidmegginson.github.io/ourairports-data/airports.csv"
AIRPORT_CODE = re.compile(r"DE_([A-Z0-9]{4})")


class AirportsEu(Source):
    info = SourceInfo(
        id="airports_eu",
        title="Flughäfen: Fluggäste und Fracht (Eurostat avia_paoa, avia_gooa)",
        publisher="Eurostat; OurAirports",
        homepage="https://ec.europa.eu/eurostat/databrowser/view/avia_paoa/",
        license="Eurostat: CC BY 4.0; OurAirports: Lizenz nicht geprüft",
        description="Jährlich beförderte Fluggäste (PAS_CRD, ein- und aussteigend, Personen) und Fracht samt Post "
        "(FRM_LD_NLD, Tonnen) der deutschen Flughäfen aus Eurostat. Koordinaten, IATA-Code und Ort stammen aus der "
        "OurAirports-Liste (Zuordnung über den ICAO-Code); Flughäfen ohne Treffer fehlen.",
        used_for=["Flughäfen auf der Karte"],
    )

    def fetch(self, force=False):
        self.download(eurostat.bulk_url("avia_paoa"), PAOA_FILE, force=force)
        self.download(eurostat.bulk_url("avia_gooa"), GOOA_FILE, force=force)
        self.download(AIRPORTS_URL, AIRPORTS_FILE, force=force)

    def _read(self, file: str, unit: str, measure: str) -> dict[str, dict[str, float | None]]:
        out: dict[str, dict[str, float | None]] = {}
        for codes, series in eurostat.read_bulk_tsv(self.raw_dir / file):
            m = AIRPORT_CODE.fullmatch(codes.get("rep_airp", ""))
            if (m and codes.get("freq") == "A" and codes.get("unit") == unit and codes.get("tra_meas") == measure
                    and codes.get("schedule") == "TOTAL" and codes.get("tra_cov") == "TOTAL"):
                out[m[1]] = series
        return out

    def _ourairports(self) -> dict[str, dict]:
        by_icao: dict[str, dict] = {}
        by_ident: dict[str, dict] = {}
        with open(self.raw_dir / AIRPORTS_FILE, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["iso_country"] != "DE" or not r["latitude_deg"] or not r["longitude_deg"]:
                    continue
                if r["icao_code"]:
                    by_icao.setdefault(r["icao_code"], r)
                by_ident.setdefault(r["ident"], r)
        return {**by_ident, **by_icao}  # ICAO-Code hat Vorrang vor ident

    def process(self):
        pas = self._read(PAOA_FILE, "PAS", "PAS_CRD")
        cargo = self._read(GOOA_FILE, "T", "FRM_LD_NLD")
        frankfurt = pas.get("EDDF", {})
        years = sorted((p for p, v in frankfurt.items() if v is not None and p.isdigit()), key=int)
        if not years:
            raise RuntimeError("avia_paoa: kein Jahr mit Fluggästen für Frankfurt (DE_EDDF)")
        year, prev = years[-1], str(int(years[-1]) - 1)
        ours = self._ourairports()

        def value(table, code, period):
            return table.get(code, {}).get(period)

        airports, unmatched = [], []
        for code in sorted(set(pas) | set(cargo)):
            p, p0, c = value(pas, code, year), value(pas, code, prev), value(cargo, code, year)
            if p is None and c is None:
                continue
            row = ours.get(code)
            if row is None:
                unmatched.append(code)
                continue
            airports.append({"id": code, "iata": row["iata_code"] or None, "name": row["name"], "city": row["municipality"] or None,
                             "passengers": None if p is None else int(p), "passengers_prev": None if p0 is None else int(p0),
                             "cargo_t": c, "lon": float(row["longitude_deg"]), "lat": float(row["latitude_deg"])})
        total = len(airports) + len(unmatched)
        print(f"    {total} Flughäfen mit Werten {year}, {len(airports)} mit OurAirports-Treffer "
              f"({100 * len(airports) / total:.0f} %), ohne Treffer: {', '.join(unmatched) or '-'}")
        return {"vintage": f"Eurostat avia_paoa/avia_gooa {year}; OurAirports", "_files": [PAOA_FILE, GOOA_FILE, AIRPORTS_FILE],
                "year": int(year), "airports": airports}
