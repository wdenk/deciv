# euciv: Deutschland als Strategiekarte aus echten Daten

## Herkunft

euciv ist ein Fork von **usaciv** von Andrej Karpathy (https://karpathy.ai/usaciv, MIT-Lizenz, siehe `LICENSE`).
Der unveränderte Originalstand ist der erste Commit dieses Repositorys. Die Anpassung an Deutschland beschreibt
`docs/superpowers/specs/2026-11-26-deutschland-karte-design.md`.

Arbeitsname „euciv“. Die veröffentlichte Fassung liegt unter https://wdenk.github.io/deciv/ (GitHub Pages,
gebaut von `.github/workflows/pages.yml`). Wer eine eigene Kopie hostet, ändert diese Adresse in `web/index.html`,
`web/js/app/share.js` und `web/dev/trailer/storyboard.js`.

![Deutschland als Hex-Strategiekarte: Gelände, Bundesländer, Stadtbanner mit Einwohnerzahlen und Kraftwerkssymbole](docs/abnahme/a1/A1-deutschland.jpg)

Ein Visualisierer (kein Spiel), der das **reale** Deutschland wie eine rundenbasierte Strategiekarte zeichnet.
Das Hex-Gelände kommt aus Höhen- und Landbedeckungsdaten, die Städte tragen Ertragsbanner aus Bruttoinlandsprodukt
und Erwerbstätigenzahlen, die Ressourcen sind echte Kraftwerke. Jede Zahl lässt sich im **Almanach** der App auf
eine öffentliche Quelle zurückführen.

Die Seite ist statisch: ES-Module und Canvas 2D, ohne Framework, ohne npm und ohne Build-Schritt. Die Daten baut eine
kleine Python-Pipeline, die nur die Standardbibliothek nutzt, aus öffentlichen Downloads ohne Anmeldung und ohne
API-Schlüssel.

## Was drin ist (erster Abschnitt, „A1“)

- **Die Karte.** Ein Hex-Raster mit 8 km Radius in der flächentreuen Projektion EPSG:3035 (ETRS89-LAEA): 7.100
  Zellen, davon 2.152 deutsche Landfelder, 16 Bundesländer, 400 Kreise (NUTS 2024), Nachbarländer als Gelände ohne
  Daten, Flüsse, Seen, Nord- und Ostsee. Relief aus ETOPO1, Landbedeckung aus ESA WorldCover 2021.
- **Städte mit Erträgen.** 260 Banner: 68 Metropolregionen nach Eurostat und 192 Kreisbanner für die Kreise
  außerhalb davon (33 kreisfreie Städte, 159 Landkreise). Jeder Kreis gehört zu genau einer Stadt; die Einwohner
  aller Banner ergeben zusammen die Bundeszahl (83.577.140). Erträge: Nahrung, Produktion und Gold für Städte und
  Kreise; Wissenschaft und Kultur nur für Länder und Bund (siehe unten).
- **Länder und Bund.** Länderpanels mit Erträgen, Rängen, Wirtschaftszweigen und der Leistung der Kraftwerke mit
  veröffentlichter Koordinate; Kopfzeile mit den Bundeswerten und einem Ertragsbericht mit Ranglisten.
- **22 Linsen.** Bevölkerungsdichte, -veränderung, Anteil ab 65, Durchschnittsalter, Ausländeranteil, größte
  Konfession, BIP und verfügbares Einkommen je Einwohner, Arbeitslosenquote, Armutsgefährdung, tertiärer Abschluss,
  F&E-Ausgaben, Gigabit-Versorgung, Eigentümerquote, Nettokaltmiete, Leerstand, Übernachtungen, Lebenserwartung,
  Wald, Acker, Grünland, Bebauung. Jede Legende nennt ihre Auflösung (Hex, Kreis, NUTS-2-Region oder
  1-km-Zensusraster), ihr Datenjahr und ihre Vorbehalte.
- **Kraftwerke.** 11 Typen, 429 Symbole: Wind an Land, Wind auf See (auf ihren Wasserfeldern), Solar, Wasser,
  Pumpspeicher, Batteriespeicher, Biomasse, Geothermie aus dem Marktstammdatenregister; Kohle, Gas und Öl aus Open
  Power System Data (Stand 2020).
- **Verkehr.** Autobahnen und Fernstraßen, Bahnstrecken (Natural Earth 1:10 Mio.), 32 Seehäfen nach Güterumschlag
  und 22 Flughäfen nach Fluggästen, je als Ebene ein- und ausschaltbar.
- **Teilen und Bedienung.** Jede Ansicht hat einen Link (der URL-Hash hält sie fest), Teilen-Bilder (1600×900 PNG)
  werden im Browser gerechnet, Suche mit `/`, Hilfe mit `?`, eine Ansicht für schmale Bildschirme.
- **Kunstgalerie** unter `/dev/art.html` zum Arbeiten an der Geländekunst (Entwicklerseite, englisch).

**Abgeschaltet, nicht gelöscht:** Die Stadtansicht, die Berater (Advisors) sowie Bürger, Bezirke, Militär, Handel,
Katastrophen und Wunder des Originals stehen auf der Abschaltliste des Profils (`pipeline/core/profile.py`,
`disabled`). Ihr Code, ihre Tests (übersprungen) und ihre Vertragsabschnitte bleiben für spätere Abschnitte erhalten.
Ebenso bleiben die 26 US-Quellmodule unter `pipeline/sources/` liegen, werden aber nicht geladen.

## Schnellstart

Nötig ist nur [uv](https://docs.astral.sh/uv/); es holt eine passende Python-Version (3.11 oder neuer).

```bash
uv run python -m pipeline serve        # http://127.0.0.1:8765
```

Die gebauten Daten (`web/data/`, rund 1,9 MB) liegen im Repository, mehr braucht es zum Ansehen nicht. `web/` ist
eine eigenständige statische Seite.

### Daten selbst neu bauen

```bash
uv run python -m pipeline all          # laden (mit Zwischenspeicher) → verarbeiten → web/data/*.json bauen → prüfen
```

**Der erste Lauf ist groß.** Gemessen am 2026-11-26 in einem leeren Datenverzeichnis:

| Schritt | Dauer | Größe in `data/raw/` |
|---|---|---|
| Laden aller 17 Quellen außer dem Marktstammdatenregister | 170 s | 451 MB |
| Laden des Marktstammdatenregisters (Gesamtexport, eine ZIP-Datei) | rund 27 min (im Machbarkeitsversuch gemessen, in der Abnahme nicht wiederholt) | 3,3 GB |
| Verarbeiten, Bauen und Prüfen (`all` mit vollem Zwischenspeicher) | rund 4 min 40 s, davon 3,6 min für das Marktstammdatenregister | dazu 69 MB in `data/interim/` |

Zusammen also rund 3,8 GB Download und gut eine halbe Stunde. Der Download des Marktstammdatenregisters lässt sich
nicht fortsetzen: Bricht er ab, beginnt er von vorn. Spätere Läufe nutzen den Zwischenspeicher; mit `--offline`
greift die Pipeline nie auf das Netz zu.

## Befehle

```bash
uv run python -m pipeline list                        # Quellen und Builder (in Bau-Reihenfolge)
uv run python -m pipeline fetch [quelle …]            # Rohdateien laden (zwischengespeichert; --force lädt neu)
uv run python -m pipeline process [quelle …]          # Rohdaten → data/interim/<quelle>.json
uv run python -m pipeline build [builder …]           # Interims → web/data; aktuelle Builder werden übersprungen
uv run python -m pipeline build cities --deps         # …dazu die Builder, von denen `cities` abhängt
uv run python -m pipeline build --force               # alles neu bauen
uv run python -m pipeline check                       # web/data prüfen + Datenqualitätsbericht (Exit 1 bei FAIL)
uv run python -m pipeline all [--offline]             # fetch + process + build + check
uv run python -m pipeline serve [--port 8765]         # web/ ausliefern
uv run python -m pipeline package                     # euciv.zip: die Seite samt Quellcode
uv run python -m unittest discover -s tests           # Python-Tests
node --test web/tests/                                # Browser-Logik-Tests (Node, ohne Abhängigkeiten)
```

Alle Befehle nehmen `--profile de` (Standard; auch über `EUCIV_PROFILE`). Das Profil bündelt alles
Gebietsabhängige: Ausschnitt, Hex-Radius, Schwellen, Abschaltliste, Begriffe. Ein späteres Europa-Profil soll ein
zweites Profil werden, kein Umbau.

## Aufbau

```
pipeline/
  core/       gemeinsame Teile: Downloads mit Herkunftsnachweis (fetch.py), Source-Basisklasse, Projektion (geo.py,
              LAEA), Hex-Raster (hexgrid.py), Profil (profile.py), NUTS-Versionen (nuts.py), deutsche Zahlen
              (denum.py), XLSX- und TIFF-Leser, Eurostat-Zugriff
  sources/    ein Modul je Quelle: fetch() lädt Rohdateien, process() → data/interim/<id>.json
  build/      Builder, die die Quellen aufs Hex-Raster legen → web/data/*.json
  check.py    prüft web/data gegen docs/DATA_CONTRACTS.md und druckt einen Datenqualitätsbericht
tests/        unittest (nur Standardbibliothek)
web/
  js/         main.js (App-Gerüst), Kamera, Hex-Raster, render/ (Karte, Banner), render/art/ (alle Kunst),
              ui/ (Panels, Linsen, Almanach, Minikarte), app/ (App-API, Suche, Teilen, URL-Zustand),
              i18n.js und i18n/ (deutsche Texte), ext/ (Erweiterungen: Kartenebenen; Stadtansicht und Berater
              sind abgeschaltet)
  data/       die erzeugten JSON-Dateien, die der Browser lädt
  dev/        Kunstgalerie und Trailer-Werkzeug (Entwicklerseiten)
docs/         DATA_CONTRACTS.md (v3): die Form jeder Datei in web/data; abnahme/a1/: Abnahmebelege
```

Der Fluss ist immer **Quelle → Interim → Builder → web/data**. `catalog` schreibt `sources.json` aus den
Quellmodulen und den Download-Manifesten (Adresse, sha256, Größe und Datum jeder Datei): Das ist die Bibliographie
des Almanachs. `check` ist das Tor: Jede Zeile ist PASS, NOTE, WARN oder FAIL, ein FAIL beendet mit Exit 1.
Fehlende Werte bleiben `null`, nie 0.

## Datenquellen

Alle sind öffentlich und ohne Anmeldung abrufbar. Der Almanach (Kopfzeile, „Almanach“ → „Quellen“) nennt je Quelle
die genauen Dateien, Adressen, Prüfsummen, die Lizenzangabe und die Vorbehalte.

Die Spalte „Lizenz laut Quellmodul“ gibt wieder, was das jeweilige Quellmodul in `sources.json` schreibt. **Keine
dieser Angaben wurde in der Abnahme erneut geprüft.** Wo dort „nicht geprüft“ oder „Prüfung offen“ steht, ist die
Lizenz ungeklärt. Eine Lizenzprüfung je Datei ist vor jeder Veröffentlichung nötig (Entwurf §6.4) und steht aus.

| Quelle (Kennung) | Herausgeber | Verwendet für | Stand | Lizenz laut Quellmodul |
|---|---|---|---|---|
| GISCO NUTS 2024, 1:3 Mio. (`gisco_nuts`) | Eurostat GISCO | Länder- und Kreisgrenzen, Kreiszuordnung der Hexe | NUTS 2024 | GISCO-Nutzungsbedingungen, © EuroGeographics; **nicht geprüft** |
| GISCO Länder 2024, 1:3 Mio. (`gisco_countries`) | Eurostat GISCO | Land und Ausland, Nachbarländer | 2024 | wie oben; **nicht geprüft** |
| ETOPO1 über ERDDAP (`etopo`) | NOAA NCEI | Relief, Schummerung, Meerestiefe | ETOPO1, 1′ | gemeinfrei (Werk der US-Regierung); **nicht geprüft** |
| ESA WorldCover 2021 v200 (`worldcover`) | ESA, WorldCover-Konsortium | Landbedeckung, Bebauung | 2021 | CC BY 4.0, Namensnennung „© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium“ |
| Natural Earth 1:10m (`natural_earth`, `natural_earth_roads`) | Natural Earth | Flüsse, Seen, Straßen, Bahn | v5.1.2 | gemeinfrei |
| Eurostat-Regionalstatistik (`nuts_stats`) | Eurostat | Einwohner, Erwerbstätige, BIP, Fläche, Kreis- und NUTS-2-Linsen | Bevölkerung 1.1.2025, Erwerbstätige und BIP 2023 | CC BY 4.0 (Eurostat-Standard, auf der Datenseite nicht gesondert geprüft) |
| Metropolregionen (`eurostat_metro`) | Eurostat | Mitgliedskreise der Metropolregionen | NUTS 2016, auf 2024 übersetzt | **nicht geprüft** |
| Gemeinden LAU 2025 (`eurostat_lau`) | Eurostat | Gemeinden mit AGS und Einwohnern, Kreisschlüssel | LAU 2025, NUTS 2024 | **nicht geprüft** |
| Urban-Audit-Stadtpunkte (`gisco_urau`) | Eurostat GISCO | Stadtpunkte (Kontrolle) | URAU 2021 | **nicht geprüft** |
| GeoNames (`geonames`) | GeoNames | Ortskoordinaten der Banner | cities15000, Postleitzahlen DE | CC BY 4.0 |
| Zensus 2022, 1-km-Gitter (`zensus_grid`) | Statistische Ämter des Bundes und der Länder | Alter, Ausländeranteil, Konfession, Eigentümerquote, Miete, Leerstand | Stichtag 15.05.2022 | freie Nutzung mit Namensnennung („Quelle: Zensus 2022“) laut Zensus-Seite |
| Breitbandatlas (`breitband`) | Bundesnetzagentur / Bundesministerium für Digitales und Staatsmodernisierung | Gigabit-Versorgung je Kreis | Juni 2026 | Datenlizenz Deutschland – Namensnennung – 2.0 laut Impressum; **Prüfung der einzelnen Datei offen** |
| VGR der Länder, R2B3 (`vgrdl`) | Arbeitskreis Volkswirtschaftliche Gesamtrechnungen der Länder | verfügbares Einkommen je Einwohner | Berechnungsstand August 2025, Jahr 2024 | Verbreitung mit Quellenangabe gestattet (laut Impressum der Datei; keine förmliche Lizenz) |
| Marktstammdatenregister (`mastr`) | Bundesnetzagentur | Wind, Solar, Wasser, Pumpspeicher, Batterien, Biomasse, Geothermie; Bundessummen in Betrieb | Gesamtexport vom 2026-11-26 | Datenlizenz Deutschland – Namensnennung – 2.0 laut Download-Seite |
| Open Power System Data (`opsd`) | OPSD (Primärdaten: Bundesnetzagentur, Umweltbundesamt) | Kohle-, Gas- und Ölkraftwerke | 2020-10-01 (veraltet) | Zitierpflicht laut Datenpaket; **Lizenztext der Daten nicht geprüft** |
| Seehäfen (`ports_eu`) | Eurostat (`mar_go_aa`); UN/LOCODE; Natural Earth | Güterumschlag und Lage der Seehäfen | 2025 | Eurostat CC BY 4.0; **UN/LOCODE und Natural Earth hier nicht geprüft** |
| Flughäfen (`airports_eu`) | Eurostat (`avia_paoa`, `avia_gooa`); OurAirports | Fluggäste, Fracht, Lage | 2025 | Eurostat CC BY 4.0; **OurAirports nicht geprüft** |

Bei einem Neuabruf am 2026-11-26 lieferten alle Herausgeber außer dem Marktstammdatenregister (dort nur Adresse und
Teilabruf geprüft) Dateien mit denselben sha256-Prüfsummen wie der Stand, aus dem `web/data` gebaut ist.

## Die Karte ehrlich lesen

Die Karte ist zum Vergnügen gezeichnet, die Zahlen sind echt. Wo die Spielsprache aufhört:

- **Erträge sind Namen für echte Zahlen.** Gold ist das BIP (Eurostat, 2023). Nahrung ist die Zahl der
  Erwerbstätigen in Land- und Forstwirtschaft, Fischerei; Produktion die im Produzierenden Gewerbe und Bau. Gezählt
  wird **am Arbeitsort**, nicht am Wohnort: Kreisfreie Städte zählen ihre Einpendler mit, das Umland nicht. Eurostat
  rundet Erwerbstätige auf 10 Personen, Summen weichen daher um einige zehn Personen ab.
- **Vorläufig und wenig zuverlässig.** Bei Eurostat tragen die Erwerbstätigen und das BIP 2023 durchweg die
  Kennzeichnung „p“ (vorläufig), einzelne Arbeitslosenquoten die Kennzeichnung „u“ (geringe Zuverlässigkeit; 10
  Werte der Linse). Die Pipeline liest diese Kennzeichen noch nicht mit, die Karte zeigt sie deshalb nicht je Wert;
  Ertragsbericht und Almanach sagen es allgemein. Die Zahlen können sich bei einer späteren Ausgabe ändern.
- **Ein Banner einer Metropolregion zeigt die Region.** „Kiel 661 Tsd.“ sind die Einwohner der ganzen Metropolregion
  (Eurostat-Abgrenzung, mehrere Kreise) unter dem Namen ihres Kernorts, nicht die der Stadt Kiel; Tooltip, Panel und
  Almanach sagen es („Kiel (Metropolregion)“). Kreisbanner heißen dagegen nach dem Kreis.
- **Wissenschaft und Kultur gibt es nur für Länder und Bund.** Eurostat veröffentlicht die Branchen Information und
  Kommunikation, freiberufliche und wissenschaftliche Dienstleistungen sowie Kunst und Unterhaltung nicht für
  Kreise; der Versuch mit der Beschäftigtenstatistik der Bundesagentur für Arbeit ist gescheitert (dort nur
  zusammengefasste Gruppen je Kreis). Städte und Kreise zeigen deshalb „–“ und keinen Rang. Geschätzt wird nichts.
- **Nicht jede Linse hat Kreisauflösung.** Fünf Linsen (Arbeitslosigkeit, Armutsgefährdung, tertiärer Abschluss,
  F&E, Lebenserwartung) gibt es nur je NUTS-2-Region (Regierungsbezirk bzw. Land); alle Kreise einer Region tragen
  denselben Wert. Sechs Linsen sind aus dem 1-km-Raster des Zensus 2022 auf Kreise gemittelt; geheim gehaltene Zellen
  fehlen, und ein Kreis, in dem weniger als die Hälfte der Einwohner in Zellen mit Wert lebt, bleibt leer
  (Ausländeranteil: 14 Kreise, Leerstand: 28 Kreise). Jede Legende sagt das.
- **38 Kreise haben kein eigenes Hex.** Ein Hex misst rund 166 km²; kleine kreisfreie Städte wie Herne, Offenbach
  oder Speyer (zusammen 3,9 Mio. Einwohner) liegen ganz in Hexen, die überwiegend zu Nachbarkreisen gehören. Ihre
  Werte gehen in der Hex-Färbung nur verdünnt ein; ihr Banner und ihr Panel sind über die Suche erreichbar.
- **Wald heißt Baumbedeckung.** WorldCover unterscheidet Laub- und Nadelwald nicht; ein Hex wird nur dann Wald, wenn
  seine Baumbedeckung größer ist als Acker und Grünland zusammen. Grünland ist WorldCover „Grasland“, in Deutschland
  überwiegend Wiesen und Weiden.
- **Kohle, Gas und Öl haben den Stand 2020.** Das Marktstammdatenregister veröffentlicht für Großkraftwerke dieser
  Brennstoffe keine Koordinaten; ihre Symbole kommen aus Open Power System Data (2020-10-01). Seither stillgelegte
  Blöcke können noch erscheinen, neuere fehlen: Die Karte zeigt rund 39 GW Kohle mit Koordinate, in Betrieb sind laut
  Marktstammdatenregister heute rund 30 GW. Die Länderpanels zählen nur Anlagen mit veröffentlichter Koordinate, nicht
  den ganzen Bestand (Solar: 42 GW mit Koordinate von 118 GW in Betrieb).
- **Häfen und Flughäfen.** Nur Seehäfen mit Umschlag bei Eurostat; Binnenhäfen wie Duisburg fehlen. 20 Seehäfen ohne
  Koordinate oder ohne Landfeld (darunter Lübeck) erscheinen nicht auf der Karte, sind aber in `infrastructure.json`
  aufgeführt.
- **Lagen sind schematisch.** Ein Hex zeigt das Gelände, das es überdeckt; Straßen und Bahnen sind generalisiert.
  Fehlende Daten bleiben fehlend (`null`, nie 0).

**Was in diesem Abschnitt fehlt:** Stadtansicht, Berater, Bürger und Bezirke (die Kreistabelle `counties.json` wird
gebaut, aber von der App noch nicht geladen), Hochschulen, Wunder, Handel, Militär, Katastrophen, Wachstum über die
Zeit, eine englische Fassung, ein Europa-Profil und eine Veröffentlichung.

## Lizenz und Namensnennung

Der Code steht unter der MIT-Lizenz (siehe [LICENSE](LICENSE), Copyright (c) 2026 Andrej Karpathy, unverändert aus
dem Original). Die Lizenz gilt nur für den Code, nicht für die Daten. Für die Daten gelten die Bedingungen der
Herausgeber in der Tabelle oben; Pflicht-Namensnennungen (ESA WorldCover, GeoNames, Marktstammdatenregister und
Breitbandatlas nach Datenlizenz Deutschland – Namensnennung 2.0, Eurostat/GISCO mit © EuroGeographics, OPSD, VGR der
Länder, Zensus 2022, Natural Earth, OurAirports, UN/LOCODE) stehen im Almanach bei jeder Quelle. Wer Daten
weitergibt, behält diese Nennungen bei.

Das Aussehen ist von rundenbasierten 4X-Strategiespielen inspiriert, jedes Zeichen, Symbol und jede Textur ist aber
eigen und im Code gezeichnet. Das Projekt steht in keiner Verbindung zu einem Spielehersteller.
