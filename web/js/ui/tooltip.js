import { esc, int, popShort, compact } from "../format.js";
import { t } from "../i18n.js";
import { formatLensValue, resolutionName } from "./lenses.js";
import { glyph } from "./icon.js";
import { FOREIGN } from "../world.js";

const el = () => document.getElementById("tooltip");

// Höhe mit echtem Minuszeichen (Bindestrich-Minus wird zu U+2212).
const meters = (v) => int(v).replace(/^-(?=\d)/, "−");

const nameOf = (table, id) => table.find((x) => x.id === id)?.name;

// Zeile für eine Stadt oder einen Kreis im Hex-Tooltip: die volle Bezeichnung nennt die Art („Landkreis Celle“,
// „Kreisfreie Stadt Chemnitz“, „Berlin (Metropolregion)“), nicht nur den Namen.
export const cityTipLine = (city) =>
  `<b>${esc(city.full || city.name)}</b> <span class="muted">· ${popShort(city.population)} ${esc(t("pop.residents"))}${
    city.state_capital ? ` · ${esc(capitalText(city))}` : ""}</span>`;

// Zusatz für cities.json `state_capital`: eine Metropolregion trägt ihn wegen ihres namensgebenden Orts („mit
// Landeshauptstadt Kiel“, nicht die Region selbst), eine Stadt oder ein Kreisbanner heißt „Landeshauptstadt“; sonst "".
export const capitalText = (city) =>
  !city?.state_capital ? "" : city.metro ? t("panel.stateCapitalIn", { name: city.name }) : t("panel.stateCapital");

// Quelle und Stand eines Ressourcentyps: das Feld `vintage` aus resources.json („MaStR, Stand 2026-11-26“), P10d statt
// eines Musters in der Beschreibung; ohne Typ oder vintage "" (der Tooltip nennt dann keine Quelle).
export const resourceSource = (ty) => ty?.vintage ?? "";

// Linsenzeile im Hex-Tooltip. Bei Linsen, deren Wert nicht für das Feld selbst gilt (NUTS-2-Region, 1-km-Raster auf
// Kreise gemittelt), steht darunter die Auflösung aus `lens.resolution`: sonst läse sich der Wert der Region wie der des
// Kreises (Schlussreview I2). Hex- und Kreislinsen tragen keine Zusatzzeile (der Wert gehört zum Feld bzw. zum Kreis davor).
export function lensTipHtml(lens, value) {
  let html = `${glyph(lens, 13)} ${esc(lens.name)}: <b>${esc(formatLensValue(lens, value))}</b>`;
  const key = `tip.lens.${lens.resolution}`;
  const res = resolutionName(lens);
  if (res && t(key) !== key) html += `<br><span class="muted">${esc(t(key, { name: res }))}</span>`;
  return html;
}

export function showCellTooltip(mx, my, w, i, lens, showResources = true) {
  const raw = w.raw;
  const lines = [];
  const city = w.cityByCell.get(i);
  if (city) lines.push(cityTipLine(city));

  const wt = w.water[i];
  if (wt) {
    const depth = raw.elev[i] < 0 ? ` <span class="muted">· ${esc(t("tip.deep", { m: int(-raw.elev[i]) }))}</span>` : "";
    lines.push(`<b>${esc(nameOf(w.tables.water, wt) || t("tip.water"))}</b>${depth}`);
  } else {
    const cover = w.cover[i] > 0 ? nameOf(w.tables.cover, w.cover[i]) : null;
    const relief = w.relief[i] > 0 ? nameOf(w.tables.relief, w.relief[i]) : null;
    const terrain = [cover, relief].filter(Boolean).join(" · ") || (relief ?? t("tip.land"));
    lines.push(`<b>${esc(terrain)}</b> <span class="muted">· ${meters(raw.elev[i])} m</span>`);
  }
  const o = raw.owner[i];
  if (o >= 0) {
    const countyName = raw.county[i] >= 0 ? raw.counties[raw.county[i]]?.name : null;
    lines.push(`${countyName ? `${esc(countyName)}, ` : ""}${esc(raw.states[o].name)}`);
    if (lens) lines.push(lensTipHtml(lens, lens.values[i]));
  } else if (o === FOREIGN) {
    lines.push(`<span class="muted">${esc(t("tip.foreign"))}</span>`);
  }
  const res = showResources && w.resources?.byCell.get(i);
  if (res) {
    for (const it of res.slice(0, 4)) {
      const ty = w.resources.typeById.get(it.type);
      const num = it.value == null ? "" : Math.abs(it.value) < 1e6 ? int(it.value) : compact(it.value);
      const val = num ? ` · ${num}${ty.unit ? " " + esc(ty.unit) : ""}` : "";
      const kind = it.name && it.name !== ty.name ? ` <span class="muted">· ${esc(ty.name)}${val}</span>` : `<span class="muted">${val}</span>`;
      lines.push(`<span style="color:${esc(ty.color || "#efe4c6")}">${glyph(ty, 13)}</span> ${esc(it.name || ty.name)}${kind}`);
    }
    if (res.length > 4) lines.push(`<span class="muted">${esc(t("tip.more", { n: res.length - 4 }))}</span>`);
    const src = [...new Set(res.slice(0, 4).map((it) => resourceSource(w.resources.typeById.get(it.type))).filter(Boolean))];
    if (src.length) lines.push(`<span class="muted">${esc(t("tip.res.source", { v: src.join("; ") }))}</span>`);
  }
  if (city) lines.push(`<span class="muted">${esc(t("tip.click.city"))}</span>`);
  else if (o >= 0) lines.push(`<span class="muted">${esc(t("tip.click.state", { name: raw.states[o].name }))}</span>`);
  show(mx, my, lines.join("<br>"));
}

/**
 * Ein Tooltip mit fertigem Inhalt: ein String ist HTML (Daten selbst mit format.js esc maskieren), {text} ist
 * reiner Text. Für die Tooltips registrierter statischer Ebenen: tooltip(item).
 */
export function showHtmlTooltip(mx, my, content) {
  if (content == null || content === "") return hideTooltip();
  const html = typeof content === "string" ? content : esc(content.text ?? "");
  show(mx, my, html);
}

// Banner: Name, Art (Metropolregion / Landkreis / kreisfreie Stadt) steckt in `full`.
export function showCityTooltip(mx, my, city) {
  show(mx, my, `<b>${esc(city.full || city.name)}</b><br><span class="muted">${esc(t("tip.click.city"))}</span>`);
}

function show(mx, my, html) {
  const tip = el();
  tip.innerHTML = html;
  tip.hidden = false;
  const r = tip.getBoundingClientRect();
  tip.style.left = Math.max(4, Math.min(window.innerWidth - r.width - 8, mx + 16)) + "px";
  tip.style.top = Math.max(4, Math.min(window.innerHeight - r.height - 8, my + 16)) + "px";
}

export function hideTooltip() {
  el().hidden = true;
}
