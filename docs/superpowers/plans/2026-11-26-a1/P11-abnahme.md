# P11 Integration und Abnahme A1 – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** In **einer** Session wird nacheinander belegt: `pipeline all` läuft durch, `check` ohne FAIL, alle Tests grün, die Karte ist im Browser mit den drei Abnahme-Screenshots gesichtet; README, Lizenz und Herkunft stimmen; keine US-Restbegriffe in sichtbaren Texten und Daten.

**Architecture:** Lesend über das ganze Repository, ändernd nur README und kleine Korrekturen (jede einzeln gemeldet). Reihenfolge der Belege nach Entwurf §8.1; alle Ausgaben werden unter `docs/abnahme/a1/` gesichert.

**Tech Stack:** `uv run`, `unittest`, `node --test`, Chrome-Headless (00 §1.1).

**Spec:** Entwurf §3 (Projektform, Lizenz), §6.14 (US-Restbegriffe), §8.1 (Abnahme), §9, §12; Übersicht `00-uebersicht.md` §1, §6, §7.

**Paket:** P11 · Branch `a1/P11` · hängt ab von: allen übrigen Paketen (gemerged) · opus / high · Port 8790

## Global Constraints

- Arbeitsweise nach 00 §1; Commits enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Ändern: `README.md`, `docs/abnahme/a1/*`; Korrekturen an anderen Dateien nur, wenn ein Beleg sonst nicht zu erbringen ist – je Korrektur ein eigener Commit und eine Zeile im Bericht (Datei, Grund, Paket, dem sie gehört hätte).
- `LICENSE` unverändert; README nennt Herkunft (P0-Abschnitt bleibt) und Quellen mit Lizenzstatus (geprüft/nicht geprüft, Entwurf §6.4, R §9.12).
- „geprüft“ nur mit Ausgabe aus **dieser** Session (Entwurf §3, §8.1).
- Ende: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK (skipped=7)`.

## Review Focus

1. `pipeline all` lädt alles neu, wenn der Cache fehlt; vorher `uv run python -m pipeline fetch` mit vorhandenem Cache prüfen, Laufzeit einplanen (MaStR, Zensus, Eurostat).
2. Ein WARN ist kein FAIL – aber jede WARN-Zeile im Bericht auflisten und begründen (z. B. NUTS-2-Linsen-Nullanteile).
3. US-Restbegriffe stecken auch in Almanach-Texten (`sources.json` nur aktive Quellen) und Tooltips – Suche über `web/data` **und** sichtbare JS-Texte.
4. Die drei Screenshots müssen das Verlangte zeigen (Deutschland gesamt; Großstadtregion im Nahzoom mit Bannern und Erträgen; Linse mit Legende) – sonst ist A1 nicht abgenommen.
5. Offene Punkte aus den Paketberichten (Profilvorschläge P7/P8b, „nicht belegt“-Zeilen, M2-Rückfall Windkraft) gehören in den Abschlussbericht, nicht stillschweigend weg.

---

### Task 1: README deutsch

**Files:** Modify `README.md`

- [ ] **Step 1:** README auf Deutsch: Was euciv ist (A1 Deutschland), Schnellstart (`uv run python -m pipeline all`, `serve`), Aufbau (source → interim → builder → web/data, Profil `de`), Quellen-Tabelle (alle aktiven Quellen aus `uv run python -m pipeline list` mit Herausgeber, Verwendung, Lizenzstatus), „Die Karte ehrlich lesen“ (Arbeitsort vs. Wohnort, NUTS-2-Linsen, SV-Beschäftigte, Kraftwerksstand), Herkunft (Abschnitt aus P0 unverändert), Lizenz MIT mit Verweis auf `LICENSE`.
- [ ] **Step 2:** `git grep -n "karpathy.ai" -- . ':!docs'` → genau die Herkunftszeile; `head -1 LICENSE` und `git diff main -- LICENSE` (leer).
- [ ] **Step 3:** Commit `docs: README deutsch mit Quellen und Herkunft`.

### Task 2: Abnahme in einer Session (Entwurf §8.1)

Alle Schritte nacheinander in derselben Session; Ausgaben nach `docs/abnahme/a1/`.

- [ ] **Step 1:** `uv run python -m pipeline all > docs/abnahme/a1/pipeline-all.log 2>&1; echo "exit=$?" | tee docs/abnahme/a1/pipeline-all.exit` → `exit=0`.
- [ ] **Step 2:** `uv run python -m pipeline check > docs/abnahme/a1/check.log 2>&1; tail -1 docs/abnahme/a1/check.log` → `check: <n> pass, <m> warn, 0 fail`.
- [ ] **Step 3:** `uv run python -m unittest discover -s tests > docs/abnahme/a1/tests.log 2>&1; tail -1 docs/abnahme/a1/tests.log` → `OK (skipped=7)`; `node --test web/tests/ > docs/abnahme/a1/node-tests.log 2>&1; grep "# fail" docs/abnahme/a1/node-tests.log` → `# fail 0`.
- [ ] **Step 4:** Server nach 00 §1.1 (Port 8790) und drei Screenshots:
  - `docs/abnahme/a1/A1-deutschland.png` – Startansicht, ganz Deutschland mit Ländern, Bannern, Nachbarländern.
  - `docs/abnahme/a1/A1-grossstadt.png` – `#city=DE001MC&at=<Berlin>,4` (oder Rhein-Ruhr `DE038M`): Nahzoom mit Bannern und Ertragsanzeige.
  - `docs/abnahme/a1/A1-linse.png` – `#lens=density` oder `#lens=rent`: Linse mit Legende inkl. Auflösungsangabe.
  Jedes Bild öffnen und beschreiben; Konsolenlogs nach `docs/abnahme/a1/A1-*.log`, ohne Fehler.
- [ ] **Step 5:** Commit `docs(abnahme): A1 Belege` (Logs, PNGs).

### Task 3: US-Restbegriffe

- [ ] **Step 1:** `grep -c "US-Restbegriffe" docs/abnahme/a1/check.log` und die zugehörigen Zeilen → keine WARN (oder jede begründet).
- [ ] **Step 2:** Sichtbare Web-Texte: `grep -rnE "\b(county|counties|Interstate|ACS|BEA|CBSA|FIPS|lower 48|United States|U\.S\.)\b" web/index.html web/js/{main,world,format,i18n}.js web/js/ui web/js/app web/js/i18n web/js/ext/layers` → Liste; Treffer in Kommentaren, Feldnamen (`.fips`, `.cbsa`, `.county`) und abgeschalteten Modulen sind zulässig, sichtbarer Text nicht.
- [ ] **Step 3:** `uv run python -c "import json;d=json.load(open('web/data/sources.json'));print(sorted(s['id'] for s in d))"` → nur aktive Quellen (keine aus 00 §5.1.1).
- [ ] **Step 4:** Korrekturen (falls nötig) je eigener Commit; danach Task 2 Step 2–3 erneut ausführen und die neuen Ausgaben sichern.

### Task 4: Abschlussbericht

- [ ] **Step 1:** Bericht an den Orchestrator: die Belege aus Task 2/3 mit Dateinamen; Zahlen (Zellen, Länder, Kreise, Städte = Metros + Kreisbanner, Linsen, Kraftwerke, Häfen, Flughäfen); WARN-Liste mit Begründung; offene Punkte aus allen Paketberichten; Stand der Machbarkeitsversuche (M1–M3) und ihre Folgen; Lizenzprüfung vor Veröffentlichung offen (Entwurf §6.4).

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| `pipeline all` läuft durch | `pipeline-all.log`, `exit=0` |
| check ohne FAIL | letzte Zeile `check.log` |
| alle Tests grün | `tests.log` (`OK (skipped=7)`), `node-tests.log` (`# fail 0`) |
| Karte gesichtet | drei PNGs + Beschreibungen + Logs |
| keine US-Restbegriffe | Ausgaben Task 3 |
| README, Lizenz, Herkunft | Ausgabe Task 1 Step 2 |

## Selbstprüfung

- Entwurf §8.1 Punkte 1–4 → Task 2 in Reihenfolge; §6.14 US-Restbegriffe → Task 3; §3 Lizenz/Herkunft, README deutsch mit Quellentabelle (§8 P11) → Task 1.
