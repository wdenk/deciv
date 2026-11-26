from ..core import profile
from ..core.geo import geojson_rings, load_geojson
from ..core.source import Source, SourceInfo
from .gisco_nuts import scale, scale_label

YEAR = 2024
BASE = "https://gisco-services.ec.europa.eu/distribution/v2/countries/geojson"


def file(prof: profile.Profile | None = None) -> str:
    """Dateiname im GISCO-Maßstab des Profils (derselbe wie für die NUTS-Regionen)."""
    return f"CNTR_RG_{scale(prof)}_{YEAR}_4326.geojson"


def _overlaps(ring, bbox) -> bool:
    """Das Umgebungsrechteck des Rings überschneidet das Fenster (auch wenn kein Punkt darin liegt)."""
    xs = [x for x, _ in ring]
    ys = [y for _, y in ring]
    return min(xs) <= bbox[2] and max(xs) >= bbox[0] and min(ys) <= bbox[3] and max(ys) >= bbox[1]


class GiscoCountries(Source):
    info = SourceInfo(
        id="gisco_countries",
        title=f"GISCO Länder ({scale_label()})",
        publisher="Eurostat GISCO (Geographic Information System of the Commission)",
        homepage="https://ec.europa.eu/eurostat/web/gisco/geodata/administrative-units/countries",
        license="Eurostat/GISCO-Nutzungsbedingungen (Quellenangabe © EuroGeographics für die Verwaltungsgrenzen); nicht geprüft",
        description="Umrisse der Nachbarländer Deutschlands und der übrigen Länder im Kartenfenster (gedämpft dargestellt). "
        "Deutschland selbst kommt aus den NUTS-Regionen und fehlt hier.",
        used_for=["Ausland (Nachbarländer)", "Land und Wasser außerhalb Deutschlands"],
    )

    def fetch(self, force=False):
        self.download(f"{BASE}/{file()}", file(), force=force)

    def process(self):
        p = profile.get()
        countries = []
        for f in load_geojson(self.raw_dir / file()):
            props = f["properties"]
            if props["CNTR_ID"] == p.country:
                continue
            rings = [r for r in geojson_rings(f["geometry"]) if _overlaps(r, p.bbox_lonlat)]
            if rings:
                countries.append({"id": props["CNTR_ID"], "name": props.get("NAME_GERM") or props["NAME_ENGL"], "rings": rings})
        countries.sort(key=lambda c: c["id"])
        return {"vintage": f"GISCO Länder {YEAR}, {scale_label()}", "_files": [file()], "countries": countries}
