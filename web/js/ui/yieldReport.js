// Berichte unter den Bundeswerten der Kopfleiste: ein Klick auf einen Wert (Einwohner, ein Ertrag) öffnet ein
// Dropdown mit Definition, Zusammensetzung und Ranglisten der Länder sowie der Städte und Kreise.
//
// Die erste Hälfte ist reine Datenlogik (statDefs, buildReport): einfache Objekte aus nation.json, states.json,
// cities.json und lenses.json, ohne DOM, damit sie sich in der Konsole (`window.__app.reports`) und in node prüfen lässt.
// Die zweite Hälfte rendert.
//
// Wichtig für die Daten von A1: Wissenschaft und Kultur gibt es nur für Länder und Bund (für Städte und Kreise null);
// sv_employed / sv_jobs sind immer null und erscheinen nie als Zahl, solange sie fehlen. Fehlendes bleibt „–“, nie 0.
import { compact, dollars, esc, int, money, pct } from "../format.js";
import { fix, t, term } from "../i18n.js";
import { hasIcon } from "../icons.js";
import { icon, glyph } from "./icon.js";
import { districtIcon, signedPct, STATE_ONLY, cityKind } from "./infoPanel.js";
import { lensTexts } from "./lenses.js";

export { signedPct };

const NB = " ";
export const METRO_MIN = 250000; // Städte und Kreise in Wachstums-, Spezialisierungs- und Je-Einwohner-Rangfolgen
export const BIG_METRO_MIN = 500000; // … in den Arbeitslosenrangfolgen
const TOP = 8;
const GDP_ROWS = 8; // Wirtschaftszweige vor „Alle zeigen“
// Verwandte Kartenlinse zu einem Bericht (nur wenn lenses.json sie führt). Das sind verwandte Größen, nicht die
// Summe des Berichts; der Knopf sagt das.
const LENS_FOR = { population: "density", gold: "gdp_per_capita", food: "cropland", science: "tertiary", unemployment: "poverty" };
// Das Beraterfenster (ext/advisors), das einen Bericht vertieft. Die Knöpfe erscheinen nur, wenn die Erweiterung
// installiert ist (in Profil `de` ist sie abgeschaltet).
const ADVISOR_FOR = {
  population: [{ id: "people", label: "adv.people" }],
  gold: [{ id: "economy", label: "adv.economy" }],
  food: [{ id: "land", label: "adv.land" }, { id: "economy", label: "adv.economy.farming", industry: "agriculture" }],
  production: [{ id: "economy", label: "adv.economy.manufacturing", industry: "manufacturing" }, { id: "energy", label: "adv.energy" }],
  science: [{ id: "knowledge", label: "adv.knowledge" }],
  unemployment: [{ id: "prosperity", label: "adv.prosperity" }],
};
const advisorApp = () => (typeof window !== "undefined" && window.__app?.hasMode?.("advisor") ? window.__app : null);

const fin = Number.isFinite;
const ratio = (a, b) => (fin(a) && fin(b) && b > 0 ? a / b : null);

// Anzahlen mit drei gültigen Stellen (Ranglisten: 1,12 Mio. gegen 1,11 Mio. statt zweimal 1,1 Mio.).
export function count3(n) {
  if (!fin(n)) return "–";
  const a = Math.abs(n);
  const sig = (d, unit) => `${fix(n / d, a / d >= 100 ? 0 : a / d >= 10 ? 1 : 2)}${NB}${unit}`;
  if (a >= 1e12) return sig(1e12, "Bio.");
  if (a >= 1e9) return sig(1e9, "Mrd.");
  if (a >= 1e6) return sig(1e6, "Mio.");
  if (a >= 1e4) return sig(1e3, "Tsd.");
  return int(n);
}

// Formatiert den Wert einer Kennzahl („eur“ → Euro, „rate“ → Prozent, sonst kompakte Anzahl).
export function fmtStat(def, v) {
  if (!fin(v)) return "–";
  if (def.unit === "eur") return money(v);
  if (def.unit === "rate") return pct(v);
  return compact(v);
}

// Jede Kennzahl der Kopfleiste in Anzeigereihenfolge: Einwohner, die Erträge aus nation.json, Arbeitslosenquote.
// Die Arbeitslosenquote fehlt in A1 für den Bund (null); eine Kennzahl ohne Wert bekommt keinen Knopf.
export function statDefs(nation) {
  const n = nation?.nation || {};
  const yields = (nation?.yields || []).map((y) => ({
    key: y.key,
    label: y.label,
    name: y.key === "gold" ? `${y.label} (${t("yield.gold.short")})` : y.label,
    color: y.color,
    yield: y,
    unit: y.unit,
    description: y.description || "",
    source: y.key === "gold" ? nation.gdp_vintage || nation.vintage || "" : nation.vintage || "",
    value: y.key === "gold" ? n.gdp ?? n.yields?.gold ?? null : n.yields?.[y.key] ?? null,
  }));
  const defs = [
    {
      key: "population", label: t("stat.population"), name: t("stat.population"), color: "#e8dcc0", iconId: "pop", emoji: "👥", unit: "people",
      description: t("stat.population.desc", { y: nation?.year ?? "" }), source: nation?.vintage || "", value: n.population ?? null,
    },
    ...yields,
  ];
  if (fin(n.unemployment)) {
    defs.push({
      key: "unemployment", label: t("stat.unemployment"), name: t("stat.unemployment"), color: "#e8dcc0", iconId: "unemployment", emoji: "😐",
      unit: "rate", description: t("stat.unemployment.desc"), source: nation?.vintage || "", value: n.unemployment,
    });
  }
  return defs;
}

const industryLabel = (nation, k, gdp = false) => {
  const full = (gdp ? nation.gdp_industries?.[k] : null) || nation.industries?.[k] || k;
  return { label: full.replace(/\s*\(.*\)\s*$/, ""), full };
};
const industryIcon = (k) => districtIcon(k).id;

// Die Gebiete der Ranglisten: Länder (Index in states.json = world.json states) sowie Städte und Kreise (alle Einträge
// aus cities.json: Metropolregionen und Kreisbanner, wie die Ränge in cities.json).
function areas(states, cities) {
  const st = (Array.isArray(states) ? states : [])
    .map((o, i) => (o ? { kind: "state", ref: i, name: o.name || o.abbr || "?", sub: o.abbr || "", o } : null))
    .filter(Boolean);
  const places = (Array.isArray(cities) ? cities : [])
    .filter(Boolean)
    .map((c) => ({ kind: "city", ref: c.id, name: c.name, sub: [t(`kind.short.${cityKind(c)}`), (c.states || []).join("–")].filter(Boolean).join(" · "), o: c }));
  return { st, places };
}

// Die obersten TOP Zeilen nach valueOf(o); null-Werte entfallen. opts: {asc, min (Einwohner), fmt, exact (Volltext für den
// Tooltip der Zeile), subOf}
function rank(list, valueOf, { asc = false, min = 0, fmt = count3, exact = int, subOf = null } = {}) {
  return list
    .filter((r) => !min || (r.o.population ?? 0) >= min)
    .map((r) => ({ r, v: valueOf(r.o) }))
    .filter((x) => fin(x.v))
    .sort((a, b) => (asc ? a.v - b.v : b.v - a.v))
    .slice(0, TOP)
    .map(({ r, v }, i) => ({ rank: i + 1, kind: r.kind, ref: r.ref, name: r.name, sub: subOf ? subOf(r.o) : r.sub, value: v, text: fmt(v), exact: exact ? exact(v) : "" }));
}

// Sortiertes [{r, v}] jedes Gebiets mit Wert (für Extreme und Mediane).
function sorted(list, valueOf, min = 0) {
  return list
    .filter((r) => !min || (r.o.population ?? 0) >= min)
    .map((r) => ({ r, v: valueOf(r.o) }))
    .filter((x) => fin(x.v))
    .sort((a, b) => b.v - a.v);
}

/**
 * Der Bericht zu einer Kennzahl als einfache Daten:
 * {key, def, total, totalText, context: [str], definition, source,
 *  breakdown: {title, note, groups: [{title, rows: [{label, full, iconId, emoji, value, text, sub, tone, strong}]}],
 *              collapseAfter} | null,
 *  boards: {note, citiesNote, modes: [{id, label, hint, states: [row], cities: [row]}]},   row: {rank, kind, ref, name, sub, value, text}
 *  lens: {id, name} | null}
 * citiesNote: Erklärung, warum die Städte-Rangliste leer ist (Wissenschaft/Kultur: nur Länder und Bund).
 */
export function buildReport(key, { nation, states, cities, lenses } = {}) {
  const def = statDefs(nation).find((d) => d.key === key);
  if (!def) return null;
  const n = nation.nation || {};
  const { st, places } = areas(states, cities);
  const fmt = (v) => fmtStat(def, v);
  const rep = {
    key, def, total: def.value, totalText: fmt(def.value), context: [], definition: def.description, source: def.source,
    breakdown: null, boards: { note: "", citiesNote: "", modes: [] }, lens: null, scope: { label: term("l1s") },
  };
  const lensId = LENS_FOR[key];
  const lens = lensId && Array.isArray(lenses) ? lenses.find((l) => l.id === lensId) : null;
  if (lens) rep.lens = { id: lens.id, name: lens.name || lens.id, unit: lens.unit || "", year: lensTexts(lens).year, stand: lensTexts(lens).stand };

  if (key === "population") reportPopulation(rep, n, st, places);
  else if (key === "unemployment") reportUnemployment(rep, n, st, places);
  else if (def.unit === "eur") reportGold(rep, nation, n, st, places);
  else reportJobs(rep, def, nation, n, st, places);
  // Ranglisten ohne jede Zeile (z. B. „am schnellsten wachsend“, solange es keine Wachstumsdaten gibt) entfallen.
  rep.boards.modes = rep.boards.modes.filter((m) => m.states.length || m.cities.length);
  return rep;
}

function reportPopulation(rep, n, st, places) {
  const yrs = Array.isArray(n.growth_years) && n.growth_years.length === 2 ? n.growth_years : null;
  const since = yrs ? ` ${t("growth.since", { y: yrs[0] })}` : "";
  if (fin(n.growth)) rep.context.push(`${signedPct(n.growth)}${since}`);
  const emp = ratio(n.employed, n.population);
  if (emp != null) rep.context.push(t("rep.pop.employed", { n: compact(n.employed), p: pct(emp) }));

  const g = (o) => o.growth;
  const row = (x) => ({
    label: x.r.name, sub: x.r.kind === "city" ? x.r.sub : "", value: x.v, text: signedPct(x.v), tone: x.v >= 0 ? "good" : "bad",
  });
  const groups = [];
  if (fin(n.growth)) groups.push({ rows: [{ label: term("nation"), value: n.growth, text: signedPct(n.growth), tone: n.growth >= 0 ? "good" : "bad", strong: true }] });
  const extremes = (list, what) => {
    if (list.length < 2) return;
    const k = Math.min(3, Math.floor(list.length / 2));
    const top = list.slice(0, k), bottom = list.slice(-k).reverse();
    groups.push({ title: t("rep.pop.fastest", { what }), rows: top.map(row) });
    groups.push({ title: bottom.every((x) => x.v < 0) ? t("rep.pop.shrinking", { what }) : t("rep.pop.slowest", { what }), rows: bottom.map(row) });
  };
  extremes(sorted(st, g), term("l1s"));
  extremes(sorted(places, g, METRO_MIN), t("rep.places.min", { min: compact(METRO_MIN) }));
  if (groups.length) rep.breakdown = { title: yrs ? t("rep.pop.change.years", { a: yrs[0], b: yrs[1] }) : t("rep.pop.change"), note: "", groups };

  const sg = { fmt: signedPct, exact: (v) => signedPct(v, 2) };
  rep.boards.modes = [
    { id: "abs", label: t("rep.mode.largest"), states: rank(st, (o) => o.population), cities: rank(places, (o) => o.population) },
    {
      id: "rel", label: t("rep.mode.growing"), hint: t("rep.pop.hint", { min: compact(METRO_MIN) }),
      states: rank(st, g, sg), cities: rank(places, g, { ...sg, min: METRO_MIN }),
    },
  ];
}

function reportUnemployment(rep, n, st, places) {
  const u = (o) => o.unemployment;
  if (fin(n.unemployment) && n.unemployment > 0) rep.context.push(t("rep.unemp.oneIn", { n: int(Math.round(1 / n.unemployment)) }));
  const ss = sorted(st, u);
  if (ss.length >= 2) rep.context.push(t("rep.unemp.range", { what: rep.scope.label, a: pct(ss.at(-1).v), b: pct(ss[0].v) }));

  const tone = (v) => (!fin(n.unemployment) || Math.abs(v / n.unemployment - 1) < 0.03 ? null : v > n.unemployment ? "bad" : "good");
  const row = (label, x) => ({ label: `${label}: ${x.r.name}`, sub: x.r.kind === "city" ? x.r.sub : "", value: x.v, text: pct(x.v), tone: tone(x.v) });
  const spread = (list) => (list.length >= 3 ? [row(t("rep.highest"), list[0]), row(t("rep.median"), list[Math.floor(list.length / 2)]), row(t("rep.lowest"), list.at(-1))] : []);
  const groups = [];
  if (fin(n.unemployment)) groups.push({ rows: [{ label: term("nation"), value: n.unemployment, text: pct(n.unemployment), strong: true }] });
  const sRows = spread(ss), mRows = spread(sorted(places, u, BIG_METRO_MIN));
  if (sRows.length) groups.push({ title: rep.scope.label, rows: sRows });
  if (mRows.length) groups.push({ title: t("rep.unemp.large", { min: compact(BIG_METRO_MIN) }), rows: mRows });
  if (groups.length) rep.breakdown = { title: t("rep.spread"), note: "", groups };

  const hint = t("rep.places.hint", { min: compact(BIG_METRO_MIN) });
  const o = { fmt: pct, exact: (v) => pct(v, 2) };
  rep.boards.modes = [
    { id: "abs", label: t("rep.mode.highest"), hint, states: rank(st, u, o), cities: rank(places, u, { ...o, min: BIG_METRO_MIN }) },
    { id: "rel", label: t("rep.mode.lowest"), hint, states: rank(st, u, { ...o, asc: true }), cities: rank(places, u, { ...o, asc: true, min: BIG_METRO_MIN }) },
  ];
}

// Jahr(e) der Wirtschaftszahlen (Erwerbstätige employment_year, BIP gdp_year) aus nation.json: „2023“ oder „2023/2024“; "" ohne Jahr.
export const economyYears = (nation) =>
  [...new Set([nation?.nation?.employment_year, nation?.nation?.gdp_year].filter((y) => y != null))].sort().join("/");

// Eurostat kennzeichnet Erwerbstätige und BIP des Wirtschaftsjahrs als vorläufig; die Pipeline verwirft das Kennzeichen
// noch (Schlussreview I5), die Karte kann es nicht je Wert zeigen. Der Hinweis steht deshalb im Bericht.
const provisionalNote = (nation) => {
  const y = economyYears(nation);
  return y ? t("rep.provisional", { y }) : "";
};

function reportGold(rep, nation, n, st, places) {
  const gdp = (o) => o.gdp ?? o.yields?.gold ?? null;
  const pp = ratio(rep.total, n.population);
  // BIP und Bevölkerung können aus verschiedenen Jahren stammen (Eurostat-BIP hinkt der Bevölkerung hinterher): sagen, welche.
  const popYear = fin(nation.year) ? nation.year : null;
  const years = n.gdp_year && popYear && n.gdp_year !== popYear ? t("rep.gold.years", { g: n.gdp_year, p: popYear }) : t("rep.gold.years.same");
  if (pp != null) rep.context.push(t("rep.gold.perperson", { v: money(pp), years }));
  if (n.gdp_year) rep.context.push(t("rep.gold.year", { y: n.gdp_year }));
  if (provisionalNote(nation)) rep.context.push(provisionalNote(nation));

  const rows = Object.entries(n.gdp_by_industry || {})
    .filter(([, v]) => fin(v))
    .sort((a, b) => b[1] - a[1])
    .map(([k, v]) => {
      const { label, full } = industryLabel(nation, k, true);
      const s = ratio(v, rep.total);
      return { label, full, iconId: industryIcon(k), emoji: districtIcon(k).emoji, value: v, text: money(v), sub: s != null ? pct(s) : "" };
    });
  if (rows.length) rep.breakdown = { title: t("rep.gold.byindustry"), groups: [{ rows }], collapseAfter: GDP_ROWS };

  const perPerson = (o) => ratio(gdp(o), o.population);
  const m = { fmt: money, exact: dollars };
  rep.boards.modes = [
    { id: "abs", label: t("rep.mode.gdp"), states: rank(st, gdp, m), cities: rank(places, gdp, m) },
    {
      id: "rel", label: t("rep.mode.perperson"), hint: `${years}; ${t("rep.places.hint", { min: compact(METRO_MIN) })} ${t("rep.gold.commuter")}`,
      states: rank(st, perPerson, m), cities: rank(places, perPerson, { ...m, min: METRO_MIN }),
    },
  ];
}

// Beschriftung der BA-Gruppen J, M, R (nur falls sv_jobs je gefüllt wird; in A1 immer null).
const SV_LABEL = { J: "sv.J", M: "sv.M", R: "sv.R" };
const SV_OF = { science: ["J", "M"], culture: ["R"] };

function reportJobs(rep, def, nation, n, st, places) {
  const key = def.key;
  const stateOnly = STATE_ONLY.has(key);
  // Anteile teilen durch die Erwerbstätigen (Eurostat, Arbeitsort), auch bei Wissenschaft und Kultur: DATA_CONTRACTS
  // (nation.json). sv_employed bleibt unbenutzt, solange es null ist, und es wird nie durch null geteilt.
  const nShare = ratio(rep.total, n.employed);
  if (nShare != null) rep.context.push(t("rep.jobs.share", { p: pct(nShare), n: compact(n.employed) }));
  const per1k = ratio(rep.total, n.population);
  if (per1k != null) rep.context.push(t("rep.jobs.per1k", { n: int(Math.round(per1k * 1000)) }));
  if (provisionalNote(nation)) rep.context.push(provisionalNote(nation));
  if (stateOnly) rep.boards.citiesNote = t("rep.stateonly.cities");

  const inds = Array.isArray(def.yield?.industries) ? def.yield.industries : [];
  const derived = new Set(n.derived || []);
  const rows = inds
    .map((k) => {
      const v = n.jobs?.[k];
      if (!fin(v)) return null;
      const { label, full } = industryLabel(nation, k);
      const s = ratio(v, n.employed);
      const sub = [s != null ? t("rep.jobs.ofall", { p: pct(s) }) : "", derived.has(k) ? t("ind.derived") : ""].filter(Boolean).join(" · ");
      return { label, full, iconId: industryIcon(k), emoji: districtIcon(k).emoji, value: v, text: compact(v), sub };
    })
    .filter(Boolean)
    .sort((a, b) => b.value - a.value);
  if (rows.length) rep.breakdown = { title: t("rep.jobs.byindustry"), note: t("rep.jobs.note"), groups: [{ rows }] };
  else if (stateOnly && n.sv_jobs && fin(n.sv_employed) && n.sv_employed > 0) {
    // Aufschlüsselung aus der BA-Statistik (nur wenn die Quelle einmal angeschlossen ist).
    const svRows = (SV_OF[key] || []).filter((k) => fin(n.sv_jobs[k])).map((k) => ({
      label: t(SV_LABEL[k]), value: n.sv_jobs[k], text: compact(n.sv_jobs[k]), sub: t("rep.sv.ofall", { p: pct(n.sv_jobs[k] / n.sv_employed) }),
    }));
    if (svRows.length) rep.breakdown = { title: t("rep.sv.title"), note: t("rep.sv.note"), groups: [{ rows: svRows }] };
  }

  const y = (o) => o.yields?.[key];
  const lq = (o) => (nShare ? ratio(ratio(y(o), o.employed), nShare) : null);
  const shareSub = (o) => {
    const s = ratio(y(o), o.employed);
    return s != null ? t("rep.jobs.ofjobs", { p: pct(s) }) : "";
  };
  const fmtLq = (v) => `×${fix(v, 2)}`;
  const exactLq = (v) => `×${fix(v, 3)}`;
  rep.boards.modes = [
    { id: "abs", label: t("rep.mode.mostworkers"), states: rank(st, y), cities: rank(places, y) },
    {
      id: "rel", label: t("rep.mode.special"),
      hint: t("rep.special.hint", { label: def.label, p: pct(nShare), min: compact(METRO_MIN) }),
      states: rank(st, lq, { fmt: fmtLq, exact: exactLq, subOf: shareSub }), cities: rank(places, lq, { fmt: fmtLq, exact: exactLq, subOf: shareSub, min: METRO_MIN }),
    },
  ];
}

// ---------------------------------------------------------------------------------------------------------------
// DOM

const defIcon = (def, size) => (def.yield ? glyph(def.yield, size) : icon(def.iconId, def.emoji, { size }));

function barsHtml(bd, expanded) {
  const all = bd.groups.flatMap((g) => g.rows);
  const max = Math.max(0, ...all.map((r) => Math.abs(r.value)));
  let shown = 0;
  const limit = bd.collapseAfter && !expanded ? bd.collapseAfter : Infinity;
  const groups = bd.groups
    .map((g) => {
      const rows = g.rows
        .filter(() => shown++ < limit)
        .map((r) => {
          const w = max > 0 ? (Math.abs(r.value) / max) * 100 : 0;
          const ic = r.iconId || r.emoji ? `<span class="yr-bic" aria-hidden="true">${icon(r.iconId, r.emoji, { size: 15 })}</span>` : "";
          const tip = [r.full || r.label, r.sub, r.text].filter(Boolean).join(" · ");
          return `<div class="yr-bar${r.strong ? " strong" : ""}${ic ? "" : " noic"}" title="${esc(tip)}">
            ${ic}<span class="yr-bl">${esc(r.label)}${r.sub ? ` <span class="muted">${esc(r.sub)}</span>` : ""}</span>
            <span class="yr-bv${r.tone ? " " + r.tone : ""}">${esc(r.text)}</span>
            <span class="yr-track"><i class="${r.tone || ""}" style="width:${w.toFixed(1)}%"></i></span></div>`;
        })
        .join("");
      if (!rows) return "";
      return `${g.title ? `<h4>${esc(g.title)}</h4>` : ""}${rows}`;
    })
    .join("");
  const more = bd.collapseAfter && all.length > bd.collapseAfter
    ? `<button class="yr-more" data-more aria-expanded="${expanded}">${esc(expanded ? t("rep.fewer") : t("rep.all", { n: all.length }))}</button>` : "";
  return groups + more;
}

function boardHtml(rows, emptyText = "") {
  if (!rows?.length) return `<p class="muted yr-empty">${esc(emptyText || t("rep.nodata"))}</p>`;
  const max = Math.max(0, ...rows.map((r) => Math.abs(r.value)));
  return `<ol class="yr-list">${rows
    .map((r) => {
      const w = max > 0 ? (Math.abs(r.value) / max) * 100 : 0;
      const tip = t("rep.open", { name: r.name }) + (r.exact && r.exact !== r.text ? ` (${r.exact})` : "");
      return `<li><button class="yr-row" data-kind="${r.kind}" data-ref="${esc(r.ref)}" title="${esc(tip)}">
        <span class="yr-rk">${r.rank}</span>
        <span class="yr-nm">${esc(r.name)}${r.sub ? ` <span class="muted">${esc(r.sub)}</span>` : ""}</span>
        <span class="yr-v">${esc(r.text)}</span>
        <span class="yr-track"><i style="width:${w.toFixed(1)}%"></i></span></button></li>`;
    })
    .join("")}</ol>`;
}

/**
 * Die Knöpfe der Kopfleiste (von topbar.js mit data-report="<key>" gerendert) mit dem Dropdown #yield-report verdrahten.
 * opts: {nation, states, cities, lenses (Array), onState(index), onCity(city), onLens(lensId)}
 */
export function initYieldReports(opts) {
  const bar = document.getElementById("yields");
  const pop = document.getElementById("yield-report");
  const none = { open() {}, close() {}, toggle() {}, get isOpen() { return false; }, build: () => null };
  if (!bar || !pop) return none;
  const data = { nation: opts.nation, states: opts.states, cities: opts.cities, lenses: opts.lenses };
  const cityById = new Map((opts.cities || []).map((c) => [String(c.id), c]));
  const cache = new Map();
  const build = (key) => {
    if (!cache.has(key)) cache.set(key, buildReport(key, data));
    return cache.get(key);
  };
  let current = null; // {key, btn, rep}
  let tab = opts.states?.length ? "states" : "cities"; // über die Berichte hinweg gemerkt
  let mode = "abs";
  let expanded = false;

  const buttons = () => [...bar.querySelectorAll("[data-report]")];
  const isMobile = () => matchMedia("(max-width: 700px)").matches;

  function position() {
    if (!current) return;
    const top = document.getElementById("topbar")?.getBoundingClientRect().bottom ?? 40;
    pop.style.top = Math.round(top) + (isMobile() ? 0 : 6) + "px";
    if (isMobile()) {
      pop.style.left = "";
      return;
    }
    const r = current.btn.getBoundingClientRect();
    const w = pop.offsetWidth || 440;
    const left = Math.max(8, Math.min(innerWidth - w - 8, r.left - 14));
    pop.style.left = Math.round(left) + "px";
  }

  const emptyCities = () => current?.rep.boards.citiesNote || "";

  function render() {
    const { rep } = current;
    const def = rep.def;
    const modes = rep.boards.modes;
    if (!modes.some((m) => m.id === mode)) mode = modes[0]?.id || "abs";
    const m = modes.find((x) => x.id === mode);
    const hasStates = modes.some((x) => x.states.length);
    const hasCities = modes.some((x) => x.cities.length) || !!rep.boards.citiesNote;
    if (tab === "states" && !hasStates && hasCities) tab = "cities";
    pop.style.setProperty("--yc", def.color || "var(--gold-bright)");
    pop.innerHTML = `
      <div class="yr-head">
        <span class="yr-ic" style="color:${esc(def.color)}">${defIcon(def, 26)}</span>
        <div class="yr-titles"><div class="yr-kind">${esc(t("report.aria"))}</div><h2 id="yr-title">${esc(def.name)}</h2></div>
        <button class="icon-btn yr-close" aria-label="${esc(t("rep.close.aria"))}" title="${esc(t("rep.close.title"))}">${icon("close", "✕", { size: 12 })}</button>
      </div>
      <div class="yr-total"><b style="color:${esc(def.color)}">${esc(rep.totalText)}</b>
        ${rep.context.length ? `<ul class="yr-ctx">${rep.context.map((c) => `<li>${esc(c)}</li>`).join("")}</ul>` : ""}</div>
      ${rep.definition ? `<p class="yr-def">${esc(rep.definition)}</p>` : ""}
      ${rep.source ? `<div class="yr-src">${esc(t("rep.source", { v: rep.source }))}</div>` : ""}
      ${rep.breakdown ? `<section class="yr-sec"><h3>${esc(rep.breakdown.title)}</h3>
        ${rep.breakdown.note ? `<p class="yr-note">${esc(rep.breakdown.note)}</p>` : ""}
        <div class="yr-bars">${barsHtml(rep.breakdown, expanded)}</div></section>` : ""}
      ${modes.length || rep.boards.citiesNote ? `<section class="yr-sec"><h3>${esc(t("rep.boards"))}</h3>
        <div class="yr-controls">
          <div class="yr-tabs" role="tablist" aria-label="${esc(t("rep.areas.aria"))}">
            <button role="tab" id="yr-tab-states" data-tab="states" aria-controls="yr-board" aria-selected="${tab === "states"}" tabindex="${tab === "states" ? 0 : -1}" ${hasStates ? "" : "disabled"}>${esc(term("l1s"))}</button>
            <button role="tab" id="yr-tab-cities" data-tab="cities" aria-controls="yr-board" aria-selected="${tab === "cities"}" tabindex="${tab === "cities" ? 0 : -1}" ${hasCities ? "" : "disabled"}>${esc(t("rep.tab.cities"))}</button>
          </div>
          ${modes.length > 1 ? `<div class="yr-modes" role="group" aria-label="${esc(t("rep.ranking.aria"))}">${modes
            .map((x) => `<button data-mode="${x.id}" aria-pressed="${x.id === mode}">${esc(x.label)}</button>`).join("")}</div>` : ""}
        </div>
        <p class="yr-note yr-hint">${esc(hintText(m))}</p>
        <div id="yr-board" role="tabpanel" aria-labelledby="yr-tab-${tab}">${boardHtml(m?.[tab], tab === "cities" ? emptyCities() : "")}</div></section>` : ""}
      ${rep.lens ? `<div class="yr-foot"><p class="yr-note yr-lens-note">${esc(t("rep.lens.note"))}${rep.lens.stand != null ? ` (${esc(t("legend.year", { y: rep.lens.stand }))})` : ""}.</p>
        <button class="btn yr-lens" data-lens="${esc(rep.lens.id)}">${icon("layers", "🗺️", { size: 14 })}${esc(t("rep.lens.btn", { name: rep.lens.name }))}</button></div>` : ""}
      ${advisorButtons(rep.key)}`;
  }

  // „Berater öffnen“ (ext/advisors): ein ganzes Dashboard zum Thema des Berichts.
  function advisorButtons(key) {
    const list = advisorApp() ? ADVISOR_FOR[key] || [] : [];
    if (!list.length) return "";
    return `<div class="yr-foot yr-adv">${list.map((a) => `<button class="btn yr-advisor" data-advisor="${esc(a.id)}"${a.industry ? ` data-industry="${esc(a.industry)}"` : ""}
      title="${esc(t("rep.advisor.title", { name: t(a.label).replace(/ \(.*\)$/, "") }))}">${icon("g-people", "👥", { size: 14 })}${esc(t("rep.advisor.btn", { name: t(a.label) }))}</button>`).join("")}</div>`;
  }

  // Der Hinweis der Rangliste.
  function hintText(m) {
    return m?.hint || "";
  }

  // Nur die Rangliste neu zeichnen (der Fokus bleibt auf dem Bedienelement, das sie geändert hat).
  function renderBoard() {
    const m = current.rep.boards.modes.find((x) => x.id === mode);
    pop.querySelectorAll("[data-tab]").forEach((b) => {
      const on = b.dataset.tab === tab;
      b.setAttribute("aria-selected", String(on));
      b.tabIndex = on ? 0 : -1;
    });
    pop.querySelectorAll("[data-mode]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === mode)));
    const hint = pop.querySelector(".yr-hint");
    if (hint) hint.textContent = hintText(m);
    const board = pop.querySelector("#yr-board");
    if (board) {
      board.setAttribute("aria-labelledby", `yr-tab-${tab}`);
      board.innerHTML = boardHtml(m?.[tab], tab === "cities" ? emptyCities() : "");
    }
  }

  function open(key, btn) {
    const rep = build(key);
    if (!rep) return;
    if (current && current.btn !== btn) current.btn.setAttribute("aria-expanded", "false");
    if (!current || current.key !== key) {
      expanded = false;
      mode = "abs"; // jeder Bericht öffnet auf seiner Hauptrangliste; der Reiter Länder / Städte bleibt gemerkt
    }
    current = { key, btn, rep };
    for (const b of buttons()) b.classList.toggle("open", b === btn);
    btn.setAttribute("aria-expanded", "true");
    pop.setAttribute("aria-labelledby", "yr-title");
    render();
    pop.hidden = false;
    pop.scrollTop = 0;
    position();
    // Den Anker sichtbar halten, wenn die Leiste gescrollt ist (schmale Bildschirme).
    btn.scrollIntoView?.({ block: "nearest", inline: "nearest" });
    pop.focus({ preventScroll: true });
  }

  function close(restoreFocus = true) {
    if (!current) return;
    const { btn } = current;
    btn.setAttribute("aria-expanded", "false");
    btn.classList.remove("open");
    current = null;
    pop.hidden = true;
    pop.innerHTML = "";
    if (restoreFocus && document.contains(btn)) btn.focus();
  }

  bar.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-report]");
    if (!btn) return;
    if (current?.btn === btn) close();
    else open(btn.dataset.report, btn);
  });

  pop.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || !current) return;
    if (b.classList.contains("yr-close")) return close();
    if (b.dataset.tab) {
      tab = b.dataset.tab;
      return renderBoard();
    }
    if (b.dataset.mode) {
      mode = b.dataset.mode;
      return renderBoard();
    }
    if (b.hasAttribute("data-more")) {
      expanded = !expanded;
      const bars = pop.querySelector(".yr-bars");
      if (bars) bars.innerHTML = barsHtml(current.rep.breakdown, expanded);
      pop.querySelector("[data-more]")?.focus();
      return;
    }
    if (b.dataset.advisor) {
      const app = advisorApp();
      const params = { id: b.dataset.advisor, ...(b.dataset.industry ? { industry: b.dataset.industry } : {}) };
      close(false);
      return app?.setMode("advisor", params);
    }
    if (b.dataset.lens) {
      const id = b.dataset.lens;
      close();
      return opts.onLens?.(id);
    }
    if (b.dataset.kind === "state") {
      close(false);
      return opts.onState?.(Number(b.dataset.ref));
    }
    if (b.dataset.kind === "city") {
      const city = cityById.get(b.dataset.ref);
      if (!city) return close();
      close(false);
      return opts.onCity?.(city);
    }
  });

  // Der Bericht ist ein nicht-modales Popover, das logisch seinem Knopf folgt: Umschalt+Tab vom ersten Bedienelement
  // geht zurück zum Knopf, Tab hinter dem letzten schließt ihn und geht zu dem, was dem Knopf folgt.
  const FOCUSABLE = "button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex='-1'])";
  const visible = (el) => el.getClientRects().length > 0 && !el.closest("[hidden]");
  pop.addEventListener("keydown", (e) => {
    if (e.key !== "Tab" || e.altKey || e.ctrlKey || e.metaKey || !current) return;
    const inside = [...pop.querySelectorAll(FOCUSABLE)].filter(visible);
    const first = inside[0], last = inside.at(-1);
    if (e.shiftKey && (e.target === pop || e.target === first)) {
      e.preventDefault();
      current.btn.focus();
    } else if (!e.shiftKey && (e.target === last || !inside.length)) {
      const all = [...document.querySelectorAll(FOCUSABLE)].filter((el) => visible(el) && !pop.contains(el));
      const next = all[all.indexOf(current.btn) + 1];
      e.preventDefault();
      close(!next);
      next?.focus();
    }
  });
  // Vom Knopf aus führt Tab in den offenen Bericht statt zur nächsten Kennzahl.
  bar.addEventListener("keydown", (e) => {
    if (e.key !== "Tab" || e.shiftKey || e.altKey || e.ctrlKey || e.metaKey || !current || e.target !== current.btn) return;
    const first = [...pop.querySelectorAll(FOCUSABLE)].find(visible);
    if (!first) return;
    e.preventDefault();
    first.focus();
  });
  // Wandert der Fokus woandershin (Suche über „/“ oder Strg+K, Teilen-Knopf, Tab), schließt der Bericht, damit nie
  // mehr als ein Popover offen ist.
  document.addEventListener("focusin", (e) => {
    if (current && !pop.contains(e.target) && e.target !== current.btn) close(false);
  });

  // Reiter: Pfeiltasten wechseln zwischen ihnen (WAI-ARIA-Muster für Tabs).
  pop.addEventListener("keydown", (e) => {
    const tb = e.target.closest?.("[role=tab]");
    if (!tb || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
    const tabs = [...pop.querySelectorAll("[role=tab]:not([disabled])")];
    let i = tabs.indexOf(tb);
    if (i < 0 || tabs.length < 2) return;
    i = e.key === "Home" ? 0 : e.key === "End" ? tabs.length - 1 : (i + (e.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
    e.preventDefault();
    tab = tabs[i].dataset.tab;
    renderBoard();
    tabs[i].focus();
  });

  document.addEventListener("pointerdown", (e) => {
    if (current && !pop.contains(e.target) && !e.target.closest?.("[data-report]")) close(false);
  });
  window.addEventListener("resize", position);
  bar.addEventListener("scroll", position, { passive: true });
  document.getElementById("topbar")?.addEventListener("scroll", position, { passive: true });

  return {
    open(key) {
      const btn = buttons().find((b) => b.dataset.report === key);
      if (btn) open(key, btn);
    },
    close,
    toggle(key) {
      if (current?.key === key) close();
      else this.open(key);
    },
    build,
    get isOpen() { return !!current; },
    get key() { return current?.key ?? null; },
  };
}
