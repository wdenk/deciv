# Portierungsanalyse usaciv → Deutschland/Europa (erster Abschnitt)

Stand: 26.11.2026. Grundlage ist der entpackte Quellcode unter
`/private/tmp/claude-501/-Users-jol--claude-spares-spare-Wk4Wg2/3a279a49-f617-4f4e-a6b4-09a44b198bba/scratchpad/usaciv/usaciv`.
Pfadangaben unten sind relativ zu diesem Verzeichnis. Aus dem Quellverzeichnis wurde nichts ausgeführt.

## Methodik und Grenzen

**Vollständig gelesen:**
- `README.md`, `docs/DATA_CONTRACTS.md`
- `pipeline/core/{geo,hexgrid,store,paths,source}.py`, `pipeline/__main__.py`, `pipeline/build/__init__.py`
- `pipeline/build/{world,cities,yields,growth,states,counties,lenses,infrastructure,catalog}.py`
- `pipeline/sources/{etopo,nlcd,census_boundaries,natural_earth,acs}.py`

**Teilweise gelesen:**
- `pipeline/build/resources.py`: Z. 1–330 und 420–525. Die Minen- und Schiefer-Funktionen dazwischen habe ich übersprungen, sie fallen ohnehin weg.
- `pipeline/check.py`: Kopf, Prüfungen für world, cities, nation, counties und growth, Qualitätsteil, `run()`. Den Rest habe ich per grep durchsucht.
- `pipeline/sources/{bea_gdp,census_gazetteer,pep,eia_860m,transport_hubs,cbsa_delineation}.py`: jeweils der `process()`-Teil bzw. die Ausgabeschlüssel.
- `tests/`: alle 16 Testdateien per grep, einige Abschnitte gelesen.

**Web-App:**
- Eine Teilanalyse durch einen Subagenten hat `web/` gelesen. Ihre Befunde sind unten mit **(T)** markiert.
- Diese Stellen habe ich selbst gegengelesen, markiert mit **(✓)**:
  - `main.js`: 25–60, 598–606, 1137–1150, 1262–1280
  - `camera.js`: 15–22
  - `render/art/lod.js` (ganz), `format.js` (ganz)
  - `render/art/terrain.js`: 370–460
  - `render/art/city.js`: 48–100
  - `render/banners.js`: 555–590
  - `world.js`: 113
  - `ext/index.js` (ganz)
  - `ui/tooltip.js`: 25–30
  - `ext/layers/index.js`: 14–40
  - `ui/yieldReport.js`: 20–27 und 108–122
  - Industrie- und Ertragsschlüssel per grep in allen JS-Dateien

**Korrektur an der Teilanalyse:** `web/data/*.json` sind **nicht leer**. `wc -l` zeigt 0, weil die Dateien einzeilig minifiziert sind. `ls -la` zeigt zusammen etwa 6 MB (z. B. `world.json` 556 kB, `lenses.json` 1,08 MB). Die US-App ist mit den mitgelieferten Daten also lauffähig.

Kennzahlen der US-Daten habe ich mit einem eigenen Leseskript ermittelt. Das Skript liegt in `scratchpad/tools/inspect_data.py` und wurde mit `python3 -I` ausgeführt.
- Grid 117 × 90 = 10.530 Zellen, davon 4.807 US-Land, 2.133 Ausland
- 49 Staaten (48 + DC), 3.109 Counties, 524 Städte (383 Metro, kleinste 58.571 Einwohner)
- Relief der Landzellen: 3.044 flach, 1.126 Hügel, 583 Berge, 54 Gipfel
- Infrastruktur: 2.392 Straßen- und 1.357 Bahn-Links, 136 Häfen, 368 Flughäfen

**Grobe Größenordnung für Deutschland bei 8 km** (eigener Überschlag, nicht berechnet):
- Eine Zelle hat 1,5·√3·8² ≈ 166 km². Bei 25 km sind es ≈ 1.624 km², also Faktor 9,8.
- Bei 357.600 km² Landfläche ergibt das etwa **2.150 deutsche Landzellen**, weniger als die US-Karte hat.
- Mit 200 km Rand: etwa 1.050 × 1.280 km, also rund 77 × 108 ≈ 8.300 Zellen. Das liegt in der Größenordnung der US-Karte.
- Europa bei 25 km: geschätzt 120 × 120 ≈ 14.000 Zellen.

---

## 1. Pipeline: US-Annahmen je Datei

Legende: **[R]** skaliert mit `grid.radius`, **[km]** absolute km-Konstante, **[A]** hängt an Hex-Fläche oder Stichprobenzahl (muss neu kalibriert werden), **[US]** US-Kennung, -Quelle oder -Text.

### 1.1 `pipeline/core/geo.py`
- **Projektion [US]:**
  - `Albers` (Z. 20–41) mit Standardparametern für die Lower 48: lat1 29,5, lat2 45,5, lat0 37,5, lon0 −96.
  - `MapProjection.__post_init__` setzt fest `self._albers = Albers()` (Z. 86–87). Es gibt keinen Parameter für Projektionsart oder -parameter.
  - `to_dict()` (Z. 97–98) speichert nur `min_x`, `max_y`, `margin`. Das `_world`-Interim weiß also nicht, welche Projektion gilt.
- **`AlbersEllipsoid` (Z. 44–75) [US]:** EPSG:5070 (NAD83 Conus Albers), nur für den NLCD-Raster-Lookup.
- **Generisch:** `Shape`, `ShapeIndex`, `ring_contains`, `geojson_*`, `read_kml_placemarks`. Der KML-Leser ist auf das Census-KML-Format zugeschnitten, aber harmlos.
- `ShapeIndex(cell_km=100)` (Z. 136) ist nur eine Performance-Konstante **[km]**.
- **Empfehlung:**
  - Eine Klasse `LAEA` (Lambert Azimuthal Equal Area) ergänzen, mit den Parametern von **EPSG:3035 (ETRS89-LAEA Europe: lat0 52°, lon0 10°, GRS80)**.
  - `MapProjection` bekommt `kind` und `params` und gibt beide in `to_dict()` aus.
  - EPSG:3035 ist flächentreu, Standard bei Eurostat/GISCO/EEA, und CORINE liegt nativ darin.
  - Damit entfällt die zweite Projektion für den Raster-Lookup (`world.py:443/457`).
  - Für Deutschland und Europa dieselbe Projektion.

### 1.2 `pipeline/core/hexgrid.py`
- Vollständig generisch, alle Werte **[R]**. `HexGrid(radius, cols, rows)` mit `covering()` (Z. 29–30).
- Gespiegelt in `web/js/hex.js`. Keine Änderung nötig.

### 1.3 `pipeline/build/world.py`

| Stelle | Inhalt | Art |
|---|---|---|
| Z. 16 | `REQUIRES = ["census_boundaries", "natural_earth", "etopo", "nlcd"]` | [US] Quellen |
| Z. 19 | `HEX_RADIUS_KM = 25.0` | [R]-Quelle; einzige Stelle |
| Z. 20 | `MARGIN_KM = 200.0` | [km]; bei 8 km = 25 Hex-Ringe Nebel. Vorschlag: `MARGIN_KM = 8·R` bzw. konfigurierbar |
| Z. 21 | `CONUS_EXCLUDE = {"02","15","60","66","69","72","78"}` (FIPS AK, HI, Territorien) | [US] → für Europa NUTS-1 der Gebiete in äußerster Randlage (FRY, ES7, PT2, PT3); für DE Filter `code.startswith("DE")` |
| Z. 29–30 | `TIDAL_SEA_SHARE 0.5`, `COAST_DEPTH_M -200` | [A]/[km]; Nord- und Ostsee sind fast überall flacher als 200 m. Folge: praktisch jede Meereszelle wird „Coast“ (Z. 439). Schwelle neu wählen (vermutlich −50 m) |
| Z. 32–45, 55–58, 75–80 | Regeltexte: „Census 1:20M“, „Chesapeake“, „49th parallel“, „NLCD covers only the lower 48“, „~9 km apart, about 20 per hex“ | [US] Texte (UI-sichtbar über world.json `tables`) |
| Z. 48 | `LAND_MIN_ALT_M = -100` | generisch; Polder (NL) unkritisch |
| Z. 49–54, 96–103 | Relief: Std.-Abw. ≥ 85 m Hügel, ≥ 260 m oder Mittel ≥ 2.300 m Berge, Mittel ≥ 2.700 m Gipfel | **[A]**: Die Streuung in einer 8-km-Zelle ist bei gleichem Gelände deutlich kleiner als in einer 25-km-Zelle. Die Mittelgebirge würden „flach“. Neu kalibrieren (Vermutung: etwa 35–50 m bzw. 100–150 m; empirisch bestimmen) |
| Z. 106–113 | Talboden-Test: ≥ 6 Stichproben, untere 60 %, < 400 m, Spanne < 60 m | [A]; braucht genug Stichproben pro Zelle (siehe ETOPO) |
| Z. 60, 71, 120 | `URBAN_MIN_PCT = 30` auf NLCD 22+23+24 | [A] und quellabhängig: CORINE 112 (nicht durchgängig städtisch) ist anders definiert als NLCD 22. Neu kalibrieren |
| Z. 62–92 | `COVER`, `GROUPS`, `PCT` mit NLCD-Codes (41/42/43, 52, 71+21, 81, 82, 90/95, 22–24, 31, 12) | [US]; CORINE-Abbildung siehe 2.2 |
| Z. 93, 447 | `NLCD_STEP_KM = 2.0`, Gitter `hex_lattice(R, 2 km)` | [km]: Bei 8 km ergibt das nur etwa 40 statt etwa 400 Punkte pro Zelle. Vorschlag: `step = R/12` |
| Z. 255–258 | `s["fips"]`, `c["state_fips"]`, `c["geoid"]` | [US] Feldnamen (Werte beliebig) |
| Z. 260–272 | Projektion und Grid passend auf alle Staatsringe, `HexGrid.covering(..., HEX_RADIUS_KM)` | generisch, sobald die Projektion austauschbar ist |
| Z. 279–281 | `ShapeIndex` cell_km 60/200/100 | [km], nur Performance |
| Z. 317–320 | 7 Stichproben: Zentrum plus 6 Punkte bei 0,6·R | **[R]**, skaliert sauber |
| Z. 357–372 | Sliver-Fix gegen den Versatz Census 1:20M ↔ Natural Earth 1:50m | generisch. Ursache entfällt weitgehend, wenn Inland **und** Ausland aus derselben GISCO-Quelle kommen |
| Z. 394–400 | Kreis muss im Besitzer-Staat liegen (`state_fips`) | generisch; NUTS-3-Code[:3] = NUTS-1-Code |
| Z. 443, 457 | `AlbersEllipsoid()` (EPSG:5070) für den Rasterzugriff | [US]; mit EPSG:3035 als Kartenprojektion reicht eine Verschiebung |
| Z. 480 | Flüsse nur `rank ≤ 8` | [A]; bei 8 km mehr Flüsse sinnvoll (NE 10m + `rivers_europe`) |
| Z. 493 | `simplify(piece, 4.0)` | [km]; bei 8 km eher R/4 |
| Z. 507, 526, 538–539 | Ausgabe `{fips, abbr, name}`, `{geoid, name}` | Vertragsfeldnamen, siehe 2.5 |

**Quellen dazu:**
- `sources/etopo.py:7–8`:
  - `STRIDE = 5` ergibt etwa 9 km Abstand **[km]**, Fenster `LAT (22,56)`, `LON (−131,−60)` **[US]**.
  - Bei 51° N und STRIDE 5: 9,3 × 5,8 km ≈ 54 km² pro Stichprobe, also **nur etwa 3 Stichproben pro 8-km-Zelle**. Relief, Talboden-Test und Hill-Shading brechen damit faktisch.
  - Mit `STRIDE = 1` (1′ ≈ 1,85 × 1,17 km): etwa 75 Stichproben pro Zelle. Das ist eine reine Parameteränderung, ERDDAP `etopo180` ist global.
  - Für Europa bei 25 km reicht STRIDE 5 (etwa 30 Stichproben pro Zelle).
- `sources/nlcd.py`: komplett US (MRLC-WCS, EPSG:5070, NLCD-Legende). Ersatz durch CORINE, siehe Risiko 1.
- `sources/census_boundaries.py:7, 21, 34, 38`: Census-KML mit `STATEFP`, `STUSPS`, `GEOID`, `NAMELSAD`. Ersatz durch GISCO NUTS (GeoJSON, 1:3M empfohlen; 1:20M wäre für 8 km zu grob).
- `sources/natural_earth.py`:
  - Z. 7 `BBOX` (US-Fenster), Z. 39 `ADM0_A3 == "USA"` ausgeschlossen (Ausland = alles außer USA).
  - Z. 22 1:50m-Dateien: Für 8 km sind 1:10m-Flüsse und -Seen besser.
  - Z. 96 Straßen nur `sov_a3 == "USA"`, Z. 105 Feld `level` (Interstate/Federal/State).

### 1.4 `pipeline/build/cities.py` (schreibt auch `nation.json`)
- **Z. 25:** `REQUIRES` mit `census_gazetteer, acs_1yr, acs_5yr, cbsa_delineation, bea_gdp, pep_population` **[US]**.
- **Z. 28:** `NON_CONUS = {"AK","HI","PR"}`. **Z. 29:** `CAPITAL_CBSA = "47900"` (Washington) **[US]**.
- **Z. 30–35:** `DISPLAY_NAME` (Boise), `HYPHENATED` (Winston-Salem …), `PLACE_SUFFIX` (city/town/CDP …) **[US]**.
- **Z. 38–49 `parse_cbsa_name`:**
  - Leitet Kurzname **und Staatenliste** aus dem OMB-Titel ab („Dallas-…, TX Metro Area“) **[US]**.
  - Für Metropolregionen muss die Staatenliste explizit aus den Mitglieds-NUTS-3 kommen (`code[:3]`).
- **Z. 52–77:** Platzierung über OMB-Hauptstadtliste plus Gazetteer-Orte **[US]**. Ersatz: Koordinate der Kernstadt (z. B. GISCO LAU- oder Urban-Audit-Punkt; Quelle zu klären).
- **Ringgrößen [R]:**
  - Z. 96 `nearest_land(max_rings=8)` und Z. 113 `free_cell(max_rings=2)` zählen in Hex-Ringen.
  - In km halbiert bis gedrittelt sich die Reichweite: 2 Ringe sind bei 8 km 16–28 km statt 50–87 km. Für die Logik „freie Nachbarzelle“ ist das passend.
- **Z. 126:** `FOOTPRINT_MAJORITY = 4` von 7. Ein Anteil, skaliert sauber.
- **FIPS- und ACS-Präfixe [US]:**
  - Z. 197 `geoid[:2]` (FIPS-Präfix des Staats) → bei NUTS `[:3]`.
  - Z. 202 `k[9:]` schneidet `"0500000US"` ab.
- **Z. 203:** `bea_combos` (Virginia- und Hawaii-Kombigebiete) entfällt.
- **Z. 204:** `load_interim("pep_population")` wirft, wenn PEP fehlt, obwohl `Growth(None, …)` damit umgehen kann. Hier `_optional` verwenden.
- **Z. 210–264:** Schleife über `acs["cbsa"]`, also nur Metros mit ACS-1-Jahres-Daten.
- **Z. 254:** `capital`. **Z. 323:** `"0100000US"`. **Z. 336:** `industries` aus `INDUSTRY_LINES`.

### 1.5 `pipeline/build/yields.py` (Helfer)
- **Z. 14–36:** `INDUSTRY_LINES` = 20 ACS-Branchen über C24030-Zeilennummern, `FEMALE_OFFSET = 27` **[US]**.
- **Z. 41–62:** `GDP_LINES` = BEA-CAGDP2-Zeilencodes **[US]**.
- **Z. 67–122:** `YIELDS`, siehe 2.3. Beschreibungen nennen ACS, BEA, Virginia; Einheit `"usd"` **[US]**.
- **Z. 125–168:** `industries()` und `economy()` lesen direkt ACS-Schlüssel **[US]**:
  - `C24030_xxx`, `C24030_001`, `B01003_001`, `B23025_003/005`, `B19013_001`, `B25064_001`, `B25077_001`
- **Z. 173–191:** `GDP_IDENTITIES` / `APPORTION_ORDER` (BEA-Hierarchie für (D)-Unterdrückung) **[US]**. Das Verfahren selbst ist generisch und lässt sich mit der NACE-A10-Hierarchie wiederverwenden.
- **Z. 263–284:** `bea_combos` (VA/HI) entfällt.
- **Z. 287–327:** `sum_counties` ist generisch: Summe über Kreise mit Anteilen.

### 1.6 `pipeline/build/growth.py` (Helfer, laut Auftrag „später“)
- **Wird von `cities.py:22` und `states.py:23` importiert**, ist also kein abtrennbarer Builder.
- Z. 23 `MAX_GROWTH 0.25`, Z. 24 `BASELINE_YEAR = 2021`. Die Logik ist PEP-spezifisch (Kreisliste je CBSA).
- Mit `pep=None` liefert alles `None`. Das ist zulässig, `check_growth` prüft nur bei gesetztem `growth_years`.
- Für den ersten Abschnitt reicht `pep=None`. Später kann eine Eurostat-Zeitreihe (Bevölkerung je NUTS 3) dieselbe Schnittstelle bedienen.

### 1.7 `pipeline/build/states.py`
- **Z. 26:** `REQUIRES` mit `census_boundaries, acs_1yr, bea_gdp, pep_population` **[US]**.
- **Z. 29:** `MIN_LABEL_KM, MAX_LABEL_KM = 14, 110` **[km]**:
  - Bei 8 km sind Bremen, Hamburg und Berlin nur 3–5 Zellen groß. Die 14-km-Mindestschrift passt nicht hinein, das Frontend klemmt (Docstring Z. 10–11).
  - Besser R-relativ (etwa 0,56·R … 4,4·R).
- **Z. 32–112 `label_anchor`:** generisch; Schrittweite `grid.radius / 4` (Z. 65) **[R]**.
- **Z. 116–118:** `ENERGY_NOTE` (Text, nennt „1,500 MW“).
- **Z. 158:** `load_interim("pep_population")` wirft ohne PEP (wie bei cities).
- **Z. 162, 170:** Namen aus `census_boundaries`, ACS-Schlüssel `"0400000US" + fips` **[US]**.
- **Z. 183:** Energie je `abbr`. Für DE eigene Kürzel (BW, BY …) statt NUTS-Codes.

### 1.8 `pipeline/build/counties.py`
- **Z. 19:** `from .disasters import county_declarations`. **Z. 20–21:** Faith-, CDC- und Veterans-Helfer aus `lenses.py`. Das ist eine **Importabhängigkeit auf ein späteres Modul**, siehe Abschnitt 5.
- **Z. 23–24:** `REQUIRES` mit `usrc_2020, cdc_places, fema_declarations` (optional geladen, aber als REQUIRES gelistet).
- **Z. 28–32:** `METRICS` = 10 ACS-Lens-Kennzahlen. **Z. 33–38:** Landanteile mit NLCD-Texten.
- **Z. 56–60, 70–75 [US] Feldtexte:**
  - „FIPS“, „5-digit county FIPS code“, „State postal abbreviation“, „Gazetteer ALAND“, „OMB delineation“
- **Z. 80–112:** `community_fields` (Religion, CDC, FEMA, Veteranen, Streitkräfte) **[US]**, entfällt.
- **Z. 123, 192:** `"0500000US" + geoid`. **Z. 168:** `geoid[:2]`. **Z. 198:** `usps` **[US]**.

### 1.9 `pipeline/build/lenses.py`
- **Z. 21:** Import aus `disasters` (wie oben). **Z. 23:** `REQUIRES` mit US-Quellen.
- **Z. 26–34:** `GROUPS` mit faith und hazards.
- **Z. 68–177 `COUNTY_LENSES`:** Zehn ACS-5-Jahres-Formeln (B19013, B25077, B17001, B01002, B05012, B15003, B28002, B08013/B08303, B25003, B27010) **[US]**. Einheiten „$“ (Z. 73, 84), Format `"usd"`.
- **Z. 180–206 `LAND_LENSES`:** generisch, aber NLCD-Texte.
- **Hex-Fläche [R]:** Z. 218 `hex_area` aus `grid.radius`, skaliert sauber.
- **US-Kennungen:** Z. 225 `"0500000US"`, Z. 246 `geoid[:2]`.
- **Z. 233–251:** Kreise ohne Stichprobentreffer kommen in die Zelle ihres Mittelpunkts. Bei 8 km betrifft das kreisfreie Städte unter etwa 80 km² (z. B. Schwabach, Frankenthal; vermutet). Funktioniert generisch.
- **Z. 332–497:** Religion, CDC, FEMA, Veteranen **[US]**, entfällt. Der Lückenmechanismus `_optional` (Z. 390–396) ist schon vorhanden.
- **Z. 500–533 `check()`:** meldet fehlende US-Linsen nur als NOTE, unschädlich.

### 1.10 `pipeline/build/infrastructure.py`
- **Z. 31–32:** `REQUIRES` mit `usace_ports, faa_airports, census_boundaries, cbsa_delineation` **[US]**.
- **Z. 35:** `SAMPLE_KM = 4` **[km]**. Bei 8 km ist die Zelle 13,9 km breit, das Abtasten reicht noch (Bedingung: deutlich kleiner als R).
- **Z. 36–39:** NE-Scalerank-Schwellen (6, 7, 5), Z. 37 `MAJOR_TYPES`. Die Rangskala ist global, die Auswahl für DE sichten.
- **Z. 40:** `SITE_RINGS = 2` **[R]**.
- **Z. 41–57:** `ROAD_CLASSES` „Interstate“ / „Major highway“, `HUBS` (FAA-Klassen L/M/S/N), `RULES`-Texte **[US]**.
- **Z. 161–174:** `_route_name` („I-…“, „US …“) und `_route_key` **[US]**. Für DE z. B. „A 7“, „B 1“.
- **Z. 181–186:** Klasse 0 = `level == "Interstate"` **[US]**:
  - NE führt `level` vermutlich nur für Nordamerika (nicht geprüft).
  - Für Autobahnen braucht es eine andere Regel, z. B. `expressway == 1` oder `type == "Major Highway"` mit Länderfilter. Siehe Risiko 2.
- **Z. 192–195:** Ausland (`owner == -2`) wird ausgeschlossen. Kommentar „Canada or Mexico“, Logik generisch.
- **Z. 236–241 `Locator`:** Kürzel aus `census_boundaries`, Metro aus `cbsa_delineation` **[US]**-Quellnamen.
- **Z. 274–298:** Hafen- und Flughafenfelder (USACE: `tons, domestic, foreign, imports, exports`; FAA: `hub, enplanements, cargo_lbs`) **[US]**-Semantik (short tons, lbs).
- **Z. 425:** Prüfabstand `(SITE_RINGS+1)·R·2` **[R]**. **Z. 448:** 300-kB-Grenze.

### 1.11 `pipeline/build/resources.py` (nur Kraftwerke)
- **Z. 29–30:** `REQUIRES` mit `eia_860m, eia_coal, msha_mines, eia_shale_plays, census_boundaries, cbsa_delineation` **[US]**.
- **Z. 34 `PLANT_MIN`:** Wasser 250, Kohle 1.000, Gas 1.500, Pumpspeicher 1.000 MW. Absolute Schwellen auf US-Kraftwerksgrößen; für DE gibt es fast keine Gaskraftwerke ≥ 1.500 MW (vermutet). Neu wählen.
- **Z. 35 `CLUSTER_MIN` je Zelle [A]:** Wind 500, Solar 500, Batterie 400, Geothermie 100 MW.
  - Hängt direkt an der Zellfläche. Bei 8 km (1/9,8 der Fläche) erreichen deutsche Windregionen 500 MW pro Zelle kaum.
  - Vorschlag: `CLUSTER_MIN × (R/25)²`, also etwa 50 MW, dann sichten.
- **Z. 40:** `OFFSHORE_RINGS = 3` **[R]**. Bei 8 km sind das 24 km. Deutsche Offshore-Parks liegen etwa 30–120 km vor der Küste (vermutet) und würden verworfen (`cell < 0` → `continue`, Z. 264–265).
  - Optionen: Ringzahl etwa 15, oder Offshore-Standorte auf Wasserzellen zulassen. Letzteres ist eine Vertragsänderung: „cell ist US-Land“.
- **Z. 71–124 `TYPES`:** Beschreibungen nennen EIA-860M, „Palisades, Crane/TMI-1“ **[US]**. Minen- und Schiefertypen entfallen.
- **Z. 168–173:** `GENERIC` (englische Füllwörter für Clusternamen), `_SUFFIX` (LLC, Inc.) **[US]**. DE: GmbH, AG, & Co. KG.
- **Z. 248:** `_STATE_TAG = r"\s*\([A-Z]{2}\)$"` (EIA „Hoover Dam (AZ)“) **[US]**.
- **Z. 257–325:** liest EIA-Interimfelder, siehe 2.1.
- **Z. 466–473 `locate`:** `census_boundaries`, `cbsa_delineation` **[US]**.
- **Z. 509–510:** `coal_mines`, `metal_mines`, `shale_plays` rufen `load_interim` auf und **werfen, wenn die Interims fehlen**. Für den ersten Abschnitt diese Zeile streichen.
- `sources/eia_860m.py:19–31`: EIA-Brennstoffcodes; Z. 35 `KEEP_MW = 50`. Für die Wind- und Solar-Cluster braucht ein deutscher Ersatz auch kleine Einheiten.

### 1.12 `pipeline/build/catalog.py`
- Generisch. Achtung: Z. 18 iteriert **alle** registrierten Quellen, auch solche ohne Interim (`payload = {}`, Z. 22).
- Nicht entfernte US-Quellmodule erscheinen also im Almanach. US-Quellmodule müssen gelöscht bzw. ausgelagert werden.

### 1.13 `pipeline/__main__.py`, `pipeline/build/__init__.py`, `pipeline/sources/__init__.py`
- Generisch.
- **Aber:** `build/__init__.py:20–26` und `sources/__init__.py:15–30` registrieren **jedes** Modul mit `build()` bzw. `Source`-Unterklasse automatisch. Es gibt keinen Schalter zum Deaktivieren.
- `pipeline all` baut also alles, was im Paket liegt. Siehe Abschnitt 5.

### 1.14 `pipeline/check.py`
Die Details stehen in Abschnitt 6. US-spezifisch sind unter anderem:
- Z. 36 und 996–999 `CONUS_EXCLUDE` mit `g[:2]`
- Z. 309–311 (5-stellige CBSA), Z. 317–319 (genau eine Hauptstadt „Washington“), Z. 357–358 und 673–674 (5-stellige GEOID)
- Z. 474 (`unit` `workers|usd`), Z. 49 (`LENS_FORMATS` mit `usd`)
- Z. 719–727 (`"0500000US"`), Z. 786–792 (ACS-`economy`), Z. 1014 („+ DC“)

### 1.15 Zusammenfassung: Was skaliert, was ist hart kodiert?
- **Skaliert sauber mit R:**
  - `hexgrid.py`, Stichproben-Offsets (`world.py:317–320`), `hex_area` (`lenses.py:218`, `check.py:739`), Label-Schrittweite (`states.py:65`)
  - alle Ringzahlen in Hex-Einheiten (`cities.py:96/113`, `infrastructure.py:40`, `resources.py:40`), Footprint-Mehrheit 4/7
  - Perzentil-Domänen der Linsen
  - Achtung: Ringzahlen skalieren in Zellen, nicht in km (Offshore!).
- **Absolute km, nicht skaliert:**
  - `MARGIN_KM 200`, `NLCD_STEP_KM 2`, ETOPO `STRIDE 5` (≈ 9 km), `SAMPLE_KM 4`, Fluss-`simplify 4`
  - `MIN/MAX_LABEL_KM 14/110`, `ShapeIndex`-Zellgrößen
- **Hängt an Zellfläche oder Stichprobenzahl (neu kalibrieren):**
  - Reliefschwellen (85/260 m), Talboden-Test, `URBAN_MIN_PCT 30`, Fluss-Rang ≤ 8
  - `CLUSTER_MIN` (MW pro Zelle), `COAST_DEPTH_M`
- **US-Kennungen und -Quellen:**
  - FIPS-, GEOID- und CBSA-Präfixlogik (`[:2]`, `[9:]`, `"0500000US"`, `"0400000US"`, `"0100000US"`)
  - `CONUS_EXCLUDE`, `NON_CONUS`, `CAPITAL_CBSA`, ACS-Zeilencodes, BEA-Zeilencodes, NLCD-Codes, EIA-Codes, NE-`level`

**Empfehlung:** Ein kleines Profilmodul `pipeline/core/profile.py` (z. B. `PROFILE = "de"` oder `"eu"`) bündelt:
- Radius, Rand, Projektion, Länderfilter
- Reliefschwellen, Urban-Schwelle, ETOPO-Stride, Raster-Schritt
- Kraftwerksschwellen, Label-Grenzen

Dann sind Deutschland (8 km) und Europa (25 km) zwei Konfigurationen statt zweier Forks.

---

## 2. Eingabevertrag je Builder und europäischer Mindestersatz

### 2.1 Was jeder Builder liest (Ist-Zustand)

| Builder | Interim → gelesene Felder (Datei:Zeile) |
|---|---|
| **world** | `census_boundaries.states[] {fips, abbr, name, rings}`, `.counties[] {geoid, name, state_fips, rings}` (world.py:255–258, 507, 526); `natural_earth.countries[] {name, rings}`, `.lakes[] {rings}`, `.rivers[] {name, rank, featurecla, line}` (280–281, 479–487); `etopo {lat[], lon[], alt[]}` (289); `nlcd {rows[str], legend{char→code}, x0, dx, y0, dy, cols}` (444–446) |
| **cities** (+nation) | `_world {grid, projection, owner, county_samples, states, counties}`; `census_gazetteer.cbsa{id→{name, metro, lat, lon}}`, `.counties{geoid→{usps, …}}`, `.places[] {geoid, usps, name, lat, lon, aland_km2}` (cities.py:197–201, 211); `acs_1yr {year, geos["0100000US"], cbsa{code→rec}}` mit rec-Schlüsseln aus `economy()` (yields.py:129–162); `acs_5yr.geos` nur `B01003_001` je County, für die BEA-Kombiaufteilung (cities.py:202); `cbsa_delineation.counties{cbsa→[geoid]}`, `.principal_cities{cbsa→[{name, place_geoid}]}` (220, 231); `bea_gdp {year, lines, nation, states, counties, county_names}` (yields.py:271, 316–318); `pep_population {years, nation, states, cbsa{code→{pop, counties}}}` (growth.py, cities.py:150–155) |
| **states** | `_world`; `census_boundaries.states {fips, abbr, name}` (states.py:162); `acs_1yr.geos["0400000US"+fips]` (170); `bea_gdp.states[fips]` (171); `pep_population.states` (growth.py:57); `web/data/resources.json` (`types[].unit`, `items[].{type, state, value}`, states.py:132–151) |
| **counties** | `_world {county_samples, pct, cover, projection, grid, owner, states, counties}`; `census_gazetteer.counties{geoid→{name, usps, lat, lon, aland_km2}}`; `acs_5yr.geos["0500000US"+geoid]` (Formeln aus `COUNTY_LENSES`); `cbsa_delineation.counties`; `cities.json` (ids); optional `usrc_2020`, `cdc_places`, `fema_declarations` |
| **lenses** | `_world {county_samples, owner, grid, projection, states, counties, pct, cover}`; `census_gazetteer.counties{lon, lat, name}` (für Kreise ohne Treffer, lenses.py:239–243); `acs_5yr.geos[…]` (`B01003_001` plus Formeln); optional wie oben |
| **infrastructure** | `_world`; `natural_earth_roads.roads[] {level, type, name, expressway, scalerank, lines}`, `.rail[] {scalerank, lines}`; `natural_earth.countries` (Bahn-Clip); `usace_ports {year, ports[] {id, name, type, rank, tons, domestic, foreign, imports, exports, lon, lat}}`; `faa_airports {year, airports[] {id, name, city, hub, enplanements, enplanements_prev, cargo_lbs, lon, lat}}`; `census_boundaries.states {fips, abbr}`; `cbsa_delineation.counties`; `cities.json` |
| **resources** | `_world {projection, grid, owner, county, counties, states}`; `eia_860m.plants[] {id, name, state, lat, lon, operator, mw, idle_mw, offshore?, fuels{cat→{mw, generators, years}}}` (resources.py:258–324); `census_boundaries.states {fips, abbr, name}` (466–470); `cbsa_delineation.counties`; `cities.json`; dazu `eia_coal`, `msha_mines`, `eia_shale_plays` (entfällt) |
| **catalog** | alle `Source.info` und `data/raw/<id>/manifest.json`; Interim-`files` und `vintage` |
| **check** | `web/data/*.json` plus Interims `_world`, `acs_5yr`, `census_gazetteer`, `acs_1yr` (check.py:991–1010) |

### 2.2 Minimale Daten, die ein europäischer Ersatz liefern muss

**Empfehlung zur Schnittstelle:** Die Builder nicht auf ACS- und BEA-Zeilencodes portieren. Stattdessen ein neutrales Statistik-Interim einführen (Arbeitstitel `nuts_stats`), z. B.:
```jsonc
{"year": 2023, "gdp_year": 2022, "levels": {
  "DE":    {"population": …, "employed": …, "jobs": {"A": …, "B-E": …, …}, "gdp": …, "gva": {"A": …}, …},
  "DE2":   {…},   // NUTS 1
  "DE212": {…}}}  // NUTS 3
```
- `economy()` (yields.py:135) wird dann auf dieses Record-Schema umgeschrieben.
- Metros entstehen im Builder als Summe ihrer NUTS-3-Mitglieder. Bei additiven Größen ist das exakt. Mediane sind nicht summierbar und bleiben null oder werden bevölkerungsgewichtet genähert und gekennzeichnet.
- Eurostat-Metropolregionen sind per Definition NUTS-3-Aggregate, also derselbe Weg wie heute `sum_counties` (yields.py:287) für BEA.

| Builder | Mindestens nötig | Optional (sonst `null`) |
|---|---|---|
| world | NUTS-1- und NUTS-3-Polygone mit Code und Name (GISCO, gleiche NUTS-Version wie die Statistik); Nachbarländer-Polygone (am besten aus derselben GISCO-Quelle); Seen-Polygone; Flusslinien mit Name und Rang; Höhenpunkte (lat, lon, alt); Landbedeckungs-Raster mit Klassencodes, Affinität und CRS plus Abbildung auf die 11 Cover-IDs | – |
| cities/nation | Metro-Liste `{id, name, Mitglieds-NUTS-3, lon/lat der Kernstadt}`; je NUTS 3: Bevölkerung, Erwerbstätige gesamt und nach Wirtschaftsbereich, BIP; Nationssatz (NUTS 0) | Medianeinkommen, Miete, Hauswert, Arbeitslosenquote, BIP nach Branchen (`gdp_by_industry`), Bevölkerungsreihe (`pop_series`) |
| states | NUTS-1-Code, Name, **Kürzel** (DE: ISO 3166-2, BW … TH); Statistik wie oben (auf NUTS 1 summiert oder direkt) | Wachstum |
| counties | NUTS-3-Code, Name, NUTS-1-Zugehörigkeit (= `code[:3]`), Fläche km², Mittelpunkt (lon/lat), Bevölkerung | die Linsenkennzahlen |
| lenses | NUTS-3-Bevölkerung und Mittelpunkt; je Linse ein Wert pro NUTS 3 | – |
| infrastructure | Straßen- und Bahnlinien mit Klassifizierung; Häfen `{id, name, lon, lat, Umschlag}`; Flughäfen `{id, name, lon, lat, Passagiere}` | Fracht, Vorjahr, Typ |
| resources | Kraftwerke `{name, lon, lat, Betreiber, MW je Brennstoff, Inbetriebnahmejahr(e), offshore}`; für Wind- und Solar-Cluster auch kleine Einheiten | `idle_mw`, Generatorenzahl |

**CORINE → Cover-IDs** (Vorschlag; Codes nach CLC-Nomenklatur aus dem Gedächtnis, gegen die CLC-Legende prüfen):

| Gruppe | CORINE-Klassen |
|---|---|
| bebaut (`developed`, urban) | 111, 112, 121–124, 133 |
| Grasland (wie NLCD 21/71) | 141, 142, 321 |
| Acker (`crop`) | 211–213, 221–223, 241–244 |
| Grünland (`pasture`) | 231 |
| Laubwald | 311 |
| Nadelwald | 312 |
| Mischwald | 313 |
| Strauch | 322–324 |
| Ödland | 131, 132, 331–334 |
| Eis | 335 |
| Feuchtgebiet | 411, 412, 421–423 |
| Wasser (ignoriert) | 511–523 |

### 2.3 Wie die fünf Erträge heute berechnet werden (yields.py)

| Ertrag | Heute (Quelle, Zeile) | Branchen |
|---|---|---|
| Food | Erwerbstätige nach Wohnort, ACS C24030 (Z. 68–77) | `agriculture` = Zeile 4 „Agriculture, forestry, fishing & hunting“ |
| Production | ACS C24030 (Z. 78–87) | `manufacturing` (7) + `construction` (6) + `mining` (5) |
| Gold | BIP in laufenden US-$, BEA CAGDP2 Zeile 1, Metro = Summe der OMB-Kreise (Z. 88–100) | – |
| Science | ACS C24030 (Z. 101–111) | `professional` (18, Professional, scientific & technical) + `information` (13) |
| Culture | ACS C24030 (Z. 112–121) | `arts` (25, Arts, entertainment & recreation) |

- Männliche und weibliche Zeilen werden addiert (`FEMALE_OFFSET = 27`, Z. 36, 129–131).
- Ein Ertrag ist `None`, sobald eine Komponente fehlt (Z. 147–148).
- `jobs` enthält alle 20 ACS-Branchen.
- Das Frontend nutzt fest die Schlüssel `agriculture`, `manufacturing`, `arts`, `government`/`public_admin` (✓ `ui/yieldReport.js:23–26`, `ext/advisors/views/economy.js:14/47/94/199`, `ext/cityView/model.js:28/76`) sowie Icons `i-<key>`.

### 2.4 Reicht Eurostat NACE A10 auf NUTS 3?

Gemeint ist Eurostat NUTS-3-Beschäftigung nach A, B-E, C, F, G-I, J, K, L, M_N, O-Q, R-U (Datensatzcodes wie `nama_10r_3empers`, `nama_10r_3gdp`, `nama_10r_3gva` nach meinem Wissen; Bestätigung durch die Quellenrecherche).

| Ertrag | Abbildung | Passung |
|---|---|---|
| **Food** | **A** | Gleicher Umfang wie ACS „agriculture, forestry, fishing“. |
| **Production** | **B-E + F** | Entspricht dem deutschen Begriff **„Produzierendes Gewerbe“**. Abweichung zur US-Definition: Energie- und Wasserversorgung (D, E) sind enthalten. Alternative C + F (ohne Bergbau B und ohne D/E); B ist in DE klein (vermutet < 0,2 % der Erwerbstätigen). |
| **Gold** | **BIP zu Marktpreisen**, NUTS 3, Mio. € → € | Konzeptgleich (Arbeitsort wie BEA). `gdp_by_industry` aus der Bruttowertschöpfung nach A10. Einheit ändert sich: `unit: "usd"` → `"eur"`, Vertrag und check.py:474 anpassen. |
| **Science** | **J + M** – aber M ist nur als **M_N** verfügbar | N (Verwaltungs- und Unterstützungsdienste, darunter Zeitarbeit) ist in DE groß. Größenordnung N ≈ M, ungeprüft. J + M_N würde Science etwa verdoppeln und Zeitarbeitshochburgen bevorzugen. |
| **Culture** | **R** – aber nur als **R-U** verfügbar | S (sonstige Dienstleistungen) dominiert R-U vermutlich. R-U würde Culture etwa verdreifachen (Größenordnung, ungeprüft). |

**Vorschlag Science und Culture**, in dieser Rangfolge:
1. **Regionaler Teiler aus feinerer Quelle (nur DE):** Die BA-Beschäftigtenstatistik (sozialversicherungspflichtig Beschäftigte nach WZ-2008-Abschnitten je Kreis; Existenz und Gliederung von der Quellenrecherche zu bestätigen) liefert M/(M+N) und R/(R+S+T+U) je Kreis. Diese Anteile werden auf die Eurostat-Summen M_N bzw. R-U angewendet. Das ergibt regional differenzierte Werte, markiert als geschätzt.
2. **Nationaler oder NUTS-2-Teiler (auch für Europa):** Der Anteil von M an M_N und von R an R-U aus den nationalen Konten (A*64) wird gleichmäßig auf alle NUTS 3 eines Landes angewendet.
   - Damit sind Science und Culture proportional zu J + M_N bzw. R-U und verlieren ihre regionale Trennschärfe innerhalb der Kategorie.
   - Ehrlich deklarieren (`≈`), analog zu `gdp_estimated` (Vertrag `cities.json`).
3. **Ohne Teiler:** Science = J + M_N, Culture = R-U. Umbenennen bzw. in der Beschreibung offen ausweisen.

**Weitere Abweichungen:**
- ACS zählt nach **Wohnort** (yields.py:76), Eurostat-Regionalkonten nach **Arbeitsort**.
  - Für Metros (Kern plus Umland) gleicht sich das weitgehend aus.
  - Für einzelne Kreise (kreisfreie Stadt gegenüber Umland-Landkreis) nicht. Die Linsentexte müssen das sagen.
- `jobs` sollte eine **Partition** bleiben, weil Balken und Anteile summiert werden. Also nicht C und B-E nebeneinander führen, sondern C und „B, D, E“ als `B-E − C`.
- Schlüsselvorschlag:
  - `agriculture` (A), `industry_other` (B, D, E), `manufacturing` (C), `construction` (F)
  - `trade_transport_hospitality` (G-I), `information` (J), `finance` (K), `real_estate` (L)
  - `business_services` (M_N), `public_education_health` (O-Q), `arts_other` (R-U)
  - `agriculture` und `manufacturing` behalten ihre Namen, dann bleiben `yieldReport.js:23–24` und `economy.js:94` gültig. `arts` (`yieldReport.js:26`) und `government` (`model.js:28/76`, `economy.js`) müssen angepasst werden.
- **Fazit:** A10 reicht für Food, Production und Gold gut. Für Science und Culture reicht es nur mit einem Teiler aus feinerer Quelle oder mit offen deklarierter Unschärfe.

### 2.5 Kennungen und Feldnamen
- Die Werte werden NUTS-Codes. Die **JSON-Feldnamen** `fips`, `geoid`, `cbsa` kommen vor:
  - im Web 37-mal (16 + 7 + 14, in 4 + 3 + 4 Dateien)
  - in den Builder-Dateien des ersten Abschnitts plus check.py 114-mal (34 + 51 + 29)
  - (grep-Zählung, ganze Wörter)
- Die Teilanalyse fand im JS keine Format-Annahmen über diese IDs außer `main.js:602`.
- **Empfehlung:** Feldnamen im ersten Abschnitt **beibehalten** und in `DATA_CONTRACTS.md` v3 umdeuten („`fips`: Kennung der Ebene 1, NUTS-1-Code“). Später in einem Zug umbenennen, wenn gewünscht.
- Prüf-Regexe (check.py) und Präfix-Slicing (`[:2]` → `[:3]`) müssen sofort angepasst werden.

---

## 3. Web-App: datengetrieben oder hart kodiert?

Grundsätzlich datengetrieben sind:
- Grid (`hex.js` liest `world.grid`), Staaten- und Kreislisten, Linsen, Erträge (`nation.yields`), Ressourcentypen, Straßenklassen
- Gerechnet wird mit `states.length`, nicht mit 49 (T)

Hart kodiert sind vor allem Texte, Zahlenformate, Kameragrenzen in px/km und Größenschwellen.

### 3.1 Kamera, Zoom und Kartenmaße (an R gebunden)
- **`camera.js:19–20`** `minScale 0.05`, `maxScale 6` (✓, px pro km):
  - Rpx = `grid.R · scale` (✓ `banners.js:577`). Bei R = 8 ist das maximale Rpx 48 statt 150. Die LOD-Stufe „close“ (≥ 44) ist kaum erreichbar.
  - Die City View will `maxScale 90/R` (T: `ext/cityView/index.js:175/183`), wird aber geklemmt.
  - **Muss R-relativ werden** (z. B. `150 / R`). minScale wird zur Laufzeit relativ zum Fit gesetzt (T: `main.js:322–327`).
- **Absolute Scales (T):**
  - `main.js:443` `focusCity` mindestens 0.8: ergibt Rpx 6,4 bei R = 8, unter der Schwelle für Stadtkacheln.
  - `main.js:489` `focusState` höchstens 2.2.
  - Advisors `frameBox maxScale` 2.4/2.6/3: `core/frame.js:54`, `core/data.js:268`, `commerce.js:135`, `military.js:143/272/337`, `energy.js:210`, `culture.js:112/303`.
  - Etwa 12 Stellen, mittel.
- **`main.js:312` `PORTRAIT_ZOOM 1.3` (T):** auf die querformatige USA abgestimmt, Deutschland ist hochformatig.
- **km-Konstanten (T):**
  - `world.js:297/305/307/345` (Label-Cap 150 km, Kürzel unter 18 km bzw. ≤ 40 km): Stadtstaaten fallen auf Kürzel, das ist gewollt.
  - `terrain.js:437` `FIELD_T 256 km`, `:459` 280-km-Regionen, `water.js:843`
- **Rpx-Schwellen sind maßstabsneutral, solange die Kamera R-relativ ist:**
  - `lod.js:14–18` FAR < 10, MID < 22, NEAR < 44 (✓); `map.js:170/338/355–357`, `terrain.js:57`, `improvements.js:29–30` (T)
  - Abschätzung (T, ungeprüft): Die Home-Ansicht für DE bei R = 8 hat ein ähnliches Rpx wie die USA bei R = 25.
- **`ui/minimap.js:7` (T):** feste Breite 230 px, Höhe aus dem Seitenverhältnis (DE etwa 300 px hoch). `style.css:283/391` rechnet mit 252 px. Überlappung ist visuell ungeprüft.

### 3.2 Stadtgrößen und LOD (an US-Metrogrößen gebunden)
- **`render/art/city.js` (✓):**
  - :51 `cityIsDot` (2,5e5 / 1e5)
  - :54 `SPILL_MIN_POP 1.5e6`, :71–73 (5e6 → 2 Nachbarzellen)
  - :81 `cityTileVisible` (1e6 / 2,5e5)
  - :94–98 `CITY_CLASSES` (town 150 k, city 400 k, metropolis 1,5 M, megalopolis 5 M)
  - Bei 8 km bedeckt eine Metropolregion wie Berlin oder Ruhr etwa 10–30 Zellen (vermutet). 1–2 Spill-Zellen sind zu wenig, der `footprint` aus cities.json wäre die bessere Grundlage.
  - :36–37, 662 Kapitol mit Kuppel und Obelisk (T): US-Motiv.
- **`render/banners.js` (✓):**
  - :561 `popFloor` (2e6/7e5/2,5e5/1,5e5/1e5/4e4 je Rpx)
  - :581 Erträge ab Rpx > 24, :582 Kompaktlayout < 8, :586 Budget
  - Abgestimmt auf 524 US-Städte. Bei deutlich weniger Metropolregionen (Anzahl ungeprüft) wirkt die Karte leer, siehe Risiko 3.
- **`world.js:113` (✓):** `isCapital`-Fallback `city.id === "47900"`. Unkritisch, wenn cities.json `capital` setzt.
- **`ext/layers/improvements.js:259–262` `portTier` (T):** 100 M / 25 M short tons. `ext/layers/model.js:56–68` Rang-Schwellen 12/50 (USACE).

### 3.3 Projektion und Geografie im Terrain
- **`render/art/terrain.js:375–381` (✓):** dupliziert die US-Albers-Projektion und `SHIPPED_PROJ` (Grid 25/117/90).
  - `geoTable` nimmt `raw.projection` oder das US-Grid.
  - Für DE ist beides nicht gesetzt (world.json enthält kein `projection`), also `t = null`.
- **Folgen bei `t = null` (✓):**
  - `onPlateau` (Z. 415–417): **Alpenzellen mit 1.400–2.400 m Mittelhöhe bekommen zu 50 % zufällig Tafelberge** (`hash01(i, 97) < 0.5`).
  - `pivotCountry` (Z. 431–433): `!t` gibt true, also **Kreisbewässerung auf jedem Acker**.
  - `inGreatBasin` gibt false (gut). `fieldRegion` fällt auf unregelmäßige Regionen zurück (gut).
- **Eingriff:** US-Regionen (Plateau, Great Basin, Pivot, Township-Grid westlich 82,5° W) für Nicht-US-Profile ausschalten. Oder `projection` (Art plus Parameter) in world.json ausgeben und eine LAEA-Inverse in terrain.js ergänzen. Etwa 6 Stellen, mittel.

### 3.4 Kennungen
- **`main.js:602` (✓):** `/^\d{1,2}$/` → `padStart(2,"0")` (FIPS im `#state=`-Hash). NUTS-Codes fallen in den Zweig `toUpperCase()` + `stateIndex` (Z. 603), funktionieren also. Toter US-Code.
- **`world.js:402–413` `stateIndex` (T):** vergleicht `abbr`/`fips` als Strings, NUTS-tauglich.
- **`render/map.js:597` (T):** `text.length <= 3` wird als Kürzel gedeutet. NUTS-1-Codes wie „DE2“ würden als Kürzel gezeichnet, deshalb echte Kürzel (BY …) verwenden.
- **`ui/statePanel.js:39` (T):** zeigt „FIPS ${geo.fips}“ an.
- Sonst keine Format-Annahmen (`parseInt`, `/^\d{5}$/`) laut Teilanalyse.

### 3.5 Texte, Einheiten, Formate (Umfang)
- **„Interstate“:**
  - `ext/layers/index.js:15` (✓ Toggle-Titel „Interstates and major highways“), `dev/trailer/storyboard.js:218`, `dev/gallery.js`
  - Klassennamen kommen aus `infrastructure.road_classes` (Daten).
- **„county“ (T):** etwa 113 Stellen in 13 Dateien, fast alle in Advisors und `cityView/screen.js`. Kern: `ui/tooltip.js:28`, `ui/pedia.js:31/85–86`. `advisors/core/data.js:284–286` kürzt „ County“ → „ Co.“.
- **„state/State“ (T):** etwa 80 Stellen im Kern (`main.js:533–575`, `index.html:36–37`, `app/search.js:17/29/67`, `ui/infoPanel.js:26/109/115`, `ui/statePanel.js:18–48`, `ui/yieldReport.js` 15×, `app/share.js:164`), dazu etwa 120 in ext.
- **„metro“ (T):** etwa 115 Stellen.
- **„lower 48/contiguous“ (T):** 10 Stellen (`index.html:21/26/48`, `main.js:536`, `ui/pedia.js:30/53`, Advisors).
- **„U.S./United States/America“ (T):** etwa 66 Stellen (`index.html:6–31`, `app/share.js:118/122`, `main.js:536/789`, `ui/infoPanel.js:39/92`).
- **Staatenzahl und US-Geografie im Text:**
  - `ui/yieldReport.js:112–120` (✓): Hinweis auf Alaska, Hawaii, „+ DC“
  - `ui/pedia.js:53–55` (T): „#3 of 49“, Städtenamen
  - `ext/advisors/views/military.js:308/387`, `explorer.js:177`, `culture.js:185` (T)
- **Zahlen und Währung:**
  - `format.js` (✓):
    - :4–7 Suffixe T/B/M/K mit Punkt als Dezimaltrenner
    - :11–12 `"$"`, :12–13 `toLocaleString("en-US")`
    - :14 `toFixed` für Prozent
    - :17 `y.unit === "usd"`
  - Weitere Stellen (T):
    - `ext/cityView/fmt.js:6/12/19`
    - `ext/advisors/core/fmt.js:55/59/81` „$“ und :77–89 `parseNum`. Letzteres entfernt Kommas als Tausendertrenner, deutsche Eingaben brechen.
    - `ui/lenses.js:19/26/40` (`$`, Regex mit Punkt), `ext/layers/tips.js:12–19/29/47` („trillion“, „short tons“, „lb“)
  - Etwa 141 `toFixed`-Aufrufe, davon schätzungsweise 100 sichtbar (T).
- **Imperiale Einheiten:** nur in Infrastruktur-, Handels- und Militärtexten (short tons, ton-miles, lb). Sonst metrisch (T).
- **Suche `app/search.js:5` (T):** `norm()` = NFD und `[^a-z0-9]+` → Leerzeichen. Umlaute werden zu a/o/u, **„ß“ wird entfernt** („Gießen“ → „gie en“). Griechisch und Kyrillisch würden später komplett gelöscht. Gleiches Problem im Dateinamen-Slug `main.js:782`.
- **Share und Meta (T):**
  - `app/share.js:7` `SITE_URL "karpathy.ai/usaciv"`, :28 `CREDIT` (US-Behörden), :118 „UNITED STATES“
  - `index.html:2` `lang="en"`, :6–26 OG-/Twitter-Meta mit Canonical `karpathy.ai`, :31 Markenname „United States“
  - `main.js:789` Dateiname `united-states-…png`
  - `ui/lenses.js:51` localStorage-Schlüssel `civusa.recentLenses` (kosmetisch)
- **Trailer `web/dev/trailer/storyboard.js`:** komplett US-Drehbuch (New York, Seattle, San Jose …, T). Neu schreiben oder vorerst ignorieren (Dev-Seite, nicht im Paket).

### 3.6 Einschätzung je Bereich (Anzahl Stellen grob)

| Umfang | Dateien |
|---|---|
| **groß** | `main.js` (Hash, Scales, ARIA-Texte, ≈ 25); `render/art/terrain.js` (Projektion, US-Regionen); `render/art/city.js` (Schwellen, Spill, Kapitol); `render/banners.js` (popFloor); `ui/pedia.js`, `ui/yieldReport.js` (je 40–80 Texte); `ext/advisors/**` (≈ 1.000 Texte, US-Feldschlüssel); `ext/cityView/screen.js`, `citizens.js`; `dev/trailer/storyboard.js` |
| **mittel** | `camera.js` (2 Zeilen, aber zentral); `world.js`; `format.js`; `ui/lenses.js`, `ui/infoPanel.js`, `ui/statePanel.js`; `app/share.js`; `index.html`; `ext/layers/tips.js`, `ext/layers/index.js`; `render/map.js` |
| **klein** | `hex.js` (0); `render/art/lod.js` (nur Kommentare); `ui/cityPanel.js`, `ui/tooltip.js`, `ui/topbar.js`, `ui/minimap.js`; `app/search.js`, `app/urlstate.js`, `app/api.js`; `ext/index.js`; `ext/cityView/fmt.js`, `ext/advisors/core/fmt.js` |

---

## 4. Lokalisierung

### 4.1 Mengengerüst (grobe Zählung)
Methode der Teilanalyse: `grep -oE` auf String-Literale und `>Text<`, ohne Kommentarzeilen. Mehrzeilige Templates sind untergezählt, technische Literale wie `kind: "state"` mitgezählt. Die Zahlen zeigen nur die Größenordnung.

- **JS-Kern (`main.js`, `ui/*`, `app/*`, `render/*`, `index.html`): etwa 700**, darunter:
  - `ui/yieldReport.js` 81, `index.html` 61 (eigene Zählung: 42 Attribut- und Textknoten mit Wörtern), `ui/lenses.js` 41, `ui/pedia.js` 37 (eher über 80)
  - `render/art/terrain.js` 37 (Tabellen-Fallbacks), `ui/infoPanel.js` 32, `app/help.js` 25, `app/share.js` 18, `app/api.js` 17
  - `render/art/people.js` 34, `render/art/sites.js` 29
- **ext: etwa 1.450.** Advisors etwa 1.000 (military 118, core/data 104, culture 100, commerce 72 …), cityView etwa 270, layers etwa 46.
  - Davon gehört der größte Teil zu Modulen des **späteren** Abschnitts (military, commerce/trade, culture/wonders, citizens, districts).
- **dev:** gallery 109, storyboard 28. Muss nicht übersetzt werden.
- **Pipeline-erzeugte Texte des ersten Abschnitts:** etwa 270 Stellen (eigene grep-Zählung über `name`, `label`, `description`, `rule`, `note`, `unit` und längere Literale; inkl. Doppelzählungen):
  - `lenses.py` ≈ 86, `resources.py` ≈ 58, `world.py` ≈ 47, `yields.py` ≈ 32, `counties.py` ≈ 28, `infrastructure.py` ≈ 13, `cities.py`/`states.py` je ≈ 5
  - Sie landen in world.json `tables` und `notes`, nation.json `yields` und `industries`, lenses.json `groups` und `lenses`, resources.json `types` und `summary.note`, counties.json `fields`, infrastructure.json `rules`, `road_classes`, `rail_tiers`, `hubs` sowie sources.json (`SourceInfo` je Quelle).
- **Doppelung:** `ext/layers/tips.js:21–22` hat eigene `HUB_NAME`/`PORT_TYPE` (T), `terrain.js:13–38` eigene Fallbacks für die world.json-Tabellen.

### 4.2 Vorschlag: kleinste Textschicht
1. **`web/js/i18n.js` (ein ES-Modul, etwa 40 Zeilen):**
   ```js
   import de from "./i18n/de.js";            // export default { "panel.state": "Bundesland", … }
   const DICTS = { de, en: () => import("./i18n/en.js") };   // en später, lazy
   export const LANG = document.documentElement.lang || "de";
   export function t(key, vars) { /* dict[key] ?? key, {name}-Platzhalter ersetzen */ }
   export const TERMS = { l1: "Bundesland", l1s: "Bundesländer", l3: "Kreis", metro: "Metropolregion" };
   export const nf = new Intl.NumberFormat("de-DE");
   export const nfCompact = new Intl.NumberFormat("de-DE", { notation: "compact", maximumFractionDigits: 1 });
   export const nfEur = new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR", notation: "compact" });
   ```
   - `TERMS` macht den Wechsel zu Europa (NUTS 1 = „Region“) zu einer Zeile.
   - Flache Schlüssel passen zum vorhandenen Stil: Template-Strings, `esc()`.
   - Das kompakte Verhalten von `de-DE` (z. B. ob Tausender abgekürzt werden; erwartet „1,2 Mio.“, „3,4 Mrd.“) ist im Zielbrowser zu prüfen.
2. **`format.js` umstellen** (6 Funktionen, Z. 1–24):
   - `compact`, `int`, `pct`, `money`, `dollars`, `popShort` laufen über `nf`, `nfCompact`, `nfEur`.
   - `yieldValue` (Z. 17) prüft `unit === "eur"` (bzw. ein neutrales `"money"` mit Währungsfeld).
   - Die drei fmt-Module erben das. Zusätzlich `ext/cityView/fmt.js:12` und `ext/advisors/core/fmt.js:77–89` (`parseNum`) anpassen.
   - Die sichtbaren `toFixed`-Stellen schrittweise durch `fix(v, d)` aus format.js ersetzen.
3. **`index.html`:** `lang="de"`, statische Texte mit `data-i18n="key"`, die `main.js` einmal füllt (etwa 30–40 Stellen).
4. **Datentexte:**
   - Die Pipeline schreibt gleich deutsche Texte.
   - Englisch später als Überlagerung über stabile IDs im Wörterbuch, z. B. `lens.density.name`, `cover.forest_mixed.name`, `yield.food.label`, angewandt in `prepareWorld`/Linsen-UI.
   - Damit bleibt es bei einer Datendatei je Thema und ohne Build-Schritt.
5. **Reihenfolge:**
   - Zuerst den Kern (~700 Strings plus `ext/layers`).
   - Advisors und cityView erst mit ihren Abschnitten bzw. Views, die nur US-Daten zeigen, gar nicht übersetzen, sondern abschalten (siehe 5).

---

## 5. Abhängigkeiten der späteren Module

### 5.1 Web-App ohne citizens, districts, military, trade, disasters, wonders
Alle Laufzeitaussagen sind aus dem Code abgeleitet, nicht im Browser ausgeführt.
- **Pflichtdateien (✓ `main.js:53–56`):**
  - Nur `world`, `cities`, `nation` sind Pflicht. `lenses`, `sources`, `resources`, `states` sind optional (`loadJSON(name, true)`).
  - Fehlt eine Pflichtdatei, wirft `loadJSON` (✓ Z. 25–34) und `main().catch` zeigt „Could not load the map data …“ (✓ Z. 1273–1279).
- **`EAGER_DATA` (✓ `main.js:38`):** `["infrastructure","military","wonders","trade"]` wird nach dem ersten Frame geladen (✓ Z. 1263–1268).
- **`loadData` (✓ Z. 1139–1149):** 404 oder ungültiges JSON ergibt `null`, ohne Rejection, und löst trotzdem das `data`-Event aus.
- **`ext/index.js` (✓):** Ein fehlendes oder fehlerhaftes Extension-Modul wird geloggt und übersprungen (Z. 13–27).
- **Ergebnis:** Die App startet ohne die sechs späteren Dateien **und ohne infrastructure.json**. Folgen:
  - 404-Meldungen in der Konsole
  - im „Map“-Menü wirkungslose Schalter: Alle sechs Toggles werden unabhängig von den Daten angelegt (✓ `ext/layers/index.js:14–21, 30–39`), darunter „Military“, „Wonders“, „Trade routes“
  - Advisors zeigen Hinweis-Panels: `military.js:35–40`, `commerce.js:18–22`, `culture.js:21–42` (T)
  - City View zeigt „not available“-Abschnitte: `cityView/screen.js:416–428`, `citizens.js:126/208`, `districts.js:85/177` (T)
  - Badges entfallen: `cityView/index.js:458–471`, `banners.js:597` (T)
- **Echte Bruchstellen bei schlankeren Kerndaten (T):**
  - `ui/tooltip.js:28` (✓): `raw.counties[raw.county[i]].name` ohne `?.`. Fehlen `county`/`counties` in world.json, wirft jeder Hover.
  - `nation.json` ohne `yields`/`nation`: bricht `main.js:246/745`, `ui/infoPanel.js:17`, `ui/pedia.js:44`, `ui/statePanel.js:12`, `ui/cityPanel.js:11` und `ext/cityView/model.js:63/68` (`nation.nation.gdp_by_industry`).
  - `dev/trailer/storyboard.js:264–266/290` (nur Dev).
- **Inhaltlich unbrauchbar ohne US-Felder:** Die Advisors lesen counties.json-Spalten nach `cell` (Vertrag Z. 828), u. a. faith, veterans, disasters. Viele Views (people, prosperity, knowledge) bauen auf ACS-Spalten wie `income`, `bachelors`, `broadband` (T). Das ist keine Absturzgefahr, aber leere oder falsche Panels.

### 5.2 Pipeline ohne die späteren Module (eigene Analyse)
- **Importabhängigkeiten, die beim Entfernen brechen:**
  - `build/counties.py:19` und `build/lenses.py:21` importieren `county_declarations` aus `build/disasters.py`. Ohne disasters.py gibt es einen ImportError, und damit fällt die **Builder-Registry beim Import aus** (`build/__init__.py:23` importiert alle Module).
  - `build/wonders.py:20` importiert aus `military.py` (betrifft nur spätere Module).
  - `cities.py:22`/`states.py:23` → `growth.py` muss bleiben (Helfer).
- **Laufzeitabhängigkeiten:**
  - `resources.py:509–510` lädt Minen- und Schiefer-Interims (wirft).
  - `cities.py:204`/`states.py:158` laden `pep_population` (wirft).
- **Builder-Checks:** Die `check()`-Funktionen späterer Builder melden fehlende Ausgaben vertragsgemäß als NOTE. Das ist unschädlich, aber Rauschen.
- **Almanach:** `catalog.py:18` listet alle registrierten Quellen, auch ungenutzte US-Quellen.

### 5.3 Kleinster Eingriff
1. **Pipeline:**
   - Spätere Builder, US-Quellen und ihre Tests aus den Paketen **herausverschieben**, z. B. nach `later/build/`, `later/sources/`, `later/tests/` außerhalb von `pipeline/`. Die Auto-Discovery (`pkgutil.iter_modules`) findet sie dann nicht mehr.
   - Ob ein Unterordner ohne `__init__.py` im Paket ebenfalls übersprungen würde, habe ich nicht geprüft. Außerhalb ist es eindeutig.
   - `county_declarations`-Import in counties.py/lenses.py samt Faith-, CDC- und Veterans-Code entfernen.
   - `pep_population` über `_optional` laden. In resources.py nur `power_plants()` aufrufen.
   - Alternativ, mit weniger Bewegung: eine Liste `DISABLED = {...}` in `build/__init__.py:_discover` und `sources/__init__.py:_discover`. Den Importfehler in counties/lenses behebt das nicht.
2. **Web**, eine Datei `web/js/features.js` mit `export const OFF = new Set(["citizens","districts","military","trade","disasters","wonders"])`, ausgewertet an diesen Stellen:
   - `main.js:38`: `EAGER_DATA.filter(n => !OFF.has(n))`
   - `main.js:1139`: früh `Promise.resolve(null)` für `OFF`, setzt `app.data[name] = null`
   - `ext/layers/index.js:14–21`: Feld `file` je Toggle (roads/rail/hubs → infrastructure, military, wonders, trade) und filtern
   - `ext/advisors/index.js:16–27`: Feld `needs` je Advisor (military → military, commerce → trade, culture → wonders/disasters) und filtern; leere Gruppenüberschriften ausblenden (T: `:249` filtert schon mit `.filter(Boolean)`)
   - optional `ext/cityView/screen.js:414–428`: Abschnitte bei `OFF` gar nicht rendern
3. Für den ersten Abschnitt ist zu überlegen, **Advisors ganz abzuschalten**: `ext/index.js:6` `MODULES` ohne `"./advisors/index.js"`. Sie hängen an US-Kreisspalten und tragen etwa 1.000 Texte. Die City View behalten.

---

## 6. Tests und Prüfungen

### 6.1 `pipeline/check.py`: US-spezifische Regeln

| Zeile | Regel | Anpassung |
|---|---|---|
| 36, 996–999 | `CONUS_EXCLUDE` (FIPS) und `g[:2]` beim Filtern der Kreise | Profil-Länderfilter, `[:3]` |
| 38–39 | `REQUIRED` enthält `states.json`, `lenses.json`, `sources.json` | so lassen (der erste Abschnitt liefert sie) |
| 49 | `LENS_FORMATS` mit `"usd"` | `"eur"` bzw. `"money"` ergänzen |
| 59 | `GROWTH_MAX 0.25` | generisch |
| 170–173 | world.json `states` braucht `fips, abbr, name`, `counties` braucht `geoid, name` | bleibt bei beibehaltenen Feldnamen |
| 309–311 | City-IDs müssen `\d{5}` (CBSA) sein | NUTS-/Metro-Muster, z. B. `^[A-Z]{2}[0-9A-Z]{1,4}$` (Format der Eurostat-Metro-Codes klären) |
| 317–319 | genau eine Hauptstadt („Washington“), sonst WARN | DE: Berlin. Europa: Vertragsfrage (eine Hauptstadt je Land) |
| 355, 880, 883 | Texte „US land“ | Texte |
| 357–358 | `counties` einer Stadt müssen 5-stellige GEOIDs sein | NUTS-3-Muster `^[A-Z]{2}[0-9A-Z]{3}$` |
| 474 | Ertragseinheit `workers|usd` | `eur` |
| 673–674 | counties.json `geoid` `\d{5}` | NUTS-3-Muster |
| 719–727 | Kreisbevölkerung aus `acs_5yr` mit `"0500000US"` | aus dem neuen Statistik-Interim |
| 786–792 | `published_city_yields` rechnet ACS-`economy()` nach | auf das neue Record-Schema umstellen |
| 991–1010 | Interim-Namen `_world`, `acs_5yr`, `census_gazetteer`, `acs_1yr` hart kodiert | neue Interim-Namen |
| 1014 | „+ DC“ | entfällt |
| 35 `LENS_NULL_WARN 0.05` | WARN ab 5 % Null-Zellen je Linse | generisch, wird aber bei NUTS-2-Daten oder Lücken häufig anschlagen |
| 33 `CONSERVATION_TOLERANCE 0.005` | Dichte-Summe gegen Kreissumme | generisch, gute Regressionsprüfung für 8 km |

### 6.2 `tests/`: alle 16 Testdateien (`ls tests | wc -l` = 18 Einträge: 16 `test_*.py`, `make_hex_fixture.py`, `fixtures/`)

| # | Datei (Testanzahl) | Bewertung |
|---|---|---|
| 1 | `test_builder_checks.py` (9) | generisch; nutzt `dataset()` aus `test_check.py`, erbt dessen US-Fixtures. `test_real_builder_checks_do_not_fail…` (Z. 79) läuft über alle entdeckten Builder-Checks und bleibt sinnvoll |
| 2 | `test_builders.py` (10) | generisch (Registry, Reihenfolge, Staleness); fordert nur `world` und `catalog` (Z. 36–37) |
| 3 | `test_check.py` (13) | **US-Fixtures:** `HEX_AREA` mit 25 km (Z. 16), `grid.radius 25` (Z. 23), FIPS „01“/„02“, AL/AK (Z. 33), GEOID „01001“ (Z. 34), CBSA „10000“ (Z. 41–47), `"0500000US…"` (Z. 86), `C24030_004/_031` (Z. 237). Muss mit check.py zusammen angepasst werden |
| 4 | `test_citizens.py` (10) | späteres Modul, auslagern |
| 5 | `test_city_view.py` (8) | Builder-Einheitstests für cities, counties, resources, states mit Pseudo-IDs („01001“, „A“, „TX“). Logik generisch; IDs nur kosmetisch. `test_fields_cover_requested_metrics` (Z. 86–94) erwartet die ACS-Spalten (bachelors, broadband, uninsured …) und muss angepasst werden |
| 6 | `test_county_lenses.py` (15) | Disasters, Faith, CDC, NOAA (US); auslagern |
| 7 | `test_districts.py` (18) | späteres Modul, auslagern |
| 8 | `test_fetch.py` (19) | generisch |
| 9 | `test_gdp_fill.py` (8) | `fill_suppressed` mit BEA-Zeilencodes „50/51/56“ (Z. 12–28): auf die NACE-Identitäten umschreiben; `is_valley_floor` generisch (Schwellen kalibrieren) |
| 10 | `test_growth.py` (11) | PEP- und ACS-Parsing, Chicago-Kreise (Z. 17–27, 106) **[US]**; auslagern, bis Wachstum portiert ist |
| 11 | `test_hexgrid.py` (7) | generisch; Fixture `fixtures/hex_cases.json` mit 25 km / 117 × 90 bleibt als Algorithmustest gültig. Einen 8-km-Fall ergänzen (empfohlen; `tests/make_hex_fixture.py` erzeugt die Fälle) |
| 12 | `test_infrastructure.py` (9) | Hex-Walk und Begradigung generisch; `test_classes_names_and_land_rules` (Z. 60ff: `level` Interstate/Federal, „I-80“, „US 30“) und `test_route_name_order` (Z. 87ff) **[US]**, an die DE-Klassen anpassen |
| 13 | `test_military.py` (18) | späteres Modul, auslagern |
| 14 | `test_store.py` (6) | generisch |
| 15 | `test_trade.py` (6) | späteres Modul, auslagern |
| 16 | `test_wonders.py` (9) | späteres Modul, auslagern |

Bilanz:
- 6 generisch oder fast generisch: Nr. 1, 2, 8, 11, 14, dazu 5 mit kleiner Anpassung
- 3 anzupassen: Nr. 3, 9, 12
- 7 auslagern: Nr. 4, 6, 7, 10, 13, 15, 16
- Nicht ausgeführt, die Testanzahlen stammen aus `grep -c 'def test'`.

---

## 7. Reihenfolge, Aufwand, Risiken

### 7.1 Empfohlene Schritte

| # | Schritt | Inhalt | Aufwand |
|---|---|---|---|
| 0 | **Abspecken** | Spätere Builder, US-Quellen und Tests nach `later/`; Importe in counties/lenses lösen; `_optional` für PEP; resources.py nur Kraftwerke; Web `features.js`, Advisors aus. Ziel: `pipeline list` und `unittest` laufen | klein |
| 1 | **Profil und Projektion** | `core/profile.py` (Radius, Rand, Länderfilter, Schwellen); `LAEA` (EPSG:3035) in geo.py mit Art und Parametern in `to_dict()`; `world.json` gibt `projection` aus; terrain.js: US-Regionen aus oder LAEA-Inverse; `camera.js:19–20` R-relativ | klein–mittel |
| 2 | **world (DE, 8 km)** | GISCO-NUTS-Quelle (NUTS 1 und 3, Ausland aus derselben Quelle); ETOPO mit Fenster DE plus Rand, `STRIDE` aus Profil (1); NE 10m Flüsse und Seen; CORINE-Quelle und Abbildung auf die Cover-IDs; Reliefschwellen, `URBAN_MIN_PCT`, `COAST_DEPTH_M`, Raster-Schritt kalibrieren; Kartenregeltexte auf Deutsch. **Frühester Sichttest:** Mit Stub-`cities.json` (eine Stadt) und Stub-`nation.json` startet die App, weil nur world, cities und nation Pflicht sind | **groß** |
| 3 | **Statistik-Interim und yields** | Eurostat-NUTS-3-Quelle(n) (Bevölkerung, Erwerbstätige A10, BIP, BWS A10) → `nuts_stats`; `yields.py` auf neutrales Schema, Ertragsabbildung nach 2.4, Euro; NACE-Identitäten für unterdrückte Werte | mittel–groß |
| 4 | **cities, nation, states** | Metro-Delineation-Quelle (Mitglieder, Name, Kernstadt-Koordinate); cities.py ohne CBSA-Namensparser; Bundesländer-Kürzel; Hauptstadt Berlin; Label-Grenzen R-relativ | mittel |
| 5 | **counties und lenses** | Neue Kennzahlenliste aus dem, was auf NUTS 3 existiert (Dichte, Medianalter, BIP je Einwohner, Bevölkerungsveränderung, Beschäftigtenanteile, Landbedeckung …); US-Community-Teil streichen | mittel |
| 6 | **check und Tests** | Regeln aus 6.1, Fixtures aus 6.2; 8-km-Hexfall | mittel |
| 7 | **Web: Format und Textschicht** | `i18n.js`, `format.js` auf Intl/€, `index.html`, Kern-UI (~700 Strings), Suche (`ß`), Share/Meta; Stadt- und Bannerschwellen (`city.js`, `banners.js`) an deutsche Metrogrößen und 8 km; Minimap | **groß** |
| 8 | **resources (Kraftwerke)** | Quelle mit Koordinaten und Kleinanlagen (für Cluster); Schwellen `PLANT_MIN`, `CLUSTER_MIN × (R/25)²`; Offshore-Regel; Texte | mittel |
| 9 | **infrastructure** | Straßenklassen für Autobahn und Bundesstraße (NE-Felder für DE prüfen, ggf. andere Quelle); Häfen und Flughäfen (Umschlag, Passagiere, Koordinaten); Routennamen; Texte | mittel |
| 10 | **catalog** | läuft automatisch, sobald nur noch die neuen Quellen registriert sind; Almanach-Texte über `SourceInfo` auf Deutsch | klein |

Schritt 7 kann ab Schritt 2 parallel laufen. Schritte 8 und 9 sind voneinander unabhängig. Für **Europa (25 km)** später nur ein zweites Profil. Dazu kommen Vertragsfragen:
- Ebene 0 (Länder) zwischen Nation und NUTS 1: Ländergrenzen, Hauptstädte je Land
- Was ist „nation“ (EU-Summe?)
- ETOPO `STRIDE 5` reicht dort

### 7.2 Die drei größten technischen Risiken

1. **Rasterdaten mit reiner Standardbibliothek (CORINE, ggf. feineres Höhenmodell).**
   - Die US-Pipeline umgeht GeoTIFF komplett: NLCD kommt als `text/plain` über den MRLC-WCS (`sources/nlcd.py:8–12`), ETOPO als CSV über ERDDAP (`sources/etopo.py:9–12`).
   - Für ETOPO bleibt das in Europa möglich (globaler Datensatz, nur Fenster und Stride ändern).
   - Für CORINE ist ein gleichwertiger Dienst mit ASCII-Ausgabe nicht belegt (nicht geprüft). Ohne ihn braucht es einen eigenen GeoTIFF-Leser: Deflate geht mit `zlib`, LZW müsste von Hand geschrieben werden. Oder man gibt die Regel „nur Standardbibliothek“ für einen Vorverarbeitungsschritt auf.
   - Das entscheidet über den Aufwand von Schritt 2 und gehört früh als Spike geprüft.
2. **Neukalibrierung bei 8 km und Doppelbetrieb mit 25 km.**
   - Viele Schwellen sind visuell auf 25-km-Zellen und US-Größen abgestimmt.
   - Pipeline: Relief (`world.py:96–103`), Urban-Anteil (`world.py:60`), ETOPO-Stichprobenzahl (`etopo.py:7`, sonst nur etwa 3 Stichproben je Zelle), MW-Cluster je Zelle (`resources.py:35`), Offshore-Ringe (`resources.py:40`), Label-km (`states.py:29`).
   - Web: Kamera (`camera.js:19–20`, Rpx max 48 bei R = 8), `popFloor` (`banners.js:561`), Stadtklassen und Spill (`city.js:51–98`), Focus-Scales (`main.js:443/489`).
   - Ein Hart-Fork für Deutschland würde für Europa noch einmal neu kalibriert werden müssen. Gegenmittel: alle Schwellen über das Profil bzw. R-relativ führen und je Profil per Galerie (`/dev/art.html`) und `pipeline check` abnehmen.
3. **Daten- und Semantiklücken auf NUTS 3 und eine dünne Städteebene.**
   - Science und Culture sind mit A10 nur geschätzt (M_N, R-U; siehe 2.4).
   - Viele US-Linsenkennzahlen (Einkommen, Miete, Hauswert, Armut, Bildung, Breitband) gibt es bei Eurostat nur auf NUTS 2 oder national (nach meinem Wissen, zu bestätigen) → null oder grob. `LENS_NULL_WARN` schlägt an, die Advisors bleiben leer.
   - Metropolregionen sind deutlich weniger als die 524 US-CBSA (Anzahl für DE ungeprüft). Zwischen den Metros wirkt die Karte bei 8 km leer, sofern keine zusätzliche Städteebene (z. B. Urban-Audit-Städte oder kreisfreie Städte) hinzukommt.
   - NUTS-Versionen (Grenzen, Statistik und Metro-Liste) müssen zueinander passen. Das ist dieselbe Wächter-Logik wie in `growth.py:67–68`.

Weitere, kleinere Risiken:
- Die Autobahnklasse fehlt vermutlich in Natural Earth (`infrastructure.py:181–186`).
- Eine Kraftwerksquelle mit Kleinanlagen ist groß (Datenvolumen).
- Die Advisors sind fest an US-Spalten gebunden (etwa 1.000 Texte).
