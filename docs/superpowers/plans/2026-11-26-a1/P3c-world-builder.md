# P3c Builder `world` für Deutschland – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `pipeline/build/world.py` baut die Karte aus den neuen Interims (GISCO, ETOPO, Natural Earth 1:10m, WorldCover) mit allen gebietsabhängigen Werten aus dem Profil, in EPSG:3035, und schreibt `world.json` v3 sowie `_world` nach 00 §5.8.

**Architecture:** Der Ablauf von `build()` bleibt (Projektion → Gitter → Eigentümer → Kreise → Höhen → Landbedeckung → Flüsse → Ausgabe). Ersetzt werden die Eingänge, die Konstanten (aus `profile.get()`) und die Landbedeckungstabelle (`COVER_SCHEMES`, zuerst nur `worldcover`). Alle Regeltexte deutsch. Getestet wird mit einem synthetischen Mini-Gebiet über gepatchte Interim-/Web-Verzeichnisse; echte Daten und Kalibrierung folgen in P3d.

**Tech Stack:** Python 3.11+ Standardbibliothek, `unittest`.

**Spec:** Entwurf §6.1 (Tabelle), §6.2, §6.7, §6.11 (`build/world.py`), §6.13 (world.json); P §1.3, §2.1; Übersicht `00-uebersicht.md` §5.1, §5.2, §5.7.1–§5.7.5, §5.8, §5.10.3.

**Paket:** P3c · Branch `a1/P3c` · hängt ab von: P2a, P2b (Interim-Formate von P3a/P3b nur als Vertrag) · opus / high

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/build/world.py` und `tests/test_world.py`.
- Keine Zahl, die vom Gebiet oder von R abhängt, steht als Konstante in `world.py`: Radius, Rand, Stichprobenabstand (`raster_step_km`), Relief, Talboden, Küstentiefe, Stadt-Schwelle, Flussrang, Vereinfachung (R/4), Projektion – alles aus `profile.get()`.
- Cover-IDs 0–11 und ihre Schlüssel bleiben (Vertrag); `tables.cover[].nlcd` heißt `worldcover`.
- `REQUIRES = ["gisco_nuts", "gisco_countries", "natural_earth", "etopo", "worldcover"]`, `PRODUCES = ["_world", "world.json"]`.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Mehrheitsregel der 7 Stichproben mit Ausland aus derselben GISCO-Quelle: ein Grenz-Hex Deutschland/Polen bekommt Eigentümer nach Mehrheit, Gleichstand nach dem Zentrum (wie bisher).
2. Kreisstädte kleiner als eine Zelle (z. B. Schwabach, Frankenthal): kein Stichprobentreffer – `county` des Hex bleibt der des Umlands, `county_samples` enthält sie nicht; das ist erwartet (Lenses legen sie per Mittelpunkt ab).
3. Hexe ohne WorldCover-Pixel (Rand des Rasters): `cover` 0 und `pct` 0, gezählt in der Ausgabe – nicht als Wasser.
4. Meer-Hex mit Mittelwert unter `coast_depth_m` (−50 m), aber Nachbar von Land: bleibt „Küste“.
5. `_world.projection` muss `MapProjection(**…)` rekonstruierbar sein (alle Builder nach P3c laden es so).

---

### Task 1: Tabellen und Klassifikation aus dem Profil

**Files:** Modify `pipeline/build/world.py:16–131`; Test `tests/test_world.py`

**Interfaces:**
- Consumes: `profile.get()` (`relief`, `urban_min_pct`).
- Produces:
  ```python
  COVER_SCHEMES: dict[str, dict]   # "worldcover": {"cover": [(id, key, name, color, codes, rule)], "groups": {...},
                                   #   "forest_id": {10: 3}, "group_id": {...}, "urban": (50,), "pct": {...}, "ignore": (0, 80)}
  def classify_relief(mean: float, std: float, relief: Relief | None = None) -> int
  def is_valley_floor(samples: list, relief: Relief | None = None) -> bool
  def dominant_cover(counts: Counter, land: int, scheme: str = "worldcover", urban_min_pct: int | None = None) -> int
  ```
- Schema `worldcover` (Entwurf §6.7): 10 → 3 `forest_mixed`; 20 → 4 `scrub`; 30 → 6 `pasture`; 40 → 7 `cropland`; 50 → 9 `urban` (Schwelle); 60 → 10 `barren`; 70 → 11 `ice`; 80 ignoriert; 90, 95 → 8 `wetland`; 100 → 5 `grassland`; 0 ignoriert. `pct`: `forest` (10), `crop` (40), `pasture` (30), `grass` (100), `shrub` (20), `wetland` (90, 95), `developed` (50). Farben je ID wie bisher (`world.py:62–74`).
- Deutsche Namen: 0 Keine, 1 Laubwald, 2 Nadelwald, 3 Mischwald, 4 Gebüsch und Heide, 5 Grasland, 6 Grünland, 7 Acker, 8 Feuchtgebiet, 9 Siedlung, 10 Kahlfläche, 11 Eis und Schnee; Wasser: Land, Meer, Küste, See; Relief: Flach, Hügel, Berge, Gipfel.

- [ ] **Step 1: Failing tests:**
  ```python
  def test_relief_uses_profile(self):
      r = profile.DE.relief
      self.assertEqual(world.classify_relief(300, r.hills_std_m - 1), world.FLAT)
      self.assertEqual(world.classify_relief(300, r.hills_std_m), world.HILLS)
      self.assertEqual(world.classify_relief(300, r.mountains_std_m), world.MOUNTAINS)
      self.assertEqual(world.classify_relief(r.peaks_mean_m, 0), world.PEAKS)
  def test_worldcover_dominant(self):
      self.assertEqual(world.dominant_cover(Counter({40: 60, 10: 40}), 100), 7)
      self.assertEqual(world.dominant_cover(Counter({50: profile.DE.urban_min_pct, 40: 70}), 100), 9)
      self.assertEqual(world.dominant_cover(Counter({10: 51, 30: 49}), 100), 3)
      self.assertEqual(world.dominant_cover(Counter({90: 30, 95: 30, 40: 40}), 100), 8)
      self.assertEqual(world.dominant_cover(Counter(), 0), 0)
  def test_cover_table_ids_and_codes(self):
      ids = [c[0] for c in world.COVER_SCHEMES["worldcover"]["cover"]]
      self.assertEqual(ids, list(range(1, 12)))
  ```
  Der bestehende `ValleyFloorTest` bleibt unverändert grün (Profil-Startwerte = Original 6/0,6/400/60).
- [ ] **Step 2:** `uv run python -m unittest tests.test_world -v` → FAIL.
- [ ] **Step 3:** Implementieren (NLCD-Tabellen `COVER`, `GROUPS`, `FOREST_ID`, `GROUP_ID`, `PCT` durch `COVER_SCHEMES` ersetzen; Funktionen mit Profil-Standardwerten).
- [ ] **Step 4:** PASS. Commit `feat(world): Klassifikation aus Profil, WorldCover-Schema`.

### Task 2: `build()` auf neue Eingänge

**Files:** Modify `pipeline/build/world.py:249–544`; Test `tests/test_world.py`

**Interfaces:**
- Consumes: Interims 00 §5.7.1–§5.7.5; `MapProjection(min_x, max_y, margin, kind=p.projection, params=p.projection_params, epsg=p.projection_epsg)` mit `native()` (00 §5.2); `HexGrid.covering(width, height, p.radius_km)`.
- Produces: `world.json` (00 §5.10.3) und `_world` (00 §5.8).

Festlegungen:
- Länder = `gisco_nuts.states`, sortiert nach `fips`; Kreise = `gisco_nuts.counties`, sortiert nach `geoid`; `county_state` = `state_fips`.
- Ausland = `gisco_countries.countries`; Seen = `natural_earth.lakes`; Flüsse mit `rank <= p.river_max_rank`, `simplify(piece, p.radius_km / 4)`.
- Projektion: `native()` aller Länderringe → `min_x`, `max_y`; Rand `p.margin_km`.
- Stichproben-Offsets `0.6 * p.radius_km` (wie bisher, R-relativ); Raster-Gitter `hex_lattice(p.radius_km, p.raster_step_km)`.
- Landbedeckung: `lon, lat = proj.inverse(x, y)`; `c = round((lon - x0) / dx)`, `r = round((lat - y0) / dy)` (kein `AlbersEllipsoid` mehr); Schema aus `worldcover["scheme"]`.
- Küste: `COAST_DEPTH_M` durch `p.coast_depth_m`.
- Sliver-Fix bleibt als generische Regel; Konsolentext deutsch.
- `world.json`: `"version": 3`, zusätzlich `"projection": proj.to_dict()`, `"profile": p.web_dict()`; `margin` = `p.margin_km`.
- `_world`: zusätzlich `"state_abbr"`.

- [ ] **Step 1: Failing test** `BuildSyntheticTest`: Temp-Verzeichnis, `mock.patch` auf `pipeline.core.store.INTERIM` und `pipeline.core.store.WEB_DATA`; Interims schreiben für ein Mini-Gebiet um (10° O, 51° N): zwei Länder `DE1`/`DE2` als Rechtecke je 0,6° × 0,4°, je ein Kreis `DE111`/`DE211`, ein Auslandsrechteck `CZ` östlich, ETOPO-Punkte im 0,02°-Raster (`DE1` flach 100 m; `DE2` mit ±150 m Streuung), WorldCover-Raster (`DE1` Acker 40, `DE2` Wald 10, ein 3×3-Block 50 in `DE1`), ein Fluss mit `rank` 5. Dann `world.build()` und prüfen:
  ```python
  w = json.loads((web / "world.json").read_text()); i = load("_world")
  self.assertEqual(w["version"], 3); self.assertEqual(w["projection"]["kind"], "laea")
  self.assertEqual(w["projection"]["epsg"], 3035); self.assertEqual(w["profile"]["id"], "de")
  self.assertEqual([s["abbr"] for s in w["states"]], ["BW", "BY"]); self.assertEqual(i["state_abbr"], ["BW", "BY"])
  self.assertEqual(w["grid"]["radius"], 8.0)
  own = Counter(o for o in w["owner"] if o >= 0); self.assertEqual(set(own), {0, 1})
  self.assertIn(-2, w["owner"])                                   # Ausland
  self.assertTrue(all("worldcover" in c for c in w["tables"]["cover"] if c["id"]))
  by_state = lambda s, arr: Counter(arr[k] for k, o in enumerate(w["owner"]) if o == s)
  self.assertEqual(by_state(0, w["cover"]).most_common(1)[0][0], 7)
  self.assertEqual(by_state(1, w["cover"]).most_common(1)[0][0], 3)
  self.assertGreater(by_state(1, w["relief"])[world.HILLS], 0); self.assertEqual(set(by_state(0, w["relief"])), {world.FLAT})
  MapProjection(**i["projection"])                                 # rekonstruierbar
  self.assertTrue(w["rivers"])
  ```
- [ ] **Step 2:** FAIL → Umbau.
- [ ] **Step 3:** PASS; `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.
- [ ] **Step 4:** Commit `feat(world): GISCO, WorldCover, LAEA und Profil`.

### Task 3: Deutsche Regeltexte

**Files:** Modify `pipeline/build/world.py` (`WATER_TABLE`, `WATER_NOTE`, `RELIEF_TABLE`, `RELIEF_NOTE`, Cover-Regeln, `COVER_NOTE`); Test `tests/test_world.py`

- [ ] **Step 1: Failing test:** Alle Texte in `tables` des synthetischen Laufs enthalten keines von `Census, NLCD, Chesapeake, 49th, lower 48, US `; die Relief-Regeln nennen die Profilwerte (z. B. `f"{profile.DE.relief.hills_std_m:g} m"` kommt in der Hügel-Regel vor); `COVER_NOTE` nennt „ESA WorldCover 2021“ und den Stichprobenabstand in km mit Dezimalkomma (`"0,67 km"`).
- [ ] **Step 2:** FAIL → Texte schreiben (Zahlen im Text deutsch formatiert, Werte aus dem Profil) → PASS.
- [ ] **Step 3:** Commit `feat(world): deutsche Regeltexte`.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| world.json v3 mit `projection` und `profile` | `BuildSyntheticTest` PASS |
| keine gebietsabhängigen Konstanten mehr | `grep -nE "25\.0|200\.0|CONUS|AlbersEllipsoid|NLCD" pipeline/build/world.py` → keine Treffer (Ausgabe zeigen) |
| deutsche Texte | Task-3-Test PASS |
| Gesamtsuite | `OK (skipped=7)` |

## Selbstprüfung

- Entwurf §6.11 `build/world.py`: Profilwerte, GISCO statt Census/NE-Länder, WorldCover statt NLCD (`443–457`), deutsche Regeltexte, Ausgabe `projection` und `profile` → Tasks 1–3.
- Entwurf §6.1-Tabelle: Ausschnitt, Radius, Rand, Projektion, Stichprobenabstand, Relief, Stadt-Schwelle, Küste, Flussrang/Vereinfachung → aus dem Profil in Task 2.
- `COVER_SCHEMES` ist die Stelle, die P3b Variante B ergänzt (00 §4).
