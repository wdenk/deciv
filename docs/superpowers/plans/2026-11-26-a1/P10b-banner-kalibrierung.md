# P10b Stadt- und Bannerschwellen aus dem Profil – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stadtkacheln, Stadtklassen, Spill und Banner richten sich nach Werten aus `world.json.profile.web` und sind auf 69 Metropolregionen plus ~191 Kreisbanner bei R = 8 kalibriert, sodass die Karte nicht leer wirkt und nicht überladen ist.

**Architecture:** Die Konstanten in `render/art/city.js:51–98` (`cityIsDot`, `SPILL_MIN_POP`, `cityTileVisible`, `CITY_CLASSES[].min`) und `render/banners.js:561–586` (`popFloor`, Ertrags-/Kompaktgrenzen) wandern als `web.city`/`web.banner` ins Profil (`pipeline/core/profile.py`), die JS-Dateien lesen sie über `w.profile` mit den alten Werten als Rückfall. Der Spill folgt dem `footprint` der Stadt statt fest 1–2 Zellen (Entwurf §6.12). Danach Sichtkalibrierung mit Screenshots.

**Tech Stack:** ES-Module, Python-Profil, Chrome-Headless (00 §1.1).

**Spec:** Entwurf §6.12 („Städte und Banner“), §9 Risiko 11; P §3.2; Übersicht `00-uebersicht.md` §5.1, §5.12.

**Paket:** P10b · Branch `a1/P10b` · hängt ab von: P10a, P5b · opus / medium · Port 8782

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `web/js/render/art/city.js`, `web/js/render/banners.js`, `pipeline/core/profile.py` (nur `web.city`, `web.banner`), `web/tests/profile.test.mjs`, `web/data/world.json` (neu gebaut), `docs/abnahme/a1/P10b-*.png`.
- Profil-Schlüssel (neu, in `DE.web`):
  ```
  "city":   {"dot": [[9, null], [18, 250000], [26, 100000]],   # Rpx < r und (pop < p oder p null) → Punkt statt Kachel
             "tile_visible": [[6, 1000000], [9, 250000]],    # Rpx < r und pop < p → nicht sichtbar
             "class_min": {"town": 150000, "city": 400000, "metropolis": 1500000, "megalopolis": 5000000},
             "spill_min_pop": 1500000},
  "banner": {"pop_floor": [[5, 2000000], [8, 700000], [14, 250000], [24, 150000], [40, 100000], [70, 40000]],
             "yields_rpx": 24, "compact_rpx": 8}
  ```
  Startwerte = die heutigen JS-Konstanten (Verhalten unverändert vor der Kalibrierung); `profile.web_dict()` gibt sie mit aus.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`; `node --test web/tests/` → `# fail 0`.

## Review Focus

1. Leere Karte (Risiko 11): In der Startansicht müssen Banner über ganz Deutschland verteilt sein, nicht nur die fünf größten Metros.
2. Überladene Karte im Nahzoom: Banner dürfen sich nicht stapeln (Budget-Logik bleibt), Kreisbanner kleiner Kreise treten zurück.
3. Spill nach `footprint`: Eine Metro wie Ruhrgebiet (viele Zellen) bekommt Stadtkacheln auf ihren urbanen Footprint-Zellen, ein Kreisbanner im ländlichen Kreis keine.
4. Rückfall ohne Profil (Dev-Galerie `web/dev/art.html`): alte Werte, keine Fehler.
5. Die Hauptstadt behält ihr Motiv (Entwurf §6.12, Kapitol bleibt in A1).

---

### Task 1: Werte ins Profil, JS liest sie

**Files:** Modify `pipeline/core/profile.py`, `web/js/render/art/city.js`, `web/js/render/banners.js`

- [ ] **Step 1: Failing test** `web/tests/profile.test.mjs`: `cityIsDot({population: 2e5}, 10, PROFILE_CITY)` = `true` bei Startwerten, `false` mit `dot: [[9, null]]`; `popFloor(10, PROFILE_BANNER)` = 250000 bei Startwerten. (Funktionen bekommen das Profilstück als optionales Argument und sind dafür exportiert.)
- [ ] **Step 2:** `node --test web/tests/` → FAIL → Profil-Schlüssel anlegen, JS umstellen (Rückfall = alte Konstanten), `uv run python -m pipeline build world --force` → PASS; `uv run python -m unittest tests.test_profile` → PASS.
- [ ] **Step 3:** Commit `feat(web): Stadt- und Bannerschwellen aus dem Profil`.

### Task 2: Spill nach Footprint

**Files:** Modify `web/js/render/art/city.js:53–77` (`metroSpill`)

- [ ] **Step 1:** Spill-Zellen = `footprint`-Zellen der Stadt (aus `cities.json`) mit `cover === URBAN`, ohne eigene Stadt, ab `city.spill_min_pop`; Größe der Pseudo-Städte nach Rang in der Footprint-Liste (bestehendes Muster `/(k + 1)`).
- [ ] **Step 2:** Commit `feat(web): Spill folgt dem Footprint`.

### Task 3: Kalibrierung mit Screenshots

- [ ] **Step 1:** Messen: Anzahl der in der Startansicht gezeichneten Banner (aus der Trefferliste von `drawBanners` über die Konsole oder ein Browser-Werkzeug; sonst Zählung im Screenshot) bei 1440 × 900.
- [ ] **Step 2:** Werte anpassen, bis: Startansicht zeigt ~30–60 Banner verteilt über alle Länder; Zoom 2 auf Rhein-Ruhr zeigt Kreisbanner der Umgebung; Nahzoom zeigt Stadtkacheln mit Erträgen. Jede Änderung mit gemessener Bannerzahl im Commit-Text.
- [ ] **Step 3:** Nach 00 §1.1, Port 8782: Startansicht → `docs/abnahme/a1/P10b-deutschland.png`; `#city=DE038M&at=<Essen 7.01/51.46>,2` → `docs/abnahme/a1/P10b-ruhr.png`; `#city=<Metro-Code Hamburg aus cities.json>&at=<Hamburg>,4` → `docs/abnahme/a1/P10b-nahzoom.png` (Banner mit Erträgen). Bilder öffnen, beschreiben, Konsole ohne Fehler.
- [ ] **Step 4:** Commit `calib(web): Banner für 69 Metros und Kreisbanner` (Profil, `world.json`, PNGs).

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| Werte aus dem Profil | `node --test` PASS, `world.json.profile.web.city` vorhanden (Einzeiler-Ausgabe) |
| Karte nicht leer | `P10b-deutschland.png` + gezählte Banner |
| Nahzoom mit Erträgen | `P10b-nahzoom.png` |

## Selbstprüfung

- Entwurf §6.12 „Städte und Banner“: `city.js:51–98`, `banners.js:561–586` aus `profile`, kalibriert auf 69 Metros + ~191 Kreisbanner, Spill nach `footprint`, Kapitol unverändert → Tasks 1–3.
