# Data contracts (v3)

The pipeline (Python) and the browser (web/js) agree on these files in `web/data/`. Change a contract here first, then on
both sides. v3 is the Germany map of A1 (profile `de`); v2 was the US map.

* **Map km**: all coordinates are km in the plane of **EPSG:3035** (ETRS89 / LAEA Europe, `pipeline/core/geo.py`
  `LAEA`, wrapped by `MapProjection`), shifted so the origin is top-left, y **down**:
  `x = E/1000 - min_x + margin`, `y = max_y - N/1000 + margin` (world.json `projection`). Census-grid centres given in
  EPSG:3035 metres map with `MapProjection.from_native(x_m / 1000, y_m / 1000)`.
* **Grid**: per-cell arrays have length `grid.cols * grid.rows`, with index `row * cols + col` (pointy-top, odd-r layout,
  see `pipeline/core/hexgrid.py` ⇄ `web/js/hex.js`). The hex radius comes from the profile (`de`: 8 km).
* **Money is euros** (format and unit `eur`; values in EUR, not thousands or millions, unless a key says otherwise).
* **Areas are NUTS 2024** (`pipeline/core/nuts.py`): `fips` = NUTS 1 code (`DE1`), `abbr` = ISO 3166-2 code without the
  country part (`BW`), `geoid` = NUTS 3 code (`DE111`), `cbsa` and a city `id` = Eurostat metro code (`DE001MC`) or a
  NUTS 3 code (county banner, `DE112`), `state` in sites = the abbr. The field names `fips`, `geoid` and `cbsa` stay from
  v2 and are reinterpreted (Entwurf §6.3); renaming them is not part of A1.
* **Profile**: the area, scale, thresholds and the list of switched-off modules come from `pipeline/core/profile.py`;
  the part the browser needs is published as world.json `profile`. The browser reads profile values only there.
* `null` always means "no data". Never write `0` as a stand-in for "unknown". All texts written to `web/data` are German.

**Formerly provisional sections (Befund F12).** Package P2c wrote this document before the builders were ported and
marked such sections *vorläufig bis Paket X*. All packages named there are merged; P10d removed the eleven markers and
brought the sections it touched to the built files. P11 reconciles the remaining details with the built files.

## Pipeline conventions

* **Profile and switch-off list.** The profile is chosen with the environment variable `EUCIV_PROFILE` or
  `python -m pipeline … --profile de` (default `de`). Modules named in `profile.disabled` (`cityView`, `advisors`,
  `citizens`, `districts`, `military`, `trade`, `disasters`, `wonders`) and sources named in `profile.disabled_sources`
  (the 26 US sources: `acs`, `bea_gdp`, `bls_qcew`, `cbsa_delineation`, … `usrc_2020`) are skipped by discovery
  **before they are imported**; their code, tests and contract sections stay (tests are skipped, not deleted). The web
  reads `world.json.profile.disabled` for the same list. Area filter: a code belongs to the map when
  `profile.get().in_area(code)` (`de`: prefix `DE`).
* **Sources** (`pipeline/sources/*.py`) are discovered automatically: any `Source` subclass with `info = SourceInfo(...)`.
  `process()` returns a dict. It may include `"vintage"` (a German text) and `"_files"` (list of raw-file paths relative
  to `data/raw/<id>/` that this processing actually used; the Almanac cites only those). Codes in interims are NUTS
  2024; only regions with `in_area(code)` are kept unless the format says otherwise. 2021 codes are translated with
  `nuts.to_2024` / `nuts.codes_to_2024`, for **identifiers only** (memberships, keys), never for values.
* **Interim formats** of the new sources (`gisco_nuts`, `gisco_countries`, `natural_earth`, `etopo`, `worldcover`,
  `nuts_stats`, `eurostat_metro`, `eurostat_lau`, `geonames`, `gisco_urau`, `zensus_grid`, the power-plant sources,
  `breitband`, `vgrdl`, `ports_eu`, `airports_eu`) and of `_world` are specified in
  `docs/superpowers/plans/2026-11-26-a1/00-uebersicht.md` §5.7–§5.8 and are not repeated here. The US interims (`acs_1yr`,
  `acs_5yr`, …) are described in the v2 version of this file (git history); their sources are switched off. The BA
  source `ba_beschaeftigte` (00-uebersicht §5.7 Nr. 17) does **not exist in A1**: the feasibility test M3 failed and
  package P4f did not run. The power-plant interims are `mastr` and `opsd`; `wri_gppd` is not used.
* **German numbers.** Texts with a decimal comma (`1.234,56`) are parsed with `pipeline.core.denum`
  (`parse_de_number`, `parse_de_int`), never with `float()`. Secret or missing marks (`–`, `.`, `x`, `/`, `KLAMMERN`,
  values in brackets) become `null`; an unknown format raises, so a format change is noticed.
* **Builders** (`pipeline/build/*.py`) are discovered automatically: a module with `REQUIRES`, `PRODUCES` and `build()`.
  They run in dependency order. Interims made by builders start with `_`. Helpers without `build()` (e.g. `yields.py`) are fine.
* The **`_world` interim** (made by `world`) holds: `grid`, `projection` (`MapProjection.to_dict()`), `owner`, `county`,
  `county_samples` (7 county indices per land cell of the area, `[]` for other cells; sample 0 = centre), `states`
  (NUTS 1 codes, sorted, same order as world.json states), `state_abbr` (ISO abbrs, parallel to `states`), `counties`
  (NUTS 3 codes, sorted), `water`, `cover`, `pct` (same as world.json). Builders that need to know whether a cell is land
  of the area must use `owner[cell] >= 0`.
* Python is **standard library only**. Downloads go through `Source.download()` (or `Source.download_prefix()` for the
  leading block of a big sorted file), which cache them and record provenance in `data/raw/<id>/manifest.json`;
  `Source.discard(rel_path)` forgets a cached file that turned out to be bad. All three wrap `core.fetch`. No source
  may need a login, an API key or a form.
* Under `--offline` (`core.fetch.OFFLINE`, `Source.offline`) sources skip discovery requests and use the newest complete
  cached data; a download of a file that is not cached raises `OfflineError`.
* **`pipeline check`** validates the files below (exit code 1 on any FAIL; WARN thresholds are constants at the top of
  `pipeline/check.py`). v3 rules beyond the shapes described per file: every world.json `geoid` is in the `gisco_nuts`
  interim and that interim is NUTS 2024 (FAIL; a missing interim is a NOTE); the density lens conserves the `nuts_stats`
  population of the map's counties (a missing `nuts_stats` is a NOTE); exactly one city has `capital: true` and its `id`
  is `profile.capital` (WARN otherwise); the share of
  land cells with a null lens value WARNs above `LENS_NULL_WARN` (5 %) only for nulls that the lens's coverage threshold
  does not explain (cells whose county is below `coverage.threshold`, i.e. in `coverage.counties_null`); explained nulls
  above 5 % are a NOTE with the numbers (P10d; `de` vacancy: 10,1 %, all 218 cells in the 28 counties below the
  threshold); string **values** of every loaded file are scanned for leftover US terms
  (county, ACS, BEA, Interstate, CBSA, FIPS, Census, EIA, USACE, FAA, U.S., United States, lower 48; whole words, any
  case) and each file with hits is a WARN "US-Restbegriffe in <file>". JSON keys are never scanned, nor values under
  `key` and `columns` (field names such as `cbsa` in counties.json `columns` and `fields[].key`).
* **Builder checks.** Any module in `pipeline/build/` may define `check(web_dir: Path) -> list[(level, message)]`, level one
  of `PASS`, `NOTE`, `WARN`, `FAIL`. `pipeline check` discovers and runs them after its own checks (section "builder
  checks", each line prefixed with the module name), so a new builder never edits `pipeline/check.py`. Rules: read only
  `web_dir` (tests point it at a tiny synthetic dataset); report a **missing output as a NOTE** (never WARN/FAIL: the unit
  tests run every discovered check against a dataset without your files); a check that raises is reported as a FAIL.
  Validate your file's shape against this document (keys, types, null rules, cell ranges against world.json) and add a
  short data-quality summary (counts, coverage) as PASS/NOTE lines. Checks of switched-off modules are not run.
  Builder-specific v3 checks live there: every county belongs to exactly one city and the city positions without a
  place match (`cities`, P5b), the relief calibration points (`world`, P3d), the power-plant `vintage` (`resources`, P8b),
  a NOTE per lens dropped because its source is missing (`lenses`, P6a).

## Profile (`pipeline/core/profile.py`)

The profile is the source of every area-dependent value; this table is its reference (00-uebersicht §5.1 is superseded
where it differs, see the orchestrator's addendum there). Values of `de` as built in P10d; derived values in brackets.

| Field | `de` | Meaning |
|---|---|---|
| `id`, `country`, `nuts_version` | `"de"`, `"DE"`, 2024 | profile id, NUTS country prefix (`in_area`), NUTS version |
| `radius_km` | 8.0 | hex radius R (world.json `grid.radius`) |
| `margin_factor` | 20.0 | map margin = factor · R (`margin_km` 160) |
| `grid_anchor_km` | (3871.6162664362396, 3710.094456892732) | projection-plane point (km, y up) of an even-row hex centre; the hex grid snaps to it (P10d, see world.json) |
| `projection`, `projection_epsg`, `projection_params` | `"laea"`, 3035, ETRS89-LAEA | the map plane (`MapProjection`) |
| `bbox_lonlat` | (2.0, 45.0, 19.0, 57.0) | source window: every raster/vector source is cut to it |
| `country_bbox_lonlat` | (5.866, 47.270, 15.042, 55.059) | outermost points of the country (Selfkant, Haldenwanger Eck, Neißeaue, List auf Sylt); with the margin they give the WorldCover fetch window (`sources/worldcover.window`); `None` = `bbox_lonlat` (P10d, was `COUNTRY_BBOX` in code) |
| `gisco_scale` | `"03M"` | GISCO scale of the Land, county and foreign outlines (1:3 Mio.; P10c) |
| `etopo_stride`, `coast_depth_m`, `relief`, `urban_min_pct`, `river_max_rank` | 1, −20.0, `Relief(...)`, 20, 10 | relief and water rules of world.json (calibrated by P3d) |
| `capital` | `"DE001MC"` | city id of the national capital (`capital: true`) |
| `state_capitals` | 16 × (NUTS 3, town) | the Landeshauptstädte, checked against eurostat_lau; cities.json `state_capital` (P10d) |
| `plant_min_mw` | hydro 100, coal 500, gas 500, oil 500, pumped_storage 300 | single-plant thresholds (MW) |
| `cluster_min_base_mw` | wind 800, solar 900, wind_offshore 1000, battery 400, geothermal 100, biomass 500 | bundle thresholds at R = 25 km (`cluster_min_mw` = base · (R/25)²: 82, 92, 102, 41, 10, 51) |
| `cluster_state_min_mw` | wind 1000, solar 1000 | a Land with at least this much power with coordinates of the type should show a symbol of it (resources check WARN; P10d) |
| `airport_classes` | L 10 Mio., M 2 Mio., S 200,000, N 1 | airport classes by passengers |
| `county_banners`, `lenses` | true, 22 lens ids | city mode (metros + county banners), active lenses |
| `disabled`, `disabled_sources` | 8 modules, 26 US sources | switched-off modules and sources |
| `terms`, `art`, `web` | see world.json `profile` | the part the browser reads (`web_dict()`; `web.port_tiers_t` [30 Mio., 5 Mio.] t) |
| `calibration_relief`, `calibration_urban`, `lowland_states` | 6 points, 5 cities, 6 Länder | check points of `world.check()` |

Removed in P10d: `offshore_reach_km` and the property `offshore_rings` (unused since P8b).

## world.json

Built by P3c, calibrated by P3d; grid position anchored by P10d.

```jsonc
{
  "version": 3,
  "grid": {"radius": 8, "cols": 71, "rows": 100},         // radius = profile radius_km; cols/rows from the area + margin
  "width": 960.7, "height": 1186.0, "margin": 160,       // map km; margin = profile margin_km (20·R since P10c)
  "projection": {"min_x": 4031.6, "max_y": 3550.1, "margin": 160, "kind": "laea", "epsg": 3035,
                 "params": {"lat0": 52.0, "lon0": 10.0, "false_easting": 4321000.0, "false_northing": 3210000.0,
                            "a": 6378137.0, "inv_f": 298.257222101}},   // = MapProjection.to_dict(); MapProjection(**p) restores it
  "profile": {"id": "de", "radius": 8.0,
              "disabled": ["cityView", "advisors", "citizens", "districts", "military", "trade", "disasters", "wonders"],
              "terms": {"l1": "Bundesland", "l1s": "Bundesländer", "l3": "Kreis", "l3s": "Kreise", "metro": "Metropolregion",
                        "metros": "Metropolregionen", "nation": "Deutschland", "code": "NUTS"},
              "art": {"us_regions": false},
              "web": {"max_rpx": 150, "portrait_zoom": 1.3, "focus_city_min_rpx": 20, "focus_state_max_rpx": 55,
                      "port_tiers_t": [30000000, 5000000],
                      "city": {"dot": [[9, null], [18, 200000], [26, 50000]], "tile_visible": [[6, 1000000], [9, 150000]],
                               "class_min": {"town": 30000, "city": 400000, "metropolis": 1500000, "megalopolis": 5000000},
                               "spill_min_pop": 1000000, "spill_div": 6, "landkreis_weight": 0.2},
                      "banner": {"pop_floor": [[8, 240000], [14, 100000], [24, 45000]], "yields_rpx": 24, "compact_rpx": 8,
                                 "budget": {"min": 6, "per_area": 0.38,
                                            "plate_area": {"compact": 8500, "full": 12400}}}}},   // = Profile.web_dict(); see below
  "owner":  [int],   // -1 water, -2 foreign land (neighbouring countries, gisco_countries), >=0 index into states
  "county": [int],   // index into counties, -1 if none
  "elev":   [int],   // metres. Land: mean of land samples only. Water: mean of the hex's ETOPO samples below sea
                     // level (its depth, <= 0); lakes: min(mean, 0); -4000 where ETOPO has no samples
  "elev_max": [int], // optional: metres, the highest land sample in the hex (0 for water); the art uses it for snow
  "water":  [int],   // 0 land, 1 sea, 2 coast (next to land or shallower than profile coast_depth_m, de: -20 m), 3 lake
  "relief": [int],   // 0 flat, 1 hills, 2 mountains, 3 peaks (alpine). 0 for water. Thresholds and the valley-floor
                     // easing come from profile.relief (calibrated by P3d)
  "cover":  [int],   // land-cover id (see tables.cover). 0 = unknown/none (water, cells without WorldCover samples)
  "pct": {           // share of the cell's land samples, 0..100 ints (land cells of the area; 0 elsewhere)
    "forest": [int], "crop": [int], "pasture": [int], "grass": [int], "shrub": [int],
    "wetland": [int], "developed": [int]
  },
  "tables": {
    "water":  [{"id": 0, "name": "Land"}, {"id": 1, "name": "Meer", "color": "#1b4266", "rule": "..."}, ...],
    "relief": [{"id": 0, "name": "Flach", "rule": "..."}, ...],
    "cover":  [{"id": 3, "key": "forest_mixed", "name": "Wald", "color": "#4f7a35", "worldcover": [10], "rule": "..."}, ...]
  },
  "states":   [{"fips": "DE1", "abbr": "BW", "name": "Baden-Württemberg"}],   // 16, NUTS order DE1 … DEG
  "counties": [{"geoid": "DE111", "name": "Stuttgart, Stadtkreis"}],          // 400 NUTS 3 regions (2024), sorted
  "rivers":   [{"name": "Rhein", "rank": 1, "pts": [x0, y0, x1, y1, ...]}]   // clipped to the map; no lake centerlines
}
```

(The numbers in `grid`, `width`, `height` and `projection` above only show the shape; they are those of the built
`de` map: 71 × 100 = 7,100 hexes, 2,152 of them own land.)

**Grid position (P10d).** The centre of hex (0, 0) is the map origin, in the projection plane at
`(projection.min_x − margin, projection.max_y + margin)`. It lies on the lattice of the profile field `grid_anchor_km`
(a point of the projection plane in km, y up, where an even-row hex centre sits) shifted by whole columns (√3·R) and
double rows (3·R): `min_x`/`max_y` are the corner of the profile's Länder box moved outward until the origin is on that
lattice, so the left and top margins are at least `margin` and less than one column or two rows more; right and bottom
are `margin`. A different `margin_factor` therefore only adds or removes whole rows and columns; the hexes over the area
keep their place, owner, county, cover and relief (measured for 16·R and 24·R against 20·R). The anchor of `de` is the
origin the 160 km margin gave in P10c, so the map is unchanged. `grid_anchor_km` is not in world.json (the browser does
not need it).

**`profile.web.city` and `profile.web.banner`** (P10b; read by `web/js/render/art/city.js` and `render/banners.js`;
`world.js requireProfile` checks every key and its type, a missing key stops the app). Zoom is `Rpx`, the hex radius in
css px; a *step list* `[[Rpx, pop], ...]` has strictly rising `Rpx > 0`, and the first step whose `Rpx` is above the
current zoom applies (past the last step: none). Populations compare with a city's **rank population** `rankPop` =
`population`, times `landkreis_weight` for a county banner of a Landkreis (`county_kind` `"landkreis"`).

| Key | Type, range | Meaning |
|---|---|---|
| `city.dot` | step list, pop > 0 or `null` | under `Rpx` a city whose rank population is under `pop` (`null`: every city) is a dot, not a tile; the first step's `Rpx` is also the national view (bigger dots) |
| `city.tile_visible` | step list, pop > 0 | under `Rpx` a city whose rank population is under `pop` is not drawn |
| `city.class_min` | object `town`, `city`, `metropolis`, `megalopolis`: number > 0 | smallest population of each tile class (below `town`: village); a Landkreis banner is always a village |
| `city.spill_min_pop` | number > 0 | a city whose rank population reaches it spreads tiles into the urban hexes of its `footprint` |
| `city.spill_div` | number > 0 | the k-th spill hex (from 0) is drawn as a town of `population / (spill_div · (k + 1))` |
| `city.landkreis_weight` | number in (0, 1] | rank weight of a Landkreis banner (an area, not a town), so a kreisfreie Stadt ranks before the Landkreis around it |
| `banner.pop_floor` | step list, pop > 0 | under `Rpx` only cities whose rank population reaches `pop` get a banner |
| `banner.yields_rpx` | number > 0 | above it, banners carry the yield row |
| `banner.compact_rpx` | number > 0 | under it, banners use the compact plate |
| `banner.budget.min`, `banner.budget.per_area` | numbers > 0 | banners per view = `round(min + per_area · land / plate)`: `land` = css px² of the map's own land hexes (owner ≥ 0) with their centre on screen, `plate` = `budget.plate_area`. Cities are taken in rank order; one that fits at none of its six spots (above, below, slid left or right; one placed plate may move to another of its spots) is skipped; the choice ends at the budget |
| `banner.budget.plate_area.compact`, `.full` | numbers > 0 | css px² of one compact or full plate with its share of room around it (`de`: 170×50 = 8,500 and 200×62 = 12,400; P10d moved them from `render/banners.js` into the profile) |

**`profile.web.port_tiers_t`** (`[big, medium]`, t of annual handling, two numbers > 0, descending; checked by `world.js
requireProfile` like the keys above, P10d): a port with `tons` from `big` up is drawn as a big port, from `medium` up as a
medium one, else small. `de`: `[30000000, 5000000]`, measured in P10d: 3 big (Hamburg, Bremerhaven, Wilhelmshaven), 5
medium, 24 small of the 32 mapped ports (`[50 Mio., 10 Mio.]` gave 1/3/28).

Cover ids (fixed, unchanged from v2): 0 none · 1 forest_deciduous · 2 forest_evergreen · 3 forest_mixed · 4 scrub ·
5 grassland · 6 pasture · 7 cropland · 8 wetland · 9 urban · 10 barren · 11 ice. Every entry with `id > 0` lists its
source class codes in `worldcover` (v2: `nlcd`). ESA WorldCover 2021 classes map to cover ids as follows (Entwurf §6.7):

| WorldCover | cover id |
|---|---|
| 10 tree cover | 3 `forest_mixed` (WorldCover does not split deciduous and evergreen: ids 1 and 2 stay unused) |
| 20 shrubland | 4 `scrub` |
| 30 grassland | 6 `pasture` (in Germany mostly managed grassland) |
| 40 cropland | 7 `cropland` |
| 50 built-up | 9 `urban`; also `pct.developed` |
| 60 bare / sparse vegetation | 10 `barren` |
| 70 snow and ice | 11 `ice` |
| 80 permanent water | ignored (as NLCD 11 was) |
| 90 herbaceous wetland, 95 mangroves | 8 `wetland` |
| 100 moss and lichen | 5 `grassland` |

Dominant cover per cell = the largest group among its land samples (sample spacing `profile.raster_step_km` = R/12). A
cell is **urban** if WorldCover 50 is ≥ `profile.urban_min_pct` (`de`: 20) % of its land samples. The table above is the
one in use (`worldcover` holds WorldCover codes); CORINE is not used.

## cities.json

A list sorted by population, descending. Two kinds of city (Entwurf §6.6), so that every county belongs to exactly one
city:

* **Metro regions** (Eurostat metropolitan regions, `eurostat_metro`): `id` = metro code (`DE001MC`, `DE032M`),
  `metro: true`, `counties` = the member NUTS 3 regions, translated to 2024.
* **County banners** for every county outside a metro region: `id` = its NUTS 3 code, `metro: false`,
  `counties: [own code]`, `place` = its largest municipality (`eurostat_lau`, by population; the position),
  `county_name`/`county_kind` = the county (see below), `name` and `full` by the naming rule below.

**Names** (P5b, Korrekturrunde 1). `place` (every city) = display name of the largest municipality of the member
counties (LAU name before the first comma, e.g. „Stuttgart, Landeshauptstadt“ → „Stuttgart“; a Sorbian second name
after „/“ is dropped when GeoNames knows the place by the first part). `county_name` (county banners; `null` for
metros) = the GISCO county name without „, Kreisfreie Stadt“, „, Stadtkreis“, „, Landkreis“, „ (DE)“; a kreisfreie
Stadt with exactly one municipality takes that municipality's LAU name instead (the official spelling; GISCO writes
„Weiden i. d. Opf“), with the same „/“ rule (`cities.county_display_name`, P10d; counties.json uses the same rule).
**One spelling** (P10d): every `name`, `place`, `county_name` and `full` puts a space after each abbreviation point
before a letter (`cities.spell`: „Weiden i.d.OPf.“ → „Weiden i. d. OPf.“, „Dillingen a.d. Donau“ → „Dillingen a. d.
Donau“). `county_kind`
(county banners; `null` for metros) = `"kreisfrei"` (GISCO suffix „Kreisfreie Stadt“/„Stadtkreis“; equals „one
municipality“ in `eurostat_lau`) or `"landkreis"`. `name` (the banner text): metro = the Eurostat metro name; kreisfrei
= `place`; landkreis = `county_name`, prefixed „Lkr. “ when another city already carries that name (e.g. „Lkr. Passau“
next to „Passau“); names that already carry a genus („Rhein-Sieg-Kreis“, „Region Hannover“, „Landkreis Rostock“) stay
as they are. A bracket suffix at the end of `name` („Oldenburg (Oldenburg)“, „Nienburg (Weser)“, „Kempten (Allgäu)“,
„Lindau (Bodensee)“) is dropped when the stem (`cities.base_name`) stays unique among all cities, else it stays
(„Frankfurt (Oder)“ next to „Frankfurt am Main“); `full` keeps it (P10d: 4 names shortened, 260 names unique). No two
cities share a `name` (builder check FAIL). `full`: metro „<name> (Metropolregion)“, kreisfrei
„Kreisfreie Stadt <county_name>“, landkreis „Landkreis <county_name>“ (or `county_name` alone when it carries a genus).

```jsonc
{
  "id": "DE001MC",                // metro code (^[A-Z]{2}\d{3}MC?$) or NUTS 3 code; nuts.CITY_ID_RE
  "name": "Berlin", "full": "Berlin (Metropolregion)",   // banner DE228: "Lkr. Passau", "Landkreis Passau"
  "place": "Berlin",              // largest municipality of the member counties (banner DE228: "Vilshofen an der Donau")
  "county_name": null, "county_kind": null,   // county banners: "Passau", "landkreis" | "kreisfrei"
  "states": ["BE", "BB"], "metro": true, "capital": true,   // capital: exactly one city, id = profile.capital (DE001MC)
  "state_capital": true,          // bool (P10d): the city is named after a Landeshauptstadt of profile.state_capitals
  "x": 4552.1, "y": 3270.4,       // position of the largest place of the member counties (map km)
  "place_source": "geonames",     // "geonames" | "urau" | "kreismitte" (no place match: the county centre; counted as NOTE)
  "cell": 4567,                   // land cell (owner >= 0), unique per city where possible; banners anchor here
  "population": 3897145,          // nuts_stats, 1 January of nation.json year (sum of member counties)
  "employed": 2100000,            // persons in employment at the place of work (Eurostat), employment_year
  "employment_year": 2023,
  "sv_employed": null,            // always null in A1 (see below); a later source can fill it
  "sv_year": null,                // always null in A1
  "sv_jobs": null,                // always null in A1; shape when filled: {"J", "M", "R": int|null}
  "derived": ["industry_other"],  // jobs groups completed via an exact NACE identity ("abgeleitet" in the UI), or null
  "yields": {"food": 15523, "production": 259252, "gold": 2.1e11, "science": null, "culture": null},  // science/culture:
                                  // null for every city and county in A1; any other yield may be null too
  "jobs": {"agriculture": 4000, "manufacturing": 110000, "industry_other": 30000, "construction": 90000,
           "trade_transport_ict": 600000, "finance_business": 500000, "public_other": 760000},   // persons, int|null
  "median_income": null, "median_rent": null, "home_value": null, "unemployment": null, "rent_burden": null,  // null in A1
  "gdp": 2.1e11, "gdp_year": 2023,                       // EUR at market prices (Eurostat nama_10r_3gdp), or null
  "gdp_by_industry": null, "gdp_undisclosed": null, "gdp_estimated": null,   // null in A1 (gross value added: A2)
  "growth": null, "growth_years": null,                  // null in A1 (no population-estimate series yet)
  "counties": ["DE300", "..."],                  // member NUTS 3 codes (2024), sorted
  "footprint": [3721, 3722, 3845, "..."],                 // land cells of the city, sorted (see below)
  "pop_series": null,                                     // null in A1
  "ranks": {"population": 1, "gdp": 1, "gdp_per_capita": 12, "growth": null,
            "food": 1, "production": 1, "gold": 1, "science": null, "culture": null},   // 1 = top; null if value null
  "peers": ["DE038M", "..."]                    // ids of the 5 cities closest in population
}
```

(The figures above only show the shape.)

* **`state_capital`** (bool, every city; P10d). The profile lists the 16 Landeshauptstädte as `state_capitals`
  (NUTS 3 code of the county the town lies in, town name; one per Land). `cities.py` checks each against `eurostat_lau`
  (exactly one municipality of that name in that county, else the build stops) and sets `state_capital` on the city
  whose counties contain that county and whose `name` has the same stem: a metro region carries it when the town it is
  named after is the capital. `de`: 15 cities (Potsdam lies in the metro region Berlin, which is named after Berlin).
  The city panel and the hex tooltip add „Landeshauptstadt“ (`t("panel.stateCapital")`). The builder check fails on a
  missing or non-boolean value and notes the cities.
* **Economic fields**: a city is the exact sum of its member counties' `nuts_stats` records, like
  `sum_counties` in v2; a city is null for a value as soon as one member county is null (no estimate). `jobs` is a
  partition of NACE TOTAL with the seven keys `agriculture` A, `manufacturing` C, `industry_other` B-E − C,
  `construction` F, `trade_transport_ict` G-J, `finance_business` K-N, `public_other` O-U (00-uebersicht §5.9). A
  suppressed group is only completed through an exact identity with exactly one unknown term (e.g. B-E = TOTAL − A − F −
  G-J − K-N − O-U) and is then listed in `derived`; otherwise it stays null. Eurostat counts at the place of work (ACS
  counted residents); the texts say so, especially for kreisfreie Städte.
* **`sv_employed`, `sv_year`, `sv_jobs`** (employees subject to social insurance at the place of work, the BA reference
  year, BA employees by NACE section J, M, R): the keys are part of v3 on every level (cities, states, `nation.nation`;
  00-uebersicht §5.10.2) but are **always `null` in A1**, because there is no BA source (M3 failed). A later source can
  fill them without a contract change; until then nothing divides by them.
* **`footprint`**: the hexes that make up the city on the map. A land cell (`owner >= 0`) belongs to a city when at least
  4 of its 7 county samples (`_world.county_samples`) fall in the city's member counties. The city's own `cell` is always
  included, so `footprint` is never empty. A cell is in at most one footprint by the majority rule, but a city's own
  `cell` may also sit in a bigger neighbour's footprint.
* **`ranks`**: rank among all cities in cities.json (metro regions and county banners), 1 = highest, for `population`,
  `gdp`, `gdp_per_capita` (`gdp / population`), `growth` (null in A1) and each yield key. `null` where the value is null;
  non-null ranks are a permutation of 1..N, ties broken by population.
* **`peers`**: the 5 other cities whose population is closest to this one's, by ratio (|log(p / q)|), nearest first.

**Growth** (cities, states and `nation.nation`): `growth = population(end) / population(start) - 1`, a fraction, over
`growth_years = [start, end]`, where `end` equals nation.json `year`; `|growth| > 25%` is nulled. In A1 there is no
population series, so `growth` and `growth_years` are **null everywhere** (`yields.py` writes `null`; the helper
`pipeline/build/growth.py` has no caller in the profile `de`, a later package can wire it in with `demo_r_pjanaggr3`).
`check` still fails if rows disagree on `growth_years`, if it
does not end at nation.json `year`, or if a state or the nation has no rate while `growth_years` is set.

## states.json

A list of the 16 Länder in the same order as world.json `states` (NUTS order DE1 … DEG), each with the same economic
fields as a city (`population`, `employed`, `employment_year`, `sv_employed`, `sv_year`, `sv_jobs`, `derived`, `yields`,
`jobs`, the null medians, `gdp`, `gdp_year`, `growth`/`growth_years`, …) plus `fips` (NUTS 1), `abbr` (ISO), `name`,
`ranks: {yieldKey: 1..16}` (1 = largest), and `label: {x, y, angle, size}` (null for a state without hexes). The economic
values are the Eurostat NUTS 1 rows, not sums of cities (`sv_*` null as for cities; `science` and `culture` from
Eurostat, see nation.json). `label` is an optional suggested anchor
for the big state name: `angle` in degrees clockwise, `size` a suggested font height in map km, clamped to
`profile.label_km` (0.56·R … 4.4·R = 4.48 … 35.2 km at R = 8). The minimum can exceed very small states (Bremen,
Hamburg, Berlin), so the frontend should still clamp or hide those labels.

Also, per state:

```jsonc
"land": {"forest": 0.312, "crop": 0.304, "pasture": 0.151, "grass": 0.01, "shrub": 0.005, "wetland": 0.006,
         "developed": 0.084},   // or null (no hexes with land-cover samples)
"energy": {"unit": "MW", "total": 15307,
           "by_type": {"hydro": 656, "coal_plant": 5488, "gas_plant": 991, "wind": 2308, "solar": 2692,
                       "wind_offshore": 0, "...": 0},
           "plants": {"hydro": 90, "coal_plant": 8, "wind": 494, "...": 0},   // Baden-Württemberg, built data
           "note": "Leistung der Anlagen mit veröffentlichter Koordinate in diesem Land … nicht der Kraftwerksbestand …"}
```

* **`land`**: land-cover shares as **0..1 fractions**: the mean of world.json `pct` over the state's cells
  (`owner == index`) that have land-cover samples (`cover > 0`). Keys are world.json `pct` keys. `null` for a state
  without such cells.
* **`energy`** (Korrekturrunde 1 of P10d, decision of the orchestrator): per resource type with unit `MW` (every type
  of resources.json `types` appears) the power and number of the **plants with a published coordinate in this Land**,
  taken from resources.json `types[].mapped.by_state[<fips>]`; `plants` = their number per type. It does **not** depend
  on the symbol thresholds (before: only the symbols, so Bremen fell to 0 MW when the wind threshold rose). Still **not**
  the Land's generating capacity: plants without a published coordinate are missing (MaStR from 1 MW per location),
  coal, gas and oil are OPSD 2020, offshore wind belongs to no Land (`wind_offshore` is always 0 here); `note` says so for
  the UI, whose panel is titled „Kraftwerke mit veröffentlichtem Standort“. `0` = no such plant. `energy` is `null` if
  resources.json was not built. `resources.check()` fails when `energy` differs from `mapped.by_state` (Land and type,
  whole MW, plant counts); `pipeline check` fails on MW without plants. Built data: Bremen 0 → 1.560 MW (P10c with the old
  symbols: 130), Baden-Württemberg 8.200 → 15.307 MW.

## nation.json

Yield definitions: P5a.

```jsonc
{
  "vintage": "Eurostat, Bevölkerung 1.1.2025, Erwerbstätige 2023", "year": 2025,   // year = population year
  "gdp_vintage": "Eurostat nama_10r_3gdp, 2023",
  "nation": { /* same economic shape as a city: the NUTS 0 row DE; sv_* null */ },
  "yields": [{"key": "food", "icon": "y-food", "emoji": "🌾", "label": "Nahrung", "color": "#7fbf3f",
              "unit": "workers|eur", "description": "...", "industries": ["agriculture"]}],
  "industries": {"agriculture": "Land- und Forstwirtschaft, Fischerei", "...": "..."},   // the 7 jobs keys
  "gdp_industries": {}                                                                    // empty in A1
}
```

Yields (Entwurf §6.5; a yield is a name for a real number, never an apportioned estimate):

| key | definition | unit | source, year |
|---|---|---|---|
| `food` | persons in employment, NACE A | `workers` | `nuts_stats` (`nama_10r_3empers`), 2023 |
| `production` | persons in employment, NACE B-E + F | `workers` | `nuts_stats`, 2023 |
| `gold` | GDP at market prices, EUR (MIO_EUR × 10⁶) | `eur` | `nuts_stats` (`nama_10r_3gdp`), 2023 |
| `science` | persons in employment, NACE J + M_N; **states and nation only**, null for cities and counties | `workers` | `nuts_stats` (NUTS 1/0 rows), 2023 |
| `culture` | persons in employment, NACE R-U; **states and nation only**, null for cities and counties | `workers` | `nuts_stats` (NUTS 1/0 rows), 2023 |

**A1 state:** Eurostat does not publish J, M_N and R-U for German NUTS 3 regions (only A, B-E, C, F, G-J, K-N, O-U),
and there is no BA source in A1 (M3 failed, `ba_beschaeftigte` not built). So `science` and `culture` are **null for
every city** (and every county), and states and the nation take J + M_N and R-U from their complete Eurostat NUTS 1/0
rows. Their shares divide by `employed`, like the other worker yields; the descriptions say openly that the two yields
are missing below Land level. `sv_employed`, `sv_year` and `sv_jobs` stay null (see cities.json). If a later source
(e.g. BA employees J, M, R) fills them, science = J + M and culture = R on all levels, divided by `sv_employed`, and
this table changes then.

## lenses.json

Built by P6a (Eurostat, NUTS 2 and land lenses) and P6b (census grid, broadband and VGR lenses); the 22 lenses are real data.
Produced by `pipeline/build/lenses.py`.

```jsonc
{
  "vintage": "Eurostat 2025, Zensus 2022, WorldCover 2021",
  "groups": [{"id": "people", "name": "Menschen"}, {"id": "prosperity", "name": "Wohlstand"}, {"id": "knowledge", "name": "Wissen"},
             {"id": "life", "name": "Alltag"}, {"id": "land", "name": "Land"}],
  "lenses": [{
    "id": "density", "group": "people", "name": "Bevölkerungsdichte", "icon": "l-people", "emoji": "👥",
    "unit": "Einw. / km²", "format": "int|eur|pct|float|minutes|years|category",   // pct values are 0..1 fractions
    "scale": "log|linear", "domain": [1, 2000],   // 2nd-98th percentile of the hex values, computed at build time
    "ramp": ["#..", "..."], "higher_is": "good|bad|neutral",
    "source": "nuts_stats", "description": "...",
    "resolution": "nuts3",          // required: "hex" | "raster_1km" | "nuts3" | "nuts2" (where the value really comes from)
    "values": [number|null],        // per cell; null on cells outside the area
    "year": 2025,                   // required, int | null (check FAIL when missing, P10d): reference year of the data (see
                                    // below); the text prefix "Datenstand …" in description stays
    "note": "...",                  // required for nuts2 and raster_1km (non-empty); optional otherwise: a short caveat;
                                    // the legend always shows it
    "coverage": {                   // only on raster_1km lenses (P6b), required there
      "threshold": 0.5,             // counties below this coverage have no value (named constant kreiswerte.COVERAGE_MIN)
      "median": 0.9861, "min": 0.7558, "max": 1.0,   // over the counties, fractions 0..1
      "counties_with_value": 400, "counties_null": 0,
      "by_county": {"DE111": 0.9993}   // NUTS-3 code → share of the county's inhabitants (from the raster itself) who live in
    }                                  // cells with a value; also for counties below the threshold (their value is null)
  }],
  "raster_check": {"eurostat_year": 2025, "boundary_scale": "1:3 Mio.", "n": 400, "limit": 0.1, "over_limit": 0,
                   "median": -0.00856, "p5": -0.039361, "p95": 0.017487, "min": -0.09062, "max": 0.056692,
                   "outliers": [{"geoid": "DE272", "name": "Kaufbeuren, Kreisfreie Stadt", "raster": 42007, "eurostat": 46193,
                                 "deviation": -0.09062}]},
                   // optional, with raster lenses: raster population (Zensus 2022) ÷ county population (Eurostat) − 1; the
                   // five largest deviations; boundary_scale = scale of the county outlines (gisco_nuts interim `scale`,
                   // P10d). The note of every raster lens quotes scale and numbers: with over_limit 0 it states the count,
                   // not a defect
  "skipped": {"vacancy": "reason"}     // optional, only when a raster lens was not built because most counties are below the
}                                      // threshold (MIN_COUNTIES_WITH_VALUE in lenses.py); lenses.check() reports a NOTE
```

* **`year`** (every lens, int or null): the reference year of the data as a number. Eurostat lenses: the year of the
  `nuts_stats` group (`years`); when a lens mixes two years (e.g. `tourism`: nights and population) the year of the main
  statistic counts (first group of `YEAR_GROUPS` in `lenses.py`); `age`, `foreign`, `religion`, `homeownership`, `rent`,
  `vacancy`: 2022 (census date 15.05.2022); `broadband`: year of the Breitbandatlas stand (06/2026 → 2026); `income`: year of
  the VGR table; land lenses: 2021 (WorldCover). `null` is allowed where a source names no year.
* **`coverage`** (raster lenses): the census grid hides cells for confidentiality (`KLAMMERN`, `–`), 70 % of the cells for
  the foreigner share, 80 % for vacancy, 37 % for ownership, 5 % for rent, 40 % for religion (a cell with even one secret
  category is dropped whole); these are mostly small cells. County values are therefore weighted means over the open cells
  (population of the cell as the weight; rent: number of rented dwellings), and `coverage.by_county` says for each county
  what share of its raster inhabitants live in cells with a value. Below `threshold` the county value is null. The
  description names the median and range of the coverage; the note holds the caveat (secrecy, weights, cut-off, census date, accuracy of the county borders). Per county, `kreiswerte.extra_values()` also delivers `<lens>_coverage`, `raster_pop` and `raster_ratio` (= raster population ÷ `nuts_stats` population; the deviation is `raster_ratio − 1`) for the counties table of P6c.

* **`resolution`**: `nuts3` = one value per county, spread to hexes with the population weights of the original
  (`lenses.py` county spreading); `nuts2` = a value of the NUTS 2 region inherited by all its counties, with the note
  „Wert der NUTS-2-Region (Regierungsbezirk bzw. Land), für alle ihre Kreise gleich“; `raster_1km` = the Zensus 2022
  1 km grid aggregated to counties by centre-in-polygon in EPSG:3035 (means weighted, e.g. age by population, rent by
  dwellings); its note says that secret cells (`KLAMMERN`, `–`) are missing; `hex` = computed per hex (land cover).
* **Missing source**: when a lens's source interim is missing at build time, the lens and its counties.json column are
  left out and `lenses.check()` reports a NOTE; nothing is estimated instead.
* The lens ids are a contract with the frontend (URLs, icons); where the meaning stays, the v2 id stays (`density`,
  `age`, `broadband`, `homeownership`, `income`, `poverty`, …). The active ids are `profile.lenses`.

The 22 lenses, in this order (00-uebersicht §5.11):

| id | name | group | source (interim) | `resolution` | format | icon |
|---|---|---|---|---|---|---|
| `density` | Bevölkerungsdichte | people | `nuts_stats` | nuts3 | int | `l-people` |
| `pop_change` | Bevölkerungsveränderung | people | `nuts_stats` | nuts3 | float (‰ per year) | `l-people` |
| `age65` | Anteil ab 65 | people | `nuts_stats` | nuts3 | pct | `l-age` |
| `age` | Durchschnittsalter | people | `zensus_grid` | raster_1km | years | `l-age` |
| `foreign` | Ausländeranteil | people | `zensus_grid` | raster_1km | pct | `l-foreign-born` |
| `religion` | Größte Konfession | people | `zensus_grid` | raster_1km | category | `l-faith-tradition` |
| `gdp_per_capita` | BIP je Einwohner | prosperity | `nuts_stats` | nuts3 | eur | `l-income` |
| `income` | Verfügbares Einkommen je Einwohner | prosperity | `vgrdl` | nuts3 | eur | `l-income` |
| `unemployment` | Arbeitslosenquote | prosperity | `nuts_stats` | nuts2 | pct | `l-poverty` |
| `poverty` | Armuts- oder Ausgrenzungsgefährdung | prosperity | `nuts_stats` | nuts2 | pct | `l-poverty` |
| `tertiary` | Tertiärer Abschluss (25–64) | knowledge | `nuts_stats` | nuts2 | pct | `l-degrees` |
| `rd` | F&E-Ausgaben (Anteil am BIP) | knowledge | `nuts_stats` | nuts2 | pct | `l-degrees` |
| `broadband` | Gigabit-Versorgung der Haushalte | knowledge | `breitband` | nuts3 | pct | `l-broadband` |
| `homeownership` | Eigentümerquote | life | `zensus_grid` | raster_1km | pct | `l-homeownership` |
| `rent` | Nettokaltmiete je m² | life | `zensus_grid` | raster_1km | float (€/m²) | `l-home` |
| `vacancy` | Leerstandsquote | life | `zensus_grid` | raster_1km | pct | `l-home` |
| `tourism` | Übernachtungen je Einwohner | life | `nuts_stats` | nuts3 | float | `l-amenities` |
| `life_expectancy` | Lebenserwartung bei Geburt | life | `nuts_stats` | nuts2 | years | `l-uninsured` |
| `forest` | Wald | land | `worldcover` (`pct.forest`) | hex | pct | `l-forest` |
| `cropland` | Acker | land | `worldcover` (`pct.crop`) | hex | pct | `l-farmland` |
| `grassland` | Grünland | land | `worldcover` (`pct.pasture`) | hex | pct | `l-farmland` |
| `developed` | Bebauung | land | `worldcover` (`pct.developed`) | hex | pct | `l-developed` |

Land lenses and county columns (Befund F11): the lens ids are `forest`, `cropland`, `grassland`, `developed`, but the
counties.json land columns keep the v2 names `forest`, `crop`, `pasture`, `developed` (the world.json `pct` keys). In
`pipeline/build/lenses.py` `LENS_DEFS` the field `key` (the county record key) is therefore `crop` for `cropland` and
`pasture` for `grassland`; for every other lens `key` equals the id.

**Categorical lenses** (`"format": "category"`, here `religion`): each value is an integer index into `categories` (or
null); `"categories": [{"id": "catholic", "name": "römisch-katholisch", "color": "#…", "description"?: "…"}]` (≥ 2), `ramp`
= the categories' colours in the same order, `"scale": "linear"`, `"domain": [0, n - 1]` (so the ramp stops land exactly
on the colours). The legend shows swatches (click one to show only it) and tooltips show the category name. `check`
enforces all of this. The `religion` categories follow the census grid theme: `catholic` (römisch-katholisch), `protestant` (evangelisch),
`other` (sonstige/keine); the category names are lower case.

## resources.json

In A1 only power plants (mines, coal production and shale plays are gone).

The plants come from **two sources with different data stands**:

| source | categories | data stand |
|---|---|---|
| `mastr` (Marktstammdatenregister, current) | wind onshore and offshore, solar, hydro, biomass, battery storage, pumped storage | the export date ("Stand JJJJ-MM-TT") |
| `opsd` (Open Power System Data, `conventional_power_plants_DE`) | coal, gas, oil only (MaStR has no coordinates for large conventional plants) | 2020-10-01 |

`wri_gppd` is not used. There is **no nuclear type** (no unit in operation; this deviates from the nine fixed types of
00-uebersicht §5.10.8, which listed `nuclear`).

```jsonc
{
  "vintage": "MaStR, Stand 2026-10-31; OPSD 2020-10-01 (Kohle, Gas, Öl)",   // names every data stand
  "coverage_note": "Je Typ drei Stufen ... Nur shown steht auf der Karte; keine dieser Summen ist ein Gesamtbestand ...",
  "types": [{"id": "gas_plant", "name": "Gaskraftwerk", "category": "energy",
             "emoji": "🔥", "icon": "r-gas-plant", "color": "#e8d44d",
             "unit": "MW", "description": "Kraftwerke ab 500 MW … Stand 2020, seither stillgelegte Blöcke können noch erscheinen",
             "source": "opsd",                       // the source of this category
             "vintage": "OPSD 2020-10-01",            // the data stand of this category (addition to 00 §5.10.8)
             "in_operation": {"mw": 36741.4, "units": 69695, "source": "mastr", "vintage": "MaStR, Stand 2026-10-31", "label": "..."},
             "mapped": {"mw": 23347.3, "plants": 215, "source": "opsd", "vintage": "OPSD, Stand 2020-10-01", "label": "...",
                        "by_state": {"DE1": {"plants": 16, "mw": 990.8}, "...": {}},   // NUTS 1 → plants with coordinate
                        "no_state": null},                   // {"plants", "mw"}: offshore and outside every Land, or null
             "shown": {"sites": 13, "mw": 12231, "label": "..."}}],
  "items": [{"type": "gas_plant", "name": "…", "x": 1234.5, "y": 2345.6, "cell": 4321,
             "value": 1200, "detail": "2 Blöcke, … GmbH",
             "source": "opsd"}]                        // the source of this plant (addition to 00 §5.10.8)
}
```

* **Provenance (addition to 00 §5.10.8):** every type has `source` (sources.json id, as in v2) and `vintage` (the data
  stand of that source, German text); every item has `source` (the source it was taken from). The top-level `vintage`
  names all data stands. **Caveat:** conventional blocks (coal, gas, oil) are as of 2020-10-01, so blocks closed since
  then can still appear and newer ones are missing; the descriptions of these types and the top-level `vintage` say so.
* **Coverage, three stages per type (P8b).** Every type carries three separately named sums, and the top level carries
  `coverage_note`. None of them is a national stock of Germany; only `shown` is on the map:
  * `in_operation` = `{"mw", "units", "source", "vintage", "label"}` (or `null`): all units in operation, federal total,
    from MaStR (`stats.in_operation`), also for coal, gas and oil (their **current** value, to be read next to the 2020
    data of the map). Wind is split at the source: `wind` (onshore) takes `stats.in_operation.wind_onshore`,
    `wind_offshore` takes `stats.in_operation.wind_offshore` (the interim keeps `wind` as their sum), so the
    `in_operation.mw` over all types of one source never counts a unit twice.
  * `mapped` = `{"mw", "plants", "source", "vintage", "label"}` (or `null`): the plants with coordinates that the map is
    built from (MaStR: from 1 MW per location; OPSD: the conventional plants), summed over the source plants whether or
    not they become a symbol. For coal it comes from OPSD 2020 and can exceed `in_operation` (MaStR today); for the
    MaStR types `mapped` <= `in_operation`. `by_state` (NUTS 1 code → `{"plants", "mw"}`, MW rounded to 0.1) splits it by
    Land: the Land whose GISCO outline contains the plant's coordinate, outside every outline the Land of its land cell
    (1 ring, as for the symbols); offshore parks and plants without either go to `no_state` (`null` when there are none),
    never to a Land. Invariant (test and check): Σ `by_state` + `no_state` = `mapped` (plants exactly, MW within rounding).
    states.json `energy` is built from it.
  * `shown` = `{"sites", "mw", "label"}`: the symbols actually on the map (sites above the type's threshold); `mw` equals
    `summary.national[type].value`. Invariant: `shown.mw` <= `mapped.mw`; the rest of `mapped` lies below the threshold.
  The type `description` names the in-operation, mapped and shown power and says that the remainder is below the threshold.
* **Offshore wind is its own type `wind_offshore`** ("Windkraft auf See", own normalisation, own sums; `wind` is onshore
  only). A park stands on **its own water hex**: for this type (and only this type) `cell` is a water cell
  (`world.owner[cell] == -1`), `x`/`y` are the true position (moved to the cell centre if it lies outside the cell), and
  `state` and `cbsa` are `null` (so the per-state sums of states.json do not count offshore power). Parks outside a water
  cell of the map are not moved to land; the builder counts and reports them. All other types stand on land cells
  (`owner >= 0`). `check()` verifies exactly that.
* `detail` of a bundled site names up to five of its largest plants with MW ("3 Anlagen: Neurath 1.799 MW, BoA 2 1.060 MW,
  ...") and the number of the rest; the `name` of a bundle is its largest plant, followed by "u. a." when it holds others.
  `operator` is not a field; the operator is only in `detail`, and only where known (never for MaStR plants).
* `types` lists every power-plant category of the mix, also with 0 sites: `hydro`, `pumped_storage`, `wind`, `solar`,
  `battery`, `geothermal`, `biomass` and `wind_offshore` from `mastr`; `coal_plant`, `gas_plant` and `oil_plant` from
  `opsd`. The thresholds are in each type's `description`: single plants from `profile.plant_min_mw` (hydro 100, coal
  500, gas 500, oil 500, pumped storage 300 MW), wind (also at sea), solar, battery, geothermal and biomass bundled per
  hex from `profile.cluster_min_mw` (= `cluster_min_base_mw` × (R / 25)²; `de` base wind 800, solar 900, wind_offshore
  1000, battery 400, geothermal 100, biomass 500 → 82, 92, 102, 41, 10, 51 MW at R = 8). Offshore wind has its own key
  `wind_offshore` (since P10d, Korrekturrunde 1). The wind and solar values were chosen from the per-Land table of P10d
  (bases 500/750/1000 and the choice): the highest threshold at which every Land with at least
  `profile.cluster_state_min_mw` (1,000 MW) with coordinates of the type still shows a symbol (smallest largest bundle:
  wind Baden-Württemberg 86 MW, solar Thüringen 94 MW), rounded down; 257 wind and 73 solar symbols, 42 % of
  Schleswig-Holstein's land hexes carry a symbol. `resources.check()` WARNs when such a Land has no symbol of the type.
  Oil and biomass have their own keys (P10d). `in_operation` and `mapped` do not depend on the thresholds. A profile
  without a key stops the build with its name. Icons: `icon` = `r-<id>` for every type (`r-wind_offshore`, `r-biomass` since P10d).
* Each item also has `"state": "TH"` (the abbr of the Land that owns the item's `cell`, i.e. its hex; `null` for
  offshore parks) and `"cbsa": "DE032M"` (the id of the cities.json city whose member counties contain the county at the
  cell's centre, `world.county[cell]`, or `null`). `state` is the owner of the cell; the item's position is not tested
  against the state polygon. A bundled symbol therefore carries the Land of its hex and, at a Land border, may bundle
  plants whose own coordinates lie in the neighbouring Land. The per-Land sums (`mapped.by_state`, states.json `energy`)
  do not come from `item.state` but from each plant's own coordinate in the GISCO outline (`plant_states`).
  Offshore parks (`wind_offshore`) stay on their water cell with `state` and `cbsa` `null` (see above; the profile field
  `offshore_rings` was removed in P10d); every other type has a land cell and `x`/`y` stay the true position.
* Items are the meaningful sites only. The frontend draws at most one icon per cell at low zoom (the highest-ranked
  type wins) and may show more when zoomed in.

```jsonc
"summary": {
  "note": "Summen der kartierten Standorte (je Typ gilt seine Schwelle) …",
  "national": {"gas_plant": {"count": 12, "value": 9500, "unit": "MW"}, "battery": {"count": 0, "value": 0, "unit": "MW"}},
  "states":   {"TH": {"gas_plant": {"count": 1, "value": 1200, "unit": "MW"}, "...": {}}}   // only types present
}
```

`summary.national` has every type in `types`; `summary.states` has, per state abbr with at least one item, the types
present there. `value` is the sum of the items' `value` (nulls skipped). (`null` values for non-additive types, the
v2 oil and gas play areas, do not occur in A1.)

## counties.json

One row per county on the map (the 400 NUTS 3 regions of 2024, world.json `counties` order), **column-oriented**:

```jsonc
{
  "vintage": "Eurostat 2025, Zensus 2022, …",
  "fields": [{"key": "population", "label": "Einwohner", "format": "int", "unit": "Einw.", "higher_is": "neutral",
              "source": "nuts_stats", "description": "...", "resolution": "nuts3", "year": 2025},
             {"key": "unemployment", "label": "Arbeitslosenquote", "format": "pct", "unit": null, "higher_is": "bad",
              "source": "nuts_stats", "description": "...", "resolution": "nuts2", "year": 2025,
              "note": "Wert der NUTS-2-Region (Regierungsbezirk bzw. Land), für alle ihre Kreise gleich"}],
                                                                 // one entry per column, in column order
  "columns": ["geoid", "name", "state", "population", "land_km2", "density",
              "pop_change", "age65", "age", "foreign", "religion", "gdp_per_capita", "income", "unemployment", "poverty",
              "tertiary", "rd", "broadband", "homeownership", "rent", "vacancy", "tourism", "life_expectancy",
              "forest", "crop", "pasture", "developed", "cbsa", "cell"],
  "rows": [["DEG01", "Erfurt", "TH", …, "DE032M", 4321]],   // Erfurt belongs to metro DE032M
  "quality": {"DEG01": {"raster_ratio": 0.9796, "own_hex": true,
                        "coverage": {"age": 1.0, "foreign": 0.998, "religion": 0.9996, "homeownership": 0.9874, "rent": 0.9998, "vacancy": 0.96}}}
}
```

`rows[i][j]` is column `columns[j]` of county i; `fields` describes each column (`fields[j].key == columns[j]`).

* **Columns**: `geoid, name, state, population, land_km2, density`, then the county lenses of the lens table without
  `density` and without the land lenses, in table order, then the land shares `forest, crop, pasture, developed`, then
  `cbsa, cell`. A column whose source is missing is left out together with its lens (NOTE in the check).
* **`name`** follows the rule of the county banners (`cities.county_display_name`, P10d): „Passau, Landkreis“ → „Passau“,
  „Friesland (DE)“ → „Friesland“, „Stuttgart, Stadtkreis“ → „Stuttgart“; genus names stay („Landkreis Rostock“); a
  kreisfreie Stadt with one municipality is named as in `eurostat_lau` („Weiden i. d. OPf.“), spelled with `cities.spell`.
  Unlike the banner `name`, a bracket suffix stays („Nienburg (Weser)“). When a Landkreis and a
  kreisfreie Stadt end up with the same name, the Landkreis gets the prefix „Lkr. “ („Lkr. Passau“), so names are unique.
  `state` is the ISO 3166-2 abbreviation („BW“).
* **`year`** on every field except the text columns (int or null): the reference year of the data (from the lens with the
  same key; `population`, `land_km2`, `density`: the population year of `nuts_stats`; land shares: 2021).
* **`quality`** (object, key = NUTS 3 code, every county exactly once; addressed by code so that the row order does not
  matter): `raster_ratio` (census raster population ÷ `nuts_stats` population, 4 decimals, null without data; the deviation
  is `raster_ratio − 1`, > ±10 % marks a county with rough border assignment), `own_hex` (bool: the county owns at least
  one hex on the map; false for the 38 counties of `de` that show only through their `cell`), `coverage` ({raster lens id: share of
  the county's inhabitants living in cells with a value, 0..1 or null}, equal to `lenses.json` `coverage.by_county`).
  `quality` is required (P10d: a missing `quality` is a FAIL, was a NOTE). `counties.check()` fails on a missing or extra
  code, a `raster_ratio` outside 0.25..4, a `coverage` outside 0..1 or different from lenses.json, and a non-boolean
  `own_hex`; it notes the counties with their own hex whose `cell` lies in a neighbouring county (the hex at the county
  centre belongs mostly to a neighbour, e.g. a Landkreis around a kreisfreie Stadt; 13 in `de`).
* **`resolution`** on every field: as in lenses.json for value columns (`note` required for `nuts2` and `raster_1km`);
  `null` for the text and index columns `geoid`, `name`, `state`, `cbsa`, `cell`.
* `format` is one of the lens formats plus `text` and `km2`; as in lenses, `pct` values are **0..1 fractions** and money
  is `eur`; `density` is `int`. Categorical county columns are `text`: `religion` holds the category **id** (`"catholic"`), not the lens
  index; `counties.py` converts with `LENS_DEFS[...]["categories"][i]["id"]` (Befund F24).
* County metrics are computed exactly as the matching lenses. `population` = `nuts_stats` population (1 January of
  nation.json `year`), `land_km2` = `nuts_stats` `area_km2`, `density` = population ÷ `land_km2` (people / km²). Land
  shares (`forest`, `crop`, `pasture`, `developed`, world.json `pct` groupings) are the mean of the hex shares over the
  county's sample points (`_world.county_samples`), `null` for small counties that no sample hits; their labels are
  German (Wald (Baumbedeckung), Acker, Grünland, Bebauung) and their source is WorldCover (Befund F11).
* `cbsa` is the cities.json id of the city the county belongs to (its metro region, or its own county banner): every
  county belongs to exactly one city, so `cbsa` is never null in A1. `cell` (format `int`) is a representative land cell:
  the one nearest the county's `gisco_nuts` centre point, in its own Land where possible, so a county smaller than a hex
  can still be ringed and framed. `null` always means no data.

## Optional map-layer files

Every file below is **optional**: the app and `check` work without it, and each owning builder validates its own file with
a `check(web_dir)` (see Pipeline conventions). In profile `de` only `infrastructure.json` is built; the other sections
belong to switched-off modules and keep their v2 text (US sources, dollars, FIPS codes) until a later section ports them.
Shared rules:

* Top level always has `"version": 1`, `"vintage"` (a German text, or `{part: text}`), and `"sources": [source ids]`
  (sources.json ids, so the Almanac can cite them).
* `cell` = a world.json cell index (pointy-top odd-r, `row * cols + col`); a site's `cell` is a land cell of the area
  (`owner >= 0`) unless stated. `x`, `y` = map km. `county` = NUTS 3 code from world.json `counties` (or null), `cbsa` = a
  cities.json `id` (or null), `state` = ISO abbr.
* Money is **euros** unless the key says otherwise; shares are 0..1 fractions; `null` = unknown, never `0`. A value
  that is a **lower bound** (suppressed parts left out) says so (`lower_bound: true` or a `suppressed` count).
* Rules that pick things (districts, wonders, routes) are published inside the file as text (`rule` / `rules`) so the UI
  and the Almanac can quote them.
* **Loading** (browser): `infrastructure` loads eagerly right after the first frame (keep it **under ~300 kB**). Files of
  modules in `world.json.profile.disabled` are not requested; in v2 `military`, `wonders`,
  `trade` loaded eagerly and `citizens`, `districts`, `disasters` on demand with `app.loadData(name)`.

### citizens.json (lazy)

**in Profil `de` abgeschaltet (A1).** The module is in `profile.disabled` and is not built; the text below is the
v2 contract, unchanged, and applies again when a later section ports it.

Per metro, the citizen mix for the City View's person icons, from ACS 1-year (`acs_1yr`), built by
`pipeline/build/citizens.py`. Figures are computed in the pipeline with **largest-remainder rounding** (each row's
figures sum exactly to its `figures` count), so the frontend only draws icons. About 950 kB: load on demand.

```jsonc
{
  "version": 1, "vintage": "ACS 2025 1-year", "year": 2025, "sources": ["acs_1yr"],
  "figures": {"workforce": 20, "age": 10, "commute": 10},   // icons per row (education/nativity have no figures)
  "rows": {"workforce": "Employed civilians 16+ by occupation", "age": "…", "commute": "…", "education": "…", "nativity": "…"},
  "groups": {   // the categories of each row, in display order
    "workforce": [{"key": "executive", "label": "Executives & managers", "icon": "c-executive",
                   "lines": "C24010 004 (male lines; female = male + 36)"},
                  {"key": "engineer"}, {"key": "scholar"}, {"key": "healer"}, {"key": "service"}, {"key": "clerk"},
                  {"key": "farmer"}, {"key": "builder"}, {"key": "maker"}],
    "age": [{"key": "child"}, {"key": "young"}, {"key": "midlife"}, {"key": "elder"}],
    "commute": [{"key": "drove_alone"}, {"key": "carpool"}, {"key": "transit"}, {"key": "walk"}, {"key": "other"}, {"key": "home"}],
    "education": [{"key": "less_than_hs"}, {"key": "high_school"}, {"key": "some_college"}, {"key": "bachelors"}, {"key": "graduate"}],
    "nativity": [{"key": "born_in_state"}, {"key": "other_state"}, {"key": "native_abroad"}, {"key": "foreign_born"}]
  },   // every entry has "label", "lines" and a suggested "icon" id (c-*; not yet in icons.js: fall back to a person)
  "rule": {"specialist_high": 1.5, "specialist_low": 0.67, "min_share": 0.01, "max_high": 4, "max_low": 2, "text": "…"},
  "national": { /* a row for the US (geos 0100000US); "specialists": [] and no "reliable" */ },
  "cities": {"41940": { /* a row */ }}   // every cities.json id; a city absent from all five tables → null
}
// a row:
{
  "workforce": {"total": 1056000, "counts": {"executive": 211000, …}, "shares": {"executive": 0.2, …},
                "figures": {"executive": 4, …}} | null,      // null when Census left the CBSA out of C24010
  "age": {"total": …, "counts": {…}, "shares": {…}, "figures": {…}, "median": 38.4 /* B01002_001, or null */} | null,
  "commute": {"total": …, "counts": {…}, "shares": {…}, "figures": {…}} | null,   // workers 16+ (C08301_001)
  "education": {"total": …, "counts": {…}, "shares": {…}, "bachelors_plus": 0.57} | null,  // adults 25+
  "nativity": {"total": …, "counts": {…}, "shares": {…}, "foreign_born": 0.42, "born_in_state": 0.31} | null,
  "specialists": [{"row": "workforce", "key": "engineer", "share": 0.26, "national": 0.074, "ratio": 3.5}],
  "reliable": true   // false for micropolitan areas (1-year margins of error are large there; the UI greys them)
}
```

* `counts` are whole people (rounded estimates); `shares` = count ÷ `total`, 3 decimals; every category of a row is
  present (a category can be 0). A row is null when Census left the CBSA out of that table (2025: 15 cities have no
  C24010 row, 10 no C08301 row) — never zeros.
* `specialists`: categories of any row whose share is ≥ 1.5× (up to 4, strongest first) or ≤ 0.67× (up to 2,
  strongest first) the national share; categories under 1% both in the city and nationally are skipped as noise.
  Ratios are computed from unrounded shares. Use them for the up/down chevrons and the "great person" call-out.

Category → lines (C24010 male line, female = +36): executive 004; engineer 007; scholar 011; healer 016 + 020; service
019 − 020; clerk 027; farmer 031; builder 030 − 031; maker 034 (they sum to `C24010_001`). Age (B01001 male, female = +24):
child 003-006, young 007-012, midlife 013-019, elder 020-025. Commute (C08301): drove_alone 003, carpool 004, transit 008,
walk 009, other 010, home 011 (shares of workers, not of all people). Education (C15003): less_than_hs 002-009,
high_school 010-011, some_college 012-014, bachelors 015, graduate 016-018. Nativity (B05002): born_in_state 003,
other_state 004, native_abroad 002 − 003 − 004, foreign_born 013. All five sums were verified to equal each table's
total line on the national row. Labels are plain words (original names; no game's unit names).

### districts.json (lazy)

**in Profil `de` abgeschaltet (A1).** The module is in `profile.disabled` and is not built; the text below is the
v2 contract, unchanged, and applies again when a later section ports it.

Real industry specialisation from BLS QCEW annual averages (`bls_qcew`, ~40 industry slices), as strategy-game
districts, built by `pipeline/build/districts.py`. 2025 QCEW publishes metros as totals only, so **metro values are
sums of member counties** (cities.json `counties`), and LQ = (metro jobs in the district's NAICS ÷ metro total covered
jobs) ÷ (the same US ratio). The total is QCEW industry 10, all ownerships. About 670 kB: load on demand.

```jsonc
{
  "version": 1, "vintage": "BLS QCEW 2025 annual averages", "year": 2025, "sources": ["bls_qcew", "ipeds"],
  "rule": {"min_lq": 1.25, "min_jobs": 1000, "min_share": 0.01, "specialty_lq": 3.0, "specialty_jobs": 5000, "specialty_share": 0.005, "max_per_city": 5,
           "harbor_needs_water": true, "badge_lq": 6.0, "badge_share": 0.03, "college_share": 0.15, "text": "…(quote this in the UI)…", "county_note": "…"},
  "catalog": [{
    "id": "campus", "name": "Campus", "icon": "d-campus", "color": "#4a7bd0",
    "naics": ["5417", "6113", "5415", "5132", "5182"],   // codes summed for the district's score
    "own": [1, 2, 3, 5],                                  // QCEW ownership codes summed
    "sub": {"5417": "Research labs", "6113": "Universities", "5132": "Software", …},  // the listed specialities
    "badge": {"id": "scientific", "label": "Knowledge city", "labels": {"6113": "College town", "5132": "Tech city", …}},
    "description": "…", "caveat": null        // e.g. encampment: "Civilian defense staff only; …"
  }],
  "industries": {"3344": {"title": "Semiconductor and other electronic component manufacturing", "us_emp": 380000}},
  "national": {"emp": 155732363, "avg_pay": 76000},
  "cities": {"41940": {
    "emp": 1180000, "avg_pay": 152000, "counties": [2, 2],      // [counties with a disclosed total, member counties]
    "top": [{"naics": "3344", "emp": 45000, "lq": 15.1, "avg_pay": 251000, "oty_pct": 0.021,
             "suppressed": 0, "lower_bound": false}],           // up to 8 fetched industries by LQ (≥ 1,000 jobs,
                                                                // all ownerships; the 2-digit 31_33/52/22 excluded)
    "districts": [{"id": "campus", "lq": 2.82, "emp": 157377, "share": 0.133, "avg_pay": 190000,
                   "sub": "5415", "sub_lq": 4.66, "sub_emp": 60000,  // strongest speciality (null if none ≥ 1,000 jobs, LQ > 1)
                   "sub_lower_bound": false,  // the speciality's own value is a lower bound (show ≥)
                   "via": "broad",            // "broad" (the district passes) | "specialty" (only a speciality does)
                   "strength": 101000,        // jobs above the national norm, emp − emp/LQ: the ranking key
                   "suppressed": 2, "lower_bound": true}],   // passing the rule, strongest first, ≤ 5
    "badge": {"id": "scientific", "label": "Tech city", "district": "campus", "basis": "qcew",
              "text": "Computer services: 4.7× the national share of jobs"}  // "≥4.7×" when a lower bound;
                                                    // "Seat of government"/"Capital city" only for capital metros
           | {"id": "scientific", "label": "College town", "district": "campus", "basis": "ipeds", "withheld": true,
              "text": "Pennsylvania State University: R1 research university enrolment equal to 34% …"}
           | null
  } | null},                                                    // null: no member county has QCEW data
  "counties": {"06085": {"emp": 1100000, "districts": [["campus", 2.9, 150000]]}}  // [id, lq, emp], same rule
}                                                               // (no Harbor water test), every county with a total
```

Districts (fixed ids, in this order; NAICS 2022):

| id | name | summed NAICS (own) | specialities (`sub`) | badge id |
|---|---|---|---|---|
| campus | Campus | 5417, 6113, 5415, 5132, 5182 (all) | research labs, universities, software, computer services, data hosting | scientific |
| commercial_hub | Commercial hub | 52 (all) | 5231 securities, 524 insurance | commercial |
| industrial_zone | Industrial zone | 31-33, 211, 2121 (all) | 3361 autos, 3344 chips, 3254 pharma, 3241 refining, 331 metals, 211 oil & gas, 2121 coal | industrial |
| harbor | Harbor | 483, 4883 (all) | shipping lines, port services | maritime |
| theater_square | Theater square | 711, 512, 516 (all) | arts & sports, film, broadcasting | cultural |
| entertainment_complex | Entertainment complex | 713, 721 (all) | 7132 casinos, 713 amusement, 721 hotels | entertainment |
| aerodrome | Aerodrome | 481, 4881, 3364 (all) | airlines, airport services, aerospace | aviation |
| government_plaza | Government plaza | 921-927 (federal, state) | offices, courts/police/prisons, benefits, economic agencies, 927 space | governmental |
| encampment | Encampment | 928110 (federal, state) | defense civilians | militaristic |
| aqueduct | Aqueduct & dam | 22 (all) | 2211 power, 2213 water | utility |

* **Rule** (also in `rule.text`): a district appears when its summed LQ ≥ 1.25 and it has ≥ 1,000 jobs or ≥ 1% of the
  metro's jobs (`via: "broad"`), or when one of its specialities has LQ ≥ 3 with ≥ 1,000 jobs (`via: "specialty"`, e.g.
  Houston's oil and gas inside an average-sized Industrial zone: `lq` is then below 1.25). Districts are ranked by
  `strength` (jobs above the national norm, the larger of the district's and its qualifying speciality's), so a small,
  extreme speciality does not outrank what most of a city does; up to 5. Harbor needs a footprint hex that is water or
  next to water, or that a world.json river crosses.
* **Badge** = the strongest district's `badge`, unless a listed district has LQ ≥ `badge_lq` (6) and ≥ `badge_share`
  (3%) of the metro's jobs, in which case the strongest such district (Huntsville, Alamogordo: Military town). So
  `badge.district` is one of the city's `districts`, not always the first. The label is the speciality's nickname
  (`labels[sub]`) when that speciality has LQ ≥ 3, else the district's generic nickname — one vocabulary of nicknames:
  Knowledge city, Finance city, Factory town, Port city, Arts city, Resort city, Air hub, Government town, Military
  town, Utility town. A Government plaza in the national capital (cities.json `capital`) is "Capital city".
  `basis: "ipeds"`: when no Campus district passes because BLS withheld some of a member county's Campus rows, and R1
  universities' IPEDS 12-month enrolment is ≥ `college_share` (15%) of the metro's population, the badge is
  "College town" (`district: "campus"`, `withheld: true`; the campus is *not* in `districts`; State College, Ithaca,
  Champaign, Ames …). null when no district passes and no such rule applies ("diversified").
* Suppressed county rows (`disclosure_code` N, published as 0) are left out of the sums: `suppressed` = how many member
  counties had a withheld part of that value, `lower_bound` = suppressed > 0 (the UI shows "≥"). A value with no
  disclosed county at all is null, never 0. Big single employers are often withheld (e.g. the University of Michigan in
  Ann Arbor, Penn State), so Campus undercounts some college towns.
* Encampment here is QCEW NAICS 928110 (civilian DoD staff and state Guard employees). Uniformed troops come from
  military.json `cities`: the City View shows an Encampment when either file has one, with military.json's tier label.
* QCEW leaves out the self-employed, most farm workers, railroads and uniformed military; jobs are counted where the
  employer's establishment is, not where workers live.

### infrastructure.json (eager)

Tile improvements: roads and rail rasterised onto hex links (no polylines), plus sea ports and airports as sites. Built by
`pipeline/build/infrastructure.py` from `natural_earth_roads` (NE 1:10m roads + railroads, pinned v5.1.2), `ports_eu`
(Eurostat maritime freight, coordinates from UN/LOCODE or Natural Earth) and `airports_eu` (Eurostat passengers and
freight, coordinates from OurAirports by ICAO code).

```jsonc
{
  "version": 1,
  "vintage": {"roads": "Natural Earth v5.1.2 (1:10m)", "rail": "…", "ports": "Eurostat mar_go_aa, 2024",
              "airports": "Eurostat avia_paoa / avia_gooa, 2024"},
  "sources": ["natural_earth_roads", "ports_eu", "airports_eu"],
  "rules": {"roads": "…", "rail": "…", "ports": "…", "airports": "…"},   // selection rules in German, quotable in the UI
  "road_classes": [{"id": "autobahn", "name": "Autobahn"}, {"id": "major", "name": "Fernstraße"}],
  "rail_tiers": [{"id": "main", "name": "Hauptstrecke"}, {"id": "secondary", "name": "Nebenstrecke"}],
  "hubs": {"L": "…", "M": "…", "S": "…", "N": "…"},   // airport classes by passengers, profile.airport_classes
  "roads": [[3721, 3722, 0, "A 7"]],   // [cell a, cell b, class index, route name or null]; a < b, neighbours, unique pair
  "rail": [[3721, 3845, 0]],            // [a, b, tier index]; a < b, neighbours, unique pair
  "ports": [{"id": "DEHAM", "name": "Hamburg", "type": "see", "rank": 1,
             "tons": 1.0e8, "inward": 6.0e7, "outward": 4.0e7, "year": 2024,     // metric tonnes; inward/outward may be null
             "x": …, "y": …, "cell": 9123, "county": "DE600", "cbsa": "…", "state": "HH"}],   // sorted by rank (tons, desc)
  "ports_unmapped": [{"id": "DELBC", "name": "Lübeck", "tons": 1.58e7, "rank": 5,
                      "reason": "no_coordinate|no_land_cell"}],   // sea ports of the table not on the map, by rank
  "airports": [{"id": "EDDF", "iata": "FRA", "name": "Flughafen Frankfurt Main", "city": "Frankfurt am Main", "hub": "L|M|S|N",
                "passengers": 6.0e7, "passengers_prev": 5.9e7, "cargo_t": 2.0e6, "year": 2024,   // each may be null
                "x": …, "y": …, "cell": …, "county": …, "cbsa": …, "state": "HE"}]   // sorted by passengers, desc
}
```

(The figures above only show the shape.)

* **Links** join **neighbouring** cells, at least one end on land of the area (`owner >= 0`) and neither end foreign land
  (`owner == -2`). Each line is sampled at a step proportional to the hex radius, gaps are filled by a hex line walk, and
  a cell the line only clips at a corner is dropped. A pair appears once, with its best class (an Autobahn link is never
  also a major link). Rail samples outside the area are dropped. **Water ends** (P10d, `rules.roads` and `rules.rail`): a
  link into a water cell stays only when the line crosses that cell between two land cells (bridge, causeway, shore road
  across a bay or lake hex); a line that ends in a water cell (ferry pier, harbour, an island without a land hex) loses
  that link. `de`: 4 road and 3 rail links dropped (Fehmarn, Sassnitz, Rostock harbour, Norddeich); 2 road and 4 rail
  crossings stay (Bodensee shore, Weser near Bremerhaven). The check counts links with a water end (NOTE) and names any
  dead end. A sample abroad splits the line there; P10d measured the case of a single such sample between two German
  samples: one occurrence (A 3 at Emmerich), both neighbours in the same hex, so no link is lost and the rule stays.
* **Road classes**: 0 `autobahn`, 1 `major` (Bundesstraßen and other major roads). The rule over the Natural Earth
  attributes is fixed by P7 after inspecting the German features and published in `rules.roads`; route names are
  `A 7`, `B 1` (not `I-95`). Natural Earth road and rail work is map art, not statistics.
* **Ports**: only **sea ports** from `mar_go_aa` (`type: "see"`); inland ports such as Duisburg are not in that table
  and are missing in A1 (the rule says so). Tonnes are metric (Eurostat THS_T × 1000). `rank` counts over **all** sea
  ports of the table (52 in `de`), so the mapped `ports` have gaps in `rank` where a port is in `ports_unmapped`: a port
  without a coordinate (`reason: "no_coordinate"`, e.g. Lübeck, Brunsbüttel) or without a land cell within 2 hexes
  (`"no_land_cell"`). `de`: 32 mapped, 20 unmapped; the check lists the unmapped ones with their tonnes (NOTE).
* **Airports**: Eurostat airports with passengers (`avia_paoa`) and freight (`avia_gooa`); `id` = ICAO code, `iata` may
  be null. `name` is the source name made German with the prefix „Flughafen“ („Frankfurt Main Airport“ → „Flughafen
  Frankfurt Main“); `city` is the town, English exonyms replaced („Cologne“ → „Köln“). `hub` from `profile.airport_classes` by passengers per year: `L` ≥ 10 million, `M` ≥ 2 million, `S` ≥ 200,000,
  `N` ≥ 1. `passengers` null when only freight is published; `cargo_t` null when no freight is published (not zero).
* A site's `cell` is the land cell at its point, else the nearest within 2 hexes; `x`/`y` stay the true position (a
  port's may be on water). `county`/`cbsa` come from that cell's centre county (cities.json ids only).

### trade.json (eager)

**in Profil `de` abgeschaltet (A1).** The module is in `profile.disabled` and is not built; the text below is the
v2 contract, unchanged, and applies again when a later section ports it.

Freight "trade routes" between FAF5 zones (`faf5`), domestic flows only (`trade_type` 1), newest FAF year. Built by
`pipeline/build/trade.py` (after infrastructure, whose road links the drawn paths follow). About 70 kB.

```jsonc
{
  "version": 1, "vintage": "FAF5.7.1, 2024", "year": 2024, "sources": ["faf5"],
  "rule": "The 40 largest domestic freight flows by value between FAF zones in different states …",   // quote in the UI
  "path_note": "FAF gives a shipment's start and end zones, not its route: …",                          // quote in the UI
  "units": {"value_musd": "million current US dollars", "tons_k": "thousand short tons", "tmiles_m": "million ton-miles"},
  "modes": [{"id": "truck", "name": "Truck"}, {"id": "rail", …}, {"id": "water"}, {"id": "air"}, {"id": "multiple"},
            {"id": "pipeline"}, {"id": "other"}],                  // FAF dms_mode 1..7, in this order
  "commodities": {"43": "Mixed freight"},                          // SCTG2 code → FAF's short name (codes used below)
  "national_musd": {"domestic": 19788731.6, "import": 3134841.1, "export": 2045950.5},   // all zones incl. AK and HI
  "zones": [{"id": "092", "faf": ["092", "341", "363", "423"], "name": "New York-Newark, NY-NJ-CT-PA", "short": "New York",
             "kind": "metro|rest_of_state", "states": ["CT", "NJ", "NY", "PA"], "cities": ["35620", "…"],   // population order
             "counties": 30,                                          // member counties on the map
             "anchor": {"cell": 3845, "x": …, "y": …, "city": "35620" | null} | null,
             "partners": [["251", 61923.5, "truck"]],                // top 5 partner zones, any state: [zone, value_musd, top mode]
             "totals_musd": {"within": …, "other_zones": …, "import": …, "export": …}}],   // sorted by id
  "routes": [{"a": "092", "b": "251", "rank": 1, "value_musd": 61923.5, "tons_k": 15089.1, "tmiles_m": 3471.2,
              "modes": {"truck": 0.7268, "rail": 0.01, "...": 0}, "top_mode": "truck", "top_commodity": "43",
              "dist_km": 306, "path": [3845, 3846, "…"]}]           // rank order (value, desc)
}
```

* **Zones**: Alaska and Hawaii are dropped (115 zones remain). The parts of one CFS area split by a state line
  (same CSA/CBSA code) are **merged** into one zone: `id` = its lowest FAF code, `faf` lists the parts. Member counties
  come from the 2023 OMB delineation (CSA or CBSA code within the part's state; Knoxville's 2017 CSA 314 is today's 315);
  a rest-of-state zone holds the state's other counties. Each cities.json city joins the zone holding most of its
  member counties. `anchor` = the biggest city's banner cell, or (no city) the land cell nearest the middle of the
  zone's cells; `null` only if neither exists.
* **Routes**: only flows between FAF parts in **different states** count, the two zones may share no state, and their
  anchors must be ≥ 250 km apart; both directions are summed; the 40 largest by value are kept. `modes` are value
  shares (sum to 1). `top_commodity` is the largest SCTG2 by value among each part pair's top 5. `path` is a chain of
  neighbouring cells from `a`'s anchor to `b`'s along the cheapest road links (Interstate < major < rail < cross-country
  < water steps): a drawing aid, not data (FAF assigns no route).
* Values are FAF model estimates in **million current dollars** (`value_musd`) and **thousand short tons** (`tons_k`), as
  FAF publishes them; say so in the UI. Pipeline-dominated routes (crude, gas) are real and should get their own style.

### military.json (eager)

**in Profil `de` abgeschaltet (A1).** The module is in `profile.disabled` and is not built; the text below is the
v2 contract, unchanged, and applies again when a later section ports it.

Built by `pipeline/build/military.py` from `mirta` (`sources/mirta.py`), `dmdc_personnel` (`sources/dmdc.py`),
`oldcc_spending` (`sources/oldcc.py`) and `acs_5yr`. About 280 kB (mostly installations).

```jsonc
{
  "version": 1,
  "vintage": {"installations": "DoD MIRTA FY2025 (layer edited …)", "personnel": "DMDC, as of September 30, 2026",
              "spending": "OLDCC FY2024", "acs": "ACS 2024 5-year"},
  "sources": ["mirta", "dmdc_personnel", "oldcc_spending", "acs_5yr"],
  "rule": "A metro gets an Encampment when …",           // the Encampment rule, quotable as is
  "rules": {"tier": "…", "ranges": "…", "encampment": "…", "installations": "…",   // every selection rule as text
            "names": "…"},                       // the 2025 Army renames applied to MIRTA names, with the source URL
  "flagships": ["Naval Station Norfolk", …],             // the curated flagship list (names as in MIRTA)
  "caveats": "…",                                         // show where installation/personnel numbers appear
  "components": [{"id": "army", "name": "Army", "codes": ["usa"]}, {"id": "navy"}, {"id": "air_force"}, {"id": "marines"},
                 {"id": "army_reserve"}, {"id": "navy_reserve"}, {"id": "air_force_reserve"}, {"id": "marine_reserve"},
                 {"id": "army_guard"}, {"id": "air_guard"}, {"id": "other"}],   // Space Force sites are filed as air_force
  "installations": [{"id": "fort-bragg-usa", "name": "Fort Bragg", "component": "army", "joint": false,
                     "name_mirta": "Fort Cavazos",          // optional: only when `name` differs (see rules.names);
                                                           // ids keep the MIRTA spelling (fort-cavazos-usa = Fort Hood)
                     "status": "act|semi|care",           // closed (clsd) and excess (excs) sites are left out
                     "tier": "major|base|site",            // rules.tier: by boundary area / component, never headcount
                     "curated": false,                     // true: a flagship base made 'major' by the published list
                     "area_km2": 628.4 | null,             // null: MIRTA has no boundary for the site (incl. folded parts)
                     "parts": ["NNSY St Helena", …],       // optional: small parcels folded into this installation
                     "components": ["air_force", "marines"],   // optional: when the folded parts span components
                     "cells": [..] | null,                 // hexes whose centre the boundary covers (boundaries >= 200 km²)
                     "x": …, "y": …, "cell": …, "county": "37051" | null, "cbsa": "22180" | null,
                     "state": "NC",                        // where the point lies (county, else hex owner)
                     "state_filed": "NC"}],                // the state MIRTA files it under (UTTR: NV)
                                                           // sorted major → base → site, then by area
  "ranges": [{"id": "nevada-test-and-training-range-usaf", "name": "Nevada Test and Training Range",
              "component": "air_force", "area_km2": 11702.8, "cells": [..],   // never empty (see rules.ranges)
              "state": "NV",                  // its installation's point state when mapped (Fort Bliss: TX), else hex_state
              "hex_state": "NV",              // the state holding most of its hexes (Fort Bliss: NM)
              "installation": "…" | null, "name_mirta": "…",   // name_mirta optional, as for installations
              "components": ["air_force", "marines"]}],   // optional; the 30 largest boundaries: restricted ground
  "states": {"NC": {                                       // postal abbr; 50 states, DC and PR (no data → null)
    "personnel": {"active": {"army": …, "navy": …, "marines": …, "air_force": …, "space_force": …, "coast_guard": …, "total": …},
                  "guard_reserve": {"army_guard": …, "army_reserve": …, "navy_reserve": …, "marine_reserve": …,
                                    "air_guard": …, "air_force_reserve": …, "coast_guard_reserve": …, "total": …},
                  "civilian": {"army": …, "navy": …, "marines": …, "air_force": …, "defense_wide": …, "total": …},
                  "total": …} | null,                     // DMDC, by duty state
    "spending": {"total": 1.2e10, "contracts": …, "grants": …, "payroll": …,          // OLDCC, US dollars
                 "payroll_parts": {"civilian": …, "active_duty": …, "guard_reserve": …},
                 "pct_gdp": 0.021, "per_resident": 1150, "personnel": …,              // OLDCC's own personnel count
                 "top_counties": [{"name": "Onslow", "county": "37133" | null, "contracts": …}],   // top 10, OLDCC names
                 "top_vendors": [{"name": "Austal", "contracts": …}]} | null}},       // top 5 contractors
  "national": {"personnel": {…same shape…}, "personnel_scope": "50 states, DC and US territories …",
               "spending": {"total": …, "contracts": …, "grants": …, "payroll": …, "pct_gdp": …, "per_resident": …,
                            "scope": "50 states and DC"},
               "veterans": 16900000, "armed_forces_resident": 1100000, "acs_scope": "…"},   // ACS 5-year, 50 states + DC
  "cities": {"22180": {"tier": "garrison|fortress", "armed_forces": 36721, "share": 0.1212, "naval": false,
                       "installations": ["fort-bragg-usa"],   // up to 8 ids, largest first
                       "installation_count": 1}}             // only cities that pass the Encampment rule
}
```

* Tiers: `major` = active-duty (or other DoD) boundary ≥ 100 km², or one of the curated `flagships` (large bases on
  small land: Naval Station Norfolk, Naval Base San Diego, Wright-Patterson …; `curated: true`). Guard and Reserve
  sites are never `major` (`base` from 10 km², else `site`). Other active-duty sites are `base` from 1 km², else `site`.
  Parcels under 1 km² sharing a hex and component with a larger installation are folded into the nearest one
  (`parts`); the two Barry M. Goldwater Range halves (Air Force, Marine Corps) are one installation and one range.
* Encampment (cities): (a) an active non-Guard installation of tier `major` or `base` in one of the metro's member
  counties, or a range covering one of its hexes, **and** (b) ACS armed forces (`B23025_006`, by residence, summed over
  member counties) ≥ 1% of the 16+ population, or ≥ 2,000 **and** ≥ 0.3%: `fortress` at ≥ 3%, else `garrison`.
  `naval` when the qualifying Navy and Marine installations outweigh the Army and Air Force ones, a `major` counting 4
  and a `base` 1 (so a cluster of small Navy parcels does not make Washington naval). New York and Detroit do not
  qualify; the smallest qualifying shares are about 0.3% (Tampa, Kansas City, Providence).
* Installation-level headcounts are not published; never invent them. Veterans and armed forces by county live in
  counties.json (`veterans`, `armed_forces`), not here.
* `top_counties[].county` is null where OLDCC's county name does not match one on the map (Connecticut: OLDCC uses the
  old counties, the map the 2022 planning regions; Alaska and Hawaii are not on the map). Contract dollars are by place
  of performance, not where bases are.
* Not on the map: sites outside the lower 48 and a few island sites with no US land hex within two rings (Key West,
  San Clemente and San Nicolas Islands).

### wonders.json (eager)

**in Profil `de` abgeschaltet (A1).** The module is in `profile.disabled` and is not built; the text below is the
v2 contract, unchanged, and applies again when a later section ports it.

Built by `pipeline/build/wonders.py` from `nps_boundaries` (`sources/nps.py`), `nps_visits`, `ipeds`, `herd`
(`sources/nsf_herd.py`) and `nhl_landmarks` (`sources/nrhp_nhl.py`). About 20 kB, 52 wonders.

```jsonc
{
  "version": 1,
  "vintage": {"parks": "NPS recreation visits 2025", "boundaries": "…", "universities": "NSF HERD FY2025; IPEDS …",
              "landmarks": "NPS National Register GIS (NHL subset)"},
  "sources": ["nps_boundaries", "nps_visits", "ipeds", "herd", "nhl_landmarks"],
  "rules": [{"id": "national_park", "kind": "natural", "kinds": ["natural", "recreation", "coastal", "monument"],
             "year": 2025, "text": "The 15 lower-48 National Parks …"},
            {"id": "park_unit", "kind": "natural", "kinds": […same…], "year": 2025, "text": "The 5 most-visited other …"},
            {"id": "research_university", "kind": "university", "year": 2025, "text": "The 20 universities …"},
            {"id": "landmark", "kind": "landmark", "curated": true, "text": "Hand-picked by this project …"}],
  "national": {"park_visits": 323014305, "park_visits_year": 2025, "r1_universities": 187},
  "wonders": [{"id": "nps-GRSM", "name": "Great Smoky Mountains National Park", "short": "Great Smoky Mountains",
               "kind": "natural|recreation|coastal|monument|university|landmark",   // must be in its rule's `kinds`
               "rule": "national_park", "rank": 1,   // rank within its rule
               "metrics": {…},                    // see below; unknown values are null
               "x": …, "y": …, "cell": …, "cells": [..] | null,   // cells: hexes a big park covers (protected land)
               "county": "37173" | null, "cbsa": "…" | null, "state": "NC", "curated": false,
               "listed_as": "…",                  // landmarks only: the name in the NPS layer
               "state_note": "…"}]                // optional: why state/county differ from the publisher's (Statue of Liberty → NY)
}
```

* `metrics` by rule. Parks: `{visits, year, area_km2, unit_type}`; the merged National Mall (`nps-MALL`) adds
  `visits_of` (the memorial its `visits` come from), `memorials` ({code: visits}) and a `note`: never add the memorial
  counts together. Universities: `{rd_usd, federal_usd, year, enrollment, enrollment_year, r1, med_school,
  reported_as?}` (dollars; `enrollment` is IPEDS 12-month unduplicated headcount, which includes online students;
  `reported_as` names a combined HERD report matched to its lead campus, e.g. Texas A&M with its Health Science Center).
  Landmarks: NPS sites `{visits, year, unit_type}`, NHLs `{designated, nhl_ref, note?}` (`note` when a value the
  NHL layer leaves blank was filled in by hand: Wrigley Field's 2020 designation).
* Park `kind` follows the NPS unit type: National Recreation Areas → `recreation` (Golden Gate, Gateway, Lake Mead),
  seashores and lakeshores → `coastal` (Gulf Islands), memorials, historic sites and battlefields → `monument`, plus
  overrides for the National Mall and the Gateway Arch (a National Park, but a monument); everything else `natural`.
  `rule.kind` stays "natural" for old readers; `rule.kinds` lists what the rule allows. Parks of any of these kinds
  have `metrics.visits` and may have `cells` (protected land): readers should key on `rule` (national_park,
  park_unit), not `kind`, for visits and protected land.
* `rank` is 1-based within the wonder's rule; curated landmarks are ranked alphabetically (not by importance).
  Recreation visits are counted differently by unit type, so parks are ranked only within their rule (the rule text
  says so). Wonders are in rule order: national_park, park_unit, research_university, landmark.
* `state`/`county`: the publisher's filed state wins when the point lands across a border river on the 1:20M county
  outlines (Gateway Arch → St. Louis city). The curated landmarks never repeat a site a park rule already holds
  (Hoover Dam was dropped for Golden Spike because Lake Mead NRA is a park-unit wonder). Statue of Liberty: NPS files it under NJ,
  but Liberty Island is part of New York County, so `state` "NY", `county` "36061" with a `state_note`.

### disasters.json (lazy)

**in Profil `de` abgeschaltet (A1).** The module is in `profile.disabled` and is not built; the text below is the
v2 contract, unchanged, and applies again when a later section ports it.

Built by `pipeline/build/disasters.py` from the sources `fema_declarations` (`pipeline/sources/openfema.py`) and
`noaa_billions` (`pipeline/sources/noaa_billion.py`). About 160 kB.

```jsonc
{
  "version": 1, "sources": ["fema_declarations", "noaa_billions"],
  "vintage": {"fema": "OpenFEMA declarations as of 2026-11-25", "noaa": "NOAA NCEI billion-dollar disasters 1980–2024 (final release)"},
  "fema": {
    "window": ["2000-01-01", "2026-11-25"], "as_of": "2026-11-25",     // as_of = the day the declarations were fetched
    "rule": "Distinct major-disaster (DR) declarations naming the county …",   // full text, quote it in the UI
    "types": [{"id": "hurricane", "name": "Hurricanes & tropical storms", "incident_types": ["Hurricane", "Tropical Storm", "Tropical Depression", "Typhoon"]},
              {"id": "flood", …}, {"id": "fire", …}, {"id": "severe_storm", …}, {"id": "winter", …},
              {"id": "other", "incident_types": []}],          // other = every FEMA incidentType not listed above
    "counties": {"columns": ["geoid", "total", "hurricane", "flood", "fire", "severe_storm", "winter", "other", "last_date"],
                 "rows": [["01001", 14, 3, 2, 0, 8, 1, 0, "2025-04-02"]]},   // world.json counties order; 0 = none declared; last_date null if none
    "states": {"TX": {"total": 120, "statewide": 3, "by_type": {"hurricane": 30, "...": 0}}},   // every DR disaster in the state (incl. AK, HI, territories)
    "recent_days": 365,
    "recent": [{"disaster": 4870, "type": "hurricane", "incident_type": "Hurricane", "title": "Severe Storms And Flooding",
                "date": "2026-10-02", "state": "FL", "counties": ["12086"], "statewide": false, "areas": 1}]
                // declared within recent_days of as_of, newest first; counties = map GEOIDs only (CT mapped to regions),
                // areas = FEMA's designated-county count (also counts areas off the map, e.g. Alaska or Puerto Rico)
  },
  "noaa": {
    "years": [1980, 2024], "final": true, "unit": "USD, CPI-adjusted", "rule": "…",
    "types": [{"id": "drought", "name": "Drought"}, {"id": "flooding"}, {"id": "freeze"}, {"id": "severe_storm"},
              {"id": "tropical_cyclone"}, {"id": "wildfire"}, {"id": "winter_storm"}],
    "states": {"TX": {"count": {"drought": 20, "...": 0}, "cost_usd": {"drought": 4.4e10, "...": 0}}},   // incl. AK, HI, PR, VI, GU
    "national": {"events": 403, "cost_usd": 2.92e12, "deaths": 16000,
                 "by_year": [{"year": 1980, "events": 3, "cost_usd": …}],      // from the national event list
                 "costliest": [{"name": "Hurricane Katrina (August 2005)", "type": "Tropical Cyclone", "begin": "2005-08-25",
                                "cost_usd": 2.0e11, "deaths": 1833}]}          // top 10 by CPI-adjusted cost
  }
}
```

NOAA events span many states: never add state costs together into a national figure (use `national`). The shared
helper `disasters.county_declarations(fema_interim, geoids)` gives the per-county counts used by the `disasters` lens,
the counties.json column and this file, so the three always agree.

## sources.json

A list of `{id, title, publisher, homepage, license, description, used_for, vintage, files: [{file, url, retrieved, sha256, bytes}]}`,
one entry per **active** source (sources in `profile.disabled_sources` are not listed); texts in German.
`files` lists only files the latest `process()` used (`_files`), or every manifest entry if the source didn't say. A file
saved by `download_prefix()` has a `partial` note in the manifest, and its `sha256`/`bytes` describe the saved part.

## Browser module boundaries (web/js)

* `world.js`: `prepareWorld(world, cities, extras) → w` with `w.grid`, `w.raw`, `w.stateColor[]`, `w.cityByCell: Map<cell, city>`,
  and `w.profile = world.profile ?? null`: every web module reads profile values (disabled
  modules, terms, camera and banner thresholds) only there. The one second list in the JS is `DEFAULT_TERMS` in `i18n.js`
  (the eight area terms, the fallback until `setTerms(world.profile.terms)` runs, and for keys a profile leaves out);
  `applyLens(w, lens, band = null)` sets `w.colors`/`w.rgb`; exports `WATER = -1`, `FOREIGN = -2`.
* `i18n.js` (text layer): `t(key, vars)`, `setTerms(world.profile.terms)` once after loading, `term(key)` for the area
  terms (`l1`, `l1s`, `l3`, `l3s`, `metro`, `metros`, `nation`, `code`), German number formats `nf`, `nfCompact`, `nfEur`,
  `fix(v, d)`. Dictionaries `i18n/de.js` (core) and `i18n/de_ui.js` (panels); a key lives in
  one of them only. `format.js` keeps its export names (`money` and `yieldValue({unit: "eur"})` print euros).
* `camera.js`: `Camera` with `fit()`, `toScreen()`, `toWorld()`, `zoomAt()`, `panBy()`, `centerOn()`, `flyTo(x, y, scale, ms)`,
  `step(dt) → bool stillMoving`, `view()`.
* `render/*`: map drawing and banners. `main.js` owns input, state and wiring. `ui/*` owns DOM panels.
* The `state` object (owned by `main.js`, read by `render/*`): `cities`, `lens` (a lenses.json lens or null = terrain),
  `band` (`[t0, t1]` in normalised lens units 0..1, or null: cells outside are dimmed, see `applyLens`), `hoverCell`,
  `selectedCity` (a city object or null), `selectedState` (a state index, abbr, fips or `{index|abbr|fips}`, or null;
  resolved with `world.js` `stateIndex(w, ref)`), `showResources`.
* `render/snapshot.js`: `renderToCanvas(target, cam, w, state, nation, opts) → {cam, hits}` draws a full frame off-screen
  (share images, OG cards) without touching the on-screen cache. `target` is a canvas, OffscreenCanvas or 2D context;
  `opts`: `banners = true`, `overlay = true`, `dpr = 1`, `fit = "contain"|"cover"|"same"`, or an explicit `scale`, `x`, `y`.

## Browser extension API (window.__app; main.js "extension API", app/api.js)

Extensions live in `web/js/ext/<name>/index.js` and export `install(app)`; `ext/index.js` loads `cityView`, `advisors` and
`layers` (roads, rail, forts, ports, airports, wonders and trade routes), except those in `world.json.profile.disabled`:
in profile `de` only `layers` with roads, rail, ports and airports. The API:

**Data.**
* `app.data.<name>`: the core files (`world`, `cities`, `states`, `nation`, `lenses`, `resources`, `sources`) are loaded
  before anything runs. Optional files: `undefined` until loaded, `null` when missing (404) or invalid.
* `app.loadData(name) → Promise<data | null>`: loads `data/<name>.json` once (cached promise; later calls return the same
  promise) and sets `app.data[name]`. Emits `"data"` `{name, data}` when it arrives. `infrastructure` is requested
  automatically right after the first frame (in v2 also `military`, `wonders`, `trade`); `counties` (and in v2
  `citizens`, `districts`, `disasters`) only when something calls `loadData`. Files of modules in
  `profile.disabled` are not requested. `app.loadCounties()` = `app.loadData("counties")`.

**Static map layers** (art that belongs in the cached map, drawn once per cache render):

```js
const off = app.registerStaticLayer({
  id: "roads",                 // unique; registering the same id again replaces the layer
  z: 55,                       // where it draws among the built-in steps (app.layerZ / render/map.js Z)
  draw(ctx, vp, w, o) {},      // required. ctx starts in world km (saved/restored around the call)
  visible() { return on; },    // optional; false = not drawn, not hit-tested (part of the cache key)
  sig() { return "v1"; },      // optional; any string that changes when the art must re-render (cache key)
  minRpx: 6, maxRpx: Infinity, // optional zoom range in hex radius css px (drawn when minRpx <= Rpx < maxRpx)
  hit(xKm, yKm, Rpx) { return item | null; },   // optional hover / click test, pointer in world km
  tooltip(item) { return "<b>html</b>" | {text: "plain"} | null; },  // optional; a string is HTML: escape data yourself
  click(item, ev) { return true; },             // optional; true consumes the click (see below)
  warm(ctx, vp, w, o) {},      // optional; paint sprites for vp's zoom in idle time (stamps may land anywhere)
  snapshot: true,              // default true: drawn into share images too
});
off();   // or app.unregisterStaticLayer("roads" | layer)
```

* `o` = `{Rpx, s, dpr, lod, lens, selectedCity, showResources, snapshot, app, cells, range: {r0, r1, c0, c1},
  world(), screen(), toScreen(x, y) → [css px]}`. `cells` are the visible cell indices; `o.screen()` switches ctx to
  screen css px of the cache canvas (use `o.toScreen`), `o.world()` back. Use sprites (`render/art/sprites.js`
  getSprite/drawSprite) for anything richer than a few paths.
* Built-in z steps: `WATER 10`, `LAND 20` (land tiles), `GRID 30`, `GLYPHS 40` (terrain), `RIVERS_BORDERS 50`, `CITIES 60`
  (city tiles), `FOG 70` (edge mist), `RESOURCES 80` (screen-space icons), `LABELS 90` (state names). A layer with z
  between two steps draws after the lower one; equal to a step = right after it. Suggested slots: 45 terrain
  improvements, **55 roads and rail**, 58 restricted ground / protected land hatching, **65 sites** (ports, airports,
  forts, wonders, plaques), **85 trade routes** (above resources, under state names).
* The cache key includes every layer's id, `visible()` and `sig()`, so toggling or restyling re-renders the cache and
  nothing else does. Errors in `draw`/`hit`/`sig`/... are logged once per layer and the layer is skipped.
* **Performance**: nothing may animate continuously (an idle map draws no frames); keep each layer under ~3 ms per cache
  render at typical zooms (time it with `drawStatic(..., {layers: app.staticLayers(), timings: T})`: it reports
  `layer:<id>`); precompute geometry once (not per draw); cull to `vp`.
* `app.staticLayers()` lists the registered layers; `app.hitLayer(mx, my)` (screen css px) → `{layer: id, item} | null`.

**Hover and click.** The hover tooltip asks the layers (highest z first, only those drawn at the current zoom) after the
city banners: the first non-null `hit()` wins and its `tooltip(item)` is shown (the cell tooltip otherwise). The
`"hover"` event payload is `{cell, city, resource, x, y, layer, item}` (`layer` = id or null). A click builds
`ev = {cell, city, resource, state, x, y, pointerType, layer, item}`; outside a mode the layer's `click(item, ev)` goes
first (true consumes it), then the `"mapclick"` handlers, then the default (select city/state). While a mode is active
(City View, advisors) the `"mapclick"` handlers go first and the layer's `click` only after them.

**Map toggles.** `app.ui.addMapToggle({id, label, icon, get() → bool, set(on), title?, default?}) → remove()`: a switch
in the "Map" menu next to the Resources toggle in the lens dock (one button + a small menu, so it fits phones). `set` is
yours (flip the state your layer's `visible()` reads); main redraws. The hash key `layers` lists the switches that are on
(`#layers=roads,rail,military`, `layers=none`) and is written only while some switch differs from its default; switches
added after load are set from it, and ids whose extension has not loaded yet stay in the URL. `app.ui.mapToggles()` →
`[{id, label, on}]`. `app.ui.setMapToggle(id, on) → bool` switches one from code exactly as the menu would (redraw,
hash), e.g. an advisor's "show roads, rail and forts" button; false if no toggle has that id (yet).

**URL.** Core keys: `lens`, `city` (a cities.json id: metro code `DE001MC` or NUTS 3 code), `state`, `at`, plus
extension keys (`layers`, ...; `advisor` belongs to a switched-off extension).
* `#state=` accepts the NUTS 1 code (`DE2`, `de2`), the ISO abbr (`BY`, `by`) or the state name (`Bayern`); a link keeps
  the form it was opened with.
* `at=x,y,z`: `x`, `y` = the map-km point at the centre of the screen (rounded), and `z` = **log2(camera scale ÷
  home-fit scale)**, the zoom relative to the "whole country fits" view: `0` = home framing, `1` = twice as close,
  negative = zoomed out past it. It is relative so a link frames the same area on any screen size; it is *not* the
  absolute scale (css px per km) that `app.flyTo(x, y, scale)` and `camera.scale` use. Convert with
  `scale = fitScale × 2^z`. `at` is written only once the user (or an extension) has moved the camera.
* When the hash is written: during a fly-to the link names the **destination** right away (within one 350 ms debounce
  of the flight starting); after a pan or wheel zoom it catches up 350 ms after the camera settles; `app.setMode`
  writes it on the next task. Lens, selection and mode changes push a history entry (Back undoes them); camera moves
  replace the current one. `app.hash.flush()` writes immediately (Share calls it before copying).

**Optional state and debug handles** (not data contracts; don't rely on them from other extensions without asking):
* `state.cityBadges`: an optional `Map<city id, {label, color: "#rrggbb"}>` that `render/banners.js` reads to draw a
  city-type tab on banners that show their yield row. Filled by `ext/cityView` from districts.json; absent = no tabs.
* `app.cityView.model`: read-only getter on the City View's current model (debugging).
* `app.mapArt = {model, on, layers}`: added by `ext/layers` for debugging. `model` holds `installations`, `ports`,
  `airports`, `wonders`, each item `{data (the json row), cell, x, y}`. The layers' hit items have the shape
  `{kind: "fort"|"range"|"port"|"airport"|"wonder"|"route", data}` (route items: `data.route` with `a`/`b`); the
  advisors rely on that shape for map-to-dashboard links, so keep it.

**Who reads which fields.** (Both readers are switched off in profile `de`.) The advisors read every counties.json column
after `cell`, military.json `states`, districts.json `cities` and `counties`, and citizens.json `cities`; the City View
reads citizens.json, districts.json, military.json `cities`, trade.json zones and infrastructure.json `cbsa`. Update
`web/js/ext/advisors` and `web/js/ext/cityView` when renaming a field in those files.

**Lenses.** Legend ticks print numbers only (plus short units: %, €, min, /km²), in German number format; a longer
`unit` is printed once under the ticks, so keep `unit` a plain phrase ("Übernachtungen je Einwohner"), not part of the
number. The legend always shows `lens.note` and also the lens `resolution`;
`format: "category"` lenses get a swatch legend (see lenses.json).
