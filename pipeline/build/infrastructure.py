"""Kartenebenen: Autobahnen, Fernstraßen und Bahnstrecken als Hex-Verbindungen, dazu Seehäfen und Flughäfen.

Linien werden nie als Polylinien ausgeliefert. Jede Natural-Earth-Linie (1:10m) wird alle SAMPLE_KM abgetastet, jede
Probe auf ihr Hex abgebildet, Wiederholungen entfallen, eine Zelle, deren Vorgänger und Nachfolger schon Nachbarn sind,
entfällt ebenfalls (die Linie streift nur die Ecke; so zackt eine Straße entlang einer Zeilengrenze nicht), und jeder
Schritt zwischen zwei Zellen wird zu einer Verbindung zwischen Nachbarzellen (ein Sprung über mehrere Zellen wird mit
einem Hex-Linienzug aufgefüllt). Der Browser zeichnet eine Verbindung als Straße oder Schiene von Hexmitte zu Hexmitte.

Auswahl (Sichtung der Natural-Earth-Attribute auf deutschem Boden, Bericht P7): Klasse 0 `autobahn` = `expressway == 1`
oder eine Routennummer „A <n>“; Klasse 1 `major` = übrige Straßen mit Maßstabsrang <= MAJOR_MAX_SCALERANK, Typ
„Major Highway“ oder Bundesstraßennummer „B <n>“, soweit keine Autobahn dieselben Zellen verbindet. Bahn: Maßstabsrang
<= RAIL_MAX_SCALERANK (Stufe 0 „Hauptstrecke“ bei <= RAIL_MAIN_SCALERANK). Die europäischen Straßen tragen kein
Länderfeld; das Ausland scheidet über die Zellen (owner == -2) und bei der Bahn über die Länderflächen aus.

Häfen: Seehäfen aus Eurostat mar_go_aa mit Koordinate (UN/LOCODE, sonst Natural Earth); Häfen ohne Koordinate stehen
mit Umschlag in `ports_unmapped`. Flughäfen: Eurostat-Flughäfen mit Fluggästen oder Fracht. Das `cell` eines Standorts
ist die Landzelle an seinem Punkt, sonst die nächste bis SITE_RINGS Hexe weiter; x/y bleiben der wahre Ort.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from ..core import profile
from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, load_interim_payload, write_web
from .cities import city_of_county

REQUIRES = ["_world", "natural_earth_roads", "gisco_countries", "ports_eu", "airports_eu", "cities.json"]
PRODUCES = ["infrastructure.json"]

SAMPLE_KM = 4.0
MAJOR_MAX_SCALERANK = 8
MAJOR_TYPES = {"Major Highway"}
RAIL_MAX_SCALERANK = 8
RAIL_MAIN_SCALERANK = 6
SITE_RINGS = 2
ROAD_CLASSES = [{"id": "autobahn", "name": "Autobahn"}, {"id": "major", "name": "Fernstraße"}]
RAIL_TIERS = [{"id": "main", "name": "Hauptstrecke"}, {"id": "secondary", "name": "Nebenstrecke"}]
HUBS = {"L": "Großflughafen", "M": "Mittlerer Flughafen", "S": "Kleiner Flughafen", "N": "Regionalflughafen"}

_AC = dict(profile.get().airport_classes)


def _n(v: int) -> str:
    """Deutsche Zahl mit Tausenderpunkten, bei Millionen „10 Mio.“."""
    return f"{v // 1_000_000} Mio." if v >= 1_000_000 and v % 1_000_000 == 0 else f"{v:,}".replace(",", ".")


# P10d: Wo eine Linie in einem Wasser-Hex endet (Fähranleger Norddeich, Hafen Rostock, Fehmarn und Sassnitz, die auf
# der Karte im Wasser liegen), entfällt die letzte Verbindung; ein Wasser-Hex, das sie zwischen zwei Landhexen
# durchquert (Brücke, Damm, Uferstraße am Bodensee oder an der Weser), bleibt.
WATER_RULE = ("Eine Verbindung in ein Wasser-Hex bleibt nur, wenn die Linie es zwischen zwei Landhexen durchquert "
              "(Brücke, Damm zu einer Insel, Uferstrecke über ein Bucht- oder Seehex); endet sie im Wasser-Hex "
              "(Fähranleger, Hafenbecken, eine Insel, die auf der Karte kein Landhex hat), entfällt diese Verbindung. "
              "Erkannt wird das nur an der Zahl seiner Verbindungen im Netz der Ebene: ein Wasser-Hex mit einer "
              "Verbindung ist eine Sackgasse, eines mit zwei oder mehr ein Durchgang; zwei Linien, die beide im "
              "selben Wasser-Hex enden, gelten daher ebenfalls als Durchgang.")

RULES = {
    "roads": "Natural Earth 1:10m Straßen, alle 4 km abgetastet und auf Verbindungen zwischen Hexmittelpunkten "
             "gelegt, nur auf deutschem Boden. Klasse 0 (Autobahn): alle Linien, die Natural Earth als Schnellstraße "
             "(expressway) führt, und alle mit einer Autobahnnummer „A <n>“. Klasse 1 (Fernstraße): übrige Straßen "
             f"vom Maßstabsrang {MAJOR_MAX_SCALERANK} oder niedriger, Hauptstraßen („Major Highway“) und Linien mit "
             "einer Bundesstraßennummer „B <n>“ (auch wenn Natural Earth sie als Schnellstraße führt), wo keine "
             "Autobahn dieselben zwei Hexe verbindet. Abtastpunkte in ausländischen Flächen (GISCO) entfallen; "
             "was in Deutschland verläuft, bleibt, auch wenn das Objekt im Ausland weiterläuft. Bekannte Unschärfe: "
             "Natural Earth enthält nur einen kleinen Teil des Bundesstraßennetzes, und der Verlauf stimmt nur "
             "auf Hexgröße; ein Grenzhex kann dadurch ein kurzes Stück einer Straße des Nachbarlands tragen, wenn "
             "deren Abtastpunkt knapp auf deutscher Seite liegt. " + WATER_RULE + " Die Ebene ist Kartenschmuck, "
             "keine Statistik.",
    "rail": f"Natural Earth 1:10m Eisenbahnen vom Maßstabsrang {RAIL_MAX_SCALERANK} oder niedriger, alle 4 km "
            f"abgetastet und auf Verbindungen zwischen Hexmittelpunkten gelegt; Stufe 0 (Hauptstrecke) ist Rang "
            f"{RAIL_MAIN_SCALERANK} oder niedriger. Strecken im Ausland werden abgeschnitten. Gewählt nach "
            "Zählung: bis Rang 8 entsteht ein Netz ohne Lücken zwischen den Großstädten, die Ränge 9 und 10 würden "
            "es füllen; die Hauptstrecken (bis Rang 6) bilden ein zusammenhängendes Netz, mit Rang 5 zerfielen "
            "sie in Teile. " + WATER_RULE + " Die Daten enthalten weder Betreiber noch Verkehrsleistung, "
            "unterscheiden keine Hochgeschwindigkeitsstrecken und sind verallgemeinert.",
    "ports": "Nur Seehäfen aus der Eurostat-Tabelle mar_go_aa (Güterumschlag in metrischen Tonnen); Binnenhäfen wie "
             "Duisburg fehlen in dieser Fassung. Der Ort stammt aus UN/LOCODE, ersatzweise aus Natural Earth; Häfen "
             "ohne Koordinate stehen nicht auf der Karte (Liste in ports_unmapped). Der Rang zählt unter allen "
             "Seehäfen der Tabelle.",
    "airports": "Alle deutschen Flughäfen der Eurostat-Tabellen avia_paoa (Fluggäste) und avia_gooa (Fracht); der Ort "
                "kommt von OurAirports über den ICAO-Code. Größenklassen nach Fluggästen im Jahr: "
                f"Großflughafen ab {_n(_AC['L'])}, mittlerer ab {_n(_AC['M'])}, kleiner ab {_n(_AC['S'])}, "
                "Regionalflughafen darunter. Die Namen sind aus den englischen Quellnamen übertragen "
                "(„… Airport“ wird zu „Flughafen …“).",
}

# Eurostat/OurAirports führen einige deutsche Orte mit englischem Namen. Nur diese Wörter werden ersetzt.
EXONYMS = {"Cologne": "Köln", "Munich": "München", "Nuremberg": "Nürnberg", "Allgau": "Allgäu"}
CITY_FIXES = {"Köln (Cologne)": "Köln"}


# ------------------------------------------------------------------ hex helpers


def _axial(grid: HexGrid, cell: int) -> tuple[int, int]:
    col, row = grid.col_row(cell)
    return col - (row - (row & 1)) // 2, row


def _from_axial(grid: HexGrid, q: int, r: int) -> int:
    col = q + (r - (r & 1)) // 2
    if 0 <= col < grid.cols and 0 <= r < grid.rows:
        return grid.index(col, r)
    return -1


def hex_distance(grid: HexGrid, a: int, b: int) -> int:
    (q1, r1), (q2, r2) = _axial(grid, a), _axial(grid, b)
    return (abs(q1 - q2) + abs(r1 - r2) + abs((q1 + r1) - (q2 + r2))) // 2


def hex_walk(grid: HexGrid, a: int, b: int) -> list[int]:
    """Cells on the hex line from a to b, both included (cube lerp with a tiny nudge to break ties)."""
    n = hex_distance(grid, a, b)
    if n <= 1:
        return [a, b] if a != b else [a]
    (q1, r1), (q2, r2) = _axial(grid, a), _axial(grid, b)
    out = []
    for i in range(n + 1):
        t = i / n
        x = q1 + (q2 - q1) * t + 1e-6
        z = r1 + (r2 - r1) * t + 1e-6
        y = -x - z
        rx, ry, rz = round(x), round(y), round(z)
        dx, dy, dz = abs(rx - x), abs(ry - y), abs(rz - z)
        if dx > dy and dx > dz:
            rx = -ry - rz
        elif dy <= dz:
            rz = -rx - ry
        c = _from_axial(grid, rx, rz)
        if c >= 0 and (not out or out[-1] != c):
            out.append(c)
    return out


def sample_cells(grid: HexGrid, pts: list[tuple[float, float]], keep=None) -> list[list[int]]:
    """Runs of distinct consecutive cells along a projected line, sampled every SAMPLE_KM. `keep(x, y)` False
    breaks the run (the sample is dropped)."""
    runs, run = [], []

    def add(x, y):
        nonlocal run
        if keep is not None and not keep(x, y):
            if len(run) > 1:
                runs.append(run)
            run = []
            return
        c = grid.cell_at(x, y)
        if c < 0:
            return
        if not run or run[-1] != c:
            run.append(c)

    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        steps = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0) / SAMPLE_KM))
        for i in range(steps):
            t = i / steps
            add(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
    if pts:
        add(*pts[-1])
    if len(run) > 1:
        runs.append(run)
    return runs


def straighten(grid: HexGrid, run: list[int]) -> list[int]:
    """Drop detour cells: where the cells before and after a cell are neighbours themselves, the line only clipped
    that cell's corner. Without this, a road running along a row boundary zigzags between two rows."""
    out = []
    for c in run:
        while len(out) >= 2 and c in grid.neighbours(out[-2]):
            out.pop()
        if not out or out[-1] != c:
            out.append(c)
    return out


def links_of(grid: HexGrid, run: list[int]) -> list[tuple[int, int]]:
    out = []
    run = straighten(grid, [c for path in ([run[0]], *(hex_walk(grid, a, b)[1:] for a, b in zip(run, run[1:])))
                            for c in path])
    for a, b in zip(run, run[1:]):
        path = hex_walk(grid, a, b)
        for u, v in zip(path, path[1:]):
            if u != v:
                out.append((u, v) if u < v else (v, u))
    return out


# ------------------------------------------------------------------ roads and rail

_ROUTE = re.compile(r"^(A|B|BAB)\s*(\d+)$", re.IGNORECASE)


def _route_name(name: str | None) -> str | None:
    """„A7“, „A 7“, „BAB 7“ → „A 7“; „B1“ → „B 1“; alles andere (auch E-Straßen) → None."""
    if not name:
        return None
    m = _ROUTE.match(name.strip())
    if not m:
        return None
    return f"{'B' if m.group(1).upper() == 'B' else 'A'} {int(m.group(2))}"


def _route_key(name: str) -> tuple:
    """Sortierung der Routennamen: Autobahnen vor Bundesstraßen, dann nach Nummer."""
    m = re.match(r"^([AB]) (\d+)$", name)
    return (m.group(1), int(m.group(2)), name) if m else ("Z", 0, name)


def road_class(f: dict) -> int | None:
    """Klasse einer Natural-Earth-Straße: 0 Autobahn, 1 Fernstraße, None = nicht gezeigt."""
    name = _route_name(f.get("name"))
    if name and name.startswith("B "):
        return 1  # eine Bundesstraßennummer ist keine Autobahn, auch wenn Natural Earth sie als expressway führt
    if f.get("expressway") == 1 or (name and name.startswith("A ")):
        return 0
    sr = f["scalerank"] if f.get("scalerank") is not None else 99
    if sr <= MAJOR_MAX_SCALERANK or f.get("type") in MAJOR_TYPES or (name and name.startswith("B ")):
        return 1
    return None


def build_roads(grid, proj, owner, ne, foreign_idx):
    """Straßenverbindungen. Abtastpunkte in ausländischen Flächen (`foreign_idx`, GISCO) entfallen und trennen den
    Linienzug: die Entscheidung fällt je Punkt, also je Abschnitt, nicht je Natural-Earth-Objekt. Ein Objekt, das in
    Deutschland beginnt und im Ausland weiterläuft, behält seinen deutschen Teil."""

    def keep(x, y):
        return foreign_idx.locate(x, y) < 0

    cls_of = defaultdict(lambda: 9)
    names = defaultdict(Counter)
    for f in ne["roads"]:
        cls = road_class(f)
        if cls is None:
            continue
        name = _route_name(f.get("name"))
        runs = [run for line in f["lines"] for run in sample_cells(grid, [proj(lon, lat) for lon, lat in line], keep)]
        for run in runs:
            for a, b in links_of(grid, run):
                if owner[a] < 0 and owner[b] < 0:
                    continue
                if owner[a] == -2 or owner[b] == -2:
                    continue  # ins Ausland
                if cls < cls_of[(a, b)]:
                    cls_of[(a, b)] = cls
                    names[(a, b)].clear()
                if cls == cls_of[(a, b)] and name:
                    names[(a, b)][name] += 1
    roads = []
    for (a, b), cls in sorted(cls_of.items()):
        nm = min(names[(a, b)], key=_route_key) if names[(a, b)] else None
        roads.append([a, b, cls, nm])
    return drop_water_dead_ends(roads, owner)


def build_rail(grid, proj, owner, ne, foreign_idx):
    tier_of = {}

    def keep(x, y):
        return foreign_idx.locate(x, y) < 0

    for f in ne["rail"]:
        sr = f["scalerank"] if f["scalerank"] is not None else 99
        if sr > RAIL_MAX_SCALERANK:
            continue
        tier = 0 if sr <= RAIL_MAIN_SCALERANK else 1
        for line in f["lines"]:
            pts = [proj(lon, lat) for lon, lat in line]
            for run in sample_cells(grid, pts, keep):
                for a, b in links_of(grid, run):
                    if owner[a] == -2 or owner[b] == -2 or (owner[a] < 0 and owner[b] < 0):
                        continue
                    tier_of[(a, b)] = min(tier, tier_of.get((a, b), 9))
    return drop_water_dead_ends([[a, b, t] for (a, b), t in sorted(tier_of.items())], owner)


def water_ends(links: list, owner: list[int]) -> tuple[list, list]:
    """(Verbindungen mit einem Wasser-Ende, davon Sackgassen): ein Wasser-Hex (owner -1) mit nur einer Verbindung
    im Netz ist eine Sackgasse. Verbindungen zwischen zwei Wasser-Hexen gibt es nicht (build_roads/build_rail)."""
    degree = Counter(c for link in links for c in link[:2] if owner[c] == -1)
    wet = [link for link in links if owner[link[0]] == -1 or owner[link[1]] == -1]
    dead = [link for link in wet if any(owner[c] == -1 and degree[c] == 1 for c in link[:2])]
    return wet, dead


def drop_water_dead_ends(links: list, owner: list[int]) -> list:
    """WATER_RULE: Verbindungen, die in einem Wasser-Hex enden, entfallen; Durchgänge durch ein Wasser-Hex bleiben."""
    _, dead = water_ends(links, owner)
    gone = {id(link) for link in dead}
    return [link for link in links if id(link) not in gone]


# ------------------------------------------------------------------ sites


class Locator:
    """Ordnet einen Punkt (lon, lat) einer Landzelle, einem Kreis, einer Stadt (cbsa) und einem Land zu."""

    def __init__(self, world, grid, proj, cities: list[dict]):
        self.grid, self.proj, self.world = grid, proj, world
        self.owner, self.county, self.geoids = world["owner"], world["county"], world["counties"]
        self.abbrs = world["state_abbr"]
        self.cbsa_of = city_of_county(cities)

    def land_cell(self, x, y, rings=SITE_RINGS) -> int:
        grid, owner = self.grid, self.owner
        cell = grid.cell_at(x, y)
        if cell < 0:
            return -1
        if owner[cell] >= 0:
            return cell
        seen, frontier = {cell}, [cell]
        for _ in range(rings):
            ring = [n for c in frontier for n in grid.neighbours(c) if n not in seen]
            ring = list(dict.fromkeys(ring))
            seen.update(ring)
            land = [n for n in ring if owner[n] >= 0]
            if land:
                return min(land, key=lambda n: math.dist(grid.center(*grid.col_row(n)), (x, y)))
            frontier = ring
        return -1

    def place(self, lon, lat) -> dict | None:
        if lon is None or lat is None:
            return None
        x, y = self.proj(lon, lat)
        cell = self.land_cell(x, y)
        if cell < 0:
            return None
        ci = self.county[cell]
        geoid = self.geoids[ci] if ci >= 0 else None
        return {"x": round(x, 1), "y": round(y, 1), "cell": cell, "county": geoid,
                "cbsa": self.cbsa_of.get(geoid) if geoid else None, "state": self.abbrs[self.owner[cell]]}


def build_ports(loc: Locator, ports_eu: dict) -> tuple[list[dict], list[dict]]:
    """(kartierte Häfen nach Rang, nicht kartierte Häfen nach Umschlag). Der Rang zählt unter allen Seehäfen der
    Quelle, sodass eine Lücke im Rang einen nicht kartierten Hafen anzeigt. Ein Hafen ohne Koordinate wird nie
    geschätzt."""
    ranked = sorted(ports_eu["ports"], key=lambda p: (-(p["tons"] or 0), p["name"]))
    out, unmapped = [], []
    for rank, p in enumerate(ranked, start=1):
        at = loc.place(p.get("lon"), p.get("lat"))
        if at is None:
            reason = "no_coordinate" if p.get("lon") is None or p.get("lat") is None else "no_land_cell"
            unmapped.append({"id": p["id"], "name": p["name"], "tons": p["tons"], "rank": rank, "reason": reason})
            continue
        out.append({"id": p["id"], "name": p["name"], "type": "see", "rank": rank, "tons": p["tons"],
                    "inward": p.get("inward"), "outward": p.get("outward"), "year": ports_eu["year"], **at})
    return out, unmapped


def airport_class(passengers: int | None, classes: tuple) -> str | None:
    """Größenklasse nach Fluggästen im Jahr (profile.airport_classes, absteigend); None ohne Fluggäste."""
    if passengers is None:
        return None
    for cid, minimum in classes:
        if passengers >= minimum:
            return cid
    return None


def de_airport_name(name: str) -> str:
    """„Munich Airport“ → „Flughafen München“; „Bodensee Airport Friedrichshafen“ → „Flughafen Bodensee
    Friedrichshafen“. Nur die Wörter aus EXONYMS werden übersetzt, sonst bleibt der Quellname."""
    words = [EXONYMS.get(w, w) for w in name.split()]
    if "Airport" in words:
        words.remove("Airport")
        return " ".join(["Flughafen", *words])
    return " ".join(words)


def de_city(city: str | None) -> str | None:
    if city is None:
        return None
    return CITY_FIXES.get(city) or EXONYMS.get(city, city)


def build_airports(loc: Locator, airports_eu: dict, classes: tuple) -> tuple[list[dict], list[str]]:
    out, unplaced = [], []
    for a in airports_eu["airports"]:
        if a["passengers"] is None and a["cargo_t"] is None:
            continue
        at = loc.place(a["lon"], a["lat"])
        if at is None:
            unplaced.append(a["id"])
            continue
        out.append({"id": a["id"], "iata": a["iata"], "name": de_airport_name(a["name"]), "city": de_city(a["city"]),
                    "hub": airport_class(a["passengers"], classes), "passengers": _int(a["passengers"]),
                    "passengers_prev": _int(a["passengers_prev"]), "cargo_t": a["cargo_t"],
                    "year": airports_eu["year"], **at})
    out.sort(key=lambda a: (-(a["passengers"] or 0), a["id"]))
    return out, unplaced


def _int(v):
    return None if v is None else int(round(v))


# ------------------------------------------------------------------ build


def build() -> None:
    world = load_interim("_world")
    grid, proj, owner = HexGrid(**world["grid"]), MapProjection(**world["projection"]), world["owner"]
    ne = load_interim("natural_earth_roads")
    foreign = load_interim("gisco_countries")["countries"]
    foreign_idx = ShapeIndex([Shape([[proj(lon, lat) for lon, lat in r] for r in c["rings"]]) for c in foreign],
                             cell_km=100)
    roads = build_roads(grid, proj, owner, ne, foreign_idx)
    rail = build_rail(grid, proj, owner, ne, foreign_idx)

    cities = json.loads((WEB_DATA / "cities.json").read_text())
    loc = Locator(world, grid, proj, cities)
    ports_eu = load_interim_payload("ports_eu")
    airports_eu = load_interim_payload("airports_eu")
    ports, unmapped = build_ports(loc, ports_eu["data"])
    airports, unplaced = build_airports(loc, airports_eu["data"], profile.get().airport_classes)

    ne_vintage = load_interim_payload("natural_earth_roads")["vintage"]
    doc = {
        "version": 1,
        "vintage": {"roads": ne_vintage, "rail": ne_vintage, "ports": ports_eu["vintage"],
                    "airports": airports_eu["vintage"]},
        "sources": ["natural_earth_roads", "ports_eu", "airports_eu"],
        "rules": RULES,
        "road_classes": ROAD_CLASSES,
        "rail_tiers": RAIL_TIERS,
        "hubs": HUBS,
        "roads": roads,
        "rail": rail,
        "ports": ports,
        "ports_unmapped": unmapped,
        "airports": airports,
    }
    write_web("infrastructure.json", doc)
    road_cells = {c for a, b, *_ in roads for c in (a, b) if owner[c] >= 0}
    rail_cells = {c for a, b, _ in rail for c in (a, b) if owner[c] >= 0}
    land = sum(1 for o in owner if o >= 0)
    n0 = sum(1 for r in roads if r[2] == 0)
    print(f"    Straßen: {n0} Autobahn- und {len(roads) - n0} Fernstraßenverbindungen auf {len(road_cells)} von "
          f"{land} Landhexen; Bahn: {len(rail)} Verbindungen auf {len(rail_cells)} Hexen")
    print(f"    {len(ports)} Häfen kartiert, {len(unmapped)} nicht kartiert; {len(airports)} Flughäfen"
          + (f" (nicht platziert: {', '.join(unplaced)})" if unplaced else ""))


# ------------------------------------------------------------------ check

# Bekannte Fernverkehrsachsen als Städtepaare (Namen aus cities.json): Probe, ob das Netz sie verbindet.
CORRIDORS = [("Hamburg", "Hannover"), ("Hannover", "Berlin"), ("Hamburg", "Berlin"), ("Berlin", "Leipzig"),
             ("Leipzig", "Nürnberg"), ("Nürnberg", "München"), ("Köln", "Frankfurt am Main"),
             ("Frankfurt am Main", "Stuttgart"), ("Stuttgart", "München"), ("Ruhrgebiet", "Hannover"),
             ("Düsseldorf", "Köln"), ("Frankfurt am Main", "Nürnberg"), ("Dresden", "Leipzig"), ("Bremen", "Hamburg"),
             ("Hannover", "Frankfurt am Main"), ("Saarbrücken", "Frankfurt am Main"), ("Karlsruhe", "Stuttgart"),
             ("Dresden", "Berlin"), ("Hamburg", "Köln"), ("München", "Dresden"), ("Nürnberg", "Waidhaus")]
# Grenzpunkte (lon, lat) für Achsen, die an der Grenze enden: Waidhaus = A 6 nach Pilsen.
BORDER_POINTS = {"Waidhaus": (12.50, 49.68)}


def corridor_connectivity(grid: HexGrid, links: list, cells: dict[str, int], pairs=CORRIDORS,
                          max_class: int = 9, rings: int = 1) -> tuple[int, int, list[str]]:
    """(verbundene Paare, geprüfte Paare, nicht verbundene Paare). Eine Stadt zählt am nächsten Netzhex bis `rings` Hexe
    entfernt (rings); ohne Anschluss gilt das Paar als nicht verbunden. Paare mit unbekannter Stadt werden nicht geprüft."""
    graph = defaultdict(list)
    for a, b, c, *_ in links:
        if c <= max_class:
            graph[a].append(b)
            graph[b].append(a)

    def attach(cell):
        seen, frontier = {cell}, [cell]
        for _ in range(rings + 1):
            for c in frontier:
                if c in graph:
                    return c
            frontier = list(dict.fromkeys(n for c in frontier for n in grid.neighbours(c) if n not in seen))
            seen.update(frontier)
        return None

    def connected(a, b):
        if a is None or b is None:
            return False
        seen, todo = {a}, [a]
        while todo:
            u = todo.pop()
            if u == b:
                return True
            for v in graph[u]:
                if v not in seen:
                    seen.add(v)
                    todo.append(v)
        return False

    tested = [(x, y) for x, y in pairs if x in cells and y in cells]
    bad = [f"{x}–{y}" for x, y in tested if not connected(attach(cells[x]), attach(cells[y]))]
    return len(tested) - len(bad), len(tested), bad



def _neighbours(grid_doc):
    return HexGrid(grid_doc["radius"], grid_doc["cols"], grid_doc["rows"])


def _de_t(t: float | None) -> str:
    """Tonnen deutsch: „15,8 Mio. t“, „190 Tsd. t“, „0 t“."""
    if t is None:
        return "–"
    if t >= 1e6:
        return f"{t / 1e6:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".") + " Mio. t"
    if t >= 1e3:
        return f"{t / 1e3:,.0f}".replace(",", ".") + " Tsd. t"
    return f"{t:.0f} t"


def check(web_dir: Path) -> list[tuple[str, str]]:
    path = Path(web_dir) / "infrastructure.json"
    if not path.exists():
        return [("NOTE", "infrastructure.json not built (optional; run: build infrastructure --deps)")]
    out = []
    doc = json.loads(path.read_text())
    for k in ("version", "vintage", "sources", "road_classes", "roads", "rail", "ports", "ports_unmapped", "airports"):
        if k not in doc:
            out.append(("FAIL", f"infrastructure.json lacks '{k}'"))
    if any(lv == "FAIL" for lv, _ in out):
        return out
    if doc["version"] != 1:
        out.append(("FAIL", f"infrastructure.json version {doc['version']!r} (expected 1)"))
    wpath = Path(web_dir) / "world.json"
    world = json.loads(wpath.read_text()) if wpath.exists() else None
    if not world or "grid" not in world:
        return out + [("NOTE", "infrastructure.json: world.json unavailable, cell checks skipped")]
    grid = _neighbours(world["grid"])
    owner = world.get("owner") or []
    n = grid.size
    county_ids = {c["geoid"] for c in world.get("counties", [])}
    cpath = Path(web_dir) / "cities.json"
    city_ids = {c["id"] for c in json.loads(cpath.read_text())} if cpath.exists() else None
    spath = Path(web_dir) / "sources.json"
    if spath.exists():
        src = json.loads(spath.read_text())
        ids = {s["id"] for s in (src.get("sources", src) if isinstance(src, dict) else src) if isinstance(s, dict)}
        miss = [s for s in doc["sources"] if s not in ids]
        if ids and miss:
            out.append(("WARN", f"infrastructure.json cites sources missing from sources.json: {miss}"))

    def bad_link(link, ncls):
        if not isinstance(link, list) or len(link) < 3:
            return "shape"
        a, b, c = link[:3]
        if not all(isinstance(v, int) for v in (a, b, c)):
            return "types"
        if not (0 <= a < b < n):
            return "order/range"
        if b not in grid.neighbours(a):
            return "not neighbours"
        if len(owner) == n and (owner[a] == -2 or owner[b] == -2):
            return "foreign land end"
        if len(owner) == n and owner[a] < 0 and owner[b] < 0:
            return "no German land end"
        if not 0 <= c < ncls:
            return "class"
        return None

    for key, ncls in (("roads", len(doc["road_classes"])), ("rail", len(doc.get("rail_tiers") or [0, 1]))):
        links = doc[key]
        bad = [(l, why) for l in links if (why := bad_link(l, ncls))]
        pairs = [tuple(l[:2]) for l in links if isinstance(l, list)]
        dup = len(pairs) - len(set(pairs))
        if bad or dup:
            out.append(("FAIL", f"infrastructure.json {key}: {len(bad)} bad links (e.g. {bad[:2]}), {dup} duplicates"))
        else:
            cells = {c for l in links for c in l[:2]}
            out.append(("PASS", f"infrastructure.json {key}: {len(links)} neighbour links on {len(cells)} hexes"))
    if len(owner) == n and not any(lv == "FAIL" for lv, _ in out):
        parts = []
        for key in ("roads", "rail"):
            wet, dead = water_ends(doc[key], owner)
            cells = sorted({c for link in dead for c in link[:2] if owner[c] == -1})
            parts.append(f"{key} {len(wet)}" + (f" ({len(dead)} Sackgasse{'n' if len(dead) != 1 else ''} im Wasser: "
                                                 f"Hex {', '.join(map(str, cells))})" if dead else
                                                 " (Durchgänge: Brücke, Damm oder Ufer)" if wet else ""))
        out.append(("NOTE", "infrastructure.json Verbindungen mit Wasser-Ende: " + ", ".join(parts)))
    if any(not (r[3] is None or isinstance(r[3], str)) for r in doc["roads"] if len(r) > 3):
        out.append(("FAIL", "infrastructure.json roads: route name must be a string or null"))

    def check_sites(key, num_keys):
        probs = []
        for s in doc[key]:
            c = s.get("cell")
            if not isinstance(c, int) or not 0 <= c < n or (len(owner) == n and owner[c] < 0):
                probs.append(f"{s.get('id')}: cell {c!r} is not German land")
                continue
            if any(s.get(k) is not None and not isinstance(s.get(k), (int, float)) for k in num_keys):
                probs.append(f"{s.get('id')}: non-numeric value")
            cx, cy = grid.center(*grid.col_row(c))
            if not all(isinstance(s.get(k), (int, float)) for k in ("x", "y")) or \
                    math.dist((cx, cy), (s["x"], s["y"])) > (SITE_RINGS + 1) * world["grid"]["radius"] * 2:
                probs.append(f"{s.get('id')}: x/y far from its cell")
            if s.get("county") is not None and county_ids and s["county"] not in county_ids:
                probs.append(f"{s.get('id')}: unknown county {s['county']}")
            if s.get("cbsa") is not None and city_ids is not None and s["cbsa"] not in city_ids:
                probs.append(f"{s.get('id')}: unknown cbsa {s['cbsa']}")
        ids = [s.get("id") for s in doc[key]]
        if len(ids) != len(set(ids)):
            probs.append("duplicate ids")
        return probs

    hub_ids = set(doc.get("hubs") or {})
    for key, nums in (("ports", ("tons", "inward", "outward", "rank")),
                      ("airports", ("passengers", "passengers_prev", "cargo_t"))):
        probs = check_sites(key, nums)
        if key == "airports":
            probs += [f"{a.get('id')}: unknown hub class {a.get('hub')!r}" for a in doc[key]
                      if a.get("hub") is not None and a["hub"] not in hub_ids]
        if probs:
            out.append(("FAIL", f"infrastructure.json {key}: {len(probs)} problems, e.g. {probs[:3]}"))
        else:
            metro = sum(1 for s in doc[key] if s.get("cbsa"))
            out.append(("PASS", f"infrastructure.json {key}: {len(doc[key])} sites, {metro} in a mapped metro"))
    hubs = Counter(a.get("hub") for a in doc["airports"])
    out.append(("NOTE", "infrastructure.json airports by class: " + ", ".join(f"{k or 'none'} {v}" for k, v in
                                                                            sorted(hubs.items(), key=lambda kv: str(kv[0])))))
    unmapped = doc["ports_unmapped"]
    if unmapped:
        total = sum(p.get("tons") or 0 for p in unmapped)
        no_coord = sum(1 for p in unmapped if p.get("reason") == "no_coordinate")
        names = ", ".join(f"{p['name']} {_de_t(p.get('tons'))}" for p in sorted(unmapped, key=lambda p: -(p.get("tons") or 0)))
        out.append(("NOTE", f"infrastructure.json ports: {len(unmapped)} of {len(unmapped) + len(doc['ports'])} sea ports "
                            f"not on the map ({no_coord} without coordinate, {len(unmapped) - no_coord} without a land hex "
                            f"nearby; {_de_t(total)} together): {names}"))
    if city_ids is not None and cpath.exists():
        cells = {c["name"]: c["cell"] for c in json.loads(cpath.read_text()) if isinstance(c.get("cell"), int)}
        if world.get("projection"):
            proj = MapProjection(**world["projection"])
            for name, (lon, lat) in BORDER_POINTS.items():
                cell = grid.cell_at(*proj(lon, lat))
                if cell >= 0:
                    cells[name] = cell
        parts = []
        for label, links, mx in (("Autobahn", doc["roads"], 0), ("Bahn-Hauptstrecke", [l for l in doc["rail"] if l[2] == 0], 9),
                                 ("Bahn gesamt", doc["rail"], 9)):
            ok, n, bad = corridor_connectivity(grid, links, cells, max_class=mx)
            if n:
                parts.append(f"{label} {ok}/{n}" + (f" (nicht: {', '.join(bad)})" if bad else ""))
        if parts:
            out.append(("NOTE", "infrastructure.json corridors (known city pairs joined by the network): " + "; ".join(parts)))
    size = path.stat().st_size
    if size > 300_000:
        out.append(("WARN", f"infrastructure.json is {size / 1e3:.0f} kB (eager files should stay under ~300 kB)"))
    return out
