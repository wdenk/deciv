# P6b Kreiswerte aus Zensus, Breitbandatlas und VGR – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die deutschen Anreicherungslinsen (Durchschnittsalter, Ausländeranteil, Größte Konfession, Eigentümerquote, Nettokaltmiete, Leerstandsquote, Gigabit-Versorgung, Verfügbares Einkommen) stehen in `lenses.json`, mit Kreiswerten aus dem 1-km-Raster bzw. aus AGS-Tabellen.

**Architecture:** Neues Hilfsmodul `pipeline/build/kreiswerte.py` (00 §5.9): Zensus-Zellmittelpunkte (EPSG:3035-Meter) werden per `proj.from_native(x/1000, y/1000)` in Karten-km gebracht und per Punkt-im-Polygon (`ShapeIndex` über die projizierten `gisco_nuts`-Kreise) einem Kreis zugeordnet; je Kreis gewichtete Mittel. AGS-Tabellen werden über `eurostat_lau.kreise` auf NUTS 3 abgebildet. `lenses.py` ergänzt `LENS_DEFS` und übergibt die Werte als `extra` an `county_records()`.

**Tech Stack:** Python 3.11+ Standardbibliothek, `unittest`, Chrome-Headless (00 §1.1).

**Spec:** Entwurf §6.9 (Zensus-Aggregation, Gewichte, Geheimhaltung, Kreisschlüssel, Gebietsstand, Ausfall); Übersicht `00-uebersicht.md` §5.2, §5.7.8, §5.7.11, §5.7.13–§5.7.14, §5.9, §5.11.

**Paket:** P6b · Branch `a1/P6b` · hängt ab von: P6a, P4c, P4d · sonnet / high · Port 8775

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/build/kreiswerte.py` (neu), `pipeline/build/lenses.py`, `tests/test_kreiswerte.py` (neu), `web/data/lenses.json`, `docs/abnahme/a1/P6b-*.png`.
- `lenses.REQUIRES` wird um `"zensus_grid", "breitband", "vgrdl", "eurostat_lau"` ergänzt; alle vier optional geladen (`_optional`); fehlt eine, entfällt die Linse mit NOTE (P6a-`check()`).
- Gewichte (Entwurf §6.9, Festlegung 00 §5.7.11): `age`, `foreign`, `religion`, `homeownership`, `vacancy` mit der Zensus-Bevölkerung der Zelle; `rent` mit `AnzahlWohnungen` (`w`). Zellen ohne Gewicht zählen nicht.
- `resolution: "raster_1km"` mit `note` „Aus dem Zensus-2022-Gitter (1 km) auf Kreise gemittelt; geheim gehaltene Zellen fehlen“; `broadband`/`income` `resolution: "nuts3"` (Quelle Kreis, kein `note` nötig).
- `religion` ist `format: "category"` mit `categories` `[{"id": "catholic", "name": "römisch-katholisch"}, {"id": "protestant", "name": "evangelisch"}, {"id": "other", "name": "sonstige/keine"}]` und Farben; Kreiswert = Index der größten gewichteten Kategorie.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Zellmittelpunkte auf der Kreisgrenze oder knapp außerhalb (Küste, Generalisierung 1:10 Mio.): nicht zuordenbare Zellen zählen und mit ihrer Bevölkerung melden; nicht dem nächsten Kreis zuschlagen.
2. Ein Kreis mit lauter geheimen Zellen → `null`, nicht 0.
3. AGS-Kreise ohne NUTS-3-Treffer (Gebietsstand) → melden, nicht verwerfen ohne Nachricht (Entwurf §6.9 [A]: P6 prüft den Gebietsstand).
4. Laufzeit: ~214 000 Zellen × Punkt-im-Polygon; `ShapeIndex` mit kleinem `cell_km` (z. B. 20) nutzen, Laufzeit messen.
5. Kategorie-Linse: `domain`, `ramp` und `categories` müssen zusammenpassen (check prüft das, `CategoricalLensTest`).

---

### Task 1: `kreiswerte.py`

**Files:** Create `pipeline/build/kreiswerte.py`, `tests/test_kreiswerte.py`

**Interfaces:** Produces `zensus_by_county`, `ags_by_county`, `extra_values` (00 §5.9). Ausgabeschlüssel je Kreis: `age`, `foreign`, `religion`, `homeownership`, `rent`, `vacancy`, `broadband`, `income`.

- [ ] **Step 1: Failing tests:**
  ```python
  def test_zensus_weighted_mean(self):
      # zwei Kreise als Quadrate in EPSG:3035-km; Zellen: K1 (pop 100, Alter 40), K1 (pop 300, Alter 50), K2 (pop 50, Alter 30), eine Zelle außerhalb
      v = kreiswerte.zensus_by_county(ZENSUS, GISCO, PROJ)
      self.assertAlmostEqual(v["DE111"]["age"], 47.5); self.assertEqual(v["DE112"]["age"], 30.0)
  def test_secret_cells_give_null(self):
      self.assertIsNone(kreiswerte.zensus_by_county(ZENSUS_ALL_SECRET_K2, GISCO, PROJ)["DE112"]["rent"])
  def test_religion_category(self):
      self.assertEqual(kreiswerte.zensus_by_county(ZENSUS, GISCO, PROJ)["DE111"]["religion"], 0)   # catholic überwiegt
  def test_ags_mapping(self):
      out = kreiswerte.ags_by_county({"08111": {"gigabit": 0.97}, "99999": {"gigabit": 0.5}}, {"08111": "DE111"}, {"gigabit": "broadband"})
      self.assertEqual(out, {"DE111": {"broadband": 0.97}})
  ```
- [ ] **Step 2:** `uv run python -m unittest tests.test_kreiswerte -v` → FAIL.
- [ ] **Step 3:** Implementieren (`extra_values()` lädt die vier Interims optional, gibt `(werte, fehlende_quellen)` zurück und druckt nicht zuordenbare Zellen/AGS).
- [ ] **Step 4:** PASS. Commit `feat(build): Kreiswerte aus Zensus-Raster und AGS-Tabellen`.

### Task 2: Linsen ergänzen

**Files:** Modify `pipeline/build/lenses.py`; Test `tests/test_kreiswerte.py`

- [ ] **Step 1: Failing test:** Synthetischer Lauf von `lenses.build()` (wie P6a `BuildSyntheticTest`, plus Fixtures für die vier Interims) → die acht Linsen aus 00 §5.11 sind vorhanden, `religion` hat `categories`, die sechs Zensus-Linsen `resolution: "raster_1km"` mit `note`; ohne `breitband`-Interim fehlt nur `broadband`.
- [ ] **Step 2:** FAIL → `LENS_DEFS` ergänzen (Reihenfolge nach 00 §5.11), `extra_values()` in `build()` an `county_records(..., extra=...)` → PASS.
- [ ] **Step 3:** Commit `feat(lenses): Zensus-, Breitband- und Einkommenslinsen`.

### Task 3: Echter Bau und Sichtprüfung

- [ ] **Step 1:** `uv run python -m pipeline build lenses --force` (Laufzeit, nicht zuordenbare Zellen/Bevölkerung, AGS ohne Treffer sichern).
- [ ] **Step 2:** Abnahmebefehl P6b aus 00 §6 → `['age', 'foreign', 'homeownership', 'religion', 'rent', 'vacancy']`.
- [ ] **Step 3:** `uv run python -m pipeline check 2>&1 | grep "density conservation"` → weiterhin PASS; `grep -E "^  FAIL"` für Linsen leer.
- [ ] **Step 4:** Sichtprüfung nach 00 §1.1, Port 8775, Hash `#lens=rent` → `docs/abnahme/a1/P6b-miete.png` (Legende mit Raster-Hinweis); zweites Bild `#lens=religion` → `docs/abnahme/a1/P6b-konfession.png` (Kategorie-Legende). Bilder öffnen, beschreiben, Konsole ohne Fehler.
- [ ] **Step 5:** Commit `data: Anreicherungslinsen` (`web/data/lenses.json`, PNGs).

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| gewichtete Kreismittel korrekt | `tests.test_kreiswerte` PASS |
| sechs Raster-Linsen vorhanden | Abnahmebefehl P6b |
| Erhaltung unverändert | PASS-Zeile Task 3 Step 3 |
| Umfang nicht zuordenbarer Zellen | Ausgabe Task 3 Step 1 |
| Legenden im Browser | zwei PNGs + Beschreibung |

## Selbstprüfung

- Entwurf §6.9: Mittelpunkt-im-Polygon in EPSG:3035, Gewichte Alter/Bevölkerung, Miete/Wohnungen, Geheimhaltung mit `note`, AGS[:5] über `eurostat_lau`, Gebietsstand geprüft → Tasks 1–3.
