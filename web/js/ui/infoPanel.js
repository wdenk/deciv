// Gemeinsame Bausteine für Stadt- und Länderpanel (beide rendern in #city-panel). Alle Texte über t()/term().
import { compact, dollars, esc, int, money, pct, yieldValue } from "../format.js";
import { fix, t, term } from "../i18n.js";
import { icon, glyph } from "./icon.js";

const NB = " "; // geschütztes Leerzeichen zwischen Zahl und Einheit

// Wirtschaftszweig (Schlüssel aus nation.industries) → SVG-Symbol i-* aus icons.js; das Emoji ist nur Ersatz.
const DISTRICT = {
  agriculture: ["i-agriculture", "🌾"],
  manufacturing: ["i-manufacturing", "🏭"],
  industry_other: ["i-utilities", "⚡"],
  construction: ["i-construction", "🏗️"],
  trade_transport_ict: ["i-transportation", "🚢"],
  finance_business: ["i-finance", "🏦"],
  public_other: ["i-public_admin", "🏛️"],
};
export const districtIcon = (k) => ({ id: DISTRICT[k]?.[0] ?? null, emoji: DISTRICT[k]?.[1] ?? "•" });
export const DISTRICT_ICON = Object.fromEntries(Object.entries(DISTRICT).map(([k, v]) => [k, v[1]]));

// Erträge, die es nur für Länder und Bund gibt (Eurostat veröffentlicht J, M_N und R-U nicht je Kreis; DATA_CONTRACTS).
export const STATE_ONLY = new Set(["science", "culture"]);

const panelEl = () => document.getElementById("city-panel");

/** "metro" | "landkreis" | "kreisfrei" | "kreis" (Kreisbanner ohne county_kind, ältere Daten). */
export function cityKind(c) {
  if (c?.county_kind === "landkreis" || c?.county_kind === "kreisfrei") return c.county_kind;
  return c?.metro === false ? "kreis" : "metro";
}
export const kindLabel = (c) => t(`kind.${cityKind(c)}`);

// Ertragskacheln; `ranks` (optional) fügt „Platz 3 von 16“ hinzu, `rankOf` ist die tatsächliche Zahl der verglichenen Orte.
export function yieldGrid(nation, yields, ranks = null, rankOf = 0, rankTip = "") {
  return nation.yields
    .map((y) => {
      const v = yields?.[y.key];
      const r = ranks?.[y.key];
      const gold = y.key === "gold";
      const label = gold ? t("yield.gold.short") : y.label;
      const missing = v == null || Number.isNaN(v);
      const noData = missing && STATE_ONLY.has(y.key);
      const tip = noData ? `${y.label}: ${t("yield.stateonly.tip")}` : `${y.label}${gold ? ` (${t("yield.gold.short")})` : ""}: ${y.description || ""}`;
      const foot = r && rankOf ? `<div class="rank" title="${esc(rankTip)}">${esc(t("rank.of", { r, n: rankOf }))}</div>`
        : noData ? `<div class="rank">${esc(t("yield.stateonly.short"))}</div>` : "";
      return `<div class="yield-tile" title="${esc(tip)}">
        <div class="ico" style="color:${esc(y.color)}">${glyph(y, 20)}</div>
        <div class="val" style="color:${esc(y.color)}">${yieldValue(y, v)}</div>
        <div class="lbl">${esc(label)}</div>${foot}</div>`;
    })
    .join("");
}

// Eine Zeile „Wert ▲ Bund-Wert“. higherIsGood: true / false / null (neutral). Fehlt ein Wert, steht „–“.
export function statRow(ic, fallback, label, v, nv, fmt, higherIsGood) {
  let cmp = "";
  if (v != null && nv != null && nv !== 0) {
    const ratio = v / nv;
    const level = Math.abs(ratio - 1) < 0.03; // innerhalb von 3 % gilt als gleich: kein Pfeil, keine Farbe
    const cls = level || higherIsGood == null ? "" : (higherIsGood ? ratio >= 1 : ratio <= 1) ? "good" : "bad";
    const arrow = level ? "≈" : ratio > 1 ? "▲" : "▼";
    cmp = `<span class="cmp ${cls}">${arrow} ${esc(t("cmp.nation", { v: fmt(nv) }))}</span>`;
  }
  return `<div class="stat-row"><span class="sl">${icon(ic, fallback, { size: 14 })}${esc(label)}</span><span><b>${fmt(v)}</b>${cmp}</span></div>`;
}

export function amenities(o, n) {
  const keys = ["unemployment", "median_income", "home_value", "median_rent", "rent_burden"];
  // Fehlt jeder der fünf Werte (so in A1 überall), steht nur der Satz „keine Quelle“ statt fünf Zeilen mit „–“.
  if (keys.every((k) => o[k] == null)) return `<p class="muted">${esc(t("amen.none"))}</p>`;
  return `
    ${statRow("unemployment", "😐", t("amen.unemployment"), o.unemployment, n.unemployment, (x) => pct(x), false)}
    ${statRow("l-income", "💶", t("amen.income"), o.median_income, n.median_income, dollars, true)}
    ${statRow("l-home", "🏠", t("amen.home"), o.home_value, n.home_value, dollars, null)}
    ${statRow("l-homeownership", "🔑", t("amen.rent"), o.median_rent, n.median_rent, dollars, false)}
    ${statRow(null, "⚖️", t("amen.burden"), o.rent_burden, n.rent_burden, (x) => pct(x), false)}`;
}

// Erwerbstätige nach Wirtschaftszweig mit Spezialisierung gegenüber dem Bund. limit = höchstens so viele Zeilen (0 = alle).
// Gruppen ohne Wert (nicht veröffentlicht) erscheinen nie als 0, sondern in einer Zeile „Nicht veröffentlicht“.
export function industries(o, nation, limit = 0) {
  const n = nation.nation;
  const total = o.employed > 0 ? o.employed : 0;
  const nTotal = n.employed > 0 ? n.employed : 0;
  const jobs = o.jobs || {};
  let rows = Object.entries(jobs).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
  if (!total || !rows.length) return `<p class="muted">${esc(t("ind.none"))}</p>`;
  const missing = Object.keys(nation.industries || jobs).filter((k) => jobs[k] == null).map((k) => nation.industries?.[k] || k);
  if (limit) rows = rows.slice(0, limit);
  const maxShare = rows[0][1] / total;
  const derived = new Set(o.derived || []);
  const html = rows
    .map(([k, v]) => {
      const share = v / total;
      const nShare = nTotal ? (n.jobs?.[k] || 0) / nTotal : 0;
      const lq = nShare > 0 ? share / nShare : 1;
      const tip = esc(t("ind.lq.tip", { x: fix(lq, 1) }));
      const badge = lq >= 1.3 ? `<span class="lq hi" title="${tip}">×${fix(lq, 1)}</span>`
        : lq <= 0.6 ? `<span class="lq lo" title="${tip}">×${fix(lq, 1)}</span>` : "";
      const der = derived.has(k) ? `<span class="lq lo" title="${esc(t("ind.derived.tip"))}">${esc(t("ind.derived"))}</span>` : "";
      const di = districtIcon(k);
      return `<div class="ind"><span aria-hidden="true">${icon(di.id, di.emoji)}</span>
        <span>${esc(nation.industries?.[k] || k)}${badge}${der}</span><span class="n">${compact(v)} · ${pct(share, 0)}</span>
        <div class="bar"><i style="width:${(share / maxShare) * 100}%;background:${lq >= 1.3 ? "#9fd76a" : "#c9a45c"}"></i></div></div>`;
    })
    .join("");
  return html + (missing.length ? `<p class="muted">${esc(t("ind.missing", { list: missing.join(", ") }))}</p>` : "");
}

export const gdpRow = (o) =>
  `<div class="stat-row"><span class="sl">${icon("y-gold", "💰", { size: 14 })}${esc(t("gdp.label"))}${o.gdp_year && o.gdp != null ? ` (${o.gdp_year})` : ""}</span><span><b>${money(o.gdp)}</b>${
    o.gdp != null && o.population ? `<span class="cmp">${esc(t("gdp.perperson", { v: money(o.gdp / o.population) }))}</span>` : ""}</span></div>`;

// Vorzeichenbehafteter Prozentwert mit Dezimalkomma: „+3,4 %“, „−1,2 %“; „–“ wenn nicht gemessen.
export const signedPct = (g, d = 1) =>
  Number.isFinite(g) ? `${g >= 0 ? "+" : "−"}${fix(Math.abs(g * 100), d)}${NB}%` : "–";

// „ · ▲ 3,4 % seit 2021“ aus growth / growth_years. Leer, wenn growth fehlt (null heißt „nicht gemessen“, nie null Prozent).
export function growthSpan(o, n = null) {
  if (!Number.isFinite(o?.growth)) return "";
  const yrs = Array.isArray(o.growth_years) && o.growth_years.length === 2 ? o.growth_years : null;
  const period = yrs ? `${yrs[0]}–${yrs[1]}` : t("growth.recent");
  const nat = Number.isFinite(n?.growth) ? ` (${t("growth.nation", { v: signedPct(n.growth) })})` : "";
  const tip = t("growth.tip", { period, v: signedPct(o.growth) }) + nat;
  const cls = o.growth >= 0 ? "good" : "bad";
  return ` · <span class="growth ${cls}" title="${esc(tip)}">${o.growth >= 0 ? "▲" : "▼"} ${fix(Math.abs(o.growth * 100), 1)}${NB}%${
    yrs ? ` <span class="since">${esc(t("growth.since", { y: yrs[0] }))}</span>` : ""}</span>`;
}

export const popLine = (o, extra = "") =>
  `<div class="cp-pop">${icon("pop", "👥", { size: 16 })} <b>${int(o.population)}</b> ${esc(t("pop.residents"))} · <span title="${esc(t("pop.employed.tip", { y: o.employment_year ?? "" }))}">${int(o.employed)} ${esc(t("pop.employed"))}</span>${extra}</div>`;

/**
 * Panel füllen und zeigen.
 * spec: {kind: "city"|"state", kindLabel?, stripe, title, titleHtml?, sub, headExtra, sections: [{title, html}], foot, onClose, onPedia, wire(panel)}
 */
export function showPanel(spec) {
  const panel = panelEl();
  const kind = spec.kindLabel || (spec.kind === "state" ? term("l1") : t("kind.city"));
  panel.dataset.kind = spec.kind;
  panel.setAttribute("aria-label", `${kind}: ${spec.title}`);
  panel.innerHTML = `
    <div class="sheet-grip" aria-hidden="true"></div>
    <div class="cp-head">
      <div class="stripe" style="background:${spec.stripe}"></div>
      <button class="icon-btn cp-close" aria-label="${esc(t("panel.close.aria"))}" title="${esc(t("panel.close.title"))}">${icon("close", "✕", { size: 13 })}</button>
      <div class="cp-kind">${esc(kind)}</div>
      <h2 class="cp-name">${spec.titleHtml ?? esc(spec.title)}</h2>
      ${spec.sub ? `<div class="cp-full">${spec.sub}</div>` : ""}
      ${spec.headExtra || ""}
    </div>
    ${spec.sections.filter(Boolean).map((s) => `<section class="cp-section"><h3>${s.title}</h3>${s.html}</section>`).join("")}
    <div class="cp-foot">${spec.foot || ""} <a href="#" data-pedia>${esc(t("panel.pedia"))}</a></div>`;
  panel.hidden = false;
  panel.scrollTop = 0;
  panel.classList.remove("dragging-sheet");
  panel.style.transform = "";
  document.body.classList.add("panel-open");
  panel.querySelector(".cp-close").onclick = spec.onClose;
  panel.querySelector("[data-pedia]").onclick = (e) => {
    e.preventDefault();
    spec.onPedia?.();
  };
  spec.wire?.(panel);
}

export function hidePanel() {
  const panel = panelEl();
  panel.hidden = true;
  panel.innerHTML = "";
  delete panel.dataset.kind;
  document.body.classList.remove("panel-open");
}

// Bottom-Sheet: nach unten wischen schließt (Handy). Wird einmal installiert.
export function installSheetSwipe(onClose) {
  const panel = panelEl();
  let start = null;
  panel.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "mouse" || !matchMedia("(max-width: 700px)").matches) return;
    // Nur vom Griff/Kopf aus, oder irgendwo, solange das Sheet ganz oben steht.
    const fromHead = e.target.closest(".sheet-grip, .cp-head");
    if (!fromHead && panel.scrollTop > 0) return;
    if (e.target.closest("button, a, input")) return;
    start = { y: e.clientY, id: e.pointerId, dy: 0, head: !!fromHead };
  });
  panel.addEventListener("pointermove", (e) => {
    if (!start || e.pointerId !== start.id) return;
    start.dy = Math.max(0, e.clientY - start.y);
    if (start.dy > 6 && (start.head || panel.scrollTop <= 0)) {
      panel.classList.add("dragging-sheet");
      panel.style.transform = `translateY(${start.dy}px)`;
    }
  });
  const end = (e) => {
    if (!start || e.pointerId !== start.id) return;
    const dy = start.dy;
    start = null;
    panel.classList.remove("dragging-sheet");
    panel.style.transform = "";
    if (dy > 80) onClose();
  };
  panel.addEventListener("pointerup", end);
  panel.addEventListener("pointercancel", end);
}
