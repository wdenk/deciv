"""The map itself: hex grid, land/water, relief, land cover, states, counties, rivers.

Also saves interim "_world" (grid + projection + per-cell state/county/water/cover)
so the other builders can drop their data onto the same hexes.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

from ..core import profile
from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import SQRT3, HexGrid
from ..core.store import load_interim, save_interim, write_web

REQUIRES = ["gisco_nuts", "gisco_countries", "natural_earth", "etopo", "worldcover"]
PRODUCES = ["_world", "world.json"]

# All area- and scale-dependent values (radius, margin, projection, raster step, relief, coast depth, urban
# threshold, river rank) come from profile.get(); see pipeline/core/profile.py.

# Cell owner codes (besides state index >= 0)
WATER, FOREIGN = -1, -2

# --- tables (written to world.json so the frontend and Almanac read one definition) ---------

LAND, OCEAN, COAST, LAKE = range(4)
TIDAL_SEA_SHARE = 0.5  # share of ETOPO samples below 0 m that keeps a sea-centred hex as water
FLAT, HILLS, MOUNTAINS, PEAKS = range(4)
LAND_MIN_ALT_M = -100  # ETOPO samples below this inside a land hex are treated as sea floor

# Calibration and city points and the lowland Länder are profile fields (calibration_relief, calibration_urban,
# lowland_states), checked by check(). Share of the lowland Länder's land hexes that should be flat (Review
# focus 1 of P3d: a threshold fitted to a few points must not tilt whole landscapes).
LOWLAND_MIN_FLAT = 0.95


def de_number(v: float, digits: int | None = None) -> str:
    """German number text: thousands dot, decimal comma. digits=None prints at most two decimals and drops
    trailing zeros (2300 → "2.300", 42.5 → "42,5"); otherwise exactly `digits` decimals (0.6667, 2 → "0,67")."""
    s = f"{v:,.{2 if digits is None else digits}f}"
    if digits is None and "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.translate(str.maketrans(",.", ".,"))


def water_table(p: profile.Profile) -> list[dict]:
    depth = de_number(abs(p.coast_depth_m))
    return [
        {"id": LAND, "name": "Land", "rule": "Mindestens 4 der 7 Stichproben des Hex (Mitte und 6 Punkte) liegen in "
         "den GISCO-Umrissen eines Landes oder des Auslands, außer die Mitte liegt im Meer und das ETOPO1-Mittel ist "
         "höchstens 0 m oder mindestens die Hälfte der ETOPO1-Punkte liegt unter dem Meeresspiegel (schmale Buchten "
         "und Förden bleiben Wasser)."},
        {"id": OCEAN, "name": "Meer", "color": "#1b4266", "rule": f"Meer tiefer als {depth} m (ETOPO1-Mittel) und "
         "nicht neben Land."},
        {"id": COAST, "name": "Küste", "color": "#2d6d97", "rule": f"Meer neben einem Land-Hex oder flacher als "
         f"{depth} m (ETOPO1-Mittel)."},
        {"id": LAKE, "name": "See", "color": "#3a80b0", "rule": "Wasser-Hex (die meisten seiner 7 Stichproben "
         "außerhalb von Land), dessen Seepunkte (Natural Earth 1:10m) die Meerpunkte überwiegen oder dessen "
         "ETOPO1-Mittel über dem Meeresspiegel liegt."},
    ]


WATER_NOTE = (
    "Die GISCO-Umrisse der Länder und des Auslands stammen aus derselben Quelle, die Seen aus Natural Earth 1:10m; "
    "sie treffen sich nicht überall genau. Ein Meer-Hex, dessen ETOPO1-Mittel über dem Meeresspiegel liegt (und "
    "dessen Punkte zu weniger als der Hälfte darunter), wird Land, wenn mindestens 4 seiner 6 Nachbarn Land sind "
    "oder es zugleich an eigenes und an ausländisches Land grenzt; es übernimmt den häufigsten Eigentümer seiner "
    "Nachbarn. Schmale Stauseen, die weniger als ein halbes Hex bedecken, sind Land, und ihr Fluss wird "
    "hindurchgezeichnet. Buchten bleiben Wasser, wenn die Hex-Mitte im Meer liegt und das ETOPO1-Mittel höchstens 0 m "
    "beträgt oder mindestens die Hälfte der ETOPO1-Punkte unter dem Meeresspiegel liegt. Die Höhe eines Meer-Hex "
    "ist das Mittel seiner ETOPO1-Punkte unter dem Meeresspiegel (die Wassertiefe)."
)


def relief_table(p: profile.Profile) -> list[dict]:
    r = p.relief
    return [
        {"id": FLAT, "name": "Flach", "rule": f"Standardabweichung der Höhe im Hex unter {de_number(r.hills_std_m)} m."},
        {"id": HILLS, "name": "Hügel", "rule": f"Standardabweichung der Höhe ab {de_number(r.hills_std_m)} m."},
        {"id": MOUNTAINS, "name": "Berge", "rule": f"Standardabweichung der Höhe ab {de_number(r.mountains_std_m)} m "
         f"oder mittlere Höhe ab {de_number(r.mountains_mean_m)} m."},
        {"id": PEAKS, "name": "Gipfel", "rule": f"Mittlere Höhe ab {de_number(r.peaks_mean_m)} m (Hochgebirge)."},
    ]


def relief_note(p: profile.Profile, per_hex: float) -> str:
    r = p.relief
    return (
        f"Aus ETOPO1-Punkten im Abstand von {p.etopo_stride} Bogenminute{'n' if p.etopo_stride != 1 else ''} "
        f"(im Mittel {de_number(per_hex, 0)} je Land-Hex) mit Höhe ab {de_number(LAND_MIN_ALT_M)} m, damit Buchten "
        "und Meeresboden nicht zählen; gibt es keine solchen Punkte, zählen alle. Ein Hügel- oder Berg-Hex wird eine "
        f"Stufe flacher, wenn die unteren {de_number(100 * r.valley_low_share)} % seiner Höhenpunkte (mindestens "
        f"{r.valley_min_samples}) unter {de_number(r.valley_max_alt_m)} m liegen und weniger als "
        f"{de_number(r.valley_span_m)} m auseinander (ein Talboden mit Hang am Rand). Wasser-Hexe sind immer flach."
    )

# --- land cover ------------------------------------------------------------------------------
# One scheme per land-cover raster; the raster interim's "scheme" picks it. Cover ids and keys are fixed by
# docs/DATA_CONTRACTS.md; "codes" are the raster classes behind each id (world.json tables.cover[].<scheme>).
#   cover:     (id, key, name, colour, codes, rule)
#   groups:    classes competing for the dominant cover, dict order breaks ties (urban is decided first)
#   forest_id: forest class → cover id (the largest forest class wins)
#   open_land: groups whose sum the forest group must exceed to win (tree cover is not forest area)
#   group_id:  other groups → cover id
#   urban:     classes counted against the urban threshold (profile urban_min_pct, % of the hex's land)
#   pct:       per-hex shares written to world.json pct (% of land)
#   ignore:    classes that count neither as land nor in any share (water, no data)
NOT_FOREST = (" außer der Baumbedeckung, und die Baumbedeckung ist nicht größer als Ackerland (40) und Grasland (30) "
              "zusammen (sonst Mischwald).")
COVER_SCHEMES: dict[str, dict] = {
    "worldcover": {
        "cover": [
            (1, "forest_deciduous", "Laubwald", "#4f7a35", [],
             "WorldCover trennt Laub- und Nadelwald nicht; diese Klasse wird nicht vergeben."),
            (2, "forest_evergreen", "Nadelwald", "#2f5a3a", [],
             "WorldCover trennt Laub- und Nadelwald nicht; diese Klasse wird nicht vergeben."),
            (3, "forest_mixed", "Mischwald", "#43703f", [10],
             "Baumbedeckung (10) ist größer als Ackerland (40) und Grasland (30) zusammen und mindestens so groß "
             "wie jede andere Gruppe. WorldCover misst Baumbedeckung, nicht Waldfläche (auch Parks, Obstwiesen, "
             "Feldgehölze), und trennt Laub- und Nadelwald nicht, daher ist jeder Wald Mischwald."),
            (4, "scrub", "Gebüsch und Heide", "#c9b07a", [20], "Strauchland (20) ist die größte Gruppe" + NOT_FOREST),
            (5, "grassland", "Grasland", "#a9b35a", [100],
             "Moose und Flechten (100) sind die größte Gruppe" + NOT_FOREST),
            (6, "pasture", "Grünland", "#8fb04e", [30],
             "Grasland (30), überwiegend Wiesen und Weiden, ist die größte Gruppe" + NOT_FOREST),
            (7, "cropland", "Acker", "#c2b84e", [40], "Ackerland (40) ist die größte Gruppe" + NOT_FOREST),
            (8, "wetland", "Feuchtgebiet", "#4f8a6e", [90, 95],
             "Krautige Feuchtgebiete (90) und Mangroven (95) zusammen sind die größte Gruppe" + NOT_FOREST),
            (9, "urban", "Siedlung", "#8a8378", [50],
             "Bebaute Fläche (50) macht mindestens {urban} % der Landfläche des Hex aus, gleich was sonst dort liegt."),
            (10, "barren", "Kahlfläche", "#bfae95", [60],
             "Kahle oder spärlich bewachsene Fläche (60) ist die größte Gruppe" + NOT_FOREST),
            (11, "ice", "Eis und Schnee", "#e8eef2", [70], "Schnee und Eis (70) sind die größte Gruppe" + NOT_FOREST),
        ],
        "groups": {
            "forest": (10,), "scrub": (20,), "grassland": (100,), "pasture": (30,), "cropland": (40,),
            "wetland": (90, 95), "barren": (60,), "ice": (70,),
        },
        "forest_id": {10: 3},
        "open_land": ("cropland", "pasture"),
        "group_id": {"scrub": 4, "grassland": 5, "pasture": 6, "cropland": 7, "wetland": 8, "barren": 10, "ice": 11},
        "urban": (50,),
        "pct": {
            "forest": (10,), "crop": (40,), "pasture": (30,), "grass": (100,), "shrub": (20,),
            "wetland": (90, 95), "developed": (50,),
        },
        "ignore": (0, 80),
        "note": (
            "Aus ESA WorldCover 2021 (Überblicksstufe {level}), je Hex der eigenen Länder auf "
            "einem Gitter im Abstand von {step} km abgetastet (rund {points} Punkte je Hex). Wasser (80) und Pixel "
            "ohne Daten (0, auch offene See und fehlende Kacheln) zählen nicht; die Anteile beziehen sich auf die "
            "übrigen Landpunkte, auf ganze Prozent gerundet, und die Siedlungsschwelle ({urban} % bebaut) gilt für "
            "den gerundeten Anteil. Vorbehalte: WorldCover misst Baumbedeckung, nicht Waldfläche – auch Parks, "
            "Obstwiesen, Feldgehölze und Straßenbäume zählen, der Baumanteil liegt daher über der Waldfläche. Laub- "
            "und Nadelwald werden nicht unterschieden, jeder Wald erscheint als Mischwald. Jedes Pixel der "
            "Überblicksstufe trägt den häufigsten Code aus {factor} × {factor} Pixeln der 10-m-Karte; kleine Flächen "
            "wie Straßen und lockere Bebauung fallen dabei weg, die Bebauung wird unterschätzt. Ein Hex ist nur dann "
            "Wald, wenn die Baumbedeckung größer ist als Acker und Grünland zusammen. Ausländische Hexe und Hexe "
            "ohne Landpixel haben die Landbedeckung 0 (keine)."
        ),
    },
}
URBAN_ID = 9


def cover_note(p: profile.Profile, scheme: str, points: int, level: int | None = None) -> str:
    return COVER_SCHEMES[scheme]["note"].format(step=de_number(p.raster_step_km, 2), points=points,
                                                urban=p.urban_min_pct, level="?" if level is None else level,
                                                factor="?" if level is None else 2 ** level)


def classify_relief(mean: float, std: float, relief: profile.Relief | None = None) -> int:
    r = relief or profile.get().relief
    if mean >= r.peaks_mean_m:
        return PEAKS
    if std >= r.mountains_std_m or mean >= r.mountains_mean_m:
        return MOUNTAINS
    if std >= r.hills_std_m:
        return HILLS
    return FLAT


def is_valley_floor(samples: list, relief: profile.Relief | None = None) -> bool:
    """True when the lower part (valley_low_share) of a hex's land samples is flat lowland (spread under
    valley_span_m, top under valley_max_alt_m): the hex is mostly valley floor even if a range at its edge makes
    the whole hex's spread look hilly or mountainous."""
    r = relief or profile.get().relief
    if len(samples) < r.valley_min_samples:
        return False
    v = sorted(samples)
    lo = v[: max(3, int(len(v) * r.valley_low_share))]
    return lo[-1] < r.valley_max_alt_m and lo[-1] - lo[0] < r.valley_span_m


def dominant_cover(counts: Counter, land: int, scheme: str = "worldcover", urban_min_pct: int | None = None) -> int:
    """Cover id for a hex from its raster class counts (land = points whose class the scheme does not ignore)."""
    if not land:
        return 0
    sc = COVER_SCHEMES[scheme]
    threshold = profile.get().urban_min_pct if urban_min_pct is None else urban_min_pct
    if round(100 * sum(counts[c] for c in sc["urban"]) / land) >= threshold:  # same rounding as pct.developed
        return URBAN_ID
    n = {g: sum(counts[c] for c in codes) for g, codes in sc["groups"].items()}
    forest = n.pop("forest")
    best = max(n, key=lambda g: n[g])  # the largest other group; dict order breaks ties
    # Forest only when tree cover beats open land (cropland + grassland) together and is at least as large as
    # every other group: WorldCover counts every tree (parks, orchards, hedgerows), not forest area.
    if forest and forest > sum(n[g] for g in sc["open_land"]) and forest >= n[best]:
        return sc["forest_id"][max(sc["groups"]["forest"], key=lambda c: counts[c])]
    if not n[best]:
        return 0  # only built-up land below the urban threshold
    return sc["group_id"][best]


def simplify(points: list[tuple[float, float]], min_km: float) -> list[tuple[float, float]]:
    out = [points[0]]
    for p in points[1:-1]:
        if math.dist(p, out[-1]) >= min_km:
            out.append(p)
    out.append(points[-1])
    return out


def clip_segment(p, q, w, h):
    """Liang–Barsky: the part of segment p→q inside [0,w]×[0,h], or None."""
    (x0, y0), (x1, y1) = p, q
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, x0), (dx, w - x0), (-dy, y0), (dy, h - y0)):
        if pk == 0:
            if qk < 0:
                return None
            continue
        t = qk / pk
        if pk < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return (x0 + t0 * dx, y0 + t0 * dy), (x0 + t1 * dx, y0 + t1 * dy)


def clip_polyline(pts, w, h) -> list[list[tuple[float, float]]]:
    """Split a polyline into the pieces that lie inside the map rectangle."""
    pieces, cur = [], []
    for p, q in zip(pts, pts[1:]):
        seg = clip_segment(p, q, w, h)
        if seg is None:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = []
            continue
        a, b = seg
        if cur and math.dist(cur[-1], a) < 1e-9:
            cur.append(b)
        else:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = [a, b]
        if b != q:  # left the map inside this segment
            pieces.append(cur)
            cur = []
    if len(cur) >= 2:
        pieces.append(cur)
    return pieces


def land_runs(pts, is_land, step: float = 2.0) -> list[list[tuple[float, float]]]:
    """Split a projected polyline (densified every `step` km) into the runs whose points satisfy is_land."""
    runs, cur = [], []
    for k, (p, q) in enumerate(zip(pts, pts[1:])):
        n = max(1, math.ceil(math.dist(p, q) / step))
        for j in range(0 if k == 0 else 1, n + 1):
            t = j / n
            pt = (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
            if is_land(pt):
                cur.append(pt)
            else:
                if len(cur) >= 2:
                    runs.append(cur)
                cur = []
    if len(cur) >= 2:
        runs.append(cur)
    return runs


def join_lines(lines: list[list[tuple[float, float]]], tol: float = 0.5) -> list[list[tuple[float, float]]]:
    """Greedily join polylines whose ends meet (within `tol` km), reversing pieces as needed."""
    lines = [list(l) for l in lines]
    joined = True
    while joined:
        joined = False
        for a in range(len(lines)):
            for b in range(len(lines)):
                if a == b or not lines[a] or not lines[b]:
                    continue
                la, lb = lines[a], lines[b]
                for la2, lb2 in ((la, lb), (la, lb[::-1]), (la[::-1], lb), (la[::-1], lb[::-1])):
                    if math.dist(la2[-1], lb2[0]) <= tol:
                        lines[a] = la2 + lb2[1:]
                        lines[b] = []
                        joined = True
                        break
        lines = [l for l in lines if l]
    return lines


def hex_lattice(radius: float, step: float) -> list[tuple[float, float]]:
    """Offsets of a square lattice (spacing `step`) that fall inside a pointy-top hex."""
    half_w = SQRT3 / 2 * radius
    n = int(radius // step) + 1
    out = []
    for iy in range(-n, n + 1):
        for ix in range(-n, n + 1):
            x, y = (ix + 0.5) * step, (iy + 0.5) * step
            if abs(x) <= half_w and abs(y) <= radius - abs(x) / SQRT3:
                out.append((x, y))
    return out


def majority(values: list, centre) -> object:
    """Most common value; ties go to `centre` if it is among the tied, else to the first seen."""
    counts = Counter(values)
    top = max(counts.values())
    tied = [v for v in counts if counts[v] == top]
    return centre if centre in tied else tied[0]


def sample_offsets(radius: float) -> list[tuple[float, float]]:
    """The seven ownership sample points of a hex: the centre plus six points 60% of the way to each corner."""
    return [(0.0, 0.0)] + [
        (0.6 * radius * math.cos(math.radians(60 * k - 30)), 0.6 * radius * math.sin(math.radians(60 * k - 30)))
        for k in range(6)
    ]


def land_owner(kinds: list) -> int:
    """Owner of a land hex from its sample kinds (state index, FOREIGN, "lake" or "sea"; kinds[0] is the centre).

    The profile's states together against foreign land by count, a tie going to the states unless the centre
    is foreign; among the states the majority, a tie going to the centre."""
    land = [k for k in kinds if not isinstance(k, str)]
    own = [k for k in land if k >= 0]
    n_foreign = len(land) - len(own)
    if own and (len(own) > n_foreign or (len(own) == n_foreign and kinds[0] != FOREIGN)):
        return majority(own, kinds[0])
    return FOREIGN


def anchored_corner(min_x: float, max_y: float, margin: float, anchor: tuple[float, float],
                    radius: float) -> tuple[float, float]:
    """The top-left corner (min_x, max_y, projection plane km, y up) the map's margin is measured from, moved
    outward so that the map origin (min_x − margin, max_y + margin), the centre of hex (0, 0), lies on the
    profile's anchor lattice: the anchor shifted by whole columns (√3·R) and double rows (3·R, keeping the odd-r
    row parity). The hexes then stay put whatever the margin; a wider margin only adds rows and columns (P10d).
    The left and top margins grow by less than one column or two rows; right and bottom keep `margin`."""
    w, h2 = SQRT3 * radius, 3 * radius
    eps = 1e-9  # an origin exactly on the lattice (the profile's own margin) must not add a column
    k = math.ceil((anchor[0] - (min_x - margin)) / w - eps)
    m = math.ceil(((max_y + margin) - anchor[1]) / h2 - eps)
    return anchor[0] - k * w + margin, anchor[1] + m * h2 - margin


def build() -> None:
    p = profile.get()
    nuts = load_interim("gisco_nuts")
    abroad = load_interim("gisco_countries")
    ne = load_interim("natural_earth")
    etopo = load_interim("etopo")
    raster = load_interim("worldcover")

    states = sorted((s for s in nuts["states"] if p.in_area(s["fips"])), key=lambda s: s["fips"])
    counties = sorted((c for c in nuts["counties"] if p.in_area(c["geoid"])), key=lambda c: c["geoid"])

    # Projection: fit the profile's states with the profile's margin.
    def plane(margin=0.0, min_x=0.0, max_y=0.0):
        return MapProjection(min_x, max_y, margin, kind=p.projection, params=p.projection_params, epsg=p.projection_epsg)

    probe = plane()
    xs, ys = [], []
    for s in states:
        for ring in s["rings"]:
            for lon, lat in ring:
                x, y = probe.native(lon, lat)
                xs.append(x)
                ys.append(y)
    margin = p.margin_km
    min_x, max_y = anchored_corner(min(xs), max(ys), margin, p.grid_anchor_km, p.radius_km)
    proj = plane(margin, min_x, max_y)
    width = max(xs) - min_x + 2 * margin
    height = max_y - min(ys) + 2 * margin
    grid = HexGrid.covering(width, height, p.radius_km)
    print(f"    Gitter {grid.cols}×{grid.rows} = {grid.size} Hexe mit {p.radius_km:g} km Radius")

    def shape(rings):
        return Shape([[proj(lon, lat) for lon, lat in r] for r in rings])

    state_idx = ShapeIndex([shape(s["rings"]) for s in states])
    county_idx = ShapeIndex([shape(c["rings"]) for c in counties], cell_km=60)
    foreign_idx = ShapeIndex([shape(c["rings"]) for c in abroad["countries"]], cell_km=200)
    lake_idx = ShapeIndex([shape(l["rings"]) for l in ne["lakes"]])

    # --- elevation statistics per hex (land samples and all samples) -----------------------------
    stats_all = [[0, 0.0, 0.0] for _ in range(grid.size)]
    stats_land = [[0, 0.0, 0.0] for _ in range(grid.size)]
    samples_land = [[] for _ in range(grid.size)]  # land altitudes, for the peak height and the valley-floor test
    below_sea = [0] * grid.size  # ETOPO samples below 0 m ...
    below_sum = [0.0] * grid.size  # ... and their altitude sum
    for lat, lon, alt in zip(etopo["lat"], etopo["lon"], etopo["alt"]):
        i = grid.cell_at(*proj(lon, lat))
        if i < 0:
            continue
        if alt < 0:
            below_sea[i] += 1
            below_sum[i] += alt
        for st in (stats_all[i], stats_land[i]) if alt >= LAND_MIN_ALT_M else (stats_all[i],):
            st[0] += 1
            st[1] += alt
            st[2] += alt * alt
        if alt >= LAND_MIN_ALT_M:
            samples_land[i].append(alt)

    def sea_share(i):
        return below_sea[i] / stats_all[i][0] if stats_all[i][0] else 0.0

    def mean_std(st):
        n, s1, s2 = st
        if not n:
            return None, None
        m = s1 / n
        return m, math.sqrt(max(0.0, s2 / n - m * m))

    # --- ownership: majority of 7 sample points --------------------------------------------------
    # The centre plus six points 60% of the way to each corner. Each point is lake, a state, foreign
    # land or other water; the majority decides (the centre breaks ties). All seven also give an
    # area-weighted county mix for lenses.
    offsets = sample_offsets(p.radius_km)
    owner = [WATER] * grid.size
    water = [OCEAN] * grid.size
    for i in range(grid.size):
        cx, cy = grid.center(*grid.col_row(i))
        kinds = []
        for dx, dy in offsets:
            x, y = cx + dx, cy + dy
            if lake_idx.locate(x, y) >= 0:
                kinds.append("lake")
            elif (s := state_idx.locate(x, y)) >= 0:
                kinds.append(s)
            elif foreign_idx.locate(x, y) >= 0:
                kinds.append(FOREIGN)
            else:
                kinds.append("sea")
        land = [k for k in kinds if not isinstance(k, str)]
        m_all, _ = mean_std(stats_all[i])
        # Tidal bays and estuaries narrower than half a hex stay water when the centre is sea and the hex
        # is mostly at or below sea level in ETOPO.
        tidal = kinds[0] == "sea" and m_all is not None and (m_all <= 0 or sea_share(i) >= TIDAL_SEA_SHARE)
        if len(land) * 2 > len(kinds) and not tidal:
            owner[i] = land_owner(kinds)
            water[i] = LAND
        else:
            wet = [k for k in kinds if isinstance(k, str)]
            # Points in neither the lake nor the land outlines are usually sea, but next to a lake they are
            # mostly gaps between the two datasets' shorelines, so a lake hex needs only to be above sea level.
            above_sea = m_all is not None and m_all > 0
            lakeish = "lake" in wet and (above_sea or majority(wet, kinds[0] if kinds[0] in wet else "lake") == "lake")
            water[i] = LAKE if lakeish else OCEAN

    # Sliver fix: where state, foreign and lake outlines don't meet exactly, water hexes can be left on land.
    # A non-lake water hex whose ETOPO mean is above sea level becomes land if at least 4 of its neighbours
    # are land, or if it touches both the profile's and foreign land. It takes its land neighbours'
    # majority owner. (With states and foreign countries from the same GISCO source this rarely fires.)
    slivers = []
    for i in range(grid.size):
        if water[i] != OCEAN:
            continue
        m, _ = mean_std(stats_all[i])
        land_nb = [owner[j] for j in grid.neighbours(i) if water[j] == LAND]
        border = FOREIGN in land_nb and any(o >= 0 for o in land_nb)
        if m is not None and m > 0 and sea_share(i) < TIDAL_SEA_SHARE and (len(land_nb) >= 4 or border):
            slivers.append((i, Counter(land_nb).most_common(1)[0][0]))
    for i, o in slivers:
        owner[i], water[i] = o, LAND
    print(f"    {len(slivers)} Wasserhexe in Grenzlücken zu Land gemacht: {[i for i, _ in slivers]}")

    # --- counties for the profile's land cells ---------------------------------------------------
    county = [-1] * grid.size
    county_samples: list[list[int]] = [[] for _ in range(grid.size)]
    for i in range(grid.size):
        if owner[i] >= 0:
            cx, cy = grid.center(*grid.col_row(i))
            county_samples[i] = [county_idx.locate(cx + dx, cy + dy) for dx, dy in offsets]
    # Hexes whose seven points all miss the county polygons (e.g. reclaimed slivers) borrow the most
    # common county of their same-state neighbours for the centre sample.
    borrowed = 0
    for i in range(grid.size):
        smp = county_samples[i]
        if smp and max(smp) < 0:
            nb = [k for j in grid.neighbours(i) if owner[j] == owner[i] for k in county_samples[j] if k >= 0]
            if nb:
                smp[0] = Counter(nb).most_common(1)[0][0]
                borrowed += 1
    # The hex's county must lie in its owner state (majority ownership can differ from the centre point):
    # the centre if it does, else the most common in-state sample, else any sample. county_samples keep
    # every point, so lenses still area-weight across state lines.
    county_state = [c["state_fips"] for c in counties]
    off_state = 0
    for i, smp in enumerate(county_samples):
        valid = [k for k in smp if k >= 0]
        if not valid:
            continue
        same = [k for k in valid if county_state[k] == states[owner[i]]["fips"]]
        pool = same or valid
        county[i] = smp[0] if smp[0] in pool else Counter(pool).most_common(1)[0][0]
        off_state += not same
    print(f"    {borrowed} Hexe übernehmen den Kreis eines Nachbarn; {off_state} haben keinen Kreis im eigenen Land")

    # --- elevation, water depth classes and relief -------------------------------------------------
    elev = [0] * grid.size
    relief = [FLAT] * grid.size
    elev_max = [0] * grid.size  # highest land sample (m): snow on high ranges whose mean is held down by valleys
    valley_floor = 0
    no_elev = 0
    for i in range(grid.size):
        if water[i] == LAND:
            m, sd = mean_std(stats_land[i])
            if m is None:
                m, sd = mean_std(stats_all[i])
                m = None if m is None else max(m, 0.0)
            if m is None:
                no_elev += 1
                continue  # elev 0, flat
            elev[i] = round(m)
            relief[i] = classify_relief(max(m, 0.0), sd, p.relief)
            if relief[i] in (HILLS, MOUNTAINS) and is_valley_floor(samples_land[i], p.relief):
                relief[i] -= 1  # mostly flat lowland with a range at one edge (a wide valley's rim)
                valley_floor += 1
            if samples_land[i]:
                elev_max[i] = max(0, round(max(samples_land[i])))
        else:
            m, _ = mean_std(stats_all[i])
            if m is None:
                no_elev += 1
                elev[i] = -4000  # outside the elevation window: assume deep ocean
            elif water[i] != LAKE and below_sea[i]:
                elev[i] = round(below_sum[i] / below_sea[i])  # sea: mean depth of the samples under water
            else:
                elev[i] = min(round(m), 0)
            if water[i] == OCEAN:
                near_land = any(water[j] == LAND for j in grid.neighbours(i))
                water[i] = COAST if near_land or elev[i] > p.coast_depth_m else OCEAN
    print(f"    {no_elev} Hexe ohne Höhenpunkte; {valley_floor} Talboden-Hexe eine Reliefstufe flacher")

    # --- land cover from the raster interim (lon/lat grid, x0/y0 = centre of pixel (0, 0)) -----------
    scheme_id = raster["scheme"]
    scheme = COVER_SCHEMES[scheme_id]
    rows, legend = raster["rows"], raster["legend"]
    x0, dx, y0, dy = raster["x0"], raster["dx"], raster["y0"], raster["dy"]
    ncols, nrows = raster["cols"], len(rows)
    lattice = hex_lattice(p.radius_km, p.raster_step_km)
    cover = [0] * grid.size
    pct = {k: [0] * grid.size for k in scheme["pct"]}
    no_pixels = only_ignored = 0
    for i in range(grid.size):
        if owner[i] < 0:
            continue
        cx, cy = grid.center(*grid.col_row(i))
        counts: Counter = Counter()
        for ox, oy in lattice:
            lon, lat = proj.inverse(cx + ox, cy + oy)
            c, r = round((lon - x0) / dx), round((lat - y0) / dy)
            if 0 <= c < ncols and 0 <= r < nrows:
                counts[rows[r][c]] += 1
        counts = Counter({legend[ch]: n for ch, n in counts.items()})
        land = sum(n for code, n in counts.items() if code not in scheme["ignore"])
        cover[i] = dominant_cover(counts, land, scheme_id, p.urban_min_pct)
        if not land:
            # cover 0 and shares 0; the hex stays land (no pixels is the raster's edge, not water)
            if counts:
                only_ignored += 1
            else:
                no_pixels += 1
            continue
        for k, codes in scheme["pct"].items():
            pct[k][i] = round(100 * sum(counts[c] for c in codes) / land)
    print(f"    {len(lattice)} Rasterpunkte je Hex; {no_pixels} Hexe ohne WorldCover-Pixel, "
          f"{only_ignored} nur mit Wasser oder ohne Daten (Landbedeckung 0)")

    # --- rivers ----------------------------------------------------------------------------------
    # Lake centerlines are kept only where they cross land hexes (reservoirs narrower than half a hex),
    # so rivers don't stop in the middle of land; over water hexes they go.
    def on_land(pt):
        c = grid.cell_at(*pt)
        return c >= 0 and water[c] == LAND

    by_river: dict[tuple, list] = {}
    for r in ne["rivers"]:
        if r["rank"] > p.river_max_rank:
            continue
        line = [proj(lon, lat) for lon, lat in r["line"]]
        if (r.get("featurecla") or "").startswith("Lake Centerline"):
            parts = [run for p in clip_polyline(line, width, height) for run in land_runs(p, on_land)]
        else:
            parts = clip_polyline(line, width, height)
        by_river.setdefault((r["name"], r["rank"]), []).extend(parts)
    rivers = []
    for (name, rank), parts in by_river.items():
        for piece in join_lines(parts):
            if sum(math.dist(a, b) for a, b in zip(piece, piece[1:])) < 1.0:
                continue  # a corner clipped down to nothing
            pts = simplify(piece, p.radius_km / 4)
            if len(pts) >= 2:
                rivers.append({"name": name, "rank": rank, "pts": [round(v, 1) for pt in pts for v in pt]})

    cover_table = [{"id": 0, "key": "none", "name": "Keine", "rule": "Wasser, Ausland oder keine Landpixel."}] + [
        {"id": cid, "key": key, "name": name, "color": color, scheme_id: codes, "rule": rule.format(urban=p.urban_min_pct)}
        for cid, key, name, color, codes, rule in scheme["cover"]
    ]
    land_hexes = [i for i in range(grid.size) if water[i] == LAND]
    per_hex = sum(len(samples_land[i]) for i in land_hexes) / len(land_hexes) if land_hexes else 0.0
    tables = {
        "water": water_table(p),
        "relief": relief_table(p),
        "cover": cover_table,
        "notes": {"water": WATER_NOTE, "relief": relief_note(p, per_hex),
                  "cover": cover_note(p, scheme_id, len(lattice), raster.get("level"))},
    }
    states_out = [{"fips": s["fips"], "abbr": s["abbr"], "name": s["name"]} for s in states]
    write_web(
        "world.json",
        {
            "version": 3,
            "projection": proj.to_dict(),
            "profile": p.web_dict(),
            "grid": grid.to_dict(),
            "width": round(width, 1),
            "height": round(height, 1),
            "margin": margin,
            "owner": owner,
            "county": county,
            "elev": elev,
            "elev_max": elev_max,
            "water": water,
            "relief": relief,
            "cover": cover,
            "pct": pct,
            "tables": tables,
            "states": states_out,
            "counties": [{"geoid": c["geoid"], "name": c["name"]} for c in counties],
            "rivers": rivers,
        },
    )
    save_interim(
        "_world",
        {
            "grid": grid.to_dict(),
            "projection": proj.to_dict(),
            "owner": owner,
            "county": county,
            "county_samples": county_samples,
            "states": [s["fips"] for s in states],
            "state_abbr": [s["abbr"] for s in states],
            "counties": [c["geoid"] for c in counties],
            "water": water,
            "cover": cover,
            "pct": pct,
        },
    )


# --- builder check (pipeline check, part 3) --------------------------------------------------------

def check(web_dir: Path) -> list[tuple[str, str]]:
    """Calibration and city points of the profile (Entwurf §6.14), the relief per Land, the lowland's flat share,
    the tree-cover share and counties without an own hex."""
    path = Path(web_dir) / "world.json"
    if not path.exists():
        return [("NOTE", "world.json fehlt")]
    p = profile.get()
    w = json.loads(path.read_text())
    proj, grid = MapProjection(**w["projection"]), HexGrid(**w["grid"])
    relief_name = {r["id"]: r["name"] for r in w["tables"]["relief"]}
    cover_name = {c["id"]: c["name"] for c in w["tables"]["cover"]}
    owner, water, relief = w["owner"], w["water"], w["relief"]
    out: list[tuple[str, str]] = []

    def locate(kind: str, name: str, lon: float, lat: float) -> int | None:
        """The point's cell, or None after a NOTE when it lies off the map or on a foreign land hex."""
        i = grid.cell_at(*proj(lon, lat))
        if i < 0:
            out.append(("NOTE", f"{kind} {name}: außerhalb der Karte, nicht geprüft"))
            return None
        if owner[i] == FOREIGN:
            out.append(("NOTE", f"{kind} {name}: auf einem Auslands-Hex (Zelle {i}), nicht geprüft"))
            return None
        return i

    want_name = {"flat": f"erwartet {relief_name[FLAT]}", "hills+": f"erwartet mindestens {relief_name[HILLS]}",
                 "mountains+": f"erwartet mindestens {relief_name[MOUNTAINS]}"}
    if not p.calibration_relief:
        out.append(("NOTE", f"keine Kalibrierpunkte im Profil {p.id}"))
    for name, lon, lat, want in p.calibration_relief:
        i = locate("Kalibrierpunkt", name, lon, lat)
        if i is None:
            continue
        if water[i] != LAND:
            out.append(("FAIL", f"Kalibrierpunkt {name}: Wasser (Zelle {i}), {want_name[want]}"))
            continue
        rel = relief[i]
        ok = rel == FLAT if want == "flat" else rel >= (HILLS if want == "hills+" else MOUNTAINS)
        # world.json carries no per-hex spread (only the ETOPO samples do), so the line names the mean only
        msg = f"Kalibrierpunkt {name}: {relief_name[rel]} (Mittel {w['elev'][i]} m)"
        out.append(("PASS", msg) if ok else ("FAIL", f"{msg}, {want_name[want]}"))

    developed = w["pct"]["developed"]
    for name, lon, lat in p.calibration_urban:
        i = locate("Stadtpunkt", name, lon, lat)
        if i is None:
            continue
        c = w["cover"][i]
        out.append(("PASS" if c == URBAN_ID else "WARN",
                    f"Stadtpunkt {name}: {cover_name.get(c, c)} (bebaut {developed[i]} %)"))

    abbr = [s["abbr"] for s in w["states"]]
    per: dict[int, Counter] = {}
    for i, o in enumerate(owner):
        if o >= 0 and water[i] == LAND:
            per.setdefault(o, Counter())[relief[i]] += 1
    total = sum(per.values(), Counter())

    def dist(c: Counter) -> str:
        return "/".join(str(c[k]) for k in (FLAT, HILLS, MOUNTAINS, PEAKS))

    out.append(("NOTE", "Reliefverteilung je Land (Land-Hexe flach/Hügel/Berge/Gipfel): "
                + ", ".join(f"{abbr[o]} {dist(per[o])}" for o in sorted(per)) + f"; gesamt {dist(total)}"))
    low = sum((per[o] for o in per if abbr[o] in p.lowland_states), Counter())
    if low:
        share = low[FLAT] / sum(low.values())
        out.append(("PASS" if share >= LOWLAND_MIN_FLAT else "WARN",
                    f"Tiefland ({', '.join(a for a in p.lowland_states if a in abbr)}): "
                    f"{de_number(100 * share, 1)} % der Land-Hexe flach (Soll mindestens "
                    f"{de_number(100 * LOWLAND_MIN_FLAT)} %)"))

    # WorldCover counts tree cover, not forest area: keep the (over-)share visible (P3d, Korrekturrunde 1).
    land = [i for i, o in enumerate(owner) if o >= 0 and water[i] == LAND]
    if land:
        trees = w["pct"]["forest"]
        forest_ids = {cid for cid, key, *_ in COVER_SCHEMES["worldcover"]["cover"] if key.startswith("forest")}
        n_forest = sum(1 for i in land if w["cover"][i] in forest_ids)
        out.append(("NOTE", f"Baumbedeckung (WorldCover, Baumanteil, nicht Waldfläche): im Mittel "
                    f"{de_number(sum(trees[i] for i in land) / len(land), 1)} % der Land-Hexe; "
                    f"Wald-Hexe (Mischwald): {n_forest} von {len(land)}"))

    # A county smaller than a hex may own no hex (its centre and sample majority go to a neighbour). It keeps
    # its share of county_samples and its counties.json cell (DATA_CONTRACTS); this line makes the number visible.
    counties = w["counties"]
    owned = {k for k in w["county"] if k >= 0}
    missing = [f"{c['geoid']} {c['name'].split(',')[0]}" for k, c in enumerate(counties) if k not in owned]
    out.append(("NOTE", f"Kreise mit eigenem Hex: {len(counties) - len(missing)} von {len(counties)}"
                + ("; ohne eigenes Hex (nur über Stichproben anteilig, Kreismitte über counties.json cell): "
                   + ", ".join(missing) if missing else "")))
    return out
