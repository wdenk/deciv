# Raster-Umbau (P10c): Kreisgrenzen und Kartenrand

Stand 2026-11-26, Paket P10c. Gemessen in privaten Datenverzeichnissen (je Variante eine Kopie von `pipeline/` und
`web/`, `data/raw` als Sicht auf den geteilten Rohdaten-Cache, eigene Interims und eigenes `web/data`), Läufe mit
`--offline`. Je Variante: `process gisco_nuts gisco_countries` (bei Randvarianten zusätzlich `worldcover`, bei
geändertem Quellfenster `etopo natural_earth natural_earth_roads`), `build --force` (alle Builder), `check`.
Die Kennzahlen berechnet ein Hilfsskript aus `web/data/*.json` (`counties.json` `quality`, `lenses.json`
`raster_check`, `cities.json` `cell`, `world.json`) und `nuts_stats` (Einwohner, Landfläche).

Kontrolle der Umgebung: Die Variante 1:10 Mio./Rand 8 erzeugt `world, cities, counties, lenses, resources,
infrastructure, nation` byte-gleich zum Integrationsstand (3c88f5a). Abweichend nur `states.json` (der
Integrationsstand trägt noch `energy: null` aus einem Bau vor `resources.json`) und `sources.json`.

## 1. Grenzfassung (Rand 8 · R = 64 km)

GISCO NUTS 2024 und GISCO-Länder jeweils im selben Maßstab (Profilwert `gisco_scale`).

| Kennzahl | 1:10 Mio. (bisher) | **1:3 Mio.** | 1:1 Mio. |
|---|---|---|---|
| Datei NUTS 3 / NUTS 1 / Länder (MB) | 2,4 / 0,8 / 3,8 | 6,6 / 2,9 / 15,1 | 27,6 / 12,8 / 58,9 |
| Interim `gisco_nuts` / `gisco_countries` (kB) | 202 / 69 | 571 / 229 | 2 377 / 986 |
| Stützpunkte je Kreis, Median (min–max) | 16 (5–57) | 55 (6–193) | 249,5 (34–1 018) |
| Laufzeit `process gisco_nuts` + `gisco_countries` (s) | 0,1 + 0,1 | 0,1 + 0,3 | 0,5 + 1,2 |
| Laufzeit `build world` / `build lenses` (s) | 1,7 / 0,8 | 2,2 / 1,1 | 4,6 / 2,9 |
| Laufzeit alle Builder / Spitzenspeicher process, build (MB) | 4,8 s / 78, 349 | 7,5 s / 207, 342 | 21,3 s / 723, 371 |
| Raster gegen Eurostat: Kreise über ±10 % / über ±5 % | **29** / 77 | **0** / 6 | 0 / 6 |
| Median der Abweichung | −1,01 % | −0,86 % | −0,88 % |
| fünf größte Abweichungen | Osnabrück St. −31,0; Trier −28,7; Berchtesgadener Land −22,9; Frankenthal +21,0; Augsburg Lkr. −19,4 | Kaufbeuren −9,1; Erlangen −7,3; Flensburg −6,5; Straubing −6,1; Coburg +5,7 | Kaufbeuren −9,4; Flensburg −8,6; Straubing −6,1; Memmingen −5,6; Ludwigshafen −5,4 |
| Kreise ohne eigenes Hex (Einwohner) | 37 (3,91 Mio.) | 31 (3,41 Mio.) | 30 (2,98 Mio.) |
| Kreise mit eigenem Hex, deren `cell` im Nachbarkreis liegt | 9 | 15 | 13 |
| Banner auf dem Hex eines anderen Kreises / auf Ausland oder Wasser | 16 / 0 | 9 / 0 | 13 / 0 |
| Zellen mit mehr als einer Stadt | 0 | 0 | 0 |
| Wasserhexe in Grenzlücken zu Land gemacht (Sliver) | 0 | 0 | 2 |
| Landhexe Deutschland / Auslandshexe | 2 148 / 1 870 | 2 148 / 1 871 | 2 146 / 1 872 |
| Hexfläche ÷ Landfläche, Deutschland (Länder min–max) | 1,011 (HH 0,70 – HB 1,28) | 1,011 (HB 0,85 – BE 1,18) | 1,010 (HB 0,85 – BE 1,18) |
| `pipeline check` | 58 pass, 1 warn, 0 fail | 58 / 1 / 0 | 58 / 1 / 0 |

Laufzeiten: die drei Varianten liefen gleichzeitig (Werte daher nur untereinander vergleichbar, nicht absolut).
Die einzige WARN in allen drei ist `lens vacancy: ~10 % der Landzellen null` (unverändert seit P6b).

**Entscheidung: 1:3 Mio.** Regel des Plans: die gröbste Fassung, bei der höchstens wenige (Ziel unter 10) Kreise
über ±10 % liegen. 1:10 Mio. hat 29, 1:3 Mio. und 1:1 Mio. haben 0 (und je 6 über ±5 %); 1:3 Mio. ist die gröbere
und die kleinere Datei (Faktor 4 gegenüber 1:1 Mio.). Die Kreise ohne eigenes Hex, Banner auf fremdem Hex und
`cell` im Nachbarkreis bewegen sich zwischen den Fassungen nur im Rahmen des Lage-Rauschens (Abschnitt 3); sie sind
überwiegend Folge der Hexgröße (166 km² je Hex gegen kreisfreie Städte unter 100 km²) und der Ringform von
Landkreisen um ihre Stadt (Schwerpunkt im Loch), nicht der Grenzgenauigkeit.

Sliver (Review-Fokus 3): Bei gleichem Maßstab für Inland und Ausland macht die Sliver-Regel bei 1:10 und 1:3 Mio.
am Rand 8 keine Wasserhexe zu Land; bei 1:1 Mio. zwei.

## 2. Kartenrand (Grenzfassung 1:3 Mio.)

| Rand | Gitter (Spalten × Zeilen = Zellen) | `world.json` | `web/data` gesamt | Karte reicht bis (lon, lat) | `bbox_lonlat` reicht? | WorldCover-Fenster | check |
|---|---|---|---|---|---|---|---|
| 8 · R = 64 km | 57 × 84 = 4 788 | 230 kB | 1 725 kB | 4,27–17,01 / 46,38–55,70 | ja (2–18) | 4,01–17,07, gecacht | 58/1/0 |
| 12 · R = 96 km | 62 × 90 = 5 580 | 262 kB | 1 837 kB | 3,72–17,65 / 45,99–55,99 | ja | 3,46–17,63, gecacht | 56/1/0, **Zugspitze auf Auslands-Hex (nicht geprüft)**, Flensburg ohne Stichprobe |
| 12,5 · R = 100 km | 62 × 90 = 5 580 | 263 kB | 1 840 kB | 3,65–17,59 / 46,03–56,03 | ja | 3,39–17,70, gecacht | 58/1/0 |
| 16 · R = 128 km | 66 × 95 = 6 270 | 290 kB | 1 958 kB | 3,16–18,08 / 45,72–56,28 | **nein** (Ost > 18) → 2–19 | 2,90–18,00 (an 18 gekappt) | 57/2/0, WARN Wuppertal+Remscheid auf einer Zelle |
| **20 · R = 160 km** | 71 × 100 = 7 100 | 322 kB | 2 079 kB | 2,59–18,74 / 45,44–56,57 | nein → **2–19** | 2,33–18,77, 8 Kacheln neu | 58/1/0 |

„Karte reicht bis“ = Ecken der äußersten Hexe einschließlich des Überhangs von `HexGrid.covering`. Bei 16 und 20 lief
die Messung mit `bbox_lonlat` (2, 45, 19, 57); dafür lud die Pipeline sechs ETOPO-Bänder (Längen 2–19) und acht
WorldCover-Kacheln (Spalten E000 und E018) in den privaten Cache.

12,5 und 20 sind zusätzlich gemessen: Der Rand verschiebt das Hexraster gegenüber Deutschland (Abschnitt 3).
Bei 100 km und 160 km liegt das Raster bis auf 1,4 km bzw. 1,0 km so wie beim kalibrierten Rand 64 km.

Screenshots (1440 × 900, Startansicht und maximal herausgezoomt): `docs/abnahme/a1/P10c-rand-<m>-start.png`,
`P10c-rand-<m>-minzoom.png` für m = 8, 12, 12.5, 16, 20 (seit der Korrekturwelle FIX nicht mehr im Arbeitsbaum, nur noch in der Git-Historie). Befund:

- Bei jedem gemessenen Rand bleibt in der Startansicht links und rechts ein senkrechter Übergang von Gelände zu Nebel
  im Fenster. Er wandert mit dem Rand nach außen und wird breiter: bei 64 km etwa bei x ≈ 360 und 1080 px mit
  einem rund 60 px breiten Verlauf, bei 160 km etwa bei x ≈ 270 und 1180 px mit einem rund 150 px breiten Verlauf.
  Die Nachbarländer (Benelux, Frankreich, Schweiz, Österreich, Tschechien, Polen) laufen bei 160 km deutlich als
  graues Gelände in den Nebel aus, bei 64 km nur als schmaler Saum.
- Damit der Übergang die Startansicht bei 1440 × 900 ganz verlässt, müsste die Karte etwa 1 540 km breit sein
  (Maßstab der Startansicht rund 0,94 px/km: die 769 km breite Karte bei Rand 64 km füllt im Screenshot rund 720 px;
  Deutschland ist rund 641 km breit), also ein Rand von rund 450 km (Faktor 56). Grob geschätzt hieße das rund
  16 500 Zellen, `world.json` um 0,75 MB und ein Quellfenster weit über 2–19° Länge hinaus (ETOPO, WorldCover).
  Nicht gebaut. Weil der Nebel (`drawEdgeFog`) genau den Rand als Verlaufsbreite nimmt, wäre der Übergang dann
  kein Strich mehr, sondern ein Verlauf über die ganze Fensterseite.
- Maximal herausgezoomt (0,6 × Startmaßstab) steht die Karte bei jedem Rand als Rechteck mit weichem Rand im Nebel;
  das ändert der Rand nicht.

**Entscheidung: 20 · R = 160 km** mit `bbox_lonlat` (2, 45, 19, 57). Kein gemessener Wert erreicht das Ziel des
Plans (kein senkrechter Übergang in der Startansicht). Gewählt ist der beste gemessene Wert: der breiteste und
weichste Auslauf, bei dem alle Kalibrier- und Stadtpunkte PASS bleiben und keine neue WARN entsteht. 12 fällt
heraus (Zugspitze auf einem österreichischen Hex), 16 bringt eine neue WARN (Wuppertal und Remscheid auf einer
Zelle, Wuppertal ohne eigenes Hex) und reicht über das alte Quellfenster hinaus. Kosten: 7 100 statt 4 788 Zellen,
`world.json` 322 statt 230 kB, `web/data` 2,1 statt 1,7 MB; Bauzeit `world` 2,8 statt 2,2 s.

## 3. Lage-Rauschen des Hexrasters

Der Rand verschiebt den Ursprung des Rasters (`x = E/1000 − min_x + margin`, ebenso `y`). Das Raster wiederholt sich
nur bei Verschiebung um Gittervektoren (√3 · R = 13,86 km waagrecht, 1,5 · R = 12 km je Zeile mit halbem Versatz).
Jeder Rand tastet Deutschland also anders ab. Eine Reihe benachbarter Ränder (bbox 2–19, 1:3 Mio.) zeigt, wie stark
die Zählwerte davon abhängen:

| Rand (· R) | 18 | 18,5 | 19 | 19,5 | 20 | 20,5 |
|---|---|---|---|---|---|---|
| Landhexe | 2 149 | 2 144 | 2 148 | 2 145 | 2 152 | 2 150 |
| Kreise ohne eigenes Hex | 34 | 35 | 32 | 38 | 38 | 40 |
| `cell` im Nachbarkreis | 21 | 11 | 13 | 12 | 13 | 16 |
| Banner auf Hex eines anderen Kreises | 13 | 15 | 14 | 17 | 16 | 16 |
| Zellen mit mehr als einer Stadt | 1 | 3 | 1 | 0 | 0 | 1 |
| Zugspitze | Ausland | Ausland | PASS | Ausland | PASS | PASS |
| Raster über ±10 % / ±5 % | 0 / 6 | 0 / 6 | 0 / 6 | 0 / 6 | 0 / 6 | 0 / 6 |

Folgerungen: Die Rasterabweichung (Zensus gegen Eurostat) hängt nur an der Grenzfassung, nicht an der Rasterlage.
Kreise ohne eigenes Hex (30–40), Banner auf fremdem Hex (9–17) und `cell` im Nachbarkreis (11–23) schwanken mit der
Lage um mehr, als die Grenzfassung sie verändert. Die Zugspitze liegt am Grenzhex zu Österreich und fällt bei etwa
der Hälfte der Lagen auf ein Auslands-Hex; ihr PASS hängt an der Rasterlage.

## 4. Neubau und Vorher/Nachher

`uv run python -m pipeline all --profile de --offline` (Worktree, eigenes `data/`: unveränderte Quellen als Sicht auf
den geteilten Rohdaten-Cache, GISCO/ETOPO/WorldCover mit den neuen Dateien): Exit 0, 266 s (davon `process mastr`
201,5 s, `airports_eu` 48,7 s), Spitzenspeicher 640 MB. `check: 58 pass, 1 warn, 0 fail`; einzige WARN
`lens vacancy: 10,1 % der 2 152 Landzellen null` (seit P6b, Zensus-Geheimhaltung). Die frühere WARN
`natural_earth_roads: no files cited` ist mit dem neu gebauten `sources.json` weg. `web/data` ist byte-gleich zur
Messvariante 1:3 Mio./Rand 20.

| Kennzahl | vorher (3c88f5a: 1:10 Mio., 64 km) | nachher (1:3 Mio., 160 km) |
|---|---|---|
| Gitter | 57 × 84 = 4 788 | 71 × 100 = 7 100 |
| `world.json` / `lenses.json` / `web/data` gesamt | 230 / 623 / 1 725 kB | 322 / 877 / 2 079 kB |
| Landhexe Deutschland | 2 148 | 2 152 |
| Raster über ±10 % / ±5 % | 29 / 77 | 0 / 6 |
| Kreise ohne eigenes Hex (Einwohner) | 37 (3,91 Mio.) | 38 (3,87 Mio.) |
| `cell` im Nachbarkreis | 9 | 13 |
| Banner auf Hex eines anderen Kreises | 16 | 16 |
| Zellen mit mehr als einer Stadt | 0 | 0 |
| Sliver-Hexe | 0 | 3 (Kattegat bei 10,2° O/56,2° N, Strelasund 13,0/54,4, Stettiner Haff 14,2/53,7: Küste, nicht Landesgrenze) |

Rasterlinsen der fünf Kreise mit zuvor großer Abweichung (`counties.json`; Raster ÷ Eurostat, dann Durchschnittsalter,
Ausländeranteil, Eigentümerquote, Nettokaltmiete €/m², Leerstand):

| Kreis | Verhältnis | Alter | Ausländer | Eigentum | Miete | Leerstand | eigenes Hex |
|---|---|---|---|---|---|---|---|
| Osnabrück, Kreisfreie Stadt | 0,690 → 1,015 | 40,9 → 42,0 | 16,3 → 14,8 % | 25,7 → 33,1 % | 7,44 → 7,29 | 3,2 → 3,1 % | ja → ja |
| Osnabrück, Landkreis | 1,162 → 1,000 | 44,0 → 44,0 | 10,9 → 10,9 % | 55,2 → 56,1 % | 5,88 → 5,73 | 3,6 → 3,7 % | ja → ja |
| Trier, Kreisfreie Stadt | 0,713 → 1,000 | 42,2 → 42,1 | 13,4 → 15,8 % | 37,5 → 31,6 % | 7,98 → 7,92 | 4,8 → 5,6 % | nein → ja |
| Frankenthal (Pfalz), Kreisfreie Stadt | 1,210 → 1,044 | 44,5 → 44,5 | 19,5 → 19,2 % | 47,1 → 48,7 % | 7,00 → 7,11 | 3,2 → 3,2 % | nein → nein |
| Augsburg, Landkreis | 0,806 → 0,954 | 43,4 → 43,6 | 10,4 → 11,2 % | 63,7 → 61,4 % | 7,43 → 7,48 | 4,3 → 4,2 % | ja → ja |

Die Städte gewinnen ihre Kernzellen zurück (Osnabrück, Trier): Eigentümerquote und Ausländeranteil verschieben sich
um mehrere Prozentpunkte, die Werte der Landkreise kaum.
