# P4f Quelle `ba_beschaeftigte` – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Nur ausführen, wenn M3 „gelungen“ ergab** (`docs/research/machbarkeit-ba-beschaeftigte.md`, Abschnitt „Ergebnis“). Sonst entfällt das Paket (00 §4).

**Goal:** Sozialversicherungspflichtig Beschäftigte am Arbeitsort nach WZ-2008-Abschnitt (insgesamt, J, M, R) je Kreis, Land und Bund liegen als Interim vor (00 §5.7.17).

**Architecture:** Ein Quellmodul liest die in M3 gefundene Datei (Weg, Blatt, Spalten, Geheimhaltungszeichen aus der M3-Notiz) und schreibt Kreise mit AGS-Schlüssel, Länder mit NUTS-1-Schlüssel (`nuts.AGS_LAND_TO_NUTS1`) und den Bund.

**Tech Stack:** Python 3.11+ Standardbibliothek, `pipeline.core.xlsx`, `pipeline.core.denum`, `pipeline.core.nuts`, `unittest`.

**Spec:** Entwurf §6.5 (Science/Culture, Teilweise Abdeckung), §7 (M3), §12 Antwort 1; M3-Notiz (Pflichtlektüre); Übersicht `00-uebersicht.md` §5.3, §5.4, §5.7.17.

**Paket:** P4f · Branch `a1/P4f` · hängt ab von: P2a, P2b, M3 · sonnet / medium

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/sources/ba_beschaeftigte.py`, `tests/test_ba_beschaeftigte.py`, `tests/fixtures/P4f/`.
- Zahlen über `denum` (Tausenderpunkt); Geheimhaltungszeichen der BA (laut M3, z. B. `*`, `X`) → `null`; `-` = echte 0 nur, wenn die M3-Notiz das so belegt.
- `SourceInfo` deutsch; Beschreibung nennt ausdrücklich „nur sozialversicherungspflichtig Beschäftigte (ohne Selbständige, Beamte und geringfügig Beschäftigte), am Arbeitsort, Stichtag <Datum>“ (Entwurf §12 Antwort 1); Lizenz aus der M3-Notiz.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. `-` (null) vs. `*` (geheim): beide nicht verwechseln (M3 Review Focus 2).
2. Länderwerte aus der Datei nehmen, nicht aus Kreissummen berechnen (Entwurf §6.5: Länder nehmen die BA-Zeilen ihrer Ebene).
3. AGS mit führender Null als Text.
4. Abschnitt M allein; enthält die Datei nur M+N gemeinsam, anhalten und melden (dann ist M3 nachträglich gescheitert).
5. Stichtag aus der Datei, nicht aus dem Abrufdatum.

---

### Task 1: Quelle

**Files:** Create `pipeline/sources/ba_beschaeftigte.py`, `tests/test_ba_beschaeftigte.py`

- [ ] **Step 1: Failing test** (Fixture im Format der M3-Datei, verkleinert: Bund, zwei Länder, drei Kreise; Werte `"1.234"`, `"*"`, `"-"`):
  ```python
  d = BaBeschaeftigte().process()
  self.assertEqual(d["kreise"]["08111"], {"total": 412345, "J": 34567, "M": 41234, "R": 4321})
  self.assertIsNone(d["kreise"]["01001"]["R"])          # "*"
  self.assertEqual(d["laender"]["DE1"]["total"], 4812345)
  self.assertGreater(d["bund"]["total"], 0)
  self.assertRegex(d["stichtag"], r"^\d{4}-\d{2}-\d{2}$")
  ```
- [ ] **Step 2:** `uv run python -m unittest tests.test_ba_beschaeftigte -v` → FAIL.
- [ ] **Step 3:** Implementieren nach M3-Notiz. `vintage` „BA-Beschäftigtenstatistik, SV-Beschäftigte am Arbeitsort, Stichtag <TT.MM.JJJJ>“.
- [ ] **Step 4:** PASS. Commit `feat(sources): ba_beschaeftigte`.

### Task 2: Echter Abruf

- [ ] **Step 1:** `uv run python -m pipeline fetch ba_beschaeftigte && uv run python -m pipeline process ba_beschaeftigte`.
- [ ] **Step 2:** Abnahmebefehl P4f aus 00 §6 → `400 16 True`.
- [ ] **Step 3:** Zahl der Kreise mit `null` für J, M, R (getrennt); muss zur M3-Zählung passen.
- [ ] **Step 4:** Commit, falls Korrekturen nötig waren.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| 400 Kreise, 16 Länder, Bund | Abnahmebefehl P4f |
| Geheimhaltung wie in M3 | Zählung Task 2 Step 3 neben der M3-Zahl |
| Kennzeichnung „nur SV-Beschäftigte“ | `SourceInfo.description` (Zitat im Bericht) |

## Selbstprüfung

- Format 00 §5.7.17; Konsumenten P5b (Städte, Bund) und P5c (Länder) über `yields.sum_sv`/`economy`.
