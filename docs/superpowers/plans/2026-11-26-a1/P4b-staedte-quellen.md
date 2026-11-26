# P4b Quellen für Städte (Metro, LAU, GeoNames, Urban Audit) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Vier Quellen liefern, was die Städte brauchen: Metropolregionen mit Mitgliedern (NUTS 2024), Gemeinden mit AGS, Einwohnern und NUTS 3 (samt AGS-Kreis → NUTS 3), Ortskoordinaten (GeoNames) und Urban-Audit-Punkte zur Kontrolle.

**Architecture:** Vier kleine Quellmodule; XLSX über `core.xlsx`, Kennungen über `core.nuts.to_2024`/`codes_to_2024`. Formate 00 §5.7.7–§5.7.10.

**Tech Stack:** Python 3.11+ Standardbibliothek, `unittest`.

**Spec:** Entwurf §6.3 (Metro-Datei, LAU-Brücke), §6.4 (Zeilen `eurostat_metro`, `eurostat_lau`, `geonames`, `gisco_urau`), §6.6; R §2, §3.2, §6; Übersicht `00-uebersicht.md` §5.3, §5.5, §5.7.7–§5.7.10.

**Paket:** P4b · Branch `a1/P4b` · hängt ab von: P2a, P2b · sonnet / medium

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/sources/{eurostat_metro,eurostat_lau,geonames,gisco_urau}.py`, `tests/test_city_sources.py`, `tests/fixtures/P4b/`.
- Nur Regionen mit `profile.get().in_area` (Gemeinden über ihren NUTS-3-Code).
- Übersetzung 2021→2024 nur auf Kennungen (Entwurf §6.3).
- `SourceInfo` deutsch, Lizenzen als „nicht geprüft“, wo nicht gelesen (GeoNames: CC BY 4.0 laut Projektseite – lesen und zitieren).
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Metro-Datei Stand 2016 = Deutschland 2021: nach Übersetzung hat `DE032M` Erfurt das Mitglied `DEG0T` (aus `DEG0F`), und kein Mitglied ist ein Altcode (Entwurf §6.3).
2. Ein Kreis darf nur einer Metro angehören; nach der Übersetzung `DEG0N`+`DEG0P` → `DEG0R` kann ein Code doppelt in derselben Metro landen (deduplizieren) – oder in zwei Metros (dann Fehler melden).
3. LAU-XLSX ist 20 MB; nur Blatt `DE` streamen, nicht alle Blätter.
4. AGS mit führender Null (`01001000`) bleibt Text; die XLSX kann sie als Zahl speichern → auf 8 Stellen auffüllen.
5. GeoNames `cities15000` hat Namen mit Zusätzen (`Frankfurt am Main`, `Halle (Saale)`); `asciiname` für den Abgleich mitliefern.

---

### Task 1: `eurostat_metro`

**Files:** Create `pipeline/sources/eurostat_metro.py`; Test `tests/test_city_sources.py`

- [ ] **Step 1: Failing test** (Fixture-XLSX mit Blatt „List of 2016 metroregions“, Spalten `NUTS_ID, MREG_CODE, Country code, Name of the metro region`; Zeilen: `DE300 DE001MC Berlin`, `DEG01 DE032M Erfurt`, `DEG0F DE032M Erfurt`, `AT130 AT001MC Wien`):
  ```python
  m = EurostatMetro().process()["metros"]
  self.assertEqual(set(m), {"DE001MC", "DE032M"})
  self.assertEqual(m["DE032M"], {"name": "Erfurt", "members": ["DEG01", "DEG0T"]})
  ```
- [ ] **Step 2:** FAIL → implementieren (URL aus Entwurf §6.4) → PASS. Commit `feat(sources): eurostat_metro`.

### Task 2: `eurostat_lau`

**Files:** Create `pipeline/sources/eurostat_lau.py`; Test `tests/test_city_sources.py`

- [ ] **Step 1: Failing test** (Fixture-XLSX, Blatt `DE`, Spalten `NUTS3, LAU CODE, LAU NAME NATIONAL, POPULATION, TOTAL AREA (m2), CITY ID`; Titelzeilen darüber; eine AGS als Zahl `1001000`):
  ```python
  d = EurostatLau().process()
  self.assertEqual(d["gemeinden"][0]["ags"], "01001000")
  self.assertEqual(d["kreise"]["01001"], "DEF01")
  self.assertAlmostEqual(next(g for g in d["gemeinden"] if g["ags"] == "08111000")["area_km2"], 207.35, places=2)
  ```
  Dazu ein Test: zwei Gemeinden mit gleichem AGS-Kreis, aber verschiedenen NUTS 3 → `ValueError` („AGS-Kreis 08111 in zwei NUTS-3-Regionen“).
- [ ] **Step 2:** FAIL → implementieren (URL aus R §3.2; Spaltennamen per `xlsx_records(path, "NUTS3", sheet="DE")`; Namensspalte: die nationale, falls vorhanden) → PASS. Commit `feat(sources): eurostat_lau`.

### Task 3: `geonames`

**Files:** Create `pipeline/sources/geonames.py`; Test `tests/test_city_sources.py`

- [ ] **Step 1: Failing test** (Fixtures: kleines `cities15000.zip` mit `cities15000.txt` (tab-getrennt, Spalten der GeoNames-Doku: 1 name, 2 asciiname, 4 lat, 5 lon, 8 country, 14 population) mit einer DE- und einer FR-Zeile; kleines `DE.zip` (Postleitzahlen) mit `DE.txt`):
  ```python
  d = GeoNames().process()
  self.assertEqual([c["name"] for c in d["cities"]], ["Halle (Saale)"])
  self.assertEqual(d["postal"][0], {"plz": "06108", "ort": "Halle (Saale)", "kreis_ags": "15002", "lon": 11.97, "lat": 51.48})
  ```
- [ ] **Step 2:** FAIL → implementieren (URLs `https://download.geonames.org/export/dump/cities15000.zip`, `https://download.geonames.org/export/zip/DE.zip`; Kreisschlüssel-Spalte laut `readme.txt` der Zip-Datei) → PASS. Commit `feat(sources): geonames`.

### Task 4: `gisco_urau`

**Files:** Create `pipeline/sources/gisco_urau.py`; Test `tests/test_city_sources.py`

- [ ] **Step 1: Failing test:** Fixture-GeoJSON mit einem Punkt `URAU_CODE DE012C`, `URAU_NAME Erfurt`, `NUTS3_2021 DEG01`, einem mit `NUTS3_2021 DEG0F` und einem österreichischen → zwei Einträge, `nuts3` = `DEG01` bzw. `DEG0T`.
- [ ] **Step 2:** FAIL → implementieren (URL `https://gisco-services.ec.europa.eu/distribution/v2/urau/geojson/URAU_LB_2021_4326.geojson`, Pfadmuster per HEAD prüfen) → PASS. Commit `feat(sources): gisco_urau`.

### Task 5: Echter Abruf

- [ ] **Step 1:** `uv run python -m pipeline fetch eurostat_metro eurostat_lau geonames gisco_urau && uv run python -m pipeline process eurostat_metro eurostat_lau geonames gisco_urau`.
- [ ] **Step 2:** Abnahmebefehl P4b aus 00 §6 → `69 400`.
- [ ] **Step 3:** Zusatzausgabe: Zahl der Kreise in Metros (Entwurf: 209), Mitglieder von `DE032M`, Zahl der Gemeinden, Zahl der `postal`-Zeilen.
- [ ] **Step 4:** Commit, falls Korrekturen nötig waren.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| 69 Metros, 400 Kreise in der LAU-Brücke | Abnahmebefehl P4b |
| Erfurt hat `DEG0T`, keine Altcodes | Ausgabe Task 5 Step 3 |
| 209 Kreise in Metros | Ausgabe Task 5 Step 3 (Abweichung erklären) |

## Selbstprüfung

- Formate 00 §5.7.7–§5.7.10; Konsumenten: P5b (alle vier), P6b (`eurostat_lau.kreise`).
