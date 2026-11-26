// Der Almanach: was jede Zahl bedeutet und woher genau sie stammt.
import { resolveTables } from "../terrain.js";
import { esc } from "../format.js";
import { fix, nf, t, term } from "../i18n.js";
import { parseHex, luminance } from "../color.js";
import { icon, glyph } from "./icon.js";
import { formatLensValue, lensTexts, resolutionName } from "./lenses.js";
import { economyYears } from "./yieldReport.js";

// Die Einheit steht nur einmal: bei int/float hängt formatLensValue sie an jeden Wert (dann ohne Einheit formatieren und
// sie einmal danach nennen), bei eur/years trägt der Wert sie schon (nur der Zusatz wie „je Einwohner“ bleibt).
export function lensScaleText(l) {
  if (l.format === "category" || !Array.isArray(l.domain)) return "";
  const own = l.format === "int" || l.format === "float";
  const bare = own ? { ...l, unit: null } : l;
  const range = t("pedia.lens.scale", { scale: t(l.scale === "log" ? "pedia.lens.log" : "pedia.lens.linear"), a: formatLensValue(bare, l.domain[0]), b: formatLensValue(bare, l.domain[1]) });
  let unit = l.unit || "";
  if (l.format === "eur") unit = unit.replace(/^€\s*/, "");
  if (l.format === "years" && /^Jahre$/i.test(unit)) unit = "";
  return unit ? `${range} (${unit})` : range;
}

const COVER_ICON = { forest_deciduous: "l-forest", forest_evergreen: "l-forest", forest_mixed: "l-forest", cropland: "l-farmland", pasture: "l-farmland", urban: "l-developed" };
// Symbolfarbe, die auf einer Ressourcenmedaille lesbar ist (dunkel auf hellen Flächen wie Kernkraft-Gelb oder Silber).
const inkOn = (hex) => {
  try { return /^#[0-9a-f]{6}$/i.test(hex || "") && luminance(parseHex(hex)) > 0.4 ? "#1c1710" : "#f8f0d8"; } catch { return "#f8f0d8"; }
};
const CATEGORY = { energy: "pedia.cat.energy", mineral: "pedia.cat.mineral", agri: "pedia.cat.agri" };
// Seitenkennungen; die früheren englischen Namen bleiben als Alias gültig (main.js ruft pedia.open("Yields") auf).
const PAGE_IDS = ["about", "yields", "states", "terrain", "lenses", "resources", "sources"];
const ALIAS = { "About this map": "about", Yields: "yields", States: "states", Terrain: "terrain", Lenses: "lenses", Resources: "resources", Sources: "sources" };
const pageId = (name) => (PAGE_IDS.includes(name) ? name : ALIAS[name] || "about");

export function initPedia(data) {
  const modal = document.getElementById("pedia");
  const card = modal.querySelector(".modal-card");
  const nav = document.getElementById("pedia-nav");
  const body = document.getElementById("pedia-body");
  const srcName = (id) => data.sources?.find((s) => s.id === id)?.title || id || "";
  let restoreFocus = null;

  const h2 = (ic, fb, text) => `<h2>${icon(ic, fb, { size: 24 })}<span>${esc(text)}</span></h2>`;
  const vintage = esc(data.nation.vintage || "");
  const gdpVintage = data.nation.gdp_vintage ? esc(data.nation.gdp_vintage) : "";

  const pages = {
    about: () => `
      ${h2("pedia", "📖", t("pedia.about.title"))}
      <p>${t("pedia.about.intro")}</p>
      <p><b>${esc(t("pedia.about.stand"))}:</b> ${vintage}${gdpVintage ? `; ${t("panel.source.gdp", { v: gdpVintage })}` : ""}.</p>
      <h4>${esc(t("pedia.about.built"))}</h4>
      <p>${t("pedia.about.built.p1", { cols: data.world.grid.cols, rows: data.world.grid.rows, km: fix(data.world.grid.radius * 2, 0) })}</p>
      <p>${t("pedia.about.cities", { l3s: esc(term("l3s")) })}</p>
      <h4>${esc(t("pedia.about.controls"))}</h4>
      <p>${t("pedia.about.controls.p1")}</p>
      <p>${t("pedia.about.controls.p2")}</p>`,
    yields: () => `
      ${h2("y-production", "⚙️", t("pedia.yields.title"))}
      <p>${t("pedia.yields.intro")}</p>
      <table>${data.nation.yields.map((y) => `<tr><td class="ic" style="color:${esc(y.color)}">${glyph(y, 26)}</td><td><b style="color:${esc(y.color)}">${esc(y.label)}${y.key === "gold" ? ` (${esc(t("yield.gold.short"))})` : ""}</b><br>${esc(y.description)}</td></tr>`).join("")}</table>
      <h4>${esc(t("pedia.yields.round.title"))}</h4>
      <p>${t("pedia.yields.round")}</p>
      <h4>${esc(t("pedia.yields.workplace.title"))}</h4>
      <p>${t("pedia.yields.workplace")}</p>
      <h4>${esc(t("pedia.yields.stateonly.title"))}</h4>
      <p>${t("pedia.yields.stateonly", { l1s: esc(term("l1s")) })}</p>
      <h4>${esc(t("pedia.yields.flags.title"))}</h4>
      <p>${t("pedia.yields.flags", { y: esc(economyYears(data.nation)) })}</p>
      <h4>${esc(t("pedia.yields.missing.title"))}</h4>
      <p>${t("pedia.yields.missing")}</p>`,
    states: () => `
      ${h2("terrain", "🗺️", t("pedia.states.title", { l1s: term("l1s") }))}
      <p>${t("pedia.states.p1", { l1: esc(term("l1")), vintage, gdp: gdpVintage ? esc(t("pedia.states.gdp", { v: data.nation.gdp_vintage })) : "" })}</p>
      <p>${t("pedia.states.ranks", { l1s: esc(term("l1s")), n: data.states?.length || data.world.states.length })}</p>
      <p>${t("pedia.states.cities", { metros: esc(term("metros")), l3s: esc(term("l3s")) })}</p>
      <p>${t("pedia.states.counties", { l3: esc(term("l3")), l3s: esc(term("l3s")) })}</p>
      ${data.states ? "" : `<p class="muted">${esc(t("pedia.states.nofile"))}</p>`}`,
    terrain: () => {
      const tb = data.w?.tables || resolveTables(data.world.tables);
      const hasCover = Array.isArray(data.world.cover);
      const row = (x) => `<tr><td class="nm">${x.color ? `<span class="swatch" style="background:${esc(x.color)}"></span>` : ""}${
        COVER_ICON[x.key] ? icon(COVER_ICON[x.key], "", { size: 15 }) + " " : ""}<b>${esc(x.name)}</b></td><td>${esc(x.rule || "")}</td></tr>`;
      return `
      ${h2("terrain", "🗺️", t("pedia.terrain.title"))}
      <p>${t("pedia.terrain.intro")}</p>
      <h4>${icon("l-forest", "🌲", { size: 16 })} ${esc(t("pedia.terrain.cover"))}</h4>
      ${hasCover
        ? `<p>${t("pedia.terrain.cover.p")}</p>
           <table>${tb.cover.filter((x) => x.id > 0).map(row).join("")}</table>`
        : `<p class="muted">${esc(t("pedia.terrain.nocover"))}</p>`}
      <h4>${esc(t("pedia.terrain.relief"))}</h4>
      <table>${tb.relief.map(row).join("")}</table>
      <h4>${icon("r-hydro", "💧", { size: 16 })} ${esc(t("pedia.terrain.water"))}</h4>
      <table>${tb.water.filter((x) => x.id > 0).map(row).join("")}</table>
      <h4>${esc(t("pedia.terrain.foreign"))}</h4>
      <p class="muted">${t("pedia.terrain.foreign.p")}</p>`;
    },
    lenses: () => `
      ${h2("layers", "▤", t("pedia.lenses.title"))}
      <p>${t("pedia.lenses.intro", { vintage: esc(data.lenses.vintage || "") })}</p>
      <p>${t("pedia.lenses.res", { l3s: esc(term("l3s")) })}</p>
      <p>${t("pedia.lenses.legend")}</p>
      <p>${t("pedia.lenses.flags")}</p>
      ${(data.lenses.groups || [{ id: null, name: "" }]).map((g) => {
        const ls = data.lenses.lenses.filter((l) => !g.id || l.group === g.id);
        if (!ls.length) return "";
        return `${g.name ? `<h3 class="grp">${icon(`g-${g.id}`, "", { size: 16 })} ${esc(g.name)}</h3>` : ""}${ls.map((l) => {
          const { desc, stand } = lensTexts(l);
          const res = resolutionName(l);
          const scale = lensScaleText(l);
          const better = l.higher_is === "good" ? ` · ${t("legend.better")}` : l.higher_is === "bad" ? ` · ${t("legend.worse")}` : "";
          return `
          <div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div>
          <h4>${esc(l.name)}</h4><p>${esc(desc)}<br>
          <i class="le-ramp" style="background:linear-gradient(90deg, ${(l.ramp || []).map(esc).join(",")})"></i>
          <span class="muted">${[
            res && `${esc(t("legend.resolution"))}: ${esc(res)}`,
            stand != null && esc(t("legend.year", { y: stand })),
            scale && `${esc(scale)}${esc(better)}`,
            l.source && esc(srcName(l.source)),
          ].filter(Boolean).join(" · ")}</span>
          ${l.note ? `<br><span class="muted">${esc(l.note)}</span>` : ""}</p></div></div>`;
        }).join("")}`;
      }).join("")}`,
    resources: () => {
      const r = data.resources;
      if (!r?.types?.length) return `${h2("resources", "⛏️", t("pedia.resources.title"))}<p class="muted">${esc(t("pedia.resources.none"))}</p>`;
      const count = new Map();
      for (const it of r.items || []) count.set(it.type, (count.get(it.type) || 0) + 1);
      const cats = [...new Set(r.types.map((x) => x.category || "other"))];
      return `
      ${h2("resources", "⛏️", t("pedia.resources.title"))}
      <p>${t("pedia.resources.intro")}</p>
      ${cats.map((c) => `<h4>${esc(CATEGORY[c] ? t(CATEGORY[c]) : c)}</h4><table class="res-table">
        <tr><th></th><th>${esc(t("pedia.resources.type"))}</th><th>${esc(t("pedia.resources.what"))}</th><th>${esc(t("pedia.resources.sites"))}</th></tr>
        ${r.types.filter((x) => (x.category || "other") === c).map((x) => `<tr>
          <td class="ic"><span class="res-ic" style="background:${esc(x.color || "#24384f")};color:${inkOn(x.color)}">${glyph(x, 20)}</span></td>
          <td class="nm"><b>${esc(x.name)}</b>${x.unit ? `<br><span class="muted">${esc(t("pedia.resources.unit", { unit: x.unit }))}</span>` : ""}</td>
          <td>${esc(x.description || "")}<br><span class="muted">${esc(t("rep.source", { v: srcName(x.source) }))}</span></td>
          <td class="num">${nf.format(count.get(x.id) || 0)}</td></tr>`).join("")}</table>`).join("")}`;
    },
    sources: () => `
      ${h2("pedia", "📖", t("pedia.sources.title"))}
      <p>${t("pedia.sources.intro")}</p>
      ${data.sources.map((s) => `
        <h4>${esc(s.title)}</h4>
        <p>${esc(s.description)}<br>
        <span class="muted">${esc(s.publisher)} · ${esc(s.license)}${s.vintage ? " · " + esc(s.vintage) : ""} ·
        <a href="${esc(s.homepage)}" target="_blank" rel="noopener">${esc(t("pedia.sources.homepage"))}</a></span></p>
        <table>${(s.files || []).map((f) => `<tr><td><code>${esc(f.url)}</code></td><td class="muted" style="white-space:nowrap">${esc((f.retrieved || "").slice(0, 10))}<br>${fix((f.bytes || 0) / 1e6, 1)} MB</td></tr>`).join("")}</table>`).join("")}`,
  };

  const show = (name) => {
    const id = pageId(name);
    body.innerHTML = pages[id]();
    body.scrollTop = 0;
    nav.querySelectorAll("button").forEach((b) => {
      const on = b.dataset.page === id;
      b.classList.toggle("active", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
  };
  nav.innerHTML = `<div class="hd">${esc(t("pedia.nav.title"))}</div>` + PAGE_IDS.map((p) => `<button data-page="${esc(p)}">${esc(t(`pedia.page.${p}`, { l1s: term("l1s") }))}</button>`).join("");
  nav.onclick = (e) => {
    const b = e.target.closest("button[data-page]");
    if (b) show(b.dataset.page);
  };
  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restoreFocus && document.contains(restoreFocus)) restoreFocus.focus();
    restoreFocus = null;
  };
  modal.onclick = (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  };
  // Tab bleibt im Dialog.
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button, a[href], [tabindex]:not([tabindex='-1'])")].filter((x) => x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  return {
    open(page = "about") {
      if (modal.hidden) restoreFocus = document.activeElement;
      show(page);
      modal.hidden = false;
      (nav.querySelector("button.active") || card.querySelector("[data-close]"))?.focus();
    },
    close,
    get isOpen() {
      return !modal.hidden;
    },
  };
}
