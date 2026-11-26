"""Kreistabelle: eine Zeile je Kreis (400 NUTS-3-Regionen) für die Tabelle der Oberfläche, spaltenorientiert.

Die Spalten sind die Kreiswerte hinter den Linsen und werden aus `lenses.LENS_DEFS` abgeleitet; die Werte kommen aus
`lenses.county_records` (mit den Zensus-, Breitband- und VGR-Werten aus `kreiswerte.extra_values`), so dass Tabelle und
Linsen identisch rechnen. Dazu Einwohner, Landfläche und Dichte (`nuts_stats`), die Landanteile (Mittel der Hex-Anteile
über die Probenpunkte des Kreises, world.py `pct`), die Stadt aus cities.json und die Kartenzelle des Kreismittelpunkts.

Jede Spalte trägt `resolution` (woher der Wert wirklich kommt), `year` (Datenjahr) und bei NUTS-2-Werten (vererbt) und
Raster-Merkmalen eine `note`. Ergänzend führt das Dokument unter `quality` je Kreis (Objekt, Schlüssel = NUTS-3-Code) die
Abdeckung der Raster-Merkmale, das Verhältnis Rasterbevölkerung ÷ Eurostat-Bevölkerung (`raster_ratio`) und ob der
Kreis ein eigenes Hex hat. Fehlende Werte sind null, nie 0.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict

from ..core import profile
from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, load_interim_payload, write_web
from . import kreiswerte, lenses
from .cities import LKR, city_of_county, county_display_name, kind_by_name, nearest_land

REQUIRES = ["_world", "gisco_nuts", "nuts_stats", "eurostat_lau", "zensus_grid", "breitband", "vgrdl", "cities.json"]
PRODUCES = ["counties.json"]

# Spalten aus Linsen, die nicht in der Reihe der Kreislinsen stehen: `density` hat eine eigene Spalte, die Landlinsen
# stehen als Landanteile hinter den Kreislinsen (Schlüssel wie world.json `pct`).
LAND_KEYS = ["forest", "crop", "pasture", "developed"]
LAND_COUNTY_NOTE = (" Für den Kreis: Mittel der Hex-Anteile über die Probenpunkte des Kreises (jeder Punkt zählt mit dem "
                    "Anteil seines Hex); null bei kleinen Kreisen, die kein Probenpunkt trifft. Bei kleinen Kreisen spiegelt der Wert "
                    "auch die Umgebung der Hexe wider.")


def _field(key, label, fmt, unit, higher_is, source, description, resolution=None, note=None, year=None):
    f = {"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher_is, "source": source,
         "description": description, "resolution": resolution, "year": year}
    if note:
        f["note"] = note
    return f


def county_text(desc: str) -> str:
    """Eine Linsenbeschreibung für einen einzelnen Kreis: die Sätze und Satzteile zur Hex-Gewichtung entfallen."""
    desc = re.sub(r" Je Hex[^.]*\.", "", desc)
    desc = re.sub(r"(?:,|;| und) je Hex[^.]*", "", desc)
    return desc.strip()


def _lens_field(defn: dict, year) -> dict:
    land = defn["group"] == "land"
    if land:
        desc = defn["description"].replace("Landfläche des Hex", "Landfläche des Kreises").rstrip() + LAND_COUNTY_NOTE
        note = None
    else:
        desc = county_text(defn["description"])
        note = defn.get("note")
    fmt = "text" if defn["format"] == "category" else defn["format"]
    label = "Wald (Baumbedeckung)" if defn["key"] == "forest" else defn["name"]
    return _field(defn["key"], label, fmt, defn["unit"], defn["higher_is"], defn["source"], desc,
                  resolution=defn["resolution"], note=note, year=year)


def fields(defs: list[dict] | None = None, years: dict | None = None, pop_year=None) -> list[dict]:
    """Die Spaltenliste: Kopfspalten, die Kreislinsen von `defs` (Standard: alle), die Landanteile, Stadt und Zelle.

    `years` = {Linsen-id: Datenjahr}; `pop_year` = Jahr der Einwohnerzahl."""
    defs = lenses.LENS_DEFS if defs is None else defs
    years = years or {}
    out = [
        _field("geoid", "NUTS", "text", None, "neutral", "gisco_nuts",
               "NUTS-3-Code des Kreises (Gebietsstand 2024). Der Schlüssel heißt aus Vertragsgründen geoid."),
        _field("name", "Kreis", "text", None, "neutral", "gisco_nuts",
               "Name des Kreises ohne Zusätze wie „Landkreis“ oder „Kreisfreie Stadt“; teilt ein Landkreis seinen "
               "Namen mit einer kreisfreien Stadt, steht „Lkr. “ davor."),
        _field("state", "Land", "text", None, "neutral", "gisco_nuts", "Kürzel des Bundeslands (ISO 3166-2)."),
        _field("population", "Einwohner", "int", "Einwohner", "neutral", "nuts_stats",
               "Einwohner am 1. Januar (Eurostat).", resolution="nuts3", year=pop_year),
        _field("land_km2", "Fläche", "km2", "km²", "neutral", "nuts_stats",
               "Landfläche des Kreises ohne Gewässer, nicht die Gesamtfläche (Eurostat).", resolution="nuts3",
               year=pop_year),
        _field("density", "Dichte", "int", "Einwohner je km²", "neutral", "nuts_stats",
               "Einwohner je km² Landfläche des Kreises (Eurostat).", resolution="nuts3", year=pop_year),
    ]
    for d in defs:
        if d["group"] != "land" and d["id"] != "density":
            out.append(_lens_field(d, years.get(d["id"])))
    for d in defs:
        if d["group"] == "land":
            out.append(_lens_field(d, years.get(d["id"])))
    out.append(_field("cbsa", "Stadt", "text", None, "neutral", "cities.json",
                      "Stadt-id aus cities.json: die Metropolregion, zu der der Kreis gehört, oder sein eigenes "
                      "Kreisbanner. Jeder Kreis gehört zu genau einer Stadt."))
    out.append(_field("cell", "Kartenzelle", "int", None, "neutral", "gisco_nuts",
                      "Ein Land-Hex der Karte: das dem Kreismittelpunkt nächste (möglichst im eigenen Land). Damit "
                      "lässt sich auch ein Kreis finden, der kleiner ist als ein Hex und kein eigenes Hex besitzt "
                      "(`quality.own_hex` ist dann false)."))
    return out


def county_names(raw_names: list[str], gemeinden: list[list[str]] | None = None) -> list[str]:
    """Bereinigte Kreisnamen („Passau, Landkreis“ → „Passau“, „Friesland (DE)“ → „Friesland“) nach derselben Regel wie
    die Kreisbanner (cities.county_display_name; `gemeinden` je Kreis die eurostat_lau-Namen, P10d). Tragen eine
    kreisfreie Stadt und ein Landkreis denselben Namen, erhält der Landkreis den Präfix „Lkr. “ wie sein Kreisbanner."""
    gemeinden = gemeinden or [[] for _ in raw_names]
    clean = [county_display_name(raw, gem) for raw, gem in zip(raw_names, gemeinden)]
    count = Counter(clean)
    return [LKR + n if count[n] > 1 and kind_by_name(raw) == "landkreis" else n for n, raw in zip(clean, raw_names)]


def _active_defs(world: dict, records: list[dict | None]) -> list[dict]:
    """Die Linsen, deren Spalte entsteht: wie in lenses.build() (Profil, Quelle vorhanden, Abdeckung ausreichend)."""
    out = []
    for lid in profile.get().lenses:
        defn = next((d for d in lenses.LENS_DEFS if d["id"] == lid), None)
        if defn is None:
            continue
        if defn["group"] == "land":
            if not (world.get("pct") or {}).get(defn["key"]):
                continue
        else:
            if not any(r and r.get(defn["key"]) is not None for r in records):
                continue
            cov = lenses.coverage_summary(lid, records) if defn["source"] == "zensus_grid" else None
            if cov is not None and cov["counties_with_value"] / (cov["counties_with_value"] + cov["counties_null"]) \
                    < lenses.MIN_COUNTIES_WITH_VALUE:
                continue
        out.append(defn)
    return out


def land_shares(world: dict) -> list[dict[str, float | None]]:
    """Je Kreis die Landanteile (0..1): Mittel der Hex-Anteile über seine Probenpunkte; None ohne Probenpunkt."""
    pct, cover, owner = world.get("pct"), world.get("cover"), world["owner"]
    n = len(world["counties"])
    total = [Counter() for _ in range(n)]
    hits: Counter = Counter()
    if pct:
        for cell, s in enumerate(world["county_samples"]):
            if not s or (cover and not cover[cell]) or owner[cell] < 0:
                continue
            for k in s:
                if k < 0:
                    continue
                hits[k] += 1
                for key in LAND_KEYS:
                    if key in pct:
                        total[k][key] += pct[key][cell]
    return [{key: (round(total[k][key] / hits[k] / 100, 4) if hits[k] and key in (pct or {}) else None)
             for key in LAND_KEYS} for k in range(n)]


def compose(world: dict, gisco: dict, stats: dict, extra: dict, cities: list[dict], stands: dict,
            vintage: str | None = None) -> tuple[dict, dict]:
    """Das Dokument counties.json und eine Kennzahlen-Übersicht fürs Protokoll."""
    records = lenses.county_records(world, gisco, stats, extra=extra)
    defs = _active_defs(world, records)
    years = {d["id"]: lenses.lens_year_int(d["id"], d["source"], stats, stands) for d in defs}
    fs = fields(defs, years, (stats.get("years") or {}).get("population"))
    columns = [f["key"] for f in fs]
    city_of = city_of_county(cities)
    centre = {c["geoid"]: c for c in gisco.get("counties") or []}
    regions = stats.get("regions") or {}
    gemeinden = defaultdict(list)
    for gem in load_interim("eurostat_lau")["gemeinden"]:
        gemeinden[gem["nuts3"]].append(gem["name"])
    names = county_names([(centre.get(g) or {}).get("name") or (regions.get(g) or {}).get("name") or g
                          for g in world["counties"]], [gemeinden[g] for g in world["counties"]])
    state_abbr = dict(zip(world["states"], world["state_abbr"]))
    state_idx = {fips: k for k, fips in enumerate(world["states"])}
    proj, grid, owner = MapProjection(**world["projection"]), HexGrid(**world["grid"]), world["owner"]
    land = land_shares(world)
    has_hex = set(world["county"])
    religion = next((d for d in lenses.LENS_DEFS if d["id"] == "religion"), None)
    raster = [d for d in defs if d["source"] == "zensus_grid"]

    def rep_cell(geoid):
        c = centre.get(geoid) or {}
        if c.get("lon") is None or c.get("lat") is None:
            return None
        x, y = proj(c["lon"], c["lat"])
        cell = nearest_land(grid, owner, max(grid.cell_at(x, y), 0), x, y, state_idx.get(geoid[:3], -9))
        return cell if cell >= 0 else None

    rows, quality = [], {}
    for k, (geoid, rec) in enumerate(zip(world["counties"], records)):
        rec = rec or {}
        row = {"geoid": geoid, "name": names[k], "state": state_abbr.get(geoid[:3]),
               "population": rec.get("pop"), "land_km2": (round(rec["land_km2"], 1) if rec.get("land_km2") is not None else None),
               "density": lenses.round_value(rec.get("density"), "int")}
        for f in fs:
            key = f["key"]
            if key in row or key in LAND_KEYS or key in ("cbsa", "cell"):
                continue
            v = rec.get(key)
            if v is not None and religion is not None and key == religion["key"]:
                v = religion["categories"][int(v)]["id"]
            elif v is not None:
                v = lenses.round_value(v, f["format"])
            row[key] = v
        row.update({key: land[k][key] for key in LAND_KEYS})
        row["cbsa"] = city_of.get(geoid)
        row["cell"] = rep_cell(geoid)
        rows.append([row.get(col) for col in columns])
        quality[geoid] = {"raster_ratio": rec.get("raster_ratio"), "own_hex": k in has_hex,
                          "coverage": {d["id"]: rec.get(f"{d['id']}_coverage") for d in raster}}
    doc = {"vintage": vintage or stats_vintage(stats), "fields": fs, "columns": columns, "rows": rows, "quality": quality}
    info = {"counties": len(rows), "columns": len(columns), "no_hex": sum(1 for q in quality.values() if not q["own_hex"]),
            "no_city": sum(1 for r in rows if r[columns.index("cbsa")] is None),
            "nulls": {col: sum(1 for r in rows if r[i] is None) for i, col in enumerate(columns)},
            "dropped": [d["id"] for d in lenses.LENS_DEFS if d["id"] != "density" and d not in defs]}
    return doc, info


def stats_vintage(stats: dict) -> str:
    return "Eurostat" + (f" {stats['years']['population']}" if (stats.get("years") or {}).get("population") else "")


def build() -> None:
    world = load_interim("_world")
    gisco = load_interim("gisco_nuts")
    stats_payload = load_interim_payload("nuts_stats")
    stats = stats_payload["data"]
    extra, missing = kreiswerte.extra_values(world, gisco)
    stands = kreiswerte.source_stands()
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    vintage = stats_payload.get("vintage") or "Eurostat"
    if "zensus_grid" in stands:
        vintage += f"; Zensus 2022 (Stichtag {stands['zensus_grid']['text']})"
    if "breitband" in stands:
        vintage += f"; Breitbandatlas, Stand {stands['breitband']['text']}"
    if "vgrdl" in stands:
        vintage += f"; VGR der Länder {stands['vgrdl']['text']}"
    if world.get("pct"):
        vintage += f"; {lenses.WORLDCOVER}"
    doc, info = compose(world, gisco, stats, extra, cities, stands, vintage)
    write_web("counties.json", doc)
    if missing:
        print(f"    fehlende Quellen (ihre Spalten entfallen): {', '.join(missing)}")
    if info["dropped"]:
        print(f"    Spalten ohne Werte entfallen: {', '.join(info['dropped'])}")
    print(f"    {info['counties']} Kreise × {info['columns']} Spalten, {info['no_hex']} Kreise ohne eigenes Hex, "
          f"{info['no_city']} ohne Stadt")


# ---------------------------------------------------------------- Builder-Prüfung (pipeline check, Teil 3)

RATIO_RANGE = (0.25, 4.0)  # plausible Rasterbevölkerung ÷ Eurostat-Bevölkerung (beobachtet 0,69 bis 1,21)


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check(web_dir) -> list[tuple[str, str]]:
    """`quality` von counties.json: jede Kennung genau einmal, raster_ratio null oder plausibel, coverage in 0..1 oder
    null und gleich dem Wert in lenses.json, own_hex boolesch, quality vorhanden (FAIL); Kreise mit eigenem Hex, deren Zelle im
    Nachbarkreis liegt, als NOTE."""
    from pathlib import Path

    web_dir = Path(web_dir)
    path = web_dir / "counties.json"
    if not path.exists():
        return [("NOTE", "counties.json fehlt")]
    doc = json.loads(path.read_text(encoding="utf-8"))
    cols, rows, q = doc.get("columns") or [], doc.get("rows") or [], doc.get("quality")
    geoids = [r[cols.index("geoid")] for r in rows]
    if q is None:  # Vertrag v3: Pflichtfeld (P10d: FAIL statt NOTE)
        return [("FAIL", "counties.json: quality fehlt (Abdeckung, raster_ratio, own_hex je Kreis)")]
    if not isinstance(q, dict):
        return [("FAIL", "quality ist kein Objekt (Kennung → Kennzahlen)")]
    bad: list[str] = []
    want, have = set(geoids), set(q)
    if len(want) != len(geoids):
        bad.append("quality: Kennungen der Zeilen nicht eindeutig")
    if want - have:
        bad.append(f"quality: {len(want - have)} Kreise fehlen (z. B. {', '.join(sorted(want - have)[:3])})")
    if have - want:
        bad.append(f"quality: {len(have - want)} Kennungen ohne Zeile (z. B. {', '.join(sorted(have - want)[:3])})")
    lens_cov = {}
    if (web_dir / "lenses.json").exists():
        for lens in json.loads((web_dir / "lenses.json").read_text(encoding="utf-8")).get("lenses") or []:
            by = (lens.get("coverage") or {}).get("by_county")
            if by:
                lens_cov[lens["id"]] = by
    for g in sorted(have & want):
        e = q[g]
        if not isinstance(e, dict) or not {"raster_ratio", "own_hex", "coverage"} <= e.keys():
            bad.append(f"quality {g}: braucht raster_ratio, own_hex, coverage")
            continue
        r = e["raster_ratio"]
        if r is not None and not (_num(r) and RATIO_RANGE[0] <= r <= RATIO_RANGE[1]):
            bad.append(f"quality {g}: raster_ratio {r!r} nicht null und nicht in {RATIO_RANGE[0]}..{RATIO_RANGE[1]}")
        if not isinstance(e["own_hex"], bool):
            bad.append(f"quality {g}: own_hex muss boolesch sein, nicht {e['own_hex']!r}")
        if not isinstance(e["coverage"], dict):
            bad.append(f"quality {g}: coverage muss ein Objekt sein")
            continue
        for lid, v in e["coverage"].items():
            if v is not None and not (_num(v) and 0 <= v <= 1):
                bad.append(f"quality {g}: coverage {lid} {v!r} nicht null und nicht in 0..1")
            elif lid in lens_cov and lens_cov[lid].get(g) != v:
                bad.append(f"quality {g}: coverage {lid} {v!r} weicht von lenses.json ({lens_cov[lid].get(g)!r}) ab")
    out = [("FAIL", m) for m in bad[:10]]
    if len(bad) > 10:
        out.append(("FAIL", f"quality: {len(bad) - 10} weitere Verstöße"))
    if not bad:
        out.append(("PASS", f"quality: {len(q)} Kreise je einmal, raster_ratio, coverage und own_hex plausibel"
                            + (" (coverage gleich lenses.json)" if lens_cov else "")))
    # Kreise mit eigenem Hex, deren Kartenzelle (Hex am Kreismittelpunkt) mehrheitlich zu einem anderen Kreis gehört:
    # Mittelpunkt nahe der Kreisgrenze oder, bei einem Landkreis um eine kreisfreie Stadt, in der Stadt
    wpath = web_dir / "world.json"
    if wpath.exists() and "cell" in cols:
        world = json.loads(wpath.read_text(encoding="utf-8"))
        order = [c["geoid"] if isinstance(c, dict) else c for c in world.get("counties") or []]
        idx, cell_county = {g: i for i, g in enumerate(order)}, world.get("county") or []
        off = [g for g, r in zip(geoids, rows)
               if (q.get(g) or {}).get("own_hex") is True and r[cols.index("cell")] is not None
               and cell_county[r[cols.index("cell")]] != idx.get(g)]
        if off:
            out.append(("NOTE", f"{len(off)} Kreis{'e' if len(off) != 1 else ''} mit eigenem Hex, deren Kartenzelle (cell) "
                                f"im Nachbarkreis liegt (Hex am Kreismittelpunkt gehört mehrheitlich zum Nachbarkreis, etwa beim "
                                f"Landkreis um eine kreisfreie Stadt): {', '.join(off)}"))
    return out
