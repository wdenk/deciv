# A1 Deutschland-Karte: Übersicht des Umsetzungsplans

Stand 2026-11-26. Grundlage: der freigegebene Entwurf [`docs/superpowers/specs/2026-11-26-deutschland-karte-design.md`](../../specs/2026-11-26-deutschland-karte-design.md), im Folgenden „Entwurf §n“. Belege: `docs/research/datenquellen.md` („R §n“) und `docs/research/portierungsanalyse.md` („P §n“, Zeilen beziehen sich auf Commit 1 = Originalstand).

Diese Datei ist die **eine Stelle** für alles, was mehrere Pakete teilen: Arbeitsweise (§1), Reihenfolge (§3), Schnittstellen (§5) und Abnahmebefehle (§6). Jeder Paketplan verweist hierher („00 §5.3“). Ein Ausführender liest: seinen Paketplan, diese Datei, den Entwurf. Weicht ein Paketplan von dieser Datei ab, gilt diese Datei; der Ausführende meldet die Abweichung.

---

## 1. Arbeitsweise für jedes Paket (verbindlich)

1. **Start:** Der Orchestrator hat alle Pakete aus „hängt ab von“ (§2) nach `main` gemerged. Dann:
   ```bash
   cd /Users/jol/workspace/civ-eu
   mkdir -p data
   git worktree add ../civ-eu-wt/<ID> -b a1/<ID> main
   cd ../civ-eu-wt/<ID> && ln -s /Users/jol/workspace/civ-eu/data data
   ```
   `data/` (Downloads und Interims) ist so zwischen allen Worktrees geteilt; `/data` steht nach P0 in `.gitignore`. `<ID>` ist die Paketkennung aus §2 (z. B. `P3c`), der Branch heißt `a1/<ID>`.
2. **Ausgangslage prüfen:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` muss vor der ersten Änderung die Zeile aus §6 für das Vorgängerpaket zeigen (nach P1 durchgehend `OK (skipped=7)`).
3. **TDD:** Test zuerst, rot sehen, Code, grün sehen. Tests nur mit der Standardbibliothek (`unittest`), ohne Netz. Netzabrufe nur in `fetch`, nie in Tests.
4. **Ende jedes Pakets:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` zeigt `OK (skipped=7)` (keine neuen Skips, keine Fehler). Erst dann der letzte Commit.
5. **`uv.lock`:** Schreibt `uv run` die Datei um, ohne dass sich Abhängigkeiten geändert haben, wird sie mit `git checkout uv.lock` zurückgesetzt und nicht committet (Ausnahme: P0, dort ändert sich der Projektname).
6. **Commits:** klein, je Task mindestens einer, auf `a1/<ID>`. Jede Nachricht endet mit der Zeile
   `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`
   Nichts wird gepusht, nichts nach `main` gemerged (das macht der Orchestrator).
7. **Dateigrenzen:** Ein Paket ändert nur die Dateien seiner Liste in §3.3. Braucht es eine andere Datei, hält es an und meldet das (die Parallelplanung hängt daran). Ausnahme: neue Fixture-Dateien unter `tests/fixtures/<ID>/`.
8. **Erzeugte Dateien in `web/data/`:** Ein Paket committet nur die Dateien, die sein eigener Builder schreibt (Spalte „web/data“ in §3.3). `sources.json` committen nur P3d und P11.
9. **Belege:** „geprüft“, „läuft“, „grün“ gilt nur mit einer im selben Schritt erzeugten Ausgabe (Testlauf, Befehlsausgabe, Screenshot). Jeder Paketplan nennt am Ende unter „Zu belegende Aussagen“, was der Abschlussbericht mit welcher Ausgabe belegen muss. Fehlt ein Beleg, steht im Bericht „nicht belegt“.
10. **Deutsche Zahlen:** Texte mit Dezimalkomma (`1.234,56`) werden mit `pipeline.core.denum` (00 §5.4) geparst, nie mit `float()`. Wer eine solche Datei liest, schreibt dafür einen Test.
11. **Texte:** Alles, was die Pipeline nach `web/data` oder in `SourceInfo` schreibt, ist Deutsch. Code-Bezeichner bleiben Englisch (Stil des Originals).
12. **Abschlussbericht** an den Orchestrator (höchstens 40 Zeilen): erledigte Tasks mit Commit-Hashes, die Belege nach Punkt 9, Abweichungen vom Plan, offene Punkte, vorgeschlagene Profilwerte (falls der Plan das verlangt).

### 1.1 Sichtprüfung im Browser (für Pakete mit sichtbarem Ergebnis)

Port je Paket steht in §2 (parallel laufende Pakete kollidieren so nicht).

```bash
uv run python -m pipeline serve --port <PORT>          # im Hintergrund starten (run_in_background)
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --hide-scrollbars \
  --window-size=1440,900 --virtual-time-budget=20000 --enable-logging=stderr --v=0 \
  --screenshot="docs/abnahme/a1/<ID>-<motiv>.png" "http://127.0.0.1:<PORT>/<hash>" 2> "<scratchpad>/<ID>-<motiv>.log"
grep -iE "uncaught|error" "<scratchpad>/<ID>-<motiv>.log" || echo "keine Konsolenfehler"
```

- Danach die PNG-Datei mit dem Read-Werkzeug öffnen und im Bericht in einem Satz beschreiben, was zu sehen ist. Der Screenshot zählt nur, wenn das im Plan genannte Merkmal darauf erkennbar ist.
- Steht ein Browser-Werkzeug (Playwright, Claude Browser) zur Verfügung, darf es statt Chrome-Headless genutzt werden; die PNG-Datei liegt dann unter demselben Namen.
- Hash-Format (`web/js/app/urlstate.js`): `#lens=<id>&city=<id>&state=<NUTS1>&at=<x>,<y>,<zoom>`; `x`, `y` in Karten-km, `zoom` = log2(Maßstab / Maßstab der Startansicht). Karten-km eines Orts:
  ```bash
  uv run python -c "import json,sys;from pipeline.core.geo import MapProjection as M;p=json.load(open('web/data/world.json'))['projection'];print([round(v) for v in M(**p)(float(sys.argv[1]),float(sys.argv[2]))])" 13.405 52.52
  ```
- Der Server wird am Ende des Pakets beendet.

---

## 2. Pakete

Reihenfolge = Spalte „Gruppe“ (G0 zuerst). Innerhalb einer Gruppe laufen Pakete parallel, sobald ihre Vorgänger gemerged sind. Modell/Effort ist eine Empfehlung.

| ID | Plandatei | Inhalt | hängt ab von | Gruppe | Modell / Effort | Port |
|---|---|---|---|---|---|---|
| P0 | `P0-ausgangsbasis.md` | Name euciv, Herkunft, Platzhalter-Adressen | – | G0 | haiku / low – reines Suchen und Ersetzen | – |
| M1 | `M1-landbedeckung.md` | Machbarkeit WorldCover | P0 | G1 | sonnet / high – TIFF-Binärformat und Georeferenz verlangen Sorgfalt | – |
| M2 | `M2-mastr.md` | Machbarkeit MaStR-Gesamtexport | P0 | G1 | sonnet / high – unbekannte Download-Seite, großes XML | – |
| M3 | `M3-ba-beschaeftigte.md` | Machbarkeit BA-Beschäftigte nach WZ | P0 | G1 | sonnet / high – verwinkeltes Statistikangebot, Geheimhaltung zählen | – |
| P1 | `P1-abspecken.md` | Profilgerüst, Abschaltliste, Importe lösen, Tests aufteilen/überspringen | P0 | G1 | sonnet / medium – viele kleine, klar umrissene Eingriffe | – |
| P2a | `P2a-geo-profil.md` | LAEA, `MapProjection`, Profil vollständig, `--profile`, 8-km-Hexfall | P1 | G2 | opus / medium – zentrale Schnittstelle, Formeln gegen Quelle | – |
| P2b | `P2b-parser.md` | `nuts.py`, `denum.py`, `xlsx.py`, `eurostat.py` | P1 | G2 | sonnet / medium – kleine reine Funktionen | – |
| P2c | `P2c-check-vertraege.md` | allgemeine `check.py`-Änderungen, Datenverträge v3 vollständig | P2a, P2b | G3 | opus / medium – großer Prüfcode, Vertrag muss zu §5 passen | – |
| P3a | `P3a-weltquellen.md` | Quellen `gisco_nuts`, `gisco_countries`, `etopo`, `natural_earth` | P2a, P2b | G3 | sonnet / medium – Muster der Originalquellen | – |
| P3b | `P3b-worldcover.md` | TIFF-Leser, Quelle `worldcover` (Variante nach M1) | P2a, M1 | G3 | sonnet / high – Binärformat, Georeferenz | – |
| P3c | `P3c-world-builder.md` | `world.py` auf Profil, GISCO, WorldCover, LAEA | P2a, P2b | G3 | opus / high – größter Builder, viele gekoppelte Regeln | – |
| P4a | `P4a-nuts-stats.md` | Quelle `nuts_stats` (Eurostat) | P2a, P2b | G3 | sonnet / high – viele Tabellen und Dimensionscodes | – |
| P4b | `P4b-staedte-quellen.md` | `eurostat_metro`, `eurostat_lau`, `geonames`, `gisco_urau` | P2a, P2b | G3 | sonnet / medium – Dateiformate bekannt | – |
| P4c | `P4c-zensus-raster.md` | Quelle `zensus_grid` | P2a, P2b | G3 | sonnet / medium – CSV mit Dezimalkomma, Geheimhaltung | – |
| P4d | `P4d-breitband-vgrdl.md` | `breitband`, `vgrdl` | P2a, P2b | G3 | sonnet / high – Tabellenköpfe ungeprüft | – |
| P4e | `P4e-haefen-flughaefen.md` | `ports_eu`, `airports_eu` | P2a, P2b | G3 | sonnet / medium – Bulk-TSV und Joins | – |
| P4f | `P4f-ba-quelle.md` | `ba_beschaeftigte` (nur wenn M3 gelingt) | P2a, P2b, M3 | G3 | sonnet / medium – Weg ist durch M3 erkundet | – |
| P8a | `P8a-kraftwerksquellen.md` | `mastr` (M2 gelingt) oder `opsd` + `wri_gppd` | P2a, P2b, M2 | G3 | sonnet / high (MaStR) bzw. medium (Rückfall) – Datenmenge | – |
| P9a | `P9a-textschicht.md` | `i18n.js`, Wörterbücher, `format.js`, `index.html`, `main.js`-Texte, `app/*` | P1 | G3 | sonnet / medium – Infrastruktur plus Übersetzung | 8779 |
| P3d | `P3d-world-kalibrierung.md` | echter world-Bau, Kalibrierung, `world.check()`, Stub-Sichttest | P3a, P3b, P3c, P2c | G4 | opus / high – Urteil über Schwellen ohne „Wahrheit“ | 8771 |
| P5a | `P5a-ertraege.md` | `yields.py` neu (NACE, BA, Euro) | P2b, P2c | G4 | opus / medium – Semantik der Erträge | – |
| P5b | `P5b-staedte-nation.md` | `cities.py` (Metro- und Kreisbanner), `nation.json` | P3d, P4a, P4b, P5a (P4f, falls gelaufen) | G5 | opus / high – Platzierung, Summen, viele Quellen | 8772 |
| P10a | `P10a-web-profil.md` | Abschaltliste, Kamera, Kunst-Schalter, Minimap im Web | P9a, P3d | G5 | sonnet / high – verstreute Logik in großen Dateien | 8781 |
| P5c | `P5c-laender.md` | `states.py` | P5b | G6 | sonnet / medium – überschaubarer Builder | 8773 |
| P6a | `P6a-linsen-basis.md` | `lenses.py`: Eurostat-, NUTS-2- und Landbedeckungslinsen, `resolution` | P5b, P4a | G6 | sonnet / high – Erhaltungsprüfung muss halten | 8774 |
| P7 | `P7-infrastruktur.md` | `infrastructure.py`, NE-Straßen, Web-Ebenen | P5b, P4e, P10a | G6 | sonnet / high – Klassenregel erst nach Sichtung | 8777 |
| P8b | `P8b-kraftwerke.md` | `resources.py` nur Kraftwerke | P5b, P8a | G6 | sonnet / medium – Builder bleibt in Form | 8778 |
| P9b | `P9b-ui-texte.md` | `ui/*`-Texte, Ertragsbericht mit `sv_employed` | P9a, P5b | G6 | sonnet / medium – viele Texte, wenig Logik | 8780 |
| P10b | `P10b-banner-kalibrierung.md` | Stadt- und Bannerschwellen aus dem Profil | P10a, P5b | G6 | opus / medium – Sichturteil | 8782 |
| P6b | `P6b-kreiswerte.md` | Zensus-, Breitband-, VGR-Linsen | P6a, P4c, P4d | G7 | sonnet / high – Raster-Aggregation | 8775 |
| P6c | `P6c-kreise.md` | `counties.py` | P6b | G8 | sonnet / medium – folgt den Linsen | 8776 |
| P11 | `P11-abnahme.md` | `pipeline all`, check, Tests, Screenshots, README | alle | G9 | opus / high – Gesamturteil, Belege | 8790 |

Pakete, die nicht laufen: P4f, wenn M3 scheitert (dann bleibt die Quelle weg, alles andere läuft unverändert, 00 §4).

---

## 3. Ablauf, Abhängigkeiten, Parallelgruppen

### 3.1 Graph

```
P0 ─┬─ M1 ──────────────────────────────┐ (wählt Variante P3b)
    ├─ M2 ──────────────────────────────┤ (wählt Variante P8a)
    ├─ M3 ──────────────────────────────┤ (P4f ja/nein)
    └─ P1 ─┬─ P2a ─┬──────────── P3c ───┤
           │       ├── P3a ─────────────┤
           ├─ P2b ─┤   P3b (nach M1) ───┼─ P3d ─┬─ P5b ─┬─ P5c
           │       ├── P2c ─── P5a ─────┤       │       ├─ P6a ── P6b ── P6c
           │       ├── P4a, P4b ────────┼───────┘       ├─ P7 (mit P4e, P10a)
           │       ├── P4c, P4d ────────┼── (zu P6b)    ├─ P8b (mit P8a)
           │       ├── P4e ─────────────┼── (zu P7)     ├─ P9b
           │       ├── P4f (nach M3) ───┼── (zu P5b)    └─ P10b
           │       └── P8a (nach M2) ───┘── (zu P8b)
           └─ P9a ─────────────── P10a (nach P3d) ───── P10b
                                                         alle ── P11
```

### 3.2 Parallelgruppen

| Gruppe | parallel | Voraussetzung |
|---|---|---|
| G0 | P0 | – |
| G1 | M1, M2, M3, P1 | P0 |
| G2 | P2a, P2b (M1–M3 laufen evtl. noch) | P1 |
| G3 | P2c, P3a, P3b, P3c, P4a, P4b, P4c, P4d, P4e, P4f, P8a, P9a | je nach §2 |
| G4 | P3d, P5a (und Reste aus G3) | je nach §2 |
| G5 | P5b, P10a | je nach §2 |
| G6 | P5c, P6a, P7, P8b, P9b, P10b | P5b (und §2) |
| G7 | P6b | P6a, P4c, P4d |
| G8 | P6c | P6b |
| G9 | P11 | alle |

### 3.3 Dateien je Paket (Grundlage der Parallelprüfung)

`tests/fixtures/<ID>/` gehört immer dem Paket `<ID>` und ist unten nicht wiederholt. „web/data“ = erzeugte Dateien, die das Paket committet.

| ID | Dateien (anlegen/ändern/löschen) | web/data |
|---|---|---|
| P0 | `README.md`, `pyproject.toml`, `uv.lock` (neu erzeugt), `.gitignore`, `pipeline/package.py`, `pipeline/__main__.py` (nur Docstring Z. 12–13), `web/index.html` (nur Z. 6–25), `web/js/app/share.js` (nur Z. 7–8), `web/dev/trailer/storyboard.js` (nur Z. 8) | – |
| M1 | `spikes/m1_worldcover.py`, `docs/research/machbarkeit-worldcover.md` | – |
| M2 | `spikes/m2_mastr.py`, `docs/research/machbarkeit-mastr.md` | – |
| M3 | `spikes/m3_ba.py`, `docs/research/machbarkeit-ba-beschaeftigte.md` | – |
| P1 | `pipeline/core/profile.py` (neu), `pipeline/build/__init__.py`, `pipeline/sources/__init__.py`, `pipeline/check.py` (nur `builder_checks`), `pipeline/build/{counties,lenses,cities,states,resources}.py`, `tests/disabled.py` (neu), `tests/test_{citizens,county_lenses,districts,growth,military,trade,wonders}.py` (Kopfzeilen), `tests/test_city_view.py` (löschen) → `tests/test_{cities,states,counties,resources}.py` (neu), `tests/test_gdp_fill.py` (Talboden-Test heraus) → `tests/test_world.py` (neu), `tests/test_profile.py` (neu) | löscht `citizens, districts, military, trade, disasters, wonders` (.json) |
| P2a | `pipeline/core/geo.py`, `pipeline/core/profile.py`, `pipeline/__main__.py`, `tests/test_geo.py` (neu), `tests/test_profile.py`, `tests/test_hexgrid.py`, `tests/make_hex_fixture.py`, `tests/fixtures/hex_cases.json` | – |
| P2b | `pipeline/core/{nuts,denum,xlsx,eurostat}.py` (neu), `pipeline/sources/_resource_util.py`, `tests/test_{nuts,denum,xlsx,eurostat}.py` (neu) | – |
| P2c | `pipeline/check.py`, `docs/DATA_CONTRACTS.md`, `tests/test_check.py`, `tests/test_builder_checks.py` | – |
| P3a | `pipeline/sources/{gisco_nuts,gisco_countries}.py` (neu), `pipeline/sources/etopo.py`, `pipeline/sources/natural_earth.py` (nur Klasse `NaturalEarth` und `BBOX`), `tests/test_world_sources.py` (neu) | – |
| P3b | `pipeline/core/tiff.py` (neu), `pipeline/sources/worldcover.py` (neu), `tests/test_tiff.py`, `tests/test_worldcover.py` (neu); Variante B zusätzlich `pipeline/build/world.py` (nur Tabelle `COVER_SCHEMES`) | – |
| P3c | `pipeline/build/world.py`, `tests/test_world.py` | – |
| P3d | `pipeline/core/profile.py` (nur Welt-Werte), `pipeline/build/world.py` (nur `check()` und Konstanten der Kalibrierpunkte), `tests/test_world.py`, `spikes/stub_web_data.py` (neu), `docs/abnahme/a1/P3d-*.png` | `world.json`, Stub `cities.json`, Stub `nation.json`, `sources.json`; löscht `states, lenses, counties, resources, infrastructure` (.json) |
| P4a | `pipeline/sources/nuts_stats.py`, `tests/test_nuts_stats.py` | – |
| P4b | `pipeline/sources/{eurostat_metro,eurostat_lau,geonames,gisco_urau}.py`, `tests/test_city_sources.py` | – |
| P4c | `pipeline/sources/zensus_grid.py`, `tests/test_zensus_grid.py` | – |
| P4d | `pipeline/sources/{breitband,vgrdl}.py`, `tests/test_kreis_sources.py` | – |
| P4e | `pipeline/sources/{ports_eu,airports_eu}.py`, `tests/test_hub_sources.py` | – |
| P4f | `pipeline/sources/ba_beschaeftigte.py`, `tests/test_ba_beschaeftigte.py` | – |
| P8a | `pipeline/sources/mastr.py` **oder** `pipeline/sources/{opsd,wri_gppd}.py`, `tests/test_power_sources.py` | – |
| P9a | `web/js/i18n.js`, `web/js/i18n/{de,de_ui}.js` (neu; `de_ui.js` leer), `web/js/format.js`, `web/index.html`, `web/js/main.js` (nur Texte, Z. 782/789 Slug), `web/js/app/{search,share,help}.js`, `web/js/app/norm.js` (neu, nur falls `search.js` nicht ohne DOM importierbar ist), `web/js/ext/layers/index.js` (nur `TOGGLES`-Texte), `web/tests/format.test.mjs` (neu), `docs/abnahme/a1/P9a-*.png` | – |
| P3d ∥ P5a | siehe oben; P5a: `pipeline/build/yields.py`, `pipeline/build/yields_us.py` (neu), `pipeline/build/cities.py` und `pipeline/build/states.py` (nur Import-Zeile), `tests/test_gdp_fill.py` → `tests/test_yields.py` | – |
| P5b | `pipeline/build/cities.py`, `tests/test_cities.py`, `docs/abnahme/a1/P5b-*.png` | `cities.json`, `nation.json` |
| P10a | `web/js/camera.js`, `web/js/main.js` (Logik), `web/js/world.js`, `web/js/ext/index.js`, `web/js/ext/layers/index.js` (Filter), `web/js/render/art/terrain.js`, `web/js/ui/minimap.js`, `web/css/style.css` (nur Minimap-Regeln), `web/tests/profile.test.mjs` (neu), `docs/abnahme/a1/P10a-*.png` | – |
| P5c | `pipeline/build/states.py`, `pipeline/build/yields_us.py` (löschen), `tests/test_states.py`, `docs/abnahme/a1/P5c-*.png` | `states.json` |
| P6a | `pipeline/build/lenses.py`, `pipeline/build/counties.py` (nur Import-Block; die alten ACS-Formeln, die `counties.py` noch braucht, werden dorthin verschoben, bis P6c sie ersetzt), `tests/test_lenses.py` (neu), `docs/abnahme/a1/P6a-*.png` | `lenses.json` |
| P7 | `pipeline/build/infrastructure.py`, `pipeline/sources/natural_earth.py` (nur Klasse `NaturalEarthRoads`), `web/js/ext/layers/{improvements,tips,model}.js`, `tests/test_infrastructure.py`, `docs/abnahme/a1/P7-*.png` | `infrastructure.json` |
| P8b | `pipeline/build/resources.py`, `tests/test_resources.py`, `docs/abnahme/a1/P8b-*.png` | `resources.json` |
| P9b | `web/js/ui/{cityPanel,infoPanel,lenses,pedia,statePanel,tooltip,topbar,yieldReport}.js`, `web/js/i18n/de_ui.js`, `docs/abnahme/a1/P9b-*.png` | – |
| P10b | `web/js/render/art/city.js`, `web/js/render/banners.js`, `pipeline/core/profile.py` (nur `web.city`, `web.banner`), `web/tests/profile.test.mjs`, `docs/abnahme/a1/P10b-*.png` | `world.json` (nur neu gebaut, damit `profile.web` stimmt) |
| P6b | `pipeline/build/kreiswerte.py` (neu), `pipeline/build/lenses.py`, `tests/test_kreiswerte.py` (neu), `docs/abnahme/a1/P6b-*.png` | `lenses.json` |
| P6c | `pipeline/build/counties.py`, `tests/test_counties.py`, `docs/abnahme/a1/P6c-*.png` | `counties.json` |
| P11 | lesend alles; ändern: `README.md`, kleine Korrekturen mit Meldung, `docs/abnahme/a1/*` | alle |

### 3.4 Überschneidungsprüfung der Parallelgruppen

Geprüft wurde jede Datei der Gruppen G1, G2, G3, G4, G5 und G6 gegen alle anderen Pakete derselben Gruppe:

- **G1:** M1–M3 schreiben nur `spikes/m<n>_*.py` und `docs/research/machbarkeit-*.md`; P1 berührt weder `spikes/` noch `docs/`. Keine Überschneidung.
- **G2:** P2a (`geo.py`, `profile.py`, `__main__.py`, Hex-Tests) gegen P2b (vier neue `core`-Module, `_resource_util.py`, vier neue Tests). Keine Überschneidung.
- **G3:** P2c besitzt `check.py`, `DATA_CONTRACTS.md` und die zwei Check-Tests. P3a, P3b, P4a–P4f, P8a legen je eigene Quellmodule und Testdateien an; P3a ändert nur die Klasse `NaturalEarth` (P7 später nur `NaturalEarthRoads`, nicht in G3). P3c besitzt `world.py` und `tests/test_world.py`; P3b ändert `world.py` nur in Variante B, und Variante B läuft deshalb **nach** P3c (00 §4). P9a berührt nur `web/`. Keine Überschneidung.
- **G4:** P3d (`profile.py`, `world.py`, `tests/test_world.py`, `spikes/stub_web_data.py`, `web/data/{world,cities,nation,sources}.json`) gegen P5a (`yields.py`, `yields_us.py`, Import-Zeile in `cities.py`/`states.py`, `tests/test_yields.py`). P3d schreibt den Stub `web/data/cities.json`, ändert aber `pipeline/build/cities.py` nicht. Keine Überschneidung.
- **G5:** P5b (`cities.py`, `tests/test_cities.py`, `web/data/{cities,nation}.json`) gegen P10a (nur `web/js`, `web/css`). Keine Überschneidung.
- **G6:** P5c (`states.py`, `yields_us.py`), P6a (`lenses.py`, Import-Block von `counties.py`), P7 (`infrastructure.py`, `NaturalEarthRoads`, drei `ext/layers`-Dateien), P8b (`resources.py`), P9b (`ui/*` ohne `minimap.js`, `de_ui.js`), P10b (`city.js`, `banners.js`, `profile.py`). `profile.py` ändert in G6 nur P10b. `counties.py` ändert in G6 nur P6a. Keine Überschneidung.
- **Bewusst nicht parallel:** `profile.py` ändern nur P1 → P2a → P3d → P10b, nacheinander. `main.js` und `ext/layers/index.js` ändern P9a, dann P10a. `lenses.py` ändern P6a, dann P6b. `counties.py` ändern P1, P6a (Import), P6c, nacheinander. `DATA_CONTRACTS.md` ändert nur P2c (der ganze Vertrag v3 nach §5); spätere Pakete melden Abweichungen, statt ihn zu ändern.

---

## 4. Machbarkeitsversuche: Ausgänge und was der Orchestrator danach tut

Jeder Versuch schreibt `docs/research/machbarkeit-<name>.md` mit: Frage, Ergebnis (gelungen / gescheitert nach Abbruchkriterium), Abrufbelege (URL, HTTP-Status, Größe, Datum), was belegt ist und was nicht, Folgen für die Pakete.

| Versuch | gelungen | gescheitert |
|---|---|---|
| M1 WorldCover | P3b läuft in **Variante A** (Quelle `worldcover`). Die Notiz nennt die gewählte Übersichtsstufe; P3b übernimmt sie. | P3b läuft in **Variante B** (DLR-Corine-WMS, Schema `clc`) und erst **nach** P3c, weil Variante B die Tabelle `COVER_SCHEMES` in `world.py` ergänzt. Der Orchestrator trägt in P3d als Kalibrierquelle „clc“ ein. Scheitert auch B, entscheidet der Auftraggeber (Rückfall 2 aus Entwurf §7). |
| M2 MaStR | P8a läuft in **Variante A** (Quelle `mastr`). | P8a läuft in **Variante B** (`opsd` + `wri_gppd`). P8b braucht keine Änderung: es liest, was da ist (00 §5.7.12). A1 wird so abgenommen, mit offenem Hinweis auf Windkraft (Entwurf §12, Antwort 2). |
| M3 BA | P4f läuft. | P4f entfällt. P5a/P5b/P5c brauchen keine Änderung: ohne Interim `ba_beschaeftigte` sind Science und Culture für Kreise und Städte null, Länder und Bund nehmen Eurostat (Entwurf §6.5 Rückfall, §12 Antwort 1). |

---

## 5. Schnittstellen

### 5.1 Profil (`pipeline/core/profile.py`; P1 legt das Gerüst an, P2a vervollständigt)

```python
@dataclass(frozen=True)
class Relief:
    hills_std_m: float           # Start 40.0   (Original 85)
    mountains_std_m: float       # Start 130.0  (Original 260)
    mountains_mean_m: float      # Start 2300.0
    peaks_mean_m: float          # Start 2700.0
    valley_min_samples: int      # 6
    valley_low_share: float      # 0.6
    valley_max_alt_m: float      # 400.0
    valley_span_m: float         # 60.0

@dataclass(frozen=True)
class Profile:
    id: str                      # "de"
    country: str                 # "DE"  (NUTS-Präfix und GISCO CNTR_ID)
    nuts_version: int            # 2024
    radius_km: float             # 8.0
    margin_factor: float         # 8.0   → margin_km
    projection: str              # "laea"
    projection_epsg: int         # 3035
    projection_params: dict      # {"lat0": 52.0, "lon0": 10.0, "false_easting": 4321000.0,
                                 #  "false_northing": 3210000.0, "a": 6378137.0, "inv_f": 298.257222101}
    bbox_lonlat: tuple           # (2.0, 45.0, 18.0, 57.0) = lon_min, lat_min, lon_max, lat_max (ETOPO- und Quellfenster)
    etopo_stride: int            # 1
    coast_depth_m: float         # -50.0
    relief: Relief
    urban_min_pct: int           # 30
    river_max_rank: int          # 10
    capital: str                 # "DE001MC"
    plant_min_mw: dict           # {"hydro": 100, "coal": 500, "gas": 500, "pumped_storage": 300}
    cluster_min_base_mw: dict    # {"wind": 500, "solar": 500, "battery": 400, "geothermal": 100}  (Basis R = 25)
    offshore_reach_km: float     # 130.0
    airport_classes: tuple       # (("L", 10_000_000), ("M", 2_000_000), ("S", 200_000), ("N", 1))  Fluggäste/Jahr, absteigend
    county_banners: bool         # True: Metropolregionen + Kreisbanner (Städtemodus de); eu später False
    lenses: tuple                # aktive Linsen-ids, die 22 aus 00 §5.11 in Tabellenreihenfolge
    disabled: tuple              # ("cityView", "advisors", "citizens", "districts", "military", "trade", "disasters", "wonders")
    disabled_sources: tuple      # 26 Modulnamen, 00 §5.1.1
    terms: dict                  # 00 §5.1.2
    art: dict                    # {"us_regions": False}
    web: dict                    # {"max_rpx": 150, "portrait_zoom": 1.3, "focus_city_min_rpx": 20,
                                 #  "focus_state_max_rpx": 55, "port_tiers_t": [50_000_000, 10_000_000]}
                                 # P10b ergänzt "city" und "banner"

    margin_km: float             # property: margin_factor * radius_km
    raster_step_km: float        # property: radius_km / 12
    label_km: tuple[float, float]        # property: (0.56 * radius_km, 4.4 * radius_km)
    cluster_min_mw: dict[str, int]       # property: {k: round(v * (radius_km / 25) ** 2)}
    offshore_rings: int          # property: math.ceil(offshore_reach_km / (math.sqrt(3) * radius_km))
    def in_area(self, code: str) -> bool          # code.startswith(self.country)
    def web_dict(self) -> dict                    # {"id", "radius", "disabled": list, "terms", "art", "web"}

PROFILES: dict[str, Profile]     # {"de": DE}; ein Profil "eu" gibt es in A1 nicht
ENV = "EUCIV_PROFILE"
def get(profile_id: str | None = None) -> Profile        # None → os.environ.get(ENV, "de"); unbekannt → ValueError
def is_disabled(name: str) -> bool                       # name in get().disabled
def is_disabled_source(name: str) -> bool                # name in get().disabled_sources
def select_from_argv(argv: list[str]) -> None            # "--profile X" / "--profile=X" → os.environ[ENV] = X (geprüft)
```

Sollwerte für Tests (P2a): R = 8 → `margin_km` 64.0, `raster_step_km` 0.6667 (4 Stellen), `label_km` (4.48, 35.2), `cluster_min_mw` {wind 51, solar 51, battery 41, geothermal 10}, `offshore_rings` 10. R = 25 (über `dataclasses.replace`) → 200.0, 2.0833, (14.0, 110.0), {500, 500, 400, 100}, 4.

Kalibrierte Werte ändern nur: P3d (`margin_factor`, `coast_depth_m`, `relief`, `urban_min_pct`, `river_max_rank`) und P10b (`web.city`, `web.banner`). `plant_min_mw`, `airport_classes`, `web.port_tiers_t` sind in A1 fest; P7/P8b schlagen Änderungen nur im Bericht vor.

#### 5.1.1 `disabled_sources` (26, Modulnamen in `pipeline/sources/`)

`acs, bea_gdp, bls_qcew, cbsa_delineation, cdc_places, census_boundaries, census_gazetteer, dmdc, eia_860m, eia_coal, eia_shale_plays, faf5, ipeds, mirta, msha_mines, nlcd, noaa_billion, nps, nps_visits, nrhp_nhl, nsf_herd, oldcc, openfema, pep, transport_hubs, usrc_2020`

Aktiv bleiben nach P1: `etopo`, `natural_earth` (Quellen `natural_earth`, `natural_earth_roads`). Neue Quellen der Pakete P3a–P8a sind nicht in der Liste.

#### 5.1.2 `terms`

`{"l1": "Bundesland", "l1s": "Bundesländer", "l3": "Kreis", "l3s": "Kreise", "metro": "Metropolregion", "metros": "Metropolregionen", "nation": "Deutschland", "code": "NUTS"}`

### 5.2 Geometrie (`pipeline/core/geo.py`, P2a)

```python
class LAEA:   # ellipsoidisch, EPSG Guidance Note 7-2, Abschnitt Lambert Azimuthal Equal Area
    def __init__(self, lat0=52.0, lon0=10.0, false_easting=4321000.0, false_northing=3210000.0,
                 a=6378137.0, inv_f=298.257222101): ...
    def __call__(self, lon: float, lat: float) -> tuple[float, float]   # (E, N) in Metern, EPSG:3035
    def inverse(self, e: float, n: float) -> tuple[float, float]        # (lon, lat)

@dataclass
class MapProjection:
    min_x: float; max_y: float; margin: float
    kind: str = "laea"            # "laea" | "albers_us" (US-Erbe, sphärisch wie bisher)
    params: dict | None = None    # LAEA-Argumente (= Profile.projection_params); None = Standardwerte
    epsg: int | None = None       # 3035 bei "laea"
    def native(self, lon, lat) -> tuple[float, float]          # km in der Projektionsebene, y nach oben (LAEA: E/1000, N/1000)
    def from_native(self, xn: float, yn: float) -> tuple[float, float]   # → Karten-km (xn - min_x + margin, max_y - yn + margin)
    def __call__(self, lon, lat) -> tuple[float, float]         # from_native(*native(lon, lat))
    def inverse(self, x, y) -> tuple[float, float]              # Karten-km → (lon, lat)
    def to_dict(self) -> dict    # {"min_x","max_y","margin","kind","params","epsg"}; MapProjection(**d) stellt sie wieder her
```

Zensus-Mittelpunkte (EPSG:3035, Meter) → Karten-km: `proj.from_native(x_m / 1000, y_m / 1000)`.

### 5.3 NUTS (`pipeline/core/nuts.py`, P2b)

```python
NUTS1_ABBR: dict[str, str]        # DE1 BW, DE2 BY, DE3 BE, DE4 BB, DE5 HB, DE6 HH, DE7 HE, DE8 MV, DE9 NI,
                                  # DEA NW, DEB RP, DEC SL, DED SN, DEE ST, DEF SH, DEG TH  (16)
AGS_LAND_TO_NUTS1: dict[str, str] # 01 DEF, 02 DE6, 03 DE9, 04 DE5, 05 DEA, 06 DE7, 07 DEB, 08 DE1,
                                  # 09 DE2, 10 DEC, 11 DE3, 12 DE4, 13 DE8, 14 DED, 15 DEE, 16 DEG  (16)
NUTS2021_TO_2024: dict[str, str]  # DEG04 DEG0S, DEG0B DEG0Q, DEG0F DEG0T, DEG0H DEG0V, DEG0I DEG0U,
                                  # DEG0N DEG0R, DEG0P DEG0R  (7, Entwurf §6.3)
NUTS3_RE = re.compile(r"^[A-Z]{2}[0-9A-Z]{3}$")
CITY_ID_RE = re.compile(r"^(?:[A-Z]{2}\d{3}MC?|[A-Z]{2}[0-9A-Z]{3})$")
def to_2024(code: str) -> str                          # Tabelle, sonst unverändert; nur für Kennungen, nie für Werte
def codes_to_2024(codes: Iterable[str]) -> list[str]   # übersetzt, ohne Dubletten, sortiert
def level(code: str) -> int                            # len(code) - 2: "DE"→0, "DE1"→1, "DE11"→2, "DE111"→3
def parent(code: str, lvl: int) -> str                 # code[: lvl + 2]
```

### 5.4 Deutsche Zahlen (`pipeline/core/denum.py`, P2b)

```python
SECRET = frozenset({"", "-", "–", "—", "KLAMMERN", ".", "x", "X", "/", "...", "…"})
def parse_de_number(text: str | None) -> float | None
    # "1.234,56"→1234.56, "1234,5"→1234.5, "-3,2"→-3.2, "12"→12.0, " 7 "→7.0;
    # None für None, SECRET und Werte in Klammern "(12)"; sonst ValueError (Formatwechsel soll auffallen)
def parse_de_int(text: str | None) -> int | None      # wie oben, ganzzahlig; "1.234"→1234; "1,5"→ValueError
```

### 5.5 XLSX (`pipeline/core/xlsx.py`, P2b; aus `sources/_resource_util.py:56–113` herausgelöst)

```python
def xlsx_sheets(path: Path) -> list[str]
def xlsx_rows(path: Path, sheet: str | None = None) -> Iterator[dict[str, str]]       # unverändert übernommen
def xlsx_records(path: Path, header_cell: str, sheet: str | None = None) -> Iterator[dict[str, str]]  # unverändert
def num(text: str) -> float | None                                                    # unverändert (Punkt-Dezimal aus XLSX-Zellen)
```
`_resource_util.py` importiert diese Namen aus `core.xlsx` und reicht sie weiter (die abgeschalteten US-Quellen bleiben importierbar).

### 5.6 Eurostat (`pipeline/core/eurostat.py`, P2b)

```python
API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
BULK = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/"
def api_url(table: str, params: dict[str, str | list[str]]) -> str   # API + table + "?format=JSON&lang=de&" + Parameter (Listen wiederholt)
def bulk_url(table: str) -> str                                      # BULK + table + "?format=TSV&compressed=true"
def jsonstat_values(doc: dict) -> dict[tuple[str, ...], float | None]  # Schlüssel in der Reihenfolge doc["id"]; fehlend/":" → None
def read_bulk_tsv(path: Path) -> Iterator[tuple[dict[str, str], dict[str, float | None]]]
    # gz oder Klartext; Kopf "freq,unit,...,geo\TIME_PERIOD"; ":" → None; Flaggen ("12.3 p", ": c") abgetrennt
```

### 5.7 Interim-Formate neuer Quellen

Alle: `process()` gibt dazu `"vintage"` (deutscher Text) und `"_files"` zurück (Original-Konvention). Codes sind NUTS 2024. Nur Regionen mit `profile.get().in_area(code)` werden gespeichert, außer wo anders vermerkt.

1. **`gisco_nuts`** (P3a; ersetzt `census_boundaries`, gleiche Form):
   `{"nuts_version": 2024, "states": [{"fips": "DE1", "abbr": "BW", "name": "Baden-Württemberg", "rings": [[[lon, lat], …]]}], "counties": [{"geoid": "DE111", "name": "Stuttgart, Stadtkreis", "state_fips": "DE1", "rings": …, "lon": float, "lat": float}]}` – `name` = GISCO `NUTS_NAME`; `abbr` aus `nuts.NUTS1_ABBR`; `lon`/`lat` = flächengewichteter Schwerpunkt des größten Rings.
2. **`gisco_countries`** (P3a): `{"countries": [{"id": "FR", "name": "Frankreich", "rings": …}]}` – alle Länder außer `profile.country`, nur Ringe, die `bbox_lonlat` schneiden.
3. **`natural_earth`** (P3a): `{"lakes": [{"name", "rings"}], "rivers": [{"name", "rank", "featurecla", "line"}]}` – 1:10m (`ne_10m_lakes`, `ne_10m_lakes_europe`, `ne_10m_rivers_lake_centerlines`, `ne_10m_rivers_europe`), Fenster `bbox_lonlat`. Der Schlüssel `countries` entfällt (Ausland kommt aus `gisco_countries`).
4. **`etopo`** (P3a): unverändert `{"lat": [], "lon": [], "alt": []}`; Fenster `bbox_lonlat`, `STRIDE = etopo_stride`.
5. **`worldcover`** (P3b): `{"scheme": "worldcover", "level": int, "x0": float, "y0": float, "dx": float, "dy": float, "cols": int, "rows": [str], "legend": {char: code}}` – Gitter in EPSG:4326; `x0`/`y0` = Länge/Breite der **Mitte** von Pixel (0, 0); `dy` < 0; Zugriff wie NLCD: `c = round((lon - x0) / dx)`, `r = round((lat - y0) / dy)`; Code 0 = keine Daten. Variante B: `"scheme": "clc"`, `crs` und Codes nach CLC.
6. **`nuts_stats`** (P4a):
   ```
   {"nuts_version": 2024,
    "years": {"population": 2025, "employment": 2023, "gdp": 2023, "area": int, "pop_change": int, "tourism": int,
              "tertiary": int, "unemployment": int, "poverty": int, "life_expectancy": int, "rd": int},
    "regions": {"<NUTS 0–3>": {"level": 0..3, "name": str | None,
        "population": int|None, "pop_65plus": int|None, "area_km2": float|None, "pop_change": float|None,   # ‰ je Jahr
        "gdp": float|None, "gdp_per_capita": float|None,                                                   # EUR
        "employed": int|None,                                                                              # Personen, TOTAL
        "jobs": {"TOTAL","A","B-E","C","F","G-J","J","K-N","M_N","O-U","R-U": int|None},                    # Personen
        "nights": int|None,
        "tertiary": float|None, "unemployment": float|None, "poverty": float|None, "rd": float|None,      # Anteile 0..1
        "life_expectancy": float|None}}}                                                                   # Jahre
   ```
   Nur NUTS-2024-Codes: die sieben Schlüssel von `nuts.NUTS2021_TO_2024` und Extra-Regio-Codes (`…Z`, `…ZZ`, `…ZZZ`) fallen weg.
7. **`eurostat_metro`** (P4b): `{"metros": {"DE001MC": {"name": "Berlin", "members": ["DE300", …]}}}` – Mitglieder über `nuts.codes_to_2024`.
8. **`eurostat_lau`** (P4b): `{"gemeinden": [{"ags": "08111000", "name": str, "nuts3": "DE111", "population": int|None, "area_km2": float|None, "city_id": str|None}], "kreise": {"08111": "DE111"}}` – `kreise` = AGS[:5] → NUTS 3, eindeutig (Test).
9. **`geonames`** (P4b): `{"cities": [{"name", "asciiname", "lon", "lat", "population"}], "postal": [{"plz", "ort", "kreis_ags", "lon", "lat"}]}` – `cities` aus `cities15000.zip` (nur `DE`), `postal` aus `export/zip/DE.zip`.
10. **`gisco_urau`** (P4b): `{"cities": [{"urau_code", "name", "nuts3", "lon", "lat"}]}` – `nuts3` über `nuts.to_2024(NUTS3_2021)`.
11. **`zensus_grid`** (P4c): `{"stichtag": "2022-05-15", "themes": {"population": {"x": [int], "y": [int], "v": [int]}, "avg_age": {"x","y","v"}, "foreign_share": {"x","y","v"}, "vacancy": {"x","y","v"}, "owner_share": {"x","y","v"}, "rent": {"x","y","v","w"}, "religion": {"x","y","catholic","protestant","other"}}}` – `x`/`y` = Zellmitte in EPSG:3035-Metern (`x_mp_1km`, `y_mp_1km`); Anteile 0..1; `rent.v` €/m², `rent.w` Wohnungen; geheim gehaltene Werte fehlen in den Listen (keine 0).
12. **Kraftwerke** – `mastr` (P8a-A) oder `opsd` und `wri_gppd` (P8a-B), alle gleich:
    `{"stand": "JJJJ-MM-TT", "mw_basis": "netto" | "brutto", "plants": [{"id": str, "name": str, "operator": str|None, "lon": float, "lat": float, "offshore": bool, "fuels": {cat: {"mw": float, "units": int, "years": [int, int] | None}}}]}` – `cat` ∈ `nuclear, coal, gas, oil, hydro, pumped_storage, wind, solar, battery, geothermal, bio, other`; `fuels` nach `mw` absteigend; nur Anlagen in Betrieb. `wri_gppd` enthält nur `wind`, `solar`, `battery`, `geothermal` (keine Doppelzählung mit OPSD).
13. **`breitband`** (P4d): `{"stand": "2026-06", "sheet": str, "column": str, "kreise": {"08111": {"gigabit": float 0..1}}}` – Anteil der Privathaushalte mit ≥ 1000 Mbit/s.
14. **`vgrdl`** (P4d): `{"jahr": int, "table": str, "kreise": {"08111": {"income_per_capita": float}}}` – verfügbares Einkommen der privaten Haushalte je Einwohner, EUR.
15. **`ports_eu`** (P4e): `{"year": int, "ports": [{"id": "DEHAM", "name": str, "tons": float, "inward": float|None, "outward": float|None, "lon": float|None, "lat": float|None, "coord_source": "unlocode"|"ne"|None}]}` – Tonnen metrisch (Eurostat THS_T × 1000).
16. **`airports_eu`** (P4e): `{"year": int, "airports": [{"id": "EDDF", "iata": str|None, "name": str, "city": str|None, "passengers": int|None, "passengers_prev": int|None, "cargo_t": float|None, "lon": float, "lat": float}]}`.
17. **`ba_beschaeftigte`** (P4f): `{"stichtag": "JJJJ-MM-TT", "kreise": {"08111": rec}, "laender": {"DE1": rec}, "bund": rec}`, `rec = {"total": int|None, "J": int|None, "M": int|None, "R": int|None}` – SV-Beschäftigte am Arbeitsort.

### 5.8 `_world`-Interim (P3c)

Wie bisher (`grid`, `projection`, `owner`, `county`, `county_samples`, `states`, `counties`, `water`, `cover`, `pct`), dazu `"state_abbr": [ISO-Kürzel, parallel zu "states"]`. `projection` = `MapProjection.to_dict()`. `states` = NUTS-1-Codes sortiert, `counties` = NUTS-3-Codes sortiert.

### 5.9 Builder-Helfer

- **`pipeline/build/yields.py`** (P5a):
  ```python
  NACE_PARTS = ["A", "B-E", "F", "G-J", "K-N", "O-U"]           # Summe = TOTAL (exakte Identität)
  JOB_KEYS = {"agriculture": "A", "manufacturing": "C", "industry_other": "B-E−C", "construction": "F",
              "trade_transport_ict": "G-J", "finance_business": "K-N", "public_other": "O-U"}
  INDUSTRIES: dict[str, str]                                    # die 7 Schlüssel → deutsche Bezeichnung
  def fill_jobs(jobs: dict[str, int | None]) -> tuple[dict[str, int | None], list[str]]   # (ergänzt, abgeleitete Gruppen)
  def job_partition(jobs: dict[str, int | None]) -> dict[str, int | None]
  def sum_regions(codes: list[str], regions: dict[str, dict]) -> dict                     # Record wie nuts_stats, level 3
  def sum_sv(codes: list[str], sv: dict[str, dict]) -> dict | None
  def economy(rec: dict, sv: dict | None, years: dict, sv_year: int | None) -> dict       # Felder 00 §5.10.2
  def yield_defs(sv_source: bool) -> list[dict]                                           # für nation.json "yields"
  ```
- **`pipeline/build/cities.py`** (P5b): `def city_of_county(cities: list[dict]) -> dict[str, str]` (NUTS 3 → Stadt-`id`; jeder Kreis genau einmal). P6c, P7, P8b verwenden sie statt `cbsa_delineation`.
- **`pipeline/build/lenses.py`** (P6a): `LENS_DEFS: list[dict]` (Metadaten je Kreis-Linse, Feld `key` = Schlüssel im Kreisdatensatz), `def county_records(world: dict, gisco: dict, stats: dict, extra: dict[str, dict] | None = None) -> list[dict | None]`, `def round_value(v: float | None, fmt: str) -> float | None`. P6b ergänzt `LENS_DEFS`.
- **`pipeline/build/kreiswerte.py`** (P6b): `def zensus_by_county(zensus: dict, gisco: dict, proj: MapProjection) -> dict[str, dict]`, `def ags_by_county(kreise: dict[str, dict], ags_to_nuts3: dict[str, str], key_map: dict[str, str]) -> dict[str, dict]`, `def extra_values() -> tuple[dict[str, dict], list[str]]` (Werte je NUTS 3, fehlende Quellen).

### 5.10 Geänderte Felder in `web/data` (Datenverträge v3, P2c schreibt sie in `docs/DATA_CONTRACTS.md`)

1. **Allgemein:** Karten-km in EPSG:3035 (LAEA), Ursprung oben links, y nach unten. Geld in Euro. `fips` = NUTS-1-Code, `abbr` = ISO-3166-2-Kürzel, `geoid` = NUTS-3-Code (2024), `cbsa` und Stadt-`id` = Metro-Code (`DE001MC`) oder NUTS-3-Code, `state` in Standorten = Kürzel.
2. **Wirtschaftsprofil** (Stadt, Land, `nation.nation`): wie v2 plus `employment_year: int`, `sv_employed: int|null`, `sv_year: int|null`, `sv_jobs: {"J","M","R": int|null} | null`, `derived: [NACE-Gruppe] | null` (über Identitäten ergänzte Gruppen, im UI „abgeleitet“). `jobs` hat die 7 Schlüssel aus 00 §5.9. Null in A1: `median_income`, `median_rent`, `home_value`, `unemployment`, `rent_burden`, `growth`, `growth_years`, `gdp_by_industry`, `gdp_undisclosed`, `gdp_estimated`, `pop_series`.
3. **world.json:** `version: 3`; neu `projection` (= `MapProjection.to_dict()`), `profile` (= `Profile.web_dict()`); `tables.cover[].nlcd` heißt `worldcover` (Liste der Quellcodes).
4. **cities.json:** `metro` = true für Metropolregion, false für Kreisbanner; `counties` = NUTS-3-Mitglieder; genau eine Stadt mit `capital: true` (`DE001MC`); neu `place_source` ∈ `"geonames"`, `"urau"`, `"kreismitte"` (woher die Position stammt; `kreismitte` = kein Ortstreffer, im check als NOTE gezählt).
5. **nation.json:** `yields[].unit` ∈ `workers`, `eur`; `industries` = 00 §5.9 `INDUSTRIES`; `gdp_industries` = `{}`; `vintage` und `gdp_vintage` deutsch; `year` = Bevölkerungsjahr.
6. **lenses.json / counties.json:** Pflichtfeld `resolution` ∈ `hex`, `raster_1km`, `nuts3`, `nuts2` je Linse und je Kreisspalte (außer `geoid`, `name`, `state`, `cbsa`, `cell`: `resolution: null`); `note` Pflicht bei `nuts2` und `raster_1km`; Format `eur` statt `usd`.
7. **infrastructure.json:** `road_classes` = `[{"id": "autobahn", "name": "Autobahn"}, {"id": "major", "name": "Fernstraße"}]`; `ports[]`: `id, name, type ("see"), rank, tons, inward, outward, year, x, y, cell, county, cbsa, state` (Tonnen metrisch); `airports[]`: `id (ICAO), iata, name, city, hub (L/M/S/N nach profile.airport_classes), passengers, passengers_prev, cargo_t, year, x, y, cell, county, cbsa, state`.
8. **resources.json:** `types` immer alle neun Energietypen `nuclear, hydro, coal_plant, gas_plant, pumped_storage, wind, solar, battery, geothermal` (auch mit 0 Standorten); `vintage` nennt den Datenstand („MaStR, Stand JJJJ-MM-TT“ bzw. „OPSD 2020-10-01 und WRI GPPD 1.3, spätere Zubauten fehlen“).
9. **Abgeschaltet** (Abschnitte bleiben mit Vermerk „in Profil `de` abgeschaltet (A1)“): citizens, districts, military, trade, disasters, wonders.

### 5.11 Linsen und Kreisspalten (P6a/P6b/P6c)

| Linsen-`id` = Kreisspalte | Name | Gruppe | Quelle (Interim) | `resolution` | Format | Icon |
|---|---|---|---|---|---|---|
| `density` | Bevölkerungsdichte | people | `nuts_stats` | nuts3 | int | `l-people` |
| `pop_change` | Bevölkerungsveränderung | people | `nuts_stats` | nuts3 | float (‰) | `l-people` |
| `age65` | Anteil ab 65 | people | `nuts_stats` | nuts3 | pct | `l-age` |
| `age` | Durchschnittsalter | people | `zensus_grid` | raster_1km | years | `l-age` |
| `foreign` | Ausländeranteil | people | `zensus_grid` | raster_1km | pct | `l-foreign-born` |
| `religion` | Größte Konfession | people | `zensus_grid` | raster_1km | category | `l-faith-tradition` |
| `gdp_per_capita` | BIP je Einwohner | prosperity | `nuts_stats` | nuts3 | eur | `l-income` |
| `income` | Verfügbares Einkommen je Einwohner | prosperity | `vgrdl` | nuts3 | eur | `l-income` |
| `unemployment` | Arbeitslosenquote | prosperity | `nuts_stats` | nuts2 | pct | `l-poverty` |
| `poverty` | Armuts- oder Ausgrenzungsgefährdung | prosperity | `nuts_stats` | nuts2 | pct | `l-poverty` |
| `tertiary` | Tertiärer Abschluss (25–64) | knowledge | `nuts_stats` | nuts2 | pct | `l-degrees` |
| `rd` | F&E-Ausgaben (Anteil am BIP) | knowledge | `nuts_stats` | nuts2 | pct | `l-degrees` |
| `broadband` | Gigabit-Versorgung der Haushalte | knowledge | `breitband` | nuts3 | pct | `l-broadband` |
| `homeownership` | Eigentümerquote | life | `zensus_grid` | raster_1km | pct | `l-homeownership` |
| `rent` | Nettokaltmiete je m² | life | `zensus_grid` | raster_1km | float (€/m²) | `l-home` |
| `vacancy` | Leerstandsquote | life | `zensus_grid` | raster_1km | pct | `l-home` |
| `tourism` | Übernachtungen je Einwohner | life | `nuts_stats` | nuts3 | float | `l-amenities` |
| `life_expectancy` | Lebenserwartung bei Geburt | life | `nuts_stats` | nuts2 | years | `l-uninsured` |
| `forest` | Wald | land | `worldcover` (`pct.forest`) | hex | pct | `l-forest` |
| `cropland` | Acker | land | `worldcover` (`pct.crop`) | hex | pct | `l-farmland` |
| `grassland` | Grünland | land | `worldcover` (`pct.pasture`) | hex | pct | `l-farmland` |
| `developed` | Bebauung | land | `worldcover` (`pct.developed`) | hex | pct | `l-developed` |

Gruppen (`lenses.json.groups`): `people` „Menschen“, `prosperity` „Wohlstand“, `knowledge` „Wissen“, `life` „Alltag“, `land` „Land“. `counties.json`-Spalten in dieser Reihenfolge: `geoid, name, state, population, land_km2, density`, dann die Kreis-Linsen der Tabelle ohne `density` und ohne Landlinsen in Tabellenreihenfolge (`religion` als Format `text` mit der Kategorie-`id`), dann `forest, crop, pasture, developed` (Landanteile wie im Original), dann `cbsa, cell`. Fehlt eine Quelle, entfallen Linse und Spalte mit NOTE im check (Entwurf §6.9).

### 5.12 Web

- **Profil im Browser** (P10a): `prepareWorld` legt `w.profile = world.profile ?? null` ab; alle Web-Module lesen Profilwerte nur dort. `w.profile.disabled` steuert `ext/index.js`, `EAGER_DATA`, `loadData` und die Schalter in `ext/layers/index.js`.
- **Textschicht** (P9a), `web/js/i18n.js`:
  ```js
  export const LANG = "de";
  export function t(key, vars = {}) {}        // Wörterbuch-Treffer oder key; "{name}" wird ersetzt
  export function setTerms(terms) {}          // einmal nach dem Laden mit world.profile.terms
  export function term(key) {}                // "l1" | "l1s" | "l3" | "l3s" | "metro" | "metros" | "nation" | "code"
  export const nf, nfCompact, nfEur;          // Intl.NumberFormat("de-DE", …) wie P §4.2
  export function fix(v, d) {}                // de-DE mit genau d Nachkommastellen
  ```
  Wörterbücher: `web/js/i18n/de.js` (P9a, Kern), `web/js/i18n/de_ui.js` (P9b, Panels und Ertragsbericht). `i18n.js` führt beide zusammen; ein Schlüssel darf nur in einer Datei stehen.
- **`format.js`** behält seine Exportnamen (`compact, money, dollars, int, pct, yieldValue, popShort, esc`); Sollausgaben: `compact(1234567)` → „1,2 Mio.“, `money(3.4e9)` → „3,4 Mrd. €“, `int(1234567)` → „1.234.567“, `pct(0.123)` → „12,3 %“, `yieldValue({unit:"eur"}, 3.4e9)` → „3,4 Mrd. €“.

---

## 6. Abnahmekriterien je Paket (Befehl → erwartete Ausgabe)

Für **jedes** Paket gilt zusätzlich: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)` (für P0: `OK`).

| ID | Befehl | erwartet |
|---|---|---|
| P0 | `git grep -n "karpathy.ai" -- . ':!docs'` | genau eine Zeile, in `README.md`, im Abschnitt „Herkunft“ |
| M1–M3 | `test -s docs/research/machbarkeit-<name>.md && grep -c "^## Ergebnis" docs/research/machbarkeit-<name>.md` | `1` |
| P1 | `uv run python -m pipeline list \| awk '/^  /{print $1}' \| paste -sd' ' -` | `etopo natural_earth natural_earth_roads world cities counties infrastructure lenses resources states catalog` |
| P2a | `uv run python -c "from pipeline.core.geo import LAEA;print([round(v,2) for v in LAEA()(5.0,50.0)])"` | `[3962799.45, 2999718.85]` (Sollwert aus EPSG GN 7-2; gilt der Quellwert, falls abweichend) |
| P2b | `uv run python -c "from pipeline.core.denum import parse_de_number as p;print(p('1.234,56'),p('–'),p('KLAMMERN'))"` | `1234.56 None None` |
| P2c | `uv run python -m unittest tests.test_check tests.test_builder_checks 2>&1 \| tail -1` | `OK` |
| P3a | `uv run python -m pipeline fetch gisco_nuts gisco_countries etopo natural_earth && uv run python -m pipeline process gisco_nuts && uv run python -c "from pipeline.core.store import load_interim as l;d=l('gisco_nuts');print(len(d['states']),len(d['counties']))"` | `16 400` |
| P3b | `uv run python -c "from pipeline.core.store import load_interim as l;d=l('worldcover');print(d['scheme'],len(d['rows'])>0)"` | `worldcover True` (Variante B: `clc True`) |
| P3c | `uv run python -m unittest tests.test_world 2>&1 \| tail -1` | `OK` |
| P3d | `uv run python -m pipeline build world --force && uv run python -m pipeline check 2>&1 \| grep "Kalibrierpunkt"` | sechs Zeilen `  PASS  world: Kalibrierpunkt …`, keine mit `FAIL` (check druckt jede Zeile als `  <LEVEL>  <Text>`) |
| P4a | `uv run python -c "from pipeline.core.store import load_interim as l;r=l('nuts_stats')['regions'];print(sum(1 for k,v in r.items() if v['level']==3), r['DE111']['population']>0, r['DEG0Q']['gdp']>0)"` | `400 True True` |
| P4b | `uv run python -c "from pipeline.core.store import load_interim as l;m=l('eurostat_metro')['metros'];k=l('eurostat_lau')['kreise'];print(len(m),len(set(k.values())))"` | `69 400` |
| P4c | `uv run python -c "from pipeline.core.store import load_interim as l;t=l('zensus_grid')['themes'];print(sorted(t), sum(t['population']['v'])>8e7)"` | die sieben Themen aus 00 §5.7.11, `True` |
| P4d | `uv run python -c "from pipeline.core.store import load_interim as l;print(len(l('breitband')['kreise']),len(l('vgrdl')['kreise']))"` | `400 400` |
| P4e | `uv run python -c "from pipeline.core.store import load_interim as l;p=l('ports_eu')['ports'];a=l('airports_eu')['airports'];print(any(x['id']=='DEHAM' for x in p), any(x['id']=='EDDF' and x['passengers']>1e7 for x in a))"` | `True True` |
| P4f | `uv run python -c "from pipeline.core.store import load_interim as l;d=l('ba_beschaeftigte');print(len(d['kreise']),len(d['laender']),d['bund']['total']>3e7)"` | `400 16 True` |
| P8a | `uv run python -c "from pipeline.core.store import load_interim as l;import sys;n=sys.argv[1];d=l(n);print(d['stand'],len(d['plants'])>0)" mastr` (B: `opsd`, dann `wri_gppd`) | Datum, `True` |
| P9a | `node --test web/tests/` | `# fail 0` |
| P5a | `uv run python -m unittest tests.test_yields 2>&1 \| tail -1` | `OK` |
| P5b | `uv run python -m pipeline build cities --force && uv run python -m pipeline check 2>&1 \| grep -E "^  FAIL  (cities\|nation)" \| wc -l` und `… check 2>&1 \| grep "je genau einer Stadt"` | `0`; eine Zeile `  PASS  cities: 400 Kreise, je genau einer Stadt zugeordnet` |
| P10a | `node --test web/tests/ 2>&1 \| grep '# fail'; for f in deutschland nahzoom acker; do test -s docs/abnahme/a1/P10a-$f.png && echo $f; done` | `# fail 0`, dann `deutschland`, `nahzoom`, `acker` (Bilder im Bericht beschrieben: Nahzoom mit Hex-Gelände, keine Tafelberge/Kreisbewässerung) |
| P5c | `uv run python -m pipeline build states --force && uv run python -m pipeline check 2>&1 \| grep -E "^  FAIL  states" \| wc -l` | `0` |
| P6a | `uv run python -m pipeline build lenses --force && uv run python -m pipeline check 2>&1 \| grep "density conservation"` | eine Zeile, die mit `  PASS  density conservation` beginnt |
| P7 | `uv run python -m pipeline build infrastructure --force && ls -l web/data/infrastructure.json \| awk '{print ($5<300000)}'` | `1` |
| P8b | `uv run python -m pipeline build resources --force && uv run python -c "import json;d=json.load(open('web/data/resources.json'));print(len(d['types']), 'Stand' in d['vintage'] or '20' in d['vintage'])"` | `9 True` |
| P9b | `for f in panel legende; do test -s docs/abnahme/a1/P9b-$f.png && echo $f; done` | `panel`, `legende` (beschrieben: deutsches Stadtpanel mit „—“ für Nullfelder; Legende mit Auflösungsangabe) |
| P10b | `uv run python -c "import json;w=json.load(open('web/data/world.json'))['profile']['web'];print(sorted(w))"` und `test -s docs/abnahme/a1/P10b-deutschland.png && echo ok` | `['banner', 'city', 'focus_city_min_rpx', 'focus_state_max_rpx', 'max_rpx', 'port_tiers_t', 'portrait_zoom']`, `ok` (beschrieben: Banner über ganz Deutschland, gezählte Zahl) |
| P6b | `uv run python -m pipeline build lenses --force && uv run python -c "import json;d=json.load(open('web/data/lenses.json'));print(sorted(l['id'] for l in d['lenses'] if l['resolution']=='raster_1km'))"` | `['age', 'foreign', 'homeownership', 'religion', 'rent', 'vacancy']` |
| P6c | `uv run python -m pipeline build counties --force && uv run python -c "import json;d=json.load(open('web/data/counties.json'));print(len(d['rows']), all(r[d['columns'].index('cbsa')] for r in d['rows']))"` | `400 True` |
| P11 | `uv run python -m pipeline all > docs/abnahme/a1/pipeline-all.log 2>&1; echo "exit=$?"` und `uv run python -m pipeline check 2>&1 \| tail -1` | `exit=0`; `check: <n> pass, <m> warn, 0 fail` |

---

## 7. Zuordnung der Anforderungen aus Entwurf §6 (und §7, §8.1)

| Entwurf | Anforderung | Paket |
|---|---|---|
| §3 | Name euciv, MIT/Urheber, Platzhalter `example.invalid` | P0, P11 (README) |
| §6.1 | Profilmodul, `--profile`, alle Konstanten aus dem Profil (inkl. Städtemodus `county_banners`, aktive Linsen `lenses`), `world.json.profile` | P1, P2a, P3c, P3d, P5b, P6a, P7, P8b, P10a, P10b |
| §6.1 | Abschaltliste in Pipeline-Discovery | P1 |
| §6.2 | LAEA ellipsoidisch, Test GN 7-2, `MapProjection(kind, params)`, `projection` in world.json | P2a, P3c |
| §6.3 | NUTS 1/3, ISO-Kürzel-Tabelle mit Test, NUTS 2024, Übersetzungstabelle nur auf Kennungen | P2b, P3a, P4b |
| §6.4 | Quellen der Tabelle | P3a (gisco_nuts, gisco_countries, etopo, natural_earth), P3b (worldcover), P4a (nuts_stats), P4b (eurostat_metro, eurostat_lau, geonames, gisco_urau), P4c (zensus_grid), P4d (breitband, vgrdl), P4e (ports_eu, airports_eu), P4f (ba_beschaeftigte), P8a (mastr bzw. opsd, wri_gppd), P7 (natural_earth_roads) |
| §6.5 | Erträge, NACE-Identitäten, `jobs`-Partition, BA/Rückfall, `sv_employed`, Euro, Jahre, Nullfelder | P5a, P5b, P5c, P9b (Web-Nenner) |
| §6.6 | Metro- und Kreisbanner, Position, Hauptstadt, jeder Kreis eine Stadt | P5b |
| §6.7 | WorldCover, Klassenabbildung, `worldcover`-Feld, ETOPO STRIDE 1 | M1, P3b, P3c, P3a |
| §6.8 | Kraftwerke MaStR/Rückfall, Schwellen, Offshore-Reichweite, Kernkraft 0, Minen entfallen | M2, P8a, P8b, P1 (Minen aus) |
| §6.9 | Linsen mit `resolution`, NUTS-2-Vererbung mit `note`, Zensus-Aggregation, AGS→NUTS, US-Linsen entfallen | P1 (US-Linsen aus), P6a, P6b, P6c |
| §6.10 | Straßen/Bahn, Autobahnregel, Routennamen, Seehäfen, Flughäfen, Einheiten, Größenklassen | P4e, P7 |
| §6.11 | Änderungen je Builder/Modul | P1, P2a, P2b, P3c, P5a–P5c, P6a–P6c, P7, P8b; `catalog.py` unverändert; `package.py`/`pyproject.toml` P0 |
| §6.12 | Web: Abschaltliste, Kamera, Fokus, Portrait, Stadt-/Bannerschwellen, Spill nach `footprint`, Kunst-Schalter, `SHIPPED_PROJ`, Textschicht, `format.js`, `index.html`, Suche ß, Share, Kennung „NUTS“, Minimap | P10a, P10b, P9a, P9b |
| §6.13 | Datenverträge v3 | P2c (gesamt) |
| §6.14 | check-Anpassungen und neue Prüfungen | P2c (allgemein), P3d (Kalibrierpunkte), P5b (ein Kreis – eine Stadt), P8b (Kraftwerks-`vintage`), P6a (Linsen-NOTE bei Ausfall) |
| §6.14 | Tests: Skips, angepasste Tests, neue Tests (LAEA, Dezimalkomma, NUTS, TIFF, Ertrag, Profil R 8/25, 8-km-Hexfall) | P1, P2a, P2b, P2c, P3b, P5a, P7 |
| §7 | M1–M3 mit Notiz | M1, M2, M3 |
| §8.1 | Abnahme in einer Session, drei Screenshots | P11 |

---

## 8. Festlegungen dieses Plans (wo der Entwurf offen oder ungenau war)

1. **Abschaltliste:** zwei Felder statt einem – `disabled` (Web und Builder, Entwurf §6.12) und `disabled_sources` (26 US-Quellmodule). Discovery überspringt vor dem Import, damit kaputte Importe abgeschalteter Module nichts stören.
2. **Test-Skips:** Modulweise per `unittest.SkipTest` beim Import (`tests/disabled.py`), daher `skipped=7`.
3. **Datenverträge:** P2c schreibt v3 vollständig nach §5; spätere Pakete ändern `DATA_CONTRACTS.md` nicht (Parallelität).
4. **Profilfelder** `county_banners` (Städtemodus) und `lenses` (aktive Linsen) ergänzen die Profiltabelle aus Entwurf §6.1, die dort nur als Zeilen ohne Feldnamen stehen.
5. **Profilwerte** ohne Kalibrierauftrag (`plant_min_mw`, `airport_classes`, `port_tiers_t`) sind Startwerte dieses Plans und in A1 fest.
6. **Interim-Formate, Linsen-Schlüssel, Kreisspalten, `sv_jobs`, `derived`** sind hier festgelegt (Entwurf §11 überließ Teile davon dem Builder).
7. **Prüfung „Kreis in NUTS-2024-Liste“** vergleicht mit dem Interim `gisco_nuts` (`nuts_version` 2024), nicht mit einer Liste im Code.
8. **Kreisdaten mit AGS** (Breitband, VGR, BA) bleiben im Interim mit AGS-Schlüssel; die Abbildung auf NUTS 3 macht der Builder über `eurostat_lau.kreise`.
9. **Zensus-Aggregation** liegt im Builder (P6b), weil sie Kreisgrenzen braucht; das Interim hält Zellmittelpunkte.
10. **Texte in `ext/layers/{improvements,tips,model}.js`** schreibt P7 direkt deutsch (Entwurf §8 sah P9 nach P7 vor); P9 berührt diese Dateien nicht.
11. **`web/data` zwischendurch:** P3d löscht die US-Dateien `states, lenses, counties, resources, infrastructure` und legt Stub-`cities.json`/`nation.json` an; P1 löscht die Dateien der abgeschalteten Module. Bis P11 ist `pipeline check` daher nicht durchgehend frei von FAIL; jedes Paket prüft nur seine Abschnitte.
12. **Screenshots** per Chrome-Headless (Chrome liegt unter `/Applications`), Ablage `docs/abnahme/a1/<ID>-<motiv>.png`.

---

## Nachtrag des Orchestrators (2026-11-26, nach den Machbarkeitsversuchen)

Diese Punkte gehen den Abschnitten oben vor. Bindend bleibt der Entwurf; der maßgebliche Datenvertrag ist `docs/DATA_CONTRACTS.md` (v3).

1. **M1 gelungen:** Landbedeckung aus `worldcover`, Überblicksstufe 5. Das Interim führt `x0`/`y0` als Pixelmitte.
2. **M3 gescheitert:** Die Quelle `ba_beschaeftigte` (§5.7.17) und das Paket P4f entfallen. Science und Culture sind für Städte und Kreise in A1 null; Länder und Bund kommen aus Eurostat. `sv_employed`, `sv_year`, `sv_jobs` bleiben als Felder bestehen und sind in A1 immer null.
3. **M2 teilweise gelungen:** Kraftwerke kommen aus zwei Quellen (§5.7.12 und §5.10.8 sind insoweit überholt): `mastr` für Wind, Solar, Wasser, Biomasse, Speicher; `opsd` (Datenstand 2020) nur für Kohle, Gas, Öl. Kein `wri_gppd`, keine Kernkraft-Kategorie.
4. **Rundung bei Eurostat-Erwerbstätigen:** Werte sind auf 10 Personen gerundet. Die „exakte Identität“ aus §5.9 gilt mit Toleranz (≤ 10 Personen je Summand), ohne Umverteilung der Differenz; Hinweis im Almanach.
5. **Flächen:** `nuts_stats.area_km2` ist Landfläche, `eurostat_lau.area_km2` Gesamtfläche. Dichten rechnen mit der Landfläche.
6. **Basisbranch** ist `a1-integration`, nicht `main` (§1 Punkt 1).
7. **Profil (P10d, Korrekturrunde 1):** Maßgeblich sind `pipeline/core/profile.py` und der Abschnitt „Profile“ in `docs/DATA_CONTRACTS.md`; §5.1 ist insoweit überholt. Konkret veraltet: Z. 221 `margin_factor` 8.0 (heute 20.0, 160 km Rand; dazu neu `grid_anchor_km`), Z. 228 `coast_depth_m` −50 (heute −20), Z. 230 `urban_min_pct` 30 (heute 20), Z. 233–234 `plant_min_mw`/`cluster_min_base_mw` (heute mit `oil` 500, `biomass` 500, `wind_offshore` 1000, Wind 800, Solar 900; neu `cluster_state_min_mw`), Z. 235 `offshore_reach_km` und Z. 251 `offshore_rings` (entfernt), Z. 244 `port_tiers_t` [50 Mio., 10 Mio.] (heute [30 Mio., 5 Mio.]), Z. 263 Sollwerte (`margin_km` 64, `cluster_min_mw` 51/51/41/10, `offshore_rings`), Z. 265 und Z. 540 „in A1 fest“ für `plant_min_mw` und `port_tiers_t` (P10d hat sie gemessen und geändert). Neu seit P10c/P10d außerdem: `gisco_scale`, `country_bbox_lonlat`, `state_capitals`.
