"""Kraftwerke auf der Hex-Karte: große Kraftwerke und die Ballungen von Wind, Solar, Batterie, Biomasse, Geothermie.

Wie strategische Ressourcen auf einem Civ-Feld, aber nur bedeutende Standorte: jeder Typ hat eine Schwelle aus dem
Profil (`plant_min_mw`, `cluster_min_mw`), die in seiner Beschreibung steht.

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
from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web
from .cities import city_of_county

REQUIRES = ["_world", "gisco_nuts", "mastr", "opsd", "cities.json"]
PRODUCES = ["resources.json"]

SOURCES = ("mastr", "opsd")
SOURCE_NAME = {"mastr": "MaStR", "opsd": "OPSD"}


def _t(id, name, emoji, color, source, fuel, mode, key, icon=None, offshore=False):
    """Typ-Definition. `fuel` ist der Brennstoff in der Quelle, `mode` "site" (Einzelstandort mit `plant_min_mw`)
    oder "cluster" (Ballung je Hexfeld mit `cluster_min_mw`), `key` der Schlüssel im Profil, `offshore` ein Typ, der
    auf seinem Wasser-Hexfeld steht. Diese Felder sind intern und stehen nicht in resources.json."""
    return {"id": id, "name": name, "category": "energy", "emoji": emoji, "icon": icon or f"r-{id}", "color": color,
            "unit": "MW", "source": source, "fuel": fuel, "mode": mode, "key": key, "offshore": offshore}


TYPES = [
    _t("hydro", "Wasserkraftwerk", "💧", "#3fa7d6", "mastr", "hydro", "site", "hydro"),
    _t("coal_plant", "Kohlekraftwerk", "🏭", "#5a5a5a", "opsd", "coal", "site", "coal"),
    _t("gas_plant", "Gaskraftwerk", "⚡", "#f08a24", "opsd", "gas", "site", "gas"),
    _t("oil_plant", "Ölkraftwerk", "🛢️", "#3a2f2a", "opsd", "oil", "site", "oil", icon="r-oil"),
    _t("pumped_storage", "Pumpspeicherkraftwerk", "🔄", "#2f7fb8", "mastr", "pumped_storage", "site", "pumped_storage"),
    _t("geothermal", "Geothermie", "♨️", "#d9534f", "mastr", "geothermal", "cluster", "geothermal"),
    _t("wind", "Windkraft", "🌬️", "#9fd8cb", "mastr", "wind", "cluster", "wind"),
    _t("wind_offshore", "Windkraft auf See", "🌊", "#4f9fd0", "mastr", "wind", "cluster", "wind_offshore",
       offshore=True),
    _t("solar", "Solarenergie", "☀️", "#ffc93c", "mastr", "solar", "cluster", "solar"),
    _t("battery", "Batteriespeicher", "🔋", "#7bc96f", "mastr", "battery", "cluster", "battery"),
    _t("biomass", "Biomasse", "🌱", "#8bb35a", "mastr", "bio", "cluster", "biomass"),
]
RANK = {t["id"]: i for i, t in enumerate(TYPES)}
BY_ID = {t["id"]: t for t in TYPES}
INTERNAL = ("fuel", "mode", "key", "offshore")
# (Quelle, Brennstoff) → Typ; Anlagen mit dem Kennzeichen `offshore` gehen statt in "wind" nach "wind_offshore".
FUEL_TYPE = {(t["source"], t["fuel"]): t["id"] for t in TYPES if not t["offshore"]}
OFFSHORE_IDS = {t["id"] for t in TYPES if t["offshore"]}
OFFSHORE_TYPE = {(t["source"], t["fuel"]): t["id"] for t in TYPES if t["offshore"]}


def type_of(p: dict, fuel: str) -> str | None:
    """Typ-Id des Brennstoffs `fuel` der Anlage `p` oder None, wenn die Karte ihn nicht zeigt (auch nicht in dieser
    Quelle: MaStR liefert keine Kohle, OPSD keinen Wind). Eine Anlage auf See zeigt nur ihren Wind."""
    key = (p["source"], fuel)
    if p.get("offshore"):
        return OFFSHORE_TYPE.get(key)
    return FUEL_TYPE.get(key)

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
    """Name eines Standorts aus (Anlage, Brennstoffdaten, x, y)-Tupeln: der Name der größten Anlage (gleichnamige
    Maschinen zusammengezählt), bei mehreren verschiedenen Namen mit gemeinsamem Projektnamen dieser, sonst
    'Name u. a.'. Ein Name, der nur aus einem Allerweltswort besteht ('Süd', 'GuD'), bekommt den Betreiber dazu,
    soweit bekannt (OPSD)."""
    named = _members_by_name(members)
    lead = named[0][0]
    if lead.lower() in GENERIC:
        op = next((p["operator"] for p, _, _, _ in members if p.get("operator") and _tidy(p["name"]) == lead), None)
        if op:
            lead = f"{lead}, {_tidy(op)}"
    if len(named) == 1:
        return lead
    return _cluster_name(named) or f"{lead} u. a."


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

    def water_cell(self, x, y) -> int:
        """Die Wasserzelle (owner == -1) bei x/y; -1, wenn x/y außerhalb des Gitters oder nicht auf Wasser liegt."""
        cell = self.grid.cell_at(x, y)
        return cell if cell >= 0 and self.owner[cell] == -1 else -1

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
            p = {**p, "source": name}
            if any(type_of(p, fuel) for fuel in p["fuels"]):
                plants.append(p)
    vintage = (f"{stand_label('mastr', sources)}; OPSD, Stand {sources['opsd']['stand']} "
               "(Kohle, Gas, Öl; seither stillgelegte Blöcke können noch erscheinen, neuere fehlen)")
    return plants, vintage


def plant_states(plants: list[dict], place: "Placer", world: dict, gisco: dict) -> None:
    """Setzt `state` (NUTS-1-Code) je Anlage: das Land, in dessen GISCO-Umriss ihre Koordinate liegt; außerhalb aller
    Umrisse (Küste, Grenze, Generalisierung) das Land ihrer Landzelle (dieselbe Regel wie für die Symbole, 1 Ring); sonst
    None. Ein Park auf See (`offshore`) gehört zu keinem Land. Grundlage von `mapped.by_state` (Korrekturrunde 1, P10d)."""
    by_fips = {s["fips"]: s for s in gisco["states"]}
    fips = world["states"]
    idx = ShapeIndex([Shape([[place.proj(lon, lat) for lon, lat in r] for r in by_fips[f]["rings"]]) for f in fips])
    for p in plants:
        if p.get("offshore"):
            p["state"] = None
            continue
        x, y = place.proj(p["lon"], p["lat"])
        k = idx.locate(x, y)
        if k < 0:
            cell = place.land_cell(x, y, 1)
            k = place.owner[cell] if cell >= 0 else -1
        p["state"] = fips[k] if k >= 0 else None


def thresholds(prof=None) -> dict[str, int]:
    """Schwelle in MW je Typ aus dem Profil (Einzelstandorte: plant_min_mw, Ballungen: cluster_min_mw)."""
    prof = prof or profile.get()
    out = {}
    for t in TYPES:
        name, pool = ("plant_min_mw", prof.plant_min_mw) if t["mode"] == "site" else \
            ("cluster_min_base_mw", prof.cluster_min_mw)
        if t["key"] not in pool:
            raise ValueError(f"Profil {prof.id}: {name} hat keinen Schlüssel {t['key']!r} (Typ {t['id']})")
        out[t["id"]] = pool[t["key"]]
    return out


# ------------------------------------------------------------------ Standorte

LIST_MAX = 5  # so viele Anlagen eines gebündelten Standorts nennt das detail beim Namen


def _members_by_name(members: list[tuple]) -> list[tuple[str, float]]:
    """(Anzeigename, MW) der Anlagen eines Standorts, gleiche Namen (Maschinen eines Kraftwerks) zusammengefasst,
    größte zuerst."""
    by_name: dict[str, float] = defaultdict(float)
    for p, f, _, _ in members:
        by_name[_tidy(p["name"])] += f["mw"]
    return sorted(by_name.items(), key=lambda kv: (-kv[1], kv[0]))


def _detail(tid: str, members: list[tuple]) -> str:
    fuel = BY_ID[tid]["fuel"]
    source = BY_ID[tid]["source"]
    plants = [m[0] for m in members]
    parts = []
    named = _members_by_name(members)
    if len(named) > 1:
        top = ", ".join(f"{n} {_de(mw)} MW" for n, mw in named[:LIST_MAX])
        rest = named[LIST_MAX:]
        more = f" und {len(rest)} weitere ({_de(sum(mw for _, mw in rest))} MW)" if rest else ""
        parts.append(f"{_n(len(plants), 'Anlage', 'Anlagen')}: {top}{more}")
    units = sum(m[1].get("units") or 0 for m in members)
    if units:
        parts.append(_n(units, "Block", "Blöcke") if source == "opsd" else _n(units, "Einheit", "Einheiten"))
    if years := _years([m[1].get("years") for m in members]):
        parts.append(years)
    operators = list(dict.fromkeys(p["operator"] for p in plants if p.get("operator")))
    if operators:
        parts.append(", ".join(operators[:2]) + (f" und {len(operators) - 2} weitere" if len(operators) > 2 else ""))
    text = "; ".join(parts) if len(named) > 1 else ", ".join(parts)
    if BY_ID[tid]["mode"] == "site":  # die anderen Brennstoffe derselben Anlagen
        others = defaultdict(float)
        for p in plants:
            for k, v in p["fuels"].items():
                if k != fuel:
                    others[k] += v["mw"]
        also = [f"{FUEL_DE.get(k, k)} {_de(v)} MW" for k, v in sorted(others.items(), key=lambda kv: -kv[1]) if v >= 1]
        if also:
            text += f"; auch {', '.join(also)}"
    if BY_ID[tid]["offshore"]:
        text += "; auf See (Wasserhex)" if text else "auf See (Wasserhex)"
    return text


def power_plants(place: Placer, plants: list[dict], limits: dict[str, int]) -> tuple[list[dict], Counter]:
    """Die Standorte (unsortiert, ohne state/cbsa) und eine Zählung der verworfenen Anlagen
    (`offshore`: Park nicht auf einer Wasserzelle der Karte, `land`: kein deutsches Landfeld bei der Anlage).
    Ein Park auf See steht auf seiner Wasserzelle (nie an Land verschoben); alle anderen Typen auf Land."""
    groups = defaultdict(list)  # (Typ, Zelle) → [(Anlage, Brennstoffdaten, x, y)]
    dropped = Counter()
    for p in plants:
        mappable = [(tid, f) for k, f in p["fuels"].items() if (tid := type_of(p, k))]
        if not mappable:
            continue
        offshore = bool(p.get("offshore"))
        if offshore:
            x, y = place.proj(p["lon"], p["lat"])
            cell = place.water_cell(x, y)
        else:
            x, y, cell = place(p["lon"], p["lat"], rings=1)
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

# Drei Stufen je Typ, immer getrennt benannt (shown ≤ mapped ≤ in_operation, außer bei OPSD-Typen, deren `mapped` von 2020 ist):
STAGE_LABEL = {
    "in_operation": "in Betrieb, bundesweit (alle Einheiten laut MaStR, auch ohne Koordinate und unter 1 MW)",
    "mapped": "mit Koordinate in den Quelldaten der Karte (MaStR: ab 1 MW je Lokation; OPSD: Kraftwerke mit Block-Koordinate)",
    "shown": "als Symbol auf der Karte gezeigt (Standorte über der Schwelle des Typs)",
}


def stat_key(t: dict) -> str:
    """Schlüssel der Bundessumme in mastr.stats.in_operation: Wind getrennt in wind_onshore und wind_offshore."""
    return ("wind_offshore" if t["offshore"] else "wind_onshore") if t["fuel"] == "wind" else t["fuel"]



def _stat(stats: dict, *path):
    for k in path:
        stats = (stats or {}).get(k)
    return stats


def mapped_totals(plants: list[dict]) -> dict[str, dict]:
    """{Typ: {mw, plants, by_state: {NUTS 1: {plants, mw}}, no_state: {plants, mw}}} über die Quellanlagen mit
    Koordinate (jede Anlage zählt mit der Leistung jedes ihrer Brennstoffe, wie bei der Bündelung), unabhängig davon, ob
    ein Symbol daraus wird. Das Land ist `state` der Anlage (plant_states); ohne Land (auf See, außerhalb) unter no_state."""
    out: dict[str, dict] = {}
    for p in plants:
        for fuel, f in p["fuels"].items():
            if tid := type_of(p, fuel):
                row = out.setdefault(tid, {"mw": 0.0, "plants": 0, "by_state": {}, "no_state": {"plants": 0, "mw": 0.0}})
                row["mw"] += f["mw"]
                row["plants"] += 1
                part = row["by_state"].setdefault(p["state"], {"plants": 0, "mw": 0.0}) if p.get("state") \
                    else row["no_state"]
                part["mw"] += f["mw"]
                part["plants"] += 1
    return out


def shown_totals(items: list[dict]) -> dict[str, dict]:
    """{Typ: {sites, mw}} der Symbole; mw ist die Summe der Symbolwerte (= summary.national)."""
    out: dict[str, dict] = {}
    for it in items:
        row = out.setdefault(it["type"], {"sites": 0, "mw": 0})
        row["sites"] += 1
        row["mw"] += it["value"] or 0
    return out


def coverage(t: dict, sources: dict[str, dict], plants: list[dict], items: list[dict]) -> tuple[dict | None, dict | None, dict]:
    """(in_operation, mapped, shown) eines Typs. `in_operation`: Bundessumme aller Einheiten in Betrieb laut MaStR (auch
    ohne Koordinate und Kleinanlagen; Wind getrennt nach an Land und auf See), `mapped`: Leistung der Quellanlagen mit
    Koordinate, `shown`: Leistung und Zahl der Symbole auf der Karte."""
    mastr_stats = sources["mastr"].get("stats") or {}
    cats = IN_OPERATION_CATS.get(t["fuel"], (t["fuel"],)) if t["source"] == "opsd" else (stat_key(t),)
    rows = [_stat(mastr_stats, "in_operation", c) for c in cats]
    in_op = None
    if all(rows):
        in_op = {"mw": round(sum(r["mw"] for r in rows), 1), "units": sum(r["units"] for r in rows),
                 "source": "mastr", "vintage": stand_label("mastr", sources), "label": STAGE_LABEL["in_operation"]}
    mine = mapped_totals(plants).get(t["id"])
    part = lambda x: {"plants": x["plants"], "mw": round(x["mw"], 1)}  # noqa: E731
    mapped = mine and {"mw": round(mine["mw"], 1), "plants": mine["plants"], "source": t["source"],
                       "vintage": stand_label(t["source"], sources), "label": STAGE_LABEL["mapped"],
                       "by_state": {k: part(v) for k, v in sorted(mine["by_state"].items())},
                       "no_state": part(mine["no_state"]) if mine["no_state"]["plants"] else None}
    row = shown_totals(items).get(t["id"], {"sites": 0, "mw": 0})
    shown = {"sites": row["sites"], "mw": row["mw"], "label": STAGE_LABEL["shown"]}
    return in_op, mapped or None, shown


def describe(t: dict, limit: int, prof, in_op: dict | None, mapped: dict | None, shown: dict,
             sources: dict[str, dict]) -> str:
    """Typbeschreibung (Deutsch): Schwelle, Datenstand, die drei Stufen der Abdeckung, Vorbehalte."""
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
        "wind": "Windkraft an Land",
        "wind_offshore": "Windparks auf See",
        "solar": "Photovoltaik (Freiflächen und große Dachanlagen)",
        "battery": "Batteriespeicher",
        "biomass": "Biomasse und Biogas",
    }[tid]
    text = f"{what}. {rule} Quelle: {stand}."
    if t["offshore"]:
        text += " Ein Park steht auf seinem Wasserhex, nicht an Land."
    shown_txt = (f"Als Symbol gezeigt werden {_de(shown['mw'])} MW in {_n(shown['sites'], 'Standort', 'Standorten')}"
                 if shown["sites"] else "Als Symbol gezeigt wird nichts")
    under = f"der Rest der kartierten Anlagen liegt unter der Schwelle von {limit} MW je Hexfeld."
    if t["source"] == "mastr":
        if in_op and mapped:
            text += (f" Bundesweit sind {_de(in_op['mw'])} MW in Betrieb; davon haben {_de(mapped['mw'])} MW eine "
                     f"veröffentlichte Koordinate (ab 1 MW je Lokation). {shown_txt}, {under}")
        elif mapped:
            text += (f" {_de(mapped['mw'])} MW haben eine veröffentlichte Koordinate (ab 1 MW je Lokation). "
                     f"{shown_txt}, {under}")
        else:
            text += f" {shown_txt}."
        text += " Kleinanlagen ohne Koordinate fehlen auf der Karte."
    else:
        if mapped:
            text += f" In den Quelldaten (OPSD, Stand {sources['opsd']['stand']}): {_de(mapped['mw'])} MW. {shown_txt}, {under}"
        if in_op and tid == "coal_plant":
            parts = {c: _stat(sources["mastr"].get("stats"), "in_operation", c) for c in IN_OPERATION_CATS["coal"]}
            text += (f" Laut MaStR sind heute {_de(in_op['mw'])} MW Kohle in Betrieb (Steinkohle "
                     f"{_de(parts['coal_hard']['mw'])}, Braunkohle {_de(parts['coal_lignite']['mw'])}).")
        elif in_op:
            text += (f" Laut MaStR sind heute {_de(in_op['mw'])} MW in Betrieb (alle {_de(in_op['units'])} Einheiten, "
                     "auch Kleinanlagen ohne Koordinate).")
        text += f" {CONVENTIONAL_CAVEAT}"
    return text


def build_types(prof, limits: dict[str, int], sources: dict[str, dict], plants: list[dict], items: list[dict]) -> list[dict]:
    """Die Typen für resources.json: immer alle, auch mit 0 Standorten; je Typ `source`, `vintage`, `description` und
    die drei Stufen `in_operation`, `mapped`, `shown` (siehe coverage)."""
    out = []
    for t in TYPES:
        in_op, mapped, shown = coverage(t, sources, plants, items)
        doc = {k: v for k, v in t.items() if k not in INTERNAL}
        doc["description"] = describe(t, limits[t["id"]], prof, in_op, mapped, shown, sources)
        doc["vintage"] = stand_label(t["source"], sources)
        doc["in_operation"] = in_op
        doc["mapped"] = mapped
        doc["shown"] = shown
        out.append(doc)
    return out


COVERAGE_NOTE = ("Je Typ drei Stufen, immer getrennt: in_operation (alle Einheiten in Betrieb, bundesweit, laut MaStR), "
                 "mapped (Anlagen mit veröffentlichter Koordinate ab 1 MW je Lokation, bei Kohle, Gas und Öl die OPSD-Kraftwerke) "
                 "und shown (als Symbol gezeigt: Standorte über der Schwelle des Typs). Nur shown steht auf der Karte; keine "
                 "dieser Summen ist ein Gesamtbestand Deutschlands. Kohle, Gas und Öl sind Stand 2020: seither "
                 "stillgelegte Blöcke erscheinen noch, neuere fehlen.")


def build() -> None:
    prof = profile.get()
    world = load_interim("_world")
    sources = load_sources()
    plants, vintage = load_plants(sources)
    place = Placer(world)
    plant_states(plants, place, world, load_interim("gisco_nuts"))
    limits = thresholds(prof)
    items, dropped = power_plants(place, plants, limits)
    items.sort(key=lambda it: (RANK[it["type"]], -(it["value"] or 0), it["name"], it["cell"]))
    moved = _settle(items, place.grid)

    cities = json.loads((WEB_DATA / "cities.json").read_text())
    locate(items, world, cities)
    types = build_types(prof, limits, sources, plants, items)
    write_web("resources.json", {"vintage": vintage, "coverage_note": COVERAGE_NOTE, "types": types, "items": items,
                                 "summary": summarize(items, types)})
    counts = Counter(it["type"] for it in items)
    print("    " + ", ".join(f"{t['id']} {counts[t['id']]}" for t in TYPES))
    print(f"    {len(items)} Standorte aus {len(plants)} Anlagen; {moved} saßen nicht auf ihrem Hex und wurden "
          "auf dessen Mitte gesetzt")
    print(f"    verworfen: {dropped['offshore']} Offshore-Anlagen (nicht auf einer Wasserzelle der Karte), "
          f"{dropped['land']} Anlagen an Land (kein deutsches Landfeld bei der Anlage)")


# ------------------------------------------------------------------ Prüfung (pipeline check, Teil 3)

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def check(web_dir: Path) -> list[tuple[str, str]]:
    """Datenstand im vintage (Entwurf §6.14), Quelle und Datenstand je Typ, Stufen der Abdeckung, Lage der Symbole
    (Offshore auf Wasser, alle anderen Typen auf Land), Typen ohne Standort."""
    web_dir = Path(web_dir)
    path = web_dir / "resources.json"
    if not path.exists():
        return [("NOTE", "resources.json fehlt")]
    doc = json.loads(path.read_text())
    out: list[tuple[str, str]] = []
    vintage = doc.get("vintage")
    if not isinstance(vintage, str) or not (_DATE.search(vintage) or "Stand" in vintage):
        out.append(("FAIL", f"resources.json: vintage muss den Datenstand nennen (Datum oder „Stand“), ist {vintage!r}"))
    else:
        out.append(("PASS", f"Datenstand im vintage: {vintage}"))
    types = [t for t in doc.get("types") or [] if isinstance(t, dict)]
    items = [it for it in doc.get("items") or [] if isinstance(it, dict)]
    count = Counter(it.get("type") for it in items)
    for t in types:
        tid = t.get("id")
        if not t.get("source") or not isinstance(t.get("vintage"), str) or not _DATE.search(t["vintage"]):
            out.append(("FAIL", f"resources.json Typ {tid}: source und vintage (mit Datum) fehlen"))
        if count[tid] == 0:
            out.append(("NOTE", f"{tid}: 0 Standorte"))
        in_op, mapped, shown = t.get("in_operation"), t.get("mapped"), t.get("shown")
        if mapped and shown and shown["mw"] > mapped["mw"] + 0.5 * max(1, shown.get("sites", 0)):
            out.append(("FAIL", f"{tid}: gezeigt {_de(shown['mw'])} MW > mit Koordinate {_de(mapped['mw'])} MW"))
        if mapped and in_op and mapped.get("source") == in_op.get("source") and mapped["mw"] > in_op["mw"] + 0.1:
            out.append(("FAIL", f"{tid}: mit Koordinate {_de(mapped['mw'])} MW > in Betrieb {_de(in_op['mw'])} MW"))
        if in_op and mapped and shown:
            out.append(("NOTE", f"{tid}: in Betrieb {_de(in_op['mw'])} MW, mit Koordinate {_de(mapped['mw'])} MW, "
                                f"als Symbol gezeigt {_de(shown['mw'])} MW ({shown['sites']} Standorte); der Rest liegt "
                                "unter der Bündelschwelle"))
    out += _check_mapped_by_state(types)
    out += _check_state_symbols(web_dir, types, items)
    out += _check_state_energy(web_dir, types)
    source_of = {t.get("id"): t.get("source") for t in types}
    bad = [str(it.get("name")) for it in items if it.get("source") != source_of.get(it.get("type"))]
    if bad:
        out.append(("FAIL", f"{len(bad)} Einträge mit anderer oder fehlender source als ihr Typ: {', '.join(bad[:5])}"))
    out += _check_cells(web_dir, items)
    return out


def _check_mapped_by_state(types: list[dict]) -> list[tuple[str, str]]:
    """Invariante (Korrekturrunde 1): je Typ ist Σ mapped.by_state + mapped.no_state = mapped (Anlagen genau, MW bis auf
    die Rundung auf 0,1 MW je Teil)."""
    out, ok = [], 0
    for t in types:
        m = t.get("mapped")
        if not isinstance(m, dict):
            continue
        if not isinstance(m.get("by_state"), dict) or "no_state" not in m:
            out.append(("FAIL", f"{t.get('id')}: mapped ohne by_state/no_state"))
            continue
        parts = list(m["by_state"].values()) + ([m["no_state"]] if m["no_state"] else [])
        n, mw = sum(x["plants"] for x in parts), sum(x["mw"] for x in parts)
        if n != m.get("plants") or abs(mw - m["mw"]) > 0.05 * (len(parts) + 1):
            out.append(("FAIL", f"{t.get('id')}: Summe über die Länder und ohne Land {n} Anlagen, {_de(mw, 1)} MW ≠ mapped "
                                f"{m.get('plants')} Anlagen, {_de(m['mw'], 1)} MW"))
        else:
            ok += 1
    if ok and not out:
        out.append(("PASS", f"mapped je Land: Summe über die Länder und ohne Land = mapped bei {ok} Typen"))
    return out


def _check_state_symbols(web_dir: Path, types: list[dict], items: list[dict]) -> list[tuple[str, str]]:
    """Korrekturrunde 1: für die Typen in profile.cluster_state_min_mw zeigt jedes Land mit mindestens so viel MW mit
    Koordinate (mapped.by_state) mindestens ein Symbol (item.state); sonst WARN mit Land und MW."""
    wpath = web_dir / "world.json"
    world = json.loads(wpath.read_text()) if wpath.exists() else {}
    abbr = {s.get("fips"): s.get("abbr") for s in world.get("states") or [] if isinstance(s, dict)}
    if not abbr:
        return [("NOTE", "world.json ohne states: Symbole je Land nicht geprüft")]
    out = []
    by_id = {t.get("id"): t for t in types}
    for tid, min_mw in profile.get().cluster_state_min_mw.items():
        by_state = ((by_id.get(tid) or {}).get("mapped") or {}).get("by_state")
        if not isinstance(by_state, dict):
            continue
        shown = Counter(it.get("state") for it in items if it.get("type") == tid)
        big = {abbr.get(f, f): v["mw"] for f, v in by_state.items() if v["mw"] >= min_mw}
        miss = [f"{a} ({_de(mw)} MW)" for a, mw in big.items() if not shown[a]]
        if miss:
            out.append(("WARN", f"{tid}: Länder mit mindestens {_de(min_mw)} MW mit Koordinate ohne Symbol: {', '.join(miss)}"))
        else:
            out.append(("PASS", f"{tid}: jedes Land ab {_de(min_mw)} MW mit Koordinate zeigt ein Symbol ("
                                + ", ".join(f"{a} {shown[a]}" for a in big) + ")"))
    return out


def _check_state_energy(web_dir: Path, types: list[dict]) -> list[tuple[str, str]]:
    """Korrekturrunde 1: states.json energy ist mapped.by_state – je Land und Typ dieselbe Leistung (auf ganze MW) und
    Anlagenzahl; damit ist Σ Länder + no_state = mapped auch dort."""
    spath = web_dir / "states.json"
    if not spath.exists():
        return [("NOTE", "states.json fehlt: Länder-Energie nicht gegen mapped.by_state geprüft")]
    rows = {s.get("fips"): (s.get("energy") or {}) for s in json.loads(spath.read_text()) if isinstance(s, dict)}
    bad = []
    for t in types:
        by_state = (t.get("mapped") or {}).get("by_state")
        if t.get("unit") != "MW" or not isinstance(by_state, dict):
            continue
        for fips, e in rows.items():
            part = by_state.get(fips) or {"mw": 0, "plants": 0}
            got_mw, got_n = (e.get("by_type") or {}).get(t["id"]), (e.get("plants") or {}).get(t["id"])
            if got_mw is None or abs(got_mw - part["mw"]) > 0.5 or got_n != part["plants"]:
                bad.append(f"{fips} {t['id']}: energy {got_mw} MW/{got_n} ≠ mapped.by_state {part['mw']} MW/{part['plants']}")
    if bad:
        return [("FAIL", f"states.json energy weicht von mapped.by_state ab: {'; '.join(bad[:5])}"
                         + (f" (+{len(bad) - 5})" if len(bad) > 5 else ""))]
    return [("PASS", f"states.json energy = mapped.by_state für {len(rows)} Länder")]


def _check_cells(web_dir: Path, items: list[dict]) -> list[tuple[str, str]]:
    """Offshore-Typen stehen auf Wasserzellen (owner -1, state und cbsa null), alle anderen auf Landzellen (owner ≥ 0)."""
    wpath = web_dir / "world.json"
    if not wpath.exists():
        return [("NOTE", "world.json fehlt, Lage der Symbole (Wasser/Land) nicht geprüft")]
    owner = json.loads(wpath.read_text()).get("owner")
    if not isinstance(owner, list):
        return [("NOTE", "world.json ohne owner, Lage der Symbole nicht geprüft")]
    bad = []
    for it in items:
        c = it.get("cell")
        if not isinstance(c, int) or not 0 <= c < len(owner):
            continue  # die allgemeine Prüfung von pipeline.check meldet das
        if it.get("type") in OFFSHORE_IDS:
            if owner[c] != -1 or it.get("state") is not None or it.get("cbsa") is not None:
                bad.append(f"{it.get('name')} (Offshore auf Zelle {c} mit owner {owner[c]})")
        elif owner[c] < 0:
            bad.append(f"{it.get('name')} ({it.get('type')} auf Zelle {c} mit owner {owner[c]})")
    if bad:
        return [("FAIL", f"{len(bad)} Symbole auf der falschen Zellart: {'; '.join(bad[:5])}")]
    return [("PASS", "Offshore-Symbole auf Wasser, alle anderen auf Land")]
