# M3 Machbarkeit BA-Beschäftigtenstatistik – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Belegen oder widerlegen, dass die Bundesagentur für Arbeit sozialversicherungspflichtig Beschäftigte nach WZ-2008-Abschnitten (J, M, R und insgesamt) je Kreis, Land und Bund anmeldefrei als Datei anbietet, mit ausreichend wenig Geheimhaltung.

**Architecture:** Wegwerf-Skript `spikes/m3_ba.py` lädt die gefundene Datei, liest sie (XLSX über einen kleinen Leser, CSV mit Dezimalkomma) und zählt Abdeckung und Geheimhaltung. Ergebnis: `docs/research/machbarkeit-ba-beschaeftigte.md`.

**Tech Stack:** Python-Standardbibliothek.

**Spec:** Entwurf §6.5 (Science/Culture), §7 (Zeile M3), §12 Antwort 1; R §3.3; Übersicht `00-uebersicht.md` §4, §5.7.17.

**Paket:** M3 · Branch `a1/M3` · hängt ab von: P0 · sonnet / high

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `spikes/m3_ba.py` und `docs/research/machbarkeit-ba-beschaeftigte.md`.
- Keine Anmeldung, kein API-Schlüssel, kein Formular mit Zugangsdaten.
- Zahlen in deutschen Dateien mit Dezimalkomma/Tausenderpunkt explizit parsen (eigene kleine Funktion im Spike; `pipeline/core/denum.py` existiert evtl. noch nicht).

## Review Focus

1. Stichtag und Ort: Gesucht sind Beschäftigte **am Arbeitsort** (wie Eurostat), nicht am Wohnort.
2. Geheimhaltung: In der BA-Statistik stehen „*“ oder „X“ für geheim, „-“ für null; „-“ ist **kein** fehlender Wert.
3. Kreisschlüssel: Die Datei muss auf den aktuellen Gebietsstand (400 Kreise) passen; Altkreise zählen nicht.
4. Abschnitt M allein, nicht M+N gemeinsam.
5. Nutzungsbedingungen müssen eine Weitergabe der Zahlen mit Quellenangabe erlauben.

---

### Task 1: Angebot finden

**Files:** Create `spikes/m3_ba.py`

- [ ] **Step 1:** Auf `https://statistik.arbeitsagentur.de` die Produkte zu „Beschäftigte nach Wirtschaftszweigen“ (Kreise/Regionen, WZ 2008, Abschnitte) suchen; Kandidaten: Tabellen „Beschäftigte nach Wirtschaftszweigen (WZ 2008) – Deutschland, Länder, Kreise“, die Statistik-Datenbank-Exporte, die „Regionalreports“. Die gefundenen Datei-URLs (XLSX/CSV) protokollieren, mit HTTP-Status und Größe.
- [ ] **Step 2:** Prüfen, ob die URL ein stabiles Muster hat (Stichtag im Namen) und ohne Anmeldung, Cookies oder Formular lädt.

### Task 2: Datei lesen und zählen

- [ ] **Step 1:** Datei laden (eigener Scratchpad-Ordner), Blätter/Spalten ausgeben; Kreisschlüssel, Stichtag, Wirtschaftsabschnitte bestimmen.
- [ ] **Step 2:** Je Kreis Werte für insgesamt, J, M, R parsen. Zählen: Kreise mit Wert, mit Geheimhaltungszeichen, mit „-“; für J+M und für R getrennt den Anteil geheim gehaltener Kreise an 400.
- [ ] **Step 3:** Länder (16) und Bund prüfen.
- [ ] **Step 4:** Stichprobe gegen eine zweite Angabe: Summe der Kreise eines Landes = Landeswert (bei vollständigen Werten).

### Task 3: Nutzungsbedingungen

- [ ] **Step 1:** Nutzungsbedingungen der BA-Statistik lesen und verlinken; höchstens einen Satz zitieren.

### Task 4: Notiz und Commit

**Files:** Create `docs/research/machbarkeit-ba-beschaeftigte.md`

- [ ] **Step 1:** Abschnitte `## Frage`, `## Ergebnis` (erste Zeile „gelungen“ oder „gescheitert: <Kriterium>“), `## Belege`, `## Nicht belegt`, `## Folgen für P4f` (URL-Regel, Blatt, Spalten, Stichtag, Geheimhaltungszeichen, Zuordnung der Schlüssel zu 00 §5.7.17).
- [ ] **Step 2:** Abbruchkriterien aus Entwurf §7 einzeln: Anmeldung oder API-Schlüssel; nur PDF; Nutzung nicht frei; für J+M oder für R fehlen Werte in mehr als 10 % der 400 Kreise (= mehr als 40 Kreise).
- [ ] **Step 3:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` → unverändert.
- [ ] **Step 4:** Commit `spike: M3 BA-Beschäftigte-Machbarkeit`.

**Rückfallebene bei „gescheitert“:** Science und Culture sind für Kreise und Städte null; Länder und Bund aus Eurostat (J + M_N, R-U) – Entwurf §6.5, §12 Antwort 1. P4f entfällt; kein anderes Paket ändert sich (00 §4).

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| Datei-URL anmeldefrei | Abrufprotokoll Task 1 |
| Abdeckung und Geheimhaltung je Abschnitt | Zählung Task 2 Step 2 |
| Länder/Bund vorhanden | Ausgabe Task 2 Step 3 |
| Nutzungsbedingungen | Zitat mit URL |

## Selbstprüfung

- Das 10-%-Kriterium ist als Zahl (40 von 400 Kreisen) geprüft, getrennt für J+M und R.
