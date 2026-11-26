# P8b Kraftwerke auf der Karte (`resources.py`) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `resources.json` zeigt die großen Kraftwerke und die Wind-, Solar-, Batterie- und Geothermie-Ballungen Deutschlands mit Schwellen aus dem Profil, allen neun Energietypen und dem Datenstand im `vintage`.

**Architecture:** `power_plants()`, `Placer`, `_settle`, `locate`, `summarize` bleiben in Form. Eingang ist das gemeinsame Kraftwerks-Interim (00 §5.7.12): `mastr`, sonst `opsd` + `wri_gppd`. Minen, Kohleförderung und Schieferspiele werden entfernt (Entwurf §6.8). Schwellen: `profile.plant_min_mw`, `profile.cluster_min_mw` (= Basis × (R/25)²), Offshore-Reichweite `profile.offshore_rings`. Deutsche Rechtsformen statt `_SUFFIX`.

**Tech Stack:** Python 3.11+ Standardbibliothek, `unittest`, Chrome-Headless (00 §1.1).

**Spec:** Entwurf §6.8, §6.11 (`build/resources.py`), §6.13 (resources.json), §6.14 („Kraftwerks-vintage nennt den Datenstand“), §12 Antwort 2; P §1.11; Übersicht `00-uebersicht.md` §5.1, §5.7.12, §5.8, §5.9, §5.10.8.

**Paket:** P8b · Branch `a1/P8b` · hängt ab von: P5b, P8a · sonnet / medium · Port 8778

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/build/resources.py`, `tests/test_resources.py`, `web/data/resources.json`, `docs/abnahme/a1/P8b-*.png`.
- `REQUIRES = ["_world", "mastr", "opsd", "wri_gppd", "cities.json"]`; geladen wird `mastr`, falls vorhanden, sonst `opsd` und `wri_gppd` (je optional).
- `types` immer alle neun: `nuclear, hydro, coal_plant, gas_plant, pumped_storage, wind, solar, battery, geothermal` (00 §5.10.8), auch mit 0 Standorten; `nuclear` mit 0 Standorten ist eine echte Null (Entwurf §6.8).
- Profilwerte werden gelesen, nicht geändert; Vorschläge mit Verteilung in den Bericht (00 §5.1).
- `vintage` nennt den Datenstand; im Rückfall wörtlich mit „OPSD 2020-10-01 und WRI GPPD 1.3, spätere Zubauten fehlen“ und der Typ `wind` sagt in `description` offen: „Windkraft fehlt in dieser Datenlage praktisch (WRI führt für Deutschland nur 25 Windanlagen); wird nachgezogen“ (Entwurf §6.8, §12 Antwort 2).
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Offshore-Windparks liegen 30–120 km vor der Küste: mit `offshore_rings` (10 bei R = 8) müssen sie auf einer Landzelle der Küste landen; Zahl der verworfenen Offshore-Anlagen ausgeben.
2. Ein Kraftwerk mit mehreren Brennstoffen erscheint einmal, als größter Brennstoff über seiner Schwelle (bestehende Regel `ONE_ICON`).
3. Cluster-Schwellen je Zelle (≈ 51 MW Wind/Solar bei R = 8) – Zahl der Zellen je Typ ausgeben; zu viele Symbole sind ein Vorschlag für den Bericht, kein Grund, das Profil zu ändern.
4. `state` eines Standorts = Kürzel des Zell-Eigentümers (`_world.state_abbr`); die US-Regel „filed state“ entfällt.
5. Clusternamen: deutsche Füllwörter und Rechtsformen („Windpark“, „Solarpark“, „GmbH“, „AG“, „& Co. KG“, „GmbH & Co. KG“) werden entfernt.

---

### Task 1: Eingang, Typen, Schwellen

**Files:** Modify `pipeline/build/resources.py`, `tests/test_resources.py`

**Interfaces:**
- Consumes: Kraftwerks-Interim (00 §5.7.12), `profile.get().plant_min_mw`, `.cluster_min_mw`, `.offshore_rings`, `cities.city_of_county`.
- Produces: `def load_plants() -> tuple[list[dict], str]` (Anlagen, vintage-Text); `TYPES` (neun deutsche Typen); `resources.json` nach 00 §5.10.8.

- [ ] **Step 1: Failing tests** (`ResourceSummaryTest` bleibt):
  ```python
  def test_types_always_nine(self):
      self.assertEqual([t["id"] for t in resources.TYPES],
                       ["nuclear", "hydro", "coal_plant", "gas_plant", "pumped_storage", "wind", "solar", "battery", "geothermal"])
  def test_load_prefers_mastr(self):   # gepatchte INTERIM mit mastr und opsd → nur mastr
      plants, vintage = resources.load_plants(); self.assertTrue(vintage.startswith("MaStR, Stand "))
  def test_load_fallback(self):        # nur opsd + wri_gppd
      plants, vintage = resources.load_plants()
      self.assertIn("OPSD 2020-10-01 und WRI GPPD 1.3, spätere Zubauten fehlen", vintage)
  def test_cluster_threshold_from_profile(self):
      ...  # zwei Windanlagen in einer Zelle mit 30 + 25 MW → ein Wind-Item (≥ 51); eine Zelle mit 40 MW → keins
  def test_tidy_german_names(self):
      self.assertEqual(resources._tidy("Windpark Nordsee Ost GmbH & Co. KG"), "Nordsee Ost")
  ```
- [ ] **Step 2:** `uv run python -m unittest tests.test_resources -v` → FAIL.
- [ ] **Step 3:** Implementieren: Minen-/Schiefer-Code (`coal_mines`, `metal_mines`, `shale_plays`, `PLAYS`, `_metal`, `MINE_KIND`, `LATTICE` usw.) löschen; `TYPES` deutsch mit Schwellen aus dem Profil in den Beschreibungen; `_STATE_TAG` entfällt; `locate()` über `_world.state_abbr` und `city_of_county`.
- [ ] **Step 4:** PASS; `grep -nE "EIA|MSHA|shale|census_boundaries|cbsa_delineation|LLC|Inc\." pipeline/build/resources.py` → leer.
- [ ] **Step 5:** Commit `feat(resources): Kraftwerke Deutschland, Schwellen aus dem Profil`.

### Task 2: Builder-Prüfung

**Files:** Modify `pipeline/build/resources.py` (`check(web_dir)`), `tests/test_resources.py`

- [ ] **Step 1: Failing test:** `check()` liefert `FAIL`, wenn `vintage` kein Datum (`\d{4}-\d{2}-\d{2}`) und nicht „Stand“ enthält; `PASS` „Datenstand im vintage: …“ sonst; `NOTE` je Typ mit 0 Standorten („nuclear: 0 Standorte“); `NOTE`, wenn die Datei fehlt.
- [ ] **Step 2:** FAIL → implementieren → PASS. Commit `feat(resources): check – Datenstand im vintage`.

### Task 3: Echter Bau und Sichtprüfung

- [ ] **Step 1:** `uv run python -m pipeline build resources --force` (Zahl je Typ, verworfene Offshore-Anlagen, verschobene Items sichern).
- [ ] **Step 2:** Abnahmebefehl P8b aus 00 §6 → `9 True`.
- [ ] **Step 3:** `uv run python -m pipeline check 2>&1 | grep -E "resources"` → keine `FAIL`.
- [ ] **Step 4:** Sichtprüfung nach 00 §1.1, Port 8778, Hash `#at=<Lausitz 14.4/51.5>,1.5` → `docs/abnahme/a1/P8b-kraftwerke.png`: Kraftwerkssymbole (Braunkohle Lausitz, ggf. Wind/Solar). Bild öffnen, beschreiben, Konsole ohne Fehler.
- [ ] **Step 5:** Commit `data: Kraftwerke` (`web/data/resources.json`, PNG).

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| neun Typen, Datenstand im vintage | Abnahmebefehl P8b |
| Minen/Schiefer entfernt, keine US-Reste | leere `grep`-Ausgabe Task 1 Step 4 |
| Offshore zugeordnet | Zahl aus Task 3 Step 1 |
| Kraftwerke im Browser | PNG + Beschreibung |
| Variante (MaStR/Rückfall) | `vintage`-Text im Bericht zitiert |

## Selbstprüfung

- Entwurf §6.8: Quelle MaStR/Rückfall mit Datenstand, Cluster je Zelle, `PLANT_MIN` aus dem Profil, `CLUSTER_MIN × (R/25)²`, Offshore-Reichweite 130 km, „cell ist Land“, Kernkraft-Typ bleibt, Minen entfallen → Tasks 1–2.
