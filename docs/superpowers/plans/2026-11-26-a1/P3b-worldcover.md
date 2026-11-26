# P3b Landbedeckung (WorldCover) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ein kleiner TIFF-Leser und die Quelle `worldcover` liefern ein Landbedeckungsraster für Deutschland plus Rand im Interim-Format 00 §5.7.5.

**Architecture:** `pipeline/core/tiff.py` liest IFDs, GeoTIFF-Tags und Deflate-Kacheln aus Bytes (Funktion zum Lesen von Bereichen wird übergeben, damit Tests ohne Netz laufen). `pipeline/sources/worldcover.py` lädt per HTTP-Range nur Kopf und benötigte Kacheln der in M1 gewählten Übersichtsstufe und setzt daraus ein Zeichen-Raster wie NLCD (`rows: [str]`, `legend`).

**Variante:** Der Orchestrator nennt beim Start „A“ (M1 gelungen) oder „B“ (M1 gescheitert). Nur die genannte Variante ausführen.

**Tech Stack:** Python 3.11+ Standardbibliothek (`struct`, `zlib`), `unittest`.

**Spec:** Entwurf §6.7, §7 (M1), §6.14 („TIFF-IFD-Leser an einer synthetischen Datei“); R §1.2–1.3; `docs/research/machbarkeit-worldcover.md` (M1-Notiz, Pflichtlektüre); Übersicht `00-uebersicht.md` §4, §5.7.5.

**Paket:** P3b · Branch `a1/P3b` · hängt ab von: P2a, M1 (Variante B zusätzlich P3c) · sonnet / high

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur die Dateien aus 00 §3.3, Zeile P3b.
- Nur Python-Standardbibliothek. Tests ohne Netz.
- Klassencodes bleiben exakt (kein Mittelwert, keine Interpolation).
- Übersichtsstufe, Kachelliste und Affinität aus der M1-Notiz; weicht der Abruf davon ab, gilt der Abruf, der Bericht nennt es.
- Interim-Größe ≤ 30 MB; wird es größer, die nächstgröbere Stufe nehmen und im Bericht begründen.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Pixelmitte: Das Interim speichert die **Mitte** von Pixel (0, 0); GeoTIFF-Tiepoints beziehen sich auf die Ecke (PixelIsArea) – halber Pixel Unterschied.
2. Kachelränder: Die letzte Kachelspalte/-zeile ist nur teilweise belegt (z. B. 1125 Pixel in 2×1024er-Kacheln); nur den belegten Teil übernehmen.
3. Mosaik aus 3°-Kacheln mit gleicher Stufe: Spalten- und Zeilenversatz je Kachel aus ihrem Namen (`N51E009`) ableiten, nicht aus der Ladereihenfolge.
4. Fehlende Kacheln (Meer ohne Datei) → Code 0 („keine Daten“), nicht 80.
5. Predictor 2 (horizontal differencing) muss erkannt und rückgängig gemacht werden, auch wenn M1 Predictor 1 fand.

---

### Task 1 (A und B): TIFF-Leser

**Files:** Create `pipeline/core/tiff.py`, `tests/test_tiff.py`

**Interfaces:**
- Produces:
  ```python
  @dataclass
  class Ifd:
      width: int; height: int; tile_w: int; tile_h: int
      offsets: list[int]; counts: list[int]; compression: int; predictor: int
      tiepoint: tuple[float, ...] | None; scale: tuple[float, ...] | None; geokeys: dict[int, int] | None
  def read_ifds(read: Callable[[int, int], bytes]) -> list[Ifd]      # read(offset, length) -> bytes
  def tile_index(ifd: Ifd, tx: int, ty: int) -> int
  def decode_tile(data: bytes, ifd: Ifd) -> bytes                     # Compression 1 oder 8; Predictor 1 oder 2
  ```

- [ ] **Step 1: Failing tests:** Im Test eine synthetische TIFF-Datei mit `struct` bauen: little endian, zwei IFDs (8×8 und 4×4 Pixel, Kacheln 4×4, uint8, Deflate), Tags 33550/33922/34735 mit EPSG 4326. Prüfen:
  ```python
  ifds = tiff.read_ifds(lambda o, n: blob[o:o + n])
  self.assertEqual([(i.width, i.height) for i in ifds], [(8, 8), (4, 4)])
  self.assertEqual(ifds[0].geokeys[2048], 4326)
  px = tiff.decode_tile(blob[ifds[0].offsets[1]:][:ifds[0].counts[1]], ifds[0])
  self.assertEqual(px[:4], bytes([10, 10, 40, 40]))      # bekannte Werte der Kachel (1, 0)
  ```
  Ein zweiter Test mit Predictor 2 und ein dritter mit big endian (`MM`).
- [ ] **Step 2:** `uv run python -m unittest tests.test_tiff -v` → FAIL.
- [ ] **Step 3:** Implementieren → PASS.
- [ ] **Step 4:** Commit `feat(core): kleiner GeoTIFF-Leser`.

### Task 2A: Quelle `worldcover`

**Files:** Create `pipeline/sources/worldcover.py`, `tests/test_worldcover.py`

**Interfaces:**
- Consumes: `tiff.read_ifds`, `tiff.decode_tile`, `profile.get().bbox_lonlat`.
- Produces: Interim `worldcover` (00 §5.7.5), `LEGEND = {0: ".", 10: "t", 20: "s", 30: "g", 40: "c", 50: "b", 60: "k", 70: "i", 80: "w", 90: "f", 95: "m", 100: "l"}`.

Fenster: das Kartenrechteck plus Rand, höchstens `bbox_lonlat`; konkret lon 5,0–16,0, lat 46,5–55,5 (Deutschland 5,87–15,04 / 47,27–55,06 plus 64 km Rand), Kachelnamen aus `esa_worldcover_grid.geojson` oder aus dem 3°-Raster.

- [ ] **Step 1: Failing tests** (synthetische Kachel-Blobs aus Task 1 als Fixture, `pipeline.core.source.RAW` gepatcht):
  ```python
  def test_mosaic_two_tiles(self):
      d = WorldCover().process()
      self.assertEqual(d["scheme"], "worldcover")
      self.assertLess(d["dy"], 0)
      r = round((51.75 - d["y0"]) / d["dy"]); c = round((10.70 - d["x0"]) / d["dx"])
      self.assertEqual(d["legend"][d["rows"][r][c]], 10)
  def test_missing_tile_is_nodata(self):
      ...  # Pixel in einer nicht vorhandenen Kachel → legend[char] == 0
  def test_center_of_pixel(self):
      ...  # x0 == tiepoint_lon + dx / 2
  ```
- [ ] **Step 2:** FAIL → implementieren: `fetch` lädt je 3°-Kachel den Kopf (Range der ersten 64 kB, bei Bedarf mehr) und je benötigter Kachel der Stufe einen Range-Request (`self.download(url, rel, headers={"Range": f"bytes={o}-{o + n - 1}"})`, `rel = f"v200/{name}/L{level}_{k}.bin"`); `process` setzt das Mosaik zusammen. `_files` listet alle gelesenen Rohdateien. `SourceInfo` deutsch; Lizenz aus der M1-Notiz.
- [ ] **Step 3:** PASS. Commit `feat(sources): worldcover (ESA WorldCover 2021)`.
- [ ] **Step 4:** Echter Lauf: `uv run python -m pipeline fetch worldcover && uv run python -m pipeline process worldcover`; Abnahmebefehl P3b aus 00 §6 → `worldcover True`; Interimgröße mit `ls -l data/interim/worldcover.json`; die fünf M1-Testpunkte (Bodensee 80, München 50, Harz 10, Hamburg 50, Börde 40) mit einem `uv run python -c …`-Einzeiler aus dem Interim lesen und ausgeben.
- [ ] **Step 5:** Commit (falls Step 4 Korrekturen brauchte).

### Task 2B (nur Variante B): DLR-Corine-WMS, Schema `clc`

Nur wenn der Orchestrator Variante B nennt; startet nach P3c.

**Files:** Create `pipeline/sources/worldcover.py` (Quelle behält `id="worldcover"`, damit `world.REQUIRES` gleich bleibt; Titel „CORINE Land Cover 2006 (DLR-WMS)“; Interim `{"scheme": "clc", …}` wie 00 §5.7.5), Modify `pipeline/build/world.py` (nur Eintrag `"clc"` in `COVER_SCHEMES`), Tests in `tests/test_worldcover.py`.

- [ ] **Step 1:** GetMap PNG in EPSG:4326 für das Fenster oben, Layer und Auflösung nach M1-Notiz; PNG mit `zlib` dekodieren (8-bit Palette); Palettenindex → CLC-Code über GetLegendGraphic bzw. die Legende aus der M1-Notiz; Test mit synthetischem PNG.
- [ ] **Step 2:** `COVER_SCHEMES["clc"]` nach P §2.2 (CLC-Klassen → Cover-IDs 1–11, Laub 311 → 1, Nadel 312 → 2, Misch 313 → 3; Codes gegen die CLC-Legende prüfen), Test in `tests/test_worldcover.py`, der `world.dominant_cover` mit dem Schema `clc` aufruft.
- [ ] **Step 3:** Echter Lauf wie 2A Step 4 mit den passenden Erwartungscodes (Bodensee 512, München 111/112, Harz 31x).
- [ ] **Step 4:** Commit `feat(sources): Corine-Rückfall über DLR-WMS`.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| TIFF-Leser liest synthetische Datei | `tests.test_tiff` PASS |
| Interim vorhanden, Schema stimmt | Abnahmebefehl P3b (00 §6) |
| Georeferenz stimmt an fünf Punkten | Ausgabe Task 2A Step 4 (gelesene Codes) |
| Größe im Rahmen | `ls -l data/interim/worldcover.json` |

## Selbstprüfung

- Interim-Felder `scheme, level, x0, y0, dx, dy, cols, rows, legend` = 00 §5.7.5; P3c greift mit `round((lon - x0) / dx)`, `round((lat - y0) / dy)` zu.
- Entwurf §6.14 TIFF-Test → Task 1.
