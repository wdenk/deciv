# Machbarkeit M1: Landbedeckung aus ESA WorldCover 2021 (AWS-COG, nur Standardbibliothek)

Stand der Abrufe: 2026-11-26. Skript: `spikes/m1_worldcover.py` (Aufruf `python3 -I spikes/m1_worldcover.py all --cache-dir <Ordner außerhalb des Repositorys>`). Alle Zahlen unten stammen aus einem Lauf dieses Skripts mit leerem Zwischenspeicher (251 Abrufe, 21 424 460 Bytes Nutzlast, Ausgabe außerhalb des Repositorys gesichert); Abweichungen sind vermerkt.

## Frage

Liefert ESA WorldCover 2021 für Deutschland korrekt georeferenzierte Klassencodes in vertretbarer Größe, lesbar mit `urllib` + `struct` + `zlib`? (Entwurf §6.7, §7 Zeile M1.)

## Ergebnis

**gelungen.** Keines der fünf Abbruchkriterien ist erfüllt (Einzelnachweis unten). P3b läuft in **Variante A** (Quelle `worldcover`). Gewählte Übersichtsstufe nach der Regel des Plans (gröbste Stufe mit Pixelhöhe ≤ 0,67 km): **Stufe 6** (562 × 562 Pixel je 3°-Kachel, 0,594 km N-S, 0,374 km O-W bei 51° N, 1,00 MiB Kachelbytes für ganz Deutschland plus Rand, eine Datenkachel je Quelldatei).

Abbruchkriterien (Entwurf §7):

| Kriterium | Ergebnis | Beleg |
|---|---|---|
| CRS nicht ermittelbar | nicht erfüllt | GeoKey 2048 = 4326, GeoKey 1024 = 2 (geographisch), GeoKey 1025 = 1 (PixelIsArea); bei allen 19 Kacheln identisch |
| Punkte falsch | nicht erfüllt | 5 von 5 Punkten auf Stufe 3, 4, 5, 6 wie erwartet (Tabelle 2a) |
| Mittelwert-Resampling | nicht erfüllt | nur Codes aus {0, 10, …, 100} auf Stufe 3–6 in 3 Kacheln und im Interim-Ausschnitt (Tabelle 2c) |
| Lizenz verbietet Weitergabe | nicht erfüllt | „provided free of charge, without restriction of use“, Verweis auf CC BY 4.0, Namensnennung verlangt (Abschnitt 3b) |
| Größe Deutschland > ~100 MB | nicht erfüllt | Stufe 6: 1,00 MiB; Stufe 5: 3,57 MiB; Stufe 4: 12,43 MiB; Stufe 3: 41,28 MiB; erst Stufe 2 (125,31 MiB) liegt darüber (Tabelle 3a) |

## Belege

### 1. Kopf und Georeferenz (Kachel N51E009)

Abruf: `https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N51E009_Map.tif`, HTTP 206 mit `Range: bytes=0-262143` (262 144 Bytes; darin lagen alle 7 IFDs samt Kachel-Offset-Tabellen), Content-Range ergab Dateigröße 85 525 178 Bytes, 2026-11-26.

| Merkmal | Wert (aus der Datei gelesen) |
|---|---|
| Byte-Reihenfolge, Format | little-endian, klassisches TIFF (Magic 42), 7 IFDs |
| Kachelung, Kompression | 1024 × 1024, Compression 8 (Deflate), Predictor 1, 8 Bit, 1 Band, SampleFormat 1, Planar 1 |
| GeoKeyDirectory (Version, Revision, Minor, Anzahl) | 1, 1, 0, 7 |
| GTModelTypeGeoKey (1024) | 2 (geographisch) |
| GTRasterTypeGeoKey (1025) | 1 (RasterPixelIsArea) |
| GeographicTypeGeoKey (2048) | 4326 |
| ProjectedCSTypeGeoKey (3072) | nicht vorhanden |
| ModelTiepoint (33922) | (I, J, K, X, Y, Z) = (0, 0, 0, 9,0, 54,0, 0): Pixelecke oben links = 9° E, 54° N |
| ModelPixelScale (33550), nur IFD 0 | 8,333333e-05 Grad (= 3/36000) in x und y |
| GDAL_NODATA (42113) | `0` |

Affinität je Stufe: Ursprung = Tiepoint (Pixelecke), Pixelgröße = Pixelgröße_0 × (Breite_0 / Breite_k). Die Überblicks-IFDs 1–6 tragen keine eigenen Geotags (Spalte „eigene Geotags“), die Affinität ist also nur so ableitbar.

| Stufe | Breite × Höhe | Pixelgröße (Grad) | N-S (km) | O-W bei 51° N (km) | Kacheln | Bytes der Kachel N51E009 |
|---|---|---|---|---|---|---|
| 0 | 36000 × 36000 | 0,0000833 | 0,009 | 0,006 | 1296 | 53 146 043 |
| 1 | 18000 × 18000 | 0,0001667 | 0,019 | 0,012 | 324 | 20 924 317 |
| 2 | 9000 × 9000 | 0,0003333 | 0,037 | 0,023 | 81 | 7 721 384 |
| 3 | 4500 × 4500 | 0,0006667 | 0,074 | 0,047 | 25 | 2 589 782 |
| 4 | 2250 × 2250 | 0,0013333 | 0,148 | 0,093 | 9 | 800 161 |
| 5 | 1125 × 1125 | 0,0026667 | 0,297 | 0,187 | 4 | 235 068 |
| 6 | 562 × 562 | 0,0053381 (= 3/562) | 0,594 | 0,374 | 1 | 66 947 |

km-Umrechnung mit 111,195 km je Grad (Kugelradius 6371 km). Jede Stufe überdeckt exakt 9–12° E / 51–54° N (Skriptausgabe „Ausdehnung Stufe k“). Die Köpfe aller 19 Kacheln im Rechteck stimmen überein (Breiten je Stufe, ModelType, RasterType, GeographicType, Pixelgröße, je IFD Compression 8, Predictor 1, 8 Bit, Kachelbreite 1024; Tiepoint passt bei allen zum Kachelnamen, kein „ABWEICHUNG“ im Lauf).

### 2. Codes an bekannten Punkten

**2a. Stichprobe.** Gelesen mit `pixel(lon, lat, Stufe)` (Spalte = floor((lon − X0)/dx), Zeile = floor((Y0 − lat)/dy), Pixelecke als Bezug, Kachel aus Namensregel `N{floor(lat/3)·3}E{floor(lon/3)·3}`). Stufe 0 ist die Vollauflösung zum Vergleich.

| Punkt | lon, lat | Kachel | erwartet | Stufe 0 (10 m) | Stufe 3 | Stufe 4 | Stufe 5 | Stufe 6 |
|---|---|---|---|---|---|---|---|---|
| Bodensee | 9,400, 47,600 | N45E009 | 80 | 80 | 80 | 80 | 80 | 80 |
| Innenstadt München | 11,575, 48,137 | N48E009 | 50 | 50 | 50 | 50 | 50 | 50 |
| Harz, Wald | 10,700, 51,750 | N51E009 | 10 | **30** | 10 | 10 | 10 | 10 |
| Hamburg Innenstadt | 9,990, 53,550 | N51E009 | 50 | 50 | 50 | 50 | 50 | 50 |
| Magdeburger Börde (Acker) | 11,300, 52,050 | N51E009 | 40 | 40 | 40 | 40 | 40 | 40 |

Der Harz-Punkt ist auf Stufe 0 ein Grasland-Pixel (30); der Übersichtswert 10 ist die Mehrheit im Fußabdruck (siehe 2b). Das ist ein Auflösungsunterschied, kein Georeferenzfehler.

**2b. Fußabdrucktest (Georeferenz und Resampling gegen die Vollauflösung).** Für Stufe 5 und 6 wurden alle Stufe-0-Pixel unter dem jeweiligen Übersichtspixel gezählt und mit dessen Wert verglichen. Ergebnis laut Skript: „Übersichtswert == Modus der Stufe-0-Pixel in allen Fällen: True“ (12 von 12 Fällen: die 5 Punkte plus ein Punkt an der Kante 51° N, je Stufe 5 und 6). Beispiele Stufe 6:

| Punkt | Übersichtswert | Histogramm der Stufe-0-Pixel im Fußabdruck | Stufe-0-Pixel in der Fußabdruckmitte |
|---|---|---|---|
| Harz, Wald | 10 | 10: 3024, 30: 1266 | 30 |
| Hamburg Innenstadt | 50 | 50: 4031, 10: 80, 80: 111, 60: 3 | 50 |
| Kante 51° N, südlich (10,0, 50,999) | 10 | 10: 1778, 40: 1630, 30: 817 | 10 |

Der Harz-Fall zeigt: der Übersichtswert entspricht der Mehrheit, nicht dem Mittelpixel (also kein „nearest“ auf dem Mittelpixel). Fußabdruck und Übersichtspixel sind räumlich deckungsgleich (die Fußabdrücke wurden aus derselben Affinität berechnet; die Übereinstimmung der Werte ist die Probe, dass Spalte/Zeile auf beiden Stufen zur selben Stelle zeigen).

**2c. Codemengen.** Alle Pixel des gültigen Bildbereichs der Stufen 3–6 der drei gelesenen Kacheln (N45E009, N48E009, N51E009) und der Interim-Ausschnitt (lon 5,5–15,5 / lat 47–55,5, Stufe 5 und 6): nur Codes aus {0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100} (Code 95 kam nicht vor). Skript: „kein Mittelwert-Resampling … True“. Beispiel N51E009, Stufe 6 (315 844 Pixel): 10: 107 486, 30: 49 228, 40: 144 098, 50: 10 333, 60: 90, 80: 4 502, 90: 107.

**2d. Kachelkanten.** Punkte beiderseits 12,0° E (bei 51,48° N) und 51,0° N (bei 10,0° E) werden aus der richtigen Kachel gelesen: N51E009 | N51E012 bzw. N48E009 | N51E009; die Tiepoints der gelesenen Kacheln sind (9,0 | 54,0), (12,0 | 54,0), (9,0 | 51,0). Spalte 561 in der westlichen und Spalte 0 in der östlichen Kachel bzw. Zeile 0 in der südlichen und Zeile 561 in der nördlichen Kachel: die Indizes liegen jeweils am Rand, wie bei richtiger Kachelwahl zu erwarten. Die Werte selbst (z. B. 50 | 50 beiderseits 12° E) wurden nicht gegen eine unabhängige Karte geprüft.

**2e. Offene See** (für die Behandlung von Wasser in P3b):

| Punkt | lon, lat | Kachel | Stufe 0 | Stufe 3 | Stufe 6 |
|---|---|---|---|---|---|
| Nordsee westlich Sylt | 7,50, 54,90 | N54E006 | 0 | 0 | 0 |
| Ostsee nördlich Rügen | 13,50, 54,90 | N54E012 | 80 | 80 | 80 |
| Nordsee bei Helgoland | 7,90, 54,18 | N54E006 | 80 | 80 | 80 |

Weit draußen in der Nordsee steht 0 (NoData-Wert laut Tag 42113), küstennah 80. Die Kachel N54E003 existiert nicht (nicht in der Kachelliste). Im Ausschnitt lon 5,5–15,5 / lat 47–55,5 haben auf Stufe 6 5,65 % der Pixel den Code 0.

**2f. Verschiebung der Klassenanteile durch das Resampling** (Anteile an allen Pixeln der Kachel):

| Kachel | Code | Stufe 3 | Stufe 4 | Stufe 5 | Stufe 6 |
|---|---|---|---|---|---|
| N51E009 | 50 Bebaut | 4,16 % | 4,00 % | 3,73 % | 3,27 % |
| N51E009 | 40 Acker | 41,18 % | 42,21 % | 43,74 % | 45,62 % |
| N51E009 | 30 Grasland | 18,49 % | 17,93 % | 16,96 % | 15,59 % |
| N51E009 | 10 Baum | 34,43 % | 34,18 % | 33,99 % | 34,03 % |
| N48E009 | 50 Bebaut | 5,78 % | 5,73 % | 5,46 % | 4,84 % |
| N48E009 | 40 Acker | 29,47 % | 30,18 % | 31,23 % | 32,24 % |
| N45E009 | 50 Bebaut | 5,06 % | 4,92 % | 4,67 % | 4,33 % |

Mit gröberer Stufe sinkt der Anteil kleinflächiger Klassen (Bebaut, Grasland) und der Acker-Anteil steigt. Bei Stufe 6 ist der Bebaut-Anteil auf N51E009 um rund ein Fünftel kleiner als auf Stufe 3 (3,27 % gegenüber 4,16 %).

### 3. Größe und Lizenz

**3a. Größe.** Kachelliste: `https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/esa_worldcover_grid.geojson`, HTTP 200, 543 674 Bytes, 2651 Kacheln weltweit, 2026-11-26. Kacheln, die das Rechteck lon 5,5–15,5 / lat 47–55,5 schneiden: 19 (N45E003, N45E006, N45E009, N45E012, N45E015, N48E003, N48E006, N48E009, N48E012, N48E015, N51E003, N51E006, N51E009, N51E012, N51E015, N54E006, N54E009, N54E012, N54E015). Für jede Kachel: HEAD (HTTP 200) und ein Range-Abruf des Kopfes (HTTP 206, 262 144 Bytes). Summe der `TileByteCounts` je Stufe, ganze Kacheln (nicht auf das Rechteck zugeschnitten):

| Stufe | Summe Kachelbytes | MiB | Pixelgröße N-S (km) | roh 1 Byte/Pixel, Ausschnitt lon 5,5–15,5 / lat 47–55,5 (Pixel, Näherung) |
|---|---|---|---|---|
| 0 | 935 632 620 | 892,29 | 0,009 | 12 240 000 000 |
| 1 | 362 220 829 | 345,44 | 0,019 | 3 060 000 000 |
| 2 | 131 395 852 | 125,31 | 0,037 | 765 000 000 |
| 3 | 43 284 960 | 41,28 | 0,074 | 191 250 000 |
| 4 | 13 029 330 | 12,43 | 0,148 | 47 812 500 |
| 5 | 3 746 130 | 3,57 | 0,297 | 11 953 125 |
| 6 | 1 053 586 | 1,00 | 0,594 | 2 982 971 |

Gemessene Interimgröße (Mosaik aus den 19 Kacheln, fehlende Kachel = 0, auf das Rechteck zugeschnitten):

| Stufe | Ausschnitt (Spalten × Zeilen) | roh (1 Byte/Pixel) | `zlib.compress(…, 9)` |
|---|---|---|---|
| 6 | 1874 × 1593 | 2 985 282 Bytes | 490 791 Bytes |
| 5 | 3751 × 3188 | 11 958 188 Bytes | 1 797 505 Bytes |

**3b. Lizenz.** Abruf `https://esa-worldcover.org/en/data-access`, HTTP 200, 49 919 Bytes, text/html, 2026-11-26, Abschnitt „License“. Wörtlich: „provided free of charge, without restriction of use“; derselbe Absatz verweist für die volle Lizenz auf CC BY 4.0 (`http://creativecommons.org/licenses/by/4.0/`). Im selben Abschnitt: Bei Verwendung als Kartenebene ist ein Attributionstext anzugeben (sinngemäß: © ESA WorldCover project 2021 / enthält modifizierte Copernicus-Sentinel-Daten 2021, verarbeitet vom ESA-WorldCover-Konsortium). Die Attribution gehört daher in die Quellenangaben der Karte (P3d/P11).

### Abrufübersicht

| Abruf | Status | Anzahl / Bytes |
|---|---|---|
| Kachel-COGs (19 Kacheln), HEAD | 200 | je 1 Abruf, Content-Length siehe Dateigrößen unten |
| Kachel-COGs, Range-Abrufe (Kopf 262 144 Bytes; Kachelstücke Stufe 0 für den Fußabdrucktest und Stufe 3–6 für Codes und Interim) | 206 | zusammen 21 424 460 Bytes inkl. Kachelliste (Rest ohne Kachelliste ≈ 20,88 MB) |
| `esa_worldcover_grid.geojson` | 200 | 1 Abruf, 543 674 Bytes |
| `esa-worldcover.org/en/data-access` (curl, nicht im Skript) | 200 | 49 919 Bytes |

Dateigrößen der 19 Kacheln (HEAD, Bytes): N45E003 102 017 373; N45E006 106 497 465; N45E009 106 906 572; N45E012 85 040 674; N45E015 88 855 733; N48E003 87 433 810; N48E006 94 225 409; N48E009 94 851 935; N48E012 96 828 824; N48E015 88 575 180; N51E003 54 556 617; N51E006 100 981 165; N51E009 85 525 178; N51E012 76 097 802; N51E015 77 299 262; N54E006 19 871 851; N54E009 59 414 886; N54E012 41 942 876; N54E015 24 228 739.

## Nicht belegt

- Halbpixel-Genauigkeit der Georeferenz: Die Pixelecke als Bezug folgt aus RasterType 1 (PixelIsArea) und Tiepoint (0, 0), gelesen aus der Datei und nach GeoTIFF-Spezifikation gedeutet. Die Testpunkte unterscheiden einen Versatz von einem halben Pixel auf Stufe 6 (≈ 0,3 km) nicht sicher; ein Vergleich mit einer unabhängigen Küstenlinie wurde nicht gemacht.
- Das Resampling-Verfahren der Übersichten: Gemessen ist nur, dass der Übersichtswert in 12 von 12 Fußabdrücken dem häufigsten Stufe-0-Wert entspricht und dass keine Zwischenwerte vorkommen. Dass die Datei mit „Modus“ erzeugt wurde, ist eine Deutung („Annahme“). Es gibt keinen Tag im Kopf, der das Verfahren nennt (die Tags der Übersichts-IFDs wurden darauf nicht gesondert durchsucht).
- Code 95 (Mangroven) kam in keiner gelesenen Kachel vor; Code 100 (Moos/Flechten) kam in N45E009 und im Interim-Ausschnitt vor. Die Klassenbedeutungen stammen aus dem Produktstandard, nicht aus der Datei.
- Bezeichnungen „Bodensee, München, Harz, Hamburg, Magdeburger Börde“ als Landbedeckung gelten nur als Erwartung des Plans; unabhängig geprüft wurde nicht (kein zweiter Datensatz).
- Die Codemengen (2c) gelten für 3 ganze Kacheln und den Interim-Ausschnitt (Stufe 5, 6), nicht für alle 19 Kacheln auf allen Stufen.
- Die Kachelkanten (2d) sind nur indirekt geprüft (Spalten-/Zeilenindizes und Tiepoints), nicht gegen ein durchgehendes Merkmal über die Kante.
- Stabilität der URLs und Verfügbarkeit des Buckets über den Abrufzeitpunkt hinaus; eine Haftungs- oder Rechtsprüfung der Lizenz ersetzt das Zitat nicht. Beim ersten Versuch am selben Tag war `esa-worldcover.org` kurz nicht erreichbar (curl-Fehler ohne HTTP-Status, Zeitüberschreitung); der zweite Abruf lieferte HTTP 200. Die Homepage `https://esa-worldcover.org/` und `https://worldcover2021.esa.int/` waren in diesem Lauf nicht erreichbar (Zeitüberschreitung bzw. Verbindungsfehler, nicht weiter untersucht).
- Rückfallebene (DLR-Corine-WMS, NASA GIBS) wurde nicht abgerufen, weil M1 gelungen ist.

## Folgen

- **P3b in Variante A.** Nur `urllib`, `struct`, `zlib`; kein Schlüssel, keine Anmeldung.
- **Empfohlene Stufe: 6** (Regel des Plans: gröbste Stufe mit Pixelhöhe ≤ R/12 ≈ 0,67 km und Größe ≤ ~100 MB). Entwurf §6.7 nannte Stufe 5 als „reicht“; Stufe 5 (0,297 km, 3,57 MiB) bleibt wählbar. Erwägung für P3b: Wenn `pct.developed` als Anteil je Hex aus der Pixelzählung kommt, schwächt jede grobe Stufe kleinflächige Klassen (Tabelle 2f: Bebaut auf Stufe 6 rund 20 % unter Stufe 3). Stufe 4 (0,148 km, 12,43 MiB, 47,8 Mio. Pixel roh) oder 3 (41,28 MiB, 191 Mio. Pixel) wären die Alternativen; dann kalibriert P3d die Schwelle auf der gewählten Stufe, nicht auf einer anderen.
- **Interim-Parameter für 00 §5.7.5 (Stufe 6):**
  - `level` = 6 (IFD-Index; Breite = Höhe = 562 Pixel je 3°-Kachel)
  - `dx` = `dy` = 3/562 = 0,005338078 Grad (je Pixel, positiv; y läuft nach Süden)
  - Kachelraster (für den Download): Kachelnamen `N{lat}E{lon}` im 3°-Raster, Ursprung je Kachel `x0` = Länge der Kachel, `y0` = Breite der Kachel + 3 (Pixelecke oben links, Pixelmitte = Ecke + 0,5·dx); Pixel (col, row) deckt lon `x0 + col·dx … x0 + (col+1)·dx`, lat `y0 − (row+1)·dy … y0 − row·dy`
  - Mosaik-Ausschnitt (lon 5,5–15,5 / lat 47–55,5, aus Kachelraster lon 3–18 / lat 45–57): `x0` = 3 + 468·dx = 5,49822, `y0` = 57 − 281·dy = 55,50000, 1874 × 1593 Pixel
  - Kachel `N54E003` existiert nicht, Pixel ohne Kachel und NoData sind 0; Code 0 und 80 sind für P3b Wasser/ignoriert
  - gemessene Interimgröße: 2 985 282 Bytes roh, 490 791 Bytes mit zlib(9); Download einmalig 1 053 586 Bytes Kachelbytes plus je Kachel 262 144 Bytes Kopf (19 Kacheln ≈ 5,0 MB Kopfabrufe, falls der Kopf in einem Stück geholt wird; ein kleinerer Range reicht für Stufe 6, nicht gemessen).
- **Leserhinweise für P3b:** Kachel-Index `ty·ceil(W/1024) + tx` (zeilenweise); die Kachel der Stufe 6 ist auf 1024 × 1024 aufgefüllt (nur 562 × 562 gültig); Compression 8 (Deflate, `zlib.decompress`), Predictor 1 (kein Differenzieren nötig) auf allen Stufen aller 19 Kacheln.
- **Attribution** (CC BY 4.0) in `sources.json` bzw. Quellenangaben aufnehmen.
