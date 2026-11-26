# P6c Kreistabelle (`counties.py`) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `counties.json` hat eine Zeile je Kreis (400) mit den Spalten aus 00 §5.11 – dieselben Werte wie die Linsen, dazu Fläche, Dichte, Landanteile, Stadt und Kartenzelle – und jede Spalte trägt `resolution`.

**Architecture:** `counties.py` leitet die Spalten aus `lenses.LENS_DEFS` ab und die Werte aus `lenses.county_records(..., extra=kreiswerte.extra_values()[0])`, sodass Tabelle und Linsen identisch rechnen. Kreisnamen und Mittelpunkte aus `gisco_nuts`, Fläche aus `nuts_stats`, Stadt über `cities.city_of_county`. Die in P6a übergangsweise hierher verschobenen ACS-Formeln entfallen.

**Tech Stack:** Python 3.11+ Standardbibliothek, `unittest`, Chrome-Headless (00 §1.1).

**Spec:** Entwurf §6.6 („`counties.json.cbsa` ist nie null“), §6.9, §6.11 (`build/counties.py`), §6.13 (counties.json); P §1.8; Übersicht `00-uebersicht.md` §5.9, §5.10.6, §5.11.

**Paket:** P6c · Branch `a1/P6c` · hängt ab von: P6b · sonnet / medium · Port 8776

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/build/counties.py`, `tests/test_counties.py`, `web/data/counties.json`, `docs/abnahme/a1/P6c-*.png`.
- `REQUIRES = ["_world", "gisco_nuts", "nuts_stats", "eurostat_lau", "zensus_grid", "breitband", "vgrdl", "cities.json"]` (die vier Anreicherungs-Interims optional).
- Spaltenreihenfolge und -schlüssel exakt nach 00 §5.11; Feld-Labels deutsch (`geoid` „NUTS“, `name` „Kreis“, `state` „Land“, `population` „Einwohner“, `land_km2` „Fläche“, `density` „Dichte“, `cbsa` „Stadt“, `cell` „Kartenzelle“).
- `resolution` je Feld (Textspalten `null`), `note` bei `nuts2`/`raster_1km` – wie die Linse gleichen Schlüssels.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. `cbsa` darf für keinen Kreis `null` sein (jeder Kreis gehört zu genau einer Stadt).
2. Fläche: `reg_area3` ist ggf. Gesamtfläche, nicht Landfläche – Feldbeschreibung sagt, welche (aus dem `nuts_stats`-Docstring von P4a).
3. `religion` als Text-Kategorie-`id`, nicht als Index.
4. Zeilenreihenfolge = `world.json.counties` (check vergleicht sie).
5. Beschreibungen ohne Zellbezug außer bei Landanteilen und `cell` (bestehender Test `test_fields_cover_requested_metrics`, angepasst).

---

### Task 1: Felder und Zeilen

**Files:** Modify `pipeline/build/counties.py`, `tests/test_counties.py`

**Interfaces:**
- Consumes: `lenses.LENS_DEFS`, `lenses.county_records`, `lenses.round_value`, `kreiswerte.extra_values`, `cities.city_of_county`, `cities.nearest_land`.
- Produces: `fields() -> list[dict]` (Felder mit `resolution`, `note`), `counties.json` nach 00 §5.10.6.

- [ ] **Step 1: Failing tests:** `test_fields_cover_requested_metrics` auf die Spaltenliste aus 00 §5.11 umstellen (Liste im Test ausgeschrieben, Reihenfolge geprüft); neu:
  ```python
  def test_resolution_on_every_field(self):
      for f in counties.fields():
          if f["key"] in {"geoid", "name", "state", "cbsa", "cell"}: self.assertIsNone(f["resolution"])
          else: self.assertIn(f["resolution"], {"hex", "raster_1km", "nuts3", "nuts2"})
          if f["resolution"] in {"raster_1km", "nuts2"}: self.assertTrue(f["note"])
  def test_build_synthetic(self):   # gepatchte Verzeichnisse, drei Kreise, cities.json mit zwei Städten
      d = json.loads((web / "counties.json").read_text())
      self.assertEqual([r[0] for r in d["rows"]], ["DE111", "DE112", "DE113"])
      self.assertTrue(all(r[d["columns"].index("cbsa")] for r in d["rows"]))
      self.assertEqual(d["rows"][0][d["columns"].index("religion")], "catholic")
  ```
- [ ] **Step 2:** `uv run python -m unittest tests.test_counties -v` → FAIL.
- [ ] **Step 3:** Implementieren; ACS-Reste (`METRICS`, verschobene Formeln, `0500000US`, `usps`) entfernen.
- [ ] **Step 4:** PASS; `grep -nE "0500000US|acs_5yr|census_gazetteer|cbsa_delineation" pipeline/build/counties.py` → leer. Commit `feat(counties): Kreistabelle aus den Linsenwerten`.

### Task 2: Echter Bau und Sichtprüfung

- [ ] **Step 1:** `uv run python -m pipeline build counties --force`.
- [ ] **Step 2:** Abnahmebefehl P6c aus 00 §6 → `400 True`.
- [ ] **Step 3:** `uv run python -m pipeline check 2>&1 | grep -E "counties.json"` → `PASS`-Zeile, keine `FAIL`.
- [ ] **Step 4:** Sichtprüfung nach 00 §1.1, Port 8776: Tooltip/Panel eines Kreises zeigt Kreisname (Hash `#state=DE1&at=<Stuttgart>,2`) → `docs/abnahme/a1/P6c-kreis.png`. Bild öffnen, beschreiben, Konsole ohne Fehler. (Der Explorer gehört zu den abgeschalteten Advisors; geprüft wird nur, dass die Datei geladen wird und nichts bricht.)
- [ ] **Step 5:** Commit `data: Kreistabelle` (`web/data/counties.json`, PNG).

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| 400 Zeilen, jede mit Stadt | Abnahmebefehl P6c |
| Vertrag counties.json erfüllt | PASS-Zeile Task 2 Step 3 |
| keine ACS-Reste | leere `grep`-Ausgabe Task 1 Step 4 |
| Web lädt ohne Fehler | PNG + Konsolenlog |

## Selbstprüfung

- Entwurf §6.11 `build/counties.py`: Importe gelöst (P1), neue Spalten nach §6.9, `resolution` → Task 1.
