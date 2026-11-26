import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import core from "../js/i18n/de.js";
import ui from "../js/i18n/de_ui.js";
import { t, setTerms } from "../js/i18n.js";
import { money, yieldValue } from "../js/format.js";
import { fmtStat, statDefs, buildReport, count3, economyYears } from "../js/ui/yieldReport.js";
import { formatLensValue, formatLensTick, lensTexts, resolutionName } from "../js/ui/lenses.js";
import { cityTipLine, resourceSource, lensTipHtml } from "../js/ui/tooltip.js";
import { powerText, energyHtml } from "../js/ui/statePanel.js";
import { lensScaleText } from "../js/ui/pedia.js";
import { standText } from "../js/ui/topbar.js";
import { svgIcon, hasIcon } from "../js/icons.js";
import { yieldGrid, amenities, industries, gdpRow, popLine, growthSpan, signedPct, cityKind, kindLabel } from "../js/ui/infoPanel.js";

const json = (name) => JSON.parse(readFileSync(new URL(`../data/${name}.json`, import.meta.url), "utf8"));
const nation = json("nation");
const cities = json("cities");
const states = json("states");
const lensFile = json("lenses");
const n = (s) => String(s).replace(/[  ]/g, " "); // geschütztes Leerzeichen normalisieren

setTerms(null);

test("Wörterbuch: ein Schlüssel steht nur in einer Datei (de.js ∩ de_ui.js = ∅)", () => {
  const both = Object.keys(core).filter((k) => k in ui);
  assert.deepEqual(both, []);
});

test("Wörterbuch: jeder in ui/*.js und app/search.js benutzte Schlüssel ist definiert", () => {
  const dict = { ...core, ...ui };
  const files = ["cityPanel", "infoPanel", "lenses", "pedia", "statePanel", "tooltip", "topbar", "yieldReport"].map((f) => `../js/ui/${f}.js`);
  files.push("../js/app/search.js");
  const missing = [];
  for (const f of files) {
    const src = readFileSync(new URL(f, import.meta.url), "utf8");
    for (const m of src.matchAll(/\bt\(\s*"([a-z0-9_.]+)"/g)) if (!(m[1] in dict)) missing.push(`${f}: ${m[1]}`);
  }
  assert.deepEqual(missing, []);
  // dynamisch gebildete Schlüssel
  for (const k of ["metro", "landkreis", "kreisfrei", "kreis"]) assert.ok(`kind.${k}` in dict && `kind.short.${k}` in dict, k);
  for (const k of ["hex", "raster_1km", "nuts3", "nuts2"]) assert.ok(`lens.res.${k}` in dict, k);
  for (const p of ["about", "yields", "states", "terrain", "lenses", "resources", "sources"]) assert.ok(`pedia.page.${p}` in dict, p);
});

test("Gold hat überall ein Euro-Zeichen: Daten führen die Einheit eur", () => {
  const gold = nation.yields.find((y) => y.key === "gold");
  assert.equal(gold.unit, "eur");
  const def = statDefs(nation).find((d) => d.key === "gold");
  assert.match(n(fmtStat(def, def.value)), /^4,22 Bio\. €$/);
  assert.match(n(yieldValue(gold, nation.nation.yields.gold)), /Bio\. €$/);
  assert.match(n(money(cities[0].gdp)), / Mrd\. €$/);
  assert.match(n(fmtStat({ unit: "workers" }, 570000)), /^570 Tsd\.$/);
});

test("Kopfleiste: Kennzahl ohne Wert bekommt keinen Knopf", () => {
  const keys = statDefs(nation).map((d) => d.key);
  assert.deepEqual(keys, ["population", "food", "production", "gold", "science", "culture"]);
  assert.equal(nation.nation.unemployment, null);
});

test("Linsenformate: eur, pct, years, float, int, category auf Deutsch", () => {
  const by = Object.fromEntries(lensFile.lenses.map((l) => [l.id, l]));
  assert.match(n(formatLensValue(by.gdp_per_capita, 45123)), /^45\.123 €$/);
  assert.equal(n(formatLensValue(by.age65, 0.253)), "25 %");
  assert.equal(n(formatLensValue(by.unemployment, 0.045)), "4,5 %");
  assert.equal(n(formatLensValue(by.life_expectancy, 81.34)), "81,3 Jahre");
  assert.equal(n(formatLensValue(by.density, 123)), "123 Einw./km²");
  assert.equal(n(formatLensValue(by.pop_change, -3.25)), "−3,3 ‰ je Jahr");
  assert.equal(formatLensValue(by.density, null), "keine Daten");
  assert.equal(formatLensValue(by.density, NaN), "keine Daten");
  // Skalenmarken: nur die Zahl, ≤ / ≥ an den Enden, „0“ statt „0,0“
  assert.equal(n(formatLensTick(by.age65, 0, 0)), "≤ 19 %");
  assert.equal(n(formatLensTick(by.age65, 1, 4)), "≥ 32 %");
  assert.equal(n(formatLensTick(by.cropland, 0, 0)), "0 %");
  assert.ok(!/Einw/.test(formatLensTick(by.density, 0.5, 2)), "Skalenmarke ohne lange Einheit");
  assert.ok(!/(\$|NaN|undefined)/.test(lensFile.lenses.map((l) => formatLensValue(l, l.domain?.[1] ?? 1)).join("|")));
});

test("Legende: Auflösung je Linse, Datenjahr aus year oder aus dem Präfix, Vorbehalt bleibt lesbar", () => {
  const by = Object.fromEntries(lensFile.lenses.map((l) => [l.id, l]));
  assert.equal(resolutionName(by.unemployment), "NUTS-2-Region");
  assert.equal(resolutionName(by.density), "Kreis");
  assert.equal(resolutionName(by.forest), "Kartenzelle");
  assert.equal(resolutionName({ resolution: "raster_1km" }), "1-km-Raster, auf Kreise gemittelt");
  assert.equal(resolutionName({ resolution: "gibtsnicht" }), "");
  for (const l of lensFile.lenses) assert.notEqual(resolutionName(l), "", l.id);
  const a = lensTexts(by.unemployment);
  assert.equal(a.year, 2025);
  assert.ok(!a.desc.startsWith("Datenstand"));
  assert.equal(lensTexts({ description: "Datenstand 2025: x", year: 2024 }).year, 2024); // year hat Vorrang
  assert.deepEqual(lensTexts({ description: "ohne Präfix" }), { desc: "ohne Präfix", year: null, stand: null });
  // Präfix mit Stichtag oder Monat wird ebenfalls entfernt (bei 7 von 22 Linsen), der Datenstand steht nur einmal
  const age = lensTexts(by.age);
  assert.equal(age.stand, "15.05.2022");
  assert.equal(age.year, 2022);
  assert.equal(lensTexts(by.broadband).stand, "Juni 2026");
  for (const l of lensFile.lenses) assert.ok(!/^Datenstand/.test(lensTexts(l).desc), l.id);
  assert.equal(lensTexts(by.forest).stand, "2021"); // kein Präfix: Jahr aus dem Feld year
  assert.equal(lensFile.lenses.length, 22);
  assert.ok(by.unemployment.note.includes("NUTS-2-Region"));
});

test("Panels: Nullfelder erscheinen als „–“, nie als NaN, $ oder leer", () => {
  const city = cities.find((c) => c.id === "DE001MC");
  const html = [
    yieldGrid(nation, city.yields, city.ranks, cities.length, "tip"),
    amenities({ ...city, unemployment: 0.045 }, nation.nation), // ein Wert da: die vier fehlenden erscheinen als „–“
    industries(city, nation),
    gdpRow(city),
    popLine(city, growthSpan(city, nation.nation)),
  ].join("\n");
  assert.ok(!/(NaN|undefined|\$|null)/.test(html), html.match(/.{20}(NaN|undefined|\$|null).{20}/)?.[0]);
  assert.match(n(html), /<b>–<\/b>/); // Arbeitslosenquote, Einkommen … sind null
  assert.match(n(html), /Platz 1 von 260/);
  assert.match(n(html), /nur Bundesländer/); // Wissenschaft/Kultur der Stadt
  assert.ok(!/\bof\b|Yields|people|employed/.test(html));
});

test("Panels: Rang nennt die tatsächliche Zahl, auch bei Ländern (16)", () => {
  const st = states[0];
  const html = yieldGrid(nation, st.yields, st.ranks, states.length, "tip");
  assert.match(n(html), /Platz \d+ von 16/);
  const ofs = [...html.matchAll(/Platz \d+ von (\d+)/g)].map((m) => m[1]);
  assert.ok(ofs.length >= 3 && ofs.every((x) => x === "16"), ofs.join());
});

test("Orte: Art je Eintrag (Metropolregion, Landkreis, kreisfreie Stadt)", () => {
  assert.equal(kindLabel(cities.find((c) => c.metro)), "Metropolregion");
  assert.equal(kindLabel(cities.find((c) => c.county_kind === "landkreis")), "Landkreis");
  assert.equal(kindLabel(cities.find((c) => c.county_kind === "kreisfrei")), "Kreisfreie Stadt");
  assert.equal(cityKind({ metro: false }), "kreis");
});

test("Wachstum: deutsche Zahl, null bleibt leer", () => {
  assert.equal(n(signedPct(0.034)), "+3,4 %");
  assert.equal(n(signedPct(-0.012)), "−1,2 %");
  assert.equal(signedPct(null), "–");
  assert.equal(growthSpan({ growth: null }), "");
  assert.match(n(growthSpan({ growth: 0.034, growth_years: [2021, 2025] })), /▲ 3,4 %.*seit 2021/);
});

test("Ertragsbericht: alle Berichte bauen, keine NaN/undefined, Gold mit €", () => {
  const data = { nation, states, cities, lenses: lensFile.lenses };
  for (const d of statDefs(nation)) {
    const rep = buildReport(d.key, data);
    assert.ok(rep, d.key);
    const text = JSON.stringify(rep, (k, v) => (k === "def" ? undefined : v));
    assert.ok(!/(NaN|undefined|\$)/.test(text), `${d.key}: ${text.match(/.{20}(NaN|undefined|\$).{20}/)?.[0]}`);
  }
  assert.match(n(buildReport("gold", data).totalText), /€$/);
  const pop = buildReport("population", data);
  assert.equal(pop.boards.modes.length, 1); // „am schnellsten wachsend“ entfällt ohne Wachstumsdaten
});

test("Ertragsbericht: Wissenschaft und Kultur nur Länder und Bund, keine sv-Zahlen, Städte mit Erklärung", () => {
  const data = { nation, states, cities, lenses: lensFile.lenses };
  for (const key of ["science", "culture"]) {
    const rep = buildReport(key, data);
    assert.ok(rep.total > 0);
    assert.equal(rep.breakdown, null); // sv_jobs ist in A1 null: nichts zu zeigen
    for (const m of rep.boards.modes) {
      assert.ok(m.states.length > 0);
      assert.equal(m.cities.length, 0);
    }
    assert.match(rep.boards.citiesNote, /nur für Bundesländer und den Bund/);
    assert.ok(rep.boards.modes[0].states.length <= 8 && rep.boards.modes[0].states[0].rank === 1);
  }
  // mit gefüllten sv-Feldern (spätere Quelle) erscheint die Aufschlüsselung, geteilt durch sv_employed; null → keine Division
  const filled = structuredClone(nation);
  filled.nation.sv_employed = 1000000;
  filled.nation.sv_jobs = { J: 100000, M: 200000, R: null };
  const sci = buildReport("science", { nation: filled, states, cities, lenses: [] });
  assert.equal(sci.breakdown.groups[0].rows.length, 2);
  assert.match(n(sci.breakdown.groups[0].rows[1].sub), /20,0 % der SV-Beschäftigten/);
  assert.equal(buildReport("culture", { nation: filled, states, cities, lenses: [] }).breakdown, null); // R ist null
});

test("Ertragsbericht: Rangliste enthält Städte und Kreise, Art im Untertitel", () => {
  const rep = buildReport("food", { nation, states, cities, lenses: lensFile.lenses });
  const abs = rep.boards.modes.find((m) => m.id === "abs");
  assert.equal(abs.cities.length, 8);
  assert.ok(abs.cities.every((r) => /Metropolregion|Landkreis|kreisfrei/.test(r.sub)));
  assert.equal(rep.lens.id, "cropland");
});

test("count3: deutsche Einheiten", () => {
  assert.equal(n(count3(1234567)), "1,23 Mio.");
  assert.equal(n(count3(4.219e12)), "4,22 Bio.");
  assert.equal(n(count3(12345)), "12,3 Tsd.");
  assert.equal(count3(null), "–");
});

test("Wörterbuch: auch Schlüssel aus Tabellen und Ternären sind definiert (jedes gepunktete Kleinbuchstaben-Literal)", () => {
  const dict = { ...core, ...ui };
  const files = ["cityPanel", "infoPanel", "lenses", "pedia", "statePanel", "tooltip", "topbar", "yieldReport"].map((f) => `../js/ui/${f}.js`);
  files.push("../js/app/search.js", "../js/app/api.js");
  const missing = [];
  for (const f of files) {
    const src = readFileSync(new URL(f, import.meta.url), "utf8");
    for (const m of src.matchAll(/"((?:[a-z0-9_]+\.)+[a-z0-9_]+)"/g)) {
      const k = m[1];
      if (/^(\d+\.)+\d+$/.test(k) || /\.(js|json|css)$/.test(k) || /^(button|a|div|span)\./.test(k)) continue; // Zahlen, Dateinamen, CSS-Selektoren
      if (!(k in dict)) missing.push(`${f}: ${k}`);
    }
  }
  assert.deepEqual(missing, []);
  // ADVISOR_FOR-Beschriftungen und SV_LABEL sind Schlüssel
  for (const k of ["adv.people", "adv.economy", "adv.land", "adv.economy.farming", "adv.economy.manufacturing", "adv.energy", "adv.knowledge", "adv.prosperity", "sv.J", "sv.M", "sv.R"]) assert.ok(k in dict, k);
});

test("Hex-Tooltip nennt die Art (Landkreis, Kreisfreie Stadt, Metropolregion)", () => {
  const celle = cities.find((c) => c.id === "DE931");
  assert.match(n(cityTipLine(celle)), /Landkreis Celle<\/b> <span class="muted">· 172 Tsd\. Einwohner/);
  assert.match(cityTipLine(cities.find((c) => c.id === "DED41")), /Kreisfreie Stadt Chemnitz/);
  assert.match(cityTipLine(cities.find((c) => c.id === "DE001MC")), /Berlin \(Metropolregion\)/);
  assert.match(cityTipLine({ name: "X", population: 1000 }), /<b>X<\/b>/); // ohne full: Name
});

test("Landeshauptstadt im Hex-Tooltip und im Stadtpanel (state_capital, P10d)", () => {
  assert.equal(t("panel.stateCapital"), "Landeshauptstadt");
  const kiel = cities.find((c) => c.name === "Kiel");
  assert.equal(kiel.state_capital, true);
  // Korrekturrunde 1: bei einer Metropolregion ist der Ort gemeint, nicht die Region
  assert.match(n(cityTipLine(kiel)), /Kiel \(Metropolregion\)<\/b>.*mit Landeshauptstadt Kiel/);
  assert.doesNotMatch(n(cityTipLine(kiel)), /· Landeshauptstadt/);
  const town = { name: "Schwerin", full: "Kreisfreie Stadt Schwerin", metro: false, state_capital: true, population: 98000 };
  assert.match(n(cityTipLine(town)), /· Landeshauptstadt/);
  assert.doesNotMatch(n(cityTipLine(town)), /mit Landeshauptstadt/);
  assert.doesNotMatch(cityTipLine(cities.find((c) => c.id === "DE931")), /Landeshauptstadt/);
  // genau die Städte, die nach einer Landeshauptstadt heißen (Potsdam liegt in der Metropolregion Berlin)
  const caps = cities.filter((c) => c.state_capital).map((c) => c.name).sort();
  assert.deepEqual(caps, ["Berlin", "Bremen", "Dresden", "Düsseldorf", "Erfurt", "Hamburg", "Hannover", "Kiel", "Magdeburg",
    "Mainz", "München", "Saarbrücken", "Schwerin", "Stuttgart", "Wiesbaden"].sort());
  const panel = readFileSync(new URL("../js/ui/cityPanel.js", import.meta.url), "utf8");
  assert.match(panel, /state_capital[^\n]*capitalText\(city\)/);
});

test("Ressourcen-Tooltip: Quelle und Stand aus dem Feld vintage des Typs", () => {
  const res = json("resources");
  const by = Object.fromEntries(res.types.map((x) => [x.id, x]));
  assert.equal(resourceSource(by.wind), by.wind.vintage);
  assert.match(resourceSource(by.wind), /^MaStR, Stand \d{4}-\d{2}-\d{2}$/);
  assert.equal(resourceSource(by.coal_plant), "OPSD, Stand 2020-10-01");
  assert.equal(resourceSource({ vintage: "X, Stand 2000-01-01" }), "X, Stand 2000-01-01");
  // kein Rückfall auf die Beschreibung (P10d)
  assert.equal(resourceSource({ description: "… Quelle: MaStR, Stand 2026-11-26. …" }), "");
  assert.equal(resourceSource(null), "");
});

test("Kein sichtbares Dollarzeichen: Wörterbücher, Icon, Ersatz-Emoji", () => {
  for (const [k, v] of Object.entries({ ...core, ...ui })) assert.ok(!v.includes("$"), `${k}: ${v}`);
  assert.ok(!svgIcon("l-income").includes("v19.2"), "l-income ist kein Dollar-Strich mehr");
  assert.match(svgIcon("l-income"), /h10\.6/); // Euro: zwei Querbalken
  for (const f of ["../js/ui/infoPanel.js", "../js/ui/lenses.js", "../js/ui/yieldReport.js", "../js/ui/pedia.js", "../js/format.js"]) {
    const src = readFileSync(new URL(f, import.meta.url), "utf8");
    assert.ok(!src.includes("💵"), f);
    assert.ok(!/"\$"|"\$ |'\$'/.test(src), f);
  }
});

test("Länderpanel: Energiezeilen mit Stand ihrer Quelle, keine Summe über gemischte Stände (Schlussreview I4)", () => {
  assert.equal(energyHtml(null, null), "");
  assert.equal(energyHtml(undefined, null), "");
  assert.equal(n(powerText(12345)), "12,3 GW");
  assert.equal(n(powerText(850)), "850 MW");
  assert.equal(powerText(null), "–");
  const types = new Map([
    ["wind", { name: "Windpark", icon: "r-wind", emoji: "🌬️", vintage: "MaStR, Stand 2026-11-26", mapped: { vintage: "MaStR, Stand 2026-11-26" } }],
    ["coal_plant", { name: "Kohlekraftwerk", icon: "r-coal_plant", emoji: "🏭", vintage: "OPSD, Stand 2020-10-01", mapped: { vintage: "OPSD, Stand 2020-10-01" } }],
    ["solar", { name: "Solarenergie", icon: "r-solar", emoji: "☀️" }], // ohne Stand: nichts erfinden
  ]);
  const html = n(energyHtml({ unit: "MW", total: 3200, by_type: { wind: 3000, solar: 200, coal_plant: 14400, gas_plant: 0 }, plants: { wind: 4, solar: 1 }, note: "x" }, { typeById: types }));
  assert.match(html, /Windpark/);
  assert.match(html, /1 Anlage(?!n)/); // Singular bei einer Anlage (Korrekturrunde 1: Anlagen mit Koordinate)
  assert.match(html, /4 Anlagen/);
  assert.ok(!/gas_plant/.test(html), "Typen mit 0 MW entfallen");
  assert.ok(!/Leistung zusammen/.test(html) && !/3,2 GW|17,6 GW/.test(html), "keine Summenzeile über Stände 2020 und 2026");
  // Stand je Zeile aus dem Typ (resources.json), nicht aus dem Text
  const rowOf = (name) => rowOf2(html, name);
  assert.match(rowOf("Kohlekraftwerk"), /OPSD, Stand 2020-10-01/);
  assert.ok(!/MaStR/.test(rowOf("Kohlekraftwerk")));
  assert.match(rowOf("Windpark"), /MaStR, Stand 2026-11-26/);
  assert.ok(!/Stand/.test(rowOf("Solarenergie")), "Typ ohne Stand: keine erfundene Angabe");
  assert.match(html, /nicht der Kraftwerksbestand des Landes/);
  assert.match(html, /ohne veröffentlichte Koordinate fehlen/);
  assert.match(html, /Windparks auf See gehören zu keinem Land/);
  assert.ok(!/als Symbol auf der Karte/.test(html), "nicht mehr an die Symbolschwelle gebunden");
  assert.ok(!/\b20[12]\d\b/.test(t("state.energy.hint")), "kein festes Jahr im Hinweistext");
  assert.equal(t("state.energy.title"), "Kraftwerke mit veröffentlichtem Standort");
  assert.match(n(energyHtml({ unit: "MW", total: 0, by_type: { wind: 0 }, plants: {} }, null)), /Keine Anlage/);
  // echte Daten: Bremen und Baden-Württemberg haben Leistung, auch wo kein Symbol steht
  for (const abbr of ["HB", "BW"]) assert.ok(states.find((x) => x.abbr === abbr).energy.total > 0, abbr);
  // echte Daten: jede Zeile jedes Landes trägt den Stand ihres Typs aus resources.json
  const res = json("resources");
  const typeById = new Map(res.types.map((x) => [x.id, x]));
  for (const st of states) {
    if (!st.energy) continue;
    const h = n(energyHtml(st.energy, { typeById }));
    assert.ok(!/Leistung zusammen/.test(h), st.abbr);
    for (const [id, v] of Object.entries(st.energy.by_type)) {
      if (!(v > 0)) continue;
      const ty = typeById.get(id);
      assert.match(rowOf2(h, ty.name), new RegExp(ty.mapped.vintage.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")), `${st.abbr} ${id}`);
    }
  }
});

function rowOf2(h, name) {
  const r = h.split('<div class="stat-row">').find((x) => x.includes(name)) ?? "";
  return r.split("</div>")[0];
}

test("Almanach: Einheit der Skala steht nur einmal", () => {
  const by = Object.fromEntries(lensFile.lenses.map((l) => [l.id, l]));
  const d = n(lensScaleText(by.density));
  assert.equal((d.match(/km²/g) || []).length, 1, d); // „… 39 bis 1,4 Tsd. (Einwohner je km²)“: Einheit nur in der Klammer
  assert.ok(!/Einw\./.test(d), d);
  const g = n(lensScaleText(by.gdp_per_capita));
  assert.equal((g.match(/€/g) || []).length, 2, g); // zwei Werte mit €, Klammer nur „je Einwohner“
  assert.equal(lensScaleText(by.religion), "");
});

test("Jeder Ressourcentyp hat ein eigenes Icon (P10d: Biomasse, Windkraft auf See)", () => {
  const res = json("resources");
  for (const ty of res.types) assert.ok(hasIcon(ty.icon), `${ty.id}: ${ty.icon}`);
  const by = Object.fromEntries(res.types.map((x) => [x.id, x]));
  assert.equal(by.biomass.icon, "r-biomass");
  assert.equal(by.wind_offshore.icon, "r-wind_offshore");
  assert.notEqual(svgIcon("r-wind_offshore"), svgIcon("r-wind"));
});

test("Kopfzeile: Bevölkerungsjahr und Wirtschaftsjahr stehen beide da, wenn sie sich unterscheiden (Schlussreview I1)", () => {
  const s = standText(nation);
  assert.equal(nation.year, 2025);
  assert.equal(nation.nation.employment_year, 2023);
  assert.equal(nation.nation.gdp_year, 2023);
  assert.equal(n(s.short), "Bevölkerung 2025 · Wirtschaft 2023");
  assert.ok(s.full.includes(nation.vintage), "voller Text nennt den Datenstand aus nation.json");
  // gleiche Jahre: kurz wie bisher, ein Jahr
  const gleich = { ...nation, year: 2023 };
  assert.equal(n(standText(gleich).short), "Stand 2023");
  // zwei Wirtschaftsjahre (Erwerbstätige, BIP) erscheinen beide
  const zwei = { ...nation, nation: { ...nation.nation, gdp_year: 2024 } };
  assert.equal(n(standText(zwei).short), "Bevölkerung 2025 · Wirtschaft 2023/2024");
  // Jahre fehlen: nichts erfinden
  const leer = { ...nation, year: null, nation: { ...nation.nation, employment_year: null, gdp_year: null } };
  assert.equal(standText(leer).short, "");
  // kurze Schreibweisen (CSS bis 1380 px) und deren Schlüssel; dynamisch gebildet, daher hier geprüft
  const dict = { ...core, ...ui };
  for (const k of ["topbar.stand", "topbar.stand.pop", "topbar.stand.econ"]) assert.ok(k in dict && `${k}.short` in dict, k);
  assert.match(standText(nation).html, /turn-l.*turn-s/);
});

test("Linsen-Tooltip: NUTS-2- und Raster-Linsen nennen ihre Auflösung unter dem Wert, Hex- und Kreislinsen nicht (Schlussreview I2)", () => {
  const by = Object.fromEntries(lensFile.lenses.map((l) => [l.id, l]));
  const plain = (h) => n(h.replace(/<br>/g, " | ").replace(/<[^>]+>/g, ""));
  assert.match(plain(lensTipHtml(by.unemployment, 0.031)), /Arbeitslosenquote: 3,1 % \| Wert der NUTS-2-Region$/);
  assert.match(plain(lensTipHtml(by.rent, 7.2)), /\| 1-km-Raster, auf Kreise gemittelt$/);
  assert.ok(!plain(lensTipHtml(by.density, 123)).includes("|"), "Kreislinse: keine Zusatzzeile");
  assert.ok(!plain(lensTipHtml(by.forest, 0.4)).includes("|"), "Hex-Linse: keine Zusatzzeile");
  // jede der 22 Linsen: Zusatzzeile genau dann, wenn die Auflösung nuts2 oder raster_1km ist; auch bei fehlendem Wert
  for (const l of lensFile.lenses) {
    const h = lensTipHtml(l, null);
    assert.equal(h.includes("<br>"), l.resolution === "nuts2" || l.resolution === "raster_1km", l.id);
    assert.ok(plain(h).includes("keine Daten"), l.id);
  }
  const dict = { ...core, ...ui };
  for (const k of ["nuts2", "raster_1km"]) assert.ok(`tip.lens.${k}` in dict, k);
});

test("Vorläufige Eurostat-Werte: Ertragsberichte sagen es, Jahr aus nation.json (Schlussreview I5)", () => {
  const data = { nation, states, cities, lenses: lensFile.lenses };
  assert.equal(economyYears(nation), "2023");
  for (const key of ["gold", "food", "production", "science", "culture"]) {
    const rep = buildReport(key, data);
    const hit = rep.context.filter((c) => /vorläufig/.test(c));
    assert.equal(hit.length, 1, key);
    assert.match(hit[0], /2023/);
    assert.match(hit[0], /nicht je Wert/);
  }
  // Einwohner sind nicht betroffen (Bevölkerung 1.1.2025 ist endgültig)
  assert.ok(!buildReport("population", data).context.some((c) => /vorläufig/.test(c)));
  // Jahr kommt aus den Daten, nicht aus dem Text
  const anders = structuredClone(nation);
  anders.nation.gdp_year = 2024;
  assert.match(buildReport("gold", { ...data, nation: anders }).context.join("|"), /2023\/2024/);
  assert.ok(!/20[12]\d/.test(t("rep.provisional")) && !/20[12]\d/.test(t("pedia.yields.flags")));
  // Almanach: eigener Absatz zu vorläufigen und unsicheren Werten, auch zu den Arbeitslosenquoten
  assert.match(t("pedia.yields.flags", { y: "2023" }), /vorläufig/);
  assert.match(t("pedia.yields.flags", { y: "2023" }), /wenig zuverlässig/);
  assert.match(t("pedia.lenses.flags"), /wenig zuverlässig/);
});

test("Panels: ohne Wohlstandswerte keine Leerzeilen „–“, nur der Satz; mit einem Wert alle fünf Zeilen (Schlussreview M1)", () => {
  const city = cities.find((c) => c.id === "DE001MC");
  const leer = amenities(city, nation.nation);
  assert.ok(!leer.includes("stat-row"), "keine fünf Zeilen mit „–“");
  assert.match(n(leer), /keine Quelle/);
  // jedes echte Stadt- und Länderpanel: dieselbe Antwort
  for (const o of [...cities, ...states]) assert.ok(!amenities(o, nation.nation).includes("stat-row"), o.id || o.abbr);
  // mit einem gefüllten Wert (spätere Quelle) erscheinen die Zeilen; die übrigen fehlenden bleiben „–“, nie 0
  const mit = n(amenities({ ...city, unemployment: 0.045 }, nation.nation));
  assert.equal((mit.match(/class="stat-row"/g) || []).length, 5);
  assert.match(mit, /4,5 %/);
  assert.ok(!/keine Quelle/.test(mit));
  assert.equal((mit.match(/<b>–<\/b>/g) || []).length, 4);
});
