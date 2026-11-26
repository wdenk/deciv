# euciv: Deutschland als Strategiekarte (Entwurf, Abschnitt A1)

Stand 2026-11-26. Status: **vom Auftraggeber freigegeben am 2026-11-26**; die offenen Fragen aus §12 sind beantwortet. Umsetzungsplan: [`docs/superpowers/plans/2026-11-26-a1/00-uebersicht.md`](../plans/2026-11-26-a1/00-uebersicht.md). Arbeitsname „euciv“ (umbenennbar).

**Kennzeichnung im ganzen Dokument**

| Marke | Bedeutung |
|---|---|
| **[AG]** | vom Auftraggeber entschieden |
| **[F n]** | Festlegung des Orchestrators Nr. n, vom Auftraggeber korrigierbar |
| **[S]** | Entscheidung beim Schreiben dieses Dokuments, vom Auftraggeber korrigierbar |
| **[V]** | verifiziert: per Abruf geprüft, Beleg verlinkt |
| **[A]** | Annahme, nicht geprüft |

**Belege (nicht abgeschrieben, nur verlinkt)**

- Quellenrecherche: [`docs/research/datenquellen.md`](../../research/datenquellen.md), im Folgenden „R §n“.
- Code-Analyse mit Datei:Zeile-Belegen: [`docs/research/portierungsanalyse.md`](../../research/portierungsanalyse.md), im Folgenden „P §n“. Zeilenangaben beziehen sich auf den Originalcode.
- Originalcode, nur lesen: `…/scratchpad/usaciv/usaciv`, vor allem `README.md` und `docs/DATA_CONTRACTS.md` (v2).
- **Prüfabruf beim Schreiben, 2026-11-26.** Eurostat-API `…/statistics/1.0/data/<Tabelle>?format=JSON&geo=…`:
  - Tabellen `nama_10r_3empers`, `nama_10r_3gva` und `nama_10r_3gdp`
  - Regionen DEG0F, DEG0Q, DE300, DE111, DE212, DE501, DE600, DEA11, DE71, FR101 und AT130
  - dazu die GISCO-NUTS-3-Dateien 2021 und 2024 und die Metro-Datei aus dem Recherche-Cache
  - Rohdaten unter `…/scratchpad/checks/`. Der Ordner ist flüchtig, die Abfragen lassen sich aber wiederholen.
  - Ergebnisse stehen in §6.3 und §6.5.

---

## 1. Intent

Der Auftraggeber will „dasselbe wie karpathy.ai/usaciv für Deutschland“ **[AG]**. Deutschland ist der erste Schritt, danach folgt Europa **[AG]**. Ein weiteres Warum hat er nicht genannt.

## 2. Ziele, Nicht-Ziele, Anti-Ziele

**Ziele von A1**
- Deutschland als bemalte Hex-Strategiekarte wie usaciv: echte Daten, Herkunft jeder Zahl im Almanach.
- Datenbasis: europäisches Rückgrat (Eurostat/NUTS, europaweite Geodaten) plus nationale Anreicherung für Deutschland **[AG]**.
- Deutsche Oberfläche und deutsche Zahlenformate **[AG]**.
- Europa (A4) wird später ein zweites Profil, kein Umbau **[F 2]**.

**Nicht-Ziele von A1** **[F 14]**
- Europa-Daten
- Englisch
- Trailer-Werkzeug
- Deploy/Hosting
- Militär, Katastrophen, Handel, Wunder
- pixelgenaue Übernahme US-spezifischer Geländekunst: Tafelberge und Kreisbewässerung werden abgeschaltet, nicht neu gemalt

**Anti-Ziele** **[F 14]**
- geschätzte Zahlen ohne Kennzeichnung
- Quellen, die eine Anmeldung oder einen API-Schlüssel brauchen
- ein Fork, der Europa später einen Umbau kostet

## 3. Randbedingungen

- **Aus dem Original unverändert übernommen [F 11]:**
  - nur die Python-Standardbibliothek
  - kein npm, kein Build-Schritt
  - Fluss source → interim → builder → web/data
  - „fehlend bleibt null, nie 0“
  - Almanach mit Herkunft jeder Datei
  - `check` als Tor (FAIL heißt Exit 1)
- **Regeln des Auftraggebers [AG]:**
  - Daten mit Dezimalkomma werden explizit geparst.
  - Nichts gilt als geprüft ohne einen Beleg aus demselben Schritt (Testlauf, Screenshot im Browser).
- **Projektform [F 12]:**
  - Eigenes Git-Repository in `/Users/jol/workspace/civ-eu`.
  - Der erste Commit ist der unveränderte Originalstand.
  - MIT-Lizenz und Urheberhinweis von Andrej Karpathy bleiben (`LICENSE`: „Copyright (c) 2026 Andrej Karpathy“). Das README nennt die Herkunft.
  - Alle Adressen `karpathy.ai/usaciv` werden ersetzt. Fundstellen [V, grep]:
    - `README.md:3–4, 84–86`
    - `web/index.html:10–25`
    - `web/js/app/share.js:7`
    - `web/dev/trailer/storyboard.js:8`
  - **Platzhalter [S]:** `https://example.invalid/euciv/`. Die Domain `.invalid` kann nie auflösen.
- **Arbeitsweise [AG]:** Die Umsetzung läuft über Untersessions. Die Hauptsession orchestriert. Die Arbeitspakete (§8) sind darauf geschnitten.
- **Flüchtiges Original [A]:** Die einzige Kopie des Originals liegt im Scratchpad. Paket P0 muss es zuerst sichern.

## 4. Approaches

| | Ansatz | Abwägung | Ergebnis |
|---|---|---|---|
| A | **Nur Eurostat/GISCO** | Eine Quellfamilie, sofort europafähig. Aber: Fast alle Sozialkennzahlen gibt es nur auf NUTS 2 (R §4). Science und Culture fehlen auf Kreisebene für Deutschland ganz ([V], §6.5). Die Karte wäre bei 8 km in Deutschland dünn. | nicht gewählt |
| B | **Europäisches Rückgrat + nationale Anreicherung** | Geometrie, Kennungen, Erträge und Basiszahlen kommen europaweit einheitlich, Europa kostet nur ein Profil. Deutschland bekommt dazu Kreis- und Rasterdaten: Zensus 2022, Breitbandatlas, VGR der Länder. Preis: zwei Quellfamilien, Versionsabgleich der NUTS-Codes, je Linse eine sichtbare Auflösungsangabe. | **gewählt vom Auftraggeber [AG]** |
| C | **Erst rein deutsch** (VG250, AGS, Regionalstatistik, INKAR) | Reichste Kreisdaten. Aber: Regionalstatistik braucht seit 2025 eine Registrierung (R §3.1, Anti-Ziel). INKAR hat einen Nutzungsvorbehalt „nicht kommerziell“ (R §3.2). Europa bräuchte danach neue Kennungen, Grenzen und Quellen, also einen Umbau. | verworfen |

## 5. Abschnitte **[F 1]**

Begründung: A1 soll schnell eine vollständige, geprüfte Karte liefern. Die Teile, die an US-Spalten und ~1.450 Texten hängen (P §4.1, §5), kommen später.

- **A1 (dieses Dokument, vollständig):**
  - Karte (`world`), Länder, Kreise
  - Städte mit Erträgen
  - Linsen, Infrastruktur, Kraftwerke
  - Almanach, `check`
  - Stadtansicht, Advisors und alle späteren Module werden über eine **Abschaltliste** deaktiviert, nicht gelöscht.
- **A2:** Stadtansicht, Advisors und deren Übersetzung.
- **A3:** Hochschulen, Wunder, Handel und alles andere, was eine Quelle hat.
- **A4:** Europa-Profil.

A2 bis A4 stehen nur als Ausblick in §10.

---

## 6. Architektur von A1

### 6.1 Profil statt Fork **[F 2]**

Begründung: Fast alle Schwellen hängen an der Zellgröße oder an US-Größen (P §1.15). Bündelt man sie, sind Deutschland und Europa zwei Konfigurationen.

**Profilmodul**
- Neues Modul `pipeline/core/profile.py`. Es gibt die Profile `de` und später `eu`.
- Auswahl per Umgebungsvariable oder Option `--profile`, Standard `de` **[S]**.
- Alle gebietsabhängigen Konstanten werden aus dem Profil gelesen, auch die, die heute in Builder-Modulen stehen.

**Ein Profil an zwei Stellen [S]**
- Die Pipeline schreibt den web-relevanten Teil des Profils als `world.json.profile`.
- Das Web liest es von dort. Es gibt also keine zweite Liste im JS.
- Begründung: Die Kerndateien sind geladen, bevor Erweiterungen laufen (DATA_CONTRACTS v2, „Browser extension API“). Eine zweite Liste im JS könnte auseinanderlaufen.

| Parameter | ersetzt (Beleg) | `de` | `eu` (A4, vorläufig) |
|---|---|---|---|
| Ausschnitt / Gebietsfilter | `world.py:21` `CONUS_EXCLUDE`, `check.py:36` | NUTS-Codes mit Präfix `DE` | EU/EFTA ohne Gebiete in äußerster Randlage (FRY, ES7, PT2, PT3) |
| Hex-Radius | `world.py:19` | 8 km | 25 km |
| Rand | `world.py:20` (200 km) | kalibrieren, Startwert 8·R | 200 km |
| Kartenprojektion | `geo.py:86–87` | EPSG:3035 | EPSG:3035 |
| ETOPO-Fenster / STRIDE | `etopo.py:7–8` | Breite 45–57, Länge 2–18 **[S]**; STRIDE 1 | Europa; STRIDE 5 |
| Raster-Stichprobenabstand | `world.py:93, 447` (2 km) | R/12 ≈ 0,67 km | R/12 |
| Reliefschwellen, Talboden | `world.py:49–54, 96–113` | neu kalibrieren (§6.14) | Original 85/260 m als Start |
| Stadt-Schwelle (Anteil bebaut) | `world.py:60` | kalibrieren auf WorldCover 50 | ebenso |
| Küstentiefe | `world.py:29–30` (−200 m) | Startwert −50 m (P §1.3) | kalibrieren |
| Flussrang, Vereinfachung | `world.py:480, 493` | kalibrieren; Vereinfachung R/4 | Original |
| Labelgrößen | `states.py:29` (14/110 km) | 0,56·R bis 4,4·R | ebenso |
| Kraftwerksschwellen | `resources.py:34–35, 40` | §6.8 | neu |
| Städtemodus | `cities.py:210–264` | Metropolregionen + Kreisbanner | nur Metropolregionen [F 5] |
| aktive Quellen/Builder, Abschaltliste | `build/__init__.py:20–26`, `sources/__init__.py:15–30` | §6.12 | eigene Liste |
| aktive Linsen | `lenses.py:68–206` | §6.9 | europaweite Teilmenge |
| Kamera, LOD, Stadt- und Bannerschwellen (Web) | `camera.js:19–20`, `main.js:312/443/489`, `city.js:51–98`, `banners.js:561–586` | §6.12 | eigene Werte |
| Begriffe (Web) | `i18n` `TERMS` (P §4.2) | Bundesland, Kreis, Metropolregion | Region, Kreis/Region, Metropolregion |
| Kunst-Schalter | `terrain.js:375–433` | US-Regionen aus | US-Regionen aus |

### 6.2 Projektion **[F 3]**

EPSG:3035 (ETRS89-LAEA Europe, flächentreu). Begründung: Sie ist der Standard bei Eurostat, GISCO und EEA. Das Zensus-Gitter liegt nativ darin (R §3.2). Sie gilt für Deutschland und Europa gleich (P §1.1).

- **Formeln:** ellipsoidisch (GRS80), Vorwärts- und Rückwärtsrechnung, in `geo.py` als Klasse `LAEA`.
- **Parameter:** lat0 52°, lon0 10°, Rechts 4 321 000 m, Hoch 3 210 000 m **[A: aus dem EPSG-Register, in P1 gegen die Quelle zu prüfen]**.
- **Test:** Hin- und Rückrechnung eines Punkts gegen das Beispiel der EPSG Guidance Note 7-2. Der Builder muss Quelle und Sollwerte selbst nachlesen.
- **`MapProjection`** bekommt `kind` und `params`. `to_dict()` gibt beide aus (P §1.1, `geo.py:97–98`).
- **world.json:** Kartenkoordinaten bleiben in km, Ursprung oben links, y nach unten. Dazu kommt das Objekt `projection` (`kind: "laea"`, `epsg: 3035`, Verschiebung).
- **Zensus-Koordinaten:** `x_mp_1km`/`y_mp_1km` sind damit nur eine Verschiebung und Skalierung.

### 6.3 Gebietseinheiten und NUTS-Version

- **Ebenen [F 4]:**
  - Ebene 1 = NUTS 1 (16 Länder), Ebene 3 = NUTS 3 (Kreise).
  - Kennungen sind NUTS-Zeichenketten.
  - Begründung: Dieselben Kennungen tragen später Europa.
- **Feldnamen [S, nach P §2.5]:** Die JSON-Feldnamen `fips`, `geoid` und `cbsa` bleiben in A1 und werden in DATA_CONTRACTS v3 umgedeutet (§6.13). Sie kommen 37-mal im Web und 114-mal in Pipeline und check vor. Umbenennen kostet A1 nur Risiko.
- **Kürzel der Länder:** ISO 3166-2, also BW, BY, BE, BB, HB, HH, HE, MV, NI, NW, RP, SL, SN, ST, SH, TH, in der NUTS-Reihenfolge DE1…DEG. Die Zuordnung steht als feste Tabelle mit Test in P2. Grund: `render/map.js:597` deutet Texte mit höchstens 3 Zeichen als Kürzel (P §3.4).

**Kanonische NUTS-Version: NUTS 2024, nicht 2021**

Das korrigiert [F 4]. Prüfung beim Schreiben [V]:
- **Eurostat-Regionalkonten (Erträge):** `nama_10r_3empers`, `nama_10r_3gdp` und `nama_10r_3gva` haben für DEG0F (Code 2021) **keine Werte**. Für DEG0Q (Code 2024) haben sie Werte 2019–2023. Die Recherche fand dasselbe für BIP (R §4).
- **Erträge ließen sich also nur mit NUTS 2024 füllen.** Mit 2021 als Kanon wären die Werte von 7 Thüringer Kreisen null. Der Wert des Zusammenschlusses DEG0R ließe sich nicht ohne Schätzung auf Eisenach und Wartburgkreis zurückteilen.
- **GISCO NUTS 3:** 2024 hat 400 deutsche Regionen, 2021 hat 401. Thüringen 2021→2024 nach den Namen in den GISCO-Dateien:

  | NUTS 2021 | NUTS 2024 | Kreis |
  |---|---|---|
  | DEG04 | DEG0S | Suhl |
  | DEG0B | DEG0Q | Schmalkalden-Meiningen |
  | DEG0F | DEG0T | Ilm-Kreis |
  | DEG0H | DEG0V | Sonneberg |
  | DEG0I | DEG0U | Saalfeld-Rudolstadt |
  | DEG0N + DEG0P | DEG0R | Eisenach + Wartburgkreis |

- **LAU↔NUTS-Brücke** (AGS → NUTS 3): Sie liegt in NUTS 2024 vor (R §3.2).
- **Metro-Datei:** Sie steht auf dem Stand 2016, der für Deutschland 2021 entspricht. Gegen 2024 fehlt nur **eine** Zeile: DEG0F in der Metro DE032M Erfurt [V, Datei geparst]. Die anderen Thüringer Mitglieder dieser Metro (DEG01, DEG0C, DEG0D) sind unverändert.
- **Ergebnis:** Mit NUTS 2024 braucht A1 nur die kleine Übersetzungstabelle oben `core/nuts.py`. Sie wird nur auf **Kennungen** angewandt (Metro-Mitgliedschaft, Quellen mit 2021-Codes wie `URAU NUTS3_2021`), nie auf Werte.
- **Grenzen der Tabelle [A]:** Dass die fünf Umcodierungen flächengleich sind, ist nicht geprüft. NUTS vergibt neue Codes auch bei Grenzänderungen. Eine Quelle, die Werte nur unter 2021-Codes liefert, ergibt für diese 7 Kreise null.
- NUTS 2027 ist angekündigt (R §9.3) und wird dann ein weiterer Tabelleneintrag.

### 6.4 Quellen von A1

Status nach R. „vom AG verifiziert“ heißt: in der Aufgabenstellung als HTTP 200/206 übernommen. Lizenzangaben sind, wo nicht anders vermerkt, **ungeprüft** (R §9.12).

**Lizenzprüfung vor Veröffentlichung [S]:** Vor jeder Veröffentlichung, also nach A1, wird die Lizenz je Datei geprüft. A1 bleibt lokal.

| Interim (Vorschlag) | Inhalt | URL / Datei | Status | Ersetzt |
|---|---|---|---|---|
| `gisco_nuts` | NUTS 1 und 3, 2024, 1:10 Mio. | `https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/NUTS_RG_10M_2024_4326_LEVL_{1,3}.geojson` | Dateinamen vom AG verifiziert, Felder [V] (R §0 Z. 1); das Pfadmuster ist **[A]** | `census_boundaries` |
| `gisco_countries` | Nachbarländer, Ausland = −2 | `…/distribution/v2/countries/geojson/CNTR_RG_10M_2024_4326.geojson` | vom AG verifiziert; Pfadmuster [A] | NE-Länder in `natural_earth` |
| `etopo` | Höhen | ERDDAP `etopo180.csv` wie `etopo.py:9–12`, Fenster und STRIDE aus dem Profil | vom AG verifiziert; STRIDE 1 ungeprüft | gleich |
| `natural_earth` | Flüsse, Seen 1:10 Mio. (+ `*_europe`) | GitHub `nvkelso/natural-earth-vector`, angeheftetes Tag wie `natural_earth.py:6` | 50m vom AG verifiziert; **10m-Flüsse/-Seen ungeprüft** | gleich |
| `worldcover` | Landbedeckung | `https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_<KACHEL>_Map.tif` | [V] Struktur (R §1.2); Georeferenz und Lizenz ungeprüft → M1 | `nlcd` |
| `nuts_stats` | Bevölkerung (`demo_r_pjanaggr3`), Erwerbstätige (`nama_10r_3empers`), BIP (`nama_10r_3gdp`), Fläche (`reg_area3`), Dichte, Bevölkerungsänderung, NUTS-2-Linsentabellen (§6.9) | Eurostat-API; bei HTTP 413 Bulk-TSV `…/sdmx/2.1/data/<CODE>?format=TSV&compressed=true` (R §4) | [V] | `acs_1yr`, `acs_5yr`, `bea_gdp`, `pep_population` |
| `eurostat_metro` | NUTS 3 → Metropolregion | `https://ec.europa.eu/eurostat/documents/4313761/4311719/Metro-regions-NUTS-2016.xlsx` | [V] (R §2) | `cbsa_delineation` |
| `eurostat_lau` | Gemeinden mit AGS, Einwohnern, NUTS 3 (2024) | `EU-27-LAU-2025-NUTS-2024.xlsx` (vollständige URL in R §3.2) | [V] | Teil von `census_gazetteer` |
| `geonames` | Ortskoordinaten | `cities15000.zip` (vom AG verifiziert); `DE.zip` [V]; `cities1000.zip` [A] | s. links | Teil von `census_gazetteer` |
| `gisco_urau` | Stadtpunkte (Kontrolle) | `URAU_LB_2021_4326.geojson` (R §6) | [V] | – |
| `zensus_grid` | Zensus 2022, 1-km-Raster | `https://www.destatis.de/static/DE/zensus/gitterdaten/<Thema>.zip` | [V] 4 Themen geöffnet, 4 nur per HEAD (R §3.2); Lizenz „freie Nutzung mit Namensnennung“ lt. Seite | Teil von `acs_5yr` |
| `breitband` | Breitbandatlas, Kreise | `https://data.bundesnetzagentur.de/…/Breitbandatlas/Downloads/bba_06_2026.xlsx` | [V] Abruf und Blätter; Lizenz ungeprüft | ACS B28002 |
| `vgrdl` | verfügbares Einkommen je Kreis | `https://www.statistikportal.de/sites/default/files/2026-11/vgrdl_r2b3_bs2025.xlsx` | Abruf [V]; **Tabellenköpfe nicht ausgewertet** | ACS B19013 |
| `ba_beschaeftigte` | SV-Beschäftigte nach WZ-Abschnitt je Kreis | **unbekannt** → M3 | ungeprüft | ACS C24030 (Science, Culture) |
| `mastr` | Kraftwerke | `download.marktstammdatenregister.de` → M2 | ungeprüft | `eia_860m` |
| `opsd`, `wri_gppd` | Kraftwerke (Rückfall) | OPSD `conventional_power_plants_DE.csv` (Stand 2020-10-01); WRI GPPD v1.3 (R §5) | [V] | ebenso |
| `natural_earth_roads` | Straßen, Bahn 1:10 Mio. | wie im Original | [V] | gleich |
| `ports_eu` | Seehäfen: Umschlag + Koordinaten | Eurostat `mar_go_aa` (Bulk); UN/LOCODE (GitHub `datasets/un-locode`); NE `ne_10m_ports` | [V] (R §7) | `usace_ports` |
| `airports_eu` | Flughäfen: Fluggäste, Fracht, Koordinaten | Eurostat `avia_paoa` (vom AG verifiziert), `avia_gooa` [V]; OurAirports `airports.csv` [V] | s. links | `faa_airports` |

**Nicht verwendet**
- INKAR, wegen des Vorbehalts „nicht kommerziell“ **[F 9]**
- Regionalstatistik, weil sie eine Registrierung braucht **[F 9]**
- BNetzA-Kraftwerksliste, weil sie keine Koordinaten hat (R §5)
- Corine über EEA, weil die Hosts nicht erreichbar waren (R §1.1)

### 6.5 Erträge, ohne Schätzung **[F 6, korrigiert]**

Ein Ertrag ist ein Name für eine echte Zahl (README „Reading the map honestly“). Es gibt kein Herunterrechnen mit geschätzten Anteilen.

**Prüfung beim Schreiben [V]**

`nama_10r_3empers` und `nama_10r_3gva` führen die Gruppen TOTAL, A, B-E, C, F, G-J, G-I, J, K-N, K, L, M_N, O-U, O-Q, R-U. **Für deutsche NUTS-3-Kreise sind aber nur A, B-E, C, F, G-J, K-N und O-U belegt.**
- Geprüft für Stuttgart, München, Bremen, Düsseldorf, Schmalkalden-Meiningen und Wien, Jahr 2023.
- J, M_N und R-U fehlen.
- Vollständig sind nur die Stadtstaaten (DE300, bei Erwerbstätigen auch DE600) und NUTS 2 (DE71).
- Erwerbstätige nach Branchen gibt es bis 2023. 2024 hat nur einen Wert.
- **Folge:** Science = J + M_N und Culture = R-U aus [F 6] sind auf Kreisebene in Deutschland **nicht vorhanden**.

**Ertragsdefinitionen**

| Ertrag | Definition | Quelle, Jahr | Status |
|---|---|---|---|
| Food | Erwerbstätige A (Land- und Forstwirtschaft, Fischerei) | `nama_10r_3empers` EMP, 2023 | [V] je Kreis vorhanden |
| Production | Erwerbstätige B-E + F („Produzierendes Gewerbe“ inkl. Energie und Wasser) | ebenso | [V] |
| Gold | BIP zu Marktpreisen, Mio. € × 10⁶ | `nama_10r_3gdp` MIO_EUR, 2023 | [V] |
| Science | **J + M** (Information/Kommunikation + freiberufliche, wissenschaftliche, technische Dienstleistungen), SV-Beschäftigte am Arbeitsort | `ba_beschaeftigte` (M3) | **ungeprüft** |
| Culture | **R** (Kunst, Unterhaltung, Erholung), SV-Beschäftigte | `ba_beschaeftigte` (M3) | **ungeprüft** |

**Science und Culture: Plan und Rückfall [Korrektur, S]**
- **Plan:** Beide kommen auf **allen** Ebenen (Kreis, Stadt, Land, Bund) aus derselben BA-Quelle. Kreise werden summiert, damit die Ebenen vergleichbar bleiben. Das trifft die Originaldefinition (ACS „professional“ + „information“, „arts“) genauer als M_N und R-U.
  - Abweichung: Es sind SV-Beschäftigte, also ohne Selbständige und Beamte. Die Beschreibung sagt das.
- **Rückfall, wenn M3 scheitert:**
  - Science und Culture sind für Kreise und Städte **null**.
  - Länder und Bund zeigen J + M_N bzw. R-U aus den Eurostat-Zeilen NUTS 1/0, die vollständig sind.
  - Die Beschreibung sagt beides offen.
- Ob SV-Beschäftigte als Basis akzeptabel sind, ist eine offene Frage an den Auftraggeber (§12).
- **Teilweise Abdeckung [S]:**
  - Ein Kreis mit geheim gehaltenem J, M oder R hat für diesen Ertrag den Wert null. Es gibt keine Ergänzung durch Schätzung.
  - Eine Stadt ist null, sobald einer ihrer Mitgliedskreise null ist. Das ist die Regel des Originals (`yields.py:147–148`).
  - check meldet als NOTE, wie viele Kreise und Städte diesen Ertrag haben.
  - Länder und Bund nehmen die BA-Zeilen ihrer eigenen Ebene. So bleibt die Definition auf allen Ebenen gleich.
  - Wann die Lücken so groß sind, dass M3 als gescheitert gilt, steht in §7.
- **Bezugsgröße im Web [S]:**
  - Die BA-Erträge haben einen eigenen Nenner. Jede Ebene bekommt dazu das Feld `sv_employed` (SV-Beschäftigte insgesamt, Vertrag v3).
  - Anteile und Spezialisierung von Science und Culture in `ui/yieldReport.js` teilen durch `sv_employed`, nicht durch `employed`.
  - `nation.yields[].industries` ist für diese zwei Erträge leer. Die Aufschlüsselung im Report zeigt dann stattdessen die Abschnitte J, M bzw. R mit Quellenhinweis. Sie zeigt keine Eurostat-Sammelgruppen.

**Weitere Regeln**
- **Ebenen:** Städte sind die Summe ihrer Mitgliedskreise, exakt wie `sum_counties` (`yields.py:287–327`). Länder und Bund nehmen die Eurostat-Zeilen NUTS 1/0 **[S]**.
- **Unterdrückte Werte:** Sie werden nur über exakte Identitäten ergänzt, und nur wenn genau ein Glied fehlt. Beispiel: B-E = TOTAL − A − F − G-J − K-N − O-U. Ein so ergänzter Wert heißt `abgeleitet`.
  - Das Verfahren aus `yields.py:173–191` wird mit NACE-Identitäten wiederverwendet.
  - Die proportionale Verteilung (`APPORTION_ORDER`) entfällt **[S]**.
  - Bleibt ein Glied unbekannt, ist der Ertrag null (`yields.py:147–148`).
- **`jobs` bleibt eine Partition (P §2.4) [S]:**

  | Schlüssel | NACE |
  |---|---|
  | `agriculture` | A |
  | `manufacturing` | C |
  | `industry_other` | B-E − C |
  | `construction` | F |
  | `trade_transport_ict` | G-J |
  | `finance_business` | K-N |
  | `public_other` | O-U |

  - Die Summe ist TOTAL.
  - `agriculture` und `manufacturing` behalten ihre Namen, damit `ui/yieldReport.js:23–24` gültig bleibt.
  - `arts` und `government` müssen im Web angepasst werden (P §2.3).
- **Wohn- und Arbeitsort:** Die Eurostat-Werte zählen am Arbeitsort, ACS zählte am Wohnort. Die Ertrags- und Linsentexte sagen das, besonders bei kreisfreien Städten.
- **Jahre:** Bevölkerung 1.1.2025, Erwerbstätige und BIP 2023. Die Verträge bekommen `employment_year` neben `gdp_year` **[S]**.
- **Geldeinheit:** `unit: "eur"` statt `usd` (`check.py:49, 474`).
- **`gdp_by_industry`:** In A1 null. Die Bruttowertschöpfung kommt mit der Stadtansicht in A2 **[S]**.
- **Wachstum:** `growth` und `growth_years` sind in A1 null (`pep=None` ist zulässig, P §1.6). Nachrüstbar über `demo_r_pjanaggr3` **[S]**.
- **Medianfelder:** `median_income`, `median_rent`, `home_value`, `unemployment` und `rent_burden` sind für Städte in A1 null. Der Vertrag erlaubt das. Das Web muss null als „—“ zeigen.

### 6.6 Städte **[F 5]**

Begründung: Deutschland hat 69 Eurostat-Metropolregionen mit 209 Kreisen [V, R §2]. Bei 8 km wirkt die Karte zwischen ihnen sonst leer (P §7.2 Risiko 3).

- **Metropolregionen:** Jede bekommt ein Stadtbanner.
  - `id` = Metro-Code (z. B. `DE032M`), `metro: true`.
  - Mitglieder sind die NUTS-3-Kreise aus der Metro-Datei, umgeschrieben auf 2024.
- **Kreisbanner:** Jeder der übrigen Kreise bekommt ein kleineres Banner, rund 191 = 400 − 209 [A, Differenz].
  - `id` = NUTS-3-Code, `metro: false`, `counties: [eigener Code]`.
  - Benannt nach seinem größten Ort (größte Gemeinde nach `POPULATION` in `eurostat_lau`). `full` ist der Kreisname.
- **Erträge:** Beide Banner-Arten bekommen sie aus NUTS-3-Daten (§6.5).
- **Ergebnis:** Jeder Kreis gehört zu genau einer Stadt. `counties.json.cbsa` ist nie null.
- **Position [S]:**
  - Für beide Arten der größte Ort der Mitgliedskreise. So bekommt auch „Ruhrgebiet“ (`DE038M`) einen Ort.
  - Koordinate aus GeoNames: Namensabgleich plus Punkt im Kreispolygon.
  - Ohne Treffer: die Kreismitte, im check als NOTE gezählt.
  - Die Rasterlogik bleibt: `cities.py:96, 113` (Ringzahlen), Mehrheit 4 von 7 für `footprint` (`cities.py:126`).
- **Hauptstadt:** `capital` ist `DE001MC` (Berlin). Das Suffix „MC“ markiert vermutlich die Hauptstadt-Metro [A, nach dem Muster `BE001MC`, `BG001MC`].
- **Entfällt:** CBSA-Namensparser, `DISPLAY_NAME`, `HYPHENATED`, `bea_combos` (P §1.4).
- **Profil `eu` (A4):** nur Metropolregionen [F 5].

### 6.7 Landbedeckung und Höhen **[F 7]**

Begründung: WorldCover ist europaweit und hat exakte Klassencodes. Es lässt sich mit `struct` + `zlib` lesen (R §1.2). Die Corine-Hosts waren nicht erreichbar.

- **WorldCover 2021:**
  - COG-Übersichten per Range-Request, eigener kleiner TIFF-IFD-Leser.
  - Der Machbarkeitsversuch M1 läuft zuerst (§7).
  - Welche Übersichtsstufe, entscheidet M1. Stichprobenabstand R/12 ≈ 0,67 km, also reicht Stufe 5 (≈ 0,3 km) [A].
- **Klassen → Cover-IDs [S]:**

  | WorldCover | Cover-ID |
  |---|---|
  | 10 Baumbedeckung | 3 `forest_mixed` |
  | 20 Strauch | 4 `scrub` |
  | 30 Grasland | 6 `pasture` [A: in Deutschland überwiegend Wirtschaftsgrünland] |
  | 40 Acker | 7 `cropland` |
  | 50 Bebaut | 9 `urban`, `pct.developed` |
  | 60 Kahl | 10 `barren` |
  | 70 Schnee/Eis | 11 `ice` |
  | 80 Wasser | ignoriert wie NLCD 11 |
  | 90 und 95 | 8 `wetland` |
  | 100 Moos/Flechten | 5 `grassland` |

  - Laub- und Nadelwald sind in WorldCover nicht getrennt, die Karte zeigt also einheitlich Mischwald. Das ist eine sichtbare Folge, siehe Risiken.
  - Die Felder `cover[].nlcd` in den world.json-Tabellen heißen dann `worldcover` (Vertrag v3).
- **Höhen:**
  - ETOPO wie im Original, nur mit Fenster Deutschland plus Rand und **STRIDE 1**.
  - Die Analyse empfiehlt das (P §1.3 „Quellen dazu“): Bei STRIDE 5 fallen nur etwa 3 Höhenpunkte in eine 8-km-Zelle. Relief, Talboden-Test und Schummerung brechen damit faktisch.
  - Mit STRIDE 1 (1′ ≈ 1,85 × 1,17 km) sind es etwa 75. Das ist eine reine Parameteränderung.
  - Europa bei 25 km behält STRIDE 5.
  - Größe [A]: rund 0,7 Mio. Punkte. Falls ERDDAP die Antwortgröße begrenzt, teilt der Builder die Abfrage.

### 6.8 Kraftwerke **[F 8]**

Begründung: Nur das Marktstammdatenregister ist aktuell und hat Koordinaten (R §5). Ungeprüft und sehr groß, darum als Machbarkeitsversuch M2.

- **Ziel:** MaStR-Gesamtexport mit Wind und Solar.
  - Gefiltert auf große Anlagen, je Zelle gebündelt (Cluster-Logik `resources.py`).
  - Datenstand im `vintage`: „MaStR, Stand JJJJ-MM-TT“.
- **Rückfallebene:**
  - OPSD `conventional_power_plants_DE` für konventionelle Anlagen, Stand 2020-10-01.
  - WRI GPPD v1.3 für erneuerbare, Stand ca. 2019/2021.
  - Der Datenstand steht klar im `vintage` und im Typ-`description`, z. B. „Stand 2020, spätere Zubauten fehlen“.
  - **Folge für Wind:** WRI führt für Deutschland nur 25 Windanlagen (R §5). Im Rückfall ist Windkraft also praktisch nicht vorhanden.
  - Der Typ `wind` bleibt in `types`. Sein `description` sagt die Lücke offen.
  - Nach [F 8] gilt P8 auch im Rückfall als fertig, M2 hält die Abnahme also nicht auf. Ob der Auftraggeber das so will, ist eine offene Frage (§12).
- **Schwellen im Profil:**
  - `PLANT_MIN` neu wählen, da es kaum Gaskraftwerke ≥ 1.500 MW gibt [A, P §1.11].
  - `CLUSTER_MIN × (R/25)²`, also etwa 50 MW je Zelle bei Wind und Solar.
- **Offshore:**
  - `OFFSHORE_RINGS` wird aus einer km-Reichweite im Profil berechnet, Startwert 130 km. Bei 8 km wären 3 Ringe nur 24 km; die Windparks liegen 30–120 km vor der Küste [A, P §1.11].
  - Der Standort wird wie im Original der nächsten Landzelle zugeordnet. Die Vertragsregel „cell ist Land“ bleibt **[S]**.
- **Kernkraft:** Der Typ bleibt in `types`. In Deutschland ist seit April 2023 kein Kernkraftwerk mehr in Betrieb [A, Allgemeinwissen, über den Datenbestand zu bestätigen], `count` 0 ist dann eine echte Null.
- **Entfällt:** Minen, Kohleförderung und Schieferspiele (`resources.py:509–510`).

### 6.9 Linsen **[F 9]**

Begründung: Das sind die deutschen Quellen, die ohne Anmeldung und ohne Lizenzvorbehalt verifiziert sind. Dazu kommen europaweite Eurostat-Tabellen. INKAR und Regionalstatistik fallen weg.

**Regeln für alle Linsen**
- Jeder Kreiswert wird mit den Bevölkerungsgewichten des Originals auf die Zellen verteilt (`lenses.py:218–251`).
- **Neues Pflichtfeld `resolution`** (Vertrag v3, §6.13): `hex`, `raster_1km`, `nuts3` oder `nuts2`.
- **NUTS-2-Werte** werden auf alle Kreise vererbt. Sie tragen `resolution: "nuts2"` und eine `note`: „Wert der NUTS-2-Region (Regierungsbezirk bzw. Land), für alle ihre Kreise gleich“.
- **Zensus-Raster** wird auf Kreise aggregiert, mit Mittelpunkt-im-Polygon in EPSG:3035.
  - Mittelwerte werden gewichtet, z. B. Alter mit Bevölkerung, Miete mit Wohnungen.
  - Geheim gehaltene Zellen (`KLAMMERN`, `–`) fehlen. Die `note` sagt das.
- **Entfallen:** die US-Linsen faith/USRC, amenities/CDC, disasters, veterans (`lenses.py:332–497`).
- **Schlüssel:** Wo die Bedeutung gleich bleibt, bleibt der Schlüssel aus dem Original (z. B. `density`, `age`, `broadband`, `homeownership`, `income`, `poverty`), denn die Kennungen sind ein Vertrag mit dem Web. Sonst gibt es neue Schlüssel.

| Linse (Arbeitstitel) | Quelle | Auflösung | Status |
|---|---|---|---|
| Bevölkerungsdichte | `demo_r_pjanaggr3` / `reg_area3` | nuts3 | [V] |
| Bevölkerungsveränderung | `demo_r_gind3` | nuts3 | [V] |
| Anteil ab 65 | `demo_r_pjanaggr3` | nuts3 | [V] |
| BIP je Einwohner | `nama_10r_3gdp` EUR_HAB | nuts3 | [V] |
| Übernachtungen je Einwohner | `tour_occ_nin3` | nuts3 | [V] |
| Durchschnittsalter, Ausländeranteil, Leerstandsquote | Zensus-Raster | raster_1km → Kreis | [V] nur HEAD |
| Eigentümerquote, Nettokaltmiete €/m² | Zensus-Raster | raster_1km → Kreis | [V] |
| Größte Konfession (Kategorie) | Zensus-Raster „Religion“ | raster_1km → Kreis | [V] |
| Gigabit-Versorgung der Haushalte | Breitbandatlas | nuts3 (Kreis) | [V] Abruf, Lizenz ungeprüft |
| Verfügbares Einkommen je Einwohner | VGR der Länder R2B3 | nuts3 (Kreis) | Abruf [V], Tabelle ungeprüft |
| Tertiärer Abschluss | `edat_lfse_04` | nuts2 | [V] |
| Arbeitslosenquote | `lfst_r_lfu3rt` | nuts2 | [V] |
| Armuts- und Ausgrenzungsgefährdung | `ilc_peps11n` | nuts2 | [V] |
| Lebenserwartung | `demo_r_mlifexp` | nuts2 | [V] |
| F&E-Ausgaben | `rd_e_gerdreg` | nuts2 | [V] |
| Wald, Acker, Grünland, Bebauung | WorldCover | hex | M1 |

- **Kreisschlüssel:** VGR und Breitbandatlas führen den AGS. Die Kreisstellen AGS[:5] werden über `eurostat_lau` auf NUTS 3 (2024) abgebildet.
- **Gebietsstand von VGR und Breitbandatlas** [A]: aktuell, also 400 Kreise. P6 prüft das.
- **Ausfall einer Quelle:** Fällt eine Linsenquelle im Bau aus, entfällt die Linse mit einer NOTE im check. Es gibt keinen Ersatz durch Schätzung.

### 6.10 Infrastruktur

- **Straßen und Bahn:**
  - NE 10m wie im Original.
  - Die Klasse 0 „Interstate“ (`infrastructure.py:181–186`) hängt am NE-Feld `level`, das es vermutlich nur für Nordamerika gibt [A].
  - Neue Regel für „Autobahn“ und „Bundesstraße“, erst nach Sichtung der NE-Attribute für Deutschland (P7).
  - Routennamen „A 7“ und „B 1“ statt „I-95“ (`infrastructure.py:161–174`).
- **Häfen:**
  - Nur **Seehäfen** aus `mar_go_aa`. Binnenhäfen wie Duisburg sind dort nicht enthalten [A] und fehlen in A1. Die Regel sagt das.
  - Koordinaten über UN/LOCODE: 81 von 132 deutschen Codes haben eine [V], dazu NE-Häfen. Häfen ohne Koordinate entfallen und werden im check gezählt.
- **Flughäfen:** Fluggäste aus `avia_paoa`, Fracht aus `avia_gooa`, Koordinaten aus OurAirports über den ICAO-Code (Join ungeprüft, R §7).
- **Einheiten:** metrische Tonnen statt short tons, Fluggäste statt enplanements (§6.13).
- **Größenklassen:** Die FAA-Klassen L/M/S/N werden durch Klassen nach Fluggastzahl ersetzt, Schwellen im Profil.

### 6.11 Änderungen je Builder (Belege in P)

| Builder / Modul | Änderung | Beleg |
|---|---|---|
| `core/geo.py` | `LAEA`; `MapProjection(kind, params)`; `AlbersEllipsoid` nur noch für das US-Erbe | P §1.1 |
| `core/profile.py` (neu), `core/nuts.py` (neu), `core/denum.py` (neu, deutsches Zahlenparsing), `core/xlsx.py` (aus `sources/_resource_util.py:76–105` herausgelöst) | Profil, Versionstabelle, Parser, XLSX-Leser | P §1.15; R §3.2 |
| `build/__init__.py`, `sources/__init__.py` | Discovery überspringt Module aus der Abschaltliste | P §1.13, §5.3 |
| `build/world.py` | Profilwerte statt Konstanten; GISCO statt Census und NE-Länder (der Sliver-Fix `357–372` wird weitgehend gegenstandslos); WorldCover statt NLCD (`443–457`); deutsche Regeltexte; Ausgabe von `projection` und `profile` | P §1.3 |
| `build/yields.py` | ACS/BEA-Zeilen → `nuts_stats`-Schema; Erträge nach §6.5; NACE-Identitäten | P §1.5, §2.2–2.4 |
| `build/cities.py` | Metro- und Kreisbanner nach §6.6; `[:2]` → `[:3]`; `pep` optional (`204`) | P §1.4 |
| `build/states.py` | NUTS 1, ISO-Kürzel, Label-km R-relativ, `pep` optional (`158`) | P §1.7 |
| `build/counties.py`, `build/lenses.py` | Importe aus `disasters.py` lösen (`counties.py:19–21`, `lenses.py:21`); neue Spalten und Linsen nach §6.9; `resolution` | P §1.8–1.9, §5.2 |
| `build/infrastructure.py` | Klassen, Routennamen, Häfen und Flughäfen nach §6.10 | P §1.10 |
| `build/resources.py` | Nur Kraftwerke; Schwellen aus dem Profil; deutsche Rechtsformen (GmbH, AG, & Co. KG) statt `_SUFFIX` | P §1.11 |
| `build/growth.py` | Bleibt als Helfer, läuft mit `pep=None` | P §1.6 |
| `build/catalog.py` | Unverändert; listet nur aktive Quellen (Abschaltliste) | P §1.12 |
| `pipeline/package.py`, `pyproject.toml` | Name `euciv` | – |

### 6.12 Web

- **Abschaltliste [F 1]:** Das Web liest `world.json.profile.disabled`.
  - In A1 enthält sie `cityView`, `advisors`, `citizens`, `districts`, `military`, `trade`, `disasters`, `wonders`.
  - Ausgewertet wird sie an diesen Stellen:
    - `ext/index.js:6`: Module nicht laden
    - `main.js:38`: `EAGER_DATA` filtern
    - `main.js:1139`: `loadData` liefert früh `null`
    - `ext/layers/index.js:14–40`: Schalter ohne Daten weglassen
  - Ein Klick auf eine Stadt zeigt dann das Stadtpanel (`ui/cityPanel.js`) statt der Stadtansicht [A, aus dem Klickablauf im Vertrag abgeleitet].
  - Die Pipeline nutzt dieselbe Liste für die Discovery. In A1 erzeugt sie die abgeschalteten Dateien nicht.
- **Kamera und Zoom:**
  - `camera.js:19–20`: `maxScale = 150 / R`. Ohne das ist der Nahbereich bei R = 8 unerreichbar (Rpx max. 48).
  - `main.js:443/489`: Fokus-Scales R-relativ.
  - `main.js:312`: `PORTRAIT_ZOOM` aus dem Profil, Deutschland ist hochformatig.
  - LOD-Schwellen in Rpx (`lod.js:14–18`) bleiben, weil sie maßstabsneutral sind (P §3.1).
- **Städte und Banner:**
  - `city.js:51–98` (Punkt, Spill, Stadtklassen) und `banners.js:561–586` (`popFloor`) bekommen ihre Werte aus `profile`.
  - Kalibriert wird auf 69 Metros plus ~191 Kreisbanner mit Einwohnerzahlen zwischen ~35.000 und mehreren Millionen [A].
  - Der Spill folgt `footprint`, nicht fest 1–2 Zellen (P §3.2).
  - Das Kapitol-Motiv (`city.js:36–37, 662`) bleibt in A1 unverändert **[S]**.
- **Geländekunst [F 14]:**
  - `terrain.js:375–433`: Mit `profile.art.us_regions = false` liefern `onPlateau`, `pivotCountry`, `inGreatBasin` und das Township-Gitter immer false.
  - Sonst bekämen die Alpen zufällig Tafelberge und jeder Acker eine Kreisbewässerung (P §3.3).
  - `SHIPPED_PROJ` entfällt für das Profil `de`.
- **Textschicht [F 10]:**
  - Begründung: Das ist die kleinste Schicht, die Deutsch jetzt liefert und Englisch ohne Build-Schritt nachrüstbar lässt.
  - `web/js/i18n.js` mit `t()` und `web/js/i18n/de.js` nach P §4.2.
  - `TERMS` kommt aus `profile.terms`.
  - `Intl.NumberFormat("de-DE")`, Euro, metrische Einheiten.
  - `format.js:1–24` wird umgestellt; `unit === "eur"`.
  - `ext/advisors/core/fmt.js:77–89` `parseNum` braucht A1 nicht (Advisors sind aus).
  - `index.html`: `lang="de"`, `data-i18n`.
  - Kern-UI mit ~700 Texten (P §4.1). Advisors und Stadtansicht erst in A2.
  - Suche: `app/search.js:5` und `main.js:782` bilden ß → ss ab, statt das Zeichen zu löschen.
  - Share: `share.js:7` bekommt den Platzhalter, `:28` die Quellen-Credits, `:118` den Landesnamen. Dateiname in `main.js:789`.
  - Die Pipeline schreibt alle Datentexte auf Deutsch, auch `SourceInfo`.
- **Kennungen:** `main.js:602` (FIPS-Zweig) bleibt toter Code. `ui/statePanel.js:39` zeigt „NUTS“ statt „FIPS“.
- **Minimap:** `ui/minimap.js:7` gegen `style.css:283/391`; die Überlappung im Screenshot prüfen.

### 6.13 Datenverträge v3 (`docs/DATA_CONTRACTS.md`)

Jedes Arbeitspaket ändert nur den Abschnitt seiner Datei. Die Kopfzeile v2 → v3 ändert P2.

**Allgemein**
- Kartenkoordinaten: EPSG:3035, km, Ursprung oben links, y nach unten.
- Geld: Euro.
- `fips` = NUTS-1-Code, `abbr` = ISO-3166-2-Kürzel.
- `geoid` = NUTS-3-Code (2024).
- `cbsa` und Stadt-`id` = Metro-Code oder NUTS-3-Code.
- `state` in Standorten = Kürzel.

**world.json**
- neu: `projection`, `profile` (id, radius, disabled, terms, art, web-Schwellen)
- `tables.cover[].nlcd` → `worldcover`

**cities.json**
- ID-Muster, `metro` (true = Metropolregion, false = Kreisbanner)
- `counties` = NUTS-3-Mitglieder (2024)
- neu: `employment_year`
- neu: `sv_employed` und `sv_year`, die Bezugsgröße der BA-Erträge (§6.5); gilt auch für states.json und `nation.nation`
- `gdp_by_industry` und `growth` sind in A1 null

**nation.json**
- `yields[].unit` mit `eur`; deutsche `vintage`-Texte
- `industries` nach der Partition aus §6.5

**lenses.json und counties.json**
- Pflichtfeld `resolution`, Format `eur`
- `note` ist Pflicht bei `nuts2` und `raster_1km`
- Spaltenliste nach §6.9; die US-Gemeinschaftsspalten entfallen

**resources.json**
- deutsche Typen und Schwellen; Datenstand im `vintage`

**infrastructure.json**
- `ports[].tons` in metrischen Tonnen
- `airports[].passengers` statt `enplanements`, `cargo_t` statt `cargo_lbs`
- deutsche Klassen

**Abgeschaltete Dateien:** Für sie gilt der Vertrag weiter. Die Abschnitte bleiben stehen mit dem Vermerk „in Profil `de` abgeschaltet (A1)“.

### 6.14 Tests und check

**`check.py`, Anpassungen nach P §6.1**
- Muster:
  - `^[A-Z]{2}[0-9A-Z]{3}$` (NUTS 3)
  - Stadt-IDs `^[A-Z]{2}\d{3}MC?$` oder NUTS 3
- Präfix `[:3]`
- Profil-Gebietsfilter statt `CONUS_EXCLUDE`
- genau eine Hauptstadt `DE001MC`
- Einheiten `eur`
- neue Interim-Namen (`991–1010`)
- „+ DC“ entfällt

**Neue Prüfungen [S]**
- Alle `geoid` stehen in der NUTS-2024-Liste.
- Jeder Kreis gehört zu genau einer Stadt.
- Jede Linse hat `resolution`, `nuts2` und `raster_1km` haben eine `note`.
- **Kalibrierpunkte Relief:**
  - mindestens Hügel: Zelle von Brocken, Feldberg (Schwarzwald), Großer Arber
  - Berge: Zugspitze
  - flach: Hamburg, Berlin
- Kraftwerks-`vintage` nennt den Datenstand.
- In `web/data` keine US-Restbegriffe (z. B. „county“, „ACS“, „BEA“, „Interstate“), als WARN.

**Tests**
- Die 7 Testdateien der abgeschalteten Module werden über die Abschaltliste übersprungen, nicht gelöscht **[S]**. Es sind Nr. 4, 6, 7, 10, 13, 15 und 16 in P §6.2.
- `test_check.py`, `test_gdp_fill.py`, `test_infrastructure.py` und `test_city_view.py` werden angepasst (P §6.2).
- Neu:
  - LAEA hin und zurück
  - Dezimalkomma-Parser (`1.234,56`, `–`, `KLAMMERN` → null)
  - NUTS-Übersetzung
  - TIFF-IFD-Leser an einer synthetischen Datei
  - Ertragsabbildung an einer Fixture
  - Profilwerte für R = 8 und R = 25
  - ein 8-km-Hexfall (`tests/make_hex_fixture.py`)
- **Regressionsnetz:** Es gibt kein US-Profil als Vergleich, weil die US-Rohdaten (~500 MB) nicht vorliegen. Das Netz sind die bestehenden Tests **[S]**.

---

## 7. Machbarkeitsversuche (laufen zuerst)

Sie laufen parallel direkt nach P0. Sie ändern keinen Produktcode: Skripte in `spikes/`, Ergebnis als `docs/research/machbarkeit-<name>.md` mit Belegen.

| | Frage | Vorgehen | Abbruchkriterium | Rückfallebene |
|---|---|---|---|---|
| **M1 Landbedeckung** [F 7] | Liefert WorldCover für Deutschland korrekt georeferenzierte Klassen in vertretbarer Größe? | GeoKeys/CRS und Pixel-Affinität aus dem IFD lesen. Eine Übersichtsstufe für 4 Kacheln laden. Bekannte Punkte prüfen: Bodensee = 80, Innenstadt München = 50, Harz-Wald = 10. Resampling-Hinweis prüfen (nur gültige Codes, kein Mittelwert). Lizenztext auf der ESA-Seite lesen. | CRS nicht ermittelbar; Punkte falsch; Mittelwert-Resampling; Lizenz verbietet Weitergabe; Gesamtgröße für Deutschland > ~100 MB | 1) DLR-Corine-WMS (nur Deutschland, Stand 2006, Palettenbild, R §1.3); 2) NASA GIBS MODIS-IGBP (500 m; Farbtabelle fehlt) |
| **M2 MaStR** [F 8] | Gibt es eine anmeldefreie, stabile Download-URL des Gesamtexports, und lässt er sich mit der Standardbibliothek streamen? | URL ermitteln, Größe per HEAD; `zipfile` + `xml.etree.iterparse` auf eine Teil-Datei (Wind, Solar, Verbrennung); Felder Koordinaten, Bruttoleistung, Status, Inbetriebnahme; Lizenz lesen | URL nur per JavaScript oder Formular; Anmeldung nötig; keine Koordinaten bei großen Anlagen; Lauf > ~30 min oder Download > ~5 GB [A, Richtwert] | OPSD (2020) + WRI (≈2019/2021), Datenstand ausgewiesen |
| **M3 BA-Beschäftigte** [Korrektur §6.5] | Gibt es SV-Beschäftigte nach WZ-2008-Abschnitt (J, M, R) je Kreis anmeldefrei als Datei? | Statistik-Angebot der Bundesagentur für Arbeit (`statistik.arbeitsagentur.de`) durchsuchen; Datei laden; Kreisschlüssel, Stichtag, Geheimhaltung, Nutzungsbedingungen prüfen | Anmeldung oder API-Schlüssel; nur PDF; Nutzung nicht frei; für J+M oder für R fehlen Werte (Geheimhaltung) in mehr als 10 % der 400 Kreise **[S]** | Science und Culture null unter NUTS 1 (§6.5) |

---

## 8. Arbeitspakete

**Freigabe:** Kein Paket startet, bevor der Auftraggeber dieses Dokument freigegeben hat. Auch P0 und die Machbarkeitsversuche warten darauf. Ändert der Auftraggeber eine [F]- oder [S]-Festlegung, wird zuerst das Dokument angepasst.

Jedes Paket läuft als eigene Session auf eigenem Branch bzw. Worktree. Der Orchestrator merged.

**Gemeinsame Dateien**
- `DATA_CONTRACTS.md`: nur den eigenen Abschnitt ändern.
- `check.py`: Nur P2 ändert die allgemeinen Teile. Später kommen Prüfungen als `check(web_dir)` im eigenen Builder dazu; der Vertrag sieht das vor.

**Ablauf**

```
P0 ─┬─ P1 ── P2 ─┬─ P3 (nach M1) ─┬─ P5 ─┬─ P6 ────────────┐
    │            ├─ P4 (Quellen) ──┘      ├─ P7 ────────────┤
    ├─ M1        │                         └─ P8 (nach M2) ─┤
    ├─ M2        └─ P9 (Web-Text, ab P1 möglich)            ├─ P11
    └─ M3                    P10 (Web-Profil, nach P3) ─────┘
```

| Paket | Inhalt | Dateien | Fertig, wenn (Beleg) |
|---|---|---|---|
| **P0** Ausgangsbasis | `git init`. Commit 1 = Original unverändert. Commit 2 = vorhandene `docs/research`, `docs/superpowers` **[S]**. Dann Name `euciv`, README-Herkunft, Platzhalter-Adressen | ganzer Baum; `README.md`, `pyproject.toml`, `web/index.html`, `web/js/app/share.js`, `web/dev/trailer/storyboard.js`, `pipeline/package.py` | `git log` zeigt die Commits; `grep karpathy.ai` ohne Treffer außer dem Herkunftshinweis; Tests wie im Original grün |
| **P1** Abspecken | Profilgerüst mit Abschaltliste; Discovery; Importe lösen; `_optional` für PEP; `resources` nur Kraftwerke; Test-Skips | `core/profile.py`, `build/__init__.py`, `sources/__init__.py`, `build/{counties,lenses,cities,states,resources}.py`, `tests/*` | `pipeline list` zeigt nur aktive Module; `unittest` grün |
| **P2** Kern | LAEA, `MapProjection`, `profile.py` vollständig, `nuts.py`, `denum.py`, `xlsx.py`, allgemeine `check.py`-Änderungen, Vertragskopf v3 | `core/*`, `check.py`, `tests/test_{geo,profile,denum,nuts,check}.py` | Tests grün inkl. LAEA-Sollwerte |
| **M1–M3** | §7 | `spikes/`, `docs/research/machbarkeit-*.md` | Bericht mit Abrufbelegen |
| **P3** world | `gisco_nuts`, `gisco_countries`, `etopo`, `natural_earth`, `worldcover`; `world.py`; Kalibrierung Relief, Küste, Stadt-Schwelle; früher Sichttest mit Stub-`cities.json`/`nation.json` (P §7.1 Schritt 2) | `sources/{gisco_nuts,gisco_countries,etopo,natural_earth,worldcover}.py`, `build/world.py`, Vertrag world, Tests | `pipeline build world` läuft; Kalibrierpunkte PASS; Screenshot der Stub-Karte |
| **P4** Statistikquellen | `nuts_stats`, `eurostat_metro`, `eurostat_lau`, `geonames`, `gisco_urau`, `zensus_grid`, `breitband`, `vgrdl`, `ports_eu`, `airports_eu`, ggf. `ba_beschaeftigte` (nach M3); als parallele Teilsessions teilbar | nur `sources/*.py` + Tests | `pipeline fetch/process` je Quelle; Interim-Stichproben im Test |
| **P5** Städte, Nation, Länder | `yields.py`, `cities.py`, `states.py`, `growth.py` | diese + Vertrag cities/nation/states + Tests | Builds laufen; check-Abschnitte PASS; 400 Kreise einer Stadt zugeordnet |
| **P6** Kreise, Linsen | `counties.py`, `lenses.py` | diese + Vertrag + Tests | Linsen mit `resolution`; Erhaltungsprüfung (`CONSERVATION_TOLERANCE`) PASS |
| **P7** Infrastruktur | `infrastructure.py`; Web-Teile `ext/layers/{improvements,tips,model}.js` (Einheiten, Klassen) | diese + Vertrag + Tests | Build läuft, Datei < 300 kB |
| **P8** Kraftwerke | `mastr` bzw. `opsd`/`wri_gppd`, `resources.py` | diese + Vertrag + Tests | Build läuft; `vintage` mit Datenstand |
| **P9** Web-Textschicht | `i18n.js`, `i18n/de.js`, `format.js`, `index.html`, `ui/*`, `app/{search,share,help}.js`, Texte in `main.js` und `ext/layers/index.js` | nur Texte und Format | Screenshot zeigt deutsche Texte und Zahlen (z. B. „1,2 Mio.“) |
| **P10** Web-Profil | Kamera, Fokus, Abschaltliste, Stadt- und Bannerschwellen, Kunst-Schalter, Minimap | `camera.js`, `main.js` (Logik), `ext/index.js`, `ext/layers/index.js` (Filter), `render/art/{terrain,city}.js`, `render/banners.js`, `world.js`, `ui/minimap.js` | Screenshots: Nahzoom erreichbar, keine Tafelberge/Kreisbewässerung |
| **P11** Integration, Abnahme | `pipeline all`; Almanach-Texte; README auf Deutsch inkl. Quellentabelle; Abnahme nach §8.1 | alles lesend, kleine Korrekturen | §8.1 erfüllt |

**Merge-Reihenfolge:** P9 und P10 ändern beide `main.js`, in unterschiedlichen Zeilen. P9 wird zuerst gemerged. P7 besitzt `ext/layers/{improvements,tips,model}.js`, P9 übersetzt dort erst nach P7.

### 8.1 Abnahme von A1 **[F 13]**

Begründung: Das folgt der Regel des Auftraggebers „nie geprüft ohne Beleg im selben Schritt“.

A1 gilt erst als fertig, wenn in **einer** Session nacheinander belegt ist:
1. `uv run python -m pipeline all` läuft durch (Exit 0, Log gesichert).
2. `pipeline check` ohne FAIL.
3. `uv run python -m unittest discover -s tests` ist grün.
4. Die Karte ist im Browser über `pipeline serve` gesichtet, mit drei Screenshots:
   - Deutschland gesamt
   - eine Großstadtregion im Nahzoom mit Bannern und Erträgen
   - eine Linse mit Legende

Ablage der Screenshots unter `docs/abnahme/a1/` **[S]**.

---

## 9. Risiken

1. **Science und Culture auf Kreisebene** hängen an M3 ([V] fehlend bei Eurostat). Scheitert M3, zeigen Städte nur 3 von 5 Erträgen.
2. **WorldCover:** Georeferenz, Resampling und Lizenz sind ungeprüft (M1). Laub- und Nadelwald sind nicht getrennt, die Karte wirkt im Wald einheitlicher als die US-Karte.
3. **Kalibrierung bei 8 km:** Relief, Stadt-Schwelle, Küste, Banner und Kamera. Viele visuelle Schwellen haben keine „Wahrheit“. Gegenmittel: Kalibrierpunkte im check, Galerie `/dev/art.html`, Screenshots.
4. **NUTS-Versionen:** Die Thüringer Umcodierung ist bei Grenzänderungen nicht flächengleich [A]. NUTS 2027 ist angekündigt.
5. **Geheimhaltung:** Unterdrückte NACE-Werte in kleinen Kreisen machen Production oder Food stellenweise null [A, Ausmaß unbekannt]. Geheim gehaltene Zensus-Zellen verzerren Kreismittel leicht.
6. **MaStR-Größe und -Zugang** (M2). Im Rückfall sind die Kraftwerke 5–6 Jahre alt.
7. **Autobahnklasse** fehlt vermutlich in Natural Earth [A]. Binnenhäfen fehlen.
8. **ERDDAP mit STRIDE 1:** mögliche Größengrenzen [A].
9. **Ungeprüfte Lizenzen** (R §9.12). Sie blockieren eine Veröffentlichung, nicht A1.
10. **Flüchtiges Original** im Scratchpad, bis P0 gelaufen ist.
11. **Leere Karte** trotz Kreisbannern, falls die Bannerschwellen zu streng sind. Prüfung über den Abnahme-Screenshot.

## 10. Ausblick

- **A2 Stadtansicht und Advisors:**
  - Abschaltliste kürzen.
  - `gdp_by_industry` aus `nama_10r_3gva` (Bruttowertschöpfung, als solche benannt).
  - Advisors auf die neuen Kreisspalten umstellen und übersetzen (~1.000 Texte, P §4.1).
  - `citizens`/`districts` nur, wenn eine Quelle sie trägt (Zensus-Raster, BA).
- **A3 Weitere Ebenen:** Hochschulen (ETER/Destatis, offen), Wunder (Wikidata P757 für Welterbe, R §8), Handel (nur Seehäfen belegt, sonst als Modell gekennzeichnet), Wachstum über `demo_r_pjanaggr3`. Je Modul erst die Quelle verifizieren.
- **A4 Europa:**
  - Profil `eu`: R = 25 km, STRIDE 5, nur Metropolregionen.
  - Vertragsfrage Ebene 0 (Länder, Hauptstädte je Land) und was „nation“ ist.
  - NUTS-Übersetzung für die 12 abweichenden Nicht-DE-Codes (R §2).
  - Deutsche Anreicherungslinsen sind dort abgeschaltet.

## 11. Dem Builder überlassen

- Modul- und Interim-Namen (Vorschläge in §6.4).
- Genaue Schwellenwerte nach Kalibrierung, innerhalb der Regeln in §6.1 und §6.14.
- Übersichtsstufe von WorldCover; GISCO 1:3 Mio. statt 1:10 Mio., falls verifiziert und nötig.
- Aufteilung der ERDDAP-Abfrage; LAEA-Implementierung im Detail.
- Rückfallposition der Banner, Namensabgleich mit GeoNames.
- Reihenfolge, Farben, Icons und Domänen der Linsen; Schlüssel neuer Linsen.
- Schlüsselnamen in `i18n/de.js`; Normalisierung der Suche (z. B. „ae“ als „ä“).
- Klassen und Schwellen für Flughäfen und Häfen; Autobahnregel nach Sichtung der NE-Attribute.
- Fixture-Design der Tests.

## 12. Offene Fragen an den Auftraggeber

Diese Fragen kamen aus dem Builder-Check vom 2026-11-26. Nur der Auftraggeber kann sie beantworten, und jede Antwort ändert, was gebaut wird. Die wichtigste steht zuerst.

1. **Science und Culture:**
   - Eurostat hat auf Kreisebene in Deutschland nur 7 grobe Branchengruppen. Information/Kommunikation, freiberufliche und wissenschaftliche Dienstleistungen sowie Kunst/Unterhaltung fehlen dort (Abruf 2026-11-26).
   - Der Vorschlag ist die BA-Beschäftigtenstatistik. Sie zählt sozialversicherungspflichtig Beschäftigte, also ohne Selbständige und Beamte.
   - Ist diese Basis für die zwei Erträge akzeptabel? Oder sollen Science und Culture für Städte und Kreise in A1 leer bleiben (Länder und Bund aus Eurostat)?
2. **Kraftwerke ohne Windkraft:** Scheitert der MaStR-Export, enthält der Rückfall (OPSD 2020 + WRI) für Deutschland praktisch keine Windkraft. Soll A1 dann trotzdem mit dieser Kraftwerksebene und offenem Hinweis abgenommen werden, oder wartet A1 auf eine Quelle mit Windkraft?

**Antworten des Auftraggebers, beantwortet am 2026-11-26 [AG]**

1. **Science und Culture:** Die Beschäftigtenstatistik der Bundesagentur für Arbeit wird versucht (M3). Im Almanach und in den Ertragsbeschreibungen wird gekennzeichnet, dass sie nur sozialversicherungspflichtig Beschäftigte zählt. Scheitert der Abruf (Abbruchkriterium M3, §7), bleiben Science und Culture für Städte und Kreise in A1 null; Länder und Bund zeigen dann die Eurostat-Werte nach §6.5 („Rückfall“).
2. **Kraftwerke:** Scheitert der MaStR-Export (M2), wird A1 trotzdem mit der älteren Kraftwerksebene (OPSD/WRI) abgenommen, mit offenem Hinweis auf die fehlende Windkraft im `vintage` und im `description` des Typs `wind`. Die Windkraft wird nach A1 nachgezogen.
