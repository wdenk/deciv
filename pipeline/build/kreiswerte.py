"""Kreiswerte aus dem Zensus-2022-Raster, dem Breitbandatlas und den VGR der Länder (P6b).

Die Zensus-Zellen (1 km, Mittelpunkt in EPSG:3035-Metern) werden per Punkt-im-Polygon den NUTS-3-Kreisen aus
`gisco_nuts` zugeordnet; Zellen, die in kein Polygon fallen (Küste, Grenze, Generalisierung der Umrisse im Maßstab
profile.gisco_scale, in `de` 1:3 Mio.), werden nicht dem nächsten Kreis zugeschlagen, sondern gezählt und mit ihrer
Bevölkerung gemeldet.

**Gewichte.** Jeder Kreiswert ist ein gewichtetes Mittel über die Zellen mit Wert, nie ein einfacher Zellenmittelwert
(offene Zellen sind vor allem dicht besiedelte, ein ungewichtetes Mittel verzerrte systematisch):

- `age`, `foreign`, `religion`: Zensus-Bevölkerung der Zelle. Das sind Merkmale der Personen (Durchschnittsalter,
  Anteil Ausländer an den Einwohnern, Konfessionsanteile an den Einwohnern); mit der Einwohnerzahl gewichtet ergibt
  das Mittel der Zellen den Wert für alle Personen der berücksichtigten Zellen. Das gilt besonders für `age`: Das
  Interim führt dort in Kleinstzellen Rohwerte bis 104 Jahre, sie gehen nur mit ihrem (kleinen) Gewicht ein.
- `homeownership`, `vacancy`: Anteile an Wohnungen. Das Interim führt die Wohnungszahlen dieser beiden Themen nicht;
  die Wohnungszahl einer Zelle ist grob proportional zu ihrer Bevölkerung, deshalb ist die Bevölkerung der Zelle der
  Ersatz (Näherung, im `note` der Linse genannt). Die Wohnungszahlen aus dem Mietthema (`rent.w`) taugen nicht
  als Ersatz: Sie zählen nur Mietwohnungen mit Angabe und würden Eigentümerzellen untergewichten.
- `rent`: `AnzahlWohnungen` (`w`) der Zelle, denn die Miete ist ein Mittel über genau diese Wohnungen.

**Abdeckung.** Je Kreis und Merkmal: Anteil der Einwohner des Kreises (Bevölkerung der Zellen im Raster selbst), die
in Zellen mit Wert leben. Liegt sie unter `COVERAGE_MIN`, bleibt der Kreiswert `None` (nie 0). Die Abdeckung steht
je Kreis unter `<Linse>_coverage`.

AGS-Tabellen (`breitband`, `vgrdl`) führen den 5-stelligen AGS; `ags_by_county` bildet sie über `eurostat_lau.kreise`
auf NUTS 3 ab.
"""

from __future__ import annotations

import time

from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.store import load_interim

# Gegenprobe Rasterbevölkerung/Eurostat: Abweichungen über diesem Betrag werden gezählt und gemeldet.
POP_CHECK_LIMIT = 0.10

# Kreiswerte aus dem Raster gelten erst ab diesem Anteil der Kreiseinwohner in Zellen mit Wert. Festgelegt nach
# Sichtung der Verteilung (Bericht P6b: Kreise je Abdeckungsklasse und Linse); darunter bleibt der Wert null.
COVERAGE_MIN = 0.5

# Linse → (Thema im Interim zensus_grid, Gewicht: "pop" = Bevölkerungszahl der Zelle, "w" = Wohnungen des Themas).
ZENSUS_LENSES = {
    "age": ("avg_age", "pop"),
    "foreign": ("foreign_share", "pop"),
    "religion": ("religion", "pop"),
    "homeownership": ("owner_share", "pop"),
    "rent": ("rent", "w"),
    "vacancy": ("vacancy", "pop"),
}
# Reihenfolge der Religion-Kategorien (Index = Wert der Linse); passt zu `categories` in lenses.py.
RELIGION_KEYS = ("catholic", "protestant", "other")

# 5-stellige AGS-Tabellen: Interim → {Feld im Interim: Schlüssel im Kreisdatensatz}.
AGS_SOURCES = {
    "breitband": {"gigabit": "broadband"},
    "vgrdl": {"income_per_capita": "income"},
}
ZENSUS_SOURCE = "zensus_grid"


def county_index(gisco: dict, proj: MapProjection, cell_km: float = 20.0) -> tuple[list[str], ShapeIndex]:
    """(Kreiscodes, ShapeIndex der in Karten-km projizierten Kreispolygone)."""
    counties = gisco.get("counties") or []
    shapes = [Shape([[proj(lon, lat) for lon, lat in ring] for ring in c["rings"]]) for c in counties]
    return [c["geoid"] for c in counties], ShapeIndex(shapes, cell_km=cell_km)


def locate_cells(xs: list[int], ys: list[int], proj: MapProjection, index: ShapeIndex) -> list[int]:
    """Kreisindex je Zelle aus dem Mittelpunkt (EPSG:3035-Meter → Karten-km); -1, wenn kein Polygon die Zelle enthält."""
    return [index.locate(*proj.from_native(x / 1000, y / 1000)) for x, y in zip(xs, ys)]


def zensus_raw(zensus: dict, gisco: dict, proj: MapProjection, report: dict | None = None) -> dict[str, dict]:
    """Je Kreis (NUTS 3) und Linse `{"value", "coverage"}` ohne Schwelle, dazu `"pop"` (Rasterbevölkerung).

    `report` (optional) erhält Zahl und Bevölkerung der Zellen ohne Kreis sowie die Laufzeit der Zuordnung.
    Ein Kreis ohne Zelle mit Wert und Gewicht hat `value` None und `coverage` 0.0."""
    t0 = time.time()
    codes, index = county_index(gisco, proj)
    themes = zensus.get("themes") or {}
    pop_theme = themes.get("population") or {"x": [], "y": [], "v": []}

    # Kreis und Einwohner je Zelle (Schlüssel: Mittelpunkt in Metern); die Bevölkerung kennt jede Zelle des Rasters.
    pop_of = dict(zip(zip(pop_theme["x"], pop_theme["y"]), pop_theme["v"]))
    owner_of = dict(zip(zip(pop_theme["x"], pop_theme["y"]), locate_cells(pop_theme["x"], pop_theme["y"], proj, index)))

    def county_of(x: int, y: int) -> int:
        k = (x, y)
        if k not in owner_of:  # Zelle eines anderen Themas ohne Bevölkerungszelle (selten)
            owner_of[k] = index.locate(*proj.from_native(x / 1000, y / 1000))
        return owner_of[k]

    pop_total = [0] * len(codes)
    unassigned_cells = unassigned_pop = 0
    for key, p in pop_of.items():
        k = owner_of[key]
        if k >= 0:
            pop_total[k] += p
        else:
            unassigned_cells += 1
            unassigned_pop += p

    out = {c: {"pop": pop_total[i]} for i, c in enumerate(codes)}
    for lid, (name, weight) in ZENSUS_LENSES.items():
        th = themes.get(name)
        if not th:
            continue
        sum_w = [0.0] * len(codes)       # Summe der Gewichte (Mittel)
        sum_wv = [0.0] * len(codes)      # Summe Gewicht × Wert
        sum_ws = [[0.0] * len(codes) for _ in RELIGION_KEYS] if lid == "religion" else None
        cov_pop = [0] * len(codes)       # Einwohner in Zellen mit Wert
        values = th.get("v")
        for n, (x, y) in enumerate(zip(th["x"], th["y"])):
            k = county_of(x, y)
            if k < 0:
                continue
            p = pop_of.get((x, y), 0)
            w = th["w"][n] if weight == "w" else p
            cov_pop[k] += p
            if not w:
                continue
            sum_w[k] += w
            if sum_ws is not None:
                for j, key in enumerate(RELIGION_KEYS):
                    sum_ws[j][k] += w * th[key][n]
            else:
                sum_wv[k] += w * values[n]
        for i, c in enumerate(codes):
            cov = cov_pop[i] / pop_total[i] if pop_total[i] else 0.0
            value = None
            if sum_w[i]:
                if sum_ws is not None:
                    shares = [s[i] / sum_w[i] for s in sum_ws]
                    value = shares.index(max(shares))
                else:
                    value = sum_wv[i] / sum_w[i]
            out[c][lid] = {"value": value, "coverage": cov}
    if report is not None:
        report.update({"cells": len(pop_of), "unassigned_cells": unassigned_cells, "unassigned_pop": unassigned_pop,
                       "total_pop": sum(pop_of.values()), "seconds": time.time() - t0})
    return out


def zensus_by_county(zensus: dict, gisco: dict, proj: MapProjection, report: dict | None = None,
                     min_coverage: float | None = None) -> dict[str, dict]:
    """Kreiswerte je NUTS 3: `age, foreign, religion, homeownership, rent, vacancy` plus `<Linse>_coverage` und `pop`.

    Ein Wert ist None (nie 0), wenn der Kreis keine Zelle mit Wert hat oder die Abdeckung unter `min_coverage`
    (Standard `COVERAGE_MIN`) liegt. Die Abdeckung bleibt auch dann in den Daten. `religion` ist der Index der größten
    gewichteten Kategorie in `RELIGION_KEYS`."""
    limit = COVERAGE_MIN if min_coverage is None else min_coverage
    out = {}
    for code, rec in zensus_raw(zensus, gisco, proj, report).items():
        row = {"raster_pop": rec["pop"]}
        for lid, cell in ((l, v) for l, v in rec.items() if l != "pop"):
            keep = cell["value"] is not None and cell["coverage"] >= limit
            row[lid] = cell["value"] if keep else None
            row[f"{lid}_coverage"] = round(cell["coverage"], 4)
        out[code] = row
    return out


def ags_by_county(kreise: dict[str, dict], ags_to_nuts3: dict[str, str], key_map: dict[str, str],
                  report: dict | None = None) -> dict[str, dict]:
    """AGS-Kreistabelle auf NUTS 3 abbilden: `{"08111": {"gigabit": 0.97}}` → `{"DE111": {"broadband": 0.97}}`.

    `key_map` nennt die übernommenen Felder und ihren Zielschlüssel. AGS ohne NUTS-3-Treffer kommen nicht in das
    Ergebnis, werden aber in `report["unmapped"]` gesammelt (der Aufrufer meldet sie); NUTS-3-Kreise ohne Wert
    fehlen im Ergebnis (nie 0)."""
    out: dict[str, dict] = {}
    unmapped: list[str] = []
    for ags, rec in kreise.items():
        code = ags_to_nuts3.get(ags)
        if code is None:
            unmapped.append(ags)
            continue
        row = {dst: rec[src] for src, dst in key_map.items() if rec.get(src) is not None}
        if row:
            out[code] = row
    if report is not None:
        report["unmapped"] = sorted(unmapped)
    return out


def _optional(name: str, missing: list[str]):
    """Interim laden; fehlt es, steht sein Name in `missing` und das Ergebnis ist None."""
    try:
        return load_interim(name)
    except FileNotFoundError:
        missing.append(name)
        return None


def zensus_values(world: dict | None = None, gisco: dict | None = None, missing: list[str] | None = None,
                  quiet: bool = False) -> dict[str, dict]:
    """Kreiswerte der sechs Raster-Linsen (leer, wenn `zensus_grid` fehlt; dann steht es in `missing`)."""
    missing = [] if missing is None else missing
    zensus = _optional(ZENSUS_SOURCE, missing)
    if zensus is None:
        return {}
    world = world if world is not None else load_interim("_world")
    gisco = gisco if gisco is not None else load_interim("gisco_nuts")
    report: dict = {}
    values = zensus_by_county(zensus, gisco, MapProjection(**world["projection"]), report)
    if not quiet:
        share = report["unassigned_pop"] / report["total_pop"] if report["total_pop"] else 0.0
        print(f"    Zensus-Raster: {report['cells']} Zellen in {report['seconds']:.1f} s den Kreisen zugeordnet; "
              f"{report['unassigned_cells']} Zellen in keinem Kreispolygon "
              f"({report['unassigned_pop']} Einwohner, {100 * share:.2f} %)")
    return values


def ags_values(missing: list[str] | None = None, quiet: bool = False) -> dict[str, dict]:
    """Kreiswerte von Breitband und Einkommen je NUTS 3; fehlt eine Quelle (oder `eurostat_lau`), entfällt ihre Linse."""
    missing = [] if missing is None else missing
    lau = _optional("eurostat_lau", missing)
    values: dict[str, dict] = {}
    for src, key_map in AGS_SOURCES.items():
        table = _optional(src, missing)
        if table is None or lau is None:
            continue
        report: dict = {}
        mapped = ags_by_county(table.get("kreise") or {}, lau.get("kreise") or {}, key_map, report)
        for code, row in mapped.items():
            values.setdefault(code, {}).update(row)
        if not quiet:
            if report["unmapped"]:
                print(f"    {src}: {len(report['unmapped'])} AGS ohne NUTS-3-Treffer: {', '.join(report['unmapped'])}")
            print(f"    {src}: {len(mapped)} Kreise auf NUTS 3 abgebildet")
    return values


def add_population_ratio(values: dict[str, dict], regions: dict[str, dict]) -> None:
    """Ergänzt je Kreis `raster_ratio` = Rasterbevölkerung (Zensus 2022) ÷ Bevölkerung aus `nuts_stats` (4 Stellen).

    Abweichung vom Wert 1 (Kreisgrenzen im Maßstab profile.gisco_scale, Zeitabstand 2022/2025) = `raster_ratio − 1`;
    P6c bildet damit die Abweichung für die Kreistabelle. Ohne Referenzbevölkerung bleibt `raster_ratio` None (nie 0)."""
    for code, rec in values.items():
        ref = (regions.get(code) or {}).get("population")
        if rec.get("raster_pop") is not None:
            rec["raster_ratio"] = round(rec["raster_pop"] / ref, 4) if ref else None


def extra_values(world: dict | None = None, gisco: dict | None = None) -> tuple[dict[str, dict], list[str]]:
    """(Werte je NUTS 3, fehlende Quellen): Zensus-Linsen, Breitband und Einkommen; fehlende Interims entfallen.

    `world` und `gisco` (Projektion und Kreispolygone) lädt die Funktion selbst, wenn der Aufrufer sie nicht übergibt.
    Fehlt `zensus_grid`, fehlen die sechs Raster-Linsen; fehlt `breitband` oder `vgrdl`, die jeweilige Linse; fehlt
    `eurostat_lau`, beide AGS-Linsen. Gedruckt werden Zahl und Einwohner der nicht zuordenbaren Zellen und die AGS
    ohne NUTS-3-Treffer."""
    missing: list[str] = []
    values = zensus_values(world, gisco, missing)
    for code, row in ags_values(missing).items():
        values.setdefault(code, {}).update(row)
    try:  # Referenzbevölkerung für `raster_ratio`; fehlt nuts_stats, bleibt das Feld weg (kein Pflichtinterim hier)
        add_population_ratio(values, load_interim("nuts_stats").get("regions") or {})
    except FileNotFoundError:
        pass
    return values, sorted(set(missing))


def source_stands() -> dict[str, dict]:
    """Datenstand der drei Quellen: `{"zensus_grid": {"year": 2022, "text": "15.05.2022"}, "breitband": …, "vgrdl": …}`.

    Fehlende Interims fehlen im Ergebnis."""
    out: dict[str, dict] = {}
    try:
        stichtag = load_interim(ZENSUS_SOURCE).get("stichtag")  # "2022-05-15"
        if stichtag:
            y, m, d = stichtag.split("-")
            out[ZENSUS_SOURCE] = {"year": int(y), "text": f"{d}.{m}.{y}"}
    except FileNotFoundError:
        pass
    try:
        stand = load_interim("breitband").get("stand")  # "2026-06"
        if stand:
            y, m = stand.split("-")[:2]
            out["breitband"] = {"year": int(y), "text": f"{MONTHS[int(m) - 1]} {y}"}
    except FileNotFoundError:
        pass
    try:
        jahr = load_interim("vgrdl").get("jahr")
        if jahr:
            out["vgrdl"] = {"year": int(jahr), "text": str(jahr)}
    except FileNotFoundError:
        pass
    return out


MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November",
          "Dezember"]


def population_check(values: dict[str, dict], regions: dict[str, dict]) -> dict:
    """Gegenprobe: Rasterbevölkerung je Kreis (Zensus 2022) gegen die Bevölkerung aus `nuts_stats` (anderes Jahr).

    Liefert `{"n", "median", "p5", "p95", "min", "max", "limit", "over10", "outliers"}` mit der Abweichung `Raster ÷ Eurostat − 1`;
    `outliers` sind die fünf größten Abweichungen als `(geoid, Raster, Eurostat, Abweichung)`."""
    rows = []
    for code, rec in values.items():
        ref = (regions.get(code) or {}).get("population")
        if ref and rec.get("raster_pop") is not None:
            rows.append((code, rec["raster_pop"], ref, rec["raster_pop"] / ref - 1))
    if not rows:
        return {"n": 0}
    dev = sorted(r[3] for r in rows)
    pick = lambda q: dev[int(q * (len(dev) - 1))]  # noqa: E731
    return {"n": len(rows), "median": pick(0.5), "p5": pick(0.05), "p95": pick(0.95), "min": dev[0], "max": dev[-1],
            "limit": POP_CHECK_LIMIT, "over10": sum(1 for d in dev if abs(d) > POP_CHECK_LIMIT),
            "outliers": sorted(rows, key=lambda r: -abs(r[3]))[:5]}
