# P6a Linsen: Eurostat, NUTS 2, Landbedeckung (`lenses.py`) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `lenses.json` enthält Bevölkerungsdichte, die Eurostat-NUTS-3-Linsen, die vererbten NUTS-2-Linsen und die WorldCover-Landlinsen, jede mit Pflichtfeld `resolution` (und `note`, wo verlangt); die Erhaltungsprüfung der Dichte hält.

**Architecture:** Die Verteilung Kreis → Zellen (`lenses.py:218–251`, Bevölkerungsgewichte, Mittelpunkt für unbeprobte Kreise) bleibt. Neu ist die Kreisdatenquelle: `county_records()` baut je Kreis einen Datensatz aus `nuts_stats` (NUTS-3-Werte und NUTS-2-Werte der Elternregion). Die Linsenliste steht als `LENS_DEFS` (00 §5.9, §5.11), damit P6b sie erweitert und P6c die Kreisspalten daraus ableitet.

**Tech Stack:** Python 3.11+ Standardbibliothek, `unittest`, Chrome-Headless (00 §1.1).

**Spec:** Entwurf §6.9 (Regeln, Tabelle), §6.11 (`build/lenses.py`), §6.13 (lenses.json), §6.14 (`CONSERVATION_TOLERANCE`); P §1.9; Übersicht `00-uebersicht.md` §5.7.1, §5.7.6, §5.8, §5.9, §5.10.6, §5.11.

**Paket:** P6a · Branch `a1/P6a` · hängt ab von: P5b, P4a · sonnet / high · Port 8774

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur die Dateien aus 00 §3.3, Zeile P6a.
- `REQUIRES = ["_world", "gisco_nuts", "nuts_stats"]`; `PRODUCES = ["lenses.json"]`.
- Linsen-`id`, Gruppe, Quelle, `resolution`, Format und Icon exakt nach 00 §5.11 (hier: `density, pop_change, age65, gdp_per_capita, unemployment, poverty, tertiary, rd, tourism, life_expectancy, forest, cropland, grassland, developed`).
- NUTS-2-Linsen: Wert der Elternregion `geoid[:4]` für alle ihre Kreise, `resolution: "nuts2"`, `note` = „Wert der NUTS-2-Region (Regierungsbezirk bzw. Land), für alle ihre Kreise gleich“ (Entwurf §6.9 wörtlich).
- Keine Schätzung: fehlt ein Kreiswert, ist der Zellwert aus den übrigen Kreisanteilen gemittelt oder `null` (wie bisher).
- Texte deutsch; BIP je Einwohner sagt „BIP am Arbeitsort je Einwohner am Wohnort – kreisfreie Städte mit vielen Einpendlern liegen deshalb hoch“ (Entwurf §6.5 Wohn-/Arbeitsort).
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Unbeprobte kleine Kreise (kreisfreie Städte unter ~80 km²): ihre Bevölkerung kommt in die Zelle ihres Mittelpunkts (aus `gisco_nuts`), sonst bricht die Erhaltung.
2. Kreise ohne Bevölkerungswert: weder Dichte noch Gewicht; der Bericht nennt sie.
3. `age65` und `tourism` sind Quotienten zweier Felder: fehlt eines, `null` (nicht 0).
4. Landlinsen für Zellen ohne Landbedeckung (`cover` 0): `null`, nicht 0 %.
5. Domänen: `percentile_domain` bei Linsen mit nur 38 Werten (NUTS 2) darf nicht kollabieren – `[lo, hi]` mit `hi > lo` (bestehende Rückfallregel).

---

### Task 1: Kreisdatensätze und Linsendefinitionen

**Files:** Modify `pipeline/build/lenses.py`; Modify `pipeline/build/counties.py` (nur Import-Block; benötigte alte ACS-Formeln dorthin verschieben); Create `tests/test_lenses.py`

**Interfaces:**
- Produces (00 §5.9): `LENS_DEFS: list[dict]` mit Feldern `id, key, group, name, icon, emoji, unit, format, scale, ramp, higher_is, source, resolution, description` und bei NUTS 2 `note`; `county_records(world, gisco, stats, extra=None) -> list[dict | None]`; `round_value(v, fmt) -> float | None`; `GROUPS` mit den fünf Gruppen aus 00 §5.11.

- [ ] **Step 1: Failing tests:**
  ```python
  STATS = {"regions": {"DE111": {"level": 3, "population": 600000, "pop_65plus": 120000, "pop_change": 2.5, "gdp_per_capita": 90000.0, "nights": 3000000},
                       "DE112": {"level": 3, "population": 400000, "pop_65plus": None, "pop_change": -1.0, "gdp_per_capita": 40000.0, "nights": None},
                       "DE11": {"level": 2, "unemployment": 0.034, "poverty": 0.12, "tertiary": 0.36, "rd": 0.062, "life_expectancy": 82.1}}}
  def test_county_records(self):
      r = lenses.county_records({"counties": ["DE111", "DE112"]}, {"counties": []}, STATS)
      self.assertEqual(r[0]["pop"], 600000); self.assertAlmostEqual(r[0]["age65"], 0.2); self.assertIsNone(r[1]["age65"])
      self.assertAlmostEqual(r[0]["tourism"], 5.0); self.assertIsNone(r[1]["tourism"])
      self.assertEqual(r[1]["unemployment"], 0.034)                                  # vom NUTS-2-Elter geerbt
  def test_defs_match_overview(self):
      d = {x["id"]: x for x in lenses.LENS_DEFS}
      self.assertEqual(d["unemployment"]["resolution"], "nuts2")
      self.assertEqual(d["unemployment"]["note"], "Wert der NUTS-2-Region (Regierungsbezirk bzw. Land), für alle ihre Kreise gleich")
      self.assertEqual(d["gdp_per_capita"]["format"], "eur"); self.assertEqual(d["pop_change"]["resolution"], "nuts3")
      self.assertTrue(all(x["group"] in {"people", "prosperity", "knowledge", "life", "land"} for x in lenses.LENS_DEFS))
  ```
- [ ] **Step 2:** `uv run python -m unittest tests.test_lenses -v` → FAIL.
- [ ] **Step 3:** Implementieren; die ACS-`COUNTY_LENSES` entfallen aus `lenses.py`; was `counties.py` davon noch importiert, wandert unverändert als private Konstante nach `counties.py` (dort steht ein Kommentar „bis P6c“). `uv run python -m unittest tests.test_counties -v` → PASS.
- [ ] **Step 4:** PASS. Commit `feat(lenses): Kreisdatensätze aus Eurostat, NUTS-2-Vererbung`.

### Task 2: `build()` und Builder-Prüfung

**Files:** Modify `pipeline/build/lenses.py` (`build()`, `check(web_dir)`); Test `tests/test_lenses.py`

**Interfaces:** Produces `def check(web_dir: Path) -> list[tuple[str, str]]` – je fehlender Linse aus 00 §5.11 eine `NOTE` „Linse <id> fehlt (Quelle <interim>)“; eine `PASS`-Zeile „<n> Linsen mit resolution: <Zählung je Wert>“; fehlt `lenses.json`: `NOTE`.

- [ ] **Step 1: Failing test** `BuildSyntheticTest` (gepatchte Verzeichnisse, Mini-`_world` mit Proben und einem unbeprobten Kreis, `gisco_nuts` mit dessen Mittelpunkt, `STATS`): `lenses.json` hat `density` mit `resolution: "nuts3"`; Σ Dichte × Landfläche = Σ Kreisbevölkerung (±0,5 %); `grassland` existiert, wenn `pct.pasture` vorhanden; jede Linse hat `resolution`; `check()` meldet die in diesem Lauf fehlenden P6b-Linsen als `NOTE`.
  Zusätzlich: Mit `profile.get().lenses` ohne `tourism` (gepatcht) fehlt `tourism` in `lenses.json` (aktive Linsen aus dem Profil, Entwurf §6.1 „aktive Linsen“).
- [ ] **Step 2:** FAIL → implementieren (`vintage` deutsch aus `nuts_stats`; Linsen nur, wenn ihre `id` in `profile.get().lenses` steht) → PASS.
- [ ] **Step 3:** Commit `feat(lenses): lenses.json nach v3`.

### Task 3: Echter Bau und Sichtprüfung

- [ ] **Step 1:** `uv run python -m pipeline build lenses --force`; Ausgabe „Bevölkerung auf Zellen … von …“ sichern.
- [ ] **Step 2:** Abnahmebefehl P6a aus 00 §6 → `  PASS  density conservation …`.
- [ ] **Step 3:** `uv run python -m pipeline check 2>&1 | grep -E "^  (FAIL|WARN)  (lens|lenses)"` – Liste im Bericht (WARN „null cells“ bei NUTS-2-Linsen ist erwartbar, nennen).
- [ ] **Step 4:** Sichtprüfung nach 00 §1.1, Port 8774, Hash `#lens=unemployment` → `docs/abnahme/a1/P6a-arbeitslosigkeit.png`: Linse sichtbar, Legende mit Hinweis (`note`) zur NUTS-2-Auflösung. Bild öffnen, beschreiben, Konsole ohne Fehler.
- [ ] **Step 5:** Commit `data: Linsen (Eurostat, Landbedeckung)` (`web/data/lenses.json`, PNG).

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| Erhaltung der Dichte | PASS-Zeile Abnahmebefehl P6a |
| jede Linse mit `resolution`, `note` bei NUTS 2 | `check`-Ausgabe (keine FAIL zu `resolution`/`note`) |
| Legende zeigt Auflösungshinweis | `docs/abnahme/a1/P6a-arbeitslosigkeit.png` + Beschreibung |

## Selbstprüfung

- Entwurf §6.9: Bevölkerungsgewichte, `resolution`, NUTS-2-Vererbung mit `note`, entfallene US-Linsen (P1), Schlüssel `density`/`poverty` gleich, neue Schlüssel sonst, Ausfall einer Quelle → NOTE → Tasks 1–2. Zensus/Breitband/VGR-Linsen folgen in P6b.
