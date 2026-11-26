import { esc } from "../format.js";
import { t } from "../i18n.js";
import { icon, glyph } from "./icon.js";
import { statDefs, fmtStat, economyYears } from "./yieldReport.js";

// Die Bundeswerte sind Knöpfe: jeder öffnet seinen Bericht (ui/yieldReport.js, in main.js verdrahtet).
export function renderTopbar(nation) {
  const items = statDefs(nation).map((d) => {
    const ic = d.yield ? glyph(d.yield, 17) : icon(d.iconId, d.emoji, { size: 17 });
    const value = fmtStat(d, d.value);
    const tip = `${d.name}: ${d.description} ${t("topbar.stat.tip")}`;
    return `<button type="button" class="yield" data-report="${esc(d.key)}" aria-expanded="false" aria-haspopup="dialog" aria-controls="yield-report"
      title="${esc(tip)}" aria-label="${esc(t("topbar.stat.aria", { name: d.name, value }))}">
      <span class="ico" style="color:${esc(d.color)}">${ic}</span><span style="color:${esc(d.color)}">${esc(value)}</span><span class="caret" aria-hidden="true"></span></button>`;
  });
  const el = document.getElementById("yields");
  el.innerHTML = items.join("");
  // Ist die Leiste für alle Erträge zu schmal, scrollt die Reihe selbst (Suche und Knöpfe passen immer);
  // eine Abblendung am rechten Rand zeigt, dass es mehr gibt.
  const check = () => el.classList.toggle("clipped", el.scrollWidth > el.clientWidth + 1);
  if (typeof ResizeObserver === "function") new ResizeObserver(check).observe(el);
  check();
  watchBarOverflow(document.getElementById("topbar"));
  // Auf dem Telefon sind die Erträge eine eigene, schiebbare Zeile: dieselben Randmarken zeigen dort, wo es weitergeht.
  watchBarOverflow(el);
  // Kurz („Bevölkerung 2025 · Wirtschaft 2023“): der volle Datenstand steht im Tooltip und im Almanach.
  const turn = document.getElementById("turn");
  const st = standText(nation);
  turn.innerHTML = st.html;
  turn.title = st.full;
  turn.setAttribute("role", "note");
  turn.setAttribute("aria-label", `${t("topbar.stand.aria")}: ${st.full}`);
}

// Datenstand der Kopfzeile aus nation.json: Bevölkerung (year) und Wirtschaft (Erwerbstätige und BIP, employment_year
// und gdp_year) haben bei Eurostat verschiedene Jahre. Ein „Stand 2025“ neben Erträgen von 2023 wäre falsch
// (Schlussreview I1); sind die Jahre verschieden, stehen beide da. Fehlt ein Jahr, wird keines erfunden.
export function standText(nation) {
  const popY = nation.year ?? null;
  const econY = economyYears(nation);
  const full = [nation.vintage, nation.gdp_vintage ? t("panel.source.gdp", { v: nation.gdp_vintage }) : ""].filter(Boolean).join("; ");
  // Je Teil eine lange und eine kurze Schreibweise (CSS wählt nach Breite: .turn-l / .turn-s); die Jahre sind dieselben.
  const part = (key, y) => ({
    text: `${t(key)} ${y}`,
    html: `<span class="turn-l">${esc(t(key))} <b>${esc(y)}</b></span><span class="turn-s">${esc(t(`${key}.short`))} <b>${esc(y)}</b></span>`,
  });
  let parts = [];
  if (popY != null && econY && econY !== String(popY)) parts = [part("topbar.stand.pop", popY), part("topbar.stand.econ", econY)];
  else if (popY != null || econY) parts = [part("topbar.stand", popY ?? econY)];
  return { short: parts.map((p) => p.text).join(" · "), html: parts.map((p) => p.html).join(" · "), full };
}

// Eine seitlich schiebbare Leiste (auf dem Telefon die Ertragszeile und die Schnellwahl der Linsen): Die Enden mit mehr Inhalt bekommen .more-l / .more-r,
// damit CSS sie abblenden kann; ohne Hinweis wirken die Erträge nach dem zweiten oder dritten Wert abgeschnitten.
export function watchBarOverflow(bar) {
  if (!bar || bar.dataset.overflowWatch) return;
  bar.dataset.overflowWatch = "1";
  let raf = 0;
  const update = () => {
    raf = 0;
    const max = bar.scrollWidth - bar.clientWidth;
    bar.classList.toggle("more-l", max > 1 && bar.scrollLeft > 1);
    bar.classList.toggle("more-r", max > 1 && bar.scrollLeft < max - 1);
  };
  const queue = () => { if (!raf) raf = requestAnimationFrame(update); };
  bar.addEventListener("scroll", queue, { passive: true });
  addEventListener("resize", queue);
  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(queue);
    ro.observe(bar);
    for (const child of bar.children) ro.observe(child);
  }
  // Erweiterungen fügen später Knöpfe in die Leiste ein.
  if (typeof MutationObserver === "function") new MutationObserver(queue).observe(bar, { childList: true, subtree: true });
  queue();
}
