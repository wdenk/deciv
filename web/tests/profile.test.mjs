// Das Web liest alle gebietsabhängigen Werte aus world.json.profile (Entwurf §6.1): keine zweite Liste im JS.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { isDisabled, enabledData, requireProfile, prepareWorld, setActiveProfile, activeProfile } from "../js/world.js";
import { activeModules } from "../js/ext/index.js";
import { Camera, cameraLimits } from "../js/camera.js";
import { onPlateau, inGreatBasin, pivotCountry, geoTable } from "../js/render/art/terrain.js";
import { minimapSize } from "../js/ui/minimap.js";
import { toggleSpec, layersFor } from "../js/ext/layers/index.js";
import { createModel } from "../js/ext/layers/model.js";

// Start values of P10b (= the constants the JS had before), the calibrated ones are in world.json.
const PROFILE_CITY = {
  dot: [[9, null], [18, 250000], [26, 100000]], tile_visible: [[6, 1000000], [9, 250000]],
  class_min: { town: 150000, city: 400000, metropolis: 1500000, megalopolis: 5000000 },
  spill_min_pop: 1500000, spill_div: 6, landkreis_weight: 1,
};
const PROFILE_BANNER = {
  pop_floor: [[5, 2000000], [8, 700000], [14, 250000], [24, 150000], [40, 100000], [70, 40000]],
  yields_rpx: 24, compact_rpx: 8, budget: { min: 6, per_area: 0.38, plate_area: { compact: 170 * 50, full: 200 * 62 } },
};
const WEB = {
  max_rpx: 150, portrait_zoom: 1.3, focus_city_min_rpx: 20, focus_state_max_rpx: 55, port_tiers_t: [50e6, 10e6],
  city: PROFILE_CITY, banner: PROFILE_BANNER,
};
const DE = {
  id: "de", radius: 8,
  disabled: ["cityView", "advisors", "citizens", "districts", "military", "trade", "disasters", "wonders"],
  terms: {}, art: { us_regions: false }, web: WEB,
};

test("isDisabled liest w.profile.disabled", () => {
  assert.equal(isDisabled({ profile: { disabled: ["military"] } }, "military"), true);
  assert.equal(isDisabled({ profile: { disabled: ["military"] } }, "trade"), false);
  assert.equal(isDisabled({ profile: null }, "military"), false);
  assert.equal(isDisabled({}, "military"), false);
});

test("enabledData lässt abgeschaltete Datendateien weg", () => {
  const w = { profile: DE };
  assert.deepEqual(enabledData(w, ["infrastructure", "military", "wonders", "trade"]), ["infrastructure"]);
  assert.deepEqual(enabledData({ profile: null }, ["military"]), ["military"]);
});

test("requireProfile bricht ohne Profilblock mit klarer Meldung ab", () => {
  assert.throws(() => requireProfile({ version: 2 }), /Profil/);
  assert.throws(() => requireProfile({ profile: null }), /Profil/);
  assert.throws(() => requireProfile({ profile: { disabled: [] } }), /Profil/); // Kamerawerte (web) fehlen
  assert.equal(requireProfile({ profile: DE }), DE);
});

test("requireProfile prüft jeden Schlüssel, den das Web liest, und nennt ihn", () => {
  const without = (path) => {
    const p = JSON.parse(JSON.stringify(DE));
    const keys = path.split(".");
    const last = keys.pop();
    delete keys.reduce((o, k) => o[k], p)[last];
    return { profile: p };
  };
  for (const key of ["disabled", "terms", "art", "art.us_regions", "web", "web.max_rpx", "web.portrait_zoom", "web.focus_city_min_rpx", "web.focus_state_max_rpx",
    "web.city", "web.city.dot", "web.city.tile_visible", "web.city.class_min", "web.city.class_min.town", "web.city.class_min.city",
    "web.city.class_min.metropolis", "web.city.class_min.megalopolis", "web.city.spill_min_pop", "web.city.spill_div", "web.city.landkreis_weight",
    "web.banner", "web.banner.pop_floor", "web.banner.yields_rpx", "web.banner.compact_rpx", "web.banner.budget",
    "web.banner.budget.min", "web.banner.budget.per_area", "web.banner.budget.plate_area",
    "web.banner.budget.plate_area.compact", "web.banner.budget.plate_area.full", "web.port_tiers_t"]) {
    assert.throws(() => requireProfile(without(key)), (e) => e.message.includes(`„${key}“`), `Schlüssel ${key}`);
  }
  // falscher Typ: Zahl als Text, NaN, 0, Text statt Wahrheitswert, Liste mit Nicht-Text
  const bad = (patch) => ({ profile: { ...DE, ...patch } });
  assert.throws(() => requireProfile(bad({ web: { ...WEB, max_rpx: "150" } })), /web\.max_rpx/);
  assert.throws(() => requireProfile(bad({ web: { ...WEB, portrait_zoom: NaN } })), /web\.portrait_zoom/);
  assert.throws(() => requireProfile(bad({ web: { ...WEB, focus_city_min_rpx: 0 } })), /web\.focus_city_min_rpx/);
  assert.throws(() => requireProfile(bad({ art: { us_regions: "false" } })), /art\.us_regions/);
  assert.throws(() => requireProfile(bad({ disabled: ["military", 3] })), /disabled/);
  assert.throws(() => requireProfile(bad({ terms: "Bundesland" })), /terms/);
  // Hafenstufen (P10d: aus model.js hierher): zwei positive Zahlen, absteigend
  for (const v of [[10e6, 50e6], [50e6], [50e6, 0], ["50e6", 10e6], null]) {
    assert.throws(() => requireProfile(bad({ web: { ...WEB, port_tiers_t: v } })), /web\.port_tiers_t/, JSON.stringify(v));
  }
  // Stufenlisten: aufsteigende Rpx, positive Einwohnerzahl (null nur bei city.dot)
  const city = (patch) => bad({ web: { ...WEB, city: { ...PROFILE_CITY, ...patch } } });
  assert.throws(() => requireProfile(city({ dot: [] })), /web\.city\.dot/);
  assert.throws(() => requireProfile(city({ dot: [[18, 1], [9, null]] })), /web\.city\.dot/);
  assert.throws(() => requireProfile(city({ tile_visible: [[6, null]] })), /web\.city\.tile_visible/);
  assert.throws(() => requireProfile(city({ landkreis_weight: 1.5 })), /landkreis_weight/);
  assert.throws(() => requireProfile(bad({ web: { ...WEB, banner: { ...PROFILE_BANNER, pop_floor: [[5, "2e6"]] } } })), /pop_floor/);
});

test("prepareWorld legt w.profile ab", () => {
  const world = JSON.parse(readFileSync(new URL("../data/world.json", import.meta.url)));
  assert.equal(requireProfile(world), world.profile); // die echte world.json erfüllt die strenge Prüfung
  const w = prepareWorld(world, [], {});
  assert.deepEqual(w.profile.disabled, world.profile.disabled);
  assert.equal(w.profile.web.max_rpx, world.profile.web.max_rpx);
  assert.equal(prepareWorld({ ...world, profile: undefined }, [], {}).profile, null);
});

test("activeModules entfernt abgeschaltete Erweiterungen nach Ordnername", () => {
  const list = ["./cityView/index.js", "./advisors/index.js", "./layers/index.js"];
  assert.deepEqual(activeModules(list, { profile: { disabled: ["advisors"] } }), ["./cityView/index.js", "./layers/index.js"]);
  assert.deepEqual(activeModules(list, { profile: DE }), ["./layers/index.js"]);
  assert.deepEqual(activeModules(list, { profile: null }), list);
});

test("Kamera- und Fokuswerte sind R-relativ", () => {
  const c = cameraLimits(DE, 8);
  assert.equal(c.maxScale, 18.75); // 150 Rpx / 8 km
  assert.equal(c.focusCityMin, 2.5); // 20 Rpx
  assert.equal(c.focusStateMax, 6.875); // 55 Rpx
  assert.equal(c.portraitZoom, 1.3);
  assert.equal(cameraLimits({ web: WEB }, 25).maxScale, 6); // dieselben Rpx bei R = 25 ergeben die Werte des Originals
  const cam = new Camera(767.5, 995, { maxScale: c.maxScale });
  assert.equal(cam.maxScale, 18.75);
  assert.equal(new Camera(1, 1).maxScale, Infinity); // kein eingebauter Zoomwert; snapshot.js und die Trailerbühne setzen eigene Grenzen
});

test("Nahzoom bleibt nach dem Fit erreichbar (maxScale > minScale)", () => {
  const cam = new Camera(767.5, 995, { maxScale: cameraLimits(DE, 8).maxScale });
  cam.resize(1440, 900);
  assert.ok(cam.fit(64, 64, 700, 930));
  assert.ok(cam.minScale < cam.fitScale && cam.fitScale < cam.maxScale);
  assert.equal(cam.clampScale(1e9), 18.75);
});

// --- Geländekunst: US-Regionen ----------------------------------------------------------------------------------
const gridStub = { size: 4, cols: 2, R: 8, cx: (i) => i * 14, cy: () => 0 };
const laea = { min_x: 4031.9, max_y: 3551.1, margin: 64, kind: "laea", epsg: 3035 };
const deWorld = (art) => ({ profile: { ...DE, art }, grid: gridStub, raw: { elev: [1800, 1800, 1800, 1800], projection: laea, margin: 64 } });

test("us_regions === false: kein Plateau, kein Great Basin, kein Pivot, keine Albers-Tabelle", () => {
  const w = deWorld({ us_regions: false });
  for (let i = 0; i < 4; i++) {
    assert.equal(onPlateau(w, i), false);
    assert.equal(inGreatBasin(w, i), false);
    assert.equal(pivotCountry(w, i), false);
  }
  assert.equal(geoTable(w), null);
});

test("Profil ohne art oder ohne us_regions: US-Kunst bleibt aus (nur ausdrücklich true schaltet sie ein)", () => {
  for (const art of [undefined, {}, { us_regions: null }, { us_regions: "true" }]) {
    const w = deWorld(art);
    assert.equal(onPlateau(w, 0), false, JSON.stringify(art));
    assert.equal(pivotCountry(w, 0), false, JSON.stringify(art));
    assert.equal(inGreatBasin(w, 0), false, JSON.stringify(art));
  }
  // ausdrücklich eingeschaltet (und LAEA, also ohne Albers-Tabelle): die Platzhalterregel für synthetische Welten greift
  const on = deWorld({ us_regions: true });
  assert.equal(pivotCountry(on, 0), true);
});

test("us_regions: true mit Albers-Projektion liefert die Geotabelle", () => {
  const w = deWorld({ us_regions: true });
  w.raw.projection = { min_x: -2350.1, max_y: 1559.2, margin: 200, kind: "albers" };
  assert.notEqual(geoTable(w), null);
});

test("LAEA-Projektion wird nie als Albers gelesen", () => {
  const w = deWorld({ us_regions: true }); // selbst wenn jemand die Regionen einschaltet
  assert.equal(geoTable(w), null);
});

test("ohne Profil (Dev-Galerie) bleibt das Verhalten wie im Original", () => {
  const w = { grid: gridStub, raw: { elev: [1800, 1800, 1800, 1800], margin: 64 } };
  assert.equal(inGreatBasin(w, 0), false);
  assert.equal(pivotCountry(w, 0), true); // keine Projektion bekannt: überall Pivot
  const us = { grid: { ...gridStub, R: 25, cols: 117, rows: 90, size: 117 * 90 }, raw: { elev: [], margin: 200 } };
  assert.notEqual(geoTable(us), null); // SHIPPED_PROJ der US-Karte
});

// --- Minimap ----------------------------------------------------------------------------------------------------
test("Minimap: Hochformat bleibt in 230 x 252 px", () => {
  const de = minimapSize({ width: 767.5, height: 995 });
  assert.ok(de.cssW <= 230 && de.cssH <= 252, JSON.stringify(de));
  assert.ok(de.cssH >= 250, "die Höhe wird ausgenutzt");
  const us = minimapSize({ width: 5002, height: 3301.7 });
  assert.equal(us.cssW, 230); // Querformat wie im Original
  assert.ok(Math.abs(de.k * 767.5 - de.cssW) < 1 && Math.abs(de.k * 995 - de.cssH) < 1);
});

// --- Kartenebenen -----------------------------------------------------------------------------------------------
test("Schalter der Kartenebenen: abgeschaltete Dateien erzeugen weder Schalter noch Ebene", () => {
  const w = { profile: DE };
  assert.deepEqual(toggleSpec(w).map((t) => t.id), ["roads", "rail", "hubs"]);
  assert.deepEqual(toggleSpec({ profile: null }).map((t) => t.id), ["roads", "rail", "hubs", "military", "wonders", "trade"]);
  const layers = ["roads", "rail", "protected", "restricted", "hubs", "forts", "wonders", "plates", "trade"].map((id) => ({ id }));
  assert.deepEqual(layersFor(w, layers).map((l) => l.id), ["roads", "rail", "hubs"]);
  // "plates" gehört zu military und wonders: bleibt, solange einer von beiden an ist
  const militaryOnly = { profile: { ...DE, disabled: ["wonders", "trade"] } };
  assert.deepEqual(layersFor(militaryOnly, layers).map((l) => l.id), ["roads", "rail", "restricted", "hubs", "forts", "plates"]);
});

// --- Städte und Banner (P10b) -----------------------------------------------------------------------------------
import { cityIsDot, cityTileVisible, cityClass, classOf, rankPop, metroSpill, CITY_CLASSES } from "../js/render/art/city.js";
import { popFloor, bannerOrder, drawBanners } from "../js/render/banners.js";
import { COVER } from "../js/terrain.js";

test("cityIsDot und popFloor lesen die Profilwerte (Startwerte = die alten JS-Konstanten)", () => {
  assert.equal(cityIsDot({ population: 2e5 }, 10, PROFILE_CITY), true);
  assert.equal(cityIsDot({ population: 2e5 }, 10, { ...PROFILE_CITY, dot: [[9, null]] }), false);
  assert.equal(cityIsDot({ population: 2e5 }, 8, PROFILE_CITY), true); // unter 9 Rpx alles Punkt
  assert.equal(cityIsDot({ population: 2e5 }, 30, PROFILE_CITY), false);
  assert.equal(popFloor(10, PROFILE_BANNER), 250000);
  assert.equal(popFloor(4, PROFILE_BANNER), 2e6);
  assert.equal(popFloor(80, PROFILE_BANNER), 0);
  assert.equal(cityTileVisible({ population: 5e5 }, 5, PROFILE_CITY), false);
  assert.equal(cityTileVisible({ population: 5e5 }, 7, PROFILE_CITY), true);
  assert.equal(cityClass(2e5, PROFILE_CITY).id, "town");
  assert.equal(cityClass(6e6, { ...PROFILE_CITY, class_min: { ...PROFILE_CITY.class_min, megalopolis: 7e6 } }).id, "metropolis");
  assert.ok(CITY_CLASSES.every((k) => k.min === undefined), "keine eingebauten Klassengrenzen");
});

test("ohne Profil werfen city.js und banners.js eine klare Meldung (kein eingebauter Wertesatz)", () => {
  setActiveProfile(null);
  assert.throws(() => activeProfile(), /Profil/);
  assert.throws(() => cityIsDot({ population: 1 }, 10), /Profil/);
  assert.throws(() => cityTileVisible({ population: 1 }, 10), /Profil/);
  assert.throws(() => popFloor(10), /Profil/);
  assert.throws(() => drawBanners({}, { scale: 1, w: 10, h: 10 }, { grid: { R: 8 } }, { cities: [] }, []), /Profil/);
});

test("das geladene Profil hat Vorrang: prepareWorld setzt es, die Funktionen lesen es", () => {
  const world = JSON.parse(readFileSync(new URL("../data/world.json", import.meta.url)));
  prepareWorld(world, [], {});
  assert.equal(activeProfile(), world.profile);
  const c = world.profile.web.city, b = world.profile.web.banner;
  const big = { population: 1e9 };
  assert.equal(cityIsDot(big, c.dot[0][0] - 0.01), c.dot[0][1] === null || big.population < c.dot[0][1]);
  assert.equal(popFloor(b.pop_floor[0][0] - 0.01), b.pop_floor[0][1]);
  assert.equal(popFloor(1e6), 0);
});

test("Rang: Landkreis-Banner zählen mit landkreis_weight, die kreisfreie Stadt vor dem Landkreis um sie", () => {
  const cfg = { ...PROFILE_CITY, landkreis_weight: 0.2 };
  const passau = { id: "DE222", population: 53039, county_kind: "kreisfrei" };
  const lkr = { id: "DE228", population: 194699, county_kind: "landkreis" };
  const metro = { id: "DE001MC", population: 5.4e6, county_kind: null };
  assert.equal(rankPop(lkr, cfg), 194699 * 0.2);
  assert.equal(rankPop(passau, cfg), 53039);
  assert.deepEqual(bannerOrder([metro, lkr, passau], cfg).map((o) => o.city.id), ["DE001MC", "DE222", "DE228"]);
  // Ein Landkreis wird nie als Großstadt gezeichnet
  assert.equal(classOf({ population: 4.5e5, county_kind: "landkreis" }, cfg).id, "village");
  assert.equal(classOf({ population: 4.5e5, county_kind: "kreisfrei" }, cfg).id, "city");
});

test("Spill folgt dem Footprint: nur urbane Footprint-Hexe ohne eigene Stadt, ab spill_min_pop", () => {
  const n = 10;
  const U = COVER.URBAN;
  const mk = (cities, cover) => ({
    grid: { size: n }, water: new Array(n).fill(0), cover, pct: { developed: [0, 0, 90, 40, 80, 0, 0, 0, 0, 0] },
    cityByCell: new Map(cities.map((c) => [c.cell, c])),
  });
  const cover = [U, 7, U, U, U, U, 7, 7, U, 7];
  const ruhr = { id: "DE038M", cell: 0, population: 5.1e6, footprint: [0, 1, 2, 3, 4, 5] };
  const dus = { id: "DE011M", cell: 5, population: 1.2e6, footprint: [5, 8] };
  const rural = { id: "DE80J", cell: 6, population: 2e6, county_kind: "landkreis", footprint: [6, 7, 9] };
  const s = metroSpill(mk([ruhr, dus, rural], cover), PROFILE_CITY);
  // Ruhr: urbane Footprint-Zellen 2, 3, 4 (nicht 1: Acker; nicht 5: eigene Stadt), nach Bebauung 2 (90), 4 (80), 3 (40)
  assert.deepEqual([...s.keys()].sort(), [2, 3, 4]);
  assert.equal(s.get(2).population, 5.1e6 / 6);
  assert.equal(s.get(4).population, 5.1e6 / 12);
  // spill_div aus dem Profil
  assert.equal(metroSpill(mk([ruhr], cover), { ...PROFILE_CITY, spill_div: 3 }).get(2).population, 5.1e6 / 3);
  assert.equal(s.get(3).of, ruhr);
  // Düsseldorf liegt unter spill_min_pop (1,5 Mio.), der ländliche Kreis hat keine urbane Zelle
  assert.ok(!s.has(8) && !s.has(7) && !s.has(9));
});

test("Spill prüft den Rang (rankPop), nicht die nackte Einwohnerzahl", () => {
  const U = COVER.URBAN;
  const w = {
    grid: { size: 3 }, water: [0, 0, 0], cover: [U, U, U], pct: null,
    cityByCell: new Map([[0, { id: "LK", cell: 0, population: 2e6, county_kind: "landkreis", footprint: [0, 1, 2] }]]),
  };
  assert.equal(metroSpill(w, { ...PROFILE_CITY, landkreis_weight: 0.2 }).size, 0);
  const w2 = { ...w, cityByCell: new Map([[0, { id: "M", cell: 0, population: 2e6, county_kind: null, footprint: [0, 1, 2] }]]) };
  assert.equal(metroSpill(w2, PROFILE_CITY).size, 2);
});

test("createModel liest die Hafenstufen aus w.profile und meldet ein fehlendes Profil mit Klartext (Galerie, Abnahmebefund 1)", () => {
  // Die Galerie baut künstliche Welten; ohne Profil im Weltobjekt gab es einen TypeError statt einer Meldung.
  assert.throws(() => createModel({ profile: null }), (e) => !(e instanceof TypeError) && /Profilblock/.test(e.message));
  assert.throws(() => createModel({ profile: { web: {} } }), (e) => !(e instanceof TypeError) && /Profilblock/.test(e.message));
  const m = createModel({ profile: DE });
  assert.deepEqual(m.ports, []);
});
