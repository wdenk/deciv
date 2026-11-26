// Zahlenformate (de-DE). Zwischen Zahl und Einheit steht ein geschütztes Leerzeichen (U+00A0).
import { nf, fix } from "./i18n.js";

const missing = (n) => n == null || Number.isNaN(n);
const NB = " ";
const UNITS = [[1e12, "Bio."], [1e9, "Mrd."], [1e6, "Mio."], [1e3, "Tsd."]];

// Stellen wie im Original: eine Nachkommastelle, ab dem Hundertfachen der Einheit keine; Billionen zwei.
const digits = (a, i) => (i === 0 ? (a >= 1e13 ? 1 : 2) : a >= UNITS[i][0] * 100 ? 0 : 1);

export function compact(n) {
  if (missing(n)) return "–";
  const a = Math.abs(n);
  const sign = n < 0 && Math.round(a) > 0 ? "-" : "";
  // 999,6 rundet auf 1.000: dann schon in Tausend ("1 Tsd."), wie 999.600 → "1,0 Mio." unten.
  let i = UNITS.findIndex(([u]) => a >= u || Math.round(a) >= u);
  if (i < 0) return sign + nf.format(Math.round(a));
  // 999.600 als "1000 Tsd." wäre falsch: dann in die nächste Einheit wechseln ("1,0 Mio.").
  if (i > 0 && Number((a / UNITS[i][0]).toFixed(digits(a, i))) >= 1000) i -= 1;
  const d = digits(a, i);
  let s = fix(a / UNITS[i][0], d);
  if (i === 3) s = s.replace(/,0$/, "");
  return `${sign}${s}${NB}${UNITS[i][1]}`;
}

export const money = (n) => (missing(n) ? "–" : compact(n) + NB + "€");
export const dollars = (n) => (missing(n) ? "–" : nf.format(Math.round(n)) + NB + "€");
export const int = (n) => (missing(n) ? "–" : nf.format(Math.round(n)));
export const pct = (x, d = 1) => (missing(x) ? "–" : fix(x * 100, d) + NB + "%");

export function yieldValue(y, v) {
  return y.unit === "eur" ? money(v) : compact(v);
}

export function popShort(n) {
  if (missing(n)) return "–";
  // 999,96 Mio. als "1.000 Mio." wäre falsch: ab da Milliarden, ebenso ab 999,5 Mrd. Billionen.
  if (Math.round(n / 1e9) >= 1000) return fix(n / 1e12, 1) + NB + "Bio.";
  if (Math.round(n / 1e6) >= 1000) return fix(n / 1e9, n >= 9.995e9 ? 0 : 1) + NB + "Mrd.";
  if (n >= 1e7) return fix(Math.round(n / 1e6), 0) + NB + "Mio.";
  if (n >= 1e6 || Math.round(n / 1e3) >= 1000) return fix(n / 1e6, 1) + NB + "Mio.";
  return fix(Math.round(n / 1e3), 0) + NB + "Tsd.";
}

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
