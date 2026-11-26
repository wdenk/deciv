# P9a Web-Textschicht und Zahlenformate – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Die Web-App hat eine kleine Textschicht (`t()`, Begriffe aus dem Profil, deutsche Zahlenformate), und Kopf, Startseite, Suche, Teilen und Hilfe sind deutsch.

**Architecture:** `web/js/i18n.js` nach 00 §5.12 führt zwei Wörterbücher zusammen (`i18n/de.js` für diesen Kern, `i18n/de_ui.js` leer für P9b). `format.js` behält seine Exportnamen und rechnet über `Intl.NumberFormat("de-DE")`. `index.html` bekommt `lang="de"` und `data-i18n`-Attribute, die `main.js` einmal füllt. Keine Logik außer Text und Format (Kamera, Abschaltliste usw. sind P10a).

**Tech Stack:** ES-Module ohne Build-Schritt; `node --test` (Node liegt unter `/opt/homebrew/bin/node`, v26) für reine Formatfunktionen; Chrome-Headless für die Sichtprüfung.

**Spec:** Entwurf §6.12 „Textschicht [F 10]“, „Suche“, „Share“; P §3.5, §4.1–4.2; Übersicht `00-uebersicht.md` §1.1, §5.1.2, §5.12.

**Paket:** P9a · Branch `a1/P9a` · hängt ab von: P1 · sonnet / medium · Port 8779

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur die Dateien aus 00 §3.3, Zeile P9a. In `main.js` nur sichtbare Texte, ARIA-Texte und die Dateinamen-Slugs (Z. 782, 789); in `ext/layers/index.js` nur die `TOGGLES`-Texte.
- Kein npm, kein Build-Schritt; `i18n.js` darf beim Import nicht auf `document` zugreifen (Node-Test).
- Schlüssel flach (`"topbar.population"`), jeder Schlüssel in genau einer Wörterbuchdatei.
- Begriffe „Bundesland“, „Kreis“, „Metropolregion“ nie fest im Text, sondern über `term()` (Profilwechsel nach Europa = andere Begriffe).
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)` und `node --test web/tests/` → `# fail 0`.

## Review Focus

1. `Intl` setzt in `de-DE` vor `%` und `€` ein geschütztes Leerzeichen (U+00A0); Tests und Vergleiche müssen das berücksichtigen.
2. `compact` für kleine Zahlen (< 1000) und negative Werte darf kein „Tsd.“-Kauderwelsch erzeugen; `null`/`NaN` → „–“ wie bisher.
3. Suche: „Gießen“ muss „Giessen“ und „Gießen“ finden; „Köln“ auch „Koln“; nichts darf zu Leerzeichen zerfallen.
4. Fehlt `world.profile` (alte Daten), nutzt `term()` die Standardbegriffe aus 00 §5.1.2 – die App darf nicht brechen.
5. Share-Karte: Landesname „DEUTSCHLAND“ statt „UNITED STATES“ (`share.js:118`), Credits nennen Eurostat, GISCO, Destatis, BNetzA statt US-Behörden (`share.js:28`).

---

### Task 1: `i18n.js` und Wörterbücher

**Files:** Create `web/js/i18n.js`, `web/js/i18n/de.js`, `web/js/i18n/de_ui.js` (`export default {};`), `web/tests/format.test.mjs`

**Interfaces:**
- Produces (00 §5.12): `LANG`, `t(key, vars)`, `setTerms(terms)`, `term(key)`, `nf`, `nfCompact`, `nfEur`, `fix(v, d)`; zusätzlich `applyDom(root)` – füllt `[data-i18n]` (Text), `[data-i18n-title]`, `[data-i18n-aria-label]`, `[data-i18n-placeholder]`.

- [ ] **Step 1: Failing tests** in `web/tests/format.test.mjs` (`node:test`, `node:assert`):
  ```js
  test("t", () => { assert.equal(t("nope.key"), "nope.key"); assert.equal(t("test.hello", { name: "Ulm" }), "Hallo Ulm"); });
  test("terms default and set", () => { assert.equal(term("l1"), "Bundesland"); setTerms({ l1: "Region" }); assert.equal(term("l1"), "Region"); setTerms(null); assert.equal(term("l1"), "Bundesland"); });
  test("fix", () => { assert.equal(fix(3.14159, 2), "3,14"); });
  ```
  (`"test.hello": "Hallo {name}"` steht in `de.js`.)
- [ ] **Step 2:** `node --test web/tests/` → FAIL (Modul fehlt).
- [ ] **Step 3:** Implementieren. Standardbegriffe = 00 §5.1.2.
- [ ] **Step 4:** PASS. Commit `feat(web): Textschicht i18n.js`.

### Task 2: `format.js` deutsch

**Files:** Modify `web/js/format.js:1–24`; Test `web/tests/format.test.mjs`

- [ ] **Step 1: Failing tests** (Leerzeichen normalisiert: `s.replace(/ | /g, " ")`):
  ```js
  test("format de", () => {
    assert.equal(n(compact(1234567)), "1,2 Mio."); assert.equal(n(compact(3.4e9)), "3,4 Mrd.");
    assert.equal(n(money(3.4e9)), "3,4 Mrd. €"); assert.equal(int(1234567), "1.234.567");
    assert.equal(n(pct(0.123)), "12,3 %"); assert.equal(n(yieldValue({ unit: "eur" }, 3.4e9)), "3,4 Mrd. €");
    assert.equal(compact(null), "–"); assert.equal(n(popShort(1234567)), "1,2 Mio.");
  });
  ```
- [ ] **Step 2:** FAIL → umstellen (`dollars` zeigt ganze Euro: „1.234 €“) → PASS.
- [ ] **Step 3:** Commit `feat(web): deutsche Zahlenformate`.

### Task 3: Startseite, Kopf und `main.js`-Texte

**Files:** Modify `web/index.html`, `web/js/main.js` (Texte), `web/js/ext/layers/index.js` (`TOGGLES`-Texte)

- [ ] **Step 1:** `index.html`: `lang="de"`; `<title>` „euciv – Deutschland als Strategiekarte“; jeder sichtbare Text und jedes `title`/`aria-label` mit `data-i18n…`-Schlüssel und deutschem Inhalt in `de.js`; Meta-Beschreibungen deutsch (ohne „United States“, „lower 48“).
- [ ] **Step 2:** `main.js`: nach dem Laden `setTerms(world.profile?.terms)` und `applyDom(document)`; Fehlermeldung (Z. 1273–1279) und alle sichtbaren/ARIA-Texte über `t()`; Slug Z. 782 mit ß → ss; Dateiname Z. 789 `deutschland-…png`.
- [ ] **Step 3:** `ext/layers/index.js` `TOGGLES`: Labels „Straßen“, „Bahn“, „Häfen und Flughäfen“, „Militär“, „Wunder“, „Handelsrouten“; Titel „Autobahnen und Fernstraßen (Natural Earth, als Kartenbild)“, „Haupt- und Nebenstrecken (Natural Earth, als Kartenbild)“, „Seehäfen nach Umschlag (Eurostat), Flughäfen nach Fluggästen (Eurostat)“; die drei abgeschalteten Schalter erhalten nur deutsche Texte (P10a blendet sie aus).
- [ ] **Step 4:** `grep -nE "United States|lower 48|Interstate|U\.S\." web/index.html web/js/main.js web/js/ext/layers/index.js` → keine Treffer.
- [ ] **Step 5:** Commit `feat(web): deutsche Startseite und Kopftexte`.

### Task 4: Suche, Teilen, Hilfe

**Files:** Modify `web/js/app/search.js:5` (und weitere Texte), `web/js/app/share.js` (Z. 28 Credits, Z. 118/122 Landesname, Texte), `web/js/app/help.js`

- [ ] **Step 1: Failing test** in `web/tests/format.test.mjs` für die exportierte (bzw. neu exportierte) `norm()` aus `search.js`:
  ```js
  test("search norm", () => { assert.equal(norm("Gießen"), "giessen"); assert.equal(norm("Köln"), "koln"); assert.equal(norm("Halle (Saale)"), "halle saale"); });
  ```
  Lässt sich `search.js` nicht ohne DOM importieren, `norm` in ein eigenes kleines Modul `web/js/app/norm.js` auslagern (dann in die Dateiliste des Berichts aufnehmen).
- [ ] **Step 2:** FAIL → ß → ss vor dem Entfernen der Diakritika → PASS.
- [ ] **Step 3:** Share: Credits als fester Text „Daten: Eurostat, GISCO, Destatis, BNetzA, ESA, NOAA, Natural Earth – Einzelnachweise im Almanach“; Landesname über `term("nation")` in Großbuchstaben. Hilfe-Texte deutsch.
- [ ] **Step 4:** Commit `feat(web): Suche mit ß, deutsche Share- und Hilfetexte`.

### Task 5: Sichtprüfung

- [ ] **Step 1:** Screenshot nach 00 §1.1, Port 8779, Hash leer → `docs/abnahme/a1/P9a-start.png`. Erkennbar: deutsche Kopfzeile mit Zahlen im deutschen Format (z. B. „Mio.“, Dezimalkomma), deutsche Menütexte. Bild öffnen und beschreiben; Konsolenlog ohne Fehler.
- [ ] **Step 2:** Commit `docs(abnahme): P9a Startansicht`.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| Formate deutsch | `node --test web/tests/` → `# fail 0` (Abnahmebefehl P9a) |
| keine US-Begriffe in Kopf/Startseite | leere Ausgabe Task 3 Step 4 |
| Suche findet ß-Namen | `search norm`-Test PASS |
| im Browser deutsch | `docs/abnahme/a1/P9a-start.png` + Beschreibung |

## Selbstprüfung

- Entwurf §6.12 Textschicht: `i18n.js` mit `t()`, `TERMS` aus `profile.terms`, `Intl.NumberFormat("de-DE")`, `format.js`, `unit === "eur"`, `index.html` `lang="de"`/`data-i18n`, Suche ß, Share `:7/:28/:118`, Dateiname `main.js:789` → Tasks 1–4. `share.js:7` hat P0 erledigt.
- Kern-UI-Panels (`ui/*`) und Ertragsbericht sind P9b; `ext/layers/{improvements,tips,model}.js` sind P7 (00 §8 Punkt 10).
