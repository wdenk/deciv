import { esc } from "../format.js";
import { t } from "../i18n.js";
import { icon, glyph } from "./icon.js";
import { statDefs, fmtStat } from "./yieldReport.js";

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
  // Kurz („Stand 2025“): der volle Datenstand steht im Tooltip und im Almanach, damit die Knöpfe rechts nie verdrängt werden.
  const turn = document.getElementById("turn");
  const full = [nation.vintage, nation.gdp_vintage ? t("panel.source.gdp", { v: nation.gdp_vintage }) : ""].filter(Boolean).join("; ");
  turn.innerHTML = `${esc(t("topbar.stand"))} <b>${esc(nation.year ?? "")}</b>`;
  turn.title = full;
  turn.setAttribute("role", "note");
  turn.setAttribute("aria-label", `${t("topbar.stand.aria")}: ${full}`);
}

// Handys scrollen die ganze Leiste seitlich. Die Enden mit mehr Inhalt bekommen .more-l / .more-r, damit CSS sie
// abblenden kann: ohne Hinweis wirken die Erträge nach dem zweiten oder dritten Wert abgeschnitten.
function watchBarOverflow(bar) {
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
