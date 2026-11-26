# P2c Prüfung und Datenverträge v3 – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `pipeline check` prüft die Dateien nach Vertrag v3 (NUTS-Kennungen, Euro, `resolution`, Projektion, Profil, neue Interims) und `docs/DATA_CONTRACTS.md` beschreibt v3 vollständig.

**Architecture:** Nur die allgemeinen Teile von `pipeline/check.py` (Entwurf §8: „Nur P2 ändert die allgemeinen Teile“); builder-spezifische Prüfungen kommen später als `check(web_dir)` in die Builder. Der Vertrag v3 wird hier **einmal vollständig** aus 00 §5.10/§5.11 geschrieben; spätere Pakete ändern ihn nicht (00 §3.4). Die Test-Fixture in `tests/test_check.py` wird auf deutsche Kennungen umgestellt.

**Tech Stack:** Python 3.11+ Standardbibliothek, `unittest`.

**Spec:** Entwurf §6.13, §6.14 (check-Anpassungen, neue Prüfungen), §8 (Gemeinsame Dateien); P §6.1; Übersicht `00-uebersicht.md` §5.1, §5.3, §5.7.1, §5.7.6, §5.8, §5.10, §5.11.

**Paket:** P2c · Branch `a1/P2c` · hängt ab von: P2a, P2b · opus / medium

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/check.py`, `docs/DATA_CONTRACTS.md`, `tests/test_check.py`, `tests/test_builder_checks.py`.
- FAIL heißt Exit 1 (Entwurf §3); WARN-Schwellen bleiben Konstanten am Dateianfang.
- Gebietsfilter über `profile.get().in_area`, Muster über `nuts.NUTS3_RE` / `nuts.CITY_ID_RE` (keine eigenen Regexe).
- „fehlend bleibt null, nie 0“: Null-Werte sind nie ein FAIL, nur gezählt.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Der Scan auf US-Restbegriffe darf nur **Werte** prüfen, nicht JSON-Schlüssel (`fips`, `geoid`, `cbsa` bleiben als Feldnamen, Entwurf §6.3).
2. Fehlt das Interim `gisco_nuts` oder `nuts_stats`, ist das eine NOTE, kein FAIL (Pakete bauen Teile einzeln).
3. `resolution: null` ist nur für die Textspalten `geoid, name, state, cbsa, cell` erlaubt.
4. Die Hauptstadt-Prüfung vergleicht die `id` mit `profile.capital`, nicht den Namen.
5. Ein Kreis-Code der Thüringer Altfassung (`DEG0F`) in `world.json` muss als nicht in NUTS 2024 auffallen.

---

### Task 1: Fixture auf deutsche Kennungen

**Files:** Modify `tests/test_check.py:12–90`, `tests/test_builder_checks.py:90–96`

- [ ] **Step 1:** `dataset()` umstellen (Logik der Tests unverändert):
  - `world`: `version 3`, `projection` = `MapProjection(0.0, 0.0, 0.0).to_dict()`, `profile` = `profile.DE.web_dict()`, `states` = `[{"fips": "DE1", "abbr": "BW", "name": "Baden-Württemberg"}, {"fips": "DE2", "abbr": "BY", "name": "Bayern"}]`, `counties` = `[{"geoid": "DE111", …}, {"geoid": "DE112", …}]`, Cover-Einträge mit `"worldcover": [10]` statt ohne Codes.
  - `cities`: IDs `"DE001MC"` (capital) und `"DE112"`; `counties` `["DE111"]` bzw. `["DE112"]`; `ECON` mit `employment_year 2023`, `sv_employed`, `sv_year`, `sv_jobs`, `derived: None`.
  - `nation.yields[].unit` `"eur"` für gold, sonst `"workers"`.
  - Linsen und Kreisfelder mit `"resolution"` (`"nuts3"`), `source` `"nuts_stats"`.
  - Interims: `nuts_stats` mit `regions` `DE111`/`DE112` (`population` 1000/2000), `gisco_nuts` mit `nuts_version 2024` und `counties` samt `lon`/`lat`.
- [ ] **Step 2:** `uv run python -m unittest tests.test_check tests.test_builder_checks -v` → FAIL (alter check.py).

### Task 2: Allgemeine Regeln v3 in `check.py`

**Files:** Modify `pipeline/check.py`

Änderungen (Zeilen nach Commit 1, P §6.1):

| Stelle | neu |
|---|---|
| Docstring Z. 1 | „… against docs/DATA_CONTRACTS.md (v3) …“ |
| Z. 36 `CONUS_EXCLUDE` | entfällt; Z. 996–999 filtert mit `profile.get().in_area(g)` |
| Z. 49 `LENS_FORMATS` | `{"int", "eur", "pct", "float", "minutes", "years", "category"}`; neu `RESOLUTIONS = {"hex", "raster_1km", "nuts3", "nuts2"}`, `NOTE_REQUIRED = {"raster_1km", "nuts2"}`, `TEXT_COLUMNS = {"geoid", "name", "state", "cbsa", "cell"}` |
| Z. 54–57 `ECON_KEYS` | plus `employment_year`, `sv_employed`, `sv_year`, `sv_jobs`, `derived` |
| `check_world` | `version == 3`; Pflichtschlüssel plus `projection` (Schlüssel wie `MapProjection.to_dict()`) und `profile` (Schlüssel wie `web_dict()`); Cover-Einträge mit `id > 0` brauchen `worldcover` (Liste) |
| Z. 309–311 | Stadt-IDs über `nuts.CITY_ID_RE`; Meldung „ids must be metro codes or NUTS 3 codes“ |
| Z. 317–319 | genau eine Stadt mit `capital: true`, und ihre `id` ist `profile.get().capital`, sonst WARN |
| Z. 355–358 | Kreis-Codes der Stadt über `nuts.NUTS3_RE`; Text „not land cells of the area“ |
| Z. 472–474 | `unit` ∈ `workers`, `eur` |
| `check_lenses` | jede Linse hat `resolution` ∈ `RESOLUTIONS`; bei `NOTE_REQUIRED` ein nicht leeres `note` (FAIL) |
| `check_counties` Z. 673 | `geoid` über `NUTS3_RE`; jedes Feld hat `resolution` (null nur für `TEXT_COLUMNS`), `note` bei `NOTE_REQUIRED` |
| Z. 719–727 `county_population` | liest `nuts_stats["data"]["regions"][geoid]["population"]` |
| Z. 786–792 `published_city_yields` | entfällt; `quality_null_yields(..., published=None)` |
| Z. 827–884 `quality_counties` | Mittelpunkte aus `gisco_nuts["data"]["counties"]` (`lon`, `lat`, `name`); Texte „land cell“ statt „US land“ |
| Z. 991–1010 | Interims `_world`, `nuts_stats`, `gisco_nuts` |
| Z. 1014 | `"+ DC"` entfällt |

- [ ] **Step 1:** Änderungen umsetzen.
- [ ] **Step 2:** Tests aus Task 1 → PASS.
- [ ] **Step 3:** Commit `feat(check): Regeln nach Vertrag v3`.

### Task 3: Neue Prüfungen

**Files:** Modify `pipeline/check.py`, Test `tests/test_check.py`

**Interfaces:** Produces `def quality_nuts_version(r: Report, ctx: dict, gisco: dict | None) -> None` und `def quality_us_terms(r: Report, docs: dict[str, object]) -> None`.

- [ ] **Step 1: Failing tests:**
  ```python
  def test_county_not_in_nuts_2024_fails(self):
      web, interim = dataset(); web["world.json"]["counties"][1]["geoid"] = "DEG0F"
      # counties.json/cities.json im Fixture entsprechend mitziehen
      self.assertTrue(any("NUTS 2024" in m for m in fails(run(web, interim))))
  def test_nuts_version_note_without_interim(self):
      web, interim = dataset(); del interim["gisco_nuts"]
      self.assertTrue(any(lv == "NOTE" and "gisco_nuts" in m for lv, m in run(web, interim).lines))
  def test_us_terms_warn(self):
      web, interim = dataset(); web["lenses.json"]["lenses"][0]["description"] = "Residents per county (ACS)"
      warns = [m for lv, m in run(web, interim).lines if lv == "WARN"]
      self.assertTrue(any("US-Restbegriffe" in m and "lenses.json" in m for m in warns))
  def test_keys_are_not_scanned(self):
      web, interim = dataset()   # enthält Schlüssel "cbsa", "fips", "geoid"
      self.assertFalse(any("US-Restbegriffe" in m for lv, m in run(web, interim).lines if lv == "WARN"))
  def test_nuts2_lens_needs_note(self):
      web, interim = dataset(); web["lenses.json"]["lenses"][0]["resolution"] = "nuts2"
      self.assertTrue(any("note" in m for m in fails(run(web, interim))))
  ```
- [ ] **Step 2:** FAIL → implementieren:
  - `quality_nuts_version`: FAIL „geoid not in NUTS 2024 (gisco_nuts): …“, wenn ein `world.json`-Kreis fehlt oder `nuts_version != 2024`; NOTE, wenn das Interim fehlt; sonst PASS „all 400 geoids in NUTS 2024“ (Zahl aus den Daten).
  - `quality_us_terms`: Wortgrenzen-Regex `\b(county|counties|ACS|BEA|Interstate|CBSA|FIPS|Census|EIA|USACE|FAA|U\.S\.|United States|lower 48)\b`, Groß-/Kleinschreibung ignoriert, über alle String-**Werte** aller geladenen Dateien; je Datei eine WARN „US-Restbegriffe in <datei>: <Anzahl> (<Beispiele>)“, sonst PASS.
  - Beide in `run()` im Teil „data quality“ aufrufen.
- [ ] **Step 3:** PASS; `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.
- [ ] **Step 4:** Commit `feat(check): NUTS-2024-Abgleich und Suche nach US-Restbegriffen`.

### Task 4: Datenverträge v3

**Files:** Modify `docs/DATA_CONTRACTS.md`

- [ ] **Step 1:** Kopf `# Data contracts (v3)`; Einleitung: Karten-km EPSG:3035 (`pipeline/core/geo.py` `LAEA`), Euro, NUTS 2024, Profil (`world.json.profile`).
- [ ] **Step 2:** Abschnitt „Pipeline conventions“: Abschaltliste (`profile.disabled`, `disabled_sources`), Interim-Formate nur per Verweis auf `docs/superpowers/plans/2026-11-26-a1/00-uebersicht.md` §5.7–§5.8.
- [ ] **Step 3:** Je Datei die Änderungen aus 00 §5.10 Punkte 1–8 und die Linsen-/Spaltenliste aus 00 §5.11 einarbeiten (Felder, Typen, Null-Regeln, Beispiele mit `DE001MC`, `DE111`, `DE1`/`BW`).
- [ ] **Step 4:** Abschnitte citizens, districts, military, trade, disasters, wonders: Vermerk „in Profil `de` abgeschaltet (A1)“ unter der Überschrift; Inhalt bleibt.
- [ ] **Step 5:** `grep -c "v3" docs/DATA_CONTRACTS.md` ≥ 1; `grep -n "Albers\|usd\|5-digit" docs/DATA_CONTRACTS.md` zeigt nur Stellen in abgeschalteten Abschnitten.
- [ ] **Step 6:** Commit `docs: Datenverträge v3`.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| check nach v3 | Abnahmebefehl P2c aus 00 §6 (`OK`) |
| neue Prüfungen wirken | die fünf Tests aus Task 3 PASS (Namen nennen) |
| Vertrag v3 vollständig | Ausgabe von Task 4 Step 5 |
| Gesamtsuite grün | `OK (skipped=7)` |

## Selbstprüfung

- Entwurf §6.14 check-Liste: Muster NUTS 3 und Stadt-IDs, `[:3]`-Präfix (über `in_area`/`NUTS3_RE`), Gebietsfilter, Hauptstadt, `eur`, Interim-Namen, „+ DC“ → Task 2; neue Prüfungen „geoid in NUTS-2024-Liste“, „resolution/note“, „US-Restbegriffe“ → Task 3. „Jeder Kreis gehört zu genau einer Stadt“ und Kalibrierpunkte liegen in P5b/P3d als Builder-Checks; „Kraftwerks-vintage“ in P8b.
- Entwurf §6.13 → Task 4.
