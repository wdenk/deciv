import re

from ..core import profile
from ..core.geo import bbox_intersects, geojson_lines, geojson_rings, load_geojson
from ..core.source import Source, SourceInfo

# Pinned to a release tag so the content (and sha256) cannot change under the same URL.
TAG = "v5.1.2"
BASE = f"https://raw.githubusercontent.com/nvkelso/natural-earth-vector/{TAG}/geojson"
BBOX = profile.get().bbox_lonlat  # lon/lat window: map area plus margin (from the profile)


class NaturalEarth(Source):
    info = SourceInfo(
        id="natural_earth",
        title="Natural Earth 1:10m (Seen und Flüsse)",
        publisher="Natural Earth",
        homepage="https://www.naturalearthdata.com/",
        license="Gemeinfrei",
        description="Große Seen und wichtige Flüsse im Kartenfenster um Deutschland, jeweils die globale Ebene und "
        f"die ergänzende Europa-Ebene. Die Dateien sind an die natural-earth-vector-Version {TAG} gebunden. "
        "Das Ausland kommt aus GISCO (Quelle gisco_countries).",
        used_for=["Seen", "Flüsse"],
    )

    FILES = ["ne_10m_lakes", "ne_10m_lakes_europe", "ne_10m_rivers_lake_centerlines", "ne_10m_rivers_europe"]
    LAKE_FILES = FILES[:2]
    RIVER_FILES = FILES[2:]

    def _path(self, name):
        return f"{TAG}/{name}.geojson"

    def fetch(self, force=False):
        for name in self.FILES:
            self.download(f"{BASE}/{name}.geojson", self._path(name), force=force)

    def _features(self, name):
        return load_geojson(self.raw_dir / self._path(name))

    def process(self):
        lakes = []
        for name in self.LAKE_FILES:
            for f in self._features(name):
                rings = geojson_rings(f["geometry"])
                if rings and bbox_intersects(rings[0], BBOX):
                    lakes.append({"name": f["properties"].get("name"), "rings": rings})
        rivers = []
        for name in self.RIVER_FILES:
            for f in self._features(name):
                p = f["properties"]
                for line in geojson_lines(f["geometry"]):
                    if bbox_intersects(line, BBOX):
                        rivers.append(
                            {"name": p.get("name"), "rank": int(p["scalerank"]) if p.get("scalerank") is not None else 10, "featurecla": p.get("featurecla"), "line": line}
                        )
        return {
            "vintage": f"Natural Earth {TAG} (1:10m)",
            "_files": [self._path(n) for n in self.FILES],
            "lakes": lakes,
            "rivers": rivers,
        }


ROUTE_TOKEN = re.compile(r"^[AB]\d+$")


def route_token(props: dict) -> str | None:
    """German route number ("A7", "B3") from Natural Earth's route fields, else None.

    In Europe `name` is the E-road number (E 45), the national numbers sit in `routeraw` ("E45 A7") and `local`.
    Tokens "A<n>" and "B<n>" are the Autobahn and Bundesstraße numbers; the same tokens exist in other
    countries (Austria A 1), which the builder drops because it keeps only links on German land.
    """
    for field in ("local", "routeraw"):
        for token in str(props.get(field) or "").split():
            if ROUTE_TOKEN.match(token):
                return token
    return None


class NaturalEarthRoads(Source):
    """Natural Earth 1:10m Straßen und Eisenbahnen (Kartenebene). Eine eigene Quelle neben dem 1:50m-Satz, damit
    Land und Wasser der Karte (die der Builder `world` liest) nicht von diesen zwei ~45-MB-Dateien abhängen."""

    info = SourceInfo(
        id="natural_earth_roads",
        title="Natural Earth 1:10m Straßen und Eisenbahnen",
        publisher="Natural Earth",
        homepage="https://www.naturalearthdata.com/",
        license="Gemeinfrei",
        description="Autobahnen, Fernstraßen und Hauptbahnstrecken als 1:10m-Linien im Kartenfenster um Deutschland. "
        "Sie dienen als Kartenschmuck (Straße und Schiene zwischen Hexmittelpunkten), nicht als Statistik: Die Dateien "
        "enthalten keine Verkehrsstärken, die europäischen Straßen tragen kein Länderfeld (das Ausland scheidet der "
        "Builder über die Gebietszugehörigkeit der Zellen aus), und der Bahnbestand ist stark verallgemeinert. "
        f"Die Dateien sind an die natural-earth-vector-Version {TAG} gebunden.",
        used_for=["Autobahnen und Fernstraßen auf der Karte", "Bahnstrecken auf der Karte"],
    )

    FILES = ["ne_10m_roads", "ne_10m_railroads"]

    def _path(self, name):
        return f"{TAG}/{name}.geojson"

    def fetch(self, force=False):
        for name in self.FILES:
            self.download(f"{BASE}/{name}.geojson", self._path(name), force=force)

    def process(self):
        roads, rail, types = [], [], {}
        for f in load_geojson(self.raw_dir / self._path("ne_10m_roads")):
            p = f["properties"]
            if p.get("continent") != "Europe" or p.get("featurecla") == "Ferry" or p.get("type") == "Ferry Route":
                continue
            # Das Feld sov_a3 ist in Europa leer: Deutschland wird über das Fenster und später über die Zellen
            # (owner >= 0) bestimmt, nicht über ein Länderfeld.
            lines = [ln for ln in geojson_lines(f["geometry"]) if bbox_intersects(ln, BBOX)]
            if not lines:
                continue
            types[p.get("type")] = types.get(p.get("type"), 0) + 1
            roads.append({
                "type": p.get("type") or None,            # Major Highway, Secondary Highway, Road
                "name": route_token(p),                   # "A7", "B3" oder None
                "expressway": 1 if p.get("expressway") == 1 else 0,
                "scalerank": p.get("scalerank"),
                "lines": [[(round(x, 4), round(y, 4)) for x, y in ln] for ln in lines],
            })
        for f in load_geojson(self.raw_dir / self._path("ne_10m_railroads")):
            p = f["properties"]
            if p.get("continent") != "Europe" or p.get("featurecla") == "Railroad ferry":
                continue
            # Kein Länderfeld: das Fenster behält auch Linien im Ausland, der Builder schneidet über die Länder.
            lines = [ln for ln in geojson_lines(f["geometry"]) if bbox_intersects(ln, BBOX)]
            if lines:
                rail.append({"scalerank": p.get("scalerank"), "category": p.get("category"),
                             "lines": [[(round(x, 4), round(y, 4)) for x, y in ln] for ln in lines]})
        print(f"    {len(roads)} Straßenobjekte im Kartenfenster ({types}), {len(rail)} Bahnobjekte")
        return {
            "vintage": f"Natural Earth {TAG} (1:10m)",
            "_files": [self._path(n) for n in self.FILES],
            "roads": roads,
            "rail": rail,
        }
