// Banner texts: the plates use format.js (de-DE) with its roll-over into the next unit, not ext/cityView/fmt.js
// (switched off in profile de, and its K/M/B regex never matches the German "Tsd."/"Mio.").
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { compact, popShort } from "../js/format.js";

const n = (s) => s.replace(/[  ]/g, " ");

test("banners.js holt die Zahlenformate aus format.js, nicht aus ext/cityView", () => {
  const src = readFileSync(new URL("../js/render/banners.js", import.meta.url), "utf8");
  assert.match(src, /import \{ compact, popShort \} from "\.\.\/format\.js";/);
  assert.doesNotMatch(src, /ext\/cityView/);
});

test("Überlauf in die nächste Einheit bei deutschen Formaten", () => {
  // Werte, die erst durch das Runden die nächste Einheit erreichen: nie "1.000 Tsd.", "1.000 Mio." oder "1.000"
  assert.equal(n(compact(999.6)), "1 Tsd.");
  assert.equal(n(compact(-999.6)), "-1 Tsd.");
  assert.equal(n(compact(999600)), "1,0 Mio.");
  assert.equal(n(compact(999950)), "1,0 Mio.");
  assert.equal(n(compact(999.96e6)), "1,0 Mrd.");
  assert.equal(n(popShort(999600)), "1,0 Mio.");
  assert.equal(n(popShort(999.96e6)), "1,0 Mrd.");
  for (const v of [999.6, 999600, 999950, 999.96e6, 999.996e9]) assert.doesNotMatch(compact(v), /^-?1\.000/, `compact(${v})`);
  for (const v of [999.6, 999600, 999950, 999.96e6]) assert.doesNotMatch(popShort(v), /^-?1\.000/, `popShort(${v})`);
  // knapp darunter bleibt die kleinere Einheit
  assert.equal(n(compact(999.4)), "999");
  assert.equal(n(popShort(999499)), "999 Tsd.");
  assert.equal(n(compact(999499)), "999 Tsd.");
});
