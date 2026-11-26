# P10a Web liest das Profil (Abschaltliste, Kamera, Kunst-Schalter, Minimap) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die Web-App übernimmt alle gebietsabhängigen Werte aus `world.json.profile`: abgeschaltete Module laden nicht, der Nahzoom ist bei R = 8 erreichbar, Fokus- und Portraitwerte passen, US-Geländekunst ist aus, die Minimap überlappt nicht.

**Architecture:** `prepareWorld` legt `w.profile` ab (00 §5.12); `ext/index.js`, `EAGER_DATA`, `loadData` und die Schalter in `ext/layers/index.js` filtern nach `w.profile.disabled`; `camera.maxScale = profile.web.max_rpx / R`; `focusCity`/`focusState` und `PORTRAIT_ZOOM` aus `profile.web`; in `terrain.js` liefern `onPlateau`, `inGreatBasin`, `pivotCountry` und das Township-Gitter `false`, wenn `profile.art.us_regions === false`, und `geoTable` nutzt nie die Albers-Formel für eine LAEA-Projektion.

**Tech Stack:** ES-Module ohne Build-Schritt, Chrome-Headless (00 §1.1).

**Spec:** Entwurf §6.1 (Ein Profil an zwei Stellen), §6.12 (Abschaltliste, Kamera und Zoom, Geländekunst, Minimap, Kennungen); P §3.1, §3.3, §5.1; Übersicht `00-uebersicht.md` §5.1 (`web`, `art`, `disabled`), §5.12.

**Paket:** P10a · Branch `a1/P10a` · hängt ab von: P9a, P3d · sonnet / high · Port 8781

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur die Dateien aus 00 §3.3, Zeile P10a. Keine Textänderungen außer neuen Meldungen (über `t()`).
- Abschaltliste A1: `cityView, advisors, citizens, districts, military, trade, disasters, wonders` – gelesen aus `world.json.profile.disabled`, nicht im JS wiederholt (Entwurf §6.1).
- LOD-Schwellen in Rpx (`lod.js:14–18`) bleiben (Entwurf §6.12). `main.js:602` (FIPS-Zweig) bleibt toter Code. Das Kapitol-Motiv bleibt.
- Fehlt `world.profile` (alte Daten), verhält sich die App wie vorher (keine Abschaltung, alte Kamerawerte).
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`; `node --test web/tests/` → `# fail 0`.

## Review Focus

1. Ein abgeschaltetes Modul darf keinen 404 in der Konsole erzeugen (weder Datei noch Erweiterung wird angefragt).
2. Ohne `cityView` muss ein Klick auf eine Stadt das Stadtpanel öffnen (`main.js:1037` → `selectCity`); im Screenshot oder per Browser-Werkzeug belegen.
3. `minScale` wird zur Laufzeit relativ zum Fit gesetzt (`main.js:322–327`); `maxScale` muss danach noch größer sein.
4. `terrain.js` `geo()` darf mit `projection.kind === "laea"` keine Albers-Koordinaten erfinden (`geoTable` → `null` oder LAEA-Inverse; Plateau/Pivot nur bei `us_regions`).
5. Minimap: Deutschland ist hochformatig (≈ 230 × 300 px); `style.css:283/391` rechnet mit 252 px Höhe – keine Überdeckung anderer Bedienelemente.

---

### Task 1: Profil im Browser und Abschaltliste

**Files:** Modify `web/js/world.js` (`prepareWorld`: `profile: world.profile ?? null`), `web/js/ext/index.js:6` (Liste der Module gegen `disabled` filtern; Name = Ordnername), `web/js/main.js:38, 1139` (`EAGER_DATA` filtern; `loadData(name)` für abgeschaltete Namen → `Promise.resolve(null)` ohne Abruf), `web/js/ext/layers/index.js:14–40` (Feld `file` je Schalter; Schalter ohne Daten oder mit abgeschalteter Datei weglassen)

**Interfaces:** Produces `w.profile` (Objekt aus `Profile.web_dict()` oder `null`), `export function isDisabled(w, name): boolean` in `world.js`.

- [ ] **Step 1: Failing test** `web/tests/profile.test.mjs`: `isDisabled({profile: {disabled: ["military"]}}, "military") === true`, `isDisabled({profile: null}, "military") === false`; `ext/index.js` exportiert `activeModules(list, w)`, das `"./advisors/index.js"` bei `disabled: ["advisors"]` entfernt.
- [ ] **Step 2:** `node --test web/tests/` → FAIL → umsetzen → PASS.
- [ ] **Step 3:** Commit `feat(web): Abschaltliste aus world.json.profile`.

### Task 2: Kamera, Fokus, Portrait

**Files:** Modify `web/js/camera.js:19–20`, `web/js/main.js:312, 443, 489`

- [ ] **Step 1:** Nach dem Laden: `cam.maxScale = profile.web.max_rpx / w.grid.R` (Start 150 → 18,75 bei R = 8); `focusCity` mindestens `focus_city_min_rpx / R`; `focusState` höchstens `focus_state_max_rpx / R`; `PORTRAIT_ZOOM = profile.web.portrait_zoom`. Ohne Profil die alten Zahlen.
- [ ] **Step 2:** Commit `feat(web): Kamera und Fokus R-relativ`.

### Task 3: Geländekunst und Minimap

**Files:** Modify `web/js/render/art/terrain.js:375–433` (`SHIPPED_PROJ` nur ohne `world.profile`; `us_regions === false` → `onPlateau`, `inGreatBasin`, `pivotCountry`, Township-Gitter `false`), `web/js/ui/minimap.js:7`, `web/css/style.css` (nur Minimap-Regeln Z. 283/391)

- [ ] **Step 1:** Umsetzen. Minimap: Breite so wählen, dass die Höhe ≤ 252 px bleibt (oder die CSS-Höhe an die berechnete Höhe binden); Entscheidung im Commit-Text.
- [ ] **Step 2:** Commit `feat(web): US-Geländekunst aus, Minimap für Hochformat`.

### Task 4: Sichtprüfung

- [ ] **Step 1:** Nach 00 §1.1, Port 8781: Startansicht → `docs/abnahme/a1/P10a-deutschland.png` (ganz Deutschland, Minimap ohne Überdeckung); Nahzoom Alpenrand `#at=<Garmisch 11.1/47.5>,4` → `docs/abnahme/a1/P10a-nahzoom.png` (Hex-Zellen mit Gelände im Nahbereich, keine Tafelberge); Acker-Region `#at=<Magdeburger Börde 11.3/52.05>,4` → `docs/abnahme/a1/P10a-acker.png` (keine Kreisbewässerung).
- [ ] **Step 2:** Konsolenlogs: keine 404 für `military`, `wonders`, `trade`, `citizens`, `districts`, `disasters`, `cityView`, `advisors` (`grep -E "404|military|advisors" <log>` → nur erwartete Treffer, Liste im Bericht).
- [ ] **Step 3:** Klick auf eine Stadt (Browser-Werkzeug mit Klick, falls vorhanden) → Stadtpanel; sonst „Klickablauf visuell nicht belegt“.
- [ ] **Step 4:** Bilder öffnen, beschreiben; Commit `docs(abnahme): P10a`.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| abgeschaltete Module laden nicht | Konsolenlog Task 4 Step 2 |
| Nahzoom erreichbar | `P10a-nahzoom.png` + Beschreibung |
| keine Tafelberge/Kreisbewässerung | `P10a-nahzoom.png`, `P10a-acker.png` |
| Minimap ohne Überdeckung | `P10a-deutschland.png` |
| Stadtklick → Panel | Screenshot oder „nicht belegt“ |

## Selbstprüfung

- Entwurf §6.12: `ext/index.js:6`, `main.js:38`, `main.js:1139`, `ext/layers/index.js:14–40`, `camera.js:19–20` (`150 / R`), `main.js:443/489/312`, `terrain.js:375–433`, `SHIPPED_PROJ`, Minimap → Tasks 1–3. Stadt- und Bannerschwellen sind P10b.
