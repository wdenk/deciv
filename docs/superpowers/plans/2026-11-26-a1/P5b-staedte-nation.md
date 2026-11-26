# P5b Städte und Nation (`cities.py`) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `cities.json` enthält alle 69 Metropolregionen und je ein Kreisbanner für jeden übrigen Kreis, jeder der 400 Kreise gehört zu genau einer Stadt, Erträge kommen aus NUTS-3-Summen; `nation.json` beschreibt Deutschland nach Vertrag v3.

**Architecture:** `build()` ersetzt die CBSA-Schleife durch zwei Quellen von Städten (Metro-Datei, restliche Kreise), rechnet Wirtschaft über `yields.sum_regions`/`sum_sv`/`economy`, platziert jede Stadt am größten Ort ihrer Mitgliedskreise und behält die Zellvergabe (`nearest_land`, `free_cell`, `footprints`, `add_ranks`). Neu: `city_of_county()` für spätere Builder und `check(web_dir)`.

**Tech Stack:** Python 3.11+ Standardbibliothek, `unittest`, Chrome-Headless (00 §1.1).

**Spec:** Entwurf §6.5 (Ebenen, Nullfelder), §6.6 (gesamt), §6.11 (`build/cities.py`), §6.13 (cities, nation), §6.14; P §1.4; Übersicht `00-uebersicht.md` §5.1, §5.3, §5.7.1, §5.7.6–§5.7.10, §5.7.17, §5.8–§5.10.

**Paket:** P5b · Branch `a1/P5b` · hängt ab von: P3d, P4a, P4b, P5a (P4f, falls gelaufen) · opus / high · Port 8772

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/build/cities.py`, `tests/test_cities.py`, `web/data/{cities,nation}.json`, `docs/abnahme/a1/P5b-*.png`.
- `REQUIRES = ["_world", "gisco_nuts", "nuts_stats", "eurostat_metro", "eurostat_lau", "geonames", "gisco_urau", "ba_beschaeftigte"]`; `ba_beschaeftigte` wird optional geladen (fehlt es, Science/Culture nach P5a-Rückfall). `PRODUCES = ["cities.json", "nation.json"]`.
- Kennungen: Metro-Code bzw. NUTS-3-Code; Präfix des Landes `geoid[:3]` (nicht `[:2]`); Hauptstadt `profile.get().capital`.
- Entfällt: `parse_cbsa_name`, `DISPLAY_NAME`, `HYPHENATED`, `PLACE_SUFFIX`, `principal_place`, `delineated_place`, `bea_combos`, `NON_CONUS`, `CAPITAL_CBSA`, Import aus `yields_us` (P §1.4, Entwurf §6.6).
- `growth`, `growth_years`, `pop_series`, Medianfelder, `gdp_by_industry` sind `null` (Entwurf §6.5).
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Ein Kreis in zwei Metros oder in keiner Stadt bricht „jeder Kreis gehört zu genau einer Stadt“ – `check()` muss das als FAIL melden.
2. „Ruhrgebiet“ (`DE038M`) hat keinen gleichnamigen Ort: Position = größte Gemeinde der Mitglieder (Dortmund), nicht die Kreismitte.
3. Namensabgleich GeoNames: „Frankfurt am Main, Stadt“ (LAU) → Anzeigename „Frankfurt am Main“; Gleichnamige Orte in anderen Kreisen dürfen nicht treffen (Kreis-AGS bzw. Punkt im Kreispolygon).
4. Kreisfreie Stadt kleiner als eine Zelle: Banner-Zelle muss auf Land liegen und nicht die Zelle einer größeren Stadt besetzen (bestehende `free_cell`-Logik, Reichweite 2 Ringe).
5. Sortierung nach Einwohnern absteigend (check verlangt das); Städte mit `population` `null` dürfen nicht entstehen (Bevölkerung fehlt → Stadt weglassen und melden).

---

### Task 1: Städte zusammenstellen

**Files:** Modify `pipeline/build/cities.py`; Test `tests/test_cities.py`

**Interfaces:**
- Consumes: Interims 00 §5.7.6–§5.7.10, §5.7.17, `_world` (00 §5.8); `yields.sum_regions`, `sum_sv`, `economy`, `yield_defs`, `INDUSTRIES` (00 §5.9).
- Produces:
  ```python
  def display_name(lau_name: str) -> str                                   # Text vor dem ersten Komma, getrimmt
  def city_members(metros: dict, counties: list[str]) -> dict[str, dict]   # id → {"metro": bool, "name": str|None, "members": [geoid]}
  def city_of_county(cities: list[dict]) -> dict[str, str]                 # 00 §5.9
  ```

- [ ] **Step 1: Failing tests:**
  ```python
  def test_display_name(self):
      self.assertEqual(cities.display_name("Frankfurt am Main, Stadt"), "Frankfurt am Main")
      self.assertEqual(cities.display_name("Halle (Saale), Stadt"), "Halle (Saale)")
  def test_members_cover_all_counties_once(self):
      metros = {"DE001MC": {"name": "Berlin", "members": ["DE300"]}, "DE032M": {"name": "Erfurt", "members": ["DEG01", "DEG0T"]}}
      m = cities.city_members(metros, ["DE300", "DEG01", "DEG0T", "DEG0R"])
      self.assertEqual(set(m), {"DE001MC", "DE032M", "DEG0R"})
      self.assertEqual(m["DEG0R"], {"metro": False, "name": None, "members": ["DEG0R"]})
  def test_member_in_two_metros_raises(self):
      with self.assertRaises(ValueError):
          cities.city_members({"A": {"name": "a", "members": ["DE111"]}, "B": {"name": "b", "members": ["DE111"]}}, ["DE111"])
  def test_city_of_county(self):
      self.assertEqual(cities.city_of_county([{"id": "DE032M", "counties": ["DEG01", "DEG0T"]}, {"id": "DEG0R", "counties": ["DEG0R"]}]),
                       {"DEG01": "DE032M", "DEG0T": "DE032M", "DEG0R": "DEG0R"})
  ```
  Kreisbanner entstehen nur, wenn `profile.get().county_banners` wahr ist (Test mit `dataclasses.replace(profile.DE, county_banners=False)` über `mock.patch` von `profile.get` → nur Metros). Bestehende Tests (`FootprintTest`, `RanksTest`, `PopSeriesTest`) bleiben; `PopSeriesTest` darf entfallen, wenn `pop_series()` entfällt (Commit-Text nennt es).
- [ ] **Step 2:** `uv run python -m unittest tests.test_cities -v` → FAIL.
- [ ] **Step 3:** Implementieren. Metros, deren Mitglieder nicht alle in `_world.counties` stehen, werden mit Meldung weggelassen; ihre Kreise bekommen Kreisbanner.
- [ ] **Step 4:** PASS. Commit `feat(cities): Metropolregionen und Kreisbanner`.

### Task 2: Position, Wirtschaft, Ausgabe

**Files:** Modify `pipeline/build/cities.py`; Test `tests/test_cities.py`

**Interfaces:**
- Produces: `def place_of(members: list[str], lau: dict, geonames: dict, urau: dict, gisco: dict, proj, shapes) -> tuple[float, float, str, str]` → (lon, lat, Anzeigename des größten Orts, `place_source`).

Regeln (Entwurf §6.6):
- Größter Ort = Gemeinde mit größter `population` in `eurostat_lau.gemeinden` mit `nuts3` ∈ Mitglieder.
- Koordinate: Mittel der `geonames.postal`-Zeilen mit `kreis_ags == ags[:5]` und normalisiertem `ort` == normalisiertem Anzeigenamen → `"geonames"`; sonst `geonames.cities` gleichen Namens, deren Punkt in einem Mitgliedskreis liegt → `"geonames"`; sonst `gisco_urau` gleichen Namens mit `nuts3` ∈ Mitglieder → `"urau"`; sonst Mittelpunkt des bevölkerungsreichsten Mitgliedskreises (`gisco_nuts`) → `"kreismitte"`.
- `name`: Metro-Name bzw. Anzeigename des größten Orts; `full`: Metro-Name + „ (Metropolregion)“ bzw. Kreisname (`gisco_nuts` `name`).
- `states`: sortierte Kürzel (`_world.state_abbr`) der Länder der Mitglieder.
- Wirtschaft: `economy(sum_regions(members, regions), sum_sv(ags-Mitglieder), years, sv_year)`; AGS-Kreise der Mitglieder über die Umkehrung von `eurostat_lau.kreise`.
- `nation.json`: `vintage` = `nuts_stats`-vintage, `year` = `years["population"]`, `gdp_vintage` „Eurostat nama_10r_3gdp <Jahr>“, `nation` = `economy(regions["DE"], ba["bund"], …)`, `yields` = `yield_defs(ba vorhanden)`, `industries` = `INDUSTRIES`, `gdp_industries` = `{}`.

- [ ] **Step 1: Failing test** `BuildSyntheticTest` (gepatchte `INTERIM`/`WEB_DATA` wie in P3c; Mini-`_world` mit drei Kreisen; Interims mit zwei Metros, LAU, GeoNames, ohne BA) → `cities.json`: nach Einwohnern sortiert, genau ein `capital`, Kreisbanner für den dritten Kreis mit Namen des größten Orts, `place_source` gesetzt, `yields.science` `null`, `growth` `null`; `nation.json`: `yields[2]["unit"] == "eur"`, `industries` hat die sieben Schlüssel.
- [ ] **Step 2:** FAIL → implementieren → PASS.
- [ ] **Step 3:** Commit `feat(cities): Position, Wirtschaft und nation.json nach v3`.

### Task 3: Builder-Prüfung

**Files:** Modify `pipeline/build/cities.py` (`check(web_dir)`); Test `tests/test_cities.py`

- [ ] **Step 1: Failing test:** `check()` auf synthetischen `world.json`/`cities.json` liefert
  - `("PASS", "400 Kreise, je genau einer Stadt zugeordnet")` (Zahl aus den Daten) bzw. `FAIL` mit den Codes, die fehlen oder doppelt sind;
  - `("NOTE", "<n> Städte an der Kreismitte platziert (kein Ortstreffer): …")`;
  - `("NOTE", "Science: <a> von <b> Städten mit Wert; Culture: …")` (Entwurf §6.5 „check meldet als NOTE“);
  - `("NOTE", "cities.json fehlt")`, wenn die Datei fehlt.
- [ ] **Step 2:** FAIL → implementieren → PASS. Commit `feat(cities): check – jeder Kreis genau eine Stadt`.

### Task 4: Echter Bau und Sichtprüfung

- [ ] **Step 1:** `uv run python -m pipeline build cities --force` – Konsolenzeilen (Zahl Metros, Kreisbanner, Platzierungsquellen, verschobene Zellen) sichern.
- [ ] **Step 2:** Abnahmebefehle P5b aus 00 §6 → `0` und die PASS-Zeile.
- [ ] **Step 3:** Sichtprüfung nach 00 §1.1, Port 8772, Hash `#city=DE001MC` → `docs/abnahme/a1/P5b-berlin.png`: Stadtpanel Berlin mit Einwohnern und Erträgen, Banner auf der Karte. Bild öffnen, beschreiben, Konsole ohne Fehler.
- [ ] **Step 4:** Commit `data: Städte und Nation für Deutschland` (`web/data/cities.json`, `nation.json`, PNG).

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| 400 Kreise je genau einer Stadt | PASS-Zeile aus dem Abnahmebefehl |
| 69 Metros + Kreisbanner | Konsolenausgabe Task 4 Step 1 (Zahlen nennen; Entwurf erwartet ~191 Kreisbanner) |
| keine FAIL in cities/nation | Abnahmebefehl P5b (`0`) |
| Stadt im Browser | `docs/abnahme/a1/P5b-berlin.png` + Beschreibung |

## Selbstprüfung

- Entwurf §6.6: Metro-Banner, Kreisbanner benannt nach größtem Ort, Position mit GeoNames und Punkt im Kreis, Kreismitte als NOTE, Ringzahlen und Footprint-Mehrheit unverändert, Hauptstadt `DE001MC`, Entfallendes → Tasks 1–3.
- `city_of_county` (00 §5.9) wird von P6c, P7, P8b genutzt.
