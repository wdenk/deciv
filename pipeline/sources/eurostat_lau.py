from ..core import profile
from ..core.source import Source, SourceInfo
from ..core.xlsx import num, xlsx_records

URL = (
    "https://ec.europa.eu/eurostat/documents/345175/501971/EU-27-LAU-2025-NUTS-2024.xlsx/"
    "574c9e4a-2dae-99fe-5510-3fd18d8e90c2?t=1771601900130"
)
FILE = "EU-27-LAU-2025-NUTS-2024.xlsx"
SHEET = "DE"


def _ags(text: str) -> str:
    """AGS als 8-stelliger Text. Excel kann sie als Zahl speichern (1001000 statt 01001000)."""
    t = text.strip()
    if t.endswith(".0"):
        t = t[:-2]
    return t.zfill(8) if t else ""


class EurostatLau(Source):
    info = SourceInfo(
        id="eurostat_lau",
        title="Gemeinden (LAU) mit AGS, Einwohnern und NUTS 3 (2024)",
        publisher="Eurostat",
        homepage="https://ec.europa.eu/eurostat/web/nuts/local-administrative-units",
        license="nicht geprüft",
        description="Brückendatei EU-27-LAU-2025-NUTS-2024.xlsx, Blatt DE: je Gemeinde AGS (8 Stellen), nationaler Name, "
        "Einwohner, Fläche, NUTS-3-Region (2024) und Urban-Audit-Kennung. Die ersten fünf Stellen der AGS bilden den "
        "Kreisschlüssel.",
        used_for=["Kreisschlüssel (AGS) zu NUTS 3", "Größter Ort je Kreis", "Gemeindeeinwohner"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        p = profile.get()
        gemeinden, seen, kreise = [], set(), {}
        for r in xlsx_records(self.raw_dir / FILE, "NUTS3", sheet=SHEET):  # nur Blatt DE, gestreamt
            ags, nuts3 = _ags(r.get("LAU CODE", "")), r.get("NUTS3", "")
            if not ags or not p.in_area(nuts3):  # Leerzeilen am Blattende
                continue
            if ags in seen:
                raise ValueError(f"AGS {ags} kommt doppelt vor")
            seen.add(ags)
            if kreise.setdefault(ags[:5], nuts3) != nuts3:
                raise ValueError(f"AGS-Kreis {ags[:5]} in zwei NUTS-3-Regionen: {kreise[ags[:5]]} und {nuts3}")
            pop, area = num(r.get("POPULATION", "")), num(r.get("TOTAL AREA (m2)", ""))
            gemeinden.append({
                "ags": ags,
                "name": r.get("LAU NAME NATIONAL") or r.get("LAU NAME LATIN") or None,
                "nuts3": nuts3,
                "population": None if pop is None else int(pop),
                "area_km2": None if area is None else round(area / 1e6, 4),
                "city_id": r.get("CITY ID") or None,
            })
        gemeinden.sort(key=lambda g: g["ags"])
        return {"vintage": "LAU 2025, NUTS 2024", "_files": [FILE], "gemeinden": gemeinden,
                "kreise": dict(sorted(kreise.items()))}
