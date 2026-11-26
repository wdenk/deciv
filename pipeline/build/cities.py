"""Städte = Eurostat-Metropolregionen und Kreisbanner (Entwurf §6.6), Erträge aus NUTS-3-Daten (§6.5).

Jede Metropolregion des Profilgebiets (`eurostat_metro`) wird eine Stadt (`id` = Metro-Code, `metro: true`), jeder
übrige Kreis ein Kreisbanner (`id` = NUTS-3-Code, `metro: false`, benannt nach seiner größten Gemeinde), sodass jeder
Kreis zu genau einer Stadt gehört. Eine Stadt ist die exakte Summe ihrer Kreise (`yields.sum_regions`, `economy`).

Position: die größte Gemeinde der Mitgliedskreise (`eurostat_lau`), Koordinate aus GeoNames (Postleitzahlorte des
Kreises, sonst Orte mit Punkt in einem Mitgliedskreis), sonst GISCO-URAU, sonst die Mitte des bevölkerungsreichsten
Mitgliedskreises (`place_source`). Jede Stadt behält ihre wahre Position (x, y) und bekommt eine Land-Zelle für ihr
Banner: das Hex ihres Ortes, wenn es frei ist und zu ihren Kreisen gehört, sonst ein freies Hex bis 2 Ringe weiter,
das einen ihrer Kreise in seinen Stichproben führt (Kreisgebiet zuerst); erst ohne ein solches teilt sie ein Hex.
Größere Städte wählen zuerst. Dazu Kreise, Footprint (Mehrheit 4 von 7 Stichproben), Ränge und Nachbarn nach
Einwohnern (docs/DATA_CONTRACTS.md v3).
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from ..core import nuts, profile
from ..core.geo import MapProjection, Shape
from ..core.hexgrid import HexGrid
from ..core.store import load_interim, load_interim_payload, write_web
from .yields import INDUSTRIES, economy, sum_regions, yield_defs

# Keine BA-Quelle in A1 (M3 gescheitert): ba_beschaeftigte steht nicht in REQUIRES, Science/Culture der Städte null.
REQUIRES = ["_world", "gisco_nuts", "nuts_stats", "eurostat_metro", "eurostat_lau", "geonames", "gisco_urau"]
PRODUCES = ["cities.json", "nation.json"]

PLACE_SOURCES = ("geonames", "urau", "kreismitte")

# ---------------------------------------------------------------- names (eurostat_lau, GeoNames)

_ST = re.compile(r"(?<![\w.])st\.\s*")  # "St. Wendel" = "Sankt Wendel"
_ABBR = re.compile(r"\s+[a-zäöü]{1,2}\.")  # "i.OB", "a.d.Aisch", "b.Coburg", "a. d. Lahn"
_PREP = re.compile(r"\s+(?:an der|an|am|im|in|bei|ob der|vor der|auf der)\s+")  # "Weilheim in Oberbayern"


def display_name(lau_name: str) -> str:
    """Anzeigename einer Gemeinde aus eurostat_lau: Text vor dem ersten Komma, getrimmt ("Stuttgart,
    Landeshauptstadt" → "Stuttgart", "Weilheim i.OB, St" → "Weilheim i.OB"); Leerraum um "/" und doppelter
    Leerraum entfallen ("Herxheim bei Landau/ Pfalz" → "Herxheim bei Landau/Pfalz")."""
    name = lau_name.split(",", 1)[0]
    return " ".join(re.sub(r"\s*/\s*", "/", name).split())


def norm(name: str) -> str:
    """Vergleichsform eines Ortsnamens: Kleinschrift, ß → ss, "St." → "Sankt", Leerraum vereinheitlicht."""
    s = " ".join(re.sub(r"\s*/\s*", "/", name.casefold()).split())
    return _ST.sub("sankt ", s).strip()


def base_name(name: str) -> str:
    """Stammform für den zweiten Abgleich: norm() ohne Klammerzusatz, Zweitnamen nach "/", abgekürzte und
    ausgeschriebene Lagezusätze ("Weilheim i.OB" = "Weilheim in Oberbayern" → "weilheim")."""
    s = re.split(r"[(/]", norm(name), maxsplit=1)[0]
    s = _ABBR.split(s, maxsplit=1)[0]
    s = _PREP.split(s, maxsplit=1)[0]
    return s.strip()


# ---------------------------------------------------------------- county banners: county name, kind, banner name

_KREISFREI = re.compile(r",\s*(?:Kreisfreie Stadt|Stadtkreis)$")
_GENUS = re.compile(r"kreis|^region |^regionalverband |^städteregion ", re.IGNORECASE)
LKR = "Lkr. "  # prefix of a Landkreis whose name another banner already carries (Passau, Landshut, Kassel …)


def clean_county_name(gisco_name: str) -> str:
    """Kreisname ohne die GISCO-Zusätze ", Kreisfreie Stadt", ", Stadtkreis", ", Landkreis" und " (DE)"
    ("Passau, Landkreis" → "Passau", "Friesland (DE)" → "Friesland"); Gattungen im Namen bleiben ("Landkreis Rostock")."""
    s = re.sub(r",\s*(?:Kreisfreie Stadt|Stadtkreis|Landkreis)$", "", gisco_name.strip())
    return re.sub(r"\s*\(DE\)$", "", s).strip()


def kind_by_name(gisco_name: str) -> str:
    """Kreisart nach dem GISCO-Namen: "kreisfrei" mit Zusatz ", Kreisfreie Stadt" oder ", Stadtkreis", sonst "landkreis"."""
    return "kreisfrei" if _KREISFREI.search(gisco_name.strip()) else "landkreis"


def kind_by_count(n_gemeinden: int) -> str:
    """Kreisart nach der Zahl der Gemeinden in eurostat_lau: eine Gemeinde = kreisfreie Stadt."""
    return "kreisfrei" if n_gemeinden == 1 else "landkreis"


def has_genus(county_name: str) -> bool:
    """Trägt der Kreisname schon eine Gattung ("Rhein-Sieg-Kreis", "Region Hannover", "Städteregion Aachen",
    "Regionalverband Saarbrücken", "Landkreis Rostock")?"""
    return bool(_GENUS.search(county_name))


def full_name(county_name: str, kind: str) -> str:
    """`full` eines Kreisbanners: "Kreisfreie Stadt Passau", "Landkreis Prignitz"; Namen mit Gattung bleiben."""
    if kind == "kreisfrei":
        return f"Kreisfreie Stadt {county_name}"
    return county_name if has_genus(county_name) else f"Landkreis {county_name}"


def spell(name: str) -> str:
    """Eine Schreibung für Abkürzungen, gleich aus welcher Quelle (P10d): nach jedem Abkürzungspunkt vor einem
    Buchstaben ein Leerzeichen ("Weiden i.d.OPf." → "Weiden i. d. OPf.", "Dillingen a.d. Donau" → "… a. d. Donau")."""
    return re.sub(r"\.(?=[^\W\d_])", ". ", name)


def county_display_name(gisco_name: str, gemeinden: list[str]) -> str:
    """Kreisname für Banner (`county_name`, `full`) und Kreistabelle (counties.json), eine Regel (P10d): der GISCO-Name
    ohne Zusätze (clean_county_name); eine kreisfreie Stadt mit genau einer Gemeinde (`gemeinden`: deren eurostat_lau-
    Namen) heißt wie diese Gemeinde (amtlicher Name, GISCO schreibt etwa „Weiden i. d. Opf“), ein Zweitname nach "/"
    entfällt, wenn GISCO nur den Teil davor führt ("Cottbus/Chóśebuz" → "Cottbus", wie place_of). Dann spell()."""
    clean = clean_county_name(gisco_name)
    if kind_by_name(gisco_name) == "kreisfrei" and len(gemeinden) == 1:
        lau = display_name(gemeinden[0])
        first = lau.split("/", 1)[0]
        clean = first if "/" in lau and norm(first) == norm(clean) else lau
    return spell(clean)


_BRACKET = re.compile(r"\s*\([^()]*\)$")


def banner_names(cities: list[dict]) -> None:
    """Setzt `name` der Kreisbanner: kreisfrei = der Ort (`place`), Landkreis = der bereinigte Kreisname; trägt ein
    anderer Banner (auch eine Metro) schon diesen Namen, bekommt der Landkreis das Präfix LKR (Namen mit Gattung
    bleiben). Ein Klammerzusatz am Ende ("Oldenburg (Oldenburg)", "Nienburg (Weser)") entfällt bei allen Städten, wenn
    die Stammform (base_name) unter allen Namen eindeutig bleibt; sonst bleibt er ("Frankfurt (Oder)" neben "Frankfurt
    am Main"). `full` behält ihn (P10d). Zwei gleiche Namen danach sind ein Fehler (ValueError)."""
    banners = [c for c in cities if not c["metro"]]
    for c in banners:
        c["name"] = spell(c["place"] if c["county_kind"] == "kreisfrei" else c["county_name"])
    count = Counter(norm(c["name"]) for c in cities)
    for c in banners:
        if c["county_kind"] == "landkreis" and count[norm(c["name"])] > 1 and not has_genus(c["county_name"]):
            c["name"] = LKR + c["county_name"]
    stems = Counter(base_name(c["name"]) for c in cities)
    for c in cities:
        if _BRACKET.search(c["name"]) and stems[base_name(c["name"])] == 1:
            c["name"] = _BRACKET.sub("", c["name"])
    dup = sorted(n for n, k in Counter(norm(c["name"]) for c in cities).items() if k > 1)
    if dup:
        raise ValueError(f"Bannernamen mehrfach vergeben: {', '.join(dup)}")


def state_capital_problems(capitals: tuple, gemeinden: dict[str, list[str]]) -> list[str]:
    """Prüft die Landeshauptstädte des Profils (NUTS-3-Code, Ortsname) gegen eurostat_lau (`gemeinden`: NUTS 3 →
    Gemeindenamen): je Eintrag genau eine Gemeinde dieses Namens im Kreis. Leere Liste = alle eindeutig."""
    out = []
    for geoid, name in capitals:
        n = sum(1 for g in gemeinden.get(geoid, ()) if norm(display_name(g)) == norm(name))
        if n != 1:
            out.append(f"{geoid} {name}: {n} Gemeinden dieses Namens im Kreis")
    return out


def mark_state_capitals(cities: list[dict], capitals: tuple) -> None:
    """`state_capital` je Stadt: wahr, wenn eine Landeshauptstadt des Profils in ihren Kreisen liegt und die Stadt nach
    ihr heißt (eine Metropolregion nach ihrem namensgebenden Ort: Potsdam in der Metropolregion Berlin markiert sie nicht)."""
    for c in cities:
        c["state_capital"] = any(g in c["counties"] and base_name(c["name"]) == base_name(name) for g, name in capitals)


def _match(items: list[dict], key: str, name: str) -> tuple[str, list[dict]] | None:
    """(getroffener Name, Treffer) für `name` unter `items[key]`: erst gleiche Vergleichsform, dann gleiche Stammform
    (bei mehreren Namen der mit den meisten Zeilen), dann dasselbe für den ersten Teil eines Doppelnamens mit "-"
    ("Aue-Bad Schlema" → "Aue"). None ohne Treffer."""
    names = [name] + ([name.split("-", 1)[0]] if "-" in name else [])
    for n in names:
        exact = [r for r in items if norm(r[key]) == norm(n)]
        if exact:
            return exact[0][key], exact
        groups: dict[str, list[dict]] = defaultdict(list)
        b = base_name(n)
        for r in items:
            if b and base_name(r[key]) == b:
                groups[r[key]].append(r)
        if groups:
            hit = min(groups, key=lambda k: (-len(groups[k]), k))
            return hit, groups[hit]
    return None


class PlaceIndex:
    """Position und Anzeigename einer Stadt aus ihren Mitgliedskreisen (Entwurf §6.6), über einmal aufgebaute Indizes
    der Interims eurostat_lau, geonames, gisco_urau und gisco_nuts. Polygone bleiben in Länge/Breite."""

    def __init__(self, lau: dict, geonames: dict, urau: dict, gisco: dict):
        self.gemeinden: dict[str, list[dict]] = defaultdict(list)
        for g in lau["gemeinden"]:
            self.gemeinden[g["nuts3"]].append(g)
        self.postal: dict[str, list[dict]] = defaultdict(list)
        for p in geonames["postal"]:
            self.postal[p["kreis_ags"]].append(p)
        self.cities = geonames["cities"]
        self.urau = urau["cities"]
        self.counties = {c["geoid"]: c for c in gisco.get("counties", [])}
        self._shapes: dict[str, Shape] = {}

    def shape(self, geoid: str) -> Shape | None:
        if geoid not in self._shapes and geoid in self.counties:
            self._shapes[geoid] = Shape([[tuple(p) for p in r] for r in self.counties[geoid]["rings"]])
        return self._shapes.get(geoid)

    def largest(self, members: list[str]) -> dict | None:
        """Die Gemeinde mit der größten Bevölkerung in den Mitgliedskreisen (bei Gleichstand der kleinere AGS)."""
        gem = [g for m in members for g in self.gemeinden.get(m, ()) if g.get("population") is not None]
        return min(gem, key=lambda g: (-g["population"], g["ags"])) if gem else None

    def place_of(self, members: list[str], county_pop: dict[str, int | None]) -> tuple[float, float, str, str]:
        """(lon, lat, Anzeigename des größten Orts, place_source). Reihenfolge: GeoNames-Postleitzahlorte im Kreis
        der Gemeinde (Mittel ihrer Punkte), GeoNames-Orte mit Punkt in einem Mitgliedskreis (der größte), URAU-Stadt
        mit NUTS 3 unter den Mitgliedern, sonst die Mitte des bevölkerungsreichsten Mitgliedskreises. Ein Zweitname
        nach "/" (sorbisch: "Cottbus/Chóśebuz") entfällt, wenn der Treffer nur den Teil davor führt."""
        best = self.largest(members)
        top = max(members, key=lambda g: (county_pop.get(g) or 0, g))
        if best is None:
            c = self.counties.get(top) or {}
            return c.get("lon"), c.get("lat"), display_name(c.get("name") or top), "kreismitte"
        name = display_name(best["name"])

        def named(hit: str) -> str:
            first = name.split("/", 1)[0]
            return first if "/" in name and norm(hit) == norm(first) else name

        found = _match(self.postal.get(best["ags"][:5], []), "ort", name)
        if found:
            hit, rows = found
            return (sum(r["lon"] for r in rows) / len(rows), sum(r["lat"] for r in rows) / len(rows), named(hit),
                    "geonames")
        shapes = [s for s in (self.shape(m) for m in members) if s]
        inside = [c for c in self.cities if any(s.contains(c["lon"], c["lat"]) for s in shapes)]
        found = _match(inside, "name", name)
        if found:
            hit, rows = found
            c = max(rows, key=lambda r: r.get("population") or 0)
            return c["lon"], c["lat"], named(hit), "geonames"
        found = _match([u for u in self.urau if u.get("nuts3") in members], "name", name)
        if found:
            hit, rows = found
            return rows[0]["lon"], rows[0]["lat"], named(hit), "urau"
        c = self.counties.get(top) or {}
        return c.get("lon"), c.get("lat"), name, "kreismitte"


# ---------------------------------------------------------------- cities and their counties


def select_metros(metros: dict, counties: list[str]) -> tuple[dict, list[tuple[str, str]]]:
    """(Metros des Profilgebiets, deren Mitglieder alle Kreise der Karte sind; [(id, Grund)] der übrigen).
    Die Kreise einer weggelassenen Metro bekommen Kreisbanner (z. B. CH003M Basel mit DE139 Lörrach)."""
    area = profile.get()
    known = set(counties)
    kept, dropped = {}, []
    for mid, m in sorted(metros.items()):
        if not area.in_area(mid):
            dropped.append((mid, f"Metro außerhalb des Profilgebiets {area.country}"))
            continue
        missing = [g for g in m["members"] if g not in known]
        if missing:
            dropped.append((mid, f"Mitglieder nicht auf der Karte: {', '.join(missing)}"))
            continue
        kept[mid] = m
    return kept, dropped


def city_members(metros: dict, counties: list[str]) -> dict[str, dict]:
    """id → {"metro", "name", "members"}: jede Metro mit ihren Kreisen, dazu (Profil county_banners) ein
    Kreisbanner je übrigem Kreis (id = NUTS-3-Code, name = None, wird nach dem größten Ort benannt).
    Ein Kreis in zwei Metros ist ein Fehler (ValueError)."""
    out: dict[str, dict] = {}
    seen: dict[str, str] = {}
    for mid, m in metros.items():
        for g in m["members"]:
            if g in seen:
                raise ValueError(f"Kreis {g} gehört zu zwei Metropolregionen: {seen[g]} und {mid}")
            seen[g] = mid
        out[mid] = {"metro": True, "name": m["name"], "members": sorted(m["members"])}
    if profile.get().county_banners:
        for g in counties:
            if g not in seen:
                out[g] = {"metro": False, "name": None, "members": [g]}
    return out


def city_of_county(cities: list[dict]) -> dict[str, str]:
    """NUTS-3-Code → Stadt-id (00 §5.9); jeder Kreis genau einmal (ValueError sonst)."""
    out: dict[str, str] = {}
    for c in cities:
        for g in c["counties"]:
            if g in out:
                raise ValueError(f"Kreis {g} gehört zu zwei Städten: {out[g]} und {c['id']}")
            out[g] = c["id"]
    return out


# ---------------------------------------------------------------- cells


def ring_search(grid: HexGrid, start: int, max_rings: int):
    """Yield (ring, cell) for every cell within `max_rings` steps of `start`, nearest rings first."""
    seen = {start}
    frontier = [start]
    yield 0, start
    for ring in range(1, max_rings + 1):
        nxt = []
        for c in frontier:
            for n in grid.neighbours(c):
                if n not in seen:
                    seen.add(n)
                    nxt.append(n)
                    yield ring, n
        frontier = nxt


def nearest_land(grid: HexGrid, owner: list[int], cell: int, x: float, y: float, state: int, max_rings=8):
    """Nearest land cell of the area to (x, y), preferring `state`: the first ring with land, plus one more."""
    found_ring = None
    best = None
    for ring, c in ring_search(grid, cell, max_rings):
        if found_ring is not None and ring > found_ring + 1:
            break
        if owner[c] < 0:
            continue
        found_ring = ring if found_ring is None else found_ring
        cx, cy = grid.center(*grid.col_row(c))
        score = (owner[c] != state, math.hypot(cx - x, cy - y))
        if best is None or score < best[0]:
            best = (score, c)
    return best[1] if best else -1


CELL_REACH = 2  # rings searched for a free banner cell (as free_cell in the original)


def assign_cells(cities: list[dict], world: dict, grid: HexGrid) -> dict:
    """Banner-Zelle `cell` je Stadt (Liste nach Einwohnern absteigend; größere wählen zuerst). Regel des
    Orchestrators zu P5b: zuerst das Hex des Ortes, wenn es frei ist und zu einem Mitgliedskreis gehört; sonst das
    nächste freie Land-Hex bis CELL_REACH Ringe, das im Kreisgebiet liegt (bevorzugt) oder einen Mitgliedskreis in
    seinen county_samples führt; erst ohne ein solches teilt die Stadt das nächste dieser Hexe (oder, ohne jedes,
    das nächste Land-Hex). Rückgabe: {"moved": [Namen nicht auf dem Hex ihres Ortes], "foreign": [Namen auf dem Hex
    eines anderen Kreises], "shared": {Zelle: [Namen]}}."""
    owner, county, samples = world["owner"], world["county"], world["county_samples"]
    index = {g: i for i, g in enumerate(world["counties"])}
    holders: dict[int, list[str]] = defaultdict(list)
    moved, foreign = [], []
    for c in cities:
        mem = {index[g] for g in c["counties"] if g in index}
        x, y = c["x"], c["y"]

        def own(i):
            return owner[i] >= 0 and county[i] in mem

        def touches(i):
            return owner[i] >= 0 and any(k in mem for k in samples[i])

        def dist(i):
            cx, cy = grid.center(*grid.col_row(i))
            return math.hypot(cx - x, cy - y)

        start = grid.cell_at(x, y)
        if start < 0:  # off the grid (should not happen for places of the area): start from the nearest land cell
            start = min((i for i in range(grid.size) if owner[i] >= 0), key=dist)
        if own(start) and start not in holders:
            cell = start
        else:
            near = [i for _, i in ring_search(grid, start, CELL_REACH) if own(i) or touches(i)]
            free = [i for i in near if i not in holders]
            if free:
                cell = min(free, key=lambda i: (not own(i), dist(i)))
            elif near:
                cell = min(near, key=lambda i: (not own(i), dist(i)))
            else:
                cell = nearest_land(grid, owner, start, x, y, -1)
        holders[cell].append(c["name"])
        c["cell"] = cell
        if cell != start:
            moved.append(c["name"])
        if owner[cell] >= 0 and county[cell] not in mem:
            foreign.append(c["name"])
    return {"moved": moved, "foreign": foreign, "shared": {k: v for k, v in holders.items() if len(v) > 1}}


FOOTPRINT_MAJORITY = 4  # of a cell's 7 county samples
PEERS = 5
YIELD_KEYS = [y["key"] for y in yield_defs(False)]
RANK_KEYS = ["population", "gdp", "gdp_per_capita", "growth"] + YIELD_KEYS


def footprints(world: dict, members: dict[str, list[str]]) -> dict[str, set[int]]:
    """City id → land cells of the area where at least FOOTPRINT_MAJORITY of the 7 county samples are member counties."""
    city_of = {g: code for code, geoids in members.items() for g in geoids}
    by_index = [city_of.get(g) for g in world["counties"]]
    out: dict[str, set[int]] = {}
    for cell, s in enumerate(world["county_samples"]):
        if not s or world["owner"][cell] < 0:
            continue
        votes: dict[str, int] = {}
        for k in s:
            code = by_index[k] if k >= 0 else None
            if code:
                votes[code] = votes.get(code, 0) + 1
        for code, n in votes.items():
            if n >= FOOTPRINT_MAJORITY:
                out.setdefault(code, set()).add(cell)
    return out


def add_ranks(cities: list[dict]) -> None:
    """ranks: 1 = highest among all cities, null where the value is null (cities are sorted by population,
    so ties keep population order). peers: the PEERS cities closest in population (by ratio)."""
    def value(c, key):
        if key == "gdp_per_capita":
            return c["gdp"] / c["population"] if c.get("gdp") is not None and c.get("population") else None
        if key in ("population", "gdp", "growth"):
            return c.get(key)
        return c["yields"].get(key)

    for c in cities:
        c["ranks"] = {}
    for key in RANK_KEYS:
        have = [c for c in cities if value(c, key) is not None]
        have.sort(key=lambda c: -value(c, key))  # stable: ties stay in population order
        for r, c in enumerate(have, 1):
            c["ranks"][key] = r
        for c in cities:
            c["ranks"].setdefault(key, None)
    for i, c in enumerate(cities):
        lp = math.log(c["population"])
        near = sorted((abs(math.log(o["population"]) - lp), j) for j, o in enumerate(cities) if j != i)
        c["peers"] = [cities[j]["id"] for _, j in near[:PEERS]]


def _names(items: list[str], n: int = 8) -> str:
    return ", ".join(items[:n]) + (" …" if len(items) > n else "")


def build() -> None:
    world = load_interim("_world")
    gisco = load_interim("gisco_nuts")
    stats_payload = load_interim_payload("nuts_stats")
    regions, years = stats_payload["data"]["regions"], stats_payload["data"]["years"]
    all_metros = load_interim("eurostat_metro")["metros"]
    idx = PlaceIndex(load_interim("eurostat_lau"), load_interim("geonames"), load_interim("gisco_urau"), gisco)
    proj = MapProjection(**world["projection"])
    grid = HexGrid(**world["grid"])
    area = profile.get()

    metros, dropped = select_metros(all_metros, world["counties"])
    groups = city_members(metros, world["counties"])
    abbr = dict(zip(world["states"], world["state_abbr"]))
    county_name = {c["geoid"]: c["name"] for c in gisco["counties"]}
    county_pop = {g: (regions.get(g) or {}).get("population") for g in world["counties"]}

    cities, no_pop, kinds_differ = [], [], []
    for cid, grp in groups.items():
        members = grp["members"]
        rec = sum_regions(members, regions)
        if not rec["population"]:
            no_pop.append(cid)  # a city without population would break the ordering and the ranks
            continue
        lon, lat, place, source = idx.place_of(members, county_pop)
        x, y = proj(lon, lat)
        cname = kind = None
        if not grp["metro"]:
            gname = county_name.get(cid, place)
            cname, kind = county_display_name(gname, [g["name"] for g in idx.gemeinden.get(cid, ())]), kind_by_name(gname)
            if kind != kind_by_count(len(idx.gemeinden.get(cid, ()))):
                kinds_differ.append(f"{cid} {gname} ({len(idx.gemeinden.get(cid, ()))} Gemeinden)")
        cities.append({
            "id": cid,
            "name": grp["name"],  # Kreisbanner: banner_names() below
            "full": f"{grp['name']} (Metropolregion)" if grp["metro"] else full_name(cname, kind),
            "place": spell(place),
            "county_name": cname,
            "county_kind": kind,
            "states": sorted({abbr[nuts.parent(g, 1)] for g in members}),
            "metro": grp["metro"],
            "capital": cid == area.capital,
            "x": round(x, 1),
            "y": round(y, 1),
            "place_source": source,
            "cell": -1,
            **economy(rec, None, years, None),
            "counties": members,
        })
    banner_names(cities)
    on_map = tuple(c for c in area.state_capitals if c[0] in world["counties"])  # eine Testwelt hat nicht alle Kreise
    bad = state_capital_problems(on_map, {g: [x["name"] for x in v] for g, v in idx.gemeinden.items()})
    if bad:
        raise ValueError("Landeshauptstädte im Profil nicht eindeutig in eurostat_lau: " + "; ".join(bad))
    mark_state_capitals(cities, on_map)
    print(f"    Landeshauptstädte: {len(on_map)} von {len(area.state_capitals)} des Profils je genau eine Gemeinde in "
          f"eurostat_lau ({len({g[:3] for g, _ in on_map})} Länder); state_capital bei "
          f"{sum(c['state_capital'] for c in cities)} Städten")
    cities.sort(key=lambda c: (-c["population"], c["id"]))

    cells = assign_cells(cities, world, grid)
    feet = footprints(world, {c["id"]: c["counties"] for c in cities})
    own_only = []
    for c in cities:
        fp = feet.get(c["id"], set())
        if not fp:
            own_only.append(c["name"])
        c["footprint"] = sorted(fp | {c["cell"]})
    add_ranks(cities)

    n_metro = sum(c["metro"] for c in cities)
    src = Counter(c["place_source"] for c in cities)
    print(f"    {len(cities)} Städte: {n_metro} Metropolregionen, {len(cities) - n_metro} Kreisbanner; "
          f"Position: " + ", ".join(f"{k} {src[k]}" for k in PLACE_SOURCES))
    metro_places = [f"{c['name']} → {c['place']}" for c in cities if c["metro"] and c["place"] != c["name"]]
    banners = [c for c in cities if not c["metro"]]
    print(f"    Kreisart nach Name und Gemeindezahl gleich: {len(banners) - len(kinds_differ)} von {len(banners)}; "
          f"kreisfrei {sum(c['county_kind'] == 'kreisfrei' for c in banners)}, "
          f"Landkreis {sum(c['county_kind'] == 'landkreis' for c in banners)}")
    for label, items in (
        ("Kreise, deren Art nach Name und Gemeindezahl verschieden ist (Name gilt)", kinds_differ),
        ("Landkreise mit Präfix „Lkr.“ (Name schon vergeben)", [c["name"] for c in banners if c["name"].startswith(LKR)]),
        ("Metros weggelassen", [f"{i} ({why})" for i, why in dropped]),
        ("Städte ohne Bevölkerung weggelassen", no_pop),
        ("an der Kreismitte platziert (kein Ortstreffer)", [c["name"] for c in cities if c["place_source"] == "kreismitte"]),
        ("über URAU platziert", [c["name"] for c in cities if c["place_source"] == "urau"]),
        ("Metros, deren größter Ort anders heißt", metro_places),
        ("nicht auf dem Hex ihres Ortes", cells["moved"]),
        ("auf dem Hex eines anderen Kreises", cells["foreign"]),
        ("Zellen mit mehr als einer Stadt", ["+".join(v) for v in cells["shared"].values()]),
        ("mit Ein-Hex-Footprint (kein Hex mit Stichprobenmehrheit)", own_only),
    ):
        if items:
            print(f"    {len(items)} {label}: {_names(items, 40 if label.startswith('Landkreise') else 8)}")

    nation = economy(regions[area.country], None, years, None)
    print(f"    Einwohner aller Städte {sum(c['population'] for c in cities):,} ".replace(",", ".")
          + f"(Bund {nation['population']:,})".replace(",", "."))
    write_web("cities.json", cities)
    write_web("nation.json", {
        "vintage": stats_payload["vintage"],
        "year": years["population"],
        "gdp_vintage": f"Eurostat nama_10r_3gdp, {years['gdp']}",
        "nation": nation,
        "yields": yield_defs(False),
        "industries": dict(INDUSTRIES),
        "gdp_industries": {},
    })


# ---------------------------------------------------------------- builder check (pipeline check, part 3)


def check(web_dir: Path) -> list[tuple[str, str]]:
    """Jeder Kreis gehört zu genau einer Stadt (Entwurf §6.14), Platzierung ohne Ortstreffer, Science/Culture-
    Abdeckung (Entwurf §6.5), Metros/Kreisbanner und Banner auf dem Hex eines anderen Kreises."""
    web_dir = Path(web_dir)
    path = web_dir / "cities.json"
    if not path.exists():
        return [("NOTE", "cities.json fehlt")]
    rows = [c for c in json.loads(path.read_text()) if isinstance(c, dict)]
    out: list[tuple[str, str]] = []
    wpath = web_dir / "world.json"
    world = json.loads(wpath.read_text()) if wpath.exists() else None
    if world is None:
        out.append(("NOTE", "world.json fehlt, Kreiszuordnung nicht geprüft"))
    else:
        geoids = [c.get("geoid") for c in world.get("counties") or [] if isinstance(c, dict)]
        count = Counter(g for c in rows for g in c.get("counties") or [])
        missing = [g for g in geoids if not count[g]]
        double = sorted(g for g, n in count.items() if n > 1)
        unknown = sorted(set(count) - set(geoids))
        problems = []
        if missing and profile.get().county_banners:
            problems.append(f"ohne Stadt: {', '.join(missing)}")
        elif missing:
            out.append(("NOTE", f"{len(missing)} Kreise ohne Stadt (Profil ohne Kreisbanner): {_names(missing)}"))
        if double:
            problems.append(f"in mehreren Städten: {', '.join(double)}")
        if unknown:
            problems.append(f"nicht auf der Karte: {', '.join(unknown)}")
        if problems:
            out.append(("FAIL", f"Kreise nicht genau einer Stadt zugeordnet – {'; '.join(problems)}"))
        elif not missing:
            out.append(("PASS", f"{len(geoids)} Kreise, je genau einer Stadt zugeordnet"))
        county, index = world.get("county"), {g: i for i, g in enumerate(geoids)}
        if isinstance(county, list):
            off = [str(c.get("name")) for c in rows
                   if isinstance(c.get("cell"), int) and 0 <= c["cell"] < len(county) and county[c["cell"]] >= 0
                   and county[c["cell"]] not in {index.get(g) for g in c.get("counties") or []}]
            out.append(("NOTE", f"{len(off)} Banner auf dem Hex eines anderen Kreises" + (f": {_names(off, 40)}" if off else "")))

    names = Counter(norm(str(c.get("name"))) for c in rows)
    dup = sorted(n for n, k in names.items() if k > 1)
    out.append(("FAIL", f"Bannernamen mehrfach vergeben: {', '.join(dup)}") if dup
               else ("PASS", f"{len(rows)} Bannernamen, alle verschieden"))
    kinds = [str(c.get("id")) for c in rows if c.get("county_kind") not in (None, "kreisfrei", "landkreis")
             or (c.get("metro") is True and c.get("county_kind") is not None)]
    if kinds:
        out.append(("FAIL", f"county_kind muss kreisfrei, landkreis (Kreisbanner) oder null (Metro) sein: {_names(kinds)}"))
    nobool = [str(c.get("id")) for c in rows if not isinstance(c.get("state_capital"), bool)]
    if nobool:
        out.append(("FAIL", f"state_capital muss boolesch sein (fehlt oder falsch): {_names(nobool)}"))
    else:
        caps = [str(c.get("name")) for c in rows if c["state_capital"]]
        out.append(("NOTE", f"{len(caps)} Städte mit state_capital (Landeshauptstadt): {_names(caps, 40)}"))
    lkr = [str(c.get("name")) for c in rows if str(c.get("name")).startswith(LKR)]
    if lkr:
        out.append(("NOTE", f"{len(lkr)} Landkreise mit Präfix „Lkr.“: {_names(lkr, 40)}"))

    bad = [str(c.get("id")) for c in rows if "place_source" in c and c["place_source"] not in PLACE_SOURCES]
    if bad:
        out.append(("FAIL", f"place_source muss {', '.join(PLACE_SOURCES)} sein: {_names(bad)}"))
    absent = [str(c.get("id")) for c in rows if "place_source" not in c]
    if absent:
        out.append(("NOTE", f"{len(absent)} Städte ohne place_source: {_names(absent)}"))
    centre = [str(c.get("name")) for c in rows if c.get("place_source") == "kreismitte"]
    out.append(("NOTE", f"{len(centre)} Städte an der Kreismitte platziert (kein Ortstreffer)"
                + (f": {_names(centre, 40)}" if centre else "")))
    n = len(rows)
    have = {k: sum(1 for c in rows if (c.get("yields") or {}).get(k) is not None) for k in ("science", "culture")}
    out.append(("NOTE", f"Science: {have['science']} von {n} Städten mit Wert; "
                        f"Culture: {have['culture']} von {n} Städten mit Wert"))
    n_metro = sum(1 for c in rows if c.get("metro") is True)
    out.append(("NOTE", f"{n_metro} Metropolregionen, {n - n_metro} Kreisbanner"))
    return out
