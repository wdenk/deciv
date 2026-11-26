# P5c Länder (`states.py`) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `states.json` beschreibt die 16 Bundesländer (NUTS 1) mit ISO-Kürzel, Wirtschaftsprofil aus den Eurostat-Zeilen NUTS 1 (und BA-Länderzeilen), Rängen, R-relativen Beschriftungsankern, Landanteilen und Energie.

**Architecture:** `build()` liest `_world`, `gisco_nuts`, `nuts_stats` (und optional `ba_beschaeftigte`), ruft `yields.economy` je Land, behält `label_anchor`, `land_shares`, `energy_by_state`. Schriftgrößen-Grenzen kommen aus `profile.label_km`. Danach wird `yields_us.py` gelöscht (letzter Nutzer).

**Tech Stack:** Python 3.11+ Standardbibliothek, `unittest`, Chrome-Headless (00 §1.1).

**Spec:** Entwurf §6.1 (Labelgrößen), §6.3 (Kürzel), §6.5 („Länder und Bund nehmen die Eurostat-Zeilen NUTS 1/0“), §6.11 (`build/states.py`); P §1.7; Übersicht `00-uebersicht.md` §5.1, §5.7.6, §5.7.17, §5.9, §5.10.

**Paket:** P5c · Branch `a1/P5c` · hängt ab von: P5b · sonnet / medium · Port 8773

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `pipeline/build/states.py`, `pipeline/build/yields_us.py` (löschen), `tests/test_states.py`, `web/data/states.json`, `docs/abnahme/a1/P5c-*.png`.
- `REQUIRES = ["_world", "gisco_nuts", "nuts_stats", "ba_beschaeftigte", "resources.json"]` (BA und `resources.json` optional; fehlt `resources.json`, ist `energy` `null` wie bisher).
- `MIN_LABEL_KM, MAX_LABEL_KM` entfallen zugunsten `profile.get().label_km`; die Schrittweite `grid.radius / 4` bleibt.
- `ENERGY_NOTE` deutsch, ohne feste MW-Zahl („jeweils oberhalb der Schwelle des Typs, siehe Typbeschreibung“).
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. Stadtstaaten Berlin, Hamburg, Bremen haben bei 8 km nur wenige Zellen: `label_anchor` muss ein Ergebnis liefern (oder `null` mit Meldung), nicht abstürzen.
2. Reihenfolge der Länder = `world.json.states` (check vergleicht sie).
3. Ränge mit `null`-Erträgen: `null` statt Rang, Rest lückenlos 1..n.
4. Bremen besteht aus zwei getrennten Teilen (Bremen, Bremerhaven); Landanteile über alle Zellen.
5. Kein Rest von `0400000US`, `acs`, `bea` im Modul.

---

### Task 1: Länderprofil

**Files:** Modify `pipeline/build/states.py`; Test `tests/test_states.py`

**Interfaces:**
- Consumes: `yields.economy` (00 §5.9), `nuts.NUTS1_ABBR` bzw. `_world.state_abbr`, `profile.get().label_km`.
- Produces: `states.json` nach 00 §5.10.1/§5.10.2.

- [ ] **Step 1: Failing test** `BuildSyntheticTest` (gepatchte Verzeichnisse; `_world` mit zwei Ländern `DE1`/`DE3`; `nuts_stats` mit beiden NUTS-1-Zeilen; ohne BA; ohne `resources.json`):
  ```python
  s = json.loads((web / "states.json").read_text())
  self.assertEqual([x["fips"] for x in s], ["DE1", "DE3"]); self.assertEqual([x["abbr"] for x in s], ["BW", "BE"])
  self.assertEqual(s[0]["yields"]["gold"], <gdp DE1>); self.assertIsNotNone(s[0]["yields"]["science"])   # Eurostat-Rückfall
  self.assertIsNone(s[0]["growth"]); self.assertIsNone(s[0]["energy"])
  lo, hi = profile.DE.label_km
  self.assertTrue(all(lo <= x["label"]["size"] <= hi for x in s if x["label"]))
  ```
- [ ] **Step 2:** `uv run python -m unittest tests.test_states -v` → FAIL.
- [ ] **Step 3:** Implementieren; Import von `yields_us` entfernen; `git rm pipeline/build/yields_us.py`; in `tests/test_yields.py` gibt es seit P5a keine `yields_us`-Importe mehr (prüfen: `grep -rn yields_us pipeline tests` → leer).
- [ ] **Step 4:** PASS; `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.
- [ ] **Step 5:** Commit `feat(states): Bundesländer nach NUTS 1, US-Erbe der Erträge entfernt`.

### Task 2: Echter Bau und Sichtprüfung

- [ ] **Step 1:** `uv run python -m pipeline build states --force`.
- [ ] **Step 2:** Abnahmebefehl P5c aus 00 §6 → `0`.
- [ ] **Step 3:** Ausgabe je Land: Kürzel, Einwohner, BIP, Science, Label-Größe; Stadtstaaten mit Label ja/nein.
- [ ] **Step 4:** Sichtprüfung nach 00 §1.1, Port 8773, Hash `#state=DE2` → `docs/abnahme/a1/P5c-bayern.png`: Länderpanel Bayern, Ländername als Beschriftung auf der Karte. Bild öffnen, beschreiben, Konsole ohne Fehler.
- [ ] **Step 5:** Commit `data: Bundesländer` (`web/data/states.json`, PNG).

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| 16 Länder ohne FAIL | Abnahmebefehl P5c + Ausgabe Task 2 Step 3 |
| US-Erbe weg | leere Ausgabe `grep -rn yields_us pipeline tests` |
| Panel im Browser | `docs/abnahme/a1/P5c-bayern.png` + Beschreibung |

## Selbstprüfung

- Entwurf §6.11 `build/states.py`: NUTS 1, ISO-Kürzel, Label-km R-relativ, `pep` optional (seit P1) → Task 1.
