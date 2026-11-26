# M2 Machbarkeit Marktstammdatenregister (MaStR) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Belegen oder widerlegen, dass es eine anmeldefreie, stabile Download-URL des MaStR-Gesamtexports gibt, die sich mit der Standardbibliothek streamen lässt und Koordinaten, Leistung, Status und Inbetriebnahme großer Anlagen enthält.

**Architecture:** Wegwerf-Skript `spikes/m2_mastr.py` ermittelt die URL, prüft Größe per HEAD, liest das ZIP-Verzeichnis per Range und streamt eine Teildatei mit `zipfile` + `xml.etree.ElementTree.iterparse`. Ergebnis: `docs/research/machbarkeit-mastr.md`.

**Tech Stack:** Python-Standardbibliothek.

**Spec:** Entwurf §6.8, §7 (Zeile M2); R §5; Übersicht `00-uebersicht.md` §4, §5.7.12.

**Paket:** M2 · Branch `a1/M2` · hängt ab von: P0 · sonnet / high

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `spikes/m2_mastr.py` und `docs/research/machbarkeit-mastr.md`.
- Downloads in einen eigenen leeren Scratchpad-Ordner; Skript mit `python3 -I`; Download über 1 GB nur nach Messung per HEAD und nur, wenn die Größe das Abbruchkriterium nicht reißt.
- Keine Anmeldung, kein Formular, kein Captcha (Anti-Ziel, Sicherheitsregeln). Braucht der Download eines davon, ist M2 gescheitert.

## Review Focus

1. Dateiname mit Datum im Pfad: „stabil“ heißt, die URL lässt sich aus einer anmeldefreien Seite oder einem Muster ableiten, nicht nur heute raten.
2. Die XML-Dateien sind evtl. UTF-16 kodiert; `iterparse` braucht dann den passenden Decoder.
3. Koordinaten fehlen bei Kleinanlagen datenschutzbedingt; entscheidend sind Anlagen ≥ 1 MW und die Windparks.
4. Pumpspeicher und Batterien liegen in eigenen Speicher-Dateien, nicht in den Erzeugungseinheiten.
5. Laufzeit: Hochrechnung aus der gemessenen Rate für alle nötigen Teildateien.

---

### Task 1: URL und Größe

**Files:** Create `spikes/m2_mastr.py`

- [ ] **Step 1:** Seite `https://www.marktstammdatenregister.de/MaStR/Datendownload` (und `download.marktstammdatenregister.de`) abrufen; Link auf den Gesamtdatenexport (`Gesamtdatenexport_JJJJMMTT_*.zip`) im HTML suchen. Ist der Link nur per JavaScript erzeugt: im JS-Quelltext nach dem Muster suchen. Ausgabe: URL, Ableitungsregel.
- [ ] **Step 2:** HEAD auf die URL: Status, `Content-Length`, `Last-Modified`, Range-Unterstützung.
- [ ] **Step 3:** ZIP-Zentralverzeichnis per Range lesen (letzte 64 kB, ZIP64 beachten); Liste der Dateien mit Größen (`EinheitenWind*.xml`, `EinheitenSolar*.xml`, `EinheitenVerbrennung*.xml`, `EinheitenKernkraft*.xml`, `EinheitenWasser*.xml`, `EinheitenStromSpeicher*.xml`, `Lokationen*.xml`, `Marktakteure*.xml`).

### Task 2: Teildatei streamen

- [ ] **Step 1:** Eine Datei `EinheitenWind_1.xml` (oder die kleinste Wind-Teildatei) per Range-Request des lokalen ZIP-Eintrags laden oder das ganze ZIP laden, falls ≤ 5 GB; mit `iterparse` je Einheit lesen.
- [ ] **Step 2:** Felder je Einheit ausgeben und zählen: `EinheitMastrNummer`, `LokationMaStRNummer`, `Breitengrad`, `Laengengrad`, `Bruttoleistung`, `Nettonennleistung`, `EinheitBetriebsstatus`, `Inbetriebnahmedatum`, `Energietraeger`, `Lage` (See/Land), `NameStromerzeugungseinheit`, `AnlagenbetreiberMastrNummer`. Anteil mit Koordinate für Einheiten ≥ 1 MW.
- [ ] **Step 3:** Dasselbe für eine Verbrennungs- und eine Speicher-Teildatei (Pumpspeicher, Batterie).
- [ ] **Step 4:** Laufzeit und Speicher messen; Hochrechnung für alle Teildateien aus Task 1 Step 3.

### Task 3: Lizenz

- [ ] **Step 1:** Nutzungsbedingungen des MaStR-Datendownloads lesen (Datenlizenz Deutschland? Seite verlinken); höchstens einen Satz zitieren.

### Task 4: Notiz und Commit

**Files:** Create `docs/research/machbarkeit-mastr.md`

- [ ] **Step 1:** Abschnitte `## Frage`, `## Ergebnis` (erste Zeile „gelungen“ oder „gescheitert: <Kriterium>“), `## Belege`, `## Nicht belegt`, `## Folgen für P8a` (URL-Regel, Dateien, Feldnamen, Abbildung `Energietraeger` → Kategorien aus 00 §5.7.12, Statuswerte „In Betrieb“, Gruppierung je `LokationMaStRNummer`, Stand-Datum aus dem Dateinamen).
- [ ] **Step 2:** Abbruchkriterien aus Entwurf §7 einzeln: URL nur per JavaScript/Formular; Anmeldung nötig; keine Koordinaten bei großen Anlagen; Lauf > ~30 min; Download > ~5 GB.
- [ ] **Step 3:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` → unverändert.
- [ ] **Step 4:** Commit `spike: M2 MaStR-Machbarkeit`.

**Rückfallebene bei „gescheitert“:** OPSD `conventional_power_plants_DE.csv` (2020-10-01) + WRI GPPD v1.3 (R §5); P8a Variante B. Die Notiz bestätigt per HEAD, dass beide URLs aus R §5 heute antworten.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| URL und Ableitungsregel | Skriptausgabe Task 1 Step 1 |
| Größe | HEAD-Ausgabe Task 1 Step 2 |
| Felder und Koordinatenanteil | Zählung Task 2 Step 2–3 |
| Laufzeit | Messung Task 2 Step 4 |
| Rückfall-URLs erreichbar | HEAD-Ausgabe (bei „gescheitert“) |

## Selbstprüfung

- Alle fünf Abbruchkriterien haben einen Prüfschritt; die Notiz liefert P8a alle Feldnamen.
