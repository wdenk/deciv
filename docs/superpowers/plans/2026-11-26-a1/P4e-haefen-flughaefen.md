# P4e Quellen `ports_eu` und `airports_eu` – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deutsche Seehäfen mit Umschlag (metrische Tonnen) und Koordinaten sowie Flughäfen mit Fluggästen, Fracht und Koordinaten liegen als Interims vor (00 §5.7.15–§5.7.16).

**Architecture:** Eurostat-Bulk-TSV (`mar_go_aa`, `avia_paoa`, `avia_gooa`) über `core.eurostat.read_bulk_tsv`, gefiltert beim Streamen auf deutsche Codes; Koordinaten aus UN/LOCODE und Natural Earth (Häfen) bzw. OurAirports (Flughäfen).

**Tech Stack:** Python 3.11+ Standardbibliothek, `pipeline.core.eurostat`, `unittest`.

**Spec:** Entwurf §6.4 (Zeilen `ports_eu`, `airports_eu`), §6.10; R §7, §9 Punkt 13; Übersicht `00-uebersicht.md` §5.6, §5.7.15–§5.7.16.

**Paket:** P4e · Branch `a1/P4e` · hängt ab von: P2a, P2b · sonnet / medium

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/sources/{ports_eu,airports_eu}.py`, `tests/test_hub_sources.py`, `tests/fixtures/P4e/`.
- Tonnen metrisch (`THS_T` × 1000); Fluggäste als Personen; Fracht in Tonnen.
- Häfen ohne Koordinate bleiben im Interim mit `lon`/`lat` `null` (der Builder zählt und verwirft sie, Entwurf §6.10).
- Nur Seehäfen aus `mar_go_aa` (Binnenhäfen fehlen in A1, Entwurf §6.10); Pseudocodes (`DE_1`, `DE_0…`, Sammelcodes) fallen weg.
- `SourceInfo` deutsch; Lizenzen „nicht geprüft“ (UN/LOCODE, OurAirports).
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. UN/LOCODE-Koordinaten `5331N 00956E` = Grad + Minuten, nicht Dezimalgrad.
2. `avia_paoa` ist groß (≈ 60 MB): nur Zeilen mit `rep_airp` `DE_…` behalten, beim Lesen filtern.
3. Join Eurostat-Flughafencode `DE_EDDF` → OurAirports `icao_code` bzw. `ident` (R §7: ungeprüft) – Trefferquote ausgeben.
4. Jahr: jüngstes Jahr mit Werten für Hamburg bzw. Frankfurt; `passengers_prev` = Vorjahr.
5. Hafen-Namen: aus der Eurostat-Codeliste (Label) oder UN/LOCODE-Name, deutsch belassen („Hamburg“, „Bremerhaven“).

---

### Task 1: `ports_eu`

**Files:** Create `pipeline/sources/ports_eu.py`; Test `tests/test_hub_sources.py`

**Interfaces:** Produces Interim 00 §5.7.15; `def locode_coord(text: str) -> tuple[float, float] | None` im Modul.

- [ ] **Step 1: Failing tests:**
  ```python
  def test_locode_coord(self):
      lon, lat = locode_coord("5331N 00956E"); self.assertAlmostEqual(lat, 53.5167, places=4); self.assertAlmostEqual(lon, 9.9333, places=4)
      self.assertIsNone(locode_coord(""))
  def test_process(self):   # Fixture: mar_go_aa-TSV (DE_1DEHAM, DE_1DEBRV, DE_1 Pseudocode, NL_1NLRTM), code-list.csv, ne_10m_ports.geojson
      p = {x["id"]: x for x in PortsEu().process()["ports"]}
      self.assertEqual(set(p), {"DEHAM", "DEBRV"})
      self.assertEqual(p["DEHAM"]["tons"], 61234500.0)
      self.assertEqual(p["DEHAM"]["coord_source"], "unlocode")
      self.assertIsNone(p["DEBRV"]["lon"])        # in der Fixture ohne Koordinate
  ```
  Dimensionen `mar_go_aa` vor dem Bau per Kopfzeile bestätigen (erwartet: `freq, unit, direct, rep_mar`; `direct` ∈ TOTAL/IN/OUT).
- [ ] **Step 2:** FAIL → implementieren (URLs: `eurostat.bulk_url("mar_go_aa")`, `https://raw.githubusercontent.com/datasets/un-locode/main/data/code-list.csv`, NE `ne_10m_ports.geojson` am Tag `v5.1.2`) → PASS. Commit `feat(sources): ports_eu`.

### Task 2: `airports_eu`

**Files:** Create `pipeline/sources/airports_eu.py`; Test `tests/test_hub_sources.py`

- [ ] **Step 1: Failing test** (Fixtures: `avia_paoa`-TSV mit `DE_EDDF`, `DE_EDDH`, `FR_LFPG`; `avia_gooa`-TSV; `airports.csv` von OurAirports mit drei Zeilen):
  ```python
  a = {x["id"]: x for x in AirportsEu().process()["airports"]}
  self.assertEqual(set(a), {"EDDF", "EDDH"})
  self.assertEqual(a["EDDF"]["iata"], "FRA"); self.assertGreater(a["EDDF"]["passengers"], a["EDDF"]["passengers_prev"])
  self.assertEqual(a["EDDF"]["cargo_t"], 1950000.0)
  ```
  Messgrößen vor dem Bau bestätigen (erwartet: `tra_meas=PAS_CRD` Fluggäste befördert, `tra_cov=TOTAL`, `unit=PAS`; Fracht `tra_meas=FRM_LD_NLD`, `unit=T`).
- [ ] **Step 2:** FAIL → implementieren (`https://davidmegginson.github.io/ourairports-data/airports.csv`) → PASS. Commit `feat(sources): airports_eu`.

### Task 3: Echter Abruf

- [ ] **Step 1:** `uv run python -m pipeline fetch ports_eu airports_eu && uv run python -m pipeline process ports_eu airports_eu`.
- [ ] **Step 2:** Abnahmebefehl P4e aus 00 §6 → `True True`.
- [ ] **Step 3:** Ausgabe: Zahl der Häfen, davon mit Koordinate (R: 81 von 132 Codes); Zahl der Flughäfen, Join-Trefferquote; die fünf größten je Art mit Werten.
- [ ] **Step 4:** Commit, falls Korrekturen nötig waren.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| Hamburg und Frankfurt mit Werten | Abnahmebefehl P4e |
| Koordinatenabdeckung | Zählung Task 3 Step 3 |
| Einheiten metrisch | `test_process` PASS (Tonnen × 1000) |

## Selbstprüfung

- Formate 00 §5.7.15–§5.7.16; Konsument P7.
