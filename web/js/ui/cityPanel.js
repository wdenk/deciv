import { css } from "../color.js";
import { esc } from "../format.js";
import { t } from "../i18n.js";
import { isCapital } from "../world.js";
import { capitalText } from "./tooltip.js";
import { yieldGrid, amenities, industries, gdpRow, popLine, growthSpan, showPanel, hidePanel, kindLabel, cityKind, STATE_ONLY } from "./infoPanel.js";

/**
 * ctx: {w, nation, cities, onClose, onPedia, onState(stateIndex)}
 * Ein „Ort“ ist entweder eine Metropolregion (metro) oder das Banner eines Kreises (Landkreis / kreisfreie Stadt).
 */
export function openCityPanel(city, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const owner = city.cell != null ? w.raw.owner[city.cell] : -1;
  const col = css(w.stateColor[owner] || [190, 190, 190]);
  const kind = cityKind(city);

  // Die Länder des Ortes als Links zu ihren Länderpanels.
  const states = (city.states || [])
    .map((abbr) => ({ abbr, i: w.raw.states.findIndex((s) => s.abbr === abbr) }))
    .map(({ abbr, i }) => (i >= 0 && ctx.onState
      ? `<button class="chip" data-state="${i}" title="${esc(t("panel.state.open", { name: w.raw.states[i].name }))}">${esc(abbr)}</button>`
      : `<span class="chip">${esc(abbr)}</span>`))
    .join("");

  // Untertitel: vollständige Bezeichnung, größter Ort (bei Landkreisen immer, sonst nur wenn er anders heißt) und Kreiszahl.
  const sub = [esc(city.full || city.name)];
  if (city.state_capital) sub.push(esc(capitalText(city))); // cities.json state_capital (P10d; Metro: „mit Landeshauptstadt …“)
  if (city.place && (kind === "landkreis" || kind === "kreis" || (kind === "metro" && city.place !== city.name))) {
    sub.push(esc(t("panel.place", { place: city.place })));
  }
  if (kind === "metro" && city.counties?.length > 1) sub.push(esc(t("panel.counties", { n: city.counties.length })));

  const growth = growthSpan(city, n);
  const count = ctx.cities?.length || 0;
  const stateOnlyMissing = Object.keys(city.yields || {}).some((k) => STATE_ONLY.has(k) && city.yields[k] == null);

  showPanel({
    kind: "city",
    kindLabel: kindLabel(city),
    stripe: col,
    title: city.name,
    titleHtml: `${isCapital(city) ? `<span class="cap" title="${esc(t("panel.capital"))}">★</span> ` : ""}${esc(city.name)}`,
    sub: `${sub.join(" · ")}${states ? `<div class="chips">${states}</div>` : ""}`,
    headExtra: popLine(city, growth),
    sections: [
      {
        title: esc(t("panel.yields")),
        html: `<div class="yield-grid">${yieldGrid(nation, city.yields, city.ranks, count, t("rank.tip.cities", { n: count }))}</div>${
          stateOnlyMissing ? `<p class="muted">${esc(t("panel.stateonly.note"))}</p>` : ""}`,
      },
      { title: esc(t("panel.amenities")), html: amenities(city, n) + gdpRow(city) },
      { title: esc(t("panel.industries")), html: industries(city, nation) },
    ],
    foot: `${esc(t("panel.source", { vintage: nation.vintage || "" }))}${nation.gdp_vintage ? `; ${esc(t("panel.source.gdp", { v: nation.gdp_vintage }))}` : ""}.
      ${esc(t("panel.foot.workplace"))} ${esc(t("panel.foot.lq"))}`,
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => ctx.onState(+b.dataset.state)));
    },
  });
}

export const closeCityPanel = hidePanel;
