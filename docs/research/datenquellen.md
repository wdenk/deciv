# Datenquellen für civ-eu (Deutschland zuerst, Europa später)

Stand der Prüfung: **2026-11-26**. Geprüft von einem Mac per `curl`/Python (generischer User-Agent, keine
persönlichen Daten). Testdownloads liegen unter
`/private/tmp/claude-501/-Users-jol--claude-spares-spare-Wk4Wg2/3a279a49-f617-4f4e-a6b4-09a44b198bba/scratchpad/quellen-test`.

Legende der Statusspalte:

- **verifiziert** = Abruf heute mit HTTP-Status und Inhaltsprüfung (Spalten, Zeilenzahlen, Dekodierung).
- **vom Auftraggeber verifiziert** = in der Aufgabenstellung bereits als HTTP 200/206 vom 2026-11-26 übernommen, nicht erneut geprüft.
- **teilweise** = Quelle geprüft, deckt die Rolle aber nur grob oder nur für Deutschland ab.
- **offen** = nicht erreichbar oder nicht geprüft, nur Kandidat.
- **keine Entsprechung** = in Europa/Deutschland keine vergleichbare, offene Quelle gefunden.

Alle Lizenzangaben, die ich nicht auf der Quellseite gelesen habe, sind als „nicht geprüft“ markiert.

---

## 0. Die 31 Originalquellen und ihr europäischer/deutscher Ersatz

Zählung: Die README-Tabelle hat 29 Zeilen; „Natural Earth 1:50m und 1:10m“ und „Park boundaries; Visitor Use“
laufen als je zwei Quellen (Module `natural_earth`, `nps`, `nps_visits`), ACS 1-year und 5-year sind getrennt
gezählt. Das ergibt 31. (Diese Aufteilung ist meine Rekonstruktion, die README nennt nur die Summe.)

| # | US-Quelle | Rolle im Original | Europäischer Ersatz (Rückgrat) | Deutsche Anreicherung | Status |
|---|---|---|---|---|---|
| 1 | Census Cartographic Boundaries 1:20M | Land/Wasser, Staatsgrenzen, Kreiszuordnung | GISCO `NUTS_RG_10M_2021/2024_4326_LEVL_1/3.geojson`, `CNTR_RG_10M_2024_4326.geojson` (NUTS-Eigenschaften enthalten auch `URBN_TYPE`, `MOUNT_TYPE`, `COAST_TYPE`) | BKG VG250 (nur Shapefile, 67 MB, Zusatzaufwand: .shp/.dbf-Leser); für Zensus-Stand die Zensus-Verwaltungsgrenzen (Shapefile) | vom Auftraggeber verifiziert; GeoJSON-Felder verifiziert |
| 2 | Census Gazetteer 2024 | Städte-Koordinaten, Kreisflächen | GISCO `URAU_LB_2021_4326.geojson` (Stadtpunkte mit `URAU_CODE`, `NUTS3_2021`, `FUA_CODE`), GeoNames `cities15000.zip`, Eurostat `reg_area3` (Fläche NUTS 3) | GeoNames `DE.zip` (PLZ mit Koordinaten und Kreisschlüssel), Eurostat-LAU-Tabelle mit Gemeinde-Fläche/-Einwohnern | verifiziert |
| 3 | CBSA-Abgrenzung (Metros) | Metro-Kreise, Hauptstädte | `Metro-regions-NUTS-2016.xlsx` (NUTS 3 → Metro, 564 Zeilen) plus `FUA_CODE` in URAU | BBSR-Raumgliederungen (Datei `BBSR_Raumgliederungen_Referenz_2023.xlsx` im INKAR-ZIP) | verifiziert, mit NUTS-Versionsrisiko (Abschnitt 2) |
| 4 | ACS 1-year | Stadt- und Länderertrag, Panels, Bürger, nationale Kopfzeile | Eurostat NUTS 2 (`nama_10r_2hhinc`, `edat_lfse_04`, `lfst_r_lfu3rt`, `ilc_peps11n`), Urban Audit `urb_cpop1` für Städte; Länderebene nationale Eurostat-Tabellen (nicht geprüft) | Zensus-2022-Raster, INKAR (Kreis, nicht Stadt) | teilweise: nur Bevölkerung je Stadt europaweit belegt |
| 5 | ACS 5-year | Kreis-Linsen, Veteranen | Eurostat NUTS 3: `demo_r_pjanaggr3`, `demo_r_gind3`, `demo_r_d3dens`; NUTS 2: Bildung, Arbeitslosigkeit, Armut | INKAR 2025, VGR der Länder (Einkommen Kreise), Zensus-Raster (Eigentum, Miete, Ausländer, Alter, Religion), BNetzA-Breitband | verifiziert; Veteranen: keine Entsprechung |
| 6 | Population Estimates (Vintage 2025) | Bevölkerungswachstum, Metro-Bevölkerung | `demo_r_pjanaggr3` (bis 2025), `demo_r_gind3` (bis 2025), `met_pjangrp3` (Metro, 2023) | Destatis-Gemeindeverzeichnis `AuszugGV4QAktuell.xlsx` | verifiziert |
| 7 | BEA CAGDP2 (BIP je Kreis und Branche) | Gold-Ertrag, BIP nach Branche | `nama_10r_3gdp` (bis 2023), `nama_10r_3gva` (bis 2023, nur grobe NACE-Gruppen), `met_10r_3gdp` (Metro) | VGR der Länder auf Kreisebene (Einkommen, Arbeitnehmerentgelt verifiziert; Bruttowertschöpfung je Kreis nicht geprüft) | verifiziert, aber grob |
| 8 | ETOPO1 via ERDDAP | Relief, Schummerung, Meerestiefe | dieselbe NOAA-ERDDAP-Abfrage, anderes Fenster | – | vom Auftraggeber verifiziert |
| 9 | NLCD 2021 | Landbedeckung | **ESA WorldCover 2021 (AWS-COG, Overview)**; Fallbacks DLR-Corine (nur DE, nur bis 2006), NASA GIBS MODIS-IGBP | – | verifiziert (Abschnitt 1); Corine 2018 von EEA: nicht erreichbar |
| 10a | Natural Earth 1:50m | Nachbarländer, Seen, Flüsse | Natural Earth 50m (naciscdn.org) | – | vom Auftraggeber verifiziert |
| 10b | Natural Earth 1:10m | Straßen, Eisenbahnen | `ne_10m_roads`, `ne_10m_railroads` (GeoJSON, GitHub) | OSM nur als Ausweichlösung (Overpass war überlastet) | verifiziert; Dichte in DE grob |
| 11 | EIA-860M Kraftwerke | Kraftwerke | WRI Global Power Plant DB v1.3, OPSD EU-Liste (2020), JRC-PPDB-OPEN (2019) | BNetzA-Kraftwerksliste: **keine Koordinaten**; MaStR-Export (Koordinaten, nicht geprüft) | teilweise: aktuelle offene Quelle mit Koordinaten fehlt |
| 12 | EIA Kohleförderung je Mine | Kohlebergwerke | keine europaweite offene Mine-Liste gefunden (Minerals4EU/EGDI nicht geprüft) | Braunkohle-Tagebaue sind wenige und könnten von Hand gepflegt werden | offen |
| 13 | MSHA Minen | Mine, Metallbergbau | Minerals4EU/EGDI (nicht geprüft) | BGR/Landesämter (nicht geprüft) | offen |
| 14 | EIA Tight-Oil/Shale-Plays | Öl-/Gas-Ressourcen | – | LBEG-Jahresbericht Erdöl/Erdgas (PDF, nicht geprüft) | keine Entsprechung (nur Vorkommen-Punkte denkbar) |
| 15 | BLS QCEW | Distrikte, Stadttyp-Plaketten | `nama_10r_3empers` (NUTS 3, bis 2024; Branchen nur TOTAL, A, B-E, C, F, G-J, K-N … lt. Auftraggeber) | BA-Beschäftigtenstatistik nach Kreis und Wirtschaftszweig (nicht geprüft); INKAR | teilweise, grob |
| 16 | USACE Principal Ports | Häfen | Eurostat `mar_go_aa` (Tonnage je Hafen, bis 2025) + UN/LOCODE-Koordinaten + Natural Earth `ne_10m_ports` | – | verifiziert; 81 von 132 deutschen Hafencodes mit Koordinate |
| 17 | FAA Enplanements, Cargo, NASR | Flughäfen | Eurostat `avia_paoa` (vom Auftraggeber), `avia_tf_apal`, `avia_gooa` + OurAirports | – | verifiziert |
| 18 | FAF5 Freight Analysis Framework | Handelsrouten | Seehandel Hafen↔Partnerland aus `mar_go_am_de` (6,4 MB); Straße/Schiene: nicht geprüft | – | teilweise |
| 19 | MIRTA Militäranlagen | Forts, Sperrgebiete | – | Bundeswehr-Standorte (nicht geprüft), OSM `landuse=military` | offen |
| 20 | DMDC Personal je Bundesstaat | Truppen je Staat | – | – | keine Entsprechung |
| 21 | DoD Defense Spending by State | Verteidigungsausgaben | – | – | keine Entsprechung |
| 22a | NPS Parkgrenzen | Park-Wunder, Schutzland | EEA CDDA/Natura 2000 (EEA-Hosts nicht erreichbar), Protected Planet (Seite 200, Download nicht geprüft) | BfN-Geodienste (nicht geprüft) | offen |
| 22b | NPS Visitor Use | Besucherzahlen | Proxy: Eurostat `tour_occ_nin3` (Übernachtungen NUTS 3, bis 2025) | – | teilweise (Proxy) |
| 23 | National Historic Landmarks | Denkmal-Wunder | UNESCO-Welterbe: Offizielle Seite liefert 403; Wikidata-SPARQL (Property P757) lieferte Treffer mit Koordinaten | – | teilweise (Abschnitt 8) |
| 24 | IPEDS | Universitäten | ETER (Download-URL nicht gefunden), Eurostat | Hochschulkompass (503), Destatis | offen |
| 25 | NSF HERD | Hochschulen nach F&E | Eurostat `rd_e_gerdreg` (NUTS 2, Sektor Hochschule, bis 2023) als Regionalproxy | – | teilweise |
| 26 | Religion Census 2020 | Glaubens-Linsen | – (europaweit nicht vergleichbar) | **Zensus 2022 Gitterdaten „Religion“ (1-km-CSV)** | verifiziert (nur DE) |
| 27 | CDC PLACES | Wohlbefinden-Linse | Eurostat NUTS 2: `demo_r_mlifexp` (2024), `hlth_cd_ysdr2` (2023), `ilc_peps11n` (2025) | INKAR | verifiziert (NUTS 2) |
| 28 | OpenFEMA Disaster Declarations | Katastrophen-Linse | – (EM-DAT verlangt Registrierung, nicht getestet) | – | keine Entsprechung gefunden |
| 29 | NOAA Billion-Dollar Disasters | Milliardenschäden je Staat | – | – | keine Entsprechung |

Anmerkung: Zeilen 12–14, 19–21, 28–29 (Bergbau, Militär, Katastrophen) tragen im Original das Spiel-Flair
(„Forts“, „Disasters“). Hier ist die ehrliche Lage: für Deutschland/Europa gibt es kein 1:1-Gegenstück mit offenem,
schlüssellosem Zugang.

---

## 1. Landbedeckung Europa (Ersatz für NLCD)

### 1.1 Was nicht geht

Alle folgenden Hosts liefen heute in Timeouts (25–40 s) oder Resets, wie bei dir:

- `image.discomap.eea.europa.eu`, `copernicus.discomap.eea.europa.eu`, `bio.discomap.eea.europa.eu`,
  `land.discomap.eea.europa.eu`, `sdi.eea.europa.eu`, `land.copernicus.eu` (alle Timeout; `www.eea.europa.eu` selbst: 200).
- `services.terrascope.be`, `globalland.vito.be` (Verbindung zurückgesetzt, HTTP/2 INTERNAL_ERROR), `geoserver.vito.be` (DNS-Fehler).
  Damit scheidet die Terrascope-WMS-Route aus.
- Corine 2018 über EEA ist von dieser Verbindung aus **nicht verfügbar**. Ein erneuter Test aus einem anderen Netz wäre
  sinnvoll (Geoblocking/Ausfall nicht unterscheidbar).

### 1.2 Empfehlung: ESA WorldCover 2021 über AWS-COG (reine Standardbibliothek machbar)

- Host: `https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_<TILE>_Map.tif`,
  Kachelname z. B. `N51E009` (3°×3°-Raster). Kachelliste: `.../v200/2021/esa_worldcover_grid.geojson` (HTTP 206 geprüft).
- Verifiziert (HTTP 206 mit `Range`): Kachel `N51E009` ist 85 525 178 Bytes groß und ein **tiled GeoTIFF mit Overviews**.
  Gelesen mit reinem Python (`struct`): Byte-Order little-endian, IFD 0 = 36000×36000, Kachelgröße 1024×1024,
  Compression 8 (Deflate), Predictor 1 (keiner). Overviews IFD 1–6: 18000, 9000, 4500, 2250, 1125, 562 Pixel.
- Das kleinste Overview (562×562, rund 0,005° je Pixel, grob 0,6 km N-S) ist **eine** Kachel mit 66 947 Bytes
  (Offset 27 560). Ein einziger `Range`-Request, `zlib.decompress`, fertig: 1 048 576 Bytes = 1024×1024 Bytes, davon 562×562 genutzt.
- Die Klassencodes bleiben **exakt** erhalten (ich fand nur die gültigen Werte 10, 30, 40, 50, 60, 80, 90):
  10 Baumbedeckung, 20 Strauch, 30 Grasland, 40 Ackerland, 50 Bebaut, 60 Kahl/spärlich, 70 Schnee/Eis, 80 Gewässer,
  90 Feuchtgebiet (Kraut), 95 Mangroven, 100 Moos/Flechten (Klassenbedeutung aus dem Produktstandard, nicht von der Datei gelesen).
- Aufwand für Deutschland: 3°-Kacheln N45–N54 × E003–E015, höchstens 20 Kacheln, ca. 1,3 MB bei Overview 6.
  Für feinere Anteile (z. B. Siedlungsanteil je Hex) lieber Overview 3 oder 4 lesen (4500 oder 2250 Pixel, 25 bzw. 9 Kacheln je Overview)
  und je Hex die Anteile zählen. Das Overview-Resampling (Nearest oder Modus) habe ich **nicht** geprüft.
- Stolpersteine: Das Projektionssystem der Kachel (vermutlich EPSG:4326) habe ich nicht aus den GeoKeys gelesen, sondern aus der Kachelgröße
  (36000 px für 3°) geschlossen. Lizenz CC BY 4.0 laut Produktwissen, **nicht** auf der Quellseite geprüft.
  Bei Hexgröße ~1600 km² (rund 220 Hexe für Deutschland) reicht die Auflösung bei weitem.

### 1.3 Weitere funktionierende Wege

| Weg | Ergebnis heute | Antwortformat, Klassenrückgewinnung | Grenzen |
|---|---|---|---|
| DLR EOC WMS `https://geoservice.dlr.de/eoc/land/wms`, Layer `CORINE_LAND_COVER_<1990\|2000\|2006>_1000x1000_ETRS89` (auch 250 m, 100 m, LAEA) | verifiziert, HTTP 200, GetMap-PNG 169 KB in 0,8 s | **8-bit-Palettenbild** (PLTE 39 Einträge, tRNS), mit `zlib` dekodierbar; Index → CLC-Code über Legende (GetLegendGraphic nicht getestet) | **Nur Deutschland** (Europa-Bbox: ~95 % transparent), nur Stände 1990/2000/2006, nicht 2012/2018 |
| NASA GIBS WMS `https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi`, Layer `MODIS_Combined_L3_IGBP_Land_Cover_Type_Annual`, `TIME=2001..2024-01-01` | verifiziert, HTTP 200, PNG | RGBA-PNG mit **16 Farben** (14 IGBP-Klassen plus Ränder), exakt unterscheidbar; Farbe → IGBP-Klasse braucht eine Farbtabelle (die GIBS-Colormap-URL `colormaps/v1.3/...xml` lieferte 404, Legende nicht beschafft) | rund 500 m, global (ganz Europa in einer Abfrage); nur 17 IGBP-Klassen, Siedlung grob |
| BKG WMS `https://sg.geodatenzentrum.de/wms_clc5_2018`, Layer `clc5` | GetMap 200, GetFeatureInfo liefert `clc18 = 111` (verifiziert) | GetMap-Bild ist **stilisiert** (374 383 verschiedene Farben, antialiased), Farb→Code-Umkehr **nicht zuverlässig**; Klassencode nur per GetFeatureInfo je Punkt | Corine 2018 in 5-ha-Auflösung, nur DE; nutzbar nur für Punktabfragen (z. B. 1–25 je Hex) |

Empfehlung: WorldCover als Standard (europaweit, exakte Codes). Corine-Klassen (für Bezug zu NLCD-ähnlichen Klassen)
nur, wenn EEA-Hosts von der Zielumgebung aus erreichbar sind.

---

## 2. NUTS 3 → Eurostat-Metropolregion

- **Datei gefunden:** `https://ec.europa.eu/eurostat/documents/4313761/4311719/Metro-regions-NUTS-2016.xlsx`
  (verlinkt von `https://ec.europa.eu/eurostat/web/metropolitan-regions/methodology`). HTTP 200, 28 747 Bytes, 2026-11-26.
  Der von dir genannte Name mit „2021“ existiert nicht, der Dateiname trägt weiterhin „2016“.
- **Inhalt (verifiziert):** Blatt „List of 2016 metroregions“: Spalten `NUTS_ID`, `MREG_CODE`, `Country code`,
  `Name of the metro region`; 564 NUTS-3-Zeilen, 289 Metros; **Deutschland: 209 NUTS-3-Regionen in 69 Metros**
  (z. B. `DE001MC` Berlin, `DE038M` Ruhrgebiet). Blatt „Change log“: Version 3 (Serial 43850 = 2020-01-16).
  Format: XLSX (kleiner XLSX-Leser reicht, Shared Strings).
- **Gegenprobe (verifiziert):** Eurostat-Tabellen `met_pjangrp3` und `met_10r_3gdp` verwenden die Dimension **`metroreg`**
  (nicht `geo`) mit denselben Codes: 288 von 289 Codes der Datei stimmen überein (Ausnahme `UK550M`).
  `met_pjangrp3` hat für `DE001MC` Daten für 2023.
- **NUTS-Versionen (Stolperstein):**
  - gegen GISCO NUTS 2021 fehlen zwölf IDs, alle außerhalb Deutschlands (BE322, HR041–043, ITG27, NO011/012/043/051, UKK21, UKN13/14);
    für Deutschland passt die Datei zu NUTS 2021 vollständig.
  - gegen **NUTS 2024**: `DEG0F` fehlt (Thüringen-Reform: 2021→2024 entfallen DEG04, DEG0B, DEG0F, DEG0H, DEG0I, DEG0N, DEG0P;
    neu DEG0Q–DEG0V). Die betroffenen Thüringer Metros (z. B. Erfurt `DE032M`) müssen von Hand auf die neuen IDs
    umgeschrieben werden (welche Metros genau betroffen sind, habe ich nicht ausgewertet).
- **Alternative/Ergänzung:** GISCO `URAU_LB_2021_4326.geojson` trägt je Stadt `FUA_CODE` und `NUTS3_2021`
  (Stadt → NUTS 3 → FUA). Das ist keine Metro-Typologie, aber eine zweite, offiziell gepflegte Zuordnung.
- **TERCET-Flatfiles** (`gisco-services.ec.europa.eu/tercet/`): Seite ist eine Single-Page-App, Dateilinks nicht gefunden.
  Geratene URLs lieferten nur die SPA-Startseite (HTTP 200, 855 Bytes). **Nicht verifiziert, nicht nutzen.**
- **Lizenz:** Eurostat-Standard (CC BY 4.0), auf der Dateiseite nicht gesondert geprüft.

---

## 3. Deutsche Kreisdaten (Linsen)

### 3.1 Regionalstatistik.de (GENESIS)

- `https://www.regionalstatistik.de/genesisws/rest/2020/helloworld/logincheck` → **405** auf GET.
- Hinweis auf der Anmeldeseite (verifiziert, gelesen): Seit **2025-05-19** ist der Webservice nur nach kostenloser
  Registrierung nutzbar; SOAP/XML und die GET-Methode der REST-Schnittstelle werden mit dem Update am **2025-11-27** abgeschaltet,
  nur POST bleibt. Ohne Konto geht der Webservice also nicht.
- Gastzugang habe ich **nicht** probiert (Zugangsdaten eintragen würde ich nicht tun). Das Web-Frontend
  `https://www.regionalstatistik.de/genesis/online` antwortet 200, ein anmeldefreier CSV-Export ist **nicht belegt**.
- Zensus-2022-Datenbank `https://ergebnisse.zensus2022.de/datenbank/online/` (200, Weboberfläche); API-Pfad antwortet 405 auf POST ohne Anmeldung.

### 3.2 Anmeldefreie Alternativen (alle verifiziert)

| Quelle | URL (Beispiel) | Format | Ebene | Stand | Lizenz | Hinweis |
|---|---|---|---|---|---|---|
| **Zensus 2022 Gitterdaten** | `https://www.destatis.de/static/DE/zensus/gitterdaten/<Thema>.zip`, Seite `https://www.zensus2022.de/DE/Ergebnisse-des-Zensus/gitterzellen.html` | ZIP mit CSV (10 km, 1 km, 100 m) + XLSX-Beschreibung, Semikolon, Dezimalkomma | **Raster**, Gitter EPSG:3035 (LAEA), Spalten `GITTER_ID_1km;x_mp_1km;y_mp_1km;…` | Zensus 15.05.2022 | „freie Nutzung (mit Namensnennung)“ lt. Seite | 1-km-CSV ist klein (Bevölkerung 10,8 MB, Eigentümerquote 11,2 MB, Miete 7,9 MB, Religion 13,1 MB entpackt); 100-m-CSV 73–184 MB, nicht nötig. Zeichen `KLAMMERN`/`–` zeigen Geheimhaltung. Umrechnung LAEA → WGS84 nötig (Formeln in reinem Python). |
| Themen im Raster, je ZIP geprüft | `Zensus2022_Bevoelkerungszahl.zip` (18,5 MB), `Eigentuemerquote_in_Gitterzellen.zip` (17,0 MB), `Durchschnittliche_Nettokaltmiete_und_Anzahl_der_Wohnungen.zip` (11,0 MB; Spalten `durchschnMieteQM`, `AnzahlWohnungen`), `Religion.zip` (27,7 MB; römisch-katholisch, evangelisch, sonstige), `Auslaenderanteil_in_Gitterzellen.zip`, `Durchschnittsalter_in_Gitterzellen.zip`, `Leerstandsquote_in_Gitterzellen.zip`, `Anteil_ab_65-jaehrige_in_Gitterzellen.zip` | | | | | Die ersten vier habe ich vollständig geladen und geöffnet; die letzten vier nur per HEAD (HTTP 200, `application/zip`). Alle Links stehen auf der Zensus-Seite; in der Linkliste fand ich keine Raster zu Bildung oder Einkommen. |
| **INKAR 2025 (BBSR)** | `https://www.bbr-server.de/imagemap/inkar/download/inkar_2025.zip` (auch 2021, 2022, 2024) | ZIP **433,8 MB**; Inhalt (per Range-Lesen des ZIP-Verzeichnisses): `inkar_2025.csv` (ZIP64, Größe unbekannt, komprimiert 427 MB), `Indikatorenübersicht (INKAR 2025).xlsx`, `BBSR_Raumgliederungen_Referenz_2023.xlsx`, `Readme.txt` | Kreise u. a.; Gebietsstand 31.12.2023 (lt. Seite) | Datei 2025-08-13 | BBSR-Nutzungshinweise: **nicht kommerzielle** Nutzung ausdrücklich begrüßt, sonst nur nach Bedingungen; **Lizenzrisiko** | Deckt Einkommen, Bildung, Arbeitslosigkeit, Alter, Wohneigentum usw. ab (Indikatorenliste nicht ausgewertet). Streaming per `zipfile` + `zlib` möglich, aber 400+ MB, daher nur einmalig laden und in kleine JSON-Dateien herunterbrechen. |
| **Bundeswahlleiterin BTW 2025** | `https://www.bundeswahlleiterin.de/bundestagswahlen/2025/ergebnisse/opendata/btw25/csv/kerg2.csv` (1,8 MB); `.../kerg.csv`; Strukturdaten `https://bundeswahlleiterin.de/dam/jcr/181f9e38-38db-4f64-991c-8141dfa0f2cb/btw2025_strukturdaten.csv` (98 KB); Gemeinde→Wahlkreis `…/aa868597-0e60-476c-bd2b-279c1e9a142a/btw25_wkr_gemeinden_20241130_utf8.csv` (1,4 MB) | CSV, Semikolon, UTF-8 mit BOM, 9 Kopfzeilen, Dezimalkomma | **Wahlkreise (299), Länder, Bund** — **nicht Kreise** | endgültig, Stand 2025-03-14 | Datenlizenz Deutschland – Namensnennung 2.0 | Strukturdaten (Ausländeranteil, Alter, Einkommen, Arbeitslosigkeit usw. aus BA-Rohdaten) nur je Wahlkreis. Für Kreise muss man über die Gemeinde-Zuordnung aggregieren (Gebietsstand 2024-11-30). |
| **BNetzA Breitbandatlas/Gigabit-Grundbuch** | `https://data.bundesnetzagentur.de/Bundesnetzagentur/GIGA/DE/Breitbandatlas/Downloads/bba_06_2026.xlsx` (13,6 MB, Last-Modified 2026-11-06) | XLSX, 13 Blätter (u. a. Privathaushalte, Fläche, Schulen, Schienenwege; Kennzahl in % je ≥16/≥30/≥50/≥100 Mbit/s usw.); Zeile je **Bund/Land/Kreis/Gemeinde** mit AGS | Kreis + Gemeinde (Blatt „Privathaushalte“: 11 431 Zeilen) | Festnetz/Mobilfunk 06.2026, Infrastruktur 08.2026 | Lizenz nicht geprüft | Zusätzlich Gitterzellen-GeoPackage (311 MB) – SQLite-Lesen per `sqlite3` möglich, aber nicht getestet. |
| **VGR der Länder** (Einkommen auf Kreisebene) | `https://www.statistikportal.de/sites/default/files/2026-11/vgrdl_r2b3_bs2025.xlsx` (1,9 MB; Reihe 2 Band 3, 1995–2024, Berechnungsstand August 2025); Band 2 `…/2026-07/vgrdl_r2b2_bs2025.xlsx` (nicht geöffnet) | XLSX, 19 Blätter, Tabellen 1.1–3 | Kreise | 2024 | nicht geprüft | Blattstruktur geöffnet, Tabellenköpfe nicht ausgewertet. |
| **Gemeindeverzeichnis** | `https://www.destatis.de/DE/Themen/Laender-Regionen/Regionales/Gemeindeverzeichnis/Administrativ/Archiv/GVAuszugQ/AuszugGV4QAktuell.xlsx` (Last-Modified 2026-01-08, HEAD 200) | XLSX | Gemeinde/Kreis (AGS) | | Datenlizenz Deutschland (nicht geprüft) | nur Kopf geprüft; Inhalt nicht ausgewertet. |
| **Eurostat LAU↔NUTS** | `https://ec.europa.eu/eurostat/documents/345175/501971/EU-27-LAU-2025-NUTS-2024.xlsx/574c9e4a-2dae-99fe-5510-3fd18d8e90c2?t=1771601900130` (20 MB) | XLSX mit Blatt je Land; Blatt `DE`: Spalten `PERIOD, NUTS3, LAU CODE (= AGS 8-stellig), POPULATION, TOTAL AREA (m2), DEGURBA, COASTAL AREA, CITY ID` | Gemeinde ↔ **NUTS 3 (2024)** ↔ Urban-Audit-Stadt | 2024/2025 | Eurostat | **Das ist die Brücke AGS ↔ NUTS 3.** AGS-Kreis = erste 5 Stellen. |
| GISCO LAU CSV | `https://gisco-services.ec.europa.eu/distribution/v2/lau/csv/LAU_RG_01M_2023_4326.csv` (6,8 MB) | CSV: `GISCO_ID, CNTR_CODE, LAU_ID, LAU_NAME, POP_2023, POP_DENS_2023, AREA_KM2` | Gemeinde, ohne Geometrie | 2023 | GISCO | `LAU_ID`-Länge uneinheitlich, nicht ausgewertet. |

### 3.3 Nicht abschließend geklärt

- **Bundesagentur für Arbeit:** Kreis-Arbeitslosenquote gibt es monatlich als PDF (Suchtreffer). Eine Suche zeigte, dass seit Dezember 2025
  eine API mit CSV für Arbeitslose/Arbeitslosenquote (Kreise und kreisfreie Städte) bestehen soll; die Seite
  `https://statistik.arbeitsagentur.de/DE/Statischer-Content/Service/API/API-ALO.html` (200) habe ich geöffnet, aber **keinen Endpunkt** extrahiert. Nutzungsbedingungen nicht geprüft. Ersatz: INKAR, Wahlkreis-Strukturdaten, Eurostat NUTS 2.
- **Regionalatlas:** `https://regionalatlas.statistikportal.de/` antwortet 200, Download-Link nicht gefunden.
- **GovData:** CKAN-API `https://www.govdata.de/ckan/api/3/action/package_search?...` antwortet 200 (nur zur Suche geeignet).
- **Zensus 2022 Gebäude-/Wohnungsdaten auf Kreisebene (nicht Raster):** nur über die Zensus-Datenbank, anmeldefreier Bulk-Export nicht belegt.

---

## 4. Zusätzliche Eurostat-Tabellen (NUTS 3 / NUTS 2)

Abruf: `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/<CODE>?format=JSON&lang=en&geo=<ID>&sinceTimePeriod=2015`
(für Berlin `DE300` bzw. `DE30`), HTTP 200 am 2026-11-26. „Letztes Jahr“ = letztes Jahr mit tatsächlichen Werten für die Testregion.

**Brauchbar (verifiziert):**

| Tabelle | Inhalt | Ebene | Letztes Jahr |
|---|---|---|---|
| `demo_r_d3dens` | Bevölkerungsdichte | NUTS 3 | 2024 |
| `demo_r_pjanaggr3` | Bevölkerung nach Altersgruppe/Geschlecht | NUTS 3 | 2025 |
| `demo_r_gind3` | Bevölkerungsänderung (Geburten, Sterbefälle, Wanderung u. a., 11 Indikatoren) | NUTS 3 | 2025 |
| `nama_10r_3gdp` | BIP | NUTS 3 | 2023 |
| `nama_10r_3gva` | Bruttowertschöpfung (15 NACE-Gruppen) | NUTS 3 | 2023 |
| `nama_10r_3empers` | Erwerbstätige (15 NACE-Gruppen) | NUTS 3 | 2024 |
| `tour_occ_nin3` | Übernachtungen | NUTS 3 | 2025 |
| `reg_area3` | Fläche | NUTS 3 | 2026 |
| `urb_cpop1` | Bevölkerung Städte (969 Städte, 151 in DE) | Stadt | 2025 |
| `met_pjangrp3`, `met_10r_3gdp` | Metro-Regionen | `metroreg` | 2023 (Bevölkerung) |
| `nama_10r_2gdp` | BIP | NUTS 2 | 2024 |
| `nama_10r_2hhinc`, `tgs00026` | Haushaltseinkommen, verfügbares Einkommen | NUTS 2 | 2023 |
| `nama_10r_2coe` | Arbeitnehmerentgelt | NUTS 2 | 2023 |
| `edat_lfse_04` | Bildungsstand (ISCED, Alter) | NUTS 2 | 2025 |
| `lfst_r_lfu3rt` | Arbeitslosenquote nach Bildung | NUTS 2 | 2025 |
| `lfst_r_lfur2gac` | Arbeitslosenquote nach Geburtsland (Ausländer-Proxy) | NUTS 2 | 2025 |
| `ilc_peps11n` | Armuts-/Ausgrenzungsgefährdung | NUTS 2 | 2025 |
| `demo_r_d2jan`, `demo_r_find2`, `demo_r_mlifexp` | Alter, Fertilität, Lebenserwartung | NUTS 2 | 2025 / 2024 / 2024 |
| `hlth_cd_ysdr2` | Sterberate nach Todesursache | NUTS 2 | 2023 |
| `rd_e_gerdreg` | F&E-Ausgaben nach Sektor | NUTS 2 | 2023 |
| `tour_occ_nin2`, `tour_cap_nuts2` | Übernachtungen, Betten | NUTS 2 | 2025 |
| `lan_use_ovw` | Flächennutzung (LUCAS) | NUTS 2 | 2022 |
| `tran_r_net` | Straßen-/Schienen-/Wasserwegelänge | NUTS 2 | 2025 |
| `cult_emp_reg` | Kulturbeschäftigung | NUTS 2 | 2024 |

**Nicht oder nur eingeschränkt brauchbar (Abruf 200, aber leer oder veraltet):**
`pat_ep_rtot`, `pat_ep_ntot` (Patente: Zeitreihe endet 2017, keine aktuellen Werte), `isoc_r_broad_h` (Breitband Haushalte: leer),
`hlth_rs_bdsrg2`, `hlth_rs_prsrg` (Krankenhausbetten/Personal NUTS 2: für `DE30` leer, Berlin evtl. nicht enthalten),
`tour_cap_nuts3` (leer), `lfst_r_ergau` (leer), `tran_r_avpa_nm` (nur bis 2020), `crim_gen_reg` (lückenhaft: 2019, 2023, 2024), `agr_r_accts`/`tran_r_veh` (404).
Urban-Audit-Tabellen `urb_cecfi`, `urb_clma`, `urb_cpopcb`, `urb_ctran`, `urb_clivcon`: Abfrage mit Städte-Filter antwortete 400 (Parameter nicht ermittelt), **nicht geprüft**, nicht als „nicht vorhanden“ werten.

**Stolpersteine:**
- **NUTS-Versionen mischen sich:** `nama_10r_3gdp` führt für Thüringen den Code `DEG0Q` (NUTS 2024) mit Werten, `DEG0F` (NUTS 2021) ohne; `demo_r_pjanaggr3` führt beides.
  → Pipeline braucht eine Tabelle mit alten und neuen Thüringer NUTS-3-Codes.
- Große Tabellen liefern **HTTP 413**, wenn nicht nach `geo` gefiltert wird (z. B. `urb_cpop1`, `lfst_r_lfu3rt`, `mar_go_am_de`).
  Dann die TSV-Bulkdatei nehmen: `…/sdmx/2.1/data/<CODE>?format=TSV&compressed=true` (`urb_cpop1` 2,1 MB, `mar_go_aa` 0,2 MB, `mar_go_am_de` 6,4 MB, `avia_tf_apal` 3,8 MB, `avia_gooa` 33,9 MB geladen).
- Fehlwerte als `:`, Flaggen in Folgespalten (z. B. `u`).

---

## 5. Kraftwerke mit Koordinaten

- **BNetzA-Kraftwerksliste hat keine Koordinaten und keine PLZ/Ort.** CSV: `…/Kraftwerksliste/_DL/Kraftwerksliste_CSV.csv?__blob=publicationFile&v=11`
  (HTTP 200, 694 KB, Datenstand 2026-11-05, Quelle MaStR; ab 10 MW je Standort, daneben aggregierte Zeilen).
  Spalten: `EinheitMastrNummer, Anlagenbetreiber, Anzeigename, Bundesland, Land, Jahr_Inbetriebnahme, Jahr_Stilllegung, Kraftwerksstatus, Energietraeger,
  Hauptbrennstoff, Waermeauskopplung_KWK, Erneuerbarer_Energietraeger, Bruttoleistung_MW, Nettonennleistung_MW, Technologie_Stromerzeugung,
  Volleinspeisung_Teileinspeisung, Spannungsebene, Anschlussnetzbetreiber, Bestandteil_Grenzkraftwerk, Grenzkraftwerk_Nettonennleistung_MW`.
  Zeichensatz in meiner Ausgabe teils verstümmelt (Umlaute) – Kodierung vor dem Einlesen klären. Geokodierung wäre nur über den Anzeigenamen möglich, nicht verlässlich.
  XLSX-Variante: `…/_DL/Kraftwerksliste.xlsx?__blob=publicationFile&v=18` (nicht geöffnet).
- **MaStR-Gesamtexport** (`download.marktstammdatenregister.de`): Startseite antwortet 200 ohne Inhalt, Dateiname dynamisch; Koordinaten und Größe **nicht geprüft** (laut Auftraggeber sehr groß).
- **WRI Global Power Plant Database v1.3** (verifiziert): `https://wri-dataportal-prod.s3.amazonaws.com/manual/global_power_plant_database_v_1_3.zip`
  (4,2 MB; CSV mit `latitude`, `longitude`, `capacity_mw`, `primary_fuel`, `commissioning_year`, `owner`). 34 936 Anlagen weltweit;
  Europa: Deutschland 1 309 (davon 735 Solar, 180 Gas, 112 Wasser, 96 Kohle, 25 Wind), Frankreich 2 155, Spanien 829, Portugal 469,
  Tschechien 462, Italien 396, Polen 189. **Datenstand ca. 2019/2021**, Lizenz CC BY 4.0 (aus Wissen, Datei nicht auf Lizenz geprüft). Große Anlagen sind vorhanden, aktuelle Zubauten fehlen.
- **OPSD** (verifiziert): `https://data.open-power-system-data.org/conventional_power_plants/2020-10-01/conventional_power_plants_EU.csv` (1,3 MB),
  `…_DE.csv` (317 KB); Spalten u. a. `name, company, postcode, city, country, capacity, energy_source, technology, chp, commissioned, lat, lon, eic_code`.
  Stand 2020-10-01 (veraltet), Lizenz CC BY 4.0 (nicht geprüft).
- **JRC-PPDB-OPEN** (verifiziert via Zenodo-API, Record 3574566): `JRC-PPDB-OPEN.ver1.0.zip` (1,3 MB), CC BY 4.0, 2019-12-13. (Zenodo war zwischendurch 503, später wieder erreichbar.)
- **Global Energy Monitor – Global Integrated Power Tracker:** Download-Seite antwortet 200, der Download läuft über ein Formular (Antibot-Formularelement im Seitentext). **Automatisierter Abruf nicht belegt.**
- **Overpass (OSM `power=plant`):** am Testtag 406/502 (überlastet). Nicht als Pipeline-Quelle geeignet.
- **GeoNames `DE.zip`** (verifiziert, 388 KB): `DE.txt`, 23 297 Zeilen, tabulatorgetrennt: Land, PLZ, Ort, Bundesland, Kürzel, Landkreis-Name, Kreisschlüssel (z. B. `12066`), Breite, Länge, Genauigkeit.
  Als PLZ-Geokodierer brauchbar (inkl. Kreisschlüssel), aber nur nutzbar, wenn eine Quelle PLZ führt (WRI/OPSD haben Koordinaten, BNetzA hat gar nichts).

Fazit: Wer aktuelle deutsche Kraftwerke mit Koordinaten will, kommt an MaStR nicht vorbei; für ein Pilotprojekt reicht WRI (+ OPSD) als gut bestückter Stand 2019/2020.

---

## 6. Städte

- **Definition europaweit (Vorschlag):** Urban-Audit-Städte aus `urb_cpop1` (Eurostat, 969 Städte/Greater Cities, DE 151 Codes inkl. `DE` Gesamt, Bevölkerung bis 2025)
  plus Punkt-Koordinaten aus GISCO `URAU_LB_2021_4326.geojson` (708 KB, 1 328 Punkte; DE: 133 Städte `C`, 89 FUA `F`).
- **Anschluss an NUTS 3:** Feld `NUTS3_2021` direkt im URAU-Punkt. Zusätzlich Blatt `DE` der LAU-Tabelle mit `CITY ID` je Gemeinde (verifiziert).
- **Anschluss an Metro:** über `NUTS3_2021` → `Metro-regions-NUTS-2016.xlsx` (Abschnitt 2); `FUA_CODE` als Kontrolle.
- **Join-Qualität (verifiziert):** Von 151 deutschen Codes in `urb_cpop1` hat der 2021er URAU-Punktdatensatz 133 (fehlend z. B. `DE028C`, `DE045C`, `DE048C`, `DE050C`);
  Ausweg: `URAU_LB_2020_4326.geojson` (597 KB, ebenfalls erreichbar) oder GeoNames-Namensabgleich. Insgesamt 718 von 969 Codes passen europaweit.
- **GeoNames `cities15000.zip`** (vom Auftraggeber verifiziert, 3,4 MB): einheitlich, Einwohner und Koordinaten, **ohne** NUTS-Bezug (Punkt-in-Polygon nötig), politisch nicht an die Urban-Audit-Definition gebunden.
  Empfehlung: Urban Audit als Kern (amtlich, passt zu Eurostat-Tabellen), GeoNames nur als Ergänzung.
- **Gemeinden:** Eurostat-LAU-Tabelle liefert Einwohner und Fläche je Gemeinde (AGS), GISCO-LAU-CSV ebenso (nur Punkte nötig? Geometrie ist dort nicht enthalten).

---

## 7. Infrastruktur

- **Häfen:**
  - Tonnage: Eurostat `mar_go_aa`, Bulk-TSV 200 541 Bytes, 2026-11-26; Hafencodes wie `DE_1DEHAM`, **bis 2025** (Hamburg Ein-/Ausgang 2025 ca. 60 Mio. t Eingang laut Spalte; Werte in `THS_T`).
    Deutschland: 124 Hafen-Einträge `DE_1…`.
  - Koordinaten: UN/LOCODE (GitHub `datasets/un-locode`, `…/data/code-list.csv`, 7,3 MB, 200; Format `5331N 00956E`). Mapping über den Code ohne führende Ziffer (`DEHAM`).
    **81 von 132** deutschen Codes haben eine Koordinate (europaweit 1 147 von 1 701). Offizielle UNECE-Seite liefert 403.
  - Zusatz: Natural Earth `ne_10m_ports.geojson` (279 KB) und `ne_10m_ports.zip`, 200.
  - Hafen↔Partner-Flüsse: `mar_go_am_de` (Bulk-TSV, 6,4 MB; Dimensionen `par_mar`, `rep_mar`, `cargo`).
- **Flughäfen:** Eurostat `avia_paoa` (60 MB, Auftraggeber), `avia_tf_apal` (3,8 MB, bis 2026-Q3), `avia_gooa` (Fracht, 33,9 MB); Koordinaten OurAirports
  `https://davidmegginson.github.io/ourairports-data/airports.csv` (12,8 MB, 86 395 Zeilen; Spalten u. a. `ident, type, latitude_deg, longitude_deg, iso_country, scheduled_service, icao_code, iata_code`).
  Deutschland: 1 435 Einträge (22 `large_airport`, 53 `medium_airport`, 766 `small_airport`, 39 mit Linienverkehr). Der Eurostat-Flughafencode (`DE_EDDF`) enthält den ICAO-Code → direkter Join auf `icao_code` (Join nicht ausprobiert).
- **Straßen/Schienen:** Natural Earth 10m `ne_10m_roads.geojson` (50,5 MB, 56 600 Linien weltweit, 1 151 berühren die Deutschland-Bbox) und
  `ne_10m_railroads.geojson` (25 413 Linien, 2 910 in der Bbox). Das ist verallgemeinertes Liniennetz (Autobahnen/Hauptstraßen/Hauptstrecken), für ein Hex-Raster mit ~1600 km² ausreichend; Dichte nach Regionen schwankt.
  Keine Prüfung der Attribute („type“, „electric“, „category“ sind vorhanden).

---

## 8. Spätere Abschnitte (Kurzbewertung)

- **Hochschulen:** ETER (europäisch, Standorte, Studierende, F&E): Hauptseite leitet um (301), Download-URL nicht gefunden (Rateversuch 404). Deutsche Alternativen: Hochschulkompass (503), Destatis-Hochschulstatistik.
  Machbarkeit offen; Regionalproxy bis dahin `rd_e_gerdreg`.
- **Wunder / UNESCO-Welterbe:** Offizielle XML/CSV (`whc.unesco.org/en/list/xml`) liefert 403 (Bot-Schutz). Wikidata-SPARQL (`query.wikidata.org`, Property `P757`) antwortet 200 mit Koordinaten (Punktgeometrie in WKT);
  mein einfaches Land-Filter lieferte aber 424 statt rund 55 Treffer, braucht also Nachfilterung (z. B. nur Sites, nicht Komponenten). Nationalparks: EEA-Hosts nicht erreichbar, Protected Planet nur Webseite (200).
- **Militärstandorte:** Keine offene Gesamtliste gefunden (nur Bundeswehr-Standortinformationen, nicht geprüft). OSM-Abfrage wäre die Alternative, Overpass aber unzuverlässig.
- **Handelsströme zwischen Regionen:** Offen belegt sind nur Seehäfen (Hafen↔Partnerland). Regionale Straßen-/Schienenströme (NUTS 2/3) habe ich nicht gefunden (`tran_r_frgo_nm` 404). Praktische Variante: eigenes Gravitationsmodell aus BIP und Entfernung, klar als Modell kennzeichnen.
- **Naturkatastrophen:** EM-DAT (`emdat.be`, 200) verlangt Konto, nicht getestet. Copernicus-EMS-Aktivierungen und Eurostat nicht geprüft. Kein FEMA-Gegenstück gefunden.
- **Bergbau/Rohstoffe:** Keine offene, einheitliche Liste geprüft (Minerals4EU/EGDI, BGR ohne Test). Für Deutschland wenige Braunkohle-Tagebaue, evtl. manuell kuratierbar.
- **Religion:** Zensus 2022 Raster „Religion“ (verifiziert, nur DE: römisch-katholisch, evangelisch, sonstige/keine). Europa: keine vergleichbare, anmeldefreie Quelle geprüft.
- **Gesundheit:** Eurostat NUTS 2: Lebenserwartung (2024), Sterberaten (2023), Armut/Ausgrenzung (2025). Krankenhausbetten NUTS 2 für Berlin leer (Abschnitt 4). Deutschland-Kreis: INKAR.

---

## 9. Risiken und offene Punkte

1. **EEA-/VITO-Dienste sind von dieser Verbindung nicht erreichbar.** Corine 2018 (offiziell) und die Terrascope-WorldCover-WMS entfallen. Offen: ob das ein Ausfall, Geoblocking oder ein Netzproblem ist. Ersatz: WorldCover-COG bei AWS (verifiziert).
2. **WorldCover-Details ungeprüft:** Overview-Resampling, Georeferenzierung (GeoKeys), Lizenztext. Zusätzlicher Aufwand: TIFF-IFD-Leser (ca. 80 Zeilen) – machbar mit `struct` + `zlib`.
3. **NUTS-Versionen:** Metro-Tabelle ist NUTS 2016; Eurostat-Tabellen mischen 2021- und 2024-Codes (Thüringen: 7 Codes weg, 6 neu); NUTS 2027 ist angekündigt (Eurostat-Seite). Eine Versions-Zuordnungstabelle ist Pflicht.
4. **Regionalstatistik.de braucht Registrierung** (Webservice), GET abgeschaltet. Kein Gastzugang geprüft. Die Kreislinsen müssen daher aus INKAR, VGR der Länder, Zensus-Raster, Breitbandatlas und Eurostat kommen.
5. **INKAR:** 434 MB, ZIP64-CSV, BBSR-Nutzungshinweise nur für nicht kommerzielle Zwecke begrüßt → Lizenz klären, bevor INKAR-Werte im Spiel veröffentlicht werden.
6. **Wahlergebnisse und BA-Strukturdaten liegen nur je Wahlkreis vor, nicht je Kreis**; Aggregation über Gemeinde-Wahlkreis-Datei (Stand 2024-11-30) nötig, mit Teilungsproblemen bei Wahlkreisen, die Kreisgrenzen kreuzen.
7. **BNetzA-Kraftwerksliste ohne Koordinaten.** Aktuelle Koordinaten nur im MaStR-Gesamtexport (nicht geprüft, sehr groß). Als Pilot WRI/OPSD (Stand 2019/2020).
8. **Zensus-Raster:** LAEA-Koordinaten (EPSG:3035) müssen in reinem Python nach WGS84 umgerechnet werden; Dezimalkomma; Geheimhaltungszeichen (`KLAMMERN`, `–`); nur Deutschland. 100-m-Dateien (bis 184 MB) nicht notwendig.
9. **Branchentiefe:** Eurostat NUTS 3 trägt nur grobe NACE-Gruppen → Linsen „Nahrung/Produktion/Wissenschaft/Kultur“ aus dem Original nur grob nachbildbar; feinere Kreisdaten nur über BA/INKAR (Zugang nicht abschließend geklärt).
10. **Fehlende Entsprechungen:** Veteranen, Militär (Personal, Ausgaben, Anlagen), Katastrophen-Deklarationen und Milliardenschäden, Shale-Plays, Kohle-Mine-Produktion haben keine offene Entsprechung (Abschnitt 0). Diese Linsen/Wunder müssen entfallen oder neu erfunden werden.
11. **Instabile/blockierte Dienste am Testtag:** UNESCO 403, Overpass 502/406, Hochschulkompass 503, Zenodo zeitweise 503, GIBS-Colormap-URL 404.
12. **Nicht geprüfte Lizenzen:** WorldCover, DLR-Corine, GIBS, BNetzA (Breitband, Kraftwerke), VGR der Länder, Gemeindeverzeichnis, OurAirports, GeoNames (üblich CC BY 4.0), UN/LOCODE, WRI/OPSD/JRC (CC BY 4.0 laut Metadaten, nur JRC über Zenodo-API bestätigt). Vor Veröffentlichung eine Lizenzprüfung je Datei nachholen.
13. **Hafen-Koordinaten:** 51 von 132 deutschen Hafencodes ohne UN/LOCODE-Koordinate; Eurostat-Binnenhäfen/Pseudocodes (`DE_1`, `DE_0…`) separat behandeln.
14. **Datenmengen/Politeness:** Mehrere Quellen sind groß (INKAR 434 MB, Breitband-Gitter 311 MB, avia_paoa 60 MB, LAU-XLSX 20 MB). Die Pipeline sollte lokal cachen und prüfsummieren wie im Original.
