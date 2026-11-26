// Das Web liest alle gebietsabhängigen Werte aus world.json.profile (Entwurf §6.1): keine zweite Liste im JS.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { isDisabled, enabledData, requireProfile, prepareWorld } from "../js/world.js";
import { activeModules } from "../js/ext/index.js";
import { Camera, cameraLimits } from "../js/camera.js";
import { onPlateau, inGreatBasin, pivotCountry, geoTable } from "../js/render/art/terrain.js";
import { minimapSize } from "../js/ui/minimap.js";
import { toggleSpec, layersFor } from "../js/ext/layers/index.js";

const WEB = {
  max_rpx: 150, portrait_zoom: 1.3, focus_city_min_rpx: 20, focus_state_max_rpx: 55, port_tiers_t: [50e6, 10e6],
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
  for (const key of ["disabled", "terms", "art", "art.us_regions", "web", "web.max_rpx", "web.portrait_zoom", "web.focus_city_min_rpx", "web.focus_state_max_rpx"]) {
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
