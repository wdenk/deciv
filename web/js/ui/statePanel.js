import { css } from "../color.js";
import { esc, popShort } from "../format.js";
import { t, term } from "../i18n.js";
import { isCapital } from "../world.js";
import { yieldGrid, amenities, industries, gdpRow, popLine, growthSpan, showPanel } from "./infoPanel.js";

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
