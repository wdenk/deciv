# Machbarkeit M3: Beschäftigte nach Wirtschaftsabschnitt je Kreis (Bundesagentur für Arbeit)

Stand der Prüfung: **2026-11-26**. Geprüft von einem Mac mit der Python-Standardbibliothek und `curl`
(generischer User-Agent, keine Anmeldung, keine Cookies, keine persönlichen Daten in Anfragen).
Skript: `spikes/m3_ba.py` (Wegwerf, liest XLSX selbst). Die geladenen Dateien (204 MB) liegen nicht im Repository, sondern unter
`/private/tmp/claude-501/-Users-jol--claude-spares-spare-Wk4Wg2/3a279a49-f617-4f4e-a6b4-09a44b198bba/scratchpad/m3/`.

## Frage

Gibt es sozialversicherungspflichtig Beschäftigte (SvB) am Arbeitsort nach WZ-2008-Abschnitt **J, M, R** und insgesamt je Kreis,
Land und Bund als anmeldefreie Datei, mit höchstens 10 % (40 von 400) geheim gehaltenen Kreisen für J+M und für R
(Entwurf §6.5, §7 Zeile M3)?

## Ergebnis

**gescheitert: Abschnitt M und Abschnitt R gibt es je Kreis in keiner anmeldefreien Datei einzeln. Der Kreisbericht der BA weist nur die
Sammelgruppen „L,M“ (Immobilien + freiberufliche/wissenschaftliche/technische Dienstleistungen) und „R,S,T“ (Kunst/Unterhaltung + sonstige
Dienstleistungen + private Haushalte) aus.** (Review-Schwerpunkt 4: „Abschnitt M allein“.)

Alle übrigen Abbruchkriterien sind **nicht** ausgelöst, und die Lieferung ist technisch sehr gut:

| Abbruchkriterium (Entwurf §7) | Befund | Beleg |
|---|---|---|
| Anmeldung oder API-Schlüssel | nicht ausgelöst: 401 Kreisdateien und 17 Länder-/Bundesdateien ohne Anmeldung, Cookie oder Formular geladen | Abschnitt „Belege“, 1 |
| nur PDF | nicht ausgelöst: XLSX | 1 |
| Nutzung nicht frei | nicht ausgelöst: Weitergabe mit Quellenangabe ausdrücklich erlaubt (Vorbehalt unten) | 4 |
| Werte fehlen für J+M oder R in > 40 von 400 Kreisen | durch Geheimhaltung **nicht** ausgelöst: J geheim in 1 von 401 Kreisen (0,2 %), „L,M“ 0, „R,S,T“ 0. **Aber** M und R fehlen als eigene Werte in 401 von 401 Kreisen (100 %) | 2 |

Die Sammelgruppen taugen nicht als stiller Ersatz: Nach den Länderdateien ist M nur **89,0 %** von „L,M“ (je Land 76,2 bis 92,9 %), R aber nur
**25,7 %** von „R,S,T“ (je Land 23,0 bis 35,8 %, Bremen nicht bildbar; Stichtag 31.03.2026). „R,S,T“ als Culture zu führen wäre also sachlich falsch;
„J + L,M“ als Science wäre eine Näherung, die der Auftraggeber entscheiden müsste (offene Frage §12, nicht von diesem Versuch zu beantworten).

**Rückfallebene** (Plan, Entwurf §6.5): Science und Culture für Kreise und Städte null; Länder und Bund aus Eurostat; P4f entfällt.
Entscheidungsvarianten für den Orchestrator unter „Folgen für P4f“.

## Belege

### 1. Angebot und Abruf (alle ohne Anmeldung)

Startseite `https://statistik.arbeitsagentur.de` → Fachstatistiken → Beschäftigung → Beschäftigte
(`…/Fachstatistiken/Beschaeftigung/Beschaeftigte/Beschaeftigte-Nav.html`, 200). Dort sind die Produkte aufgelistet; geprüft wurden:

| Produkt (topic_f) | Regional | WZ-Gliederung | Ergebnis |
|---|---|---|---|
| **Regionalreport über Beschäftigte** (`beschaeftigung-reg-bst-reg`) | Kreise (5-stellig) und Agenturen (3-stellig), je Region eine XLSX | Tabelle 2.3: Abschnitte, aber **„L,M“** und **„R,S,T“** zusammengefasst; darunter einzelne Gruppen (C-Untergruppen, N ohne ANÜ, 782/783, 86, 87/88) | **einzige Kreis-Datei mit WZ-Abschnitten** |
| Quartalszahlen WZ (`beschaeftigung-sozbe-wz-heft`) | nur Deutschland, West/Ost, 16 Länder | Abteilungen (2-stellig) und Gruppen | J, M, R einzeln summierbar, aber **keine Kreise** |
| SvB nach Merkmalen (`…-svb-kreise-merkmale`) | Deutschland, Länder, Kreise (AO und WO) | keine WZ | nicht geeignet |
| Gemeindedaten (`…-gemband`) | Gemeinden, Kreise | keine WZ | nicht geeignet |
| Betriebe/Betriebsgrößen (`…-bstbetr-bv`, Stand 30.06.2025 geöffnet) | Kreise nur in den Tabellen „Region“ (1.1, 2.1) | WZ-Tabelle 2.2 nur Deutschland und Länder, auch dort „L,M“; `…-bstbetr-heft` nur als Länderliste (2020) gesehen, nicht geöffnet | nicht geeignet |
| Arbeitsmarkt kommunal (`amk`, ZIP je Kreis, Aachen geöffnet) | Gemeinden, Jahreswerte 30.06. | nur 4 Sektoren (A, B–F, G–I, J–U) | nicht geeignet |
| Datenbanken Beschäftigungsstatistik | Kreise | nur „nach Berufen“ | keine WZ |
| API (`…/Service/API/API-BST.html`, 200) | Eckwerte Beschäftigung | keine WZ | nicht geeignet |
| Branchen im Fokus (interaktiv) | Kreise, Abschnitte und Abteilungen | siehe „Nicht belegt“ | keine Datei, nicht ausgewertet |

Der Regionalreport-Abruf (Kreise, Stichtag 31.03.2026):

- Listenseite: `https://statistik.arbeitsagentur.de/SiteGlobals/Forms/Suche/Einzelheftsuche/Einzelheftsuche_Formular.html?nn=25550&topic_f=beschaeftigung-reg-bst-reg`
  (20 Einträge je Seite, Seitenparameter `gtp=37408_list%253D<n>`, 28 Seiten für den Stand 202603; 544 Regionen, davon **401 fünfstellige**, 143 dreistellige Agenturen).
- **Dateimuster (stabil, Stichtag im Namen):**
  `https://statistik.arbeitsagentur.de/Statistikdaten/Detail/<JJJJMM>/iiia6/beschaeftigung-reg-bst-reg/bst-reg-<Kreisschlüssel5>-0-<JJJJMM>-xlsx.xlsx?__blob=publicationFile&v=1`
  - Beispiel Städteregion Aachen: `…/Detail/202603/iiia6/beschaeftigung-reg-bst-reg/bst-reg-05334-0-202603-xlsx.xlsx?…` → HTTP 200, 535 391 Byte, `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`.
  - Gleiches Muster für `202512` → HTTP 200, 534 562 Byte. Ein Muster ohne Stichtag („Aktuell“) → HTTP 404, es gibt also keine „aktuell“-URL.
- Lauf mit allen 401 Kreisdateien: 204 MB, rund 20 Minuten. **Die BA antwortet bei schneller Folge mit HTTP 429** (nach einigen Dutzend Abrufen binnen Minuten; die genaue Schwelle ist nicht ermittelt); das Skript wartet dann 30 bis 240 s (Verdopplung) und nutzt 1,5 s Pause.
- Länder und Bund (`beschaeftigung-sozbe-wz-heft`): `…/Detail/202603/iiia6/beschaeftigung-sozbe-wz-heft/wz-heft-<d|01…16>-0-202603-xlsx.xlsx?__blob=publicationFile&v=1`, 17 Dateien, alle 200, je etwa 0,6 MB.

### 2. Zählung (Task 2; Ausgabe `python3 -I spikes/m3_ba.py count <Ordner>`)

- Gelesen: **401** Kreisdateien, Blatt `Tabelle 2.3`, Spalte 1 „Mrz. 26“ (Stichtag 31. März 2026, in allen 401 Kopfzeilen); Schlüssel in der Kopfzeile = Dateiname in 401 von 401.
- Je Land: 01 → 15, 02 → 1, 03 → 45, 04 → 2, 05 → 53, 06 → 27, 07 → 36, 08 → 44, 09 → 96, 10 → 6, 11 → 1, 12 → 18, 13 → 8, 14 → 13, 15 → 14, 16 → 22 (Summe 401).

| Zeile in Tabelle 2.3 | mit Wert | geheim („*“) | „-“ | Zeile fehlt | geheim in % von 401 |
|---|---:|---:|---:|---:|---:|
| Insgesamt | 401 | 0 | 0 | 0 | 0,0 |
| **J** Information und Kommunikation | 400 | **1** (Coburg, Stadt, 09463) | 0 | 0 | 0,2 |
| **L,M** Immobilien, freiberufliche/wiss./techn. Dienstleistungen | 401 | 0 | 0 | 0 | 0,0 |
| **R,S,T** sonstige Dienstleistungen, private Haushalte | 401 | 0 | 0 | 0 | 0,0 |

- Schwelle: 40 von 400. J+M (gemessen als J und „L,M“): 1 Kreis gesperrt. R (gemessen als „R,S,T“): 0 Kreise gesperrt. Beide weit unter 40.
- **Kreissumme gleich Landeswert (Task 2 Schritt 4):** Für alle 16 Länder ist die Summe der Kreise für „Insgesamt“ gleich dem Landeswert aus den Länderdateien (z. B. Bayern 5 946 751). Für J, „L,M“ und „R,S,T“ gilt dasselbe in allen Ländern, in denen sich der Vergleich bilden lässt; nicht vergleichbar sind J in Bayern (Kreis Coburg gesperrt), J in Saarland und Mecklenburg-Vorpommern sowie „R,S,T“ in Bremen (Abteilungen im Landeswert gesperrt). Es gibt **keine einzige Abweichung**.
- Summe aller 401 Kreise „Insgesamt“: 34 823 794; Bund laut Länderdatei und Regionalreport: 34 825 934 (31.03.2026). Differenz 2 140 gleich Differenz Summe der Länder zu Bund; vermutlich nicht regional zuordenbare Beschäftigte (Annahme, nicht geprüft).
- Stichtag/Ort: Tabelle 2.3 weist SvB aus; das Impressum der Datei sagt: „Soweit nicht anders angegeben, beziehen sich alle Zahlen auf den Arbeitsort.“ (Review-Schwerpunkt 1 erfüllt.)
- **Gebietsstand:** Die Kopfzeile lautet „Gebietsstand des jeweiligen Stichtags“; Altkreise sind nicht dabei. Es sind aber **401** statt 400: **Hanau, Brüder-Grimm-Stadt (06415)** ist als eigener Kreis geführt, mit der Datei-Anmerkung „Die Stadt Hanau ist erst seit dem 01.01.2026 kreisfrei“ (Vorquartale dort „x“). Abgleich der 401 Schlüssel mit der GISCO-NUTS-3-Liste: nicht gemacht.

### 3. Länder und Bund (Task 2 Schritt 3)

`wz-heft`-Dateien (Blatt „SVB - Tabelle I“, Stichtag 31.03.2026). Es gibt Abteilungen, keine Abschnittszeilen; J = 58 bis 63, M = 69 bis 75, R = 90 bis 93 summiert:

- Bund: insgesamt 34 825 934; J 1 333 260; M 2 590 901; R 314 271.
- **M und R in allen 16 Ländern vollständig**; Summe der 16 Länder = Bundeswert (M 2 590 901, R 314 271).
- **J in 14 von 16 Ländern vollständig**; in Saarland (10) und Mecklenburg-Vorpommern (13) ist Abteilung 60 (Rundfunk) gesperrt. Dort bleibt J null, nie 0.
- Die Länderdateien enthalten also J, M, R einzeln, anders als die Kreisdateien. Deutschland und 16 Länder sind damit aus BA-Quellen belegt, falls die Länderebene aus derselben Quelle kommen soll (Entwurf §6.5: „gleiche Definition auf allen Ebenen“).

### 4. Nutzungsbedingungen (Task 3)

- Impressum der BA-Statistik: `https://statistik.arbeitsagentur.de/DE/Home/Service/Impressum/impressum_node.html` (Abschnitt „Nutzungs- und Bezugsbedingungen“).
  Wörtlich: Daten und Tabellen dürfen demnach „mit Quellenangabe weitergegeben, vervielfältigt und verbreitet werden“. Weitere Inhalte (gelesen, nicht zitiert): Inhalte dürfen nicht verändert oder verfälscht werden; eigene Berechnungen sind erlaubt und als solche kenntlich zu machen.
- Gleicher Text im Blatt „Impressum“ jeder Produktdatei (geprüft an `bst-reg-05334`).
- Quellenangabe: „© Statistik der Bundesagentur für Arbeit“, bei Veröffentlichung im Internet mit Link auf die Homepage der Statistik; Zitierhinweise:
  `https://statistik.arbeitsagentur.de/DE/Statischer-Content/Servicebereich-Navigation/Hinweise-Quellenangabe-Zitierung.pdf` („Quelle: Statistik der Bundesagentur für Arbeit, eigene Berechnungen“ bei Eigenberechnung).
- **Vorbehalt (Auslegung offen):** Derselbe Abschnitt verlangt für die Nutzung von „Produkten und Inhalten (zum Beispiel Methoden- und Qualitätsberichte) im urheberrechtlichen Sinne“ eine vorherige Genehmigung. Ob die reinen Zahlen darunter fallen, ist nicht entschieden; der Wortlaut sagt für „Daten und Tabellen“ „uneingeschränkt verwendet“. Für die Karte gilt: Quellenangabe in `SourceInfo`, Zahlen unverändert, Summen als „eigene Berechnung“ kennzeichnen.
- Geheimhaltung (Zeichenerklärung `…/Definitionen/Zeichenerklaerung.html`): „*“ = Wert geheim zu halten; „-“ = nichts vorhanden (Zahlenwert genau Null); „.“ = kein Nachweis; „x“ = Nachweis nicht sinnvoll; „…“ = Angaben fallen später an; „( )“ = unsichere Datengrundlage. In den Regionalreports stehen „*“ und „x“ (Hanau, Vorquartale). Der Parser setzt `*`, `.`, `x` auf `None`, „-“ auf 0 (Selbsttest `python3 -I spikes/m3_ba.py selftest` → „OK“).

## Nicht belegt

- **Branchen im Fokus** (`…/Interaktive-Statistiken/Branchen-im-Fokus/Branchen-im-Fokus-Nav.html`): interaktives Werkzeug mit Kreisen, Wirtschaftsabschnitten und -abteilungen, Jahreswerte zum 30.06. (2025 geöffnet für Deutschland). Es weist „MN“ gemeinsam aus, die CSV-Links sind JavaScript (`href="#"`), die Daten kommen aus einem Sitzungsdienst (POST auf `…wz-liste.asc?…projectName=DR_BRANCHEN`), und die Seite sagt, Zahlenwerte würden in der Regel auf Vielfache von Zehn gerundet. Kreisabruf, Abteilungswerte für M (69 bis 75) und R (90 bis 93) und Geheimhaltung dort **nicht geprüft**. Auch kein stabiler Datei-Abruf je Kreis erkennbar; ein Weg über 400 Abfragen wäre ein Eingriff in ein interaktives Werkzeug und nicht „Datei“.
- Sonderauswertungen der BA (entgeltpflichtig) nicht geprüft; kein Kontakt aufgenommen.
- Ob die Regionalreports in früheren Quartalen bzw. mit Stichtag 30.06. (Jahreswert) dasselbe Blattlayout haben: nur 202603 vollständig gelesen; 202512 nur Abruf (HTTP 200), Aufbau nicht gelesen.
- Abgleich der 401 Kreisschlüssel (AGS) mit der NUTS-3-Liste von GISCO und mit 00 §5.7.17 (Bund/Länder-Schlüssel „DE1“): nicht durchgeführt. **Annahme** (Wissen, nicht in diesem Lauf geprüft): BA-Landeskennzahl 01 DEF, 02 DE6, 03 DE9, 04 DE5, 05 DEA, 06 DE7, 07 DEB, 08 DE1, 09 DE2, 10 DEC, 11 DE3, 12 DE4, 13 DE8, 14 DED, 15 DEE, 16 DEG.
- Die Aussage, die fehlenden 2 140 Beschäftigten bei Bund minus Länder seien nicht regional zuordenbar, ist eine Annahme.
- Der XML-Teil der XLSX wird mit `xml.etree.ElementTree` gelesen (Standardbibliothek, wie vorgegeben); Härtung gegen manipulierte Dateien (z. B. defusedxml) ist nicht geprüft und für eine Produktivquelle zu bewerten.
- Nutzungsbedingungen nur als Text gelesen, keine Rechtsprüfung; die Urheberrechtsklausel oben ist offen.

## Folgen für P4f

**Entscheidung nötig (liegt beim Orchestrator/Auftraggeber, nicht in diesem Paket):**

1. **Plan-Rückfall (Standard bei „gescheitert“):** P4f entfällt. Science und Culture bleiben für Kreise und Städte null; Länder und Bund aus Eurostat (Entwurf §6.5, 00 §4 Zeile M3).
2. **Lockerung der Definition (nur mit Zustimmung des Auftraggebers):** P4f liest die Kreisdateien und führt Science = J + „L,M“ (kenntlich als „J + Immobilien/freiberufliche Dienstleistungen“, M-Anteil 76 bis 93 % je Land, bundesweit 89,0 %). **Culture bleibt null**, weil „R,S,T“ nur zu rund 26 % aus R besteht. Länder und Bund könnten aus den `wz-heft`-Dateien die echten J, M, R beziehen, was aber eine andere Definition als die der Kreise ergäbe (§6.5 verlangt dieselbe Definition auf allen Ebenen).
3. Ein Weg über „Branchen im Fokus“ ist ungeprüft (oben) und nicht anmeldefrei als Datei belegt.

**Falls P4f nach Variante 2 doch läuft, gilt:**

- URL-Regel und Rate-Limit: siehe Belege 1. Vollabruf: 401 Dateien, 204 MB je Quartal, 429-Backoff nötig, Pause 1,5 s. Besser nur den Stichtag, den die Karte braucht (z. B. 30.06.), ein Mal je Quartal abrufen.
- Blatt `Tabelle 2.3`; Zeile 4 (Spalte A) enthält „Name (AGS)“, Zeile 5 den Stichtag; Datenzeilen ab Zeile 11; Spalte A = Abschnittskennung (`Insgesamt`, `A`, `B,D,E`, `C`, …, `J`, `K`, `L,M`, `N`, …, `R,S,T`), Spalte B Text, Spalte C Anteil, **Spalte D (Index 3) = aktueller Stichtag**, Spalten E bis H Vorquartale, I und J Veränderung. Zahlen sind echte Zahlen (ganze); Sperrzeichen sind Text („*“, „x“). Das Blatt „Tabelle 2.3“ steht in jeder Kreisdatei an derselben Stelle (401 von 401 gelesen).
- Schlüssel: Dateiname und Kopfzeile tragen den **fünfstelligen AGS** („08111“ passt zu 00 §5.7.17, `kreise`). Zusätzliche Fälle: **401 Kreise** (Hanau 06415 seit 01.01.2026 eigener Kreis; GISCO-NUTS-3 hat vermutlich noch 400 und führt Hanau im Main-Kinzig-Kreis; nicht geprüft), Berlin 11000, Hamburg 02000, Bremen 04011 und 04012.
- Geheimhaltung: „*“ → `None`, nie 0; Coburg, Stadt (09463) hat J gesperrt. Eine Stadt, deren Mitgliedskreis gesperrt ist, bleibt null (§6.5).
- Das Schema `rec = {"total", "J", "M", "R"}` aus 00 §5.7.17 lässt sich mit Kreisdateien **nicht** füllen (M und R fehlen); es müsste in Variante 2 `{"total", "J", "LM", "RST"}` heißen. Das ändert 00 §5.7.17 und damit P5a/P5b; deshalb Entscheidung vor Start von P4f.

**Für P5a (Erträge):** Bei Rückfall (Variante 1) keine Änderung (00 §4). Bei Variante 2 liegt Science auf Kreisebene mit anderem Nenner (SvB, `sv_employed` aus „Insgesamt“) und anderer Definition vor; Culture bleibt null.
