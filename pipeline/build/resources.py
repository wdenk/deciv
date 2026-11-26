"""Kraftwerke auf der Hex-Karte: große Kraftwerke und die Ballungen von Wind, Solar, Batterie, Biomasse, Geothermie.

Wie strategische Ressourcen auf einem Civ-Feld, aber nur bedeutende Standorte: jeder Typ hat eine Schwelle aus dem
Profil (`plant_min_mw`, `cluster_min_mw`, `offshore_rings`), die in seiner Beschreibung steht.

Zwei Quellen mit verschiedenem Datenstand (Datenvertrag, Abschnitt resources.json):
  * `mastr` (Marktstammdatenregister, aktuell): Wind an Land und auf See, Solar, Wasser, Biomasse, Geothermie,
    Batterie- und Pumpspeicher. Nur Anlagen mit veröffentlichter Koordinate und ab 1 MW je Lokation; die Summe der
    kartierten Anlagen ist NICHT der deutsche Bestand (dafür steht die Bundessumme `in_operation` je Typ).
  * `opsd` (Open Power System Data, Stand 2020-10-01): nur Kohle, Gas, Öl, weil das MaStR für Großkraftwerke keine
    Koordinaten führt. Seither stillgelegte Blöcke erscheinen noch, neuere fehlen; das steht in den Typbeschreibungen.
Es gibt keine Kernkraft-Kategorie (keine Einheit in Betrieb).

Ein Standort ist ein Hexfeld: alle Anlagen eines Brennstoffs in einem Hexfeld werden summiert (das MaStR führt ein
Kraftwerk oft als mehrere Lokationen, z. B. Pumpspeicher Wehr oder Laufwasser Iffezheim), und die Summe muss die
Schwelle erreichen. Ein Kraftwerk mit mehreren Brennstoffen erscheint einmal, als sein größter Brennstoff über der
Schwelle (`ONE_ICON`); bei Wind, Solar, Batterie, Biomasse und Geothermie zählt die Leistung jeder Anlage in jedem
Hexfeld mit, auch bei Hybridanlagen.

Jeder Eintrag trägt `state` (Kürzel des Landes, dem das Hexfeld gehört) und `cbsa` (Id der Stadt aus cities.json, zu
der der Kreis in der Hexfeldmitte gehört); `summary` summiert die gezeigten Standorte je Typ, bundesweit und je Land.
`types` steht in Rangfolge (bedeutendste zuerst); die Oberfläche kann diese Reihenfolge nutzen, wenn je Hexfeld nur
ein Symbol Platz hat.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from ..core import profile
from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web
from .cities import city_of_county

REQUIRES = ["_world", "mastr", "opsd", "cities.json"]
PRODUCES = ["resources.json"]

SOURCES = ("mastr", "opsd")
SOURCE_NAME = {"mastr": "MaStR", "opsd": "OPSD"}


def _t(id, name, emoji, color, source, fuel, mode, key, icon=None):
    """Typ-Definition. `fuel` ist der Brennstoff in der Quelle, `mode` "site" (Einzelstandort mit `plant_min_mw`)
    oder "cluster" (Ballung je Hexfeld mit `cluster_min_mw`), `key` der Schlüssel im Profil. Diese drei Felder
    sind intern und stehen nicht in resources.json."""
    return {"id": id, "name": name, "category": "energy", "emoji": emoji, "icon": icon or f"r-{id}", "color": color,
            "unit": "MW", "source": source, "fuel": fuel, "mode": mode, "key": key}


TYPES = [
    _t("hydro", "Wasserkraftwerk", "💧", "#3fa7d6", "mastr", "hydro", "site", "hydro"),
    _t("coal_plant", "Kohlekraftwerk", "🏭", "#5a5a5a", "opsd", "coal", "site", "coal"),
    _t("gas_plant", "Gaskraftwerk", "⚡", "#f08a24", "opsd", "gas", "site", "gas"),
    _t("oil_plant", "Ölkraftwerk", "🛢️", "#3a2f2a", "opsd", "oil", "site", "oil", icon="r-oil"),
    _t("pumped_storage", "Pumpspeicherkraftwerk", "🔄", "#2f7fb8", "mastr", "pumped_storage", "site", "pumped_storage"),
    _t("geothermal", "Geothermie", "♨️", "#d9534f", "mastr", "geothermal", "cluster", "geothermal"),
    _t("wind", "Windkraft", "🌬️", "#9fd8cb", "mastr", "wind", "cluster", "wind"),
    _t("solar", "Solarenergie", "☀️", "#ffc93c", "mastr", "solar", "cluster", "solar"),
    _t("battery", "Batteriespeicher", "🔋", "#7bc96f", "mastr", "battery", "cluster", "battery"),
    _t("biomass", "Biomasse", "🌱", "#8bb35a", "mastr", "bio", "cluster", "biomass"),
]
RANK = {t["id"]: i for i, t in enumerate(TYPES)}
BY_ID = {t["id"]: t for t in TYPES}
INTERNAL = ("fuel", "mode", "key")
FUEL_TYPE = {(t["source"], t["fuel"]): t["id"] for t in TYPES}  # (Quelle, Brennstoff) → Typ

# Das Profil kennt keine Schwelle für Öl und Biomasse (`plant_min_mw`/`cluster_min_base_mw` sind in A1 fest und
# gehören P2a): Öl nimmt die Schwelle von Gas, Biomasse die von Wind. Ein Profil mit eigenem Schlüssel gewinnt.
FALLBACK_KEY = {"oil": "gas", "biomass": "wind"}

FUEL_DE = {"coal": "Kohle", "gas": "Gas", "oil": "Öl", "hydro": "Wasserkraft", "pumped_storage": "Pumpspeicher",
           "wind": "Wind", "solar": "Solar", "battery": "Batterie", "geothermal": "Geothermie", "bio": "Biomasse",
           "other": "Sonstige"}

# MaStR-Kategorien, aus denen sich die heutige Bundessumme eines OPSD-Typs ergibt (Statistik, keine Anlagen).
IN_OPERATION_CATS = {"coal": ("coal_hard", "coal_lignite"), "gas": ("gas",), "oil": ("oil",)}

ONE_ICON = ("Ein Kraftwerk, das mehrere Brennstoffe über deren Schwelle bringt, erscheint einmal, "
            "als sein größter Brennstoff.")
CONVENTIONAL_CAVEAT = ("Der Datenstand ist 2020: Blöcke, die seither stillgelegt wurden, erscheinen noch auf der "
                       "Karte, neu gebaute fehlen.")


def _de(n: float, digits: int = 0) -> str:
    """Deutsche Zahl: Tausenderpunkt, Dezimalkomma (nur Ausgabe; eingelesen wird hier nichts)."""
    s = f"{n:,.{digits}f}"
    return s.replace(",", "\0").replace(".", ",").replace("\0", ".")


def _n(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _years(spans: list) -> str:
    spans = [s for s in spans if s]
    if not spans:
        return ""
    y0, y1 = min(s[0] for s in spans), max(s[1] for s in spans)
    return f"Inbetriebnahme {y0}" if y0 == y1 else f"Inbetriebnahme {y0}–{y1}"


# ------------------------------------------------------------------ Namen

# Deutsche Füllwörter (überall im Namen entfernt, solange etwas übrig bleibt) und Rechtsformen (am Ende).
FILLER = {"windpark", "solarpark", "windfarm", "solarkraftwerk", "photovoltaikkraftwerk", "photovoltaikanlage",
          "pv-anlage", "pva", "owp", "bürgerwindpark", "freiflächenanlage"}
LEGAL = {"gmbh", "mbh", "ag", "kg", "ohg", "ug", "(haftungsbeschränkt)", "se", "eg", "gbr", "co", "co.", "co.kg",
         "&co.kg", "gmbh&co.kg", "e.v.", "ev", "&", "und"}
# Maschinen-, Block- und Strangkennungen am Namensende ("KW Wehr MS A9", "Waldeck 2 F1", "PSW Goldisthal PSS A").
_UNIT_A = re.compile(r"(?:\s+(?:MS|PSS|PSW|Maschine|Block|Bl\.))+(?:\s+[A-Z]{0,2}\d{0,2})?$")
_UNIT_B = re.compile(r"\s+(?:MS|M|F|GT|DT)\d{1,2}$")
GENERIC = {"wind", "solar", "pv", "energie", "energy", "batterie", "batteriespeicher", "speicher", "bess", "park",
           "kraftwerk", "kw", "anlage", "block", "ba", "nord", "süd", "ost", "west", "mitte", "hkw", "heizkraftwerk",
           "gud", "gt", "dt", "teil", "windenergie", "solarenergie", "geothermie", "wasserkraft"}


def _strip_unit(name: str) -> str:
    out = _UNIT_A.sub("", name)
    if out == name and _UNIT_B.search(name):
        out = re.sub(r"\s+[A-Z]$", "", _UNIT_B.sub("", name))  # 'Walchenseekraftwerk D F1'
    return out if out.strip() else name


_CO_KG = re.compile(r"(?:\s*\b(?:GmbH|mbH|UG)\b)?\s*&\s*Co\b\.?(?:\s*\b(?:KG|OHG)\b)?", re.I)  # 'GmbH & Co. KG', '&Co.'
_FORM = re.compile(r"\s+\b(?:GmbH|mbH|KG|OHG)\b\.?", re.I)  # eine Rechtsform mitten im Namen
_PROJECT_NO = re.compile(r"^[A-Z]\d{2}-\d{2,4}$")  # 'P22-617'


def _tidy(name: str) -> str:
    """Anzeigename: Leerzeichen und ＆ vereinheitlicht, Rechtsformen, Füllwörter ('Windpark', 'Solarpark'),
    Maschinenkennungen und alles hinter einem ' - ' (Bauabschnitt, Trafo, kWp) entfernt:
    'Windpark Nordsee Ost GmbH & Co. KG' → 'Nordsee Ost'. Bleibt nichts übrig, gilt der Rohname."""
    raw = " ".join(str(name).replace("＆", "&").split())
    head = raw.split(" - ")[0].strip() if len(raw.split(" - ")[0].strip()) >= 3 else raw
    head = _FORM.sub("", _CO_KG.sub("", head))
    tokens = head.split() or raw.split()
    legal = {t.rstrip(".") for t in LEGAL}
    while len(tokens) > 1 and tokens[-1].strip(",.").lower().rstrip(".") in legal:
        tokens.pop()
    tokens[-1] = tokens[-1].rstrip(",")
    kept = [t for t in tokens if t.strip(",.").lower() not in FILLER and not _PROJECT_NO.match(t)]
    return _strip_unit(" ".join(kept or tokens))


def _cluster_name(group: list[tuple[str, float]]) -> str | None:
    """Gemeinsamer Projektname für (Anlagenname, MW): das Zwei-Wort-Präfix mit dem meisten MW, wenn mindestens zwei
    Anlagen und 40 % der Leistung es tragen ('Alta Wind V', 'Alta Wind X' → 'Alta Wind')."""
    by_prefix = defaultdict(lambda: [0, 0.0])
    for name, mw in group:
        words = name.split()[:2]
        if len(words) == 2 and any(w.lower().strip(",") not in GENERIC for w in words):
            key = " ".join(words).rstrip(",")
            by_prefix[key][0] += 1
            by_prefix[key][1] += mw
    if not by_prefix:
        return None
    prefix, (n, mw) = max(by_prefix.items(), key=lambda kv: kv[1][1])
    total = sum(mw for _, mw in group)
    return prefix if n >= 2 and mw >= 0.4 * total else None


def group_name(members: list[tuple]) -> str:
    """Name eines Standorts aus (Anlage, Brennstoffdaten, x, y)-Tupeln, größte Anlage zuerst. Ein Name, der nur aus
    einem Allerweltswort besteht ('Süd', 'GuD'), bekommt den Betreiber dazu, soweit bekannt (OPSD)."""
    names = [(_tidy(p["name"]), f["mw"]) for p, f, _, _ in members]
    lead = names[0][0]
    if lead.lower() in GENERIC and members[0][0].get("operator"):
        lead = f"{lead}, {_tidy(members[0][0]['operator'])}"
    if len({n for n, _ in names}) == 1:
        return lead
    return _cluster_name(names) or f"{lead} (+{len(members) - 1})"


# ------------------------------------------------------------------ Platzierung


class Placer:
    """lon/lat → (x, y, deutsche Landzelle). Punkte knapp vor der Küste oder im Ausland rasten auf eine nahe Landzelle ein.

    x/y ist die wahre Position; build() gleicht sie am Ende mit der Zelle ab (siehe _settle).
    """

    def __init__(self, world):
        self.proj = MapProjection(**world["projection"])
        self.grid = HexGrid(**world["grid"])
        self.owner = world["owner"]

    def land_cell(self, x, y, rings: int = 1) -> int:
        """Die deutsche Landzelle bei x/y, sonst die nächste im ersten Ring (bis `rings`), der eine enthält; -1 sonst."""
        cell = self.grid.cell_at(x, y)
        if cell < 0:
            return -1
        if self.owner[cell] >= 0:
            return cell
        seen, frontier = {cell}, [cell]
        for _ in range(rings):
            ring = []
            for c in frontier:
                for n in self.grid.neighbours(c):
                    if n not in seen:
                        seen.add(n)
                        ring.append(n)
            land = [n for n in ring if self.owner[n] >= 0]
            if land:
                return min(land, key=lambda n: _dist2(self.grid.center(*self.grid.col_row(n)), (x, y)))
            frontier = ring
        return -1

    def __call__(self, lon, lat, rings: int = 1):
        x, y = self.proj(lon, lat)
        return x, y, self.land_cell(x, y, rings)


def _dist2(a, b) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def _wmean(members) -> tuple[float, float]:
    """Nach Leistung gewichteter Mittelpunkt von (Anlage, Brennstoffdaten, x, y)-Tupeln."""
    total = sum(m[1]["mw"] for m in members) or 1
    return sum(m[2] * m[1]["mw"] for m in members) / total, sum(m[3] * m[1]["mw"] for m in members) / total


# ------------------------------------------------------------------ Quellen


def load_sources() -> dict[str, dict]:
    """Die beiden Kraftwerks-Interims (`mastr`, `opsd`) als {Name: Daten}."""
    return {name: load_interim(name) for name in SOURCES}


def stand_label(name: str, sources: dict[str, dict]) -> str:
    return f"{SOURCE_NAME[name]}, Stand {sources[name]['stand']}"


def load_plants(sources: dict[str, dict] | None = None) -> tuple[list[dict], str]:
    """(Anlagen, vintage-Text). Jede Anlage trägt `source`; nur Anlagen mit einem Brennstoff, den ihre Quelle liefern
    darf (MaStR: Wind, Solar, Wasser, Biomasse, Geothermie, Speicher; OPSD: Kohle, Gas, Öl), kommen mit."""
    sources = sources or load_sources()
    plants = []
    for name in SOURCES:
        for p in sources[name]["plants"]:
            if any((name, fuel) in FUEL_TYPE for fuel in p["fuels"]):
                plants.append({**p, "source": name})
    vintage = (f"{stand_label('mastr', sources)}; OPSD, Stand {sources['opsd']['stand']} "
               "(Kohle, Gas, Öl; seither stillgelegte Blöcke können noch erscheinen, neuere fehlen)")
    return plants, vintage


def thresholds(prof=None) -> dict[str, int]:
    """Schwelle in MW je Typ aus dem Profil (Einzelstandorte: plant_min_mw, Ballungen: cluster_min_mw)."""
    prof = prof or profile.get()
    out = {}
    for t in TYPES:
        pool = prof.plant_min_mw if t["mode"] == "site" else prof.cluster_min_mw
        out[t["id"]] = pool[t["key"]] if t["key"] in pool else pool[FALLBACK_KEY[t["key"]]]
    return out


# ------------------------------------------------------------------ Standorte


def _detail(tid: str, members: list[tuple]) -> str:
    fuel = BY_ID[tid]["fuel"]
    source = BY_ID[tid]["source"]
    plants = [m[0] for m in members]
    parts = []
    if len(plants) > 1:
        parts.append(f"{len(plants)} Anlagen")
    units = sum(m[1].get("units") or 0 for m in members)
    if units:
        parts.append(_n(units, "Block", "Blöcke") if source == "opsd" else _n(units, "Einheit", "Einheiten"))
    if years := _years([m[1].get("years") for m in members]):
        parts.append(years)
    operators = list(dict.fromkeys(p["operator"] for p in plants if p.get("operator")))
    if operators:
        parts.append(", ".join(operators[:2]) + (f" und {len(operators) - 2} weitere" if len(operators) > 2 else ""))
    text = ", ".join(parts)
    if BY_ID[tid]["mode"] == "site":  # die anderen Brennstoffe derselben Anlagen
        others = defaultdict(float)
        for p in plants:
            for k, v in p["fuels"].items():
                if k != fuel:
                    others[k] += v["mw"]
        also = [f"{FUEL_DE.get(k, k)} {_de(v)} MW" for k, v in sorted(others.items(), key=lambda kv: -kv[1]) if v >= 1]
        if also:
            text += f"; auch {', '.join(also)}"
    if any(p.get("offshore") for p in plants):
        text += "; auf See, auf dem nächsten Küstenhex gezeigt"
    return text


def power_plants(place: Placer, plants: list[dict], limits: dict[str, int], offshore_rings: int) -> tuple[list[dict], Counter]:
    """Die Standorte (unsortiert, ohne state/cbsa) und eine Zählung der verworfenen Anlagen
    (`offshore`, `land`: kein deutsches Landfeld in Reichweite)."""
    groups = defaultdict(list)  # (Typ, Zelle) → [(Anlage, Brennstoffdaten, x, y)]
    dropped = Counter()
    for p in plants:
        mappable = [(FUEL_TYPE[(p["source"], k)], f) for k, f in p["fuels"].items() if (p["source"], k) in FUEL_TYPE]
        if not mappable:
            continue
        offshore = bool(p.get("offshore"))
        x, y, cell = place(p["lon"], p["lat"], rings=offshore_rings if offshore else 1)
        if cell < 0:
            dropped["offshore" if offshore else "land"] += 1
            continue
        for tid, f in mappable:
            groups[(tid, cell)].append((p, f, x, y))

    def total(members):
        return sum(m[1]["mw"] for m in members)

    # Einzelstandorte: jedes Kraftwerk gehört nur seinem größten Brennstoff über der Schwelle (ONE_ICON).
    qualified = [k for k, g in groups.items() if BY_ID[k[0]]["mode"] == "site" and total(g) >= limits[k[0]]]
    best: dict[int, tuple] = {}
    for k in sorted(qualified):
        for p, f, _, _ in groups[k]:
            rank = (f["mw"], -RANK[k[0]])
            if id(p) not in best or rank > best[id(p)][0]:
                best[id(p)] = (rank, k)
    chosen = {k: [m for m in groups[k] if best[id(m[0])][1] == k] for k in qualified}
    chosen = {k: g for k, g in chosen.items() if total(g) >= limits[k[0]]}
    for k, g in groups.items():
        if BY_ID[k[0]]["mode"] == "cluster" and total(g) >= limits[k[0]]:
            chosen[k] = g

    items = []
    for (tid, cell), members in sorted(chosen.items()):
        members = sorted(members, key=lambda m: -m[1]["mw"])
        x, y = _wmean(members)
        items.append({"type": tid, "name": group_name(members), "x": x, "y": y, "cell": cell,
                      "value": round(total(members)), "detail": _detail(tid, members),
                      "source": BY_ID[tid]["source"]})
    return items, dropped


def _settle(items: list[dict], grid: HexGrid) -> int:
    """x/y runden und jeden Punkt, dessen gerundete Position nicht in seiner Zelle liegt (Offshore-Standorte,
    eingerastete Anlagen, Mittelpunkt einer Ballung), auf die Zellmitte setzen, damit x/y und Zelle immer
    zusammenpassen. Gibt zurück, wie viele verschoben wurden."""
    moved = 0
    for it in items:
        x, y = round(it["x"], 1), round(it["y"], 1)
        if grid.cell_at(x, y) != it["cell"]:
            x, y = (round(v, 1) for v in grid.center(*grid.col_row(it["cell"])))
            moved += 1
        it["x"], it["y"] = x, y
    return moved


def locate(items: list[dict], world: dict, cities: list[dict]) -> None:
    """`state` (Kürzel des Landes, dem das Hexfeld gehört) und `cbsa` (Id der Stadt aus cities.json, zu der der Kreis in
    der Hexfeldmitte gehört, sonst None) je Eintrag setzen."""
    abbr, owner, county, geoids = world["state_abbr"], world["owner"], world["county"], world["counties"]
    city_of = city_of_county(cities)
    for it in items:
        c = it["cell"]
        it["state"] = abbr[owner[c]] if owner[c] >= 0 else None
        it["cbsa"] = city_of.get(geoids[county[c]]) if county[c] >= 0 else None


SUMMARY_NOTE = ("Summen der gezeigten Standorte: je Typ gilt seine Schwelle (siehe Beschreibung), das ist nicht der "
                "Bestand Deutschlands oder eines Landes. Die Bundessumme aller Einheiten in Betrieb steht je Typ unter "
                "in_operation.")


def summarize(items: list[dict], types: list[dict]) -> dict:
    """Bundes- und Landessummen {Typ: {count, value, unit}} über die gezeigten Standorte."""
    def blank(t):
        return {"count": 0, "value": 0, "unit": t["unit"]}

    by_id = {t["id"]: t for t in types}
    national = {t["id"]: blank(t) for t in types}
    states: dict[str, dict] = {}
    for it in items:
        t = by_id[it["type"]]
        rows = [national[t["id"]]]
        if it["state"]:
            rows.append(states.setdefault(it["state"], {}).setdefault(t["id"], blank(t)))
        for row in rows:
            row["count"] += 1
            if it["value"] is not None:
                row["value"] += it["value"]
    for row in [*national.values(), *(r for st in states.values() for r in st.values())]:
        row["value"] = round(row["value"])
    return {"note": SUMMARY_NOTE, "national": national, "states": dict(sorted(states.items()))}


# ------------------------------------------------------------------ Typen mit Beschreibung und Abdeckung


def _stat(stats: dict, *path):
    for k in path:
        stats = (stats or {}).get(k)
    return stats


def coverage(t: dict, sources: dict[str, dict], plants: list[dict]) -> tuple[dict | None, dict | None]:
    """(in_operation, mapped) eines Typs. `in_operation`: Bundessumme aller Einheiten in Betrieb laut MaStR (auch ohne
    Koordinate, auch Kleinanlagen), `mapped`: Leistung der Anlagen, die die Quelle des Typs für die Karte liefert."""
    mastr_stats = sources["mastr"].get("stats") or {}
    cats = IN_OPERATION_CATS.get(t["fuel"], (t["fuel"],)) if t["source"] == "opsd" else (t["fuel"],)
    rows = [_stat(mastr_stats, "in_operation", c) for c in cats]
    in_op = None
    if all(rows):
        in_op = {"mw": round(sum(r["mw"] for r in rows), 1), "units": sum(r["units"] for r in rows),
                 "source": "mastr", "vintage": stand_label("mastr", sources)}
    if t["source"] == "mastr":
        row = _stat(mastr_stats, "mapped", t["fuel"])
        mapped = row and {"mw": round(row["mw"], 1), "plants": row["plants"]}
    else:
        mine = [p for p in plants if p["source"] == "opsd" and t["fuel"] in p["fuels"]]
        mapped = {"mw": round(sum(p["fuels"][t["fuel"]]["mw"] for p in mine), 1), "plants": len(mine)} if mine else None
    if mapped:
        mapped |= {"source": t["source"], "vintage": stand_label(t["source"], sources)}
    return in_op, mapped or None


def describe(t: dict, limit: int, prof, in_op: dict | None, mapped: dict | None, sources: dict[str, dict]) -> str:
    """Typbeschreibung (Deutsch): Schwelle, Datenstand, Abdeckung, Vorbehalte."""
    tid, stand = t["id"], stand_label(t["source"], sources)
    radius = f"{prof.radius_km:g}"
    if t["mode"] == "site":
        rule = (f"Standorte ab {limit} MW; alle Anlagen dieses Brennstoffs in einem Hexfeld ({radius} km Radius) "
                f"zählen zusammen. Wert: Leistung des Standorts. {ONE_ICON}")
    else:
        rule = (f"Gezeigt, wo ein Hexfeld zusammen mindestens {limit} MW erreicht; die Leistung aller Anlagen im Hexfeld "
                "wird summiert, bei Hybridanlagen auch dort, wo diese Technik nicht der Hauptbrennstoff ist.")
    what = {
        "hydro": "Wasserkraftwerke",
        "coal_plant": "Kohlekraftwerke (Stein- und Braunkohle)",
        "gas_plant": "Gaskraftwerke",
        "oil_plant": "Ölkraftwerke",
        "pumped_storage": "Pumpspeicherkraftwerke (Speicher aus zwei Becken)",
        "geothermal": "Geothermie",
        "wind": "Windkraft an Land und auf See",
        "solar": "Photovoltaik (Freiflächen und große Dachanlagen)",
        "battery": "Batteriespeicher",
        "biomass": "Biomasse und Biogas",
    }[tid]
    text = f"{what}. {rule} Quelle: {stand}."
    if tid == "wind":
        text += (f" Windparks auf See liegen bis zu {prof.offshore_reach_km:g} km vor der Küste und werden dem nächsten "
                 f"Küstenhex zugeordnet (bis zu {prof.offshore_rings} Hexfelder weit).")
    if t["source"] == "mastr":
        text += (" Datenbasis sind Anlagen mit veröffentlichter Koordinate ab 1 MW je Lokation"
                 + (f": {_de(mapped['mw'])} MW von {_de(in_op['mw'])} MW der Einheiten in Betrieb im Bundesgebiet; "
                    "der Rest, vor allem Kleinanlagen ohne Koordinate, fehlt auf der Karte." if mapped and in_op
                    else "; Kleinanlagen ohne Koordinate fehlen auf der Karte."))
    else:
        if mapped:
            text += f" Kartiert: {_de(mapped['mw'])} MW (OPSD, Stand {sources['opsd']['stand']})."
        if in_op and tid == "coal_plant":
            parts = {c: _stat(sources["mastr"].get("stats"), "in_operation", c) for c in IN_OPERATION_CATS["coal"]}
            text += (f" Laut MaStR sind heute {_de(in_op['mw'])} MW Kohle in Betrieb (Steinkohle "
                     f"{_de(parts['coal_hard']['mw'])}, Braunkohle {_de(parts['coal_lignite']['mw'])}).")
        elif in_op:
            text += (f" Laut MaStR sind heute {_de(in_op['mw'])} MW in Betrieb (alle {_de(in_op['units'])} Einheiten, "
                     "auch Kleinanlagen ohne Koordinate).")
        text += f" {CONVENTIONAL_CAVEAT}"
    return text


def build_types(prof, limits: dict[str, int], sources: dict[str, dict], plants: list[dict]) -> list[dict]:
    """Die Typen für resources.json: immer alle, auch mit 0 Standorten; je Typ `source`, `vintage`, `description`,
    `in_operation` (Bundessumme in Betrieb, wo das MaStR sie führt) und `mapped` (Leistung der Quelldaten der Karte)."""
    out = []
    for t in TYPES:
        in_op, mapped = coverage(t, sources, plants)
        doc = {k: v for k, v in t.items() if k not in INTERNAL}
        doc["description"] = describe(t, limits[t["id"]], prof, in_op, mapped, sources)
        doc["vintage"] = stand_label(t["source"], sources)
        doc["in_operation"] = in_op
        doc["mapped"] = mapped
        out.append(doc)
    return out


COVERAGE_NOTE = ("Die Karte zeigt nur Anlagen mit veröffentlichter Koordinate ab 1 MW je Lokation (MaStR) und die "
                 "Kraftwerke aus OPSD; die Summen der Symbole (summary) und die kartierte Leistung (mapped) sind nicht "
                 "der installierte Bestand Deutschlands. Die Bundessumme aller Einheiten in Betrieb steht je Typ unter "
                 "in_operation. Kohle, Gas und Öl sind Stand 2020: seither stillgelegte Blöcke erscheinen noch, "
                 "neuere fehlen.")


def build() -> None:
    prof = profile.get()
    world = load_interim("_world")
    sources = load_sources()
    plants, vintage = load_plants(sources)
    place = Placer(world)
    limits = thresholds(prof)
    items, dropped = power_plants(place, plants, limits, prof.offshore_rings)
    items.sort(key=lambda it: (RANK[it["type"]], -(it["value"] or 0), it["name"], it["cell"]))
    moved = _settle(items, place.grid)

    cities = json.loads((WEB_DATA / "cities.json").read_text())
    locate(items, world, cities)
    types = build_types(prof, limits, sources, plants)
    write_web("resources.json", {"vintage": vintage, "coverage_note": COVERAGE_NOTE, "types": types, "items": items,
                                 "summary": summarize(items, types)})
    counts = Counter(it["type"] for it in items)
    print("    " + ", ".join(f"{t['id']} {counts[t['id']]}" for t in TYPES))
    print(f"    {len(items)} Standorte aus {len(plants)} Anlagen; {moved} saßen nicht auf ihrem Landhex und wurden "
          "auf dessen Mitte gesetzt")
    print(f"    verworfen (kein deutsches Landfeld in Reichweite): {dropped['offshore']} Offshore-Anlagen "
          f"(Reichweite {prof.offshore_rings} Hexfelder), {dropped['land']} Anlagen an Land")


# ------------------------------------------------------------------ Prüfung (pipeline check, Teil 3)

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def check(web_dir: Path) -> list[tuple[str, str]]:
    """Datenstand im vintage (Entwurf §6.14), Quelle und Datenstand je Typ, Typen ohne Standort, Abdeckung."""
    path = Path(web_dir) / "resources.json"
    if not path.exists():
        return [("NOTE", "resources.json fehlt")]
    doc = json.loads(path.read_text())
    out: list[tuple[str, str]] = []
    vintage = doc.get("vintage")
    if vintage is None:  # Datei ohne vintage: nicht von diesem Builder (z. B. alte Fassung), nur anmerken
        out.append(("NOTE", "resources.json hat kein vintage"))
    elif not isinstance(vintage, str) or not (_DATE.search(vintage) or "Stand" in vintage):
        out.append(("FAIL", f"resources.json: vintage muss den Datenstand nennen (Datum oder „Stand“), ist {vintage!r}"))
    else:
        out.append(("PASS", f"Datenstand im vintage: {vintage}"))
    types = [t for t in doc.get("types") or [] if isinstance(t, dict)]
    items = [it for it in doc.get("items") or [] if isinstance(it, dict)]
    count = Counter(it.get("type") for it in items)
    for t in types:
        if "vintage" in t and (not isinstance(t["vintage"], str) or not _DATE.search(t["vintage"])):
            out.append(("FAIL", f"resources.json Typ {t.get('id')}: vintage muss ein Datum nennen, ist {t['vintage']!r}"))
        if count[t.get("id")] == 0:
            out.append(("NOTE", f"{t.get('id')}: 0 Standorte"))
        cov, op = t.get("mapped"), t.get("in_operation")
        if cov and op and op.get("mw"):
            out.append(("NOTE", f"{t.get('id')}: kartiert {_de(cov['mw'])} von {_de(op['mw'])} MW in Betrieb "
                                f"({cov['mw'] / op['mw']:.0%}); {count[t.get('id')]} Standorte"))
    source_of = {t.get("id"): t.get("source") for t in types}
    bad = [str(it.get("name")) for it in items if it.get("source") is not None and it["source"] != source_of.get(it.get("type"))]
    if bad:
        out.append(("FAIL", f"{len(bad)} Einträge mit anderer source als ihr Typ: {', '.join(bad[:5])}"))
    return out
