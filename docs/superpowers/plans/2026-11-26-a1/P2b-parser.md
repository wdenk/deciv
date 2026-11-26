# P2b Parser und NUTS-Hilfen – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Vier kleine Kernmodule, die alle Quellpakete brauchen: NUTS-Tabellen (`nuts.py`), deutsches Zahlenparsing (`denum.py`), XLSX-Leser (`xlsx.py`) und Eurostat-Leser (`eurostat.py`).

**Architecture:** Reine Funktionen ohne Netz, je Modul eine Testdatei. `xlsx.py` wird aus `sources/_resource_util.py` herausgelöst; `_resource_util.py` importiert von dort und reicht weiter. Signaturen exakt nach 00 §5.3–§5.6.

**Tech Stack:** Python 3.11+ Standardbibliothek (`re`, `zipfile`, `xml.etree`, `gzip`, `csv`), `unittest`.

**Spec:** Entwurf §3 (Dezimalkomma), §6.3 (NUTS, Kürzel), §6.11 (`core/nuts.py`, `core/denum.py`, `core/xlsx.py`), §6.14 (Tests Dezimalkomma, NUTS-Übersetzung); R §4 (Eurostat-Fehlwerte `:` und Flaggen); Übersicht `00-uebersicht.md` §5.3–§5.6.

**Paket:** P2b · Branch `a1/P2b` · hängt ab von: P1 · sonnet / medium

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur die Dateien aus 00 §3.3, Zeile P2b.
- Nur Python-Standardbibliothek; Tests ohne Netz (Fixtures als kleine Dateien unter `tests/fixtures/P2b/` oder im Test erzeugt).
- `NUTS2021_TO_2024` wird **nur auf Kennungen** angewandt, nie auf Werte (Entwurf §6.3).
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. `"1.234"` in einer deutschen Datei ist 1234, nicht 1,234 – `parse_de_number` behandelt Punkt immer als Tausendertrenner.
2. Ein unbekanntes Zeichen (z. B. `"n. v."`) muss `ValueError` werfen, nicht `None`; nur die Liste `SECRET` und Klammerwerte ergeben `None`.
3. Eurostat-TSV: Flaggen hängen mit Leerzeichen am Wert (`"123.4 p"`), ein reines `": c"` ist geheim → `None`; die letzte Kopfspalte heißt `geo\TIME_PERIOD`.
4. JSON-stat: `value` kann ein Dict mit dünn besetzten Indizes **oder** eine Liste sein.
5. `codes_to_2024(["DEG0N", "DEG0P"])` ergibt **einen** Code `DEG0R`.

---

### Task 1: `nuts.py`

**Files:** Create `pipeline/core/nuts.py`, `tests/test_nuts.py`

**Interfaces:** Produces 00 §5.3 vollständig.

- [ ] **Step 1: Failing tests:**
  ```python
  def test_abbr_table(self):
      self.assertEqual(list(nuts.NUTS1_ABBR.items()), [("DE1","BW"),("DE2","BY"),("DE3","BE"),("DE4","BB"),("DE5","HB"),
          ("DE6","HH"),("DE7","HE"),("DE8","MV"),("DE9","NI"),("DEA","NW"),("DEB","RP"),("DEC","SL"),("DED","SN"),
          ("DEE","ST"),("DEF","SH"),("DEG","TH")])
      self.assertTrue(all(len(a) <= 3 for a in nuts.NUTS1_ABBR.values()))   # render/map.js:597
  def test_ags_land(self):
      self.assertEqual(nuts.AGS_LAND_TO_NUTS1["08"], "DE1"); self.assertEqual(nuts.AGS_LAND_TO_NUTS1["16"], "DEG")
      self.assertEqual(len(nuts.AGS_LAND_TO_NUTS1), 16)
      self.assertEqual(set(nuts.AGS_LAND_TO_NUTS1.values()), set(nuts.NUTS1_ABBR))
  def test_thuringia(self):
      self.assertEqual(nuts.to_2024("DEG0F"), "DEG0T"); self.assertEqual(nuts.to_2024("DE111"), "DE111")
      self.assertEqual(nuts.codes_to_2024(["DEG0P", "DEG0N", "DEG01"]), ["DEG01", "DEG0R"])
      self.assertEqual(len(nuts.NUTS2021_TO_2024), 7)
  def test_level_parent_patterns(self):
      self.assertEqual([nuts.level(c) for c in ("DE", "DE1", "DE11", "DE111")], [0, 1, 2, 3])
      self.assertEqual(nuts.parent("DE111", 1), "DE1")
      self.assertTrue(nuts.NUTS3_RE.match("DEG0Q")); self.assertFalse(nuts.NUTS3_RE.match("01001"))
      for ok in ("DE001MC", "DE038M", "DE111"): self.assertTrue(nuts.CITY_ID_RE.match(ok))
      self.assertFalse(nuts.CITY_ID_RE.match("47900"))
  ```
- [ ] **Step 2:** `uv run python -m unittest tests.test_nuts -v` → FAIL.
- [ ] **Step 3:** Implementieren (Werte aus 00 §5.3 und Entwurf §6.3).
- [ ] **Step 4:** PASS. Commit `feat(core): NUTS-Tabellen und Übersetzung 2021→2024`.

### Task 2: `denum.py`

**Files:** Create `pipeline/core/denum.py`, `tests/test_denum.py`

**Interfaces:** Produces `SECRET`, `parse_de_number`, `parse_de_int` (00 §5.4).

- [ ] **Step 1: Failing tests:**
  ```python
  CASES = {"1.234,56": 1234.56, "1234,5": 1234.5, "-3,2": -3.2, "12": 12.0, " 7 ": 7.0, "1.234": 1234.0,
           "0,05": 0.05, "1.234.567,8": 1234567.8}
  def test_numbers(self):
      for text, want in CASES.items():
          with self.subTest(text=text): self.assertAlmostEqual(denum.parse_de_number(text), want)
  def test_secret_and_missing(self):
      for text in (None, "", "–", "-", "—", "KLAMMERN", ".", "x", "X", "/", "...", "…", "(12)", "(1,5)"):
          with self.subTest(text=text): self.assertIsNone(denum.parse_de_number(text))
  def test_unknown_raises(self):
      for text in ("n. v.", "12a", "1,2,3"):
          with self.subTest(text=text), self.assertRaises(ValueError): denum.parse_de_number(text)
  def test_int(self):
      self.assertEqual(denum.parse_de_int("1.234"), 1234); self.assertIsNone(denum.parse_de_int("–"))
      with self.assertRaises(ValueError): denum.parse_de_int("1,5")
  ```
- [ ] **Step 2:** FAIL → implementieren → PASS.
- [ ] **Step 3:** Commit `feat(core): deutsches Zahlenparsing`.

### Task 3: `xlsx.py`

**Files:**
- Create: `pipeline/core/xlsx.py` (Inhalt von `_resource_util.py:56–113`: `_M`, `_R`, `_PKG_REL`, `_col`, `_sheet_path`, `xlsx_rows`, `xlsx_records`, `num`; neu `xlsx_sheets`)
- Modify: `pipeline/sources/_resource_util.py` (die verschobenen Namen per `from ..core.xlsx import …` weiterreichen; `download_checked` bleibt)
- Create: `tests/test_xlsx.py`

- [ ] **Step 1: Failing test:** Im Test eine minimale XLSX-Datei mit `zipfile` schreiben (`[Content_Types].xml`, `xl/workbook.xml` mit zwei Blättern „DE“ und „AT“, `xl/_rels/workbook.xml.rels`, `xl/sharedStrings.xml`, zwei Sheets). Prüfen: `xlsx_sheets(p) == ["DE", "AT"]`; `list(xlsx_records(p, "NUTS3", sheet="DE")) == [{"NUTS3": "DE111", "POPULATION": "635911"}]`; Zahl in einer `<v>`-Zelle bleibt Text `"635911"`, `num("635911") == 635911.0`.
- [ ] **Step 2:** FAIL → verschieben und `xlsx_sheets` ergänzen → PASS; `uv run python -c "import pipeline.sources._resource_util as u; print(callable(u.xlsx_rows))"` → `True`.
- [ ] **Step 3:** Commit `refactor(core): XLSX-Leser nach core/xlsx.py`.

### Task 4: `eurostat.py`

**Files:** Create `pipeline/core/eurostat.py`, `tests/test_eurostat.py`

**Interfaces:** Produces `API`, `BULK`, `api_url`, `bulk_url`, `jsonstat_values`, `read_bulk_tsv` (00 §5.6).

- [ ] **Step 1: Failing tests:**
  ```python
  def test_urls(self):
      self.assertEqual(eurostat.api_url("nama_10r_3gdp", {"geo": ["DE111", "DE112"], "unit": "MIO_EUR"}),
          eurostat.API + "nama_10r_3gdp?format=JSON&lang=de&geo=DE111&geo=DE112&unit=MIO_EUR")
      self.assertEqual(eurostat.bulk_url("mar_go_aa"), eurostat.BULK + "mar_go_aa?format=TSV&compressed=true")
  def test_jsonstat_sparse_and_list(self):
      doc = {"id": ["unit", "geo", "time"], "size": [1, 2, 2],
             "dimension": {"unit": {"category": {"index": {"MIO_EUR": 0}}},
                           "geo": {"category": {"index": {"DE111": 0, "DEG0Q": 1}}},
                           "time": {"category": {"index": {"2022": 0, "2023": 1}}}},
             "value": {"1": 51234.5, "3": 4321.0}}
      v = eurostat.jsonstat_values(doc)
      self.assertEqual(v[("MIO_EUR", "DE111", "2023")], 51234.5); self.assertIsNone(v[("MIO_EUR", "DE111", "2022")])
      doc["value"] = [None, 51234.5, None, 4321.0]
      self.assertEqual(eurostat.jsonstat_values(doc)[("MIO_EUR", "DEG0Q", "2023")], 4321.0)
  def test_bulk_tsv(self):   # gz-Datei im Test schreiben
      text = "freq,unit,geo\\TIME_PERIOD\t2022 \t2023 \nA,THS_T,DE_1DEHAM\t61234.5 p\t: c\nA,THS_T,DE_1DEBRV\t:\t45000.0\n"
      rows = list(eurostat.read_bulk_tsv(path))
      self.assertEqual(rows[0], ({"freq": "A", "unit": "THS_T", "geo": "DE_1DEHAM"}, {"2022": 61234.5, "2023": None}))
      self.assertEqual(rows[1][1], {"2022": None, "2023": 45000.0})
  ```
- [ ] **Step 2:** FAIL → implementieren (gz an den ersten zwei Bytes `\x1f\x8b` erkennen) → PASS.
- [ ] **Step 3:** Commit `feat(core): Eurostat-JSON-stat- und Bulk-TSV-Leser`.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| Kürzeltabelle und Übersetzung korrekt | `tests.test_nuts` PASS |
| Dezimalkomma, Geheimhaltung → null | Abnahmebefehl P2b (00 §6) und `tests.test_denum` PASS |
| US-Quellen bleiben importierbar | Ausgabe `True` aus Task 3 Step 2 |
| Eurostat-Leser | `tests.test_eurostat` PASS |

## Selbstprüfung

- Entwurf §6.14 „Dezimalkomma-Parser (`1.234,56`, `–`, `KLAMMERN` → null)“ und „NUTS-Übersetzung“ → Task 2, Task 1.
- Signaturen gleich 00 §5.3–§5.6; Konsumenten: P3a, P4a–P4f, P8a, P2c.
