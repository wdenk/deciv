"""Deutsche Seehäfen: Güterumschlag (Eurostat mar_go_aa) mit Koordinaten aus UN/LOCODE, ersatzweise Natural Earth."""

from __future__ import annotations

import csv
import re
import unicodedata

from ..core import eurostat
from ..core.geo import load_geojson
from ..core.source import Source, SourceInfo

NE_TAG = "v5.1.2"
LOCODE_URL = "https://raw.githubusercontent.com/datasets/un-locode/main/data/code-list.csv"
NE_URL = f"https://raw.githubusercontent.com/nvkelso/natural-earth-vector/{NE_TAG}/geojson/ne_10m_ports.geojson"
MAR_FILE = "mar_go_aa.tsv.gz"
LOCODE_FILE = "code-list.csv"
NE_FILE = f"{NE_TAG}/ne_10m_ports.geojson"
DE_BBOX = (5.5, 47.0, 15.5, 55.3)  # lon_min, lat_min, lon_max, lat_max: Natural-Earth-Häfen in Deutschland
PORT_CODE = re.compile(r"DE_\d(DE[A-Z]{3})")  # DE_1DEHAM; Pseudocodes (DE, DE_1, DE_1DE888, DE_1DE017 ...) passen nicht
COORD = re.compile(r"(\d{2})(\d{2})([NS])\s+(\d{3})(\d{2})([EW])")


def locode_coord(text: str) -> tuple[float, float] | None:
    """UN/LOCODE "5331N 00956E" (Grad und Minuten) -> (lon, lat) in Dezimalgrad; leer/ungültig -> None."""
    m = COORD.fullmatch((text or "").strip())
    if not m:
        return None
    lat = int(m[1]) + int(m[2]) / 60
    lon = int(m[4]) + int(m[5]) / 60
    return (-lon if m[6] == "W" else lon), (-lat if m[3] == "S" else lat)


def _norm(name: str) -> str:
    text = unicodedata.normalize("NFKD", name.casefold().replace("ß", "ss"))
    return "".join(c for c in text if c.isalnum() and not unicodedata.combining(c))


class PortsEu(Source):
    info = SourceInfo(
        id="ports_eu",
        title="Seehäfen: Güterumschlag (Eurostat mar_go_aa)",
        publisher="Eurostat; UN/LOCODE (UNECE, über datasets/un-locode); Natural Earth",
        homepage="https://ec.europa.eu/eurostat/databrowser/view/mar_go_aa/",
        license="Eurostat: CC BY 4.0; UN/LOCODE und Natural Earth: Lizenz nicht geprüft",
        description="Jährlicher Güterumschlag der deutschen Seehäfen (Tonnen, gesamt, Eingang, Ausgang) aus der Eurostat-Tabelle "
        "mar_go_aa. Koordinaten stammen aus UN/LOCODE, ersatzweise aus Natural Earth 1:10m (Namensgleichheit); Häfen ohne "
        f"Koordinate bleiben ohne Koordinate. Natural Earth ist auf das Release {NE_TAG} festgelegt. Binnenhäfen fehlen.",
        used_for=["Seehäfen auf der Karte"],
    )

    def fetch(self, force=False):
        self.download(eurostat.bulk_url("mar_go_aa"), MAR_FILE, force=force)
        self.download(LOCODE_URL, LOCODE_FILE, force=force)
        self.download(NE_URL, NE_FILE, force=force)

    def _locodes(self) -> dict[str, dict]:
        with open(self.raw_dir / LOCODE_FILE, encoding="utf-8", newline="") as f:
            return {r["Location"]: r for r in csv.DictReader(f) if r["Country"] == "DE"}

    def _ne_ports(self) -> dict[str, tuple[float, float]]:
        out: dict[str, tuple[float, float]] = {}
        for f in load_geojson(self.raw_dir / NE_FILE):
            lon, lat = f["geometry"]["coordinates"][:2]
            if DE_BBOX[0] <= lon <= DE_BBOX[2] and DE_BBOX[1] <= lat <= DE_BBOX[3]:
                out.setdefault(_norm(f["properties"].get("name") or ""), (lon, lat))
        return out

    def process(self):
        values: dict[str, dict[str, dict[str, float | None]]] = {}
        for codes, series in eurostat.read_bulk_tsv(self.raw_dir / MAR_FILE):
            m = PORT_CODE.fullmatch(codes.get("rep_mar", ""))
            if m and codes.get("freq") == "A" and codes.get("unit") == "THS_T" and codes.get("direct") in ("TOTAL", "IN", "OUT"):
                values.setdefault(m[1], {})[codes["direct"]] = series
        hamburg = values.get("DEHAM", {}).get("TOTAL", {})
        years = sorted((p for p, v in hamburg.items() if v is not None and p.isdigit()), key=int)
        if not years:
            raise RuntimeError("mar_go_aa: kein Jahr mit Werten für Hamburg (DEHAM)")
        year = years[-1]

        def tons(code: str, direct: str) -> float | None:
            v = values[code].get(direct, {}).get(year)
            return None if v is None else v * 1000.0  # THS_T -> t

        locodes, ne = self._locodes(), self._ne_ports()
        ports, no_value, no_coord = [], 0, 0
        for code in sorted(values):
            total = tons(code, "TOTAL")
            if total is None:
                no_value += 1
                continue
            row = locodes.get(code[2:], {})
            name = row.get("Name") or code
            coord, source = locode_coord(row.get("Coordinates", "")), "unlocode"
            if coord is None and row:
                coord = ne.get(_norm(row.get("NameWoDiacritics") or "")) or ne.get(_norm(name))
                source = "ne"
            if coord is None:
                source = None
                no_coord += 1
            ports.append({"id": code, "name": name, "tons": total, "inward": tons(code, "IN"), "outward": tons(code, "OUT"),
                          "lon": coord[0] if coord else None, "lat": coord[1] if coord else None, "coord_source": source})
        print(f"    {len(ports)} Häfen mit Umschlag {year} ({no_value} ohne Wert verworfen), "
              f"{len(ports) - no_coord} mit Koordinate, {no_coord} ohne")
        return {"vintage": f"Eurostat mar_go_aa {year}; UN/LOCODE; Natural Earth {NE_TAG}",
                "_files": [MAR_FILE, LOCODE_FILE, NE_FILE], "year": int(year), "ports": ports}
