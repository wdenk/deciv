# P2a Geometrie und Profil – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** EPSG:3035 (LAEA, ellipsoidisch) steht als Kartenprojektion bereit, `MapProjection` kennt Art und Parameter, das Profil `de` ist mit allen Feldern aus 00 §5.1 vollständig und per `--profile`/`EUCIV_PROFILE` wählbar; ein 8-km-Hexfall ergänzt die Gittertests.

**Architecture:** `pipeline/core/geo.py` bekommt die Klasse `LAEA` und eine erweiterte `MapProjection` (00 §5.2); die sphärische `Albers` bleibt als Art `albers_us`. `pipeline/core/profile.py` wird von P1s Gerüst zur vollen Dataclass mit abgeleiteten Werten. `pipeline/__main__.py` wertet `--profile` vor dem Import der Registries aus.

**Tech Stack:** Python 3.11+ Standardbibliothek (`math`, `dataclasses`), `unittest`.

**Spec:** Entwurf §6.1, §6.2, §6.14 (Tests „LAEA hin und zurück“, „Profilwerte für R = 8 und R = 25“, „ein 8-km-Hexfall“); P §1.1, §1.15; Übersicht `00-uebersicht.md` §5.1, §5.2.

**Paket:** P2a · Branch `a1/P2a` · hängt ab von: P1 · opus / medium

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur die Dateien aus 00 §3.3, Zeile P2a.
- Nur Python-Standardbibliothek.
- LAEA-Parameter EPSG:3035: lat0 52°, lon0 10°, falsches Rechts 4 321 000 m, falsches Hoch 3 210 000 m, GRS80 (a = 6 378 137 m, 1/f = 298,257222101) – **gegen die EPSG-Quelle prüfen** (Entwurf §6.2 [A]); weicht die Quelle ab, gilt die Quelle und der Bericht nennt es.
- Feldnamen, Typen und Startwerte des Profils exakt wie 00 §5.1.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Rückrechnung nahe der Pole/des Ursprungs: `inverse` am Ursprung (E = 4 321 000, N = 3 210 000) muss (10, 52) liefern, ohne Division durch null (ρ = 0).
2. `MapProjection(**to_dict())` muss für beide Arten exakt dieselbe Abbildung ergeben (Builder laden die Projektion aus `_world`).
3. `--profile` steht in `sys.argv` hinter dem Befehl; `select_from_argv` muss beide Schreibweisen (`--profile de`, `--profile=de`) erkennen und `--profile` ohne Wert als Fehler melden.
4. Frozen Dataclass mit `dict`-Feldern: `dataclasses.replace(DE, radius_km=25.0)` muss funktionieren; `hash(DE)` wird nicht gebraucht.
5. Der neue 8-km-Hexfall darf die bestehenden 25-km-Fälle in `hex_cases.json` nicht verändern.

---

### Task 1: LAEA

**Files:**
- Modify: `pipeline/core/geo.py` (Klasse `LAEA` nach `AlbersEllipsoid`; Modul-Docstring: Karten-km in EPSG:3035)
- Create: `tests/test_geo.py`

**Interfaces:** Produces `LAEA` nach 00 §5.2.

- [ ] **Step 1: Quelle lesen.** EPSG Guidance Note 7-2 (IOGP Publication 373-7-2), Abschnitt „Lambert Azimuthal Equal Area“: Formeln (q, β, Rq, D) und das Rechenbeispiel. Erwarteter Wert [A, aus dem Gedächtnis]: lat 50° N, lon 5° O → E = 3 962 799,45 m, N = 2 999 718,85 m. Die gelesenen Sollwerte samt Fundstelle in den Test-Docstring schreiben.
- [ ] **Step 2: Failing tests:**
  ```python
  class LaeaTest(unittest.TestCase):
      def test_guidance_note_example(self):
          e, n = LAEA()(5.0, 50.0)
          self.assertAlmostEqual(e, 3962799.45, places=2)
          self.assertAlmostEqual(n, 2999718.85, places=2)
      def test_round_trip(self):
          for lon, lat in [(5.0, 50.0), (10.0, 52.0), (13.405, 52.52), (6.0, 47.3), (15.0, 55.0), (-9.0, 38.7)]:
              lo, la = LAEA().inverse(*LAEA()(lon, lat))
              self.assertAlmostEqual(lo, lon, places=7); self.assertAlmostEqual(la, lat, places=7)
      def test_origin(self):
          self.assertEqual(tuple(round(v, 6) for v in LAEA()(10.0, 52.0)), (4321000.0, 3210000.0))
          lo, la = LAEA().inverse(4321000.0, 3210000.0)
          self.assertAlmostEqual(lo, 10.0, places=9); self.assertAlmostEqual(la, 52.0, places=9)
  ```
- [ ] **Step 3:** `uv run python -m unittest tests.test_geo -v` → FAIL (`ImportError: LAEA`).
- [ ] **Step 4:** `LAEA` implementieren (Vorwärts nach GN 7-2; Rückwärts mit β′ und der Reihe für φ aus GN 7-2).
- [ ] **Step 5:** Test → PASS. Commit `feat(geo): LAEA (EPSG:3035)`.

### Task 2: MapProjection mit Art und Parametern

**Files:**
- Modify: `pipeline/core/geo.py:78–98`
- Test: `tests/test_geo.py`

**Interfaces:**
- Consumes: `LAEA`, `Albers`.
- Produces: `MapProjection(min_x, max_y, margin, kind="laea", params=None, epsg=None)` mit `native`, `from_native`, `__call__`, `inverse`, `to_dict` (00 §5.2).

- [ ] **Step 1: Failing tests:**
  ```python
  class MapProjectionTest(unittest.TestCase):
      def test_laea_shift(self):
          p = MapProjection(4000.0, 3500.0, 64.0, kind="laea", params=None, epsg=3035)
          xn, yn = p.native(5.0, 50.0)
          self.assertAlmostEqual(xn, 3962.79945, places=5)
          x, y = p(5.0, 50.0)
          self.assertAlmostEqual(x, xn - 4000.0 + 64.0, places=9)
          self.assertAlmostEqual(y, 3500.0 - yn + 64.0, places=9)
      def test_inverse_and_dict_round_trip(self):
          for kind in ("laea", "albers_us"):
              p = MapProjection(10.0, 20.0, 5.0, kind=kind)
              q = MapProjection(**p.to_dict())
              self.assertEqual(p(9.0, 51.0), q(9.0, 51.0))
              lon, lat = q.inverse(*q(9.0, 51.0))
              self.assertAlmostEqual(lon, 9.0, places=6); self.assertAlmostEqual(lat, 51.0, places=6)
      def test_to_dict_keys(self):
          self.assertEqual(set(MapProjection(0, 0, 0).to_dict()), {"min_x", "max_y", "margin", "kind", "params", "epsg"})
      def test_zensus_shift(self):   # Zellmitte x_mp_1km/y_mp_1km in Metern
          p = MapProjection(4000.0, 3500.0, 64.0)
          self.assertEqual(p.from_native(4321.5, 3210.5), (4321.5 - 4000.0 + 64.0, 3500.0 - 3210.5 + 64.0))
  ```
- [ ] **Step 2:** FAIL → implementieren (`kind="albers_us"` nutzt die bestehende sphärische `Albers`, km). Die Builder rufen bisher `probe._albers(lon, lat)` (`world.py:266`); `native` ersetzt das (P3c stellt um). Bestehende Aufrufer `MapProjection(**world["projection"])` bleiben gültig.
- [ ] **Step 3:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.
- [ ] **Step 4:** Commit `feat(geo): MapProjection mit kind, params, epsg`.

### Task 3: Profil vollständig

**Files:**
- Modify: `pipeline/core/profile.py`
- Test: `tests/test_profile.py`

**Interfaces:** Produces `Relief`, `Profile`, `DE`, Properties und Funktionen exakt nach 00 §5.1 (inkl. `web_dict`, `in_area`, `select_from_argv`).

- [ ] **Step 1: Failing tests** (Sollwerte aus 00 §5.1):
  ```python
  class DerivedTest(unittest.TestCase):
      def test_r8(self):
          p = profile.DE
          self.assertEqual(p.radius_km, 8.0); self.assertEqual(p.margin_km, p.margin_factor * 8.0)  # Start: 64.0
          self.assertAlmostEqual(p.raster_step_km, 0.6667, places=4)
          self.assertEqual(p.label_km, (4.48, 35.2))
          self.assertEqual(p.cluster_min_mw, {"wind": 51, "solar": 51, "battery": 41, "geothermal": 10})
          self.assertEqual(p.offshore_rings, 10)
      def test_r25(self):
          p = dataclasses.replace(profile.DE, radius_km=25.0, margin_factor=8.0)
          self.assertEqual(p.margin_km, 200.0); self.assertAlmostEqual(p.raster_step_km, 2.0833, places=4)
          self.assertEqual(p.label_km, (14.0, 110.0))
          self.assertEqual(p.cluster_min_mw, {"wind": 500, "solar": 500, "battery": 400, "geothermal": 100})
          self.assertEqual(p.offshore_rings, 4)
      def test_area_and_web(self):
          self.assertTrue(profile.DE.in_area("DE111")); self.assertFalse(profile.DE.in_area("AT130"))
          w = profile.DE.web_dict()
          self.assertEqual(set(w), {"id", "radius", "disabled", "terms", "art", "web"})
          self.assertEqual(w["terms"]["l1"], "Bundesland"); self.assertIs(w["art"]["us_regions"], False)
          self.assertEqual(w["web"]["max_rpx"], 150)
          json.dumps(w)  # muss serialisierbar sein
      def test_start_values(self):
          p = profile.DE
          self.assertEqual((p.projection, p.projection_epsg, p.nuts_version, p.capital), ("laea", 3035, 2024, "DE001MC"))
          self.assertEqual(p.bbox_lonlat, (2.0, 45.0, 18.0, 57.0)); self.assertEqual(p.etopo_stride, 1)
          self.assertEqual(p.plant_min_mw, {"hydro": 100, "coal": 500, "gas": 500, "pumped_storage": 300})
          self.assertIs(p.county_banners, True)
          self.assertEqual(len(p.lenses), 22); self.assertEqual(p.lenses[0], "density"); self.assertEqual(p.lenses[-1], "developed")
          # margin_factor, coast_depth_m, relief, urban_min_pct, river_max_rank kalibriert P3d: hier nicht festschreiben;
          # die Sollwerte für margin_km in test_r8 rechnen deshalb mit p.margin_factor * p.radius_km
          # (Startwert 8.0 → 64.0) und dürfen nicht 64.0 hart kodieren.
  class ArgvTest(unittest.TestCase):
      def test_select(self):   # mock.patch.dict(os.environ, {}, clear=True)
          profile.select_from_argv(["pipeline", "build", "--profile", "de"]); self.assertEqual(os.environ[profile.ENV], "de")
          profile.select_from_argv(["pipeline", "--profile=de"]); self.assertEqual(os.environ[profile.ENV], "de")
          with self.assertRaises(SystemExit): profile.select_from_argv(["pipeline", "--profile", "xx"])
          with self.assertRaises(SystemExit): profile.select_from_argv(["pipeline", "--profile"])
  ```
  Ergänzend ein Test, der die Startwerte der kalibrierbaren Felder **nur einmal** über eine Konstante `profile.START_VALUES` prüft, ist nicht gewünscht: P3d ändert diese Werte ohne Teständerung.
- [ ] **Step 2:** FAIL → `profile.py` vervollständigen (P1-Tests bleiben grün). `select_from_argv` beendet mit `SystemExit` und einer deutschen Meldung („unbekanntes Profil: xx (bekannt: de)“).
- [ ] **Step 3:** PASS. Commit `feat(profile): Profil de vollständig`.

### Task 4: `--profile` im Kommando

**Files:**
- Modify: `pipeline/__main__.py` (vor `from .build import BUILDERS`: `from .core import profile as _profile; _profile.select_from_argv(sys.argv)`; argparse-Option `--profile` mit Hilfe „Gebietsprofil (Standard: de)“)
- Test: `tests/test_profile.py`

- [ ] **Step 1: Failing test:** `subprocess.run([sys.executable, "-m", "pipeline", "list", "--profile", "xx"], cwd=ROOT, capture_output=True)` → Rückgabecode ≠ 0 und „unbekanntes Profil“ in stderr; mit `de` → Rückgabecode 0.
- [ ] **Step 2:** FAIL → Änderung → PASS.
- [ ] **Step 3:** Commit `feat(cli): Option --profile`.

### Task 5: 8-km-Hexfall

**Files:**
- Modify: `tests/make_hex_fixture.py` (zweiter Fall: radius 8.0, cols 120, rows 160)
- Modify: `tests/fixtures/hex_cases.json` (neu erzeugt; bestehende 25-km-Einträge unverändert)
- Modify: `tests/test_hexgrid.py` (läuft über alle Fälle)

- [ ] **Step 1:** Generator erweitern, `uv run python tests/make_hex_fixture.py` ausführen; `git diff --stat tests/fixtures/hex_cases.json` zeigt nur Zusätze (alte Einträge per Test-Vergleich mit `git show main:tests/fixtures/hex_cases.json` unverändert).
- [ ] **Step 2:** `uv run python -m unittest tests.test_hexgrid -v` → alle Fälle PASS, darunter der 8-km-Fall.
- [ ] **Step 3:** Commit `test(hexgrid): 8-km-Fall`.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| LAEA trifft den GN-7-2-Sollwert | Abnahmebefehl P2a aus 00 §6 und Fundstelle der Sollwerte |
| Hin- und Rückrechnung | `test_round_trip` PASS |
| Profilwerte R = 8 und R = 25 | `DerivedTest` PASS |
| `--profile` wirkt | `ArgvTest` und Subprozess-Test PASS |
| 8-km-Hexfall | `test_hexgrid` PASS mit genanntem Fall |

## Selbstprüfung

- Entwurf §6.2: Formeln ellipsoidisch, Klasse `LAEA`, Test gegen GN 7-2, `kind`/`params` in `to_dict` → Tasks 1–2.
- Entwurf §6.1: Profilmodul, `--profile`/Umgebungsvariable, Standard `de` → Tasks 3–4.
- Namen stimmen mit 00 §5.1/§5.2 (`native`, `from_native`, `to_dict`, `web_dict`, `select_from_argv`).
