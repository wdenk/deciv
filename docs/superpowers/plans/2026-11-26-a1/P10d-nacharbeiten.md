# P10d – Nacharbeiten vor der Abnahme

> Nachträglich vom Orchestrator ergänztes Paket. Es sammelt die in den Reviews zurückgestellten Punkte, die vor der Abnahme (P11) erledigt sein sollen. Läuft allein (kein paralleles Paket), nach P10c.

**Goal:** Zurückgestellte Befunde aus den Paket-Reviews abarbeiten, sodass P11 einen Stand ohne bekannte, billig behebbare Mängel abnimmt.

**Spec:** `docs/superpowers/specs/2026-11-26-deutschland-karte-design.md`; Vertrag `docs/DATA_CONTRACTS.md` (v3); Nachtrag in `00-uebersicht.md`.

**Model/Effort:** opus / high. **Port:** 8784.

## Global Constraints

- Nur Python-Standardbibliothek; kein npm/Build-Schritt.
- Fehlend bleibt null, nie 0. Keine geratenen Werte.
- Profil statt Fork: gebietsabhängige Werte nur in `pipeline/core/profile.py`; das Web liest nur `world.json.profile` und `requireProfile` (web/js/world.js) prüft jeden gelesenen Schlüssel.
- Texte im Web über `t()`; Schlüssel nur in einer Wörterbuchdatei.
- Jede Aufgabe: Test zuerst, wo Verhalten geändert wird. Am Ende alles neu bauen (`pipeline all --offline`), `check` ohne FAIL, alle Tests grün.
- Der Rohdaten-Cache des Hauptcheckouts ist auf dem Stand von P10c (1:3 Mio., ETOPO bis 19° Ost); ein Neubau dort erzeugt byte-gleiche `web/data` wie committet (vom Orchestrator belegt).
- Dieses Paket committet `web/data/*.json` einschließlich `sources.json`.

## Aufgaben

Die Aufgaben sind unabhängig genug, um einzeln committet zu werden. Reihenfolge wie nummeriert; Aufgabe 2 zuerst messen, weil sie das Gitter berührt.

### 1. Falsche Texte nach dem Raster-Umbau
- `pipeline/build/lenses.py:102` schreibt fest „Maßstab 1:10 Mio.“ in die Notiz der Raster-Linsen (6× in `lenses.json`, im UI sichtbar); „grobe Kreisgrenzen“ in `lenses.py:113` und `pipeline/build/counties.py:309,320`.
- Der Maßstab kommt aus der Quelle (`gisco_nuts`, dort gibt es bzw. braucht es ein `scale_label()` o. Ä.); die Formulierung hängt an den berechneten Zahlen (`raster_check`): Bei 0 Kreisen über ±10 % steht dort kein Mangel, sondern die Zahl.
- Test: Notiztext enthält den Maßstab der Quelle und keine fest eingetippte Zahl.

### 2. Rasterlage vom Kartenrand entkoppeln
- Befund (P10c): Der Hex-Ursprung hängt am Kartenrand; jeder andere `margin_factor` verschiebt das Raster über Deutschland, Kennzahlen schwanken (Kreise ohne eigenes Hex 32–40), Kalibrierpunkte können kippen (Zugspitze in 3 von 6 Lagen auf Auslands-Hex).
- Verlangt: Der Ursprung rastet auf ein festes Anker-Gitter des Profils ein (Anker relativ zur Länderbox bzw. ein fester Punkt in Kartenkoordinaten im Profil); der Rand fügt nur ganze Zeilen/Spalten hinzu. Der Anker wird so gewählt, dass die HEUTIGE Rasterlage erhalten bleibt.
- Beleg: Nach der Änderung ist `web/data/world.json` (bis auf ggf. neue Profilfelder) und alle anderen `web/data`-Dateien byte-gleich zum Stand davor. Zusätzlich, in einem privaten Datenverzeichnis: Bau mit `margin_factor` 16 und 24 – die Zuordnung der deutschen Landhexe (owner, county, cover, relief je Hexmittelpunkt in Kartenkoordinaten) ist identisch zur Lage bei 20.
- Test in `tests/test_world.py`: zwei Ränder, gleiche Lage.

### 3. Profilwerte und Schwellen
- `resources`: Bündelschwelle für Wind und Solar. Messen {500 (heute), 750, 1000} MW Basis: Symbole je Typ, gezeigte MW, Anteil der Landhexe mit Symbol je Land; je Variante Screenshot Deutschland und Schleswig-Holstein. Wählen (Ziel: Übersicht ruhig, Norddeutschland nicht flächig bedeckt; Vorschlag aus dem Review: 1000 → Wind ~198, Solar ~57 Symbole) und begründen.
- Profilschlüssel für Öl und Biomasse statt `FALLBACK_KEY` in `resources.py`.
- `offshore_rings` aus dem Profil entfernen (seit P8b ungenutzt), samt Tests/Vertrag.
- Häfen: `port_tiers_t` neu (heute [50 Mio., 10 Mio.] → 1/3/28 kartierte Häfen; Vorschlag [30e6, 5e6]) – messen, wählen. `web.port_tiers_t` in `PROFILE_KEYS` (web/js/world.js) aufnehmen; die Sonderprüfung in `web/js/ext/layers/model.js` entfällt dann.
- `PLATE_AREA` (web/js/render/banners.js, 170×50 / 200×62 als Tuning-Faktor der Budgetformel) ins Profil oder ersatzlos in `per_area` aufgehen lassen (dann `per_area` so anpassen, dass die Bannerzahlen gleich bleiben – belegen).
- `COUNTRY_BBOX` aus `pipeline/sources/worldcover.py` ins Profil (Landesrechteck), damit ein zweites Profil ohne Codeänderung auskommt.

### 4. Prüfregeln scharf stellen
- `lenses`: fehlendes `year` ist heute NOTE → FAIL. `counties`: fehlendes `quality` ist heute NOTE → FAIL. Dafür die Fixtures in `tests/test_check.py` (`dataset()`) auf den Vertrag v3 bringen.
- `check`: WARN „lens vacancy: 10,1 % … null“ – Nullen, die aus der Abdeckungsschwelle stammen (`coverage.counties_null`), sind gewollt. Regel: WARN nur für Null-Anteile, die NICHT durch `counties_null`/`skipped` erklärt sind; sonst NOTE mit Zahl. Test für beide Fälle.
- `infrastructure`: 7 Verbindungen enden auf einem Wasser-Hex (A 1, A 19, 5 Klasse-1). Messen, wo sie liegen (Fehmarnsund? Rügendamm? Küste?). Regel festlegen und in `rules.roads` benennen: Brücken/Dämme zu Inseln bleiben, sonst entfällt die Verbindung; Check, der Verbindungen mit Wasser-Ende zählt (NOTE).
- `infrastructure`: Rest-Loch-Fall „ein einzelner Abtastpunkt knapp im Ausland trennt zwei deutsche Hexe“ (Rhein bei Kehl, Oder/Neiße): an den echten Daten messen, ob es vorkommt (Liste). Wenn ja: Lauf nur trennen, wenn mindestens zwei aufeinanderfolgende Abtastpunkte im Ausland liegen, mit Test; die Korridorprüfung muss weiter 21/21 melden und die ausländischen Stummel dürfen nicht zunehmen (vorher/nachher zählen).

### 5. Namen und Stadtdaten
- Bannername „Oldenburg (Oldenburg)“: Klammerzusatz, der den Ortsnamen wiederholt oder nur der Unterscheidung dient, entfällt im `name` (bleibt in `full`), solange die Eindeutigkeit der 260 Namen erhalten bleibt. Alle 260 Namen danach auflisten und prüfen (Zahl nennen).
- Schreibung desselben Ortes aus zwei Quellen („Weiden i.d.OPf.“ aus LAU, „Weiden i. d. Opf“ aus GISCO): eine Regel, eine Schreibung, in Banner und Kreistabelle gleich.
- Neues Feld `state_capital` (bool) je Stadt in `cities.json`: Die 16 Landeshauptstädte stehen als Liste im Profil `de` (NUTS-3-Code der Stadt bzw. Ortsname – eindeutig gegen die Daten geprüft, Test: genau 16 Treffer, je Land einer). Metropolregionen tragen `state_capital`, wenn ihr namensgebender Ort Landeshauptstadt ist. KEINE neue Stadtkunst; nur Daten, Vertrag, und im Stadtpanel/Tooltip der Zusatz „Landeshauptstadt“ über `t()`.

### 6. Web-Kleinigkeiten
- `web/js/ui/tooltip.js:20` liest Quelle/Stand per Regex aus `description`; stattdessen das Feld `vintage` des Typs.
- Icons: `r-biomass` fehlt in `web/js/icons.js` (heute Farbscheibe); `wind_offshore` nutzt `r-wind`. Je ein Icon im Stil der vorhandenen Ressourcen-Icons (Biomasse; Windrad mit Wellenlinie).
- Banner-Platzierung: Ein kollidierendes Banner wird heute übersprungen (Bonn bei 1440 px, Düsseldorf auf dem Telefon). Vor dem Überspringen die im Code schon vorhandenen Ausweichlagen (`SPOTS`, `SLIDE`: unter der Stadt, seitlich versetzt) vollständig durchprobieren; Rangfolge und Budget bleiben. Messen: gezeigte Banner in 5 Fenstergrößen vorher/nachher, größte nicht gezeigte Stadt je Größe. Nur übernehmen, wenn keine Überdeckungen entstehen.
- Kartenrand (optional, nur wenn das Bild besser wird): In `drawEdgeFog` (web/js/render/map.js) statt des rechteckigen Bandes eine weiche, zur Karte passende Vignette mit neutraler Nebelfarbe; vorher/nachher-Screenshots bei 1440×900 und maximal herausgezoomt. Ist es nicht klar besser: zurücknehmen und im Bericht begründen.
- `tests/test_growth_helper.py:1`: Docstring berichtigen (growth.py wird von nichts Aktivem importiert; bleibt für Zeitreihen in einem späteren Abschnitt).

### 7. Vertrag nachziehen
- `docs/DATA_CONTRACTS.md`: `ports_unmapped`, `rank` mit Lücken (über alle 52 Häfen), Flughafenname mit Präfix; neue/entfernte Profilschlüssel aus Aufgabe 3; `state_capital`; verbliebene „vorläufig bis Paket X“-Hinweise für inzwischen gemergte Pakete streichen (alle Vorkommen auflisten, Zahl nennen); Zahlen/Beispiele, die vom Gitter abhängen.

### 8. Neubau und Belege
- `uv run python -m pipeline all --offline`; `check` (Zahl pass/warn/fail, jede WARN einzeln beurteilt); Python- und Node-Tests.
- Gegenproben wie in P10c (Σ Einwohner, 400 Kreise, 260 Namen, Offshore auf Wasser, Korridore 21/21, quality 400/400).
- Sichtprüfung auf Port 8784 mit Screenshots nach `docs/abnahme/a1/P10d-*.png` und in den Scratchpad: Startansicht 1440×900 und 390×844, Schleswig-Holstein mit Ressourcen, Rhein-Ruhr, eine Raster-Linse mit aufgeklapptem Vorbehalt, Stadtpanel einer Landeshauptstadt, Hafen-Ebene.

## Review Focus

1. Aufgabe 2 ändert nichts an den Daten des gewählten Rands – jede Abweichung ist ein Fehler, kein „Rauschen“.
2. Schwellenänderungen (Aufgabe 3) dürfen `in_operation`/`mapped` nicht berühren, nur `shown`.
3. Schärfere Checks (Aufgabe 4) dürfen nicht durch Anpassen der Erwartung „grün gemacht“ werden; die Fixture muss dem Vertrag entsprechen.
4. Namensänderungen (Aufgabe 5) erhalten Eindeutigkeit und die Zuordnung der 400 Kreise.
5. Web-Änderungen (Aufgabe 6) ohne zweite Wertliste im JS; kein stiller Rückfall.
