# P1 Abspecken – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die Pipeline kennt nur noch die in A1 aktiven Module: ein Profilgerüst mit Abschaltliste steuert die Discovery, abgeschaltete Module und ihre Tests werden übersprungen statt gelöscht, US-Importketten sind gelöst.

**Architecture:** Neues Modul `pipeline/core/profile.py` (Gerüst nach 00 §5.1, nur `id`, `disabled`, `disabled_sources`). `build/__init__.py`, `sources/__init__.py` und `check.builder_checks()` überspringen Modulnamen der Liste **vor** dem Import. counties/lenses verlieren die US-Gemeinschaftslinsen, cities/states laden PEP optional, resources baut nur Kraftwerke. `tests/test_city_view.py` wird nach Buildern aufgeteilt, damit spätere Pakete je eine eigene Testdatei besitzen (00 §3.3).

**Tech Stack:** Python 3.11+ Standardbibliothek, `unittest`.

**Spec:** Entwurf §5 (Abschaltliste), §6.1, §6.11 (`build/__init__.py`, `sources/__init__.py`, counties/lenses, resources), §6.14 Tests; P §5.2–5.3, §6.2; Übersicht `00-uebersicht.md` §5.1, §5.1.1, §3.3.

**Paket:** P1 · Branch `a1/P1` · hängt ab von: P0 · sonnet / medium

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur die Dateien aus 00 §3.3, Zeile P1.
- Nur Python-Standardbibliothek (Entwurf §3).
- Abgeschaltete Module werden **nicht gelöscht** (Entwurf §5, §6.14); nur die erzeugten Dateien `web/data/{citizens,districts,military,trade,disasters,wonders}.json` werden entfernt.
- `disabled` = `("cityView", "advisors", "citizens", "districts", "military", "trade", "disasters", "wonders")`; `disabled_sources` = die 26 Namen aus 00 §5.1.1, wörtlich.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Ein abgeschaltetes Builder-Modul mit kaputtem Import darf weder `BUILDERS`, `SOURCES` noch `check.builder_checks()` stören (Test mit künstlichem Modulnamen in der Liste).
2. `tests/test_builder_checks.py::test_real_builder_checks_do_not_fail…` muss nach Entfernen von `lenses.check()` weiter grün sein.
3. Eine verschobene Testklasse muss identisch bleiben (keine stille Änderung von Assertions beim Aufteilen).
4. `EUCIV_PROFILE` mit unbekanntem Wert muss laut scheitern, nicht still auf `de` fallen.
5. `counties.fields()` darf nach dem Entfernen keine Spalte `faith`, `amenities`, `mhlth`, `loneliness`, `disasters`, `veterans*`, `armed_forces*` mehr liefern.

---

### Task 1: Profilgerüst

**Files:**
- Create: `pipeline/core/profile.py`
- Create: `tests/test_profile.py`

**Interfaces:**
- Produces (Gerüst von 00 §5.1; P2a ergänzt die übrigen Felder): `@dataclass(frozen=True) class Profile: id: str; disabled: tuple[str, ...]; disabled_sources: tuple[str, ...]`; `DE: Profile`; `PROFILES = {"de": DE}`; `ENV = "EUCIV_PROFILE"`; `get(profile_id: str | None = None) -> Profile`; `is_disabled(name: str) -> bool`; `is_disabled_source(name: str) -> bool`.

- [ ] **Step 1: Failing tests** in `tests/test_profile.py`:
  ```python
  class SkeletonTest(unittest.TestCase):
      def test_default_is_de(self):            # ENV entfernt (mock.patch.dict(os.environ, {}, clear=True))
          self.assertEqual(profile.get().id, "de")
      def test_unknown_profile_raises(self):   # ENV = "xx"
          with self.assertRaises(ValueError): profile.get()
      def test_disabled_modules(self):
          self.assertEqual(profile.DE.disabled, ("cityView", "advisors", "citizens", "districts",
                                                 "military", "trade", "disasters", "wonders"))
      def test_disabled_sources_exact(self):
          self.assertEqual(len(profile.DE.disabled_sources), 26)
          self.assertEqual(set(profile.DE.disabled_sources), {<die 26 Namen aus 00 §5.1.1>})
          self.assertNotIn("etopo", profile.DE.disabled_sources)
          self.assertNotIn("natural_earth", profile.DE.disabled_sources)
  ```
- [ ] **Step 2:** `uv run python -m unittest tests.test_profile -v` → FAIL (`ModuleNotFoundError: pipeline.core.profile`).
- [ ] **Step 3:** `pipeline/core/profile.py` anlegen (Docstring: Zweck, Verweis auf Entwurf §6.1).
- [ ] **Step 4:** Test → PASS.
- [ ] **Step 5:** Commit `feat(profile): Profilgerüst mit Abschaltliste`.

### Task 2: Discovery überspringt Abgeschaltetes

**Files:**
- Modify: `pipeline/build/__init__.py:20–26` (`_discover`: `if profile.is_disabled(m.name): continue` vor `import_module`)
- Modify: `pipeline/sources/__init__.py:15–30` (ebenso mit `is_disabled_source`)
- Modify: `pipeline/check.py:916–932` (`builder_checks`: ebenso mit `is_disabled`)
- Test: `tests/test_profile.py`

- [ ] **Step 1: Failing tests:**
  ```python
  class DiscoveryTest(unittest.TestCase):
      def test_active_builders(self):
          self.assertEqual(set(BUILDERS), {"world", "cities", "counties", "infrastructure", "lenses",
                                           "resources", "states", "catalog"})
      def test_active_sources(self):
          self.assertEqual({s.id for s in SOURCES}, {"etopo", "natural_earth", "natural_earth_roads"})
      def test_builder_checks_skip_disabled(self):
          names = {n for n, _ in check.builder_checks()}
          self.assertFalse(names & set(profile.DE.disabled))
  ```
- [ ] **Step 2:** Test → FAIL (zu viele Builder/Quellen).
- [ ] **Step 3:** Die drei Discovery-Stellen ändern.
- [ ] **Step 4:** Test → PASS; `uv run python -m pipeline list | awk '/^  /{print $1}' | paste -sd' ' -` → `etopo natural_earth natural_earth_roads world cities counties infrastructure lenses resources states catalog`.
- [ ] **Step 5:** Commit `feat(pipeline): Discovery überspringt abgeschaltete Module`.

### Task 3: Tests abgeschalteter Module überspringen

**Files:**
- Create: `tests/disabled.py`
- Modify (nur Kopf, vor allen `pipeline`-Importen): `tests/test_citizens.py` (`"citizens"`), `tests/test_county_lenses.py` (`"disasters"`), `tests/test_districts.py` (`"districts"`), `tests/test_growth.py` (Quelle `"pep"`), `tests/test_military.py` (`"military"`), `tests/test_trade.py` (`"trade"`), `tests/test_wonders.py` (`"wonders"`)

**Interfaces:**
- Produces: `def skip_if_disabled(name: str, *, source: bool = False) -> None` in `tests/disabled.py` – wirft `unittest.SkipTest(f"{name}: in Profil de abgeschaltet (A1)")`, wenn `profile.is_disabled(name)` bzw. `is_disabled_source(name)`.

- [ ] **Step 1:** `tests/disabled.py` schreiben; in den sieben Dateien als erste Anweisungen nach den Standardbibliotheks-Importen: `from disabled import skip_if_disabled` und `skip_if_disabled("<name>")` (bei `test_growth.py`: `skip_if_disabled("pep", source=True)`).
- [ ] **Step 2:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.
- [ ] **Step 3:** Commit `test: Tests abgeschalteter Module überspringen`.

### Task 4: US-Gemeinschaftslinsen und Importe lösen

**Files:**
- Modify: `pipeline/build/counties.py` (Import `county_declarations` und Faith/CDC/Veterans-Helfer entfernen; `community_fields`, `community_values` und ihre Aufrufe entfernen; `REQUIRES` ohne `usrc_2020, cdc_places, fema_declarations`)
- Modify: `pipeline/build/lenses.py` (Import aus `disasters` entfernen; Z. 332–497 Faith/CDC/FEMA/Veterans samt `community_lenses`-Aufruf entfernen; `GROUPS` ohne `faith`, `hazards`; `check()` entfernen; `_optional` bleibt; `REQUIRES` ohne die drei US-Quellen)
- Test: `tests/test_profile.py`

- [ ] **Step 1: Failing test:**
  ```python
  class ImportChainTest(unittest.TestCase):
      def test_no_disabled_imports(self):
          for mod in ("counties", "lenses"):
              tree = ast.parse((BUILD_DIR / f"{mod}.py").read_text())
              froms = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.level == 1}
              self.assertFalse(froms & set(profile.DE.disabled), mod)
      def test_no_community_columns(self):
          keys = {f["key"] for f in counties.fields()}
          for k in ("faith", "faith_tradition", "amenities", "mhlth", "loneliness", "disasters",
                    "veterans", "veterans_pct", "armed_forces", "armed_forces_pct"):
              self.assertNotIn(k, keys)
  ```
- [ ] **Step 2:** Test → FAIL.
- [ ] **Step 3:** Entfernen wie oben.
- [ ] **Step 4:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.
- [ ] **Step 5:** Commit `refactor: US-Gemeinschaftslinsen aus counties und lenses entfernen`.

### Task 5: PEP optional, Kraftwerke allein

**Files:**
- Modify: `pipeline/build/cities.py:25, 204` (`pep_population` aus `REQUIRES`; Laden in `try/except FileNotFoundError` → `None`; `Growth(None, …)` ist zulässig, P §1.6)
- Modify: `pipeline/build/states.py:26, 158` (ebenso)
- Modify: `pipeline/build/resources.py:29–30, 505–510` (`REQUIRES` ohne `eia_coal, msha_mines, eia_shale_plays`; `build()` ruft nur `power_plants(place)`; die Minen- und Schiefer-Funktionen bleiben vorerst stehen, P8b entfernt sie)
- Test: `tests/test_profile.py`

- [ ] **Step 1: Failing test:**
  ```python
  def test_requires_trimmed(self):
      self.assertNotIn("pep_population", cities.REQUIRES)
      self.assertNotIn("pep_population", states.REQUIRES)
      self.assertFalse({"eia_coal", "msha_mines", "eia_shale_plays"} & set(resources.REQUIRES))
  ```
- [ ] **Step 2:** FAIL → Änderung → PASS.
- [ ] **Step 3:** Commit `refactor: PEP optional, resources nur Kraftwerke`.

### Task 6: Testdateien je Builder

**Files:**
- Delete: `tests/test_city_view.py`
- Create: `tests/test_cities.py` (`FootprintTest`, `RanksTest`, `PopSeriesTest`), `tests/test_resources.py` (`ResourceSummaryTest`), `tests/test_states.py` (`StateLandTest`), `tests/test_counties.py` (`CountyFieldsTest`)
- Modify: `tests/test_gdp_fill.py` (`ValleyFloorTest` heraus)
- Create: `tests/test_world.py` (`ValleyFloorTest`, unverändert)

- [ ] **Step 1:** Klassen wörtlich verschieben (inklusive Importe, die sie brauchen). `git diff --stat` zeigt nur Verschiebungen.
- [ ] **Step 2:** `uv run python -m unittest discover -s tests -v 2>&1 | grep -cE "^test_"` vor und nach dem Verschieben vergleichen: gleiche Zahl ausgeführter Tests.
- [ ] **Step 3:** Commit `test: Builder-Tests je Datei, Talboden-Test zu test_world`.

### Task 7: Erzeugte Dateien abgeschalteter Module entfernen

**Files:**
- Delete: `web/data/citizens.json`, `web/data/districts.json`, `web/data/military.json`, `web/data/trade.json`, `web/data/disasters.json`, `web/data/wonders.json`

- [ ] **Step 1:** `git rm` der sechs Dateien. `ls web/data` → `cities.json counties.json infrastructure.json lenses.json nation.json resources.json sources.json states.json world.json`.
- [ ] **Step 2:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.
- [ ] **Step 3:** Commit `chore: Daten abgeschalteter Module entfernt`.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| nur aktive Module | `pipeline list`-Ausgabe aus Task 2 Step 4 |
| abgeschaltete Tests übersprungen, Rest grün | `OK (skipped=7)` aus Task 7 Step 2 |
| keine Importe auf abgeschaltete Module | `test_no_disabled_imports` PASS |
| Tests nur verschoben | gleiche Testzahl aus Task 6 Step 2 (beide Zahlen nennen) |

## Selbstprüfung

- Entwurf §6.14: „Die 7 Testdateien … werden über die Abschaltliste übersprungen, nicht gelöscht“ → Task 3 (Nr. 4, 6, 7, 10, 13, 15, 16 aus P §6.2).
- Entwurf §8 P1: Profilgerüst, Discovery, Importe, `_optional` für PEP, resources nur Kraftwerke, Test-Skips → Tasks 1–5.
- Namen `skip_if_disabled`, `is_disabled`, `is_disabled_source` stimmen mit 00 §5.1 überein.
