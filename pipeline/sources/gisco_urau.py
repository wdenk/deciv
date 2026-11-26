import json

from ..core import nuts, profile
from ..core.source import Source, SourceInfo

URL = "https://gisco-services.ec.europa.eu/distribution/v2/urau/geojson/URAU_LB_2021_4326.geojson"
FILE = "URAU_LB_2021_4326.geojson"


class GiscoUrau(Source):
    info = SourceInfo(
        id="gisco_urau",
        title="Urban-Audit-Stadtpunkte (GISCO URAU 2021)",
        publisher="Eurostat / GISCO",
        homepage="https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units/urban-audit",
        license="nicht geprüft",
        description="Ein Punkt je Stadt (Kennung auf C) und je funktionalem Stadtgebiet (Kennung auf F) mit "
        "NUTS-3-Region. Die NUTS-3-Kennung (Stand 2021) wird auf NUTS 2024 übersetzt. Dient der Kontrolle der Stadtlagen.",
        used_for=["Kontrolle der Stadtkoordinaten"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        p = profile.get()
        with open(self.raw_dir / FILE, encoding="utf-8") as f:
            features = json.load(f)["features"]
        cities = []
        for ft in features:
            pr = ft["properties"]
            n3 = pr.get("NUTS3_2021") or ""
            if not p.in_area(n3):
                continue
            lon, lat = ft["geometry"]["coordinates"][:2]
            cities.append({"urau_code": pr["URAU_CODE"], "name": pr["URAU_NAME"], "nuts3": nuts.to_2024(n3),
                           "lon": lon, "lat": lat})
        return {"vintage": "URAU 2021 (NUTS 3 auf 2024 übersetzt)", "_files": [FILE], "cities": cities}
