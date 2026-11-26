// Keyboard & mouse cheat-sheet.
import { icon } from "../ui/icon.js";
import { t } from "../i18n.js";

const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");
const MOD = isMac ? "⌘" : t("help.k.mod");

// Tastenbeschriftungen und Texte stehen in i18n/de.js; die Tasten selbst (WASD, L, R, Esc) bleiben wie sie sind.
const rows = () => [
  [t("help.g.move"), [
    [[t("help.k.drag"), "←↑→↓", "WASD"], t("help.pan")],
    [[t("help.k.scroll"), "+", "–"], t("help.zoom")],
    [[t("help.k.dblclick")], t("help.dblzoom")],
    [[t("help.k.twofingers")], t("help.pinch")],
    [[t("help.k.minimap")], t("help.minimap")],
  ]],
  [t("help.g.explore"), [
    [[t("help.k.clickcity")], t("help.city")],
    [[t("help.k.clickland")], t("help.land")],
    [["/", `${MOD} K`], t("help.search")],
    [["L", "Shift L"], t("help.lens")],
    [[t("help.k.legend")], t("help.legend")],
    [["R"], t("help.res")],
  ]],
  [t("help.g.panels"), [
    [["?"], t("help.helpkey")],
    [["Esc"], t("help.esc")],
  ]],
];

export function initHelp() {
  const modal = document.getElementById("help");
  if (!modal) return { open() {}, close() {}, get isOpen() { return false; } };
  const card = modal.querySelector(".help-card");
  let restore = null;
  card.innerHTML = `
    <button class="icon-btn help-close" data-close aria-label="${t("help.close")}">${icon("close", "✕", { size: 13 })}</button>
    <h2 id="help-title">${icon("help", "?", { size: 22 })}<span>${t("help.title")}</span></h2>
    <div class="help-cols">${rows().map(([title, rs]) => `
      <section><h3>${title}</h3>${rs.map(([keys, what]) => `
        <div class="help-row"><span class="keys">${keys.map((k) => `<kbd>${k}</kbd>`).join("")}</span><span>${what}</span></div>`).join("")}
      </section>`).join("")}</div>
    <p class="help-foot">${t("help.foot")}</p>`;

  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restore && document.contains(restore)) restore.focus();
    restore = null;
  };
  modal.addEventListener("click", (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  });
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    e.preventDefault(); // the only focusable control is the close button
    card.querySelector("[data-close]").focus();
  });

  return {
    open() {
      if (!modal.hidden) return;
      restore = document.activeElement;
      modal.hidden = false;
      card.querySelector("[data-close]").focus();
    },
    close,
    toggle() { modal.hidden ? this.open() : close(); },
    get isOpen() { return !modal.hidden; },
  };
}
