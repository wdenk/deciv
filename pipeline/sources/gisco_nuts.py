from ..core import profile
from ..core.geo import geojson_rings, load_geojson
from ..core.nuts import NUTS1_ABBR
from ..core.source import Source, SourceInfo

YEAR = 2024
BASE = "https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson"
FILES = {1: f"NUTS_RG_10M_{YEAR}_4326_LEVL_1.geojson", 3: f"NUTS_RG_10M_{YEAR}_4326_LEVL_3.geojson"}


def ring_centroid(ring: list[tuple[float, float]]) -> tuple[float, float]:
    """Flächengewichteter Schwerpunkt eines Rings (Schnürsenkelformel).

    Ein Ring ohne Fläche (alle Punkte auf einer Linie) fällt auf den Mittelwert seiner Punkte zurück.
    """
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
        cross = x0 * y1 - x1 * y0
        a += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(a) < 1e-12:
        pts = ring[:-1] if len(ring) > 1 and ring[0] == ring[-1] else ring
        return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    return cx / (3 * a), cy / (3 * a)


def _area(ring: list[tuple[float, float]]) -> float:
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:]))) / 2


class GiscoNuts(Source):
    info = SourceInfo(
        id="gisco_nuts",
        title="GISCO NUTS-Regionen 2024 (Bundesländer und Kreise, 1:10 Mio.)",
        publisher="Eurostat GISCO (Geographic Information System of the Commission)",
        homepage="https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units/territorial-units-statistics",
        license="Eurostat/GISCO-Nutzungsbedingungen (Quellenangabe © EuroGeographics für die Verwaltungsgrenzen); nicht geprüft",
        description="Generalisierte Umrisse der NUTS-1-Regionen (Bundesländer) und NUTS-3-Regionen (Kreise) in der "
        "NUTS-Fassung 2024. Sie entscheiden, zu welchem Land und Kreis jedes Hexfeld gehört.",
        used_for=["Karte: Land und Wasser", "Landesgrenzen", "Kreiszuordnung für die Linsen"],
    )

    def fetch(self, force=False):
        for name in FILES.values():
            self.download(f"{BASE}/{name}", name, force=force)

    def _read(self, level):
        for f in load_geojson(self.raw_dir / FILES[level]):
            p = f["properties"]
            if p.get("LEVL_CODE", level) != level or not profile.get().in_area(p["NUTS_ID"]):
                continue
            yield p, geojson_rings(f["geometry"])

    def process(self):
        states = [
            {"fips": p["NUTS_ID"], "abbr": NUTS1_ABBR[p["NUTS_ID"]], "name": p["NUTS_NAME"], "rings": rings}
            for p, rings in self._read(1)
        ]
        counties = []
        for p, rings in self._read(3):
            lon, lat = ring_centroid(max(rings, key=_area))
            counties.append({
                "geoid": p["NUTS_ID"],
                "name": p["NUTS_NAME"],
                "state_fips": p["NUTS_ID"][:3],
                "rings": rings,
                "lon": round(lon, 5),
                "lat": round(lat, 5),
            })
        states.sort(key=lambda s: s["fips"])
        counties.sort(key=lambda c: c["geoid"])
        return {
            "vintage": f"GISCO NUTS {YEAR}, 1:10 Mio.",
            "_files": list(FILES.values()),
            "nuts_version": YEAR,
            "states": states,
            "counties": counties,
        }
