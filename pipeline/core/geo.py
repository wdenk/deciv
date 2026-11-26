"""Small, dependency-free geometry helpers.

Everything on the map lives in "map km": EPSG:3035 (ETRS89 LAEA Europe, see LAEA)
in kilometres, shifted so the top-left of the map is (0, 0) and y points *down*
(like screen coordinates). Both the hex grid and the browser use this space. The
spherical Albers of the US original remains available as MapProjection kind "albers_us".
"""

from __future__ import annotations

import json
import math
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass
from typing import IO, Iterable, Iterator

R_EARTH_KM = 6371.0088


class Albers:
    """Albers equal-area conic, standard USGS parameters for the lower 48."""

    def __init__(self, lat1=29.5, lat2=45.5, lat0=37.5, lon0=-96.0):
        p1, p2, p0 = map(math.radians, (lat1, lat2, lat0))
        self.lon0 = math.radians(lon0)
        self.n = (math.sin(p1) + math.sin(p2)) / 2
        self.c = math.cos(p1) ** 2 + 2 * self.n * math.sin(p1)
        self.rho0 = R_EARTH_KM * math.sqrt(self.c - 2 * self.n * math.sin(p0)) / self.n

    def __call__(self, lon: float, lat: float) -> tuple[float, float]:
        rho = R_EARTH_KM * math.sqrt(self.c - 2 * self.n * math.sin(math.radians(lat))) / self.n
        theta = self.n * (math.radians(lon) - self.lon0)
        return rho * math.sin(theta), self.rho0 - rho * math.cos(theta)

    def inverse(self, x: float, y: float) -> tuple[float, float]:
        """Albers km → (lon, lat)."""
        dy = self.rho0 - y
        rho = math.hypot(x, dy)
        theta = math.atan2(x, dy)
        s = (self.c - (rho * self.n / R_EARTH_KM) ** 2) / (2 * self.n)
        return math.degrees(self.lon0 + theta / self.n), math.degrees(math.asin(max(-1.0, min(1.0, s))))


class AlbersEllipsoid:
    """Ellipsoidal Albers equal-area (Snyder 1987, eqs. 14-3..14-6), output in metres.

    Defaults are EPSG:5070 (NAD83 / Conus Albers): GRS80, lat0 23, lon0 -96,
    standard parallels 29.5 and 45.5. Used to look up rasters such as NLCD.
    """

    def __init__(self, lat1=29.5, lat2=45.5, lat0=23.0, lon0=-96.0, a=6378137.0, inv_f=298.257222101):
        f = 1 / inv_f
        self.a = a
        self.e2 = f * (2 - f)
        self.e = math.sqrt(self.e2)
        self.lon0 = math.radians(lon0)
        p1, p2, p0 = map(math.radians, (lat1, lat2, lat0))
        m1, m2 = self._m(p1), self._m(p2)
        q1, q2, q0 = self._q(p1), self._q(p2), self._q(p0)
        self.n = (m1 * m1 - m2 * m2) / (q2 - q1)
        self.c = m1 * m1 + self.n * q1
        self.rho0 = a * math.sqrt(self.c - self.n * q0) / self.n

    def _m(self, phi: float) -> float:
        s = math.sin(phi)
        return math.cos(phi) / math.sqrt(1 - self.e2 * s * s)

    def _q(self, phi: float) -> float:
        s, e = math.sin(phi), self.e
        return (1 - self.e2) * (s / (1 - self.e2 * s * s) - math.log((1 - e * s) / (1 + e * s)) / (2 * e))

    def __call__(self, lon: float, lat: float) -> tuple[float, float]:
        rho = self.a * math.sqrt(self.c - self.n * self._q(math.radians(lat))) / self.n
        theta = self.n * (math.radians(lon) - self.lon0)
        return rho * math.sin(theta), self.rho0 - rho * math.cos(theta)


class LAEA:
    """Ellipsoidal Lambert Azimuthal Equal Area (EPSG method 9820, IOGP Guidance Note 7-2), metres.

    Defaults are EPSG:3035 (ETRS89-extended / LAEA Europe): GRS80, lat0 52, lon0 10,
    false easting 4 321 000 m, false northing 3 210 000 m.
    """

    def __init__(self, lat0=52.0, lon0=10.0, false_easting=4321000.0, false_northing=3210000.0,
                 a=6378137.0, inv_f=298.257222101):
        f = 1 / inv_f
        self.a = a
        self.e2 = f * (2 - f)
        self.e = math.sqrt(self.e2)
        self.fe, self.fn = false_easting, false_northing
        self.lon0 = math.radians(lon0)
        self.lat0, self.lon0_deg = lat0, lon0
        phi0 = math.radians(lat0)
        self.qp = self._q(math.pi / 2)
        self.beta0 = math.asin(self._q(phi0) / self.qp)
        self.rq = a * math.sqrt(self.qp / 2)
        s0 = math.sin(phi0)
        self.d = a * (math.cos(phi0) / math.sqrt(1 - self.e2 * s0 * s0)) / (self.rq * math.cos(self.beta0))

    def _q(self, phi: float) -> float:
        s, e = math.sin(phi), self.e
        return (1 - self.e2) * (s / (1 - self.e2 * s * s) - math.log((1 - e * s) / (1 + e * s)) / (2 * e))

    def __call__(self, lon: float, lat: float) -> tuple[float, float]:
        beta = math.asin(max(-1.0, min(1.0, self._q(math.radians(lat)) / self.qp)))
        dlon = math.radians(lon) - self.lon0
        sb0, cb0, sb, cb = math.sin(self.beta0), math.cos(self.beta0), math.sin(beta), math.cos(beta)
        b = self.rq * math.sqrt(2 / (1 + sb0 * sb + cb0 * cb * math.cos(dlon)))
        e = self.fe + b * self.d * cb * math.sin(dlon)
        n = self.fn + (b / self.d) * (cb0 * sb - sb0 * cb * math.cos(dlon))
        return e, n

    def inverse(self, e: float, n: float) -> tuple[float, float]:
        """(E, N) in metres → (lon, lat)."""
        x, y = e - self.fe, n - self.fn
        rho = math.hypot(x / self.d, self.d * y)
        if rho == 0.0:  # the origin itself: C = 0 and the formulas below would divide by zero
            return self.lon0_deg, self.lat0
        c = 2 * math.asin(min(1.0, rho / (2 * self.rq)))
        sb0, cb0, sc, cc = math.sin(self.beta0), math.cos(self.beta0), math.sin(c), math.cos(c)
        beta_p = math.asin(max(-1.0, min(1.0, cc * sb0 + self.d * y * sc * cb0 / rho)))
        lon = self.lon0 + math.atan2(x * sc, self.d * rho * cb0 * cc - self.d * self.d * y * sb0 * sc)
        # GN 7-2 series for the latitude, truncated after e^6: residual below 1e-8 degrees (~1 mm)
        e2, e4, e6 = self.e2, self.e2 ** 2, self.e2 ** 3
        lat = (beta_p
               + (e2 / 3 + 31 * e4 / 180 + 517 * e6 / 5040) * math.sin(2 * beta_p)
               + (23 * e4 / 360 + 251 * e6 / 3780) * math.sin(4 * beta_p)
               + (761 * e6 / 45360) * math.sin(6 * beta_p))
        return math.degrees(lon), math.degrees(lat)


@dataclass
class MapProjection:
    """lon/lat → map km (origin top-left, y down).

    `native` is the projection plane in km with y up: kind "laea" is LAEA (E/1000, N/1000),
    by default EPSG:3035, `params` overriding its arguments; kind "albers_us" is the
    spherical US Albers of the original (km). `to_dict` round-trips through MapProjection(**d).
    """

    min_x: float
    max_y: float
    margin: float
    kind: str = "laea"
    params: dict | None = None
    epsg: int | None = None

    def __post_init__(self):
        if self.kind == "laea":
            self._plane = LAEA(**(self.params or {}))
        elif self.kind == "albers_us":
            self._plane = Albers(**(self.params or {}))
        else:
            raise ValueError(f"unknown projection kind {self.kind!r} (known: laea, albers_us)")

    def native(self, lon: float, lat: float) -> tuple[float, float]:
        """lon/lat → km in the projection plane (y up)."""
        x, y = self._plane(lon, lat)
        return (x / 1000, y / 1000) if self.kind == "laea" else (x, y)

    def from_native(self, xn: float, yn: float) -> tuple[float, float]:
        """Projection-plane km → map km."""
        return xn - self.min_x + self.margin, self.max_y - yn + self.margin

    def __call__(self, lon: float, lat: float) -> tuple[float, float]:
        return self.from_native(*self.native(lon, lat))

    def inverse(self, x: float, y: float) -> tuple[float, float]:
        """map km → (lon, lat)."""
        xn, yn = x + self.min_x - self.margin, self.max_y + self.margin - y
        if self.kind == "laea":
            return self._plane.inverse(xn * 1000, yn * 1000)
        return self._plane.inverse(xn, yn)

    def to_dict(self) -> dict:
        return {"min_x": self.min_x, "max_y": self.max_y, "margin": self.margin,
                "kind": self.kind, "params": dict(self.params) if self.params else None, "epsg": self.epsg}


def ring_contains(ring: list[tuple[float, float]], x: float, y: float) -> bool:
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


class Shape:
    """A (multi)polygon as a bag of rings; even-odd rule handles holes."""

    def __init__(self, rings: Iterable[list[tuple[float, float]]]):
        self.rings = [r for r in rings if len(r) >= 3]
        xs = [p[0] for r in self.rings for p in r] or [0]
        ys = [p[1] for r in self.rings for p in r] or [0]
        self.bbox = (min(xs), min(ys), max(xs), max(ys))

    def contains(self, x: float, y: float) -> bool:
        x0, y0, x1, y1 = self.bbox
        if x < x0 or x > x1 or y < y0 or y > y1:
            return False
        inside = False
        for r in self.rings:
            if ring_contains(r, x, y):
                inside = not inside
        return inside


class ShapeIndex:
    """Bucket shapes by coarse grid square so point lookups only test a few shapes."""

    def __init__(self, shapes: list[Shape], cell_km: float = 100.0):
        self.shapes = shapes
        self.cell = cell_km
        self.buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
        for k, s in enumerate(shapes):
            x0, y0, x1, y1 = s.bbox
            for gx in range(int(x0 // cell_km), int(x1 // cell_km) + 1):
                for gy in range(int(y0 // cell_km), int(y1 // cell_km) + 1):
                    self.buckets[(gx, gy)].append(k)

    def locate(self, x: float, y: float) -> int:
        for k in self.buckets.get((int(x // self.cell), int(y // self.cell)), ()):
            if self.shapes[k].contains(x, y):
                return k
        return -1


# --- file formats -----------------------------------------------------------

KML_NS = "{http://www.opengis.net/kml/2.2}"


def read_kml_placemarks(fileobj: IO[bytes]) -> Iterator[tuple[dict, list[list[tuple[float, float]]]]]:
    """Yield (properties, rings) for each Placemark in a Census cartographic KML."""
    for _, el in ET.iterparse(fileobj):
        if el.tag != KML_NS + "Placemark":
            continue
        props = {sd.get("name"): (sd.text or "") for sd in el.iter(KML_NS + "SimpleData")}
        rings = []
        for coords in el.iter(KML_NS + "coordinates"):
            pts = []
            for tok in (coords.text or "").split():
                lon, lat = tok.split(",")[:2]
                pts.append((round(float(lon), 5), round(float(lat), 5)))
            rings.append(pts)
        yield props, rings
        el.clear()


def geojson_rings(geom: dict) -> list[list[tuple[float, float]]]:
    t, c = geom["type"], geom["coordinates"]
    polys = [c] if t == "Polygon" else c if t == "MultiPolygon" else []
    return [[(round(x, 5), round(y, 5)) for x, y, *_ in ring] for poly in polys for ring in poly]


def geojson_lines(geom: dict) -> list[list[tuple[float, float]]]:
    t, c = geom["type"], geom["coordinates"]
    lines = [c] if t == "LineString" else c if t == "MultiLineString" else []
    return [[(round(x, 5), round(y, 5)) for x, y, *_ in line] for line in lines]


def load_geojson(path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)["features"]


def bbox_intersects(points: Iterable[tuple[float, float]], bbox: tuple[float, float, float, float]) -> bool:
    x0, y0, x1, y1 = bbox
    return any(x0 <= x <= x1 and y0 <= y <= y1 for x, y in points)
