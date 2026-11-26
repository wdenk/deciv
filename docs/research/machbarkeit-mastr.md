# Machbarkeit M2: MaStR-Gesamtexport (Kraftwerke mit Koordinaten)

Stand der Messungen: 2026-11-26 (Export `Gesamtdatenexport_20261126_26.2.zip`). Skript: `spikes/m2_mastr.py` (nur Standardbibliothek, Aufruf mit `python3 -I`). Alle Zahlen unter „Belege“ stammen aus Läufen dieses Tages; Rohausgaben liegen im Scratchpad-Ordner des Laufs, nicht im Git.

## Frage

Gibt es eine anmeldefreie, stabile Download-URL des MaStR-Gesamtexports, und lässt er sich mit der Standardbibliothek streamen? Enthält er Koordinaten, Leistung, Status und Inbetriebnahme **großer** Anlagen (Entwurf §6.8, §7 Zeile M2)?

## Ergebnis

**gelungen für Wind, Solar, Wasser (inkl. Pumpspeicher), Batterien, Biomasse und Kernkraft; teilweise gescheitert: keine Koordinaten bei großen Anlagen (nur konventionelle Verbrennung, Kohle/Gas/Öl ≥ 10 MW).**

- Das Ziel nach Entwurf §6.8 („Gesamtexport mit Wind und Solar“) ist erreicht: URL anmeldefrei aus statischem HTML ableitbar, 3,31 GB (< 5 GB), `zipfile` + `iterparse` genügt, Koordinaten bei ≥ 1 MW nahezu vollständig (Wind 100,0 %, Solar 99,9 %, Wasser 100 %, Batterie/Pumpspeicher ca. 99 %).
- Abbruchkriterium „keine Koordinaten bei großen Anlagen“ trifft für die **Verbrennungseinheiten** zu: In Betrieb und ≥ 50 MW hat keine der 252 Einheiten eine Koordinate (≥ 10 MW: 23 von 719). Es fehlen auch PLZ und Ort; vorhanden bleiben nur Landkreis und 5-stelliger Kreisschlüssel.
- Folge: P8a läuft in **Variante A für Wind, Solar, Wasser, Pumpspeicher, Batterie, Biomasse, Geothermie**. Konventionelle Anlagen (Kohle, Gas, Öl) brauchen dafür OPSD (Rückfallebene, Stand 2020-10-01, alle 909 Zeilen mit lat/lon). Die Entscheidung, ob das als „gelungen“ oder „gescheitert“ in Übersicht §4 zählt, liegt beim Orchestrator. Mein Vorschlag: Variante A mit OPSD-Ergänzung für `coal`, `gas`, `oil`.

## Belege

**URL und Ableitungsregel (Skript `url`).**
- `https://www.marktstammdatenregister.de/MaStR/Datendownload` antwortet 200 (77.364 Byte HTML). Der Link steht im statischen HTML, kein JavaScript, kein Formular, kein Captcha (`<form` 0 Treffer, `captcha` 0 Treffer).
- Ergebnis: `https://download.marktstammdatenregister.de/Gesamtdatenexport_20261126_26.2.zip` (Regex `https://download\.marktstammdatenregister\.de/Gesamtdatenexport_\d{8}_[\d.]+\.zip`, genau 1 Treffer außerhalb von `/Stichtag/`).
- Name = `Gesamtdatenexport_<JJJJMMTT>_<Version>.zip`. Die Versionsnummer (hier `26.2`) ist **nicht** erratbar, die URL muss aus der Seite gelesen werden. Die Seite sagt, der Export werde „in der Regel um 5:00 Uhr“ aktualisiert (Titel „Gesamtdatenauszug vom Vortag“).
- Quartals-Stichtage derselben Seite: `…/Stichtag/Gesamtdatenexport_20261001_26.1.zip` (HEAD 200, 3.218.297.640 Byte). Ältere Stichtage tragen teils einen Hash im Namen, auch sie stehen als Link im HTML.

**Größe, Range (HEAD und GET mit Range).**
- `Content-Length: 3313720805` (3,31 GB), `Last-Modified: Thu, 26 Nov 2026 02:36:05 GMT`, `Accept-Ranges: bytes`, Range-GET liefert 206.
- Download vollständig: 3.313.720.805 Byte in 1609 s (≈ 2,06 MB/s); Dateigröße auf der Platte identisch mit `Content-Length`.
- Zentralverzeichnis per Range gelesen: 1 Anfrage, 220.645 Byte, 450 Einträge, 68.050 MB entpackt (`zipfile` las das Verzeichnis über die Klasse `RangeFile` im Skript ohne Sonderbehandlung).

**Dateien (Auszug, Größen entpackt).**
- `EinheitenWind.xml` 209 MB (1 Datei); `EinheitenVerbrennung.xml` 286 MB; `EinheitenWasser.xml` 30 MB; `EinheitenBiomasse.xml` 88 MB; `EinheitenKernkraft.xml` 21 kB; `EinheitenGeothermieGrubengasDruckentspannung.xml` 1,1 MB.
- `EinheitenSolar_1..67.xml` je ≈ 380 MB (zusammen 23,7 GB); `EinheitenStromSpeicher_1..30.xml` je ≈ 320 MB (9,6 GB).
- Weitere: `Lokationen_1..70`, `Marktakteure_1..59`, `Netzanschlusspunkte_1..61`, `Katalogwerte.xml` (415 kB), `Katalogkategorien.xml`. `Lokationen` und `Netzanschlusspunkte` enthalten **keine** Koordinaten (Kopf gelesen).

**Kodierung.** Alle XML-Dateien sind UTF-16 mit BOM (`FF FE`, Deklaration `encoding='UTF-16'`). `ET.iterparse` auf `zipfile.ZipFile.open()` liest sie ohne eigenen Decoder.

**Codewerte.** Betriebsstatus, Energieträger, Technologie, Land, Bundesland, Seelage usw. stehen als Zahlencode; Klartext in `Katalogwerte.xml` (`Id`, `Wert`, `KatalogKategorieId`). Betriebsstatus: `35` = In Betrieb, `31` = In Planung, `37` = Vorübergehend stillgelegt, `38` = Endgültig stillgelegt. `Land` 84 = Deutschland. Leistungen sind in **kW** (Windanlage `Bruttoleistung` 3000.000 = 3 MW).

**Zählung je Gruppe** (Status 35, Bruttoleistung ≥ 1 MW, **ohne** Filter auf `Land`; Koordinate = `Breitengrad` und `Laengengrad` gefüllt):

| Gruppe | Einheiten gesamt | in Betrieb | ≥ 1 MW | davon mit Koordinate | ≥ 1 MW (MW) | ≥ 10 MW mit Koordinate |
|---|---|---|---|---|---|---|
| Wind | 44.445 | 32.365 | 26.678 | 26.667 (100,0 %) | 81.225 | 207 von 207 |
| Solar | 6.697.984 | 6.530.622 | 9.279 | 9.271 (99,9 %) | 46.922 | 992 von 994 |
| Wasser | 8.827 | 8.594 | 787 | 787 (100 %) | 4.610 | 99 von 99 |
| Speicher (Batterie, Pumpspeicher u. a.) | 2.980.464 | 2.930.284 | 694 | 689 (99,3 %) | 14.708 | 222 von 224 |
| Biomasse | 24.490 | 21.695 | 1.043 | 1.035 (99,2 %) | 2.929 | 47 von 49 |
| Verbrennung (Kohle, Gas, Öl, Abfall) | 94.508 | 80.597 | 3.822 | 3.017 (78,9 %) | 78.115 | **23 von 719** |
| Geothermie, Grubengas u. a. | 336 | 238 | 115 | 103 (89,6 %) | 333 | 0 von 4 |
| Kernkraft | 6 | **0** | 0 | – | – | – |

- **Verbrennung ≥ 50 MW:** 252 Einheiten, 59.620 MW, **0** mit Koordinate; ≥ 100 MW: 138 Einheiten, 52.068 MW, 0 mit Koordinate. Beispiele ohne Koordinate: Neurath F/G (1110 MW, Kreisschlüssel `05162`), Datteln 4, Niederaußem K, Lippendorf R/S, GKM Block 9. Bruttoleistung in Betrieb ≥ 1 MW je Träger: Erdgas 33.060 MW, Steinkohle 16.292, Braunkohle 15.786, Mineralöl 6.352.
- **Offshore-Wind:** 1.821 Einheiten in Betrieb ≥ 1 MW mit `Seelage` (Nordsee 640, Ostsee 639) oder `Bundesland` = 1416 (Ausschließliche Wirtschaftszone), alle 1.821 mit Koordinate. Die Trennung `Seelage` gegen `Bundesland` = 1416 wurde nicht einzeln ausgezählt.
- **Kernkraft:** Alle 6 Einheiten haben Status 38 (Endgültig stillgelegt), keine mit Status 35. `count` 0 ist also eine echte Null.
- **Pumpspeicher:** In `EinheitenStromSpeicher_*` mit `Technologie` = 1537 (Feld `Pumpspeichertechnologie` 2920/2921): 122 Einheiten, 112 in Betrieb. Davon `Land` = 84 (Deutschland): 82 in Betrieb, 73 mit Koordinate, 6.290 MW brutto. Der Rest sind Anlagen in Österreich (19, Land 206, z. B. Silz, Rodund) und Luxemburg (11, Land 169). Ohne Landfilter würden ausländische Pumpspeicher in die Karte geraten. Batterien: `Technologie` 524.
- **Pflichtfelder bei ≥ 1 MW in Betrieb:** `LokationMaStRNummer` und `Inbetriebnahmedatum` sind bei Wind, Solar, Wasser, Verbrennung, Speicher und Biomasse in allen gezählten Fällen gefüllt (Wind 26.678 von 26.678, Verbrennung 3.822 von 3.822, Speicher 694 von 694). Verschiedene Lokationen ≥ 1 MW: Wind 7.936, Solar 7.929, Verbrennung 2.782, Speicher 620, Wasser 549, Biomasse 896.
- **Feldnamen** (alle in der Einheitendatei vorhanden): `EinheitMastrNummer`, `LokationMaStRNummer`, `Breitengrad`, `Laengengrad` (Dezimalgrad mit Punkt, z. B. `51.270068`), `Bruttoleistung`, `Nettonennleistung`, `EinheitBetriebsstatus`, `Inbetriebnahmedatum` (`JJJJ-MM-TT`), `DatumEndgueltigeStilllegung`, `Energietraeger`, `Technologie`, `Seelage` (nur Wind See), `WindAnLandOderAufSee`, `Bundesland`, `Land`, `Landkreis`, `Gemeindeschluessel`, `NameStromerzeugungseinheit`, `NameWindpark`, `NameKraftwerk` (in der Kernkraftdatei belegt), `AnlagenbetreiberMastrNummer`. Das Feld `Lage` aus dem Plan gibt es nicht; es heißt `Seelage` (Wind) bzw. `WindAnLandOderAufSee`. Der Betreiber steht nur als Nummer (`ABR…`) in der Einheit, der Klartextname liegt in `Marktakteure_*`.
- **Elementnamen je Datei:** Wurzel `EinheitenWind`, Einheit `EinheitWind`; analog `EinheitVerbrennung`, `EinheitKernkraft`, `EinheitSolar`, `EinheitStromSpeicher`.

**Laufzeit und Speicher (Messung, macOS, Python 3.15, Datei lokal, `/usr/bin/time -l`).**

| Teil | Dauer | max. Speicher |
|---|---|---|
| Solar, 67 Dateien, 6.697.984 Einheiten | 227,8 s | 554 MB |
| Speicher, 30 Dateien, 2.980.464 Einheiten | 91,7 s | 493 MB |
| Wind | 1,5 s | 67 MB |
| Verbrennung | 2,4 s | 377 MB |
| Wasser, Biomasse, Geothermie, Kernkraft | zusammen ≈ 1,1 s | ≤ 142 MB |
| **Summe Streaming** | **≈ 325 s (5,4 min)** | |

- Das Streaming allein liegt weit unter 30 Minuten. Der Download des ganzen ZIP (26,8 min bei ≈ 2,06 MB/s) plus Streaming (5,4 min) ergibt ≈ 32 Minuten (Grenzfall zum Richtwert 30 min, netzabhängig). Wer nur die nötigen Einträge per Range holt (gepackt ≈ 1,67 GB: Solar 1.149 MB, Speicher 486 MB, Rest ≈ 30 MB), käme bei gleicher Rate auf ≈ 13,5 Minuten (Hochrechnung, nicht gemessen).
- Fehlerbild: Während des laufenden Gesamtdownloads brach eine parallele Range-Abfrage einmal mit `ConnectionResetError` ab; der Server ist also nicht unbegrenzt parallel belastbar.

**Lizenz (Task 3).**
- Die Seite `Datendownload` nennt am Export „Lizenz: Datenlizenz Deutschland – Namensnennung – Version 2.0“ (Link `https://www.govdata.de/dl-de/by-2-0`, HTTP 200). Der Impressums-Link („Nutzungsbedingungen“) führt zu `https://www.marktstammdatenregister.de/MaStR/Startseite/Impressum` (HTTP 200); dort heißt es, die Daten in `.xls`/`.csv` und des Webdienstes stünden „unter der Datenlizenz Deutschland – Namensnennung – Version 2.0“ (das XML-ZIP ist dort nicht ausdrücklich genannt, auf der Download-Seite aber gekennzeichnet).
- Die Lizenz: „Jede Nutzung ist unter den Bedingungen dieser […] Lizenz zulässig“ (govdata.de); Änderungen sind im Quellenvermerk zu kennzeichnen. Quellenvermerk also z. B. „Bundesnetzagentur, Marktstammdatenregister, Stand JJJJ-MM-TT, DL-DE/BY-2.0, verändert“.

**Rückfall-URLs (HEAD, heute erreichbar).**
- OPSD `https://data.open-power-system-data.org/conventional_power_plants/2020-10-01/conventional_power_plants_DE.csv`: 200, 317.384 Byte, `Last-Modified` 2020-10-01. Inhalt (geladen): 909 Zeilen, alle mit `lat` und `lon`; Spalten u. a. `name_bnetza`, `company`, `postcode`, `city`, `capacity_net_bnetza`, `capacity_gross_uba`, `energy_source`, `commissioned`, `shutdown`, `status`; Status: 747 `operating`, 110 `shutdown`; Energieträger u. a. 119 Hard coal, 76 Lignite, 305 Natural gas, 56 Oil, 167 Hydro, 9 Nuclear.
- WRI GPPD v1.3 `https://wri-dataportal-prod.s3.amazonaws.com/manual/global_power_plant_database_v_1_3.zip`: 200, 4.178.889 Byte, `Last-Modified` 2021-06-02.

## Nicht belegt

- Ob die fehlenden Koordinaten der Großkraftwerke Absicht (Schutz kritischer Infrastruktur) oder Datenlücke sind: nicht untersucht, die Datei zeigt nur, dass sie fehlen. Auch ob sie in späteren Exporten auftauchen, ist offen.
- Zuordnung der Energieträger zu den Kategorien aus 00 §5.7.12 (Tabelle unten) ist mein Vorschlag, nicht gegen die Dokumentation des Exports (`Dokumentation MaStR Gesamtdatenexport`) geprüft; diese ZIP wurde nicht geladen.
- Die ≥ 1-MW-Zahlen enthalten Einheiten außerhalb Deutschlands (Land 206 und 169 bei Pumpspeicher; 1 Einheit mit Land 231 in Verbrennung); nur für Pumpspeicher habe ich nach `Land` getrennt gezählt.
- Der Offshore-Anteil wurde nicht gegen `Kuestenentfernung` oder `Wassertiefe` geprüft; „Windpark“-Gruppierung nur über `LokationMaStRNummer`, `NameWindpark` ist nicht ausgewertet (43.508 von 44.445 gefüllt).
- Bruttoleistung gegen Nettonennleistung: Ich habe Brutto (sonst Netto) genutzt. Welche Basis P8a als `mw_basis` wählt, ist offen; beide Felder sind bei Wind zu 100 % gefüllt (44.445 von 44.445); bei Solar und Speicher nur in der ersten Teildatei geprüft (100.000 bzw. 99.999 von 100.000 Netto).
- Stabilität der Download-URL über Monate: nur der heutige Stand und die Stichtag-Liste der Seite belegt, kein Verlauf. Parallelität und Ratenbegrenzung des Servers: unbekannt.
- Die Standard-XML-Parser sind nach der Python-Dokumentation nicht gegen jede Angriffsform gehärtet (externe Entitäten, Entity-Expansion). Quelle hier ist eine Bundesbehörde über HTTPS, Dateien wurden nicht auf Entity-Deklarationen geprüft.
- Nicht ausgezählt: Anlagen der Marktakteure (`Marktakteure_*`), `AnlagenEeg*`, `AnlagenKwk` (Wärmeauskopplung) und `EinheitenGenehmigung`.

## Folgen für P8a

1. **Quelle:** URL aus der Seite lesen (Regex oben), `Stand` = Datum im Dateinamen (`20261126` → `2026-11-26`) für `vintage` „MaStR, Stand 2026-11-26“. Mit einem generischen User-Agent; das ZIP (3,3 GB) nicht ins Git, in `data/` cachen; nur die nötigen Einträge per Range zu holen spart ≈ 1,6 GB.
2. **Einträge:** `EinheitenWind.xml`, `EinheitenSolar_*.xml`, `EinheitenWasser.xml`, `EinheitenStromSpeicher_*.xml`, `EinheitenBiomasse.xml`, `EinheitenGeothermieGrubengasDruckentspannung.xml`, `EinheitenKernkraft.xml`, `Katalogwerte.xml`; `EinheitenVerbrennung.xml` nur für Kreis-/Betreiberangaben (keine Koordinaten bei großen Anlagen).
3. **Filter:** `EinheitBetriebsstatus` = `35`; `Land` = `84`; Leistung kW/1000 ≥ Schwelle (Profil); Koordinate vorhanden (Wind ≥ 1 MW: 11 Einheiten ≈ 40 MW ohne, vernachlässigbar); `Breitengrad`/`Laengengrad` mit `float()` (Punkt, keine deutsche Zahl). Der Skript-Ansatz `Bruttoleistung`, ersatzweise `Nettonennleistung`, ist `mw_basis: "brutto"`.
4. **Gruppierung:** je `LokationMaStRNummer` (bei ≥ 1 MW immer gefüllt); der Standort (`lon`, `lat`) ist der Mittelwert der Einheiten-Koordinaten, `years` = (min, max) der Inbetriebnahmejahre aus `Inbetriebnahmedatum`, `units` = Anzahl, `name` = `NameWindpark` bzw. `NameStromerzeugungseinheit`, `operator` = Klartext über `AnlagenbetreiberMastrNummer` nur, wenn `Marktakteure_*` mit gelesen wird (sonst `None`).
5. **Offshore:** `offshore` = wahr, wenn `Seelage` gefüllt oder `Bundesland` = `1416` (AWZ).
6. **Abbildung `Energietraeger` (Code → Kategorie 00 §5.7.12), Vorschlag:**

| Code | Klartext | Kategorie |
|---|---|---|
| 2494 | Kernenergie | `nuclear` (zurzeit 0 in Betrieb) |
| 2407, 2408 | Steinkohle, Braunkohle | `coal` (Koordinaten fehlen, siehe 7.) |
| 2410, 2411 | Erdgas, andere Gase | `gas` (Koordinaten fehlen) |
| 2409 | Mineralölprodukte | `oil` (Koordinaten fehlen) |
| 2412, 2413, 3030 | nicht biogener Abfall, Wärme, Wasserstoff | `other` |
| 2498 | Wasser | `hydro` |
| 2496 mit `Technologie` 1537 | Pumpspeicher | `pumped_storage` |
| 2496 mit `Technologie` 524 | Batterie | `battery` |
| 2496 mit 525, 526, 3067 | Druckluft, Schwungrad, Wasserstoffspeicher | `other` |
| 2497 | Wind | `wind` |
| 2495 | Solare Strahlungsenergie | `solar` |
| 2493 | Biomasse | `bio` |
| 2403 | Geothermie | `geothermal` |
| 2406, 2405, 2404, 2957, 2958 | Grubengas, Klärschlamm, Solarthermie, Druck aus Gas-/Wasserleitungen | `other` |

7. **Konventionelle Anlagen:** Kohle, Gas und Öl ≥ 10 MW ohne Koordinate. Vorschlag: für `coal`, `gas`, `oil` OPSD (`conventional_power_plants_DE.csv`, 909 Zeilen, alle mit `lat`/`lon`, `status` = `operating`) und `vintage` nennt beide Quellen („MaStR, Stand 2026-11-26; konventionelle Anlagen OPSD 2020-10-01“). Alternativ Kreismittelpunkt über `Gemeindeschluessel` (5 Stellen = Kreis), das ist zu grob für Zellen von ≈ 25 km und nur als Notlösung zu sehen. Keine Doppelzählung: aus MaStR nur die Träger der Tabelle oben ohne `coal`, `gas`, `oil`.
8. **Laufzeit:** P8a kann mit ≈ 6 Minuten Streaming (≈ 13,5 Minuten Download bei Range-Auswahl (Hochrechnung), ≈ 27 Minuten beim ganzen ZIP) rechnen; Testdaten klein halten (Fixture aus `EinheitenKernkraft.xml`, 6 Einheiten, 21 kB, UTF-16).
