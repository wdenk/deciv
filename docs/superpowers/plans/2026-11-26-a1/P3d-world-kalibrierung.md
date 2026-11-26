# P3d Karte bauen und kalibrieren – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die echte Deutschland-Karte (`world.json`) ist gebaut, Relief, Küste, Stadt-Schwelle, Flussrang und Rand sind kalibriert, `world.check()` prüft die Kalibrierpunkte, und ein früher Sichttest mit Stub-Städten zeigt die Karte im Browser.

**Architecture:** Echter Lauf `fetch/process` der fünf Weltquellen, `build world`, dann Messung der Kalibrierzellen und Anpassen der Profilwerte (nur die in 00 §5.1 für P3d freigegebenen Felder). `world.py` bekommt eine Builder-Prüfung `check(web_dir)` (Entwurf §8: Prüfungen als `check()` im Builder). Für den Sichttest schreibt ein Hilfsskript Stub-`cities.json`/`nation.json` (P §7.1 Schritt 2; nur `world`, `cities`, `nation` sind Pflicht).

**Tech Stack:** Python 3.11+ Standardbibliothek, `unittest`, Chrome-Headless für den Screenshot (00 §1.1).

**Spec:** Entwurf §6.1 (Kalibrierwerte), §6.7, §6.14 (Kalibrierpunkte Relief), §9 Risiko 3; P §1.3, §7.1; Übersicht `00-uebersicht.md` §1.1, §5.1.

**Paket:** P3d · Branch `a1/P3d` · hängt ab von: P3a, P3b, P3c, P2c · opus / high · Port 8771

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur die Dateien aus 00 §3.3, Zeile P3d. In `profile.py` nur `margin_factor`, `coast_depth_m`, `relief`, `urban_min_pct`, `river_max_rank`.
- Schwellen werden nach Messung gewählt, innerhalb der Regeln aus Entwurf §6.1/§6.14; jede Änderung mit gemessenen Werten im Commit-Text begründen.
- `web/data`: `world.json`, Stub `cities.json`, Stub `nation.json`, `sources.json` committen; `states.json`, `lenses.json`, `counties.json`, `resources.json`, `infrastructure.json` (US-Daten, passen nicht zur neuen Karte) per `git rm` entfernen.
- Kalibrierquelle Landbedeckung: `worldcover` (Variante A) bzw. `clc` (Variante B, Orchestrator nennt es).
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Eine Schwelle, die nur die sechs Kalibrierpunkte trifft, kann ganze Landschaften verkehrt einstufen: zusätzlich die Verteilung (Anzahl flach/Hügel/Berge je Land) ausgeben und mit der Erwartung vergleichen (Norddeutsches Tiefland überwiegend flach, Alpenrand Berge, Mittelgebirge Hügel).
2. Valley-Floor-Regel (Talboden) kann Mittelgebirgstäler (Rhein, Mosel, Neckar) zu flach machen – zählen und an einem Beispiel (Mittelrhein bei Bacharach, 7,77° O / 50,06° N) ansehen.
3. Küste: Wattenmeer und Bodden sind flacher als −50 m – prüfen, dass Ostsee-Zellen vor Rügen nicht alle „Küste“ werden, wenn sie tiefer liegen.
4. Stadt-Schwelle: Großstädte (Berlin, Hamburg, München, Köln, Frankfurt) urban; ländliche Kreise (Uckermark, 13,9° O / 53,1° N) nicht.
5. Rand: Bei 8·R = 64 km darf kein deutsches Gebiet am Kartenrand abgeschnitten sein, und Nachbarländer sollen sichtbar bleiben.

---

### Task 1: Echter Bau

- [ ] **Step 1:** `uv run python -m pipeline fetch gisco_nuts gisco_countries etopo natural_earth worldcover` und `… process …` (dieselben Namen); Ausgaben sichern (Scratchpad).
- [ ] **Step 2:** `uv run python -m pipeline build world --force` → Konsolenzeilen (Gitter `cols×rows`, Sliver, Kreise ohne Stichprobe, Zellen ohne Landbedeckung) im Bericht festhalten.

### Task 2: Kalibrierprüfung als Builder-Check

**Files:** Modify `pipeline/build/world.py` (neu: `CALIBRATION` und `check(web_dir)`), `tests/test_world.py`

**Interfaces:**
- Produces: `CALIBRATION: list[tuple[str, float, float, str]]` = `[("Brocken", 10.6156, 51.7991, "hills+"), ("Feldberg (Schwarzwald)", 8.0043, 47.8742, "hills+"), ("Großer Arber", 13.1361, 49.1128, "hills+"), ("Zugspitze", 10.9853, 47.4211, "mountains+"), ("Hamburg", 9.9937, 53.5511, "flat"), ("Berlin", 13.4050, 52.5200, "flat")]` (Koordinaten aus öffentlich bekannten Gipfel-/Stadtkoordinaten; beim Schreiben einmal gegenprüfen); `URBAN_POINTS: list[tuple[str, float, float]]` mit Berlin, Hamburg, München (11.5755, 48.1374), Köln (6.9603, 50.9375), Frankfurt (8.6821, 50.1109); `def check(web_dir: Path) -> list[tuple[str, str]]`.
- Regeln: `hills+` = Relief ≥ Hügel; `mountains+` = ≥ Berge; `flat` = Flach. Je Punkt eine Zeile `("PASS"|"FAIL", "Kalibrierpunkt <Name>: <Reliefname> (Mittel <m> m, Streuung <s> m)")`. Stadtpunkte: `PASS`/`WARN` „Stadtpunkt <Name>: <Cover-Name>“. Fehlt `world.json`: `("NOTE", "world.json fehlt")`.
- Mittel/Streuung je Zelle braucht die Prüfung nicht aus Interims: sie nennt `elev` aus `world.json`; die Streuung entfällt, wenn nicht verfügbar.

- [ ] **Step 1: Failing test:** synthetische `world.json` (aus `BuildSyntheticTest` oder klein von Hand) mit bekannten Relief-Werten an den sechs Punkten → `check()` liefert sechs Zeilen mit dem richtigen Level; ein absichtlich falscher Wert ergibt `FAIL`.
- [ ] **Step 2:** FAIL → implementieren (Zelle per `MapProjection(**world["projection"])` und `HexGrid(**world["grid"]).cell_at`) → PASS.
- [ ] **Step 3:** Commit `feat(world): Kalibrierpunkte als Builder-Check`.

### Task 3: Kalibrieren

**Files:** Modify `pipeline/core/profile.py` (nur die fünf freigegebenen Felder)

- [ ] **Step 1: Messen.** Einzeiler/Skript im Scratchpad, das aus `_world`, `etopo` und `world.json` für die Kalibrier- und Stadtpunkte und je Land ausgibt: Mittel, Streuung, Zahl der Proben, Relief, Cover, Anteil `developed`; dazu die Reliefverteilung je Land und die Zahl der Küstenzellen.
- [ ] **Step 2: Werte wählen** (Startwerte 00 §5.1): `relief.hills_std_m` und `mountains_std_m`/`mountains_mean_m` so, dass alle sechs Kalibrierpunkte PASS sind und Review-Focus 1 plausibel ist; `urban_min_pct` so, dass die fünf Stadtpunkte urban und die Uckermark nicht urban ist; `coast_depth_m` nach Review-Focus 3; `river_max_rank` so, dass Rhein, Elbe, Donau, Main, Weser, Oder, Mosel, Neckar erscheinen und die Karte nicht mit Bächen überzogen ist (Liste der Flussnamen in `world.json.rivers` ausgeben); `margin_factor` nach Review-Focus 5.
- [ ] **Step 3:** `uv run python -m pipeline build world --force && uv run python -m pipeline check 2>&1 | grep -E "Kalibrierpunkt|Stadtpunkt"` → sechs `PASS` „Kalibrierpunkt“, fünf `PASS` „Stadtpunkt“.
- [ ] **Step 4:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)` (`tests/test_profile.py` prüft keine der fünf kalibrierbaren Felder; schlägt dort etwas fehl, anhalten und melden).
- [ ] **Step 5:** Commit `calib(profile): Relief, Küste, Stadt-Schwelle, Flüsse für R = 8` mit Messwerten im Text.

### Task 4: Stub-Sichttest

**Files:** Create `spikes/stub_web_data.py`; `web/data/{world,cities,nation,sources}.json`; `git rm web/data/{states,lenses,counties,resources,infrastructure}.json`; `docs/abnahme/a1/P3d-deutschland.png`

- [ ] **Step 1:** `spikes/stub_web_data.py` schreibt `web/data/cities.json` mit einer Stadt „Berlin“ (`id` `DE001MC`, `capital: true`, `cell` = Zelle von 13,405° O / 52,52° N, `counties: ["DE300"]`, `footprint: [cell]`, alle Wirtschaftsfelder nach 00 §5.10.2 mit `null` außer `population` 3 700 000 und `yields` mit `null`) und `web/data/nation.json` (gültig nach v3, `yields` aus fünf Einträgen mit `unit` `workers`/`eur`, Beschreibung „Platzhalter bis P5b“). Datei-Kopf: „Nur für den frühen Sichttest; P5b überschreibt beide Dateien.“
- [ ] **Step 2:** `uv run python spikes/stub_web_data.py && uv run python -m pipeline build catalog --force`.
- [ ] **Step 3:** Sichtprüfung nach 00 §1.1, Port 8771, Hash leer (Startansicht), Datei `docs/abnahme/a1/P3d-deutschland.png`; erkennbar sein müssen: Umriss Deutschlands mit Ländergrenzen, Nachbarländer im Nebel, Nord- und Ostsee, Alpenrand als Berge, Flüsse. Bild öffnen und beschreiben.
- [ ] **Step 4:** `git rm` der fünf US-Dateien; Commit `data: Deutschland-Karte, Stub-Städte für den Sichttest` (mit `world.json`, Stubs, `sources.json`, PNG).

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| world baut mit echten Daten | Konsolenausgabe Task 1 Step 2 |
| Kalibrierpunkte PASS | Abnahmebefehl P3d (00 §6), sechs Zeilen |
| Stadtpunkte urban | Ausgabe Task 3 Step 3 |
| gewählte Werte begründet | Messausgabe Task 3 Step 1 im Bericht, Commit-Text |
| Karte im Browser sichtbar | `docs/abnahme/a1/P3d-deutschland.png` + Beschreibung + Konsolenlog ohne Fehler |

## Selbstprüfung

- Entwurf §6.14 Kalibrierpunkte (Brocken, Feldberg, Großer Arber, Zugspitze, Hamburg, Berlin) → Task 2; Stadt-Schwelle „kalibrieren auf WorldCover 50“ → Task 3; früher Sichttest P §7.1 → Task 4.
- `profile.py`-Änderungen nur in den fünf freigegebenen Feldern (00 §5.1).
