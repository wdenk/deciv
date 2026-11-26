"""Länder (NUTS 1): Wirtschaftsprofil aus den Eurostat-Zeilen der Ebene 1, Ränge und ein Beschriftungsanker.

Dazu die Landbedeckungsanteile über die Hexe des Landes und die MW der Kraftwerke mit veröffentlichter Koordinate
(resources.json mapped.by_state, auch die unter der Symbolschwelle der Karte; nicht der gesamte Bestand des Landes:
Anlagen ohne Koordinate fehlen, Kohle, Gas und Öl stammen aus OPSD, Stand 2020).

Ränge laufen über alle 16 Länder (1 = größter Wert, null bei fehlendem Ertrag, Gleichstand nach Einwohnern). Der
Beschriftungsanker ist der „Pol der Unzugänglichkeit“ des Landes auf der Hexkarte (das Hex mit dem größten Abstand zur
Grenze in Hexschritten oder eines fast so tiefen, auf das ein größerer Name passt), bei länglichen Ländern entlang der
Hauptachse gedreht und auf die Länge des Landes durch den Anker zugeschnitten. `size` rechnet mit ~0,6 em je Zeichen
und wird auf `profile.label_km` begrenzt; bei Stadtstaaten (Berlin, Hamburg, Bremen) kann das Minimum größer sein als
das Land, das Frontend sollte solche Beschriftungen trotzdem begrenzen oder ausblenden.

Science und Culture der Länder kommen aus den eigenen Eurostat-Zeilen (J + M_N, R-U); es gibt keine BA-Quelle, `sv_*`
bleibt null.
"""

from __future__ import annotations

import json
import math
from collections import deque

from ..core import profile
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, load_interim_payload, write_web
from .yields import economy, yield_defs

# resources.json ist optional (fehlt sie, ist "energy" null); es gibt keine BA-Quelle (kein ba_beschaeftigte).
REQUIRES = ["_world", "gisco_nuts", "nuts_stats", "resources.json"]
PRODUCES = ["states.json"]


def label_anchor(grid: HexGrid, owner: list[int], s: int, name: str) -> dict | None:
    """{x, y, angle, size} for state index `s`, or None if it owns no hex (e.g. DC).

    angle: degrees, clockwise on screen (y down), in (-90, 90]. size: suggested font height in map km.
    """
    lo, hi = profile.get().label_km
    cells = [i for i, o in enumerate(owner) if o == s]
    if not cells:
        return None
    # Multi-source BFS from the border hexes inward.
    dist = {}
    queue = deque()
    for c in cells:
        nb = grid.neighbours(c)
        if len(nb) < 6 or any(owner[n] != s for n in nb):
            dist[c] = 0
            queue.append(c)
    while queue:
        c = queue.popleft()
        for n in grid.neighbours(c):
            if owner[n] == s and n not in dist:
                dist[n] = dist[c] + 1
                queue.append(n)
    pts = {c: grid.center(*grid.col_row(c)) for c in cells}
    mx = sum(p[0] for p in pts.values()) / len(cells)
    my = sum(p[1] for p in pts.values()) / len(cells)

    # Principal axis of the hex centres. Labels stay horizontal unless tilting them
    # along a clearly elongated state (at most 45°) allows a much bigger name.
    sxx = sum((p[0] - mx) ** 2 for p in pts.values())
    syy = sum((p[1] - my) ** 2 for p in pts.values())
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pts.values())
    theta = 0.5 * math.atan2(2 * sxy, sxx - syy)  # (-90°, 90°], clockwise on screen
    angles = [0.0] + ([theta] if 1 <= abs(math.degrees(theta)) <= 45 else [])
    step = grid.radius / 4

    def reach(x: float, y: float, ux: float, uy: float) -> float:
        """Distance (km) from (x, y) along (ux, uy) before leaving the state's hexes."""
        t = 0.0
        while True:
            c = grid.cell_at(x + (t + step) * ux, y + (t + step) * uy)
            if c < 0 or owner[c] != s:
                return t + step / 2
            t += step

    def fit(c: int, t: float) -> float:
        """Font height (km) for a label centred on hex c at angle t: ~0.6 em per character
        over 90% of the local run through c, and no taller than 80% of the local breadth.
        The run is then re-measured along the label's top and bottom edges (twice), so the
        whole box, not just its centre line, stays inside the state."""
        (x, y), ux, uy = pts[c], math.cos(t), math.sin(t)
        across = 2 * min(reach(x, y, -uy, ux), reach(x, y, uy, -ux))
        h, offsets = 0.8 * across, [0.0]
        for _ in range(3):
            along = min(
                2 * min(reach(x - o * uy, y + o * ux, ux, uy), reach(x - o * uy, y + o * ux, -ux, -uy))
                for o in offsets
            )
            h = min(h, 0.9 * along / (0.6 * max(len(name), 4)))
            offsets = [0.0, h / 2, -h / 2]
        return h

    # Candidates: the pole of inaccessibility and hexes nearly as deep; pick the one (and angle)
    # that fits the biggest label, a tilted label only if it is 25% bigger than a flat one.
    far = max(dist.values())
    best = None
    for c in cells:
        if dist[c] < far - 1:
            continue
        for t in angles:
            size = fit(c, t) / (1.25 if t else 1.0)
            score = (round(size), -math.hypot(pts[c][0] - mx, pts[c][1] - my))
            if best is None or score > best[0]:
                best = (score, c, t, size * (1.25 if t else 1.0))
    _, pole, angle, size = best
    px, py = pts[pole]
    return {
        "x": round(px, 1),
        "y": round(py, 1),
        "angle": round(math.degrees(angle), 1),
        "size": round(max(lo, min(hi, size)), 1),
    }


PCT_KEYS = ["forest", "crop", "pasture", "grass", "shrub", "wetland", "developed"]
ENERGY_NOTE = ("Leistung der Anlagen mit veröffentlichter Koordinate in diesem Land (resources.json mapped.by_state; "
               "MaStR ab 1 MW je Lokation, Kohle, Gas und Öl aus OPSD, Stand 2020), unabhängig davon, ob sie als Symbol "
               "auf der Karte stehen. Das ist nicht der Kraftwerksbestand des Landes: Anlagen ohne veröffentlichte "
               "Koordinate fehlen, Windparks auf See gehören zu keinem Land.")


def land_shares(world: dict, s: int) -> dict | None:
    """Mean world `pct` (0..100) over the state's cells with land-cover samples, as 0..1 fractions."""
    pct, cover, owner = world.get("pct"), world.get("cover"), world["owner"]
    if not pct or not cover:
        return None
    cells = [i for i, o in enumerate(owner) if o == s and cover[i]]
    if not cells:
        return None
    return {k: round(sum(pct[k][i] for i in cells) / len(cells) / 100, 3) for k in PCT_KEYS}


def energy_by_state() -> dict[str, dict] | None:
    """NUTS-1-Code → {unit, total, by_type, plants, note} aus resources.json `mapped.by_state` aller MW-Typen: die
    Anlagen mit veröffentlichter Koordinate je Land, nicht die Symbole (Korrekturrunde 1, P10d; die Symbolschwelle ändert
    hier nichts). Länder ohne Anlage bekommen die Nullzeile unter ""; None, wenn resources.json nicht gebaut ist."""
    path = WEB_DATA / "resources.json"
    if not path.exists():
        return None
    res = json.loads(path.read_text())
    mw_types = [t for t in res["types"] if t["unit"] == "MW"]
    ids = [t["id"] for t in mw_types]
    mw: dict[str, dict] = {}
    plants: dict[str, dict] = {}
    for t in mw_types:
        for fips, part in ((t.get("mapped") or {}).get("by_state") or {}).items():
            mw.setdefault(fips, dict.fromkeys(ids, 0))[t["id"]] += part["mw"]
            plants.setdefault(fips, dict.fromkeys(ids, 0))[t["id"]] += part["plants"]
    out = {}
    for fips in ["", *mw]:
        by_type = {k: round(v) for k, v in mw.get(fips, dict.fromkeys(ids, 0)).items()}
        out[fips] = {"unit": "MW", "total": sum(by_type.values()), "by_type": by_type,
                     "plants": plants.get(fips, dict.fromkeys(ids, 0)), "note": ENERGY_NOTE}
    return out


def rank_states(states: list[dict]) -> None:
    """ranks[key]: 1 = größter Wert unter allen Ländern, null bei fehlendem Ertrag; Gleichstand nach Einwohnern."""
    for s in states:
        s["ranks"] = {}
    for key in (y["key"] for y in yield_defs(False)):
        have = sorted((s for s in states if s["yields"][key] is not None),
                      key=lambda s: (-s["yields"][key], -(s["population"] or 0)))
        for r, s in enumerate(have, 1):
            s["ranks"][key] = r
        for s in states:
            s["ranks"].setdefault(key, None)


def build() -> None:
    world = load_interim("_world")
    gisco = load_interim("gisco_nuts")
    stats = load_interim_payload("nuts_stats")["data"]
    regions, years = stats["regions"], stats["years"]
    grid = HexGrid(**world["grid"])
    owner = world["owner"]
    names = {s["fips"]: s["name"] for s in gisco["states"]}
    abbr = dict(zip(world["states"], world["state_abbr"]))

    energy = energy_by_state()
    if energy is None:
        print("    resources.json nicht gebaut: energy bleibt null")
    states = []
    for i, fips in enumerate(world["states"]):
        name = names.get(fips, fips)
        states.append(
            {
                "fips": fips,
                "abbr": abbr[fips],
                "name": name,
                **economy(regions[fips], None, years, None),  # keine BA-Quelle: sv_* null, Science/Culture aus Eurostat
                "ranks": {},
                "label": label_anchor(grid, owner, i, name),
                "land": land_shares(world, i),
                "energy": dict(energy.get(fips) or energy[""]) if energy is not None else None,
            }
        )
    rank_states(states)
    write_web("states.json", states)
    no_label = [s["abbr"] for s in states if not s["label"]]
    print(f"    {len(states)} Länder" + (f"; ohne Hex (kein Anker): {', '.join(no_label)}" if no_label else ""))
