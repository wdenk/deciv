// Banners: plate texts in German formats (format.js with its roll-over), and the count budget (rank order, the
// budget ends the choice, a plate that does not fit is skipped).
import test from "node:test";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { compact, popShort } from "../js/format.js";
import { setActiveProfile } from "../js/world.js";
import { drawBanners, bannerBudget, landAreaPx } from "../js/render/banners.js";

const n = (s) => s.replace(/[  ]/g, " ");

const CITY = {
  dot: [[9, null], [18, 200000], [26, 50000]], tile_visible: [[6, 1000000], [9, 150000]],
  class_min: { town: 30000, city: 400000, metropolis: 1500000, megalopolis: 5000000 },
  spill_min_pop: 1000000, spill_div: 6, landkreis_weight: 0.2,
};
const BANNER = { pop_floor: [[8, 240000], [14, 100000], [24, 45000]], yields_rpx: 24, compact_rpx: 8, budget: { min: 3, per_area: 1e-9, plate_area: { compact: 8500, full: 12400 } } };
const profile = (banner = BANNER) => setActiveProfile({ web: { city: CITY, banner } });

/** A 2D context that paints nothing and records every fillText. */
function mockCtx() {
  const texts = [];
  const grad = { addColorStop() {} };
  const t = {};
  const ctx = new Proxy(t, {
    get(_, k) {
      if (k in t) return t[k];
      if (k === "texts") return texts;
      if (k === "measureText") return (s) => ({ width: String(s).length * 6 });
      if (k === "fillText") return (s) => texts.push(String(s));
      if (k === "createLinearGradient" || k === "createRadialGradient") return () => grad;
      if (k === "getTransform") return undefined;
      return () => {};
    },
    set(_, k, v) { t[k] = v; return true; },
  });
  return ctx;
}

/** A world whose city k stands at screen point pts[k] (camera = identity), every cell German land. */
function scene(pts, pops) {
  const cities = pts.map((p, k) => ({ id: `c${k}`, name: `Stadt${k}`, cell: k, population: pops[k], county_kind: null, capital: false }));
  const w = {
    grid: { R: 10, size: pts.length, cx: (i) => pts[i][0], cy: (i) => pts[i][1] },
    raw: { owner: pts.map(() => 0) }, stateColor: [[120, 130, 140]], cityByCell: new Map(), dim: null,
  };
  const cam = { scale: 1, x: 0, y: 0, w: 2000, h: 1200, toScreen: (x, y) => [x, y] };
  const order = [...cities].sort((a, b) => b.population - a.population);
  return { w, cam, cities, state: { cities: order } };
}

test("Bannertext: Einwohnerzahl mit deutschem Überlauf (999.600 → 1,0 Mio.)", () => {
  profile();
  const { w, cam, state } = scene([[500, 500]], [999600]);
  const ctx = mockCtx();
  const hits = drawBanners(ctx, cam, w, state, []);
  assert.equal(hits.length, 1);
  const texts = ctx.texts.map(n);
  assert.ok(texts.includes("1,0 Mio."), texts.join(" | "));
  assert.ok(!texts.some((s) => /1\.000/.test(s)), texts.join(" | "));
});

test("Überlauf in die nächste Einheit bei deutschen Formaten", () => {
  assert.equal(n(compact(999.6)), "1 Tsd.");
  assert.equal(n(compact(-999.6)), "-1 Tsd.");
  assert.equal(n(compact(999600)), "1,0 Mio.");
  assert.equal(n(compact(999950)), "1,0 Mio.");
  assert.equal(n(compact(999.96e6)), "1,0 Mrd.");
  assert.equal(n(popShort(999600)), "1,0 Mio.");
  assert.equal(n(popShort(999.96e6)), "1,0 Mrd.");
  assert.equal(n(popShort(999.5e9)), "1,0 Bio.");
  for (const v of [999.6, 999600, 999950, 999.96e6, 999.996e9]) {
    assert.doesNotMatch(compact(v), /^-?1\.000/, `compact(${v})`);
    assert.doesNotMatch(popShort(v), /^-?1\.000/, `popShort(${v})`);
  }
  assert.equal(n(compact(999.4)), "999");
  assert.equal(n(popShort(999499)), "999 Tsd.");
  assert.equal(n(popShort(999.4e9)), "999 Mrd.");
});

test("Budget: min plus per_area Platten je Plattenfläche sichtbaren eigenen Landes", () => {
  const cfg = { budget: { min: 6, per_area: 0.5, plate_area: { compact: 170 * 50, full: 200 * 62 } } };
  assert.equal(bannerBudget(0, true, cfg), 6);
  assert.equal(bannerBudget(170 * 50 * 10, true, cfg), 11);
  assert.equal(bannerBudget(200 * 62 * 10, false, cfg), 11);
  // die Plattenfläche kommt aus dem Profil (P10d), nicht aus einer Konstante im JS
  const big = { budget: { min: 6, per_area: 0.5, plate_area: { compact: 170 * 50 * 2, full: 200 * 62 * 2 } } };
  assert.equal(bannerBudget(170 * 50 * 10, true, big), 9);
  // Profil de: dieselben Budgets wie mit der früheren Konstante PLATE_AREA {170×50, 200×62}
  const de = JSON.parse(readFileSync(new URL("../data/world.json", import.meta.url))).profile.web.banner;
  for (const px of [0, 1e4, 1.234e5, 4.4e5, 9.9e5, 2.5e6]) {
    for (const compact of [true, false]) {
      const old = Math.round(de.budget.min + (px / (compact ? 170 * 50 : 200 * 62)) * de.budget.per_area);
      assert.equal(bannerBudget(px, compact, de), old, `${px} ${compact}`);
    }
  }
  // Landfläche: nur eigene Zellen (owner >= 0) mit Mittelpunkt im Bild, je Hex 3·√3/2·Rpx²
  const w = { grid: { R: 10, size: 4, cx: (i) => [10, 20, 5000, 30][i], cy: () => 10 }, raw: { owner: [0, 3, 0, -2] } };
  const cam = { scale: 1, x: 0, y: 0, w: 100, h: 100, toScreen: (x, y) => [x, y] };
  assert.ok(Math.abs(landAreaPx(w, cam) - 2 * 1.5 * Math.sqrt(3) * 100) < 1e-6);
});

test("Das Budget beendet die Auswahl: genau so viele Banner wie das Budget, in Rangfolge", () => {
  profile(); // budget.min 3, per_area ~0
  const pts = [[200, 200], [700, 200], [1200, 200], [200, 700], [700, 700], [1200, 700]];
  const { w, cam, state } = scene(pts, [9e5, 8e5, 7e5, 6e5, 5e5, 4e5]);
  const hits = drawBanners(mockCtx(), cam, w, state, []);
  assert.deepEqual(hits.map((h) => h.city.population), [9e5, 8e5, 7e5]);
});

test("Ein Banner ohne Platz wird übersprungen, der nächste im Rang rückt nach", () => {
  profile();
  // drei Städte auf einem Punkt: die erste über, die zweite unter der Stadt, die dritte findet keinen Platz
  const pts = [[500, 500], [500, 500], [500, 500], [1500, 500], [1500, 1000]];
  const { w, cam, state } = scene(pts, [9e5, 8e5, 7e5, 6e5, 5e5]);
  const hits = drawBanners(mockCtx(), cam, w, state, []);
  assert.deepEqual(hits.map((h) => h.city.population), [9e5, 8e5, 6e5]);
  for (let i = 0; i < hits.length; i++) for (let j = i + 1; j < hits.length; j++) {
    const a = hits[i], b = hits[j];
    assert.ok(!(a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h), "keine Überdeckung");
  }
});
