# P5a Erträge ohne Schätzung (`yields.py`) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `pipeline/build/yields.py` bildet die fünf Erträge aus `nuts_stats` (und optional BA) nach Entwurf §6.5 ab: NACE-Partition, exakte Identitäten statt Schätzung, Euro, Jahre, `sv_employed`.

**Architecture:** Reine Hilfsfunktionen ohne `build()` (00 §5.9). Der bisherige ACS/BEA-Code wandert unverändert nach `pipeline/build/yields_us.py`, damit `cities.py`/`states.py` bis P5b/P5c importierbar bleiben (nur deren Import-Zeile ändert sich hier). P5c löscht `yields_us.py`.

**Tech Stack:** Python 3.11+ Standardbibliothek, `unittest`.

**Spec:** Entwurf §6.5 (gesamt), §6.13 (cities/nation), §6.14 („Ertragsabbildung an einer Fixture“), §12 Antwort 1; P §2.3–2.4; Übersicht `00-uebersicht.md` §5.7.6, §5.7.17, §5.9, §5.10.2.

**Paket:** P5a · Branch `a1/P5a` · hängt ab von: P2b, P2c · opus / medium

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/build/yields.py`, `pipeline/build/yields_us.py` (neu), Import-Zeile in `pipeline/build/cities.py` und `pipeline/build/states.py`, `tests/test_gdp_fill.py` → `tests/test_yields.py`.
- **Keine Schätzung:** kein proportionales Aufteilen (`APPORTION_ORDER` entfällt); ergänzt wird nur über exakte Identitäten mit genau einem unbekannten Glied (Entwurf §6.5).
- Ein Ertrag ist `null`, sobald eine Komponente fehlt (`yields.py:147–148`); bei Städten, sobald ein Mitgliedskreis fehlt.
- Science/Culture: mit BA-Daten J + M bzw. R auf allen Ebenen; ohne BA nur Länder/Bund aus Eurostat (J + M_N, R-U), Kreise/Städte `null` (Entwurf §6.5, §12 Antwort 1).
- Texte deutsch; die Beschreibungen sagen Arbeitsort statt Wohnort und – bei BA – „nur sozialversicherungspflichtig Beschäftigte“.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Zwei unbekannte Glieder (z. B. A und F geheim) → beide bleiben `null`, Food und Production `null`; nichts wird verteilt.
2. `industry_other = B-E − C` wird negativ, wenn Daten inkonsistent sind → `null`, nicht negativ.
3. Stadtsumme mit einem Kreis ohne Wert → Ertrag `null`, auch wenn alle anderen Kreise Werte haben.
4. NUTS-1-Zeile mit vollständigen J, M_N, R-U → Science/Culture gesetzt, auch wenn `sv` fehlt; NUTS-3-Zeile ohne `sv` → `null`.
5. `derived` listet nur Gruppen, die über die Identität ergänzt wurden; ohne Ergänzung `null` (nicht leere Liste), damit das Web nichts anzeigt.

---

### Task 1: Altcode verschieben

**Files:** Create `pipeline/build/yields_us.py` (Inhalt des bisherigen `yields.py`, Docstring-Zusatz „US-Erbe, wird in P5c gelöscht“); Modify `pipeline/build/cities.py:23`, `pipeline/build/states.py:24` (`from .yields_us import …`)

- [ ] **Step 1:** Verschieben; `yields.py` vorübergehend leer bis auf den Docstring.
- [ ] **Step 2:** `git mv tests/test_gdp_fill.py tests/test_yields.py`; in der Datei vorerst `from pipeline.build.yields_us import fill_suppressed, gdp_profile`.
- [ ] **Step 3:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.
- [ ] **Step 4:** Commit `refactor(yields): US-Erbe nach yields_us.py`.

### Task 2: NACE-Ergänzung und Partition

**Files:** Modify `pipeline/build/yields.py`, `tests/test_yields.py` (die BEA-Tests `FillSuppressedTest` entfernen)

**Interfaces:** Produces `NACE_PARTS`, `JOB_KEYS`, `INDUSTRIES`, `fill_jobs`, `job_partition` (00 §5.9).

- [ ] **Step 1: Failing tests:**
  ```python
  FULL = {"TOTAL": 1000, "A": 10, "B-E": 300, "C": 250, "F": 60, "G-J": 250, "J": None, "K-N": 180, "M_N": None, "O-U": 200, "R-U": None}
  def test_one_unknown_is_derived(self):
      jobs, derived = yields.fill_jobs({**FULL, "B-E": None})
      self.assertEqual(jobs["B-E"], 300); self.assertEqual(derived, ["B-E"])
  def test_total_derived(self):
      jobs, derived = yields.fill_jobs({**FULL, "TOTAL": None}); self.assertEqual((jobs["TOTAL"], derived), (1000, ["TOTAL"]))
  def test_two_unknowns_stay_null(self):
      jobs, derived = yields.fill_jobs({**FULL, "A": None, "F": None})
      self.assertIsNone(jobs["A"]); self.assertIsNone(jobs["F"]); self.assertEqual(derived, [])
  def test_partition_sums_to_total(self):
      p = yields.job_partition(yields.fill_jobs(FULL)[0])
      self.assertEqual(list(p), ["agriculture", "manufacturing", "industry_other", "construction",
                                 "trade_transport_ict", "finance_business", "public_other"])
      self.assertEqual(sum(p.values()), 1000); self.assertEqual(p["industry_other"], 50)
  def test_negative_remainder_is_null(self):
      self.assertIsNone(yields.job_partition({**FULL, "C": 400})["industry_other"])
  ```
- [ ] **Step 2:** `uv run python -m unittest tests.test_yields -v` → FAIL.
- [ ] **Step 3:** Implementieren (Identität TOTAL = Σ `NACE_PARTS`, wiederholt bis keine Änderung; `INDUSTRIES` deutsch: agriculture „Land- und Forstwirtschaft, Fischerei“, manufacturing „Verarbeitendes Gewerbe“, industry_other „Bergbau, Energie- und Wasserversorgung, Entsorgung“, construction „Baugewerbe“, trade_transport_ict „Handel, Verkehr, Gastgewerbe, Information und Kommunikation“, finance_business „Finanzen, Versicherungen, Grundstücke, Unternehmensdienstleister“, public_other „Öffentliche und sonstige Dienstleister, Erziehung, Gesundheit“).
- [ ] **Step 4:** PASS. Commit `feat(yields): NACE-Identitäten und Partition`.

### Task 3: `economy`, Summen, Ertragsdefinitionen

**Files:** Modify `pipeline/build/yields.py`, `tests/test_yields.py`

**Interfaces:** Produces `sum_regions`, `sum_sv`, `economy`, `yield_defs` (00 §5.9); Ausgabe von `economy` = Wirtschaftsprofil 00 §5.10.2.

- [ ] **Step 1: Failing tests** („Ertragsabbildung an einer Fixture“, Entwurf §6.14):
  ```python
  YEARS = {"population": 2025, "employment": 2023, "gdp": 2023}
  K1 = {"level": 3, "population": 600000, "employed": 500000, "gdp": 5.0e10, "jobs": {**FULL}}
  K2 = {"level": 3, "population": 400000, "employed": None, "gdp": 2.0e10, "jobs": {**FULL, "A": None, "F": None}}
  L1 = {"level": 1, "population": 1e7, "employed": 6e6, "gdp": 6e11,
        "jobs": {**FULL, "J": 50, "M_N": 120, "R-U": 40}}
  def test_county_without_sv(self):
      e = yields.economy(K1, None, YEARS, None)
      self.assertEqual(e["yields"], {"food": 10, "production": 360, "gold": 5.0e10, "science": None, "culture": None})
      self.assertEqual((e["gdp_year"], e["employment_year"], e["sv_employed"]), (2023, 2023, None))
      for k in ("median_income", "median_rent", "home_value", "unemployment", "rent_burden", "growth", "growth_years",
                "gdp_by_industry", "gdp_undisclosed", "gdp_estimated"):
          self.assertIsNone(e[k])
  def test_county_with_sv(self):
      e = yields.economy(K1, {"total": 420000, "J": 30000, "M": 40000, "R": 5000}, YEARS, 2025)
      self.assertEqual((e["yields"]["science"], e["yields"]["culture"]), (70000, 5000))
      self.assertEqual((e["sv_employed"], e["sv_year"]), (420000, 2025)); self.assertEqual(e["sv_jobs"], {"J": 30000, "M": 40000, "R": 5000})
  def test_state_fallback_eurostat(self):
      e = yields.economy(L1, None, YEARS, None)
      self.assertEqual((e["yields"]["science"], e["yields"]["culture"]), (170, 40))
  def test_city_sum_null_if_member_null(self):
      s = yields.sum_regions(["K1", "K2"], {"K1": K1, "K2": K2})
      self.assertEqual(s["population"], 1000000); self.assertEqual(s["gdp"], 7.0e10)
      e = yields.economy(s, None, YEARS, None)
      self.assertIsNone(e["yields"]["food"]); self.assertEqual(e["yields"]["gold"], 7.0e10)
  def test_sum_sv(self):
      self.assertEqual(yields.sum_sv(["a", "b"], {"a": {"total": 1, "J": 1, "M": 1, "R": None}, "b": {"total": 2, "J": 2, "M": 2, "R": 3}}),
                       {"total": 3, "J": 3, "M": 3, "R": None})
      self.assertIsNone(yields.sum_sv(["a", "x"], {"a": {"total": 1, "J": 1, "M": 1, "R": 1}}))
  def test_yield_defs(self):
      for sv in (True, False):
          d = yields.yield_defs(sv)
          self.assertEqual([y["key"] for y in d], ["food", "production", "gold", "science", "culture"])
          self.assertEqual({y["unit"] for y in d}, {"workers", "eur"})
          self.assertEqual(d[1]["industries"], ["industry_other", "manufacturing", "construction"])
          self.assertEqual((d[3]["industries"], d[4]["industries"]), ([], []))
      self.assertIn("sozialversicherungspflichtig", yields.yield_defs(True)[3]["description"])
      self.assertIn("Arbeitsort", yields.yield_defs(False)[0]["description"])
  ```
- [ ] **Step 2:** FAIL → implementieren. `economy`: `employed` = `jobs["TOTAL"]` nach Ergänzung, sonst `rec["employed"]`; `derived` = ergänzte Gruppen oder `None`. Labels: Nahrung, Produktion, Gold, Wissenschaft, Kultur; Icons/Emojis/Farben wie bisher (`yields.py:67–122`).
- [ ] **Step 3:** PASS; `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.
- [ ] **Step 4:** Commit `feat(yields): Erträge aus Eurostat und BA, Euro, ohne Schätzung`.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| keine Schätzung, nur Identitäten | `test_two_unknowns_stay_null` PASS; `grep -n "APPORTION\|apportion" pipeline/build/yields.py` leer |
| Ertragsabbildung an Fixture | Abnahmebefehl P5a (00 §6) |
| Rückfall ohne BA | `test_county_without_sv`, `test_state_fallback_eurostat` PASS |
| US-Code nur noch in `yields_us.py` | `grep -n "C24030\|CAGDP" pipeline/build/yields.py` leer |

## Selbstprüfung

- Entwurf §6.5: Food A, Production B-E + F, Gold BIP Mio. € × 10⁶, Science J + M (BA), Culture R (BA), Rückfall, `sv_employed`, Partition mit `agriculture`/`manufacturing`, Arbeitsort-Hinweis, `employment_year`, `unit: "eur"`, `gdp_by_industry`/`growth`/Medianfelder `null` → Tasks 2–3.
- Namen gleich 00 §5.9 (`fill_jobs`, `job_partition`, `sum_regions`, `sum_sv`, `economy`, `yield_defs`, `INDUSTRIES`, `JOB_KEYS`).
