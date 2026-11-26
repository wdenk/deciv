# P8a Kraftwerksquellen (MaStR oder OPSD/WRI) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Kraftwerke in Deutschland mit Koordinaten, Leistung je Energieträger und Datenstand liegen im gemeinsamen Interim-Format 00 §5.7.12 vor – aus dem MaStR (Variante A) oder aus OPSD + WRI (Variante B).

**Variante:** Der Orchestrator nennt „A“ (M2 gelungen) oder „B“ (M2 gescheitert). Nur die genannte Variante ausführen. P8b liest beide Formen ohne Änderung.

**Architecture:** A: `pipeline/sources/mastr.py` streamt die Teildateien des Gesamtexports (`zipfile` + `iterparse`), behält Einheiten in Betrieb, gruppiert je `LokationMaStRNummer` zu einer Anlage. B: `pipeline/sources/opsd.py` (konventionell, Stand 2020-10-01) und `pipeline/sources/wri_gppd.py` (nur Wind, Solar, Speicher-Batterie, Geothermie).

**Tech Stack:** Python 3.11+ Standardbibliothek (`zipfile`, `xml.etree.ElementTree`, `csv`), `unittest`.

**Spec:** Entwurf §6.4 (Zeilen `mastr`, `opsd`, `wri_gppd`), §6.8, §12 Antwort 2; R §5; M2-Notiz `docs/research/machbarkeit-mastr.md` (Pflichtlektüre); Übersicht `00-uebersicht.md` §4, §5.7.12.

**Paket:** P8a · Branch `a1/P8a` · hängt ab von: P2a, P2b, M2 · sonnet / high (A) bzw. medium (B)

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/sources/mastr.py` (A) bzw. `pipeline/sources/{opsd,wri_gppd}.py` (B), `tests/test_power_sources.py`, `tests/fixtures/P8a/`.
- Kategorien genau: `nuclear, coal, gas, oil, hydro, pumped_storage, wind, solar, battery, geothermal, bio, other` (00 §5.7.12); Braun- und Steinkohle → `coal`.
- Nur Anlagen in Betrieb; Leistung nach `mw_basis` (A: `netto` = Nettonennleistung, sonst Bruttoleistung → dann `brutto`; B: `netto` für OPSD, WRI `capacity_mw` → im Bericht als „laut WRI“ benennen).
- `stand` = Datum des Datenstands (A: aus dem Dateinamen des Exports; B: OPSD `2020-10-01`, WRI laut Datei/Metadaten).
- `SourceInfo` deutsch; Beschreibung nennt den Datenstand; Variante B zusätzlich: „Windkraft fehlt praktisch (WRI führt für Deutschland nur 25 Windanlagen); spätere Zubauten fehlen“.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. A: Pumpspeicher stehen bei den Speichereinheiten, nicht bei Wasser; Batterien ebenso (M2 Review Focus 4).
2. A: Offshore-Wind (`Lage` See) → `offshore: true`; Koordinaten liegen im Meer – richtig so (P8b ordnet zu).
3. A: Kleinanlagen ohne Koordinate (Datenschutz) fallen weg; Lokationen < 1 MW Summe fallen weg (Interimgröße).
4. B: OPSD-Technologie „Pumped storage“ → `pumped_storage`, nicht `hydro`; keine Doppelzählung zwischen OPSD und WRI (WRI nur `wind`, `solar`, `battery`, `geothermal`).
5. `fuels` je Anlage nach `mw` absteigend sortiert (P8b nimmt den größten passenden Brennstoff).

---

### Task 1A: `mastr` (nur Variante A)

**Files:** Create `pipeline/sources/mastr.py`, `tests/test_power_sources.py`

**Interfaces:** Produces Interim `mastr` (00 §5.7.12); `ENERGIETRAEGER: dict[str, str]` (MaStR-Wert → Kategorie) im Modul.

- [ ] **Step 1: Failing tests** (Fixture-ZIP mit kleinen XML-Dateien im Format der M2-Notiz, Kodierung wie dort festgestellt: zwei Windeinheiten an einer Lokation, eine Offshore-Einheit, ein Braunkohleblock, eine stillgelegte Einheit, ein Pumpspeicher, eine Einheit ohne Koordinate):
  ```python
  d = Mastr().process()
  ids = {p["id"] for p in d["plants"]}
  self.assertEqual(len(d["plants"]), 4)                       # zwei Wind-Einheiten = eine Lokation; stillgelegt/ohne Koordinate fehlen
  wind = next(p for p in d["plants"] if "wind" in p["fuels"] and not p["offshore"])
  self.assertEqual(wind["fuels"]["wind"]["units"], 2)
  self.assertTrue(any(p["offshore"] for p in d["plants"]))
  self.assertIn("pumped_storage", next(p for p in d["plants"] if "pumped_storage" in p["fuels"])["fuels"])
  self.assertRegex(d["stand"], r"^\d{4}-\d{2}-\d{2}$"); self.assertIn(d["mw_basis"], ("netto", "brutto"))
  ```
- [ ] **Step 2:** FAIL → implementieren (URL-Regel aus der M2-Notiz; `fetch` lädt den Export einmal; `process` streamt die nötigen Teildateien) → PASS.
- [ ] **Step 3:** Commit `feat(sources): mastr`.

### Task 1B: `opsd` und `wri_gppd` (nur Variante B)

**Files:** Create `pipeline/sources/opsd.py`, `pipeline/sources/wri_gppd.py`, `tests/test_power_sources.py`

- [ ] **Step 1: Failing tests:**
  ```python
  def test_opsd(self):   # Fixture: conventional_power_plants_DE.csv mit Braunkohle, Erdgas, Pumpspeicher, einer Zeile ohne lat/lon
      d = Opsd().process()
      self.assertEqual(d["stand"], "2020-10-01")
      cats = sorted(c for p in d["plants"] for c in p["fuels"]); self.assertEqual(cats, ["coal", "gas", "pumped_storage"])
  def test_wri_only_renewables_de(self):   # Fixture: CSV mit DEU Wind, DEU Coal, FRA Solar
      d = WriGppd().process()
      self.assertEqual([list(p["fuels"]) for p in d["plants"]], [["wind"]])
  ```
- [ ] **Step 2:** FAIL → implementieren (URLs aus R §5) → PASS.
- [ ] **Step 3:** Commit `feat(sources): opsd und wri_gppd als Kraftwerks-Rückfall`.

### Task 2: Echter Abruf

- [ ] **Step 1:** A: `uv run python -m pipeline fetch mastr && uv run python -m pipeline process mastr` (Laufzeit messen); B: dasselbe mit `opsd wri_gppd`.
- [ ] **Step 2:** Abnahmebefehl P8a aus 00 §6 → Datum, `True` (B: für `opsd` und `wri_gppd`).
- [ ] **Step 3:** Summe MW je Kategorie ausgeben; Zahl der Anlagen mit `nuclear` (erwartet 0 in Betrieb seit April 2023, Entwurf §6.8 [A] – Ergebnis nennen).
- [ ] **Step 4:** Commit, falls Korrekturen nötig waren.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| Interim mit Datenstand | Abnahmebefehl P8a |
| MW je Kategorie plausibel | Ausgabe Task 2 Step 3 |
| Kernkraft in Betrieb | Zahl aus Task 2 Step 3 |
| Laufzeit (A) | gemessene Dauer |

## Selbstprüfung

- Format 00 §5.7.12 in beiden Varianten gleich; Konsument P8b (liest `mastr`, sonst `opsd` + `wri_gppd`).
