# P9b Panels, Legende und Ertragsbericht deutsch – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stadt-, Landes- und Infopanel, Tooltip, Kopfleiste, Lexikon, Linsenlegende und Ertragsbericht sind deutsch, zeigen `null` als „—“, nennen bei Linsen die Auflösung, und der Ertragsbericht rechnet Science/Culture gegen `sv_employed`.

**Architecture:** Texte über `t()`/`term()` aus `i18n.js` (P9a), Schlüssel in `web/js/i18n/de_ui.js`. Logik nur dort, wo der Vertrag v3 es verlangt: Nenner `sv_employed`, neue `jobs`-Schlüssel, Aufschlüsselung J/M/R aus `sv_jobs`, Auflösungsangabe aus `lens.resolution`/`lens.note`, `?.` im Tooltip.

**Tech Stack:** ES-Module ohne Build-Schritt, Chrome-Headless bzw. Browser-Werkzeug (00 §1.1).

**Spec:** Entwurf §4 Ansatz B („je Linse eine sichtbare Auflösungsangabe“), §6.5 (Bezugsgröße im Web, Nullfelder als „—“, `jobs`-Schlüssel), §6.12 (Kennungen „NUTS“, Textschicht); P §2.3, §3.4–3.5, §5.1; Übersicht `00-uebersicht.md` §5.10.2, §5.11, §5.12.

**Paket:** P9b · Branch `a1/P9b` · hängt ab von: P9a, P5b · sonnet / medium · Port 8780

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur `web/js/ui/{cityPanel,infoPanel,lenses,pedia,statePanel,tooltip,topbar,yieldReport}.js`, `web/js/i18n/de_ui.js`, `docs/abnahme/a1/P9b-*.png`. `ui/minimap.js` gehört P10a.
- Begriffe über `term()`; Zahlen über `format.js`/`fix()`; keine `toFixed`-Ausgabe mehr in sichtbarem Text dieser Dateien.
- Auflösungsnamen: `hex` „Kartenzelle“, `raster_1km` „1-km-Raster, auf Kreise gemittelt“, `nuts3` „Kreis“, `nuts2` „NUTS-2-Region“; `note` darunter, wenn vorhanden.
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`; `node --test web/tests/` → `# fail 0`.

## Review Focus

1. Ein Stadtpanel mit `median_income`, `unemployment` usw. `null` darf keine „NaN“, „$“ oder leeren Zeilen zeigen, sondern „—“.
2. Kreisbanner (`metro: false`) sollen im Panel als „Kreis“ statt „Metropolregion“ bezeichnet sein (`term("l3")`).
3. Ertragsbericht ohne BA-Daten: Science/Culture für Städte `null` → Bericht zeigt „keine Kreisdaten (nur Länder und Bund)“ statt Anteil 0 %.
4. `sv_employed` `null`, `sv_jobs` `null`: keine Division durch null.
5. Rangangaben „Platz 3 von 16“ nutzen die tatsächliche Zahl der Länder/Städte, nicht 49/524.

---

### Task 1: Panels, Tooltip, Kopfleiste, Lexikon

**Files:** Modify `web/js/ui/{cityPanel,infoPanel,pedia,statePanel,tooltip,topbar}.js`, `web/js/i18n/de_ui.js`

- [ ] **Step 1:** Alle sichtbaren Texte über `t()` mit Schlüsseln in `de_ui.js`; `statePanel.js:39` „NUTS {code}“ über `term("code")`; `tooltip.js:28` mit `?.`; `pedia.js:30/53–55` ohne „lower 48“, „#3 of 49“, US-Städtenamen; `infoPanel.js:39/92` ohne „United States“; `null` → „—“.
- [ ] **Step 2:** `grep -nE "United States|lower 48|County|county|FIPS|\\\$|toFixed\(" web/js/ui/{cityPanel,infoPanel,pedia,statePanel,tooltip,topbar}.js` → nur Treffer in Kommentaren oder Datenfeldnamen (`.fips`), Liste im Bericht.
- [ ] **Step 3:** Commit `feat(web): Panels und Lexikon deutsch`.

### Task 2: Linsenlegende mit Auflösung

**Files:** Modify `web/js/ui/lenses.js`, `web/js/i18n/de_ui.js`

- [ ] **Step 1:** Legende zeigt unter dem Namen „Auflösung: <Name>“ und `note`; Format `eur` über `money`; Regex mit Punkt (`:19/26/40`) an deutsche Formate anpassen; localStorage-Schlüssel `euciv.recentLenses` (`:51`); Gruppennamen kommen aus `lenses.json`.
- [ ] **Step 2:** Commit `feat(web): Linsenlegende mit Auflösung`.

### Task 3: Ertragsbericht

**Files:** Modify `web/js/ui/yieldReport.js`, `web/js/i18n/de_ui.js`

- [ ] **Step 1:** Schlüssel `:23–26` auf die Partition aus 00 §5.9 (`agriculture`, `manufacturing`, `industry_other`, `construction`, `trade_transport_ict`, `finance_business`, `public_other`); `arts`/`government` entfallen.
- [ ] **Step 2:** Anteile und Spezialisierung von `science`/`culture` teilen durch `sv_employed` (Entwurf §6.5); die Aufschlüsselung zeigt `sv_jobs.J`, `.M` bzw. `.R` mit dem Hinweis „SV-Beschäftigte (BA), ohne Selbständige und Beamte“; ohne `sv_jobs` der Text aus Review Focus 3.
- [ ] **Step 3:** `:112–120` (Alaska, Hawaii, „+ DC“) entfernt; Ränge mit tatsächlicher Anzahl; `derived` → Hinweis „abgeleitet über Summenidentität“ an den betroffenen Gruppen.
- [ ] **Step 4:** Commit `feat(web): Ertragsbericht mit sv_employed und deutscher Partition`.

### Task 4: Sichtprüfung

- [ ] **Step 1:** Nach 00 §1.1, Port 8780: `#city=DE001MC` → `docs/abnahme/a1/P9b-panel.png` (deutsches Stadtpanel, Zahlen deutsch, „—“ für Nullfelder); `#lens=unemployment` → `docs/abnahme/a1/P9b-legende.png` (Legende mit „Auflösung: NUTS-2-Region“ und `note`).
- [ ] **Step 2:** Ertragsbericht: Steht ein Browser-Werkzeug mit Klick zur Verfügung, einen Ertrag in der Kopfleiste anklicken und `docs/abnahme/a1/P9b-ertragsbericht.png` speichern; sonst im Bericht „Ertragsbericht visuell nicht belegt“.
- [ ] **Step 3:** Bilder öffnen, beschreiben, Konsole ohne Fehler; Commit `docs(abnahme): P9b`.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| Panels deutsch, „—“ für null | `P9b-panel.png` + Beschreibung |
| Auflösung in der Legende | `P9b-legende.png` + Beschreibung |
| Ertragsbericht mit `sv_employed` | `P9b-ertragsbericht.png` oder „nicht belegt“ |
| keine US-Texte in den Dateien | `grep`-Ausgabe Task 1 Step 2 |

## Selbstprüfung

- Entwurf §6.5 „Bezugsgröße im Web“ und „Medianfelder … als „—““, §6.12 „`ui/statePanel.js:39` zeigt NUTS“, §4 B „sichtbare Auflösungsangabe“ → Tasks 1–3.
