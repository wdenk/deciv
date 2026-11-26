// Hover tooltips for the map-art layers (HTML strings; every data value is escaped). Each says where the number comes
// from and the caveat that matters for it. Ports and airports are the live ones; the fort, range, wonder and route
// tips belong to modules the Germany profile switches off (profile.disabled) and are kept German for when they return.
import { esc, compact, int, pct } from "../../format.js";
import { FORT_KINDS, fortKind, WONDER_KINDS } from "../../render/art/sites.js";
import { MODE_STYLE } from "../../render/art/improvements.js";

const NB = "\u00a0";
const muted = (s) => `<span class="muted">${s}</span>`;
const num = (n) => (n == null || !Number.isFinite(n) ? "–" : compact(n));
const tonnes = (n) => (n == null || !Number.isFinite(n) ? "–" : `${compact(n)}${NB}t`);
const sign = (x) => (x > 0 ? "+" : x < 0 ? "−" : "±");

// Dollar amounts only occur in the switched-off US-era modules (wonders, trade); no conversion is implied.
const usd = (n) => (n == null || !Number.isFinite(n) ? "–" : `${compact(n)}${NB}US-$`);

const HUB_NAME = { L: "Großflughafen", M: "Mittlerer Flughafen", S: "Kleiner Flughafen", N: "Regionalflughafen" };

export const tips = {
  port(p) {
    const lines = [
      `<b>${esc(p.name)}</b> ${muted(`Seehafen${p.state ? `, ${esc(p.state)}` : ""}`)}`,
      `Rang ${esc(p.rank)} nach Umschlag unter den Seehäfen · <b>${tonnes(p.tons)}</b> (${esc(p.year ?? "")})`,
    ];
    if (p.inward != null || p.outward != null) lines.push(`Eingang ${tonnes(p.inward)} · Ausgang ${tonnes(p.outward)}`);
    lines.push(muted("Eurostat, Güterumschlag der Seehäfen in metrischen Tonnen; Binnenhäfen fehlen. Ort aus UN/LOCODE oder Natural Earth, nur ungefähr."));
    return lines.join("<br>");
  },
  airport(a) {
    const lines = [`<b>${esc(a.iata || a.id)} · ${esc(a.name)}</b> ${muted(esc([a.city, a.state].filter(Boolean).join(", ")))}`];
    lines.push(a.hub ? esc(HUB_NAME[a.hub] || a.hub) : "Nur Fracht gemeldet (keine Fluggastzahl)");
    if (a.passengers != null) {
      let ch = "";
      if (a.passengers_prev > 0) {
        const r = a.passengers / a.passengers_prev - 1;
        ch = ` (${sign(r)}${pct(Math.abs(r))} gegenüber ${esc(a.year - 1)})`;
      }
      lines.push(`<b>${num(a.passengers)}</b> Fluggäste ${esc(a.year)}${ch}`);
    }
    if (a.cargo_t != null) lines.push(`Fracht ${tonnes(a.cargo_t)}`);
    lines.push(muted("Eurostat: Fluggäste (avia_paoa) und Fracht (avia_gooa); Ort aus OurAirports."));
    return lines.join("<br>");
  },
  fort(f, m) {
    const comp = m.data.military?.components?.find((c) => c.id === f.component);
    const name = comp?.name || FORT_KINDS[fortKind(f.component)]?.name || "Wehrstandort";
    const tier = { major: "Großer Standort", base: "Stützpunkt", site: "Standort" }[f.tier] || "";
    const status = { act: "", semi: " · teilweise aktiv", care: " · Erhaltungszustand" }[f.status] ?? "";
    const lines = [
      `<b>${esc(f.name)}</b> ${muted(esc(f.state || ""))}`,
      `${esc(name)}${f.joint ? " · gemeinsamer Standort" : ""} · ${esc(tier)}${esc(status)}`,
    ];
    if (f.area_km2 != null) lines.push(`Gelände ${int(f.area_km2)} km²`);
    lines.push(muted("Nach Geländefläche bemessen; zur Personalstärke liegen keine Angaben vor."));
    return lines.join("<br>");
  },
  range(r, m) {
    const comp = m.data.military?.components?.find((c) => c.id === r.component);
    return [
      `<b>${esc(r.name)}</b> ${muted(esc(r.state || ""))}`,
      `Sperrgebiet · ${esc(comp?.name || "")} · ${int(r.area_km2)} km²`,
      muted("Eines der 30 größten Übungsgelände, auf den Hexen eingezeichnet, die es bedeckt."),
    ].join("<br>");
  },
  wonder(x, m) {
    const k = WONDER_KINDS[x.kind]?.name || "Wunder";
    const rule = m.data.wonders?.rules?.find((r) => r.id === x.rule);
    const mt = x.metrics || {};
    const lines = [`<b>${esc(x.name)}</b> ${muted(esc([x.state].filter(Boolean).join("")))}`];
    if (x.kind === "university") {
      lines.push(`${esc(k)} · Rang ${esc(x.rank)} nach Forschungsausgaben`);
      if (mt.rd_usd != null) lines.push(`F&amp;E ${usd(mt.rd_usd)} (${esc(mt.year)})${mt.federal_usd != null ? `, davon ${pct(mt.federal_usd / mt.rd_usd, 0)} vom Bund` : ""}`);
      if (mt.enrollment != null) lines.push(`${int(mt.enrollment)} Studierende (${esc(mt.enrollment_year)})`);
    } else if (x.curated) {
      lines.push(`${esc(k)} · von Hand ausgewählt (nicht nach Daten gereiht)`);
      if (mt.visits != null) lines.push(`${num(mt.visits)} Besuche (${esc(mt.year)})`);
      if (mt.designated) lines.push(`Denkmal seit ${esc(mt.designated)}`);
    } else {
      lines.push(`${esc(k)} · Rang ${esc(x.rank)} nach Besuchen${mt.unit_type ? ` unter ${esc(mt.unit_type === "National Park" ? "den Nationalparks" : "den übrigen Schutzgebieten")}` : ""}`);
      if (mt.visits != null) lines.push(`<b>${num(mt.visits)}</b> Besuche (${esc(mt.year)})${mt.visits_of ? ` ${muted(`(${esc(mt.visits_of)})`)}` : ""}`);
      if (mt.area_km2 != null) lines.push(`${int(mt.area_km2)} km²`);
    }
    if (rule?.text) lines.push(muted(esc(rule.text)));
    return lines.join("<br>");
  },
  route(rt, m) {
    const r = rt.route;
    const t = m.data.trade || {};
    const a = rt.a?.short || rt.a?.name || r.a, b = rt.b?.short || rt.b?.name || r.b;
    const modes = Object.entries(r.modes || {}).filter(([, v]) => v >= 0.05).sort((p, q) => q[1] - p[1])
      .map(([k, v]) => `${esc(MODE_STYLE[k]?.label || k)} ${Math.round(v * 100)}${NB}%`).join(" · ");
    const com = t.commodities?.[r.top_commodity];
    const lines = [
      `<b>${esc(a)} ⇄ ${esc(b)}</b> ${muted(`Handelsroute, Rang ${esc(r.rank)}`)}`,
      `<b>${usd(r.value_musd * 1e6)}</b> Fracht im Jahr, ${tonnes(r.tons_k * 1e3)} (Schätzung ${esc(t.year ?? "")})`,
    ];
    if (modes) lines.push(modes);
    if (com) lines.push(`Wichtigstes Gut: ${esc(com)}`);
    lines.push(muted("Beide Richtungen summiert. Als Bogen zwischen den größten Städten der Zonen gezeichnet: Erfasst sind Start und Ziel der Fracht, nicht ihr Weg."));
    return lines.join("<br>");
  },
};
