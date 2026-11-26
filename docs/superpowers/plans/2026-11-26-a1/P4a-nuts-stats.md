# P4a Quelle `nuts_stats` (Eurostat) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eine Quelle bündelt die Eurostat-Regionaltabellen (Bevölkerung, Fläche, Erwerbstätige nach NACE, BIP, Übernachtungen, NUTS-2-Indikatoren) für Deutschland auf NUTS 0–3 im Interim-Format 00 §5.7.6.

**Architecture:** `pipeline/sources/nuts_stats.py` fragt je Tabelle die Eurostat-API mit `geo`-Filter (alle deutschen Codes der jeweiligen Ebene) ab; bei HTTP 413 die Bulk-TSV (`core.eurostat.bulk_url`). Rohantworten werden gecacht, `process()` setzt die Regionen-Datensätze zusammen und wählt je Tabelle das jüngste Jahr mit Werten für ≥ 90 % der Regionen der Zielebene.

**Tech Stack:** Python 3.11+ Standardbibliothek, `pipeline.core.eurostat`, `pipeline.core.nuts`, `unittest`.

**Spec:** Entwurf §6.4 (Zeile `nuts_stats`), §6.5 (Prüfabruf, Gruppen), §6.9 (Linsentabellen); R §4; Übersicht `00-uebersicht.md` §5.3, §5.6, §5.7.6.

**Paket:** P4a · Branch `a1/P4a` · hängt ab von: P2a, P2b · sonnet / high

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/sources/nuts_stats.py`, `tests/test_nuts_stats.py`, `tests/fixtures/P4a/`.
- Nur NUTS-2024-Codes im Interim (00 §5.7.6); Werte unter 2021-Codes werden **nicht** übersetzt (Entwurf §6.3).
- Fehlende/geheime Werte → `null`, nie 0. Prozentwerte als Anteil 0..1.
- Einheiten: `employed`/`jobs` in Personen (`THS` × 1000, gerundet), `gdp` in Euro (`MIO_EUR` × 10⁶).
- `SourceInfo` deutsch; `homepage` `https://ec.europa.eu/eurostat`, Lizenz „CC BY 4.0 (Eurostat-Standard, auf der Datenseite nicht gesondert geprüft)“.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. `nama_10r_3empers` hat für deutsche Kreise nur A, B-E, C, F, G-J, K-N, O-U (Entwurf §6.5): J, M_N, R-U sind dort `null`, auf NUTS 0/1 vorhanden – beides muss im Interim so ankommen.
2. Thüringen: `DEG0Q` hat Werte, `DEG0F` nicht; `DEG0F` darf nicht im Interim stehen.
3. Jahreswahl je Tabelle getrennt (BIP 2023, Bevölkerung 2025 …); ein Jahr mit nur Teildaten (Erwerbstätige 2024) darf nicht gewählt werden.
4. Flaggen: ein Wert mit Flagge `p` (vorläufig) zählt; Status `c` (vertraulich) ohne Wert ist `null`.
5. URL-Länge bei 400 `geo`-Parametern: notfalls in Blöcke teilen.

---

### Task 1: Tabellen-Definition und Abfrage

**Files:** Create `pipeline/sources/nuts_stats.py`, `tests/test_nuts_stats.py`

**Interfaces:**
- Consumes: `eurostat.api_url`, `eurostat.bulk_url`, `eurostat.jsonstat_values`, `eurostat.read_bulk_tsv`, `nuts.level`, `nuts.NUTS2021_TO_2024`, `profile.get().in_area`.
- Produces: `TABLES: dict[str, dict]` (Tabellencode → feste Dimensionen, Ziel-Ebenen, Zielschlüssel) und das Interim 00 §5.7.6.

Festgelegte Abfragen (Dimensionscodes vor dem Bau einmal per API-Metadaten bestätigen; weicht ein Code ab, den dokumentierten Ersatz nehmen und im Modul-Docstring nennen):

| Interim-Schlüssel | Tabelle | feste Dimensionen | Ebenen |
|---|---|---|---|
| `population`, `pop_65plus` | `demo_r_pjanaggr3` | `sex=T`, `unit=NR`, `age=TOTAL` bzw. `Y_GE65` | 0–3 |
| `area_km2` | `reg_area3` | `unit=KM2`, `landuse=TOTAL` (Gesamtfläche; gibt es Landfläche, diese) | 0–3 |
| `pop_change` | `demo_r_gind3` | `indic_de=GROWRT` (‰) | 0–3 |
| `gdp`, `gdp_per_capita` | `nama_10r_3gdp` | `unit=MIO_EUR` bzw. `EUR_HAB` | 0–3 |
| `employed`, `jobs` | `nama_10r_3empers` | `wstatus=EMP`, `unit=THS`, `nace_r2` ∈ TOTAL, A, B-E, C, F, G-J, J, K-N, M_N, O-U, R-U | 0–3 |
| `nights` | `tour_occ_nin3` | `unit=NR`, `nace_r2=I551-I553`, `c_resid=TOTAL` | 0–3 |
| `tertiary` | `edat_lfse_04` | `sex=T`, `age=Y25-64`, `isced11=ED5-8`, `unit=PC` | 0–2 |
| `unemployment` | `lfst_r_lfu3rt` | `sex=T`, `age=Y15-74`, `isced11=TOTAL`, `unit=PC` | 0–2 |
| `poverty` | `ilc_peps11n` | `unit=PC` | 0–2 |
| `life_expectancy` | `demo_r_mlifexp` | `sex=T`, `age=Y_LT1`, `unit=YR` | 0–2 |
| `rd` | `rd_e_gerdreg` | `sectperf=TOTAL`, `unit=PC_GDP` | 0–2 |

- [ ] **Step 1: Failing tests** (Fixtures: je Tabelle eine kleine JSON-stat-Antwort mit `DE`, `DE1`, `DE11`, `DE111`, `DEG0Q`, `DEG0F`, `DEZZZ`):
  ```python
  def test_regions_shape(self):
      d = NutsStats().process()
      r = d["regions"]
      self.assertNotIn("DEG0F", r); self.assertNotIn("DEZZZ", r)
      self.assertEqual(r["DE111"]["level"], 3)
      self.assertEqual(r["DE111"]["jobs"]["TOTAL"], 523400)        # 523.4 THS
      self.assertIsNone(r["DE111"]["jobs"]["M_N"])                  # auf NUTS 3 nicht belegt
      self.assertEqual(r["DE1"]["jobs"]["M_N"], 812300)
      self.assertEqual(r["DE111"]["gdp"], 51234.5e6)
      self.assertAlmostEqual(r["DE11"]["tertiary"], 0.341)          # 34.1 %
      self.assertIsNone(r["DE111"].get("tertiary"))                 # NUTS-2-Indikator nur auf 0–2
  def test_year_choice(self):
      self.assertEqual(NutsStats().process()["years"]["employment"], 2023)   # 2024 nur Teildaten in der Fixture
  def test_flags(self):
      ...  # Wert mit Status "p" bleibt, Status "c" ohne Wert → None
  ```
- [ ] **Step 2:** `uv run python -m unittest tests.test_nuts_stats -v` → FAIL.
- [ ] **Step 3:** Implementieren. `fetch`: je Tabelle und Ebene eine Abfrage (Codes der Ebene aus einer ersten Abfrage ohne `geo`-Filter mit `geoLevel`-Parameter oder aus der Liste der Antwort); Dateiname `<tabelle>_L<ebene>.json`; bei HTTP 413 `bulk_url(tabelle)` → `<tabelle>.tsv.gz`. `vintage`: „Eurostat-Regionalstatistik: Bevölkerung 1.1.<jahr>, Erwerbstätige und BIP <jahr>“.
- [ ] **Step 4:** PASS. Commit `feat(sources): nuts_stats aus Eurostat`.

### Task 2: Echter Abruf

- [ ] **Step 1:** `uv run python -m pipeline fetch nuts_stats && uv run python -m pipeline process nuts_stats`.
- [ ] **Step 2:** Abnahmebefehl P4a aus 00 §6 → `400 True True`.
- [ ] **Step 3:** Prüfausgabe: `years`; Zahl der Kreise mit `null` je Feld; die sieben Stichprobenregionen des Entwurfs (`DEG0Q`, `DE300`, `DE111`, `DE212`, `DE501`, `DE600`, `DEA11`) mit `jobs` 2023 – mit dem Entwurf §6.5 vergleichen (dort fehlen J, M_N, R-U auf Kreisebene außer Stadtstaaten).
- [ ] **Step 4:** Commit, falls Korrekturen nötig waren.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| 400 Kreise, Werte für Thüringen 2024-Codes | Abnahmebefehl P4a (00 §6) |
| gewählte Jahre | `years`-Ausgabe Task 2 Step 3 |
| Lückenlage je Feld | Nullzählung Task 2 Step 3 |
| Dimensionscodes bestätigt | Modul-Docstring mit Abrufdatum |

## Selbstprüfung

- Alle Felder aus 00 §5.7.6 haben eine Zeile in der Abfragetabelle; Konsumenten: P2c (`population`), P5a/P5b/P5c (Erträge), P6a (Linsen).
