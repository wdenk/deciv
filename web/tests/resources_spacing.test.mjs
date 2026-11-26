// Ausdünnung der Ressourcensymbole auf schmalen Bildschirmen (render/map.js resourceSpacing): auf dem Rechner wie bisher,
// auf dem Telefon weniger und etwas kleinere Symbole je Zoomstufe, ohne die Rangfolge zu ändern.
import test from "node:test";
import assert from "node:assert/strict";
import { resourceSpacing, resourceIconSize, RESOURCE_MIN_RPX } from "../js/render/map.js";
import { smoothstep } from "../js/color.js";

const ZOOMS = [3, 8, 11, 12, 16, 19.6, 24, 26, 30, 40, 42, 60, 120];

test("ohne compact bleibt die Verteilung wie vor der Ausdünnung", () => {
  for (const Rpx of ZOOMS) {
    const s = resourceSpacing(Rpx);
    const overview = Rpx < RESOURCE_MIN_RPX;
    // die Werte, die drawResources vorher fest im Code hatte
    const gap = overview ? 1.6 ** 2 : (1.3 - 0.45 * smoothstep(13, 30, Rpx)) ** 2;
    const perCell = overview ? 1 : Rpx < 26 ? 1 : Rpx < 42 ? 2 : 3;
    assert.equal(s.gap, gap, `gap bei ${Rpx}`);
    assert.equal(s.perCell, perCell, `perCell bei ${Rpx}`);
    assert.equal(s.scale, 1);
    assert.equal(s.badges, !overview && Rpx >= 24);
  }
});

test("compact: nie mehr Symbole je Hexfeld, mehr Abstand und kleinere Symbole", () => {
  for (const Rpx of ZOOMS) {
    const d = resourceSpacing(Rpx), c = resourceSpacing(Rpx, { compact: true });
    assert.ok(c.perCell <= d.perCell, `perCell bei ${Rpx}`);
    assert.ok(c.gap >= d.gap, `gap bei ${Rpx}`);
    assert.ok(c.scale <= 1 && c.scale > 0.5, `scale bei ${Rpx}`);
    if (Rpx >= RESOURCE_MIN_RPX) assert.ok(c.gap > d.gap && c.scale < 1, `dünnt bei ${Rpx} aus`);
    else assert.deepEqual(c, d, `Übersicht bei ${Rpx} unverändert`);
  }
});

// Nachgestellt wie in drawResources: Kandidaten nach Rang sortiert, gierig gesetzt, wenn frei.
function place(cands, Rpx, compact) {
  const { gap, scale } = resourceSpacing(Rpx, { compact });
  const placed = [];
  for (const c of cands) {
    const r = (resourceIconSize(Rpx, c.norm) * scale) / 2;
    if (placed.every((p) => (p.x - c.x) ** 2 + (p.y - c.y) ** 2 > (p.r + r) ** 2 * gap)) placed.push({ ...c, r });
  }
  return placed;
}

test("compact dünnt eine dichte Reihe aus und behält die größten Standorte", () => {
  const Rpx = 19.6;
  const step = Math.sqrt(3) * Rpx; // Abstand benachbarter Hexfelder in px
  // 12 Standorte in benachbarten Feldern, Rang = Größe (norm), absteigend sortiert wie in drawResources
  const cands = Array.from({ length: 12 }, (_, k) => ({ id: k, x: k * step, y: 0, norm: [0.9, 0.2, 0.7, 0.1, 0.5, 0.3, 0.8, 0.15, 0.6, 0.25, 0.4, 0.05][k] }))
    .sort((a, b) => b.norm - a.norm);
  const desk = place(cands, Rpx, false), phone = place(cands, Rpx, true);
  assert.equal(desk.length, 12, "auf dem Rechner passt jedes Feld");
  assert.ok(phone.length < desk.length && phone.length >= 4, `Telefon: ${phone.length}`);
  assert.equal(phone[0].id, 0, "der größte Standort bleibt");
  // Jeder weggelassene Standort weicht einem größeren, der in der Nähe steht.
  const kept = new Set(phone.map((p) => p.id));
  for (const c of cands) {
    if (kept.has(c.id)) continue;
    assert.ok(phone.some((p) => p.norm > c.norm && Math.abs(p.x - c.x) < 3 * step), `Standort ${c.id}`);
  }
});

test("compact dünnt weit hineingezoomt nicht mehr aus", () => {
  const Rpx = 60;
  const step = Math.sqrt(3) * Rpx;
  const cands = Array.from({ length: 8 }, (_, k) => ({ id: k, x: k * step, y: 0, norm: 1 - k / 10 }));
  assert.equal(place(cands, Rpx, true).length, 8);
});
