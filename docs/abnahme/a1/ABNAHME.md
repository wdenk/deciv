# Abnahme des ersten Abschnitts (A1): Deutschland als Strategiekarte

Stand 2026-11-26. Geprüft wurde der Integrationsstand `982954a` (alle Arbeitspakete gemergt) auf dem Branch
`a1/P11`. Maßstab ist der freigegebene Entwurf `docs/superpowers/specs/2026-11-26-deutschland-karte-design.md`.
Jede Aussage unten nennt den Befehl und die Ausgabe aus diesem einen Prüflauf oder steht ausdrücklich unter „Nicht
belegt“. Die Belegdateien liegen in diesem Ordner. Seither kamen zwei Pakete hinzu: P12 (Branch `a1/P12`, die vier
Auflagen) und die Korrekturwelle FIX nach dem Schlussreview (Branch `a1/FIX`, acht Punkte). Wo unten ein Befund aus dem
Prüflauf steht, der inzwischen behoben ist, trägt er den Stand „behoben“ mit Verweis auf den Abschnitt „Erledigt im
Paket P12“ bzw. „Nach dem Schlussreview“; die Belege des Prüflaufs selbst bleiben unverändert.

## Urteil

**Die vier Abnahmekriterien des Entwurfs (§8.1) sind in einem Lauf nacheinander belegt und erfüllt. A1 ist damit
abgenommen – mit Auflagen:** Vor einem Merge nach `main` sollten die vier Punkte im Abschnitt „Vor einem Merge zu
beheben“ erledigt werden. Keiner davon betrifft die Daten oder die Kernfunktion der Karte; zwei sind sichtbare
Fehler (eine Entwicklerseite bricht teilweise, ein Hilfetext verspricht eine abgeschaltete Ansicht).

**Stand nach dem Schlussreview:** Die vier Auflagen sind behoben (P12, Belege im Abschnitt „Erledigt im Paket P12“),
ebenso die acht Punkte des Schlussreviews (Abschnitt „Nach dem Schlussreview“, Belege dort). Offen bleibt die
Folgearbeit, vor allem die Eurostat-Kennzeichen im Leser (die Karte weist sie nur in Texten aus, nicht je Wert).

| Kriterium (Entwurf §8.1) | Urteil | Entscheidende Zahl | Beleg |
|---|---|---|---|
| 1. `uv run python -m pipeline all` läuft durch (Exit 0, Log gesichert) | erfüllt | `exit=0` in 4 min 40 s | `pipeline-all.log`, `pipeline-all.exit` |
| 2. `pipeline check` ohne FAIL | erfüllt | `check: 62 pass, 0 warn, 0 fail` (heute nach FIX dasselbe) | `check.log`, `FIX-check.log` |
| 3. `uv run python -m unittest discover -s tests` ist grün | erfüllt | im Prüflauf `Ran 656 tests` / `OK (skipped=7)`, Node `ℹ tests 59`, `ℹ fail 0`; heute (nach FIX) `Ran 666 tests` / `OK (skipped=7)`, Node `ℹ tests 70`, `ℹ fail 0` | `tests.log`, `node-tests.log` (Prüflauf); `FIX-tests.log`, `FIX-node-tests.log` (heute) |
| 4. Karte im Browser über `pipeline serve` gesichtet, drei Screenshots | erfüllt | 3 Pflichtbilder plus 7 weitere, 0 Konsolenmeldungen der App | `A1-deutschland.jpg`, `A1-grossstadt.jpg`, `A1-linse.jpg`, `A1-browser-konsole.log` |

## Was der erste Abschnitt kann

Deutschland als bemalte Hex-Karte mit 8 km Hexradius in der flächentreuen Projektion EPSG:3035: 7.100 Zellen, davon
2.152 deutsche Landfelder, 16 Länder und 400 Kreise (NUTS 2024), Nachbarländer als Gelände ohne Daten, Nord- und
Ostsee, Flüsse und Seen. Darauf stehen 260 Stadtbanner (68 Metropolregionen, 192 Kreisbanner: 33 kreisfreie Städte,
159 Landkreise) mit den Erträgen Nahrung, Produktion und Gold; Wissenschaft und Kultur gibt es für Länder und Bund.
Die Banner zusammen haben genau die Bundesbevölkerung (83.577.140). Dazu kommen 22 Linsen mit Angabe ihrer
Auflösung (4 je Hex, 7 je Kreis, 5 je NUTS-2-Region, 6 aus dem Zensus-1-km-Raster), 11 Kraftwerkstypen mit 429
Symbolen, 1.252 Straßen- und 939 Bahnverbindungen, 32 Seehäfen und 22 Flughäfen als schaltbare Ebenen, Länderpanels,
ein Ertragsbericht mit Ranglisten, Suche, Teilen-Link und Teilen-Bild, Hilfe und ein Almanach mit der Herkunft jeder
Datei. Die Oberfläche ist deutsch, Zahlen erscheinen deutsch formatiert („83,6 Mio.“, „4,22 Bio. €“).

Gezählt aus `web/data` mit einem Skript des Prüflaufs; Skript und Ausgabe liegen nicht im Repository (die Zahlen
lassen sich mit einem Aufruf von `uv run python -m pipeline check` und den `NOTE`-Zeilen in `check.log` nachprüfen).

## Die Abnahmekriterien im Einzelnen

### 1. Gesamtlauf der Pipeline

```
$ uv run python -m pipeline all > docs/abnahme/a1/pipeline-all.log 2>&1; echo "exit=$?"
exit=0          (Laufzeit: 4:40.50 total)
```

Der Lauf ging über eine private Kopie des Rohdaten-Caches, damit der geteilte Cache unberührt blieb. Bei vollem
Zwischenspeicher fragt kein aktives Quellmodul das Netz (`core/fetch.py`, `_download_with`: eine vorhandene Datei kehrt
ohne Abruf zurück; `sources/mastr.py`, `fetch`: ebenso), der Lauf belegt also den Neubau aus dem Zwischenspeicher und
nicht die Aktualität der Quellen. Danach zeigte `git status` keine Änderung an `web/data/`: Der Neubau ist byte-gleich
mit dem committeten Stand. Ein Neubau von null mit Netzabrufen steht im Abschnitt „Erster Lauf ohne Zwischenspeicher“.

### 2. Prüfung

```
$ uv run python -m pipeline check > docs/abnahme/a1/check.log 2>&1; tail -1 docs/abnahme/a1/check.log
check: 62 pass, 0 warn, 0 fail
```

Es gibt keine WARN-Zeile, also auch keine zu begründen. 39 Zeilen sind NOTE (Hinweise mit Zahlen, z. B. 38 Kreise
ohne eigenes Hex, Wasser-Enden von 2 Straßen- und 4 Bahnverbindungen, Rasterbevölkerung gegen Eurostat: 0 von 400
Kreisen über ±10 %). Die Prüfung auf US-Restbegriffe meldet `PASS  leftover US terms: none in the texts of 8 files`.
Alle sechs Kalibrierpunkte des Reliefs sind PASS (Brocken, Feldberg, Großer Arber, Zugspitze, Hamburg, Berlin).

### 3. Tests

```
$ uv run python -m unittest discover -s tests > docs/abnahme/a1/tests.log 2>&1
Ran 656 tests in 2.780s
OK (skipped=7)
$ node --test web/tests/ > docs/abnahme/a1/node-tests.log 2>&1
ℹ tests 59 · ℹ pass 59 · ℹ fail 0
```

(Das ist der Prüflauf; `node-tests.log` zeigt 59 Tests. Nach FIX: siehe „Nach dem Schlussreview“, dort 666 Python-
und 70 Node-Tests, `FIX-tests.log` und `FIX-node-tests.log`.)

Tests und `check` wurden nach den beiden eigenen Commits (README, Leerzeile im Test) noch einmal ausgeführt; die
Logs hier sind diese zweite Ausführung mit demselben Ergebnis. Hinweis: Der Plan erwartet `OK (skipped=7)` als **letzte** Zeile. Sie steht in Zeile 5 von `tests.log`; danach
drucken zwei Tests eigene Zeilen auf die Konsole. Das Ergebnis ist grün, die Beleg-Form des Plans nicht wörtlich.
Die 7 übersprungenen Testdateien gehören zu abgeschalteten Modulen.

### 4. Sichtprüfung im Browser

Server `uv run python -m pipeline serve --port 8790`, Browser Chromium über Playwright, echte Maus- und
Tastatureingaben. Nach jedem Schritt wurde die Konsole gelesen: Die App selbst hat in der ganzen Sitzung **keine**
Konsolenmeldung erzeugt; dass die Aufzeichnung funktioniert, zeigt eine absichtlich erzeugte Probemeldung
(`A1-browser-konsole.log`, Zeile 1). Die übrigen Zeilen dort stammen von den Entwicklerseiten (siehe unten).

**Die drei Pflichtbilder**

- `A1-deutschland.jpg` (Startansicht 1440×900): Deutschland mit Hex-Gelände, Bundesländergrenzen und -kürzeln, 21
  Stadtbannern von Kiel bis München, Kraftwerkssymbolen, Nord- und Ostsee und den Nachbarländern als graues
  Gelände; Kopfzeile mit den Bundeserträgen, Minikarte unten links. Der äußerste Süden (Alpenrand, Bodensee) liegt
  in der Startansicht unter der Linsenleiste. Ganz zu sehen ist Deutschland nach einem Schritt Herauszoomen
  (`A1-deutschland-herausgezoomt.jpg`); dort sieht man auch den weichen Nebelrand am Ende der Daten.
- `A1-grossstadt.jpg` (Berlin im Nahzoom): drei Stadtfelder Berlins mit Hochhäusern, Banner „Berlin 5,4 Mio.“ mit
  der Ertragszeile (Nahrung 15 Tsd., Produktion 390 Tsd., Gold 262 Mrd., Wissenschaft und Kultur „–“), das Banner
  Ostprignitz-Ruppin, Bahn, Straßen, der Flughafen BER, Wald und Felder; rechts das Panel der Metropolregion mit
  Einwohnern, Erwerbstätigen, Erträgen und Rängen. Auf den Feldern stehen rote Scheunen und Silos aus der
  US-Geländekunst (siehe „Bekannte Mängel“).
- `A1-linse.jpg` (Linse Nettokaltmiete je m²): Deutschland eingefärbt von dunkelblau bis rot (München, Frankfurt,
  Hamburg am teuersten), Legende mit „Auflösung: 1-km-Raster, auf Kreise gemittelt · Datenstand 15.05.2022“,
  aufklappbarem Vorbehalt, Histogramm und Skala „≤ 4,7 … ≥ 9,3“ mit Dezimalkomma.

**Durchgeführte Bedienschritte** (Hash-Adressen nach dem Schritt in Klammern)

| Schritt | Ergebnis |
|---|---|
| Startansicht 1440×900, 1280×720, 390×844 | lädt; bei 1280 keine Überbreite der Kopfzeile (scrollWidth = clientWidth = 1280); bei 390 ist die Kopfzeile waagerecht verschiebbar, Teilen/Hilfe/Almanach erst nach Wischen sichtbar (`A1-start-1280x720.jpg`, `A1-start-390x844.jpg`) |
| Mausrad heraus und hinein, Ziehen, Pfeiltaste links, Taste „-“ | Ansicht ändert sich jeweils (`#at=482,573,-0.74` → `#at=549,447,0.22` → `#at=774,582,0.22` → `#at=763,582,0.22` → `#at=763,582,-0.37`) |
| Klick auf Banner Berlin (Metropolregion) | Panel „Metropolregion ★ Berlin · mit Landeshauptstadt Berlin · 10 Kreise“, 5.408.095 Einwohner (`#city=DE001MC`) |
| Suche „Celle“, Enter | Treffer „Celle – Landkreis Celle – 172 Tsd.“; Panel „Landkreis Celle · größter Ort: Celle“ (`#city=DE931`) |
| Klick auf Banner Celle im Nahzoom | dasselbe Panel; Hex-Tooltip daneben „Acker · 65 m / Gifhorn, Niedersachsen“ |
| Klick auf Banner Wilhelmshaven | Panel „Kreisfreie Stadt Wilhelmshaven“, 75.745 Einwohner (`#city=DE945`) |
| Klick auf ein Feld ohne Stadt | Panel „Bundesland Niedersachsen · NI · NUTS DE9“, mit Wissenschaft 579 Tsd. und Kultur 276 Tsd. (`#state=DE9`) |
| Teilen → „Bild herunterladen“ | Datei `deutschland-terrain-celle.png`, 1600×900, deutsche Fußzeile mit Quellenzeile und Platzhalteradresse (die Beschriftung „STADT“ für Landkreise ist behoben, P12 Punkt 4) |
| Hilfe (?) | deutsche Tastenhilfe; Zeile „Stadt anklicken – Stadtansicht öffnen“ war in A1 falsch (behoben in P12, siehe „Erledigt im Paket P12“, Punkt 2) |
| Almanach, alle 7 Seiten | deutsch; Seite „Quellen“ nennt alle 18 Quellen mit Lizenzangabe |
| Ertragsbericht aus der Kopfzeile (Gold, Wissenschaft) | Bericht mit Definition, Quelle, Ranglisten der Länder |
| Linse Bevölkerungsdichte (Kreis), Arbeitslosenquote (NUTS 2), Nettokaltmiete (Raster) | Legenden nennen „Auflösung: Kreis“, „NUTS-2-Region“, „1-km-Raster, auf Kreise gemittelt“ |
| Linse Größte Konfession, Klick auf „evangelisch“ | nur evangelisch geprägte Kreise gefärbt, Legende „Zeigt nur evangelisch“ (`A1-linse-konfession-kategorie.jpg`) |
| Tooltip Kohle (Neurath) | „Neurath u. a. · Kohlekraftwerk · 3.919 MW … Quelle: OPSD, Stand 2020-10-01; MaStR, Stand 2026-11-26“ (`A1-tooltip-kohle.jpg`) |
| Tooltip Wind auf See (He Dreiht) | „Meer · 40 m tief / EnBW He Dreiht · Windkraft auf See · 960 MW / Quelle: MaStR, Stand 2026-11-26“ (`A1-tooltip-offshore.jpg`) |
| Ebenen: Straßen, Bahn, Häfen und Flughäfen je aus und wieder an | Hash `&layers=rail,hubs` → `hubs` → `none` → wieder alle an |
| Tooltip Hafen Bremerhaven | „Seehafen, HB · Rang 2 … 46,9 Mio. t (2025)“ mit Hinweis auf fehlende Binnenhäfen (`A1-tooltip-hafen.jpg`) |
| Netzwerk | alle Datenabrufe der App mit HTTP 200; `counties.json` wird nicht geladen (wie vorgesehen) |

Die übrigen Bilder dieser Sitzung (Klickschritte, Hilfe, Almanach, Galerie, Trailer, weitere Linsen) liegen nur im
Scratchpad des Prüfers, um das Repository klein zu halten. Die zehn Bilder hier sind JPEG (Qualität 80, höchstens
1440 px breit; vorher PNG, Umstellung in FIX Punkt 6) und zeigen den Stand des Prüflaufs: Die Kopfzeile trägt dort noch
„Stand 2025“, das Länderpanel noch die Summenzeile (beides in FIX geändert, Bilder von heute nur im Scratchpad).

## Erster Lauf ohne Zwischenspeicher

In einer frischen Kopie des Stands (`git archive`) ohne `data/` wurden alle 17 aktiven Quellen außer dem
Marktstammdatenregister real aus dem Netz geladen (`A1-lauf-von-null.txt`):

- Alle 17 mit Rückgabecode 0, zusammen **170 s** und **451 MB** in `data/raw/` (größte: Zensus-Gitter 130 MB,
  Flughäfen 104 MB, Natural-Earth-Straßen 87 MB).
- Keine Quelle war unerreichbar, keine lieferte ein anderes Format. Mehr noch: Alle 207 geladenen Dateien hatten
  dieselben sha256-Prüfsummen wie die Dateien, aus denen `web/data` gebaut ist.
- Marktstammdatenregister: Die Download-Seite liefert HTTP 200, die Pipeline findet die Adresse
  `Gesamtdatenexport_20261126_26.2.zip`, die Datei hat 3.313.720.805 Byte, ein Range-Abruf über 4 KiB liefert HTTP
  206 und beginnt mit der ZIP-Kennung `PK`. Der Volldownload (im Machbarkeitsversuch rund 27 Minuten) wurde nicht
  wiederholt; das Rohdatum wurde aus dem geteilten Zwischenspeicher übernommen.
- Danach `pipeline all`: Rückgabecode 0 nach 279 s, `check: 62 pass, 0 warn, 0 fail`, `web/data` byte-gleich bis auf
  die Abrufzeitpunkte in `sources.json`. Der Rohdatenordner hat dann 3,5 GB, die Zwischenstände 69 MB.

Das README nennt Größe und Dauer des ersten Laufs.

## Reste aus dem US-Original

**Englische Texte in der aktiven App** (Suche über Zeichenketten in `web/index.html` und `web/js` ohne die
abgeschalteten Ordner `ext/cityView` und `ext/advisors`, Rohliste `A1-englisch-suche-roh.txt`): 66 Fundstellen.

| Einordnung | Zahl |
|---|---|
| keine sichtbaren Texte (HTML-Vorlagen, CSS-Klassen, Selektoren, Cache-Schlüssel, deutsche Texte mit englisch aussehenden Wörtern, interne Seitenaliase) | 42 |
| technische Fehlermeldungen (nur Konsole oder als Detail in der deutschen Ladefehlermeldung) | 4 |
| Code abgeschalteter Module in aktiven Dateien (Tooltips für Militär, Wunder, Handel; Figuren der Stadtansicht) | 14 |
| englische Geländenamen in `web/js/terrain.js`, nur Rückfall für Daten ohne Tabellen; in A1 nicht erreichbar (Hex-Tooltip zeigt „Acker · 65 m“) | 6 |
| **echte englische Reste, im Betrieb sichtbar** | **0** |

In `web/data` fand die weite Suche 293 Pfad/Text-Paare, ausnahmslos deutsche Eigennamen mit Abkürzungen („a. d.“,
„u. a.“); die strenge Suche 5: zwei Feldnamen (`state`) und drei Eigennamen bzw. Pflichttexte (ESA-Namensnennung,
„Geographic Information System of the Commission“, „Werk der US-Regierung“). Echte Reste: 0.

**US-Begriffe** (Dollar, Meilen, „county“, „state“, US-Orte, Suche des Plans; `A1-us-reste-suche.txt`): Die
Suche des Plans findet 9 Zeilen, alle in Kommentaren, Bezeichnern oder Schlüsseln. „Dollar“ kommt nur als Name der
Formatfunktion `dollars` vor, die „€“ ausgibt; „usd“, „short tons“, „DoD“, „FAF“ stehen nur in Tooltips der
abgeschalteten Ebenen Militär, Wunder und Handel. „karpathy“ steht außerhalb von `docs/` nur in `LICENSE` und im
README (Herkunftszeile und Lizenzabschnitt); „usaciv“ nur in der Herkunftszeile. Sichtbare US-Reste in der App: 0. Außerhalb der App gab es im Prüflauf drei sichtbare US-Reste: das Vorschaubild
`web/og-image.png` (Karte der USA, „United States“; der Kommentar in `web/index.html` nannte es fälschlich „Rendering
der Startansicht“), die fünf US-Bilder in `docs/images/` (nicht mehr verlinkt) und die Titel und Texte der
Entwicklerseiten („Art gallery — United States atlas (dev)“, Trailer-Drehbuch „The United States“). **Behoben in
P12:** Vorschaubild ersetzt und Kommentar berichtigt, `docs/images/` gelöscht, Titel der Dev-Seiten ohne USA
(Abschnitt „Erledigt im Paket P12“, Punkte 3 und 5).

**Verwaiste Dateien und toter Code aus dem US-Erbe** (nur aufgelistet; der Entwurf verlangt, dass sie bleiben):

- 26 abgeschaltete US-Quellmodule in `pipeline/sources/` und `_resource_util.py`, das nur von 13 davon genutzt wird.
- 6 abgeschaltete Builder (`citizens`, `districts`, `military`, `trade`, `wonders`, `disasters`) und `growth.py`
  (ohne aktiven Nutzer, bleibt für spätere Zeitreihen).
- 7 übersprungene Testdateien.
- `web/js/ext/cityView` und `web/js/ext/advisors` (32 Dateien, 8.387 Zeilen) mit `web/css/cityview.css` und
  `advisors.css`; `web/js/render/art/people.js` (nur von diesen und den Entwicklerseiten genutzt); die Zeichen- und
  Tooltip-Teile für Forts, Wunder und Handelsrouten in `render/art/sites.js`, `render/art/improvements.js` und
  `ext/layers/tips.js`.
- Die englischen Rückfall-Geländenamen in `web/js/terrain.js`, die Albers-Projektion und die US-Regionen in
  `render/art/terrain.js` (über das Profil abgeschaltet), der FIPS-Zweig in `main.js` (#state=TX), die ungenutzten
  Textschlüssel `search.sub.state` und `state.fallback`.
- `docs/images/*.jpg` (5 Bilder) und `web/og-image.png`: behoben in P12 (Bilder gelöscht, Vorschaubild ersetzt; Punkt 3).

**Trailer-Werkzeug** (`web/dev/trailer.html`, laut Entwurf kein Ziel von A1): Die Seite **brach** im Prüflauf. Sie lud
die abgeschalteten Dateien `wonders.json`, `military.json`, `trade.json`, `districts.json` und `citizens.json`, bekam
fünfmal HTTP 404 und zeigte „Could not load: wonders.json: HTTP 404“. **Behoben in P12:** Die Seite zeigt einen
deutschen Hinweis, dass der Generator in dieser Fassung nicht gepflegt wird, 0 × 404 (Abschnitt „Erledigt im Paket
P12“, Punkt 5).

**Kunstgalerie** (`web/dev/art.html`): Im Prüflauf wurden acht von neun Abschnitten gezeichnet; der Abschnitt „Map
layers“ brach mit `TypeError: Cannot read properties of null (reading 'web') at createModel (ext/layers/model.js:78)`.
Die Ursache war eine Änderung des letzten Nacharbeitspakets (Hafenklassen aus dem Profil), die die künstliche Welt der
Galerie ohne Profil nicht bediente. **Behoben in P12:** alle 9 Abschnitte, 0 Fehlerzeilen (Abschnitt „Erledigt im
Paket P12“, Punkt 1).

## Was gegenüber dem freigegebenen Entwurf anders gebaut wurde und warum

1. **Wissenschaft und Kultur nur für Länder und Bund.** Der Versuch mit der Beschäftigtenstatistik der Bundesagentur
   für Arbeit ist gescheitert: Je Kreis gibt es anmeldefrei nur zusammengefasste Gruppen („L,M“, „R,S,T“), M und R
   einzeln nur je Land. Nach der Antwort des Auftraggebers auf die Frage 1 im Entwurf bleiben Städte und Kreise bei
   diesen Erträgen leer; Länder und Bund zeigen die Eurostat-Werte. Die Felder für sozialversicherungspflichtig
   Beschäftigte bleiben im Datenvertrag und sind immer leer.
2. **Kraftwerke aus zwei Quellen.** Das Marktstammdatenregister liefert Wind, Solar, Wasser, Biomasse, Speicher und
   Geothermie mit Koordinaten, für Kohle, Gas und Öl ab 50 MW aber keine. Diese kommen deshalb aus Open Power System
   Data (Stand 2020); die vorgesehene Ersatzquelle WRI entfällt, Kernkraft hat keine Kategorie (keine Anlage in
   Betrieb). Jeder Typ führt drei Stufen: in Betrieb (Bundessumme), mit Koordinate, als Symbol gezeigt.
3. **Wind auf See auf dem Wasser.** Statt der Regel „nächste Landzelle“ (Entwurf §6.8) stehen Offshore-Windparks als
   eigener Typ auf ihren Wasserfeldern, weil die alte Regel 7,4 GW auf ein einziges Küstenhex gestapelt hätte. Die
   Länderenergie zählt alle Anlagen mit Koordinate im Land, unabhängig von der Symbolschwelle der Karte.
4. **Kreisbanner heißen nach dem Kreis.** Der Entwurf wollte den größten Ort als Namen. Dann hätte etwa „Celle 172
   Tsd.“ die Kreisbevölkerung unter einem Stadtnamen gezeigt. Landkreise heißen deshalb nach dem Kreis („Lkr. X“,
   wenn der Name sonst doppelt wäre), kreisfreie Städte nach der Stadt; der Standort bleibt beim größten Ort.
5. **68 statt 69 Metropolregionen, 192 statt etwa 191 Kreisbanner.** Die Metropolregion Basel (mit dem Kreis
   Lörrach) ist nicht deutsch; Lörrach ist ein Kreisbanner.
6. **Bannerzahl nach sichtbarer Landfläche.** Die Startansicht zeigt nach Rang höchstens so viele Banner, wie die
   sichtbare Landfläche trägt (bei 1440×900: 21), damit die Karte nicht zugedeckt wird.
7. **Genauere Kreisgrenzen, breiterer Rand, feste Rasterlage.** Kreisgrenzen im Maßstab 1:3 Mio. statt 1:10 Mio.
   (vorher wichen 29 Kreise um mehr als ±10 % von der Eurostat-Bevölkerung ab, jetzt 0), Kartenrand 160 km statt
   etwa 64 km, damit kein harter senkrechter Rand im Bild steht. Ein Anker im Profil hält die Rasterlage fest, sodass
   ein anderer Rand das Raster nicht verschiebt.
8. **Wald nur bei überwiegender Baumbedeckung.** Ein Hex wird Wald nur, wenn seine Baumbedeckung größer ist als
   Acker und Grünland zusammen; sonst wurde die Karte zu großen Teilen Wald, auch in Großstädten.
9. **Zensus-Linsen mit Abdeckungsschwelle 0,5.** Lebt in einem Kreis weniger als die Hälfte der Einwohner in Zellen
   mit Wert, bleibt der Kreis leer, statt verzerrt zu werden (heute: Ausländeranteil 14, Leerstand 28 Kreise). Es
   gibt 22 Linsen.
10. **Kreistabelle ohne Nutzer.** `counties.json` wird gebaut und geprüft, aber in A1 nicht geladen; ihre Nutzer, die
    Stadtansicht und die Berater, sind abgeschaltet und kommen mit dem zweiten Abschnitt.
11. **Gemessene statt fester Schwellen.** Küstentiefe −20 m, Siedlung ab 20 % Bebauung, Hafenklassen 30 und 5 Mio. t,
    Bündelschwellen für Wind 800 und Solar 900 MW (bezogen auf 25 km) wurden an den Daten gemessen, nicht wie geplant
    übernommen.
12. **Rundung bei Eurostat.** Eurostat rundet Erwerbstätige auf 10 Personen; die „exakten“ Summen gelten deshalb mit
    einer Toleranz von 10 Personen je Summand, ohne Umverteilung.
13. **Arbeitsweise.** Der Integrationsstand liegt auf `a1-integration`, nicht auf `main`. Die Commits der früheren
    Pakete tragen alle die Zeile „Co-Authored-By: Claude Fable 5.2“, auch wo ein anderes Modell gearbeitet hat; die
    Historie wurde nicht umgeschrieben.

## Bekannte Mängel und Grenzen

Daten und Inhalt:

- Kohle erscheint mit rund 39 GW (Stand 2020), in Betrieb sind laut Marktstammdatenregister heute rund 30 GW;
  seither stillgelegte Blöcke können noch auf der Karte stehen. Die Texte sagen das.
- 38 Kreise (3,9 Mio. Einwohner) haben kein eigenes Hex; 13 Kreise mit eigenem Hex haben ihren Sprungpunkt im
  Nachbarkreis (nachgezählt).
- 20 Seehäfen erscheinen nicht (17 ohne Koordinate, darunter Lübeck; Helgoland, Amrum und Borkum ohne Landfeld);
  Binnenhäfen fehlen ganz.
- Eurostat-Kennzeichen werden vom Leser verworfen (`pipeline/core/eurostat.py`). Der Schlussreview zählte in den
  Rohdateien: 10 Werte der Arbeitslosenquote 2025 (Ebene 2) mit „u“ (geringe Zuverlässigkeit; der Prüflauf nannte
  ungezählt „neun“), 3.206 Zellen Erwerbstätige und 800 Zellen BIP 2023 (Ebene 3) mit „p“ (vorläufig). Stand: Der
  Hinweis steht jetzt im Ertragsbericht, im Almanach und im README (FIX Punkt 4); die Karte zeigt das Kennzeichen noch
  nicht je Wert, das Mitführen im Leser bleibt Folgearbeit.
- Der Text bei Wissenschaft und Kultur („Eurostat veröffentlicht diese Gruppen nicht für Kreise“) stimmt für Berlin
  und Hamburg nicht genau: Für die beiden Stadtstaaten gibt es die Werte.
- Landeshauptstädte sind als Daten markiert (15 Banner für 16 Länder; Potsdam liegt in der Metropolregion Berlin und
  hat kein eigenes Zeichen), ein eigenes Kartenzeichen gibt es nicht.
- Schreibweisen aus zwei Quellen weichen im Hex-Tooltip ab („Weiden i. d. Opf“, „Dillingen a.d. Donau“ aus GISCO
  gegenüber „Weiden i. d. OPf.“, „Dillingen a. d. Donau“ in Bannern).

Darstellung und Texte:

- Die Hilfe sagte „Stadt anklicken – Stadtansicht öffnen“; in A1 öffnet ein Klick das Stadtpanel. Behoben in P12
  (Punkt 2).
- Das Teilen-Bild nannte einen Landkreis „STADT“ (Beispiel Celle). Behoben in P12 (Punkt 4).
- Almanach, Seite Bundesländer: „Die Zahlen eines Bundesland …“ (fehlende Genitivendung).
- Die Quellenzeile der NUTS-2-Linsen nennt den allgemeinen Datenstand der Eurostat-Regionalstatistik
  („Bevölkerung 1.1.2025, Erwerbstätige und BIP 2023“), nicht das Jahr der Linse; das Jahr steht in der Kopfzeile
  der Legende.
- Rote Scheunen und Silos der US-Geländekunst stehen auf deutschen Feldern; der Kapitol-Stern bleibt (Entwurf §6.12).
- Startansicht 1440×900: Der äußerste Süden liegt unter der Linsenleiste. Herausgezoomt ist ein weicher Nebelrand
  sichtbar, wo die Daten enden.
- Telefon (nur emuliert, 390×844): Die Kopfzeile ist waagerecht verschiebbar; Teilen, Hilfe und Almanach sieht man
  erst nach einem Wisch.
- Die Kunstgalerie brach im Abschnitt „Map layers“, die Trailer-Seite ganz (siehe oben). Beides behoben in P12
  (Punkte 1 und 5).

## Vor einem Merge zu beheben

(Stand: alle vier Punkte sind behoben, siehe den Abschnitt „Erledigt im Paket P12“ unmittelbar darunter. Der Text
der vier Punkte ist der des Prüflaufs.)

1. Kunstgalerie: `createModel` (web/js/ext/layers/model.js:78) braucht ein Profil; die künstliche Welt der Galerie
   (web/dev/gallery.js) muss eines mitgeben oder der Aufruf muss ohne Profil auskommen. Die Galerie ist laut Entwurf
   (§9, Risiko 3) das Werkzeug für die Kalibrierung der Kunst.
2. Hilfetext „Stadtansicht öffnen“ (web/js/i18n/de.js:91) für A1 richtigstellen, ohne ihn für den zweiten Abschnitt
   zu verlieren (etwa abhängig von der Abschaltliste).
3. Vorschaubild `web/og-image.png` (USA) ersetzen oder entfernen und den Kommentar in `web/index.html:11`
   berichtigen.
4. Die Bezeichnung „STADT“ im Teilen-Bild für Landkreise.

**Erledigt im Paket P12 (Branch `a1/P12`, Belege aus dem Lauf vom 2026-11-26; das Urteil oben bleibt unverändert):**

1. Kunstgalerie: Die künstlichen Welten der Galerie tragen jetzt den Profilblock der echten `world.json`
   (`web/dev/gallery.js`), `createModel` meldet ein fehlendes Profil mit Klartext statt `TypeError`
   (`web/js/ext/layers/model.js`); Beleg: `/dev/art.html` im Browser zeigt alle 9 Abschnitte, 0 Fehlerzeilen auf der
   Seite, 0 Konsolenmeldungen. (Nach dem Quelltext von `edb1589^` hatte die Galerie auch vorher kein Profil in der künstlichen
   Welt; `portTiersT` hätte dort mit einer Fehlermeldung abgebrochen, seit `edb1589` bricht es mit dem `TypeError` ab;
   der Lauf davor wurde nicht ausgeführt.)
2. Hilfe: `web/js/app/help.js` blendet Zeilen abgeschalteter Module über `isDisabled` aus; der Eintrag „Stadtansicht
   öffnen“ bleibt im Wörterbuch und erscheint wieder, sobald `cityView` nicht mehr in `profile.disabled` steht. Alle 13
   Hilfezeilen wurden im Browser durchgespielt, nur diese führte ins Leere; der Dialog zeigt jetzt 12 Zeilen (Node-Test
   `web/tests/help.test.mjs`).
3. Vorschaubild: `web/og-image.png` ist ein Bildschirmfoto der Startansicht Deutschlands aus der laufenden App ohne
   Bedienelemente, 1200×630 wie zuvor (`sips`); Kommentar in `web/index.html` berichtigt, `og:locale` ergänzt; die fünf
   Bilder in `docs/images/` sind gelöscht (`git grep` fand keinen Verweis).
4. Teilen-Bild: Die Beschriftung über dem Namen lautet je nach Ort „Metropolregion“, „Landkreis“ oder „Kreisfreie
   Stadt“ (`selectionLabel` in `web/js/app/share.js`, gleiche Wörter wie das Panel; Node-Test
   `web/tests/share.test.mjs` über alle 260 Banner); Beleg: heruntergeladene 1600×900-Bilder für Berlin, Celle,
   Wilhelmshaven, Niedersachsen, eine Linse und die Karte ohne Auswahl, alle deutsch beschriftet.
5. (Zusatz) Die Titel der Dev-Seiten nennen nicht mehr die USA; `web/dev/trailer.html` zeigt einen deutschen Hinweis,
   dass der Trailer-Generator in dieser Fassung nicht gepflegt wird (0 × 404), `web/dev/trailer/` blieb unverändert.

Alle übrigen offenen Punkte sind harmlos oder Folgearbeit (Tabelle unten).

## Nach dem Schlussreview

Der Schlussreview des Integrationsstands `151e271` (Branch `a1-integration`, nicht im Repository) nannte acht Punkte
„vor Merge“. Sie sind auf dem Branch `a1/FIX` umgesetzt, je Punkt ein Commit. Ausgangsstand und Endstand der Tests sind
in diesem Lauf erzeugt (`FIX-tests.log`, `FIX-node-tests.log`, `FIX-check.log`):

```
$ uv run python -m unittest discover -s tests            Ran 666 tests / OK (skipped=7)     (vorher 656)
$ node --test web/tests/                                 ℹ tests 70 · ℹ pass 70 · ℹ fail 0  (vorher 66)
$ uv run python -m pipeline check                        check: 62 pass, 0 warn, 0 fail     (unverändert, 39 NOTE)
$ git status web/data                                    leer (kein Neubau der Daten in dieser Welle)
```

| Nr. | Punkt | Stand | Beleg |
|---|---|---|---|
| 1 | Kopfzeile „Stand 2025“ neben Erträgen von 2023 (`web/js/ui/topbar.js`) | behoben, Commit `9cb948e` | Die Kopfzeile zeigt „Bevölkerung 2025 · Wirtschaft 2023“ (ab 1441 px), „Bev. 2025 · Wirtsch. 2023“ (bis 1440 px); Jahre aus `nation.json` (`year`, `employment_year`, `gdp_year`), voller Text im Tooltip. Node-Test „Kopfzeile: Bevölkerungsjahr und Wirtschaftsjahr …“. Im Browser (Chromium, Playwright) gemessen: `scrollWidth − clientWidth ≤ 1` bei jeder dritten Breite von 1001 bis 1520 px (keine Überbreite); Bilder bei 1440, 1280, 1024 px gesichtet. Dafür fällt der Schriftzug „Deutschland“ bis 1380 px weg (Emblem bleibt), die Knopfbeschriftungen bis 1200 px wie zuvor. |
| 2 | Linsen-Tooltip zeigt NUTS-2-Wert ohne Kennzeichen (`web/js/ui/tooltip.js`) | behoben, Commit `5a46ba2` | `lensTipHtml` hängt die Auflösung aus `lens.resolution` an, bei `nuts2` und `raster_1km`, nicht bei Hex- und Kreislinsen. Node-Test über alle 22 Linsen. Im Browser mit echter Maus über Kyffhäuserkreis: Arbeitslosenquote „3,7 % / Wert der NUTS-2-Region“, Nettokaltmiete „5,1 € … / 1-km-Raster, auf Kreise gemittelt“, Wald (Hex) und Bevölkerungsdichte (Kreis) ohne Zusatzzeile. |
| 3 | Länderpanel mischt OPSD 2020 und MaStR 2026 in „Leistung zusammen“ (`web/js/ui/statePanel.js`) | behoben, Commit `e782f6e` | Die Summenzeile entfällt; jede Typzeile nennt den Stand ihres Typs aus `resources.json` (`mapped.vintage`), keine festen Jahre im Text. Node-Test über alle Länder der echten `states.json`. Browser, NRW: Kohlekraftwerk „OPSD, Stand 2020-10-01“, Windkraft „MaStR, Stand 2026-11-26“, keine Summenzeile. |
| 4 | Vorläufige und unsichere Eurostat-Werte ohne Wort; Metropolregionen im README | behoben als Text, Commit `c07ee92` | Ertragsbericht (Gold und die vier Erwerbstätigen-Erträge), Almanach (Seiten Erträge und Linsen) und README nennen: Erwerbstätige und BIP 2023 sind bei Eurostat vorläufig gekennzeichnet, einzelne Arbeitslosenquoten wenig zuverlässig, die Karte zeigt die Kennzeichen noch nicht je Wert; das Jahr kommt aus `nation.json`. README: Satz zur Metropolregion-Bannerzahl. Node-Test „Vorläufige Eurostat-Werte …“; im Browser Ertragsbericht Gold und Almanach gelesen. Das Kennzeichen im Leser mitführen ist nicht umgesetzt (Folgearbeit). |
| 5 | `pipeline build` bemerkt Änderungen an `pipeline/core/*.py` nicht (`pipeline/__main__.py`) | behoben, Commit `a7b3863` | `is_stale` nimmt `core/*.py` als Eingabe jedes Builders. Test `test_core_change_makes_every_builder_stale` in `tests/test_builders.py`: ohne die Änderung rot (`FAIL`), mit ihr grün. |
| 6 | `docs/abnahme`: 98 Dateien, 91 MB, im Quellpaket | behoben, Commit `8695bac` | Vorher 98 Dateien, 94.995.282 Byte (91 MB). Nachher bleiben ABNAHME.md, die Textbelege und genau die zehn Bilder, auf die diese Datei verweist, als JPEG (Qualität 80, höchstens 1440 px breit): 21 Dateien, 3.430.568 Byte (3,4 MB; mit den drei FIX-Logs und den Änderungen an dieser Datei rund 3,5 MB). `pipeline/package.py` nimmt `docs/abnahme` und `spikes` aus dem Quellpaket aus (`SOURCE_SKIP_PATHS`), Test `tests/test_package.py`. Die Historie ist nicht umgeschrieben. |
| 7 | Diese Datei in sich stimmig | behoben, dieser Abschnitt | Zeilen zu Hilfe, Vorschaubild, `docs/images`, Trailer, Galerie, „STADT“ tragen „behoben“ mit Verweis auf P12; Zahlen auf 666/70; „online“-Aussage berichtigt; „neun“ → 10 Werte; keine Verweise auf das unversionierte Protokoll mehr (Spalte „Zeile“ durch „Nr.“ ersetzt). |
| 8 | Kleinkram | behoben, Commit `cd6a9f4` | Panel ohne fünf Leerzeilen „–“ unter „Wohlstand & Wohnen“ (Node-Test, alle 260 Städte und 16 Länder); Docstrings `growth.py` und `states.py`; `DATA_CONTRACTS.md` (CORINE-Konjunktiv, `growth.py`, `item.state` samt dem Satz zu gebündelten Symbolen an Landesgrenzen, `DEFAULT_TERMS`); `spikes/stub_web_data.py` schreibt nur in ein angegebenes Verzeichnis und verweigert `web/data` (Test `tests/test_stub_web_data.py`); User-Agent `euciv-pipeline/0.1`; `tests/disabled.py` sagt in Docstring und Skip-Grund, dass die Tests beim Wiedereinschalten angepasst werden müssen. |

**Bewusst nicht umgesetzt** (nicht in der Liste dieser Welle): Eurostat-Kennzeichen im Leser mitführen (I5, Folgearbeit);
Warnung bei Rohdaten jünger als Interim (I7); Ausfall einer Quelle abfangen (I8); `zip` mit `strict` in
`core/eurostat.py` (M12); Rückgratquellen aufs Profil (I10); Kernort-Einwohner und Regionszeichen am Metro-Banner (I3,
nur der README-Satz). Die Bilder der Sichtprüfung von FIX (Kopfzeile bei drei Breiten, Tooltips, Länderpanel, Stadtpanel,
Almanach) liegen nur im Scratchpad des Umsetzers, nicht im Repository.

## Zurückgestellte Punkte aus dem Protokoll

Das Protokoll des Orchestrators enthielt 44 Zeilen mit „minor (deferred)“, „parked“ oder „Geparkt“; eine davon
war nur eine Statusmeldung. Das Protokoll liegt nicht im
Repository; die Tabelle ist deshalb ohne dessen Zeilennummern lesbar: Jede Zeile nennt das Thema, den Stand und den
Beleg im Repository (Quelltext, Test, `ABNAHME.md`, `docs/superpowers/plans/2026-11-26-a1/00-uebersicht.md` mit dem
„Nachtrag des Orchestrators“). Die 43 übrigen Punkte wurden einzeln am Stand des Prüflaufs geprüft. Ergebnis damals:
**27 erledigt** (davon 10 mit harmlosem Rest), **16 offen und harmlos**; nach FIX **28 erledigt, 15 offen** (Nr. 43
ist hinzugekommen, siehe Tabelle). Der Schlussreview stufte drei davon höher ein
(Eurostat-Kennzeichen, Kohle/Gas/Öl ohne Stand je Zeile, Docstring und Vertragssatz zu `growth.py`); sie sind in FIX
behoben bzw. mit einem Hinweistext versehen (Abschnitt „Nach dem Schlussreview“). Die vier Punkte „vor einem Merge“ oben
sind neue Befunde dieser Abnahme. Selbst behoben habe ich im Prüflauf nur eine fehlende Leerzeile in
`tests/test_hexgrid.py` (Commit `5b9d8cb`).

| Nr. | Thema | Stand | Beleg / Bemerkung |
|---|---|---|---|
| 1 | Ausgangsbasis: README-Reihenfolge, Sprache und Vorschautexte in `index.html`, Kommentar `share.js` | erledigt | `index.html:2` `lang="de"`, deutsche og-/twitter-Texte; `share.js:6` nennt `example.com/euciv`; README neu |
| 2 | `uv.lock` ohne `exclude-newer` | offen, harmlos | `uv.lock` enthält kein `exclude-newer`; kein Einfluss auf die Läufe |
| 3 | Abspecken: Reste `_optional`/Minen, UI ohne gelöschte Dateien, Profilwahl beim Import, Teststil | erledigt mit Rest | grep nach `_optional`, `coal_mines`, `shale` leer; App ohne 404; Profilwahl beim Import und Teststil offen, harmlos |
| 4 | Eurostat-Leser: `zip` ohne `strict`, `_cell` ohne Kontext | offen, harmlos | `core/eurostat.py:72–73` unverändert |
| 5 | Geometrie: JS-Hex-Test, Albers in `terrain.js`, PEP 8 E305, argparse-Abkürzung | erledigt mit Rest | `web/tests/hex.test.mjs` liest `hex_cases`; E305 in `5b9d8cb` behoben; argparse-Abkürzung offen, harmlos |
| 6 | Textschicht: `Intl.NumberFormat` je Aufruf, Genitiv-s, ungenutzte Schlüssel | erledigt mit Rest | kein `{nation}s` mehr; `i18n.js:40` erzeugt weiter je Aufruf ein Format, `de.js:24,50` ungenutzt – harmlos |
| 7 | Gemeindeliste: leere LAU-Kennung still verworfen, `_ags` ohne Längenprüfung | offen, harmlos | unverändert; heute 400 Kreise vollständig |
| 8 | Weltquellen: Fenster beim Import, Gleitkomma-Bandgrenzen, Straßenfilter USA | erledigt mit Rest | 1.252 deutsche Straßenverbindungen; die beiden Robustheitspunkte offen, harmlos |
| 9 | VGR: „24.512“ als Tausenderpunkt-Heuristik | offen, harmlos | `vgrdl.py:24` unverändert; in der echten Datei kein Treffer laut Review |
| 10 | Häfen ohne Koordinate, englische Flughafennamen, Häfen mit 0 t | erledigt | `ports_unmapped` mit 20 Einträgen; alle 22 Flughäfen „Flughafen …“; 0 t ist ein echter Wert |
| 11 | Zensus: Religion verwirft Zellen mit einer geheimen Kategorie | offen, harmlos | Abdeckung Konfession: 0 Kreise leer |
| 12 | WorldCover: Landesrechteck, SampleFormat, Längenprüfung | erledigt mit Rest | Rechteck im Profil (`profile.py:133`); zwei Robustheitspunkte offen, harmlos |
| 13 | Welt-Builder: fester Text „in Deutschland“, Name „Grasland“ für Moose | erledigt mit Rest | Text entfernt; Cover-Typ 5 heißt weiter „Grasland“ (WorldCover 100), harmlos |
| 14 | Regionalstatistik: Quellentext „Fläche“ statt „Landfläche“ u. a. | offen, harmlos | `sources.json` nennt „Fläche“ |
| 15 | Vertrag: Geothermie | erledigt | `DATA_CONTRACTS.md` Z. 104, 562 |
| 16 | Kohle 2020 (39 GW) gegen heute in Betrieb (30 GW) | offen, harmlos (Folgearbeit) | Abgleich über die Kraftwerksnummer steht aus; Vorbehalt in `vintage`, Beschreibung, README |
| 17 | Ertragstexte für Berlin/Hamburg ungenau; alter US-Ertragscode ohne Tests | erledigt mit Rest | Modul `yields_us` gelöscht; Text für die Stadtstaaten offen, harmlos |
| 18 | Marktstammdatenregister ohne Fortsetzen des Downloads | offen, harmlos | README nennt es |
| 19 | Marktstammdatenregister: Codes nicht in der Erwartungsliste, Kernkraft ohne Schlüssel | offen, harmlos | `mastr.py:107–108` unverändert |
| 20 | Regeltexte „sonst Mischwald“, Kiel ohne Siedlungsfeld, Kacheln der Stufe 4 im Cache | offen, harmlos | `world.py:113`; Cache betrifft nur `data/` |
| 21 | Gold in der Kopfzeile ohne € | erledigt | Kopfzeile „4,22 Bio. €“ (`A1-deutschland.jpg`) |
| 22 | Landkreise wie ihre Kreisstadt benannt; Schreibweise Weiden; neue Felder nicht im zentralen check | erledigt mit Rest | Panel „Landkreis Celle · größter Ort: Celle“; Hex-Tooltip mit GISCO-Schreibung; check-Liste offen, harmlos |
| 23 | `growth.py` ohne Nutzer, Docstring des Tests | erledigt | Docstring `tests/test_growth_helper.py:1` berichtigt; `growth.py` bleibt laut Entscheidung; Docstring und Vertragssatz berichtigt in FIX (Punkt 8) |
| 24 | Länderenergie `or 0`, Stadtstaaten-Beschriftung | erledigt | Länderenergie aus Anlagen mit Koordinate je Land |
| 25 | Scheunen und Silos, Farben der Minikarte | offen, harmlos | Scheunen in `A1-grossstadt.jpg` sichtbar; Folgearbeit Kunst |
| 26 | Linsen: Bevölkerungsveränderung, Kennzeichen „u“, check liest globales Interim | offen, harmlos | siehe den Eintrag „Eurostat-Kennzeichen werden verworfen“ unten |
| 27 | Kartenrand | erledigt | Rand 160 km; Startansicht ohne harte Kante; herausgezoomt weicher Rand |
| 28 | Kennung „47900“, Unterschlüssel der Begriffe | erledigt | grep nach `47900` leer |
| 29 | Bündelschwellen, Profilschlüssel Öl/Biomasse, Icon Biomasse, Rand | erledigt | Vertrag Z. 104; Node-Test „Jeder Ressourcentyp hat ein eigenes Icon“ grün |
| 30 | `offshore_rings`, Länder ohne Offshore, Offshore-Icon | erledigt | Vertrag Z. 112; Länderhinweis „Windparks auf See gehören zu keinem Land“ |
| 31 | Kreisgrenzen 1:10 Mio. | erledigt | check: 0 von 400 Kreisen über ±10 % |
| 32 | Eurostat-Kennzeichen werden verworfen | offen (Folgearbeit); Hinweistext seit FIX | `core/eurostat.py:51` verwirft das Kennzeichen weiter; Hinweis in Ertragsbericht, Almanach, README (FIX Punkt 4), Mechanik bleibt Folgearbeit |
| 33 | Hafenklassen im Profil, `ports_unmapped`, englische Menütexte | erledigt | Ebenenmenü „Straßen, Bahn, Häfen und Flughäfen“ |
| 34 | WARN Leerstand | erledigt | check: 0 warn |
| 35 | Inselhäfen, Handelscode liest alte Felder | offen, harmlos | Helgoland, Amrum, Borkum „no_land_cell“; Handel abgeschaltet |
| 36 | fehlendes Jahr einer Linse nur NOTE | erledigt | `lenses.py:686` FAIL |
| 37 | Landeshauptstadt-Feld, „Oldenburg (Oldenburg)“ | erledigt | 15 Banner markiert, alle 16 Länder abgedeckt; Name „Oldenburg“ (im Langnamen bleibt der Zusatz) |
| 38 | Verbindungen mit Wasser-Ende | erledigt | check NOTE: Straßen 2, Bahn 4, als Brücke/Damm/Ufer |
| 39 | Sprungpunkt im Nachbarkreis, Schreibweise Weiden | offen, harmlos | heute 13 Kreise (nachgezählt) |
| 40 | Bannerfläche als Konstante, Ausweichlagen, Aachen am Rand | erledigt mit Rest | `PLATE_AREA` entfernt; Ausweichlagen wurden versucht und zurückgenommen, harmlos |
| 41 | fehlende Qualitätsangabe der Kreistabelle nur NOTE | erledigt | `counties.py:273` FAIL |
| 42 | Tooltip liest Stand aus dem Text, Kopfzeilenbreiten, „(Linse)“, Minuszeichen | erledigt mit Rest | Tooltip nutzt `vintage`; Kopfzeile 1280 ohne Überbreite (gemessen); Linsen mit „−“; „(Linse)“ bleibt, harmlos |
| 43 | Vertrag zu `state` gebündelter Symbole, knappe Schwellen, Kohle-Herkunft je Zeile | erledigt (FIX) | Länderpanel ohne Summenzeile, Stand je Energiezeile aus resources.json (FIX Punkt 3); Vertragssatz zu `item.state` ergänzt (FIX Punkt 8); knappe Schwellen unverändert, harmlos |

(„erledigt mit Rest“ ist oben bei „erledigt“ mitgezählt.)

## Herkunft, Lizenz und Namensnennungen

- `LICENSE` ist unverändert: `git diff main -- LICENSE | wc -l` ergibt `0`; die Datei beginnt mit „MIT License“ und
  nennt „Copyright (c) 2026 Andrej Karpathy“.
- `git grep -n "karpathy.ai" -- . ':!docs'` ergibt genau eine Zeile: `README.md:5`, die Herkunft.
- Das README ist neu und deutsch: was drin ist, Schnellstart, Größe und Dauer des ersten Laufs, Befehle, Aufbau,
  Quellentabelle mit Lizenzangabe, „Die Karte ehrlich lesen“ und „Was in diesem Abschnitt fehlt“.
- `sources.json` führt genau die 18 aktiven Quellen, keine abgeschaltete.
- Pflicht-Namensnennungen im Almanach (Text aller sieben Seiten aus dem Browser gelesen): ESA WorldCover mit CC BY
  4.0 und dem Pflichttext, GeoNames (CC BY 4.0), Marktstammdatenregister und Breitbandatlas mit Datenlizenz
  Deutschland – Namensnennung 2.0, Eurostat/GISCO mit © EuroGeographics, Open Power System Data mit Zitierhinweis,
  VGR der Länder, Zensus 2022, Natural Earth, OurAirports und UN/LOCODE kommen jeweils vor. Das README nennt sie
  ebenfalls.

**Für eine Veröffentlichung offen** (Entwurf §6.4: Lizenzprüfung je Datei nach A1): Als „nicht geprüft“ stehen die
Lizenzen von GISCO NUTS, GISCO Länder, GISCO Urban Audit, Eurostat-Metropolregionen und -Gemeindeliste, ETOPO1,
OurAirports, UN/LOCODE und Natural Earth (Häfen) sowie der Datenlizenztext von Open Power System Data; beim
Breitbandatlas ist die Prüfung der einzelnen Datei offen, bei der VGR der Länder gibt es nur einen Impressumssatz,
bei Eurostat ist CC BY 4.0 als Standard angenommen. Keine Lizenzangabe wurde in dieser Abnahme erneut geprüft.
Außerdem vor einer Veröffentlichung: echte Adresse statt `example.invalid` und `pipeline package` (das Vorschaubild ist
seit P12 ersetzt).

## Nicht belegt

- Bedienung nur mit der Tastatur über Pfeiltaste und „-“ hinaus (Tab-Reihenfolge, Fokus in Panels), Screenreader.
- Echte Telefone und Touch-Gesten; geprüft ist nur die emulierte Fenstergröße 390×844 in Chromium.
- Andere Browser als Chromium (Safari, Firefox).
- Der Volldownload des Marktstammdatenregisters (3,3 GB) in diesem Lauf; belegt sind nur Adresse, Größe und ein
  Range-Abruf.
- Ladezeiten und Speicherbedarf im Browser.
- `uv run python -m pipeline package` wurde nicht ausgeführt.
- Die Lizenztexte der Herausgeber.
- Die Abschnitte von `docs/DATA_CONTRACTS.md` wurden nicht Feld für Feld gegen die gebauten Dateien abgeglichen
  (der Vertrag kündigt das für die Abnahme an); `check` prüft die Pflichtfelder.

## Was als Nächstes käme

- **Zweiter Abschnitt:** Stadtansicht und Berater einschalten und übersetzen, samt der Kreistabelle `counties.json`
  (heute gebaut, aber ungenutzt), Bruttowertschöpfung je Branche.
- **Folgearbeiten aus A1:** Kohle-, Gas- und Ölkraftwerke über die Kraftwerksnummer der Bundesnetzagentur mit dem
  Betriebsstatus im Marktstammdatenregister abgleichen; ein Kartenzeichen für Landeshauptstädte; Eurostat-Kennzeichen
  („u“, „p“) im Leser mitführen und je Wert anzeigen (heute nur als Text, FIX Punkt 4); Scheunen und Silos durch
  passende Hofkunst ersetzen. (Die vier Punkte unter „Vor einem Merge zu beheben“ sind erledigt, P12.)
- **Vor einer Veröffentlichung:** Lizenzprüfung je Datei, echte Adresse, Paket (`pipeline package`; ein Vorschaubild
  gibt es seit P12).
- **Später:** Hochschulen, Wunder, Handel (dritter Abschnitt), Europa-Profil (vierter Abschnitt).

## Belegdateien in diesem Ordner

Prüflauf: `pipeline-all.log`, `pipeline-all.exit`, `check.log`, `tests.log`, `node-tests.log`, `A1-lauf-von-null.txt`,
`A1-lauf-von-null-all.log`, `A1-browser-konsole.log`, `A1-englisch-suche-roh.txt`, `A1-us-reste-suche.txt` und die
zehn Bilder `A1-*.jpg` (JPEG, Qualität 80). Nach dem Schlussreview: `FIX-tests.log`, `FIX-node-tests.log`,
`FIX-check.log`. Die Paket-Screenshots (`P*-*.png`) sind aus dem Arbeitsbaum entfernt und liegen
weiter in der Git-Historie; die Bilder der Sichtprüfung von FIX liegen nur im Scratchpad des Umsetzers.
