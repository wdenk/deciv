# P4c Quelle `zensus_grid` (Zensus 2022, 1-km-Raster) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die Zensus-2022-Gitterdaten (1 km) für sieben Themen liegen als kompaktes Interim mit Zellmittelpunkten in EPSG:3035 vor (00 §5.7.11).

**Architecture:** `pipeline/sources/zensus_grid.py` lädt die ZIP-Dateien, liest aus jeder nur die 1-km-CSV (Semikolon, Dezimalkomma) per `zipfile`-Stream und schreibt je Thema parallele Listen `x`, `y`, Werte. Geheim gehaltene Werte (`KLAMMERN`, `–`) fallen weg. Die Kreisaggregation macht P6b.

**Tech Stack:** Python 3.11+ Standardbibliothek (`zipfile`, `csv`, `io`), `pipeline.core.denum`, `unittest`.

**Spec:** Entwurf §6.4 (Zeile `zensus_grid`), §6.9 (Zensus-Linsen, Geheimhaltung); R §3.2, §9 Punkt 8; Übersicht `00-uebersicht.md` §1 Punkt 10, §5.4, §5.7.11.

**Paket:** P4c · Branch `a1/P4c` · hängt ab von: P2a, P2b · sonnet / medium

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/sources/zensus_grid.py`, `tests/test_zensus_grid.py`, `tests/fixtures/P4c/`.
- Alle Zahlen über `denum.parse_de_number`/`parse_de_int` (Dezimalkomma); kein `float()` auf CSV-Text.
- Prozentangaben als Anteil 0..1. Fehlend/geheim → nicht in der Liste (keine 0).
- `SourceInfo` deutsch; Lizenz „freie Nutzung mit Namensnennung laut Zensus-Seite“ (Quelle verlinken), Stichtag 15.05.2022.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Die ZIPs enthalten 10-km-, 1-km- und 100-m-Dateien: nur die 1-km-Datei lesen (Name enthält `1km`); 100-m-Dateien nicht entpacken.
2. Kodierung: CSV kann UTF-8 mit BOM oder Latin-1 sein – Kopfzeile prüfen, BOM entfernen.
3. Religion: Die Datei kann Anzahlen oder Anteile führen; Anteile werden immer auf 0..1 gebracht (bei Anzahlen: geteilt durch die Zeilensumme der Kategorien).
4. `x_mp_1km`/`y_mp_1km` sind Meter-Ganzzahlen; Zellen ohne Koordinate überspringen und zählen.
5. Interimgröße: Ziel ≤ 40 MB (Ganzzahlen für Koordinaten, Werte auf 4 Stellen gerundet).

---

### Task 1: Leser und Themen

**Files:** Create `pipeline/sources/zensus_grid.py`, `tests/test_zensus_grid.py`

**Interfaces:**
- Consumes: `denum.parse_de_number`, `denum.parse_de_int`.
- Produces: Interim 00 §5.7.11; `THEMES: dict[str, dict]` (Thema → ZIP-Name, Spalten, Umrechnung).

Themen und Dateien (R §3.2; Spaltennamen aus der XLSX-Beschreibung im ZIP bestätigen):

| Thema | ZIP | Werte |
|---|---|---|
| `population` | `Zensus2022_Bevoelkerungszahl.zip` | Einwohner (int) |
| `avg_age` | `Durchschnittsalter_in_Gitterzellen.zip` | Jahre |
| `foreign_share` | `Auslaenderanteil_in_Gitterzellen.zip` | % → 0..1 |
| `vacancy` | `Leerstandsquote_in_Gitterzellen.zip` | % → 0..1 |
| `owner_share` | `Eigentuemerquote_in_Gitterzellen.zip` | % → 0..1 |
| `rent` | `Durchschnittliche_Nettokaltmiete_und_Anzahl_der_Wohnungen.zip` | `v` = `durchschnMieteQM` (€/m²), `w` = `AnzahlWohnungen` |
| `religion` | `Religion.zip` | `catholic`, `protestant`, `other` als Anteile |

- [ ] **Step 1: Failing tests** (Fixture-ZIP je Thema mit einer 1-km-CSV von drei Zeilen und einer 10-km-CSV; Zeilen mit `"42,5"`, `"KLAMMERN"`, `"–"`):
  ```python
  def test_decimal_comma_and_secret(self):
      t = ZensusGrid().process()["themes"]
      self.assertEqual(t["avg_age"]["v"], [42.5])                       # "42,5"; KLAMMERN und – fehlen
      self.assertEqual(t["avg_age"]["x"], [4321500]); self.assertEqual(t["avg_age"]["y"], [3210500])
  def test_percent_to_share(self):
      self.assertEqual(ZensusGrid().process()["themes"]["foreign_share"]["v"], [0.123])   # "12,3"
  def test_rent_weights(self):
      r = ZensusGrid().process()["themes"]["rent"]; self.assertEqual((r["v"], r["w"]), ([7.85], [1234]))  # "7,85", "1.234"
  def test_religion_shares(self):
      rel = ZensusGrid().process()["themes"]["religion"]
      self.assertAlmostEqual(rel["catholic"][0] + rel["protestant"][0] + rel["other"][0], 1.0, places=3)
  def test_only_1km_file_read(self):
      ...  # eine absichtlich kaputte 10-km-CSV im Fixture-ZIP stört nicht
  ```
- [ ] **Step 2:** `uv run python -m unittest tests.test_zensus_grid -v` → FAIL.
- [ ] **Step 3:** Implementieren (URLs `https://www.destatis.de/static/DE/zensus/gitterdaten/<ZIP>`). `vintage` „Zensus 2022 (Stichtag 15.05.2022), Gitter 1 km“.
- [ ] **Step 4:** PASS. Commit `feat(sources): zensus_grid`.

### Task 2: Echter Abruf

- [ ] **Step 1:** `uv run python -m pipeline fetch zensus_grid && uv run python -m pipeline process zensus_grid`.
- [ ] **Step 2:** Abnahmebefehl P4c aus 00 §6 → sieben Themen, `True` (Summe Einwohner > 80 Mio.).
- [ ] **Step 3:** Je Thema: Zahl der Zellen, Zahl der verworfenen (geheim/ohne Koordinate), Spannweite der Werte; Interimgröße (`ls -l data/interim/zensus_grid.json`).
- [ ] **Step 4:** Commit, falls Korrekturen nötig waren.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| Dezimalkomma und Geheimhaltung korrekt | `test_decimal_comma_and_secret` PASS |
| sieben Themen, Bevölkerungssumme plausibel | Abnahmebefehl P4c |
| Umfang der Geheimhaltung | Zählung Task 2 Step 3 |

## Selbstprüfung

- Format 00 §5.7.11; Konsument P6b (`kreiswerte.zensus_by_county`).
