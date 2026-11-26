# P7 Infrastruktur (Straßen, Bahn, Häfen, Flughäfen) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `infrastructure.json` zeigt Autobahnen, Fernstraßen und Bahnstrecken in Deutschland als Hex-Verbindungen sowie Seehäfen (metrische Tonnen) und Flughäfen (Fluggäste, Fracht) nach Vertrag v3; die Web-Ebenen zeigen deutsche Klassen und Einheiten.

**Architecture:** Die Rasterung (Abtasten, Hex-Walk, Begradigen) bleibt. Neu: deutsche Straßenauswahl in `NaturalEarthRoads`, Klassenregel nach Sichtung der NE-Attribute, Routennamen „A 7“/„B 1“, `Locator` aus `_world.state_abbr` und `cities.city_of_county`, Häfen/Flughäfen aus `ports_eu`/`airports_eu`, Flughafenklassen aus `profile.airport_classes`. Web: `ext/layers/{improvements,tips,model}.js` mit deutschen Texten, Tonnen, Fluggästen, Hafenstufen aus `profile.web.port_tiers_t`.

**Tech Stack:** Python 3.11+ Standardbibliothek, ES-Module, `unittest`, Chrome-Headless (00 §1.1).

**Spec:** Entwurf §6.10, §6.11 (`build/infrastructure.py`), §6.13 (infrastructure.json), §8 (P7, Merge-Reihenfolge); P §1.10, §3.2; Übersicht `00-uebersicht.md` §5.1 (`airport_classes`, `web.port_tiers_t`), §5.7.15–§5.7.16, §5.8, §5.9, §5.10.7, §8 Punkt 10.

**Paket:** P7 · Branch `a1/P7` · hängt ab von: P5b, P4e, P10a (für `w.profile` im Web) · sonnet / high · Port 8777

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur die Dateien aus 00 §3.3, Zeile P7; in `natural_earth.py` nur die Klasse `NaturalEarthRoads`.
- `REQUIRES = ["_world", "natural_earth_roads", "gisco_countries", "ports_eu", "airports_eu", "cities.json"]`.
- `road_classes` = `[{"id": "autobahn", "name": "Autobahn"}, {"id": "major", "name": "Fernstraße"}]`; Felder `ports[]`/`airports[]` exakt nach 00 §5.10.7.
- Profilwerte `airport_classes` und `web.port_tiers_t` werden gelesen, nicht geändert (Vorschläge in den Bericht, 00 §5.1).
- Dateigröße `infrastructure.json` < 300 kB (bestehende Prüfung `infrastructure.py:448`).
- Texte deutsch, auch in den drei Web-Dateien (direkte Literale; P9 berührt diese Dateien nicht).
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. NE-Feld `level` gibt es vermutlich nur für Nordamerika (Entwurf §6.10 [A]): die Autobahnregel muss auf belegten Attributen beruhen (Sichtung Task 1) – sonst gibt es keine Klasse 0.
2. Grenzüberschreitende Straßen/Bahnen: Stichproben im Ausland (`owner == -2`) fallen weg (bestehende Regel), Bahn-Clip über `gisco_countries`.
3. Häfen ohne Koordinate fallen weg und werden im check gezählt (Entwurf §6.10).
4. Hafen an einer Flussmündung (Hamburg, Bremen) liegt evtl. auf einer Wasserzelle: `SITE_RINGS` (2) zieht ihn auf Land; bei 8 km reicht das? – Zahl der nicht platzierten Standorte ausgeben.
5. Flughafen mit Fracht, aber ohne Fluggäste (Leipzig/Halle hat beides; reine Frachtplätze selten): bleibt mit `passengers` `null`, Klasse nach Fluggästen → `null`-sicher behandeln.

---

### Task 1: Sichtung der NE-Straßen und Klassenregel

**Files:** Modify `pipeline/sources/natural_earth.py` (`NaturalEarthRoads`: `sov_a3 == "DEU"`, Fenster `bbox_lonlat`, Texte deutsch)

- [ ] **Step 1:** `uv run python -m pipeline fetch natural_earth_roads && uv run python -m pipeline process natural_earth_roads`; dann per Einzeiler die DE-Straßen nach `(type, expressway, scalerank)` zählen und 20 Beispielnamen ausgeben.
- [ ] **Step 2:** Regel festlegen und im Bericht begründen. Vorgabe, falls die Sichtung sie trägt: Klasse 0 `autobahn` = `expressway == 1`; Klasse 1 `major` = übrige Straßen mit `scalerank <= MAJOR_MAX_SCALERANK` oder `type` ∈ `MAJOR_TYPES`, sofern keine Autobahn dieselben Zellen verbindet. Trägt `expressway` nicht (weniger als die Hälfte der Linien mit Namen „A …“ hat `expressway == 1`), Klasse 0 über den Namen `^A ?\d+`.
- [ ] **Step 3:** Commit `feat(sources): Natural-Earth-Straßen für Deutschland`.

### Task 2: Builder

**Files:** Modify `pipeline/build/infrastructure.py`, `tests/test_infrastructure.py`

**Interfaces:**
- Consumes: `cities.city_of_county`, `_world.state_abbr`, Interims 00 §5.7.15–§5.7.16, `profile.get().airport_classes`.
- Produces: `def _route_name(name: str | None) -> str | None` („A7“, „A 7“, „BAB 7“ → „A 7“; „B1“ → „B 1“; sonst `None`), `def _route_key(name: str) -> tuple`, `def airport_class(passengers: int | None, classes: tuple) -> str | None`, `infrastructure.json` nach 00 §5.10.7.

- [ ] **Step 1: Failing tests** (US-Tests `test_classes_names_and_land_rules` und `test_route_name_order` umschreiben; Hex-Tests bleiben):
  ```python
  def test_route_names(self):
      self.assertEqual([infra._route_name(n) for n in ("A7", "A 7", "BAB 7", "B1", "E45", None)], ["A 7", "A 7", "A 7", "B 1", None, None])
      self.assertEqual(sorted(["B 1", "A 10", "A 7", "A 1"], key=infra._route_key), ["A 1", "A 7", "A 10", "B 1"])
  def test_classes(self):   # Mini-Gitter wie im bestehenden Test; eine expressway-Linie, eine major, eine im Ausland
      d = <build_roads(...)>
      self.assertEqual({l["class"] for l in d}, {0, 1}); self.assertFalse(any(<Ausland-Zelle> in l["cells"] for l in d))
  def test_airport_class(self):
      cl = profile.DE.airport_classes
      self.assertEqual([infra.airport_class(p, cl) for p in (60_000_000, 3_000_000, 500_000, 50_000, None)], ["L", "M", "S", "N", None])
  def test_ports_without_coord_dropped(self):
      ...  # build_ports mit einem Hafen ohne lon → nicht in der Ausgabe, Zähler 1
  ```
  (Form der Rückgabe von `build_roads` aus dem bestehenden Test übernehmen.)
- [ ] **Step 2:** `uv run python -m unittest tests.test_infrastructure -v` → FAIL.
- [ ] **Step 3:** Implementieren: Klassenregel aus Task 1; `RULES`, `HUBS` (`{"L": "Großflughafen", "M": "Mittlerer Flughafen", "S": "Kleiner Flughafen", "N": "Regionalflughafen"}`), `ROAD_CLASSES`, `RAIL_TIERS` (`Hauptstrecke`, `Nebenstrecke`) deutsch; `RULES` nennen Quellen und die Regel aus Task 1, bei Häfen ausdrücklich „nur Seehäfen; Binnenhäfen wie Duisburg fehlen in A1“ (Entwurf §6.10); Häfen `type: "see"`, `rank` nach `tons`; `check()` zählt Häfen ohne Koordinate als NOTE.
- [ ] **Step 4:** PASS; `grep -nE "Interstate|USACE|FAA|short tons|enplanement|cargo_lbs|census_boundaries|cbsa_delineation" pipeline/build/infrastructure.py` → leer.
- [ ] **Step 5:** Commit `feat(infrastructure): Autobahnen, Seehäfen und Flughäfen für Deutschland`.

### Task 3: Web-Ebenen

**Files:** Modify `web/js/ext/layers/improvements.js` (Z. 259–262 `portTier` aus `w.profile.web.port_tiers_t`), `web/js/ext/layers/tips.js` (Texte, Einheiten „t“, „Fluggäste“, „Fracht“, Zahlen über `format.js`; `HUB_NAME`/`PORT_TYPE` deutsch), `web/js/ext/layers/model.js` (Z. 56–68: Hafenstufen aus `tons` statt USACE-Rang; Feldnamen `passengers`, `cargo_t`)

- [ ] **Step 1:** Ändern; `grep -nE "short tons|enplanement|lb|trillion|USACE|FAA|Interstate" web/js/ext/layers/{improvements,tips,model}.js` → leer.
- [ ] **Step 2:** Commit `feat(web): Infrastruktur-Ebenen deutsch`.

### Task 4: Echter Bau und Sichtprüfung

- [ ] **Step 1:** `uv run python -m pipeline build infrastructure --force` (Zahl der Links je Klasse, Häfen, Flughäfen, nicht platzierte Standorte sichern).
- [ ] **Step 2:** Abnahmebefehl P7 aus 00 §6 → `1`.
- [ ] **Step 3:** `uv run python -m pipeline check 2>&1 | grep -E "infrastructure"` → keine `FAIL`.
- [ ] **Step 4:** Sichtprüfung nach 00 §1.1, Port 8777, Nahzoom Rhein-Ruhr (Hash `#at=<Köln>,2.5`) → `docs/abnahme/a1/P7-strassen.png`: Autobahnen und Bahn als Hex-Verbindungen, Flughafen Köln/Bonn oder Düsseldorf; zweites Bild Hamburg (`#at=<Hamburg>,2.5`) → `docs/abnahme/a1/P7-hafen.png` mit Hafen-Symbol. Bilder öffnen, beschreiben, Konsole ohne Fehler.
- [ ] **Step 5:** Commit `data: Infrastruktur` (`web/data/infrastructure.json`, PNGs).

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| Klassenregel belegt | Zählung Task 1 Step 1 + Begründung |
| Datei < 300 kB | Abnahmebefehl P7 |
| keine US-Begriffe | leere `grep`-Ausgaben Task 2 Step 4, Task 3 Step 1 |
| Ebenen im Browser | zwei PNGs + Beschreibung |
| Vorschläge zu `airport_classes`/`port_tiers_t` | Verteilung der Klassen/Stufen im Bericht |

## Selbstprüfung

- Entwurf §6.10: NE 10m, Autobahnregel nach Sichtung, „A 7“/„B 1“, nur Seehäfen aus `mar_go_aa`, UN/LOCODE-Koordinaten, Flughäfen Eurostat + OurAirports, metrische Tonnen, Fluggäste, Größenklassen aus dem Profil → Tasks 1–3.
