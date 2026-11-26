# P10c – Raster-Umbau: feinere Kreisgrenzen, Kartenrand, Neubau aller Daten

> Nachträglich vom Orchestrator ergänztes Paket (nicht Teil des ursprünglichen Plans). Es läuft NACH allen Buildern (P3d–P8b, P6c) und VOR P10d und P11, weil es das Hex-Gitter und damit alle Zellindizes ändert.

**Goal:** Die Karte auf genauere Kreisgrenzen und einen passenden Kartenrand stellen und danach alle Daten konsistent neu bauen.

**Spec:** `docs/superpowers/specs/2026-11-26-deutschland-karte-design.md`; maßgeblicher Vertrag `docs/DATA_CONTRACTS.md` (v3); Nachtrag in `00-uebersicht.md`.

**Model/Effort:** opus / high. **Port:** 8783.

## Warum

1. **Kreisgrenzen zu grob.** `gisco_nuts` lädt die Fassung 1:10 Mio. (Median 16 Stützpunkte je Kreis). Folge (P6b, belegt): Die Rasterbevölkerung weicht bei 29 von 400 Kreisen um mehr als ±10 % von Eurostat ab (Osnabrück Stadt −31 %, Landkreis +16 %); Stadt und Umland tauschen Zellen. Dieselben Polygone bestimmen `owner`/`county` der Hexe. GISCO bietet 1:3 Mio. (`NUTS_RG_03M_2024_4326_LEVL_3.geojson`, 6,6 MB, per Abruf belegt) und 1:1 Mio.
2. **Kartenrand.** Mit 64 km Datenrand (`margin_factor` 8) endet die Karte als weicher, aber sichtbarer senkrechter Übergang (P10a). Der Randnebel leitet sich seit P10a aus `world.margin` ab.
3. **Folgefehler der groben Zuordnung:** 37 Kreise ohne eigenes Hex, 9 Landkreise mit `cell` im Nachbarkreis, 16 Banner auf fremdem Hex.

## Global Constraints

- Nur Python-Standardbibliothek; kein npm/Build-Schritt.
- Fehlend bleibt null, nie 0. Keine geratenen Werte.
- Profil statt Fork: gebietsabhängige Werte nur in `pipeline/core/profile.py`; das Web liest nur `world.json.profile`.
- Kalibrier- und Stadtpunkte des Profils müssen nach dem Neubau weiter PASS sein; die Gruppenregel für Wald bleibt.
- Keine Änderung an Builder-Logik außer dort, wo dieses Paket sie ausdrücklich nennt. Schwellen für Kraftwerke/Häfen, Namensbereinigung und Check-Verschärfungen gehören P10d.

## Dateien

- Modify: `pipeline/sources/gisco_nuts.py` (Maßstab als benannte Konstante bzw. Profilwert), ggf. `pipeline/sources/gisco_countries.py` (gleicher Maßstab, damit Land- und Auslandsflächen zusammenpassen)
- Modify: `pipeline/core/profile.py` (`margin_factor`; ggf. Maßstab), `tests/test_profile.py`
- Modify: Tests der beiden Quellen (`tests/test_world_sources.py`, Fixtures nur falls nötig)
- Regenerate: alle Dateien in `web/data/` (einschließlich `sources.json` – dieses Paket committet sie)
- Modify: `docs/DATA_CONTRACTS.md` nur, wo Zahlen/Beispiele vom Gitter abhängen
- Create: `docs/research/raster-umbau.md` (Messergebnisse), Screenshots `docs/abnahme/a1/P10c-*.png`

## Task 1: Messen, ohne festzulegen

- [ ] Varianten der Kreisgrenzen {1:10 Mio. (heute), 1:3 Mio., 1:1 Mio.} in einem privaten Datenverzeichnis bauen (den geteilten Cache `data/` erst nach der Entscheidung überschreiben). Je Variante messen und als Tabelle nach `docs/research/raster-umbau.md`:
  - Dateigröße, Stützpunkte je Kreis (Median), Laufzeit von `process gisco_nuts`, `build world`, `build lenses`
  - Rasterbevölkerung gegen Eurostat: Zahl der Kreise über ±10 % und über ±5 %, Median, die fünf größten Abweichungen (`raster_check` aus lenses)
  - Kreise ohne eigenes Hex (Zahl, Einwohner), Landkreise mit `cell` im Nachbarkreis, Banner auf fremdem Hex, geteilte Zellen
  - Hexe je Land gegen Landesfläche (Faktor), Zahl der Landhexe
- [ ] Varianten des Kartenrands {8, 12, 16} × Hexradius bei der gewählten Grenzfassung: Zellenzahl gesamt, Größe von `world.json`, deckt `profile.bbox_lonlat` und das WorldCover-/ETOPO-Fenster den Rand noch (Tests in `tests/test_world_sources.py`, `tests/test_worldcover.py` müssen das zeigen)? Je Variante ein Screenshot der Startansicht (1440×900) und maximal herausgezoomt.

## Task 2: Entscheiden und begründen

- [ ] Grenzfassung: die gröbste, bei der höchstens wenige Kreise (Zielgröße: unter 10) über ±10 % liegen; bei Gleichstand die kleinere Datei. Begründung mit der Tabelle.
- [ ] Kartenrand: der kleinste Wert, bei dem die Startansicht bei 1440×900 keinen sichtbaren senkrechten Übergang innerhalb des Fensters mehr zeigt und die Nachbarländer als Gelände auslaufen. Wenn kein Wert das erreicht, den besten wählen und im Bericht ehrlich sagen, was bleibt.
- [ ] Beide Entscheidungen als Werte im Profil bzw. als benannte Konstanten; Tests zuerst (Profilwerte, Fensterabdeckung).

## Task 3: Alles neu bauen

- [ ] `uv run python -m pipeline all --profile de` (vollständig: fetch aus dem Cache, process, build, check). Laufzeit und Ausgabe protokollieren.
- [ ] `pipeline check`: kein FAIL. Alle Kalibrier- und Stadtpunkte PASS. Jede WARN einzeln beurteilen (die WARN `natural_earth_roads: no files cited` muss mit dem neu gebauten `sources.json` verschwinden; wenn nicht: Ursache nennen).
- [ ] Gegenproben nach dem Neubau, jeweils mit Zahl im Bericht: Σ Einwohner aller Banner = Bundeszahl; 400 Kreise je genau einer Stadt; 260 Bannernamen verschieden; Dichte-Erhaltung; resources: Offshore auf Wasser, alle anderen auf Land, `shown ≤ mapped ≤ in_operation`; Korridore Autobahn 21/21; `quality` 400/400.
- [ ] Vorher/Nachher-Vergleich der Kennzahlen aus Task 1 und der Linsenwerte: Für fünf Kreise mit zuvor großer Abweichung (Osnabrück Stadt/Land, Trier, Frankenthal, Augsburg Land) die Raster-Linsenwerte vor und nach.

## Task 4: Sichtprüfung und Abnahme

- [ ] Server auf Port 8783; Screenshots nach `docs/abnahme/a1/` und in den Scratchpad: Startansicht (1440×900 und 390×844), maximal herausgezoomt, Rhein-Ruhr, Küste mit Offshore-Symbolen, eine Kreis-Linse, eine Raster-Linse. Ansehen und ehrlich beschreiben, insbesondere den Kartenrand und ob Banner/Symbole nach dem Neubau an plausibler Stelle stehen.
- [ ] `uv run python -m unittest discover -s tests` und `node --test web/tests/` grün.
- [ ] Commit(s) auf `a1/P10c`, einschließlich aller `web/data/*.json`.

## Review Focus

1. Ein Test oder Check, der von festen Zellindizes des alten Gitters abhing, darf nicht „passend gemacht“ werden, ohne dass klar ist, was er aussagt.
2. Laufzeit und Speicher bei 1:1 Mio. (Punkt-in-Polygon über 210.000 Rasterzellen und alle Hex-Stichproben).
3. Land-/Auslandsflächen aus verschiedenen Maßstäben erzeugen Schlitze oder Überlappungen an der Grenze (Sliver).
4. Größerer Rand vergrößert `world.json` und alle Per-Zellen-Felder; Ladezeit im Browser.
5. Kalibrierpunkte bestehen nur noch knapp oder aus anderem Grund als zuvor.
