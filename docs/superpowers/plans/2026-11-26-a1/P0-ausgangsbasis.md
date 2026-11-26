# P0 Ausgangsbasis (Rest) – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Das Repository trägt den Namen euciv, nennt seine Herkunft und enthält keine Adresse `karpathy.ai/usaciv` mehr außer im Herkunftshinweis.

**Architecture:** Die Commits 1 (Originalstand) und 2 (docs) existieren bereits (`git log`). Dieses Paket erledigt den Rest von Entwurf §8 P0: Umbenennung, Herkunft, Platzhalter-Adresse `https://example.invalid/euciv/`, `/data` in `.gitignore`.

**Tech Stack:** Git, Texteditor. Kein Produktverhalten ändert sich.

**Spec:** `docs/superpowers/specs/2026-11-26-deutschland-karte-design.md` §3 (Projektform), §8 (P0); Übersicht `docs/superpowers/plans/2026-11-26-a1/00-uebersicht.md` §1, §3.3.

**Paket:** P0 · Branch `a1/P0` · hängt ab von: – · haiku / low

## Global Constraints

- Arbeitsweise nach 00 §1; Commit-Nachrichten enden mit `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; nichts pushen.
- Nur die Dateien aus 00 §3.3, Zeile P0.
- `LICENSE` bleibt unverändert („Copyright (c) 2026 Andrej Karpathy“).
- Platzhalter-Adresse überall: `https://example.invalid/euciv/` (ohne Schema, wo das Original ohne Schema stand: `example.invalid/euciv`).
- Vorher und nachher: `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK` (176 Tests, Stand Commit 2).

## Review Focus

1. Ein Ersetzen in `web/index.html` darf die Meta-Tags nicht zerbrechen (Anführungszeichen, `og:image` bleibt absolute URL).
2. `share.js` nutzt `SITE_URL` in sichtbarem Text der Share-Karte; ohne Schema bleiben, sonst wird die Karte länger.
3. `README.md` Z. 80–86 beschreibt `package`: Dateinamen `euciv.zip`/`euciv-source.zip` müssen zu `package.py` passen.
4. `.gitignore` muss den Symlink `data` erfassen (Muster `/data`), nicht nur `data/raw/`.
5. Kein Treffer `karpathy.ai` außerhalb `docs/` außer dem Herkunftshinweis.

---

### Task 1: Name euciv in Projektdateien

**Files:**
- Modify: `pyproject.toml` (`name = "euciv"`, `description = "Deutschland als Strategiekarte aus echten Daten"`)
- Modify: `pipeline/package.py:1–17` (`NAME = "euciv"`, Docstring: `euciv.zip`, `euciv/`, `euciv-source.zip`)
- Modify: `pipeline/__main__.py:12–13` (nur Docstring: `euciv.zip`, `euciv-source.zip`)
- Modify: `.gitignore` (`usaciv.zip` → `euciv.zip`; neue Zeile `/data`)
- Modify: `uv.lock` (von `uv run` mit dem neuen Namen neu erzeugt; mitcommitten)

- [ ] **Step 1:** Änderungen vornehmen.
- [ ] **Step 2:** `git grep -n "usaciv" -- pyproject.toml pipeline .gitignore` → keine Ausgabe.
- [ ] **Step 3:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK`.
- [ ] **Step 4:** Commit `chore: Projekt heißt euciv`.

### Task 2: Platzhalter-Adressen und Herkunft

**Files:**
- Modify: `web/index.html:6–25` (Titel `euciv — Deutschland als Strategiekarte`, `og:site_name` `euciv`, alle `https://karpathy.ai/usaciv/` → `https://example.invalid/euciv/`, Kommentar Z. 10 entsprechend)
- Modify: `web/js/app/share.js:7–8` (`SITE_URL = "example.invalid/euciv"`, `SITE_FALLBACK = "euciv"`)
- Modify: `web/dev/trailer/storyboard.js:8` (`url: "example.invalid/euciv"`)
- Modify: `README.md` (Z. 1 Titel `# euciv: Deutschland als Strategiekarte aus echten Daten`; Z. 3–4 und 80–86 und 148: Adressen und Dateinamen auf Platzhalter bzw. `euciv`; neuer Abschnitt `## Herkunft` direkt nach Z. 1 mit genau einem Verweis auf das Original)

Der Abschnitt „Herkunft“ lautet (wörtlich):

```markdown
## Herkunft

euciv ist ein Fork von **usaciv** von Andrej Karpathy (https://karpathy.ai/usaciv, MIT-Lizenz, siehe `LICENSE`).
Der unveränderte Originalstand ist der erste Commit dieses Repositorys. Die Anpassung an Deutschland beschreibt
`docs/superpowers/specs/2026-11-26-deutschland-karte-design.md`.
```

- [ ] **Step 1:** Änderungen vornehmen. Der restliche englische README-Text bleibt (P11 schreibt ihn deutsch).
- [ ] **Step 2:** `git grep -n "karpathy.ai" -- . ':!docs'` → genau eine Zeile, `README.md`, im Abschnitt „Herkunft“.
- [ ] **Step 3:** `git grep -n "usaciv" -- web/index.html web/js/app/share.js web/dev/trailer/storyboard.js` → keine Ausgabe.
- [ ] **Step 4:** `uv run python -m unittest discover -s tests 2>&1 | tail -1` → `OK`.
- [ ] **Step 5:** Commit `chore: Herkunft nennen, Adressen durch example.invalid ersetzen`.

## Zu belegende Aussagen

| Aussage | Beleg |
|---|---|
| Name euciv gesetzt | Ausgabe von Task 1 Step 2 (leer) |
| Nur Herkunftshinweis nennt karpathy.ai | Ausgabe von Task 2 Step 2 (eine Zeile) |
| Tests unverändert grün | `tail -1` → `OK` aus Task 2 Step 4 |
| `LICENSE` unverändert | `git diff main -- LICENSE` leer |

## Selbstprüfung

- Entwurf §3 Fundstellen (`README.md:3–4, 84–86`, `web/index.html:10–25`, `share.js:7`, `storyboard.js:8`) sind alle in Task 2 enthalten.
- Keine Datei außerhalb 00 §3.3/P0 wird berührt.
