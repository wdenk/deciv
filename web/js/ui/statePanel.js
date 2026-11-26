import { css } from "../color.js";
import { esc, int, popShort } from "../format.js";
import { fix, t, term } from "../i18n.js";
import { isCapital } from "../world.js";
import { icon, glyph } from "./icon.js";
import { yieldGrid, amenities, industries, gdpRow, popLine, growthSpan, showPanel } from "./infoPanel.js";

// Leistung deutsch: ab 1.000 MW in GW mit einer Nachkommastelle („12,3 GW“), sonst ganze MW; fehlend „–“.
export function powerText(mw) {
  if (mw == null || !Number.isFinite(mw)) return "–";
  return mw >= 1000 ? `${fix(mw / 1000, 1)}\u00a0GW` : `${int(mw)}\u00a0MW`;
}

// Kraftwerke aus states.json `energy`: die Anlagen mit veröffentlichter Koordinate im Land (resources.json
// mapped.by_state; Korrekturrunde 1, nicht mehr nur die Symbole), Windparks auf See gehören zu keinem Land. Das ist
// nicht der Kraftwerksbestand des Landes; Überschrift und Hinweis sagen das. Null: kein Abschnitt.
// Keine Summenzeile: Kohle, Gas und Öl (OPSD) und die übrigen Typen (MaStR) haben verschiedene Stände, ihre Summe wäre
// eine Zahl ohne Stand (Schlussreview I4). Jede Typzeile nennt stattdessen den Stand ihrer Quelle, gelesen aus dem Typ in
// resources.json (mapped.vintage, sonst vintage); fehlt er dort, steht keine Angabe.
export function energyHtml(energy, resources) {
  if (!energy || typeof energy !== "object" || !energy.by_type) return "";
  const rows = Object.entries(energy.by_type).filter(([, v]) => Number.isFinite(v) && v > 0).sort((a, b) => b[1] - a[1]);
  const typeOf = (id) => resources?.typeById?.get(id);
  const body = rows.length
    ? rows
        .map(([id, v]) => {
          const ty = typeOf(id);
          const n = energy.plants?.[id];
          const stand = ty?.mapped?.vintage ?? ty?.vintage ?? "";
          return `<div class="stat-row"><span class="sl">${ty ? glyph(ty, 14) : icon(null, "⚡", { size: 14 })}<span class="sl-text">${esc(ty?.name || id)}${
            stand ? `<span class="cmp">${esc(stand)}</span>` : ""}</span></span><span><b>${powerText(v)}</b>${
            Number.isFinite(n) ? `<span class="cmp">${esc(t(n === 1 ? "state.energy.plant1" : "state.energy.plants", { n }))}</span>` : ""}</span></div>`;
        })
        .join("")
    : `<p class="muted">${esc(t("state.energy.none"))}</p>`;
  return `${body}<p class="muted">${esc(t("state.energy.hint"))}</p>`;
}

/**
 * Öffnet das Panel für das Land `idx` (Index in world.json states / states.json).
 * ctx: {w, nation, states (states.json oder null), cities, onClose, onPedia, onCity(city)}
 */
export function openStatePanel(idx, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const geo = w.raw.states[idx] || {};
  // states.json hat dieselbe Reihenfolge wie world.json states; sonst über den NUTS-1-Code (fips) zuordnen.
  let st = ctx.states?.[idx];
  if (st && geo.fips && st.fips && st.fips !== geo.fips) st = ctx.states.find((s) => s.fips === geo.fips);
  st = st || { ...geo };
  const name = st.name || geo.name || term("l1");
  const abbr = st.abbr || geo.abbr || "";
  const count = ctx.states?.length || w.raw.states.length;

  const cities = (ctx.cities || []).filter((c) => (c.states || []).includes(abbr)).slice(0, 8);
  const cityRows = cities.length
    ? `<div class="city-list">${cities
        .map((c) => {
          const multi = (c.states || []).length > 1 ? `<span class="muted"> · ${esc(c.states.join("–"))}</span>` : "";
          return `<button class="city-row" data-city="${esc(c.id)}" title="${esc(c.full || c.name)}">
            <span class="cr-name">${isCapital(c) ? "★ " : ""}${esc(c.name)}${multi}</span>
            <span class="cr-pop">${popShort(c.population)}</span><span class="cr-go" aria-hidden="true">›</span></button>`;
        })
        .join("")}</div>`
    : `<p class="muted">${esc(t("state.cities.none"))}</p>`;

  const hasEcon = st.population != null || st.yields;
  showPanel({
    kind: "state",
    kindLabel: term("l1"),
    stripe: css(w.stateColor[idx] || [190, 190, 190]),
    title: name,
    sub: `${esc(abbr)}${geo.fips ? ` · ${esc(term("code"))} ${esc(geo.fips)}` : ""}`,
    headExtra: hasEcon ? popLine(st, growthSpan(st, n)) : "",
    sections: [
      st.yields && {
        title: esc(t("state.yields")),
        html: `<div class="yield-grid">${yieldGrid(nation, st.yields, st.ranks, count, t("rank.tip.states", { n: count }))}</div>`,
      },
      hasEcon && { title: esc(t("panel.amenities")), html: amenities(st, n) + gdpRow(st) },
      st.jobs && { title: esc(t("state.industries")), html: industries(st, nation, 8) },
      st.energy && { title: esc(t("state.energy.title")), html: energyHtml(st.energy, w.resources) },
      { title: esc(t("state.cities")), html: cityRows },
      !hasEcon && { title: esc(t("state.nodata.title")), html: `<p class="muted">${esc(t("state.nodata"))}</p>` },
    ],
    foot: `${esc(t("panel.source", { vintage: nation.vintage || "" }))}${nation.gdp_vintage ? `; ${esc(t("panel.source.gdp", { v: nation.gdp_vintage }))}` : ""}.
      ${esc(t("state.foot.ranks", { n: count }))}`,
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-city]").forEach((b) => {
        b.onclick = () => {
          const c = ctx.cities.find((x) => x.id === b.dataset.city);
          if (c) ctx.onCity(c);
        };
      });
    },
  });
}
