# P3a Weltquellen (GISCO, ETOPO, Natural Earth) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die Quellen für Grenzen, Ausland, Höhen, Flüsse und Seen liefern Interims für Deutschland nach 00 §5.7.1–§5.7.4.

**Architecture:** Zwei neue Quellmodule (`gisco_nuts`, `gisco_countries`) nach dem Muster von `census_boundaries.py`; `etopo.py` und die Klasse `NaturalEarth` lesen Fenster und Schrittweite aus dem Profil. Interims haben bewusst die Form der US-Vorgänger, damit `world.py` (P3c) wenig ändert.

**Tech Stack:** Python 3.11+ Standardbibliothek, `unittest`; GISCO-GeoJSON, NOAA ERDDAP, Natural Earth (GitHub, angeheftetes Tag).

**Spec:** Entwurf §6.3, §6.4 (Zeilen `gisco_nuts`, `gisco_countries`, `etopo`, `natural_earth`), §6.7 (ETOPO STRIDE 1); R §0 Z. 1, §1; P §1.3; Übersicht `00-uebersicht.md` §5.1, §5.3, §5.7.1–§5.7.4.

**Paket:** P3a · Branch `a1/P3a` · hängt ab von: P2a, P2b · sonnet / medium

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur die Dateien aus 00 §3.3, Zeile P3a; in `natural_earth.py` nur Klasse `NaturalEarth` und `BBOX` (die Klasse `NaturalEarthRoads` gehört P7).
- Nur Python-Standardbibliothek; Tests ohne Netz: Fixture-Dateien unter `tests/fixtures/P3a/`, `pipeline.core.source.RAW` per `mock.patch` auf ein Temp-Verzeichnis.
- `SourceInfo` deutsch (Titel, Beschreibung, `used_for`); Lizenz als „nicht geprüft“ kennzeichnen, wo nicht auf der Quellseite gelesen (Entwurf §6.4).
- Gebietsfilter `profile.get().in_area`, Fenster `profile.get().bbox_lonlat`, Schrittweite `profile.get().etopo_stride`.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. GISCO-Pfadmuster ist [A] (Entwurf §6.4): erst per HEAD prüfen; bei 404 die Dateiliste `https://gisco-services.ec.europa.eu/distribution/v2/nuts/nuts-2024-files.json` lesen und den Namen von dort nehmen.
2. MultiPolygon-Kreise (Inseln in Nord- und Ostsee): Schwerpunkt vom **größten** Ring, nicht vom ersten.
3. ERDDAP mit STRIDE 1 kann die Antwortgröße begrenzen (Entwurf §6.7, Risiko 8): Abfrage in Breitenbänder teilen, Doppelte an Bandgrenzen verwerfen.
4. `ne_10m_*_europe`-Dateien sind ungeprüft (Entwurf §6.4): existieren sie am Tag `v5.1.2` nicht, nur die globalen 10m-Dateien; existiert auch 10m nicht, 50m wie bisher – Fall im Bericht nennen.
5. Ausland ohne Deutschland: `CNTR_ID == profile.country` fällt weg, sonst wird Deutschland doppelt Land.

---

### Task 1: `gisco_nuts`

**Files:** Create `pipeline/sources/gisco_nuts.py`, `tests/test_world_sources.py`

**Interfaces:**
- Consumes: `nuts.NUTS1_ABBR`, `profile.get()`, `geo.load_geojson`, `geo.geojson_rings`.
- Produces: Interim `gisco_nuts` nach 00 §5.7.1; Funktion `def ring_centroid(ring: list[tuple[float, float]]) -> tuple[float, float]` (flächengewichtet, Schnürsenkelformel) im Modul.

- [ ] **Step 1: Failing tests** (Fixture: GeoJSON mit LEVL_1 `DE1`, `DE2`, `AT1` und LEVL_3 `DE111` als Polygon, `DEF0A` als MultiPolygon mit einer kleinen und einer großen Insel, `AT130`):
  ```python
  def test_process_filters_and_shapes(self):
      d = GiscoNuts().process()
      self.assertEqual([s["fips"] for s in d["states"]], ["DE1", "DE2"])
      self.assertEqual(d["states"][0]["abbr"], "BW")
      self.assertEqual({c["geoid"] for c in d["counties"]}, {"DE111", "DEF0A"})
      c = next(c for c in d["counties"] if c["geoid"] == "DE111")
      self.assertEqual(c["state_fips"], "DE1"); self.assertEqual(c["name"], "Stuttgart, Stadtkreis")
      self.assertEqual(d["nuts_version"], 2024)
  def test_centroid_uses_largest_ring(self):
      c = next(c for c in GiscoNuts().process()["counties"] if c["geoid"] == "DEF0A")
      self.assertAlmostEqual(c["lon"], <Mitte der großen Insel>, places=3)
  def test_ring_centroid_square(self):
      self.assertEqual(ring_centroid([(0, 0), (2, 0), (2, 2), (0, 2), (0, 0)]), (1.0, 1.0))
  ```
- [ ] **Step 2:** `uv run python -m unittest tests.test_world_sources -v` → FAIL.
- [ ] **Step 3:** Implementieren. URLs: `https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/NUTS_RG_10M_2024_4326_LEVL_1.geojson` und `…_LEVL_3.geojson`; Felder `NUTS_ID`, `CNTR_CODE`, `NUTS_NAME`, `LEVL_CODE`. `vintage` „GISCO NUTS 2024, 1:10 Mio.“.
- [ ] **Step 4:** PASS. Commit `feat(sources): gisco_nuts`.

### Task 2: `gisco_countries`

**Files:** Create `pipeline/sources/gisco_countries.py`; Test `tests/test_world_sources.py`

- [ ] **Step 1: Failing test:** Fixture mit `DE`, `FR`, `NL` (in `bbox_lonlat`) und `PT` (außerhalb) → `[c["id"] for c in process()["countries"]] == ["FR", "NL"]`; `name` deutsch, falls die Datei ein deutsches Namensfeld hat (`NAME_GERM`), sonst `NAME_ENGL`.
- [ ] **Step 2:** FAIL → implementieren (URL `…/distribution/v2/countries/geojson/CNTR_RG_10M_2024_4326.geojson`) → PASS.
- [ ] **Step 3:** Commit `feat(sources): gisco_countries`.

### Task 3: ETOPO aus dem Profil

**Files:** Modify `pipeline/sources/etopo.py`; Test `tests/test_world_sources.py`

**Interfaces:** Produces `def band_urls(bbox: tuple, stride: int, band_deg: float = 2.0) -> list[tuple[str, str]]` (URL, Dateiname) und unverändertes Interim-Format.

- [ ] **Step 1: Failing tests:**
  ```python
  def test_bands_cover_window(self):
      urls = band_urls((2.0, 45.0, 18.0, 57.0), 1)
      self.assertEqual(len(urls), 6)
      self.assertIn("altitude%5B(45.0):1:(47.0)%5D%5B(2.0):1:(18.0)%5D", urls[0][0])
      self.assertTrue(urls[-1][1].endswith("_stride1.csv"))
  def test_process_drops_band_duplicates(self):   # zwei Fixture-CSV mit gemeinsamer Zeile lat 47.0
      d = Etopo().process()
      self.assertEqual(len(set(zip(d["lat"], d["lon"]))), len(d["lat"]))
  ```
- [ ] **Step 2:** FAIL → implementieren (`fetch` lädt alle Bänder; `process` liest alle, verwirft doppelte `(lat, lon)`; `vintage` „ETOPO1, 1 Bogenminute, Schrittweite <STRIDE>“; `SourceInfo` deutsch) → PASS.
- [ ] **Step 3:** Commit `feat(sources): ETOPO-Fenster und Schrittweite aus dem Profil`.

### Task 4: Natural Earth 1:10m für Seen und Flüsse

**Files:** Modify `pipeline/sources/natural_earth.py` (Klasse `NaturalEarth`, `BBOX = profile.get().bbox_lonlat`); Test `tests/test_world_sources.py`

- [ ] **Step 1: Prüfabruf:** HEAD auf `https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/<name>.geojson` für `ne_10m_lakes`, `ne_10m_lakes_europe`, `ne_10m_rivers_lake_centerlines`, `ne_10m_rivers_europe`. Ergebnis (Status je Datei) in den Commit-Text und den Bericht.
- [ ] **Step 2: Failing test:** Fixture mit je einem See/Fluss innen und außen → `process()` hat genau die Schlüssel `{"lakes", "rivers", "vintage", "_files"}`, nur die inneren Objekte, `rank` aus `scalerank`.
- [ ] **Step 3:** FAIL → `FILES` auf die vorhandenen 10m-Dateien aus Step 1, Länderteil entfernen, Texte deutsch → PASS.
- [ ] **Step 4:** Commit `feat(sources): Natural Earth 1:10m Seen und Flüsse für Deutschland`.

### Task 5: Echter Abruf

- [ ] **Step 1:** `uv run python -m pipeline fetch gisco_nuts gisco_countries etopo natural_earth` und `… process gisco_nuts gisco_countries etopo natural_earth` (Laufzeiten und Dateigrößen notieren).
- [ ] **Step 2:** Abnahmebefehl P3a aus 00 §6 → `16 400`.
- [ ] **Step 3:** `uv run python -c "from pipeline.core.store import load_interim as l;e=l('etopo');print(len(e['alt']), min(e['lat']), max(e['lat']))"` → etwa 0,7 Mio. Punkte, 45.0, 57.0.
- [ ] **Step 4:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`; Commit nur, falls Step 1 Code-Korrekturen brauchte.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| 16 Länder, 400 Kreise | Abnahmebefehl P3a (00 §6) |
| ETOPO-Fenster mit STRIDE 1 vollständig | Ausgabe Task 5 Step 3 |
| welche NE-Dateien es gibt | HEAD-Ergebnisse Task 4 Step 1 |
| GISCO-URL gültig | HTTP-Status aus Task 5 Step 1 (Fetch-Log) |

## Selbstprüfung

- Interims entsprechen 00 §5.7.1–§5.7.4 (Schlüssel `states/counties`, `countries`, `lakes/rivers`, `lat/lon/alt`); Konsument P3c.
- Der Sliver-Fix-Grund (Census vs. NE) entfällt, weil Inland und Ausland aus GISCO kommen (Entwurf §6.11) – P3c prüft das.
