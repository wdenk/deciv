"""Counties: one row per county on the map for the Explorer table (column-oriented).

The metrics are the county values behind the lenses (same ACS 5-year formulas, see lenses.py),
plus land area and density (Gazetteer), land-cover shares averaged over the county's hex samples
(world.py `pct`) and the cities.json id of the CBSA the county belongs to.
"""

from __future__ import annotations

import json
import re
from collections import Counter

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, load_interim_payload, write_web
from .cities import nearest_land

REQUIRES = ["_world", "census_gazetteer", "acs_5yr", "cbsa_delineation", "cities.json"]
PRODUCES = ["counties.json"]

# Die ACS-Formeln der alten US-Linsen, unverändert aus lenses.py hierher verschoben, weil counties.py sie noch
# braucht. Bis P6c: dann leitet counties.py seine Spalten aus lenses.LENS_DEFS ab und dieser Block entfällt.


def ratio(rec: dict, num: list[str], den: str) -> float | None:
    """sum(rec[num]) / rec[den], or None if anything is missing or the denominator is 0."""
    d = rec.get(den)
    vals = [rec.get(k) for k in num]
    if not d or any(v is None for v in vals):
        return None
    return sum(vals) / d


# County lenses: id → (how to compute the county value from ACS 5-year, lens metadata).
_COUNTY_LENSES = {
    "income": (
        lambda r: r.get("B19013_001"),
        {
            "group": "prosperity", "name": "Income", "icon": "l-income", "emoji": "💵",
            "unit": "median household income, $", "format": "usd", "scale": "linear",
            "higher_is": "good",
            "ramp": ["#3a1c0b", "#7a4413", "#b8781f", "#e3b23c", "#f6e27f", "#fffbe0"],
            "description": "Median household income of the counties in each hex, weighted by population "
            "(ACS B19013, inflation-adjusted to the last survey year).",
        },
    ),
    "home": (
        lambda r: r.get("B25077_001"),
        {
            "group": "prosperity", "name": "Home value", "icon": "l-home", "emoji": "🏠",
            "unit": "median home value, $", "format": "usd", "scale": "log",
            "higher_is": "neutral",
            "ramp": ["#0b2a2e", "#165a5c", "#2f8f83", "#7cc29a", "#d4ecb0", "#ffffe0"],
            "description": "Median value of owner-occupied homes, weighted by population (ACS B25077).",
        },
    ),
    "poverty": (
        lambda r: ratio(r, ["B17001_002"], "B17001_001"),
        {
            "group": "prosperity", "name": "Poverty", "icon": "l-poverty", "emoji": "🥣",
            "unit": "share of people below the poverty line", "format": "pct", "scale": "linear",
            "higher_is": "bad",
            "ramp": ["#03051a", "#4c1d4b", "#a11a5b", "#e83f3f", "#f69c73", "#faebdd"],
            "description": "Share of people whose family income in the past 12 months was below the official "
            "poverty threshold (ACS B17001 line 2 ÷ line 1; universe: people for whom poverty status is "
            "determined, which excludes e.g. people in dorms and institutions).",
        },
    ),
    "age": (
        lambda r: r.get("B01002_001"),
        {
            "group": "people", "name": "Median age", "icon": "l-age", "emoji": "🎂",
            "unit": "years", "format": "years", "scale": "linear",
            "higher_is": "neutral",
            "ramp": ["#00224e", "#35456c", "#666970", "#948e77", "#c8b866", "#fee838"],
            "description": "Median age of residents (ACS B01002). A hex mixing several counties shows the "
            "population-weighted mean of their medians, an approximation of the true median.",
        },
    ),
    "foreign_born": (
        lambda r: ratio(r, ["B05012_003"], "B05012_001"),
        {
            "group": "people", "name": "Born abroad", "icon": "l-foreign-born", "emoji": "🌍",
            "unit": "share of residents born outside the U.S.", "format": "pct", "scale": "linear",
            "higher_is": "neutral",
            "ramp": ["#0b0405", "#382a54", "#395d9c", "#3497a9", "#60ceac", "#def5e5"],
            "description": "Share of residents who are foreign-born (ACS B05012 line 3 ÷ line 1).",
        },
    ),
    "bachelors": (
        lambda r: ratio(r, ["B15003_022", "B15003_023", "B15003_024", "B15003_025"], "B15003_001"),
        {
            "group": "knowledge", "name": "Degrees", "icon": "l-degrees", "emoji": "🎓",
            "unit": "adults 25+ with a bachelor's degree or higher", "format": "pct", "scale": "linear",
            "higher_is": "good",
            "ramp": ["#08203e", "#0f4c81", "#2a7fc1", "#5fa8e0", "#a6d1f2", "#eaf5ff"],
            "description": "Share of adults aged 25 and over whose highest degree is a bachelor's, master's, "
            "professional or doctorate (ACS B15003 lines 22–25 ÷ line 1).",
        },
    ),
    "broadband": (
        lambda r: ratio(r, ["B28002_004"], "B28002_001"),
        {
            "group": "knowledge", "name": "Broadband", "icon": "l-broadband", "emoji": "📡",
            "unit": "households with a broadband subscription", "format": "pct", "scale": "linear",
            "higher_is": "good",
            "ramp": ["#1a0a2e", "#3f1d6b", "#6a3fa0", "#9a72c9", "#c9a9e6", "#f3e8ff"],
            "description": "Share of households with a broadband internet subscription of any type, "
            "including cellular data plans (ACS B28002 line 4 ÷ line 1).",
        },
    ),
    "commute": (
        lambda r: ratio(r, ["B08013_001"], "B08303_001"),
        {
            "group": "life", "name": "Commute", "icon": "l-commute", "emoji": "🚗",
            "unit": "mean minutes to work, one way", "format": "minutes", "scale": "linear",
            "higher_is": "bad",
            "ramp": ["#2b0b1e", "#5e1742", "#93275f", "#c84f7c", "#ea8fa8", "#fbd9e1"],
            "description": "Mean one-way travel time to work of workers 16+ who do not work from home "
            "(ACS B08013 aggregate minutes ÷ B08303 workers).",
        },
    ),
    "homeownership": (
        lambda r: ratio(r, ["B25003_002"], "B25003_001"),
        {
            "group": "life", "name": "Homeowners", "icon": "l-homeownership", "emoji": "🔑",
            "unit": "occupied homes lived in by their owner", "format": "pct", "scale": "linear",
            "higher_is": "neutral",
            "ramp": ["#1c1a05", "#45410f", "#76701d", "#a8a033", "#d4ce62", "#f8f6c4"],
            "description": "Homeownership rate: owner-occupied ÷ all occupied housing units (ACS B25003).",
        },
    ),
    "uninsured": (
        lambda r: ratio(r, ["B27010_017", "B27010_033", "B27010_050", "B27010_066"], "B27010_001"),
        {
            "group": "life", "name": "Uninsured", "icon": "l-uninsured", "emoji": "🩺",
            "unit": "share of people without health insurance", "format": "pct", "scale": "linear",
            "higher_is": "bad",
            "ramp": ["#1a0505", "#4a0f0f", "#80201a", "#b8452b", "#e07b54", "#f9c9a8"],
            "description": "Share of the civilian noninstitutionalized population with no health insurance "
            "coverage (ACS B27010, the four 'no coverage' lines across age groups ÷ line 1).",
        },
    ),
}

# Output key → lens id (_COUNTY_LENSES); the lens supplies the formula and metadata.
METRICS = {
    "income": "income", "home_value": "home", "poverty": "poverty", "median_age": "age",
    "foreign_born": "foreign_born", "bachelors": "bachelors", "broadband": "broadband",
    "commute": "commute", "homeownership": "homeownership", "uninsured": "uninsured",
}
LAND = {  # output key → (world pct key, label, description)
    "forest": ("forest", "Forest", "Share of the county's land covered by forest (NLCD 41–43)"),
    "crop": ("crop", "Cropland", "Share of the county's land in cultivated crops (NLCD 82)"),
    "pasture": ("pasture", "Pasture", "Share of the county's land in pasture or hay (NLCD 81)"),
    "developed": ("developed", "Built-up", "Share of the county's land developed at low, medium or high intensity (NLCD 22–24)"),
}
LAND_NOTE = (", averaged over the hex samples that fall in the county (each hex's share counted once per sample). "
             "Null for small counties that no sample hits.")


def _field(key, label, fmt, unit, higher_is, source, description):
    return {"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher_is,
            "source": source, "description": description}


def _county_text(desc: str) -> str:
    """A lens description reworded for a single county (drop the hex-weighting remarks)."""
    desc = desc.replace(" of the counties in each hex", "").replace(", weighted by population", "")
    return re.sub(r" A hex [^.]*\.", "", desc)


def fields() -> list[dict]:
    out = [
        _field("geoid", "FIPS", "text", None, "neutral", "census_gazetteer", "5-digit county FIPS code (state + county)."),
        _field("name", "County", "text", None, "neutral", "census_gazetteer", "County or county-equivalent name."),
        _field("state", "State", "text", None, "neutral", "census_gazetteer", "State postal abbreviation."),
        _field("population", "Population", "int", "people", "neutral", "acs_5yr", "Total population (ACS B01003)."),
        _field("land_km2", "Land area", "km2", "km²", "neutral", "census_gazetteer", "Land area (Census Gazetteer ALAND)."),
        _field("density", "Density", "float", "people / km²", "neutral", "acs_5yr",
               "Residents per km² of land: ACS population ÷ Gazetteer land area."),
    ]
    for key, lid in METRICS.items():
        meta = _COUNTY_LENSES[lid][1]
        out.append(_field(key, meta["name"], meta["format"], meta["unit"], meta["higher_is"], "acs_5yr",
                          _county_text(meta["description"])))
    for key, (_, label, desc) in LAND.items():
        out.append(_field(key, label, "pct", "share of land", "neutral", "nlcd", desc + LAND_NOTE))
    out.append(_field("cbsa", "Metro area", "text", None, "neutral", "cbsa_delineation",
                      "cities.json id of the metro or micro area the county belongs to (OMB delineation); "
                      "null if none, or if that area is too small for ACS 1-year data."))
    out.append(_field("cell", "Map hex", "int", None, "neutral", "census_gazetteer",
                      "A representative US land hex: the one nearest the county's Gazetteer centre point (in its own "
                      "state where possible). Lets a county smaller than a hex still be found on the map."))
    return out


def _round(v, fmt):
    if v is None:
        return None
    if fmt == "pct":
        return round(v, 4)
    return round(v, 1) if abs(v) < 1000 else round(v)


def build() -> None:
    world = load_interim("_world")
    gaz = load_interim("census_gazetteer")["counties"]
    acs_payload = load_interim_payload("acs_5yr")
    acs = acs_payload["data"]["geos"]
    deline = load_interim("cbsa_delineation")
    city_ids = {c["id"] for c in json.loads((WEB_DATA / "cities.json").read_text())}
    cbsa_of = {g: code for code, geoids in deline["counties"].items() if code in city_ids for g in geoids}
    pct, cover = world.get("pct"), world.get("cover")
    proj, grid, owner = MapProjection(**world["projection"]), HexGrid(**world["grid"]), world["owner"]
    state_idx = {fips: k for k, fips in enumerate(world["states"])}

    def rep_cell(geoid, g):
        if g.get("lon") is None or g.get("lat") is None:
            return None
        x, y = proj(g["lon"], g["lat"])
        c = nearest_land(grid, owner, max(grid.cell_at(x, y), 0), x, y, state_idx.get(geoid[:2], -9))
        return c if c >= 0 else None

    # Land shares: sum each sample's hex share, per county.
    land_sum = [Counter() for _ in world["counties"]]
    land_n = Counter()
    if pct and cover:
        for cell, s in enumerate(world["county_samples"]):
            if not s or not cover[cell] or world["owner"][cell] < 0:
                continue
            for k in s:
                if k < 0:
                    continue
                land_n[k] += 1
                for key, (pk, _, _) in LAND.items():
                    land_sum[k][key] += pct[pk][cell]

    fs = fields()
    columns = [f["key"] for f in fs]
    fmt = {f["key"]: f["format"] for f in fs}
    rows, no_acs = [], []
    for k, geoid in enumerate(world["counties"]):
        g = gaz.get(geoid, {})
        rec = acs.get("0500000US" + geoid, {})
        pop = rec.get("B01003_001")
        if pop is None:
            no_acs.append(geoid)
        area = g.get("aland_km2")
        row = {
            "geoid": geoid, "name": g.get("name"), "state": g.get("usps"),
            "population": round(pop) if pop is not None else None,
            "land_km2": round(area, 1) if area else None,
            "density": round(pop / area, 1) if pop is not None and area else None,
            **{key: _round(_COUNTY_LENSES[lid][0](rec), fmt[key]) if pop is not None else None for key, lid in METRICS.items()},
            **{key: (round(land_sum[k][key] / land_n[k] / 100, 4) if land_n[k] else None) for key in LAND},
            "cbsa": cbsa_of.get(geoid),
            "cell": rep_cell(geoid, g),
        }
        rows.append([row[c] for c in columns])

    write_web("counties.json", {"vintage": acs_payload["vintage"], "fields": fs, "columns": columns, "rows": rows})
    in_cbsa = sum(1 for r in rows if r[columns.index("cbsa")])
    print(f"    {len(rows)} counties, {in_cbsa} in a cities.json CBSA, {sum(1 for k in range(len(rows)) if not land_n[k])} without land shares"
          + (f"; no ACS row for {', '.join(no_acs[:5])}" if no_acs else ""))
