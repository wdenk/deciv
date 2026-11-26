// Textschicht: Wörterbuch (t), Begriffe aus dem Profil (term) und deutsche Zahlenformate.
// Darf beim Import nicht auf `document` zugreifen (läuft auch unter node --test).
import core from "./i18n/de.js";
import ui from "./i18n/de_ui.js";

export const LANG = "de";

const DICT = {};
for (const part of [core, ui]) {
  for (const [k, v] of Object.entries(part)) {
    if (k in DICT) throw new Error(`i18n: Schlüssel "${k}" steht in mehr als einer Wörterbuchdatei`);
    DICT[k] = v;
  }
}

export function t(key, vars = {}) {
  const s = key in DICT ? DICT[key] : key;
  // {name} nimmt zuerst vars, dann die Profilbegriffe ({l1s}, {l3}, {metro}, …).
  return s.replace(/\{(\w+)\}/g, (m, name) => (name in vars ? String(vars[name]) : name in terms ? terms[name] : m));
}

const DEFAULT_TERMS = {
  l1: "Bundesland", l1s: "Bundesländer", l3: "Kreis", l3s: "Kreise",
  metro: "Metropolregion", metros: "Metropolregionen", nation: "Deutschland", code: "NUTS",
};
let terms = DEFAULT_TERMS;

export function setTerms(next) {
  terms = next && typeof next === "object" ? { ...DEFAULT_TERMS, ...next } : DEFAULT_TERMS;
}

export const term = (key) => terms[key] ?? key;

export const nf = new Intl.NumberFormat("de-DE");
export const nfCompact = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 1 });
export const nfEur = new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });

export function fix(v, d) {
  if (v == null || Number.isNaN(v)) return "–";
  return new Intl.NumberFormat("de-DE", { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
}

/** Füllt data-i18n (Text), data-i18n-title, data-i18n-aria-label und data-i18n-placeholder unterhalb von root. */
export function applyDom(root) {
  for (const [attr, apply] of [
    ["data-i18n", (el, s) => (el.textContent = s)],
    ["data-i18n-title", (el, s) => el.setAttribute("title", s)],
    ["data-i18n-aria-label", (el, s) => el.setAttribute("aria-label", s)],
    ["data-i18n-placeholder", (el, s) => el.setAttribute("placeholder", s)],
  ]) {
    for (const el of root.querySelectorAll(`[${attr}]`)) apply(el, t(el.getAttribute(attr)));
  }
}
