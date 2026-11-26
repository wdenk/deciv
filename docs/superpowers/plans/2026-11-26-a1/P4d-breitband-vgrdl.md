# P4d Quellen `breitband` und `vgrdl` – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gigabit-Versorgung der Haushalte (Breitbandatlas) und verfügbares Einkommen je Einwohner (VGR der Länder, R2B3) liegen je Kreis (AGS) vor (00 §5.7.13–§5.7.14).

**Architecture:** Zwei Quellmodule lesen je eine XLSX über `core.xlsx`. Weil die Tabellenköpfe ungeprüft sind (Entwurf §6.4), beginnt jedes Modul mit einer Sichtung: Blätter und Kopfzeilen ausgeben, Spalte festlegen, dann Test und Code.

**Tech Stack:** Python 3.11+ Standardbibliothek, `pipeline.core.xlsx`, `pipeline.core.denum`, `unittest`.

**Spec:** Entwurf §6.4 (Zeilen `breitband`, `vgrdl`), §6.9 (Kreisschlüssel AGS, Gebietsstand); R §3.2; Übersicht `00-uebersicht.md` §5.4, §5.5, §5.7.13–§5.7.14.

**Paket:** P4d · Branch `a1/P4d` · hängt ab von: P2a, P2b · sonnet / high

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/sources/{breitband,vgrdl}.py`, `tests/test_kreis_sources.py`, `tests/fixtures/P4d/`.
- Schlüssel im Interim: 5-stelliger AGS-Kreis als Text mit führender Null. Keine Abbildung auf NUTS hier (macht P6b).
- Textzellen mit deutschen Zahlen über `denum`; numerische XLSX-Zellen über `xlsx.num`. Je Modul ein Test mit einer Textzelle im deutschen Format.
- Prozent → Anteil 0..1. Fehlend → kein Eintrag bzw. `null`.
- `SourceInfo` deutsch, Lizenz „nicht geprüft“ (Entwurf §6.4).
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Breitbandatlas: Zeilen für Bund, Länder, Kreise und Gemeinden stehen zusammen – nur Kreise (AGS 5-stellig) übernehmen; kreisfreie Städte haben AGS-Kreis = Gemeinde-AGS[:5].
2. Die gesuchte Kennzahl ist „Privathaushalte, ≥ 1000 Mbit/s, alle Technologien“ (Gigabit); nicht „Festnetz“ allein, falls beide Spalten existieren – Spaltenkopf wörtlich ins Interim (`column`).
3. VGR R2B3: mehrere Tabellen (Einkommen insgesamt, je Einwohner, Primäreinkommen); genau „Verfügbares Einkommen der privaten Haushalte je Einwohner“, jüngstes Jahr.
4. Gebietsstand: Werden nicht 400 Kreise gefunden, die fehlenden/überzähligen AGS ausgeben (Entwurf §6.9 [A]: aktuell 400).
5. Fußnotenzeichen in Zellen (`123,4 1)`) abschneiden, bevor `denum` parst – nur dieses eine Muster (Zahl, Leerzeichen, Ziffer + „)“).

---

### Task 1: Sichtung

- [ ] **Step 1:** Beide Dateien laden (`fetch` per Einzeiler oder ab Task 2), mit `xlsx_sheets` und den ersten 15 Zeilen je relevantem Blatt ausgeben. Festhalten: Blatt, Kopfzeilen-Text, Spalte der Kennzahl, Spalte des AGS, Jahr.
- [ ] **Step 2:** Diese Festlegungen als Konstanten in die Module übernehmen (Task 2/3) und im Bericht nennen.

### Task 2: `breitband`

**Files:** Create `pipeline/sources/breitband.py`; Test `tests/test_kreis_sources.py`

- [ ] **Step 1: Failing test** (Fixture-XLSX mit Titelzeilen, Kopf, Zeilen für Bund `DG`, Land `08`, Kreis `08111`, Gemeinde `08111000`; Kennzahl als Zahl `97.3` und einmal als Text `"95,1"`):
  ```python
  d = Breitband().process()
  self.assertEqual(set(d["kreise"]), {"08111", "01001"})
  self.assertAlmostEqual(d["kreise"]["08111"]["gigabit"], 0.973)
  self.assertAlmostEqual(d["kreise"]["01001"]["gigabit"], 0.951)    # Textzelle mit Dezimalkomma
  self.assertEqual(d["stand"], "2026-06")
  ```
- [ ] **Step 2:** FAIL → implementieren (URL aus Entwurf §6.4) → PASS. Commit `feat(sources): breitband`.

### Task 3: `vgrdl`

**Files:** Create `pipeline/sources/vgrdl.py`; Test `tests/test_kreis_sources.py`

- [ ] **Step 1: Failing test** (Fixture-XLSX mit dem Blatt der Kennzahl, Jahresspalten 2022/2023, Kreiszeilen, einer Zeile mit Fußnote `"24.512 1)"`):
  ```python
  d = Vgrdl().process()
  self.assertEqual(d["jahr"], 2023)
  self.assertEqual(d["kreise"]["08111"]["income_per_capita"], 28910.0)
  self.assertEqual(d["kreise"]["01001"]["income_per_capita"], 24512.0)
  ```
- [ ] **Step 2:** FAIL → implementieren (URL aus Entwurf §6.4) → PASS. Commit `feat(sources): vgrdl`.

### Task 4: Echter Abruf

- [ ] **Step 1:** `uv run python -m pipeline fetch breitband vgrdl && uv run python -m pipeline process breitband vgrdl`.
- [ ] **Step 2:** Abnahmebefehl P4d aus 00 §6 → `400 400` (bei Abweichung: Liste der Differenz-AGS).
- [ ] **Step 3:** Spannweite und Median je Kennzahl ausgeben.
- [ ] **Step 4:** Commit, falls Korrekturen nötig waren.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| Spalten richtig gewählt | Sichtungsausgabe Task 1 und `column`/`table` im Interim |
| 400 Kreise je Quelle | Abnahmebefehl P4d |
| deutsches Zahlenformat korrekt | Tests Task 2/3 PASS |

## Selbstprüfung

- Formate 00 §5.7.13–§5.7.14; Konsument P6b (`kreiswerte.ags_by_county`).
