# M1 Machbarkeit Landbedeckung (ESA WorldCover) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Belegen oder widerlegen, dass ESA WorldCover 2021 (AWS-COG) für Deutschland korrekt georeferenzierte Klassencodes in vertretbarer Größe liefert, und das Ergebnis als Notiz festhalten.

**Architecture:** Ein Wegwerf-Skript `spikes/m1_worldcover.py` (nur Standardbibliothek, `python3 -I`) liest per HTTP-Range die TIFF-Kopfdaten (IFD, GeoKeys, ModelTiepoint/PixelScale) und einzelne Kacheln einer Übersichtsstufe. Kein Produktcode. Ergebnis: `docs/research/machbarkeit-worldcover.md`.

**Tech Stack:** Python-Standardbibliothek (`urllib.request`, `struct`, `zlib`, `json`).

**Spec:** `docs/superpowers/specs/2026-11-26-deutschland-karte-design.md` §6.7, §7 (Zeile M1); R §1.2; Übersicht `00-uebersicht.md` §4, §5.7.5.

**Paket:** M1 · Branch `a1/M1` · hängt ab von: P0 · sonnet / high

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `spikes/m1_worldcover.py` und `docs/research/machbarkeit-worldcover.md`.
- Downloads in einen eigenen leeren Ordner im Scratchpad, nicht ins Repository; Skript mit `python3 -I` ausführen.
- Keine Anmeldung, kein API-Schlüssel (Entwurf §2 Anti-Ziel).
- Jede Aussage der Notiz ist entweder mit Abruf belegt (URL, HTTP-Status, Bytes, Datum) oder als „nicht belegt“ markiert.

## Review Focus

1. Pixelmitte vs. Pixelecke: ModelTiepoint bezieht sich laut GeoTIFF auf die Pixelecke (RasterPixelIsArea); ein halber Pixel Versatz verfälscht kleine Testpunkte.
2. Übersichtsstufen haben eigene Pixelgrößen; die Affinität der Stufe k ist die der Vollauflösung × (Breite_0 / Breite_k).
3. Resampling: Eine Stufe mit Mittelwert-Resampling enthält Codes außerhalb {0,10,20,…,100}; das ist ein Abbruchkriterium.
4. Kachelgrenzen: Ein Testpunkt nahe einer 3°-Kachelkante muss aus der richtigen Kachel gelesen werden.
5. Größe: Hochrechnung für Deutschland plus Rand (lon 5,5–15,5, lat 47–55,5) je Stufe, nicht nur für eine Kachel.

---

### Task 1: Kopf lesen und Georeferenz bestimmen

**Files:** Create `spikes/m1_worldcover.py`

- [ ] **Step 1:** Funktion `read_ifds(url) -> list[dict]` (Range-Requests, little/big endian, Tags 256/257/322/323/324/325/259/317/339/33550/33922/34735/42113). Für Kachel `N51E009` ausführen.
- [ ] **Step 2:** Aus GeoKeyDirectory (34735) das CRS lesen (GeographicTypeGeoKey 2048 bzw. ProjectedCSTypeGeoKey 3072), RasterType (1025). Erwartet [A]: EPSG:4326, PixelIsArea. Ausgabe protokollieren.
- [ ] **Step 3:** Affinität je Stufe 0–6 berechnen (Ursprung aus 33922, Pixelgröße aus 33550 skaliert). Ausgabe als Tabelle Stufe / Breite / Pixelgröße in Grad und km bei 51° N.

### Task 2: Stichprobe der Codes an bekannten Punkten

- [ ] **Step 1:** Funktion `pixel(lon, lat, level) -> int` (richtige Kachel aus dem Namen `N{lat}E{lon}` der 3°-Kachel, Kachel-Index, `zlib.decompress`, Predictor beachten).
- [ ] **Step 2:** Für Stufe 3, 4, 5 und 6 diese Punkte lesen und gegen die Erwartung halten:

  | Punkt | lon, lat | erwartet |
  |---|---|---|
  | Bodensee | 9.40, 47.60 | 80 |
  | Innenstadt München | 11.575, 48.137 | 50 |
  | Harz, Wald | 10.70, 51.75 | 10 |
  | Hamburg Innenstadt | 9.99, 53.55 | 50 |
  | Magdeburger Börde (Acker) | 11.30, 52.05 | 40 |

- [ ] **Step 3:** Für jede gelesene Kachel die Menge der vorkommenden Codes ausgeben. Nur Werte aus {0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100} → kein Mittelwert-Resampling.

### Task 3: Größe und Lizenz

- [ ] **Step 1:** Kachelliste aus `https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/esa_worldcover_grid.geojson` für lon 5,5–15,5 / lat 47–55,5 bestimmen; je Stufe 3–6 die Summe der Kachelbytes (aus TileByteCounts) berechnen.
- [ ] **Step 2:** Lizenztext auf der ESA-Seite lesen (`https://esa-worldcover.org/en/data-access` o. ä., sonst Produkt-Readme im Bucket) und wörtlich höchstens einen Satz zitieren.
- [ ] **Step 3:** Empfehlung der Stufe: die gröbste Stufe mit Pixelgröße ≤ R/12 ≈ 0,67 km (N-S), sofern Größe ≤ ~100 MB.

### Task 4: Notiz und Commit

**Files:** Create `docs/research/machbarkeit-worldcover.md`

- [ ] **Step 1:** Notiz mit den Abschnitten `## Frage`, `## Ergebnis` (erste Zeile: „gelungen“ oder „gescheitert: <Abbruchkriterium>“), `## Belege` (Tabellen aus Task 1–3, je Abruf URL, Status, Bytes, Datum 2026-11-26), `## Nicht belegt`, `## Folgen` (empfohlene Stufe, Interim-Parameter für 00 §5.7.5: `level`, `x0`, `y0`, `dx`, `dy`; geschätzte Interimgröße).
- [ ] **Step 2:** Abbruchkriterien aus Entwurf §7 einzeln mit „erfüllt / nicht erfüllt“ aufführen: CRS nicht ermittelbar; Punkte falsch; Mittelwert-Resampling; Lizenz verbietet Weitergabe; Gesamtgröße > ~100 MB.
- [ ] **Step 3:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` → unverändert zum Start (kein Produktcode berührt).
- [ ] **Step 4:** Commit `spike: M1 WorldCover-Machbarkeit` (Skript + Notiz).

**Rückfallebene bei „gescheitert“** (nur in der Notiz festhalten, nicht umsetzen): 1) DLR-Corine-WMS `https://geoservice.dlr.de/eoc/land/wms`, Layer `CORINE_LAND_COVER_2006_100x100_ETRS89` o. ä.: per GetMap ein 8-bit-Palettenbild abrufen und prüfen, ob GetLegendGraphic die Paletten-Indizes den CLC-Codes zuordnet (R §1.3); 2) NASA GIBS MODIS-IGBP. Die Notiz nennt, was davon ein kurzer Abruf belegt.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| CRS und RasterType | Skriptausgabe Task 1 Step 2 |
| Testpunkte richtig je Stufe | Tabelle Task 2 Step 2 mit gelesenen Codes |
| kein Mittelwert-Resampling | Codemengen Task 2 Step 3 |
| Größe je Stufe | Summen Task 3 Step 1 |
| Lizenz | Zitat mit URL, Task 3 Step 2 |

## Selbstprüfung

- Alle fünf Abbruchkriterien aus Entwurf §7 haben einen Prüfschritt.
- Die Notiz liefert die Werte, die P3b (00 §5.7.5) braucht.
