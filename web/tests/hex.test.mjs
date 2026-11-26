// web/js/hex.js gegen die goldenen Fälle aus tests/fixtures/hex_cases.json (dieselbe Datei prüft test_hexgrid.py
// gegen pipeline/core/hexgrid.py). Der 8-km-Fall (Profil de) steht in "more_cases".
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { makeGrid } from "../js/hex.js";

const data = JSON.parse(readFileSync(new URL("../../tests/fixtures/hex_cases.json", import.meta.url)));
const sets = [data, ...(data.more_cases ?? [])];

test("die Fixture enthält den 8-km-Fall", () => {
  assert.ok(sets.some((s) => s.grid.radius === 8));
});

for (const set of sets) {
  test(`hex.js: Gitter mit R = ${set.grid.radius}, ${set.grid.cols} x ${set.grid.rows}`, () => {
    const g = makeGrid(set.grid);
    for (const c of set.cell_at) assert.equal(g.cellAt(c.x, c.y), c.cell, JSON.stringify(c));
    for (const c of set.center) {
      assert.ok(Math.abs(g.cx(c.cell) - c.x) < 1e-6 && Math.abs(g.cy(c.cell) - c.y) < 1e-6, JSON.stringify(c));
    }
    for (const c of set.neighbours) {
      const ns = [0, 1, 2, 3, 4, 5].map((d) => g.neighbour(c.cell, d)).filter((j) => j >= 0);
      assert.deepEqual([...ns].sort((a, b) => a - b), [...c.neighbours].sort((a, b) => a - b), JSON.stringify(c));
    }
  });
}
