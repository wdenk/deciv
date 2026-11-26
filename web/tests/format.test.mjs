import test from "node:test";
import assert from "node:assert/strict";
import { t, setTerms, term, fix } from "../js/i18n.js";
import { compact, money, dollars, int, pct, yieldValue, popShort } from "../js/format.js";
import { norm } from "../js/app/search.js";

// Intl setzt vor % und € ein geschütztes Leerzeichen (U+00A0); für den Vergleich normalisieren.
const n = (s) => s.replace(/[  ]/g, " ");

test("t", () => {
  assert.equal(t("nope.key"), "nope.key");
  assert.equal(t("test.hello", { name: "Ulm" }), "Hallo Ulm");
});
test("terms default and set", () => {
  assert.equal(term("l1"), "Bundesland");
  setTerms({ l1: "Region" });
  assert.equal(term("l1"), "Region");
  setTerms(null);
  assert.equal(term("l1"), "Bundesland");
});
test("fix", () => { assert.equal(fix(3.14159, 2), "3,14"); });

test("format de", () => {
  assert.equal(n(compact(1234567)), "1,2 Mio.");
  assert.equal(n(compact(3.4e9)), "3,4 Mrd.");
  assert.equal(n(money(3.4e9)), "3,4 Mrd. €");
  assert.equal(int(1234567), "1.234.567");
  assert.equal(n(pct(0.123)), "12,3 %");
  assert.equal(n(yieldValue({ unit: "eur" }, 3.4e9)), "3,4 Mrd. €");
  assert.equal(compact(null), "–");
  assert.equal(compact(NaN), "–");
  assert.equal(n(popShort(1234567)), "1,2 Mio.");
});

test("compact: kleine, negative und Randwerte", () => {
  assert.equal(compact(0), "0");
  assert.equal(compact(999), "999");
  assert.equal(compact(12.4), "12");
  assert.equal(n(compact(1500)), "1,5 Tsd.");
  assert.equal(n(compact(-1234567)), "-1,2 Mio.");
  assert.equal(compact(-5), "-5");
  assert.equal(n(compact(999600)), "1,0 Mio.");
  assert.equal(n(compact(123456)), "123 Tsd.");
  assert.equal(n(compact(2.5e12)), "2,50 Bio.");
});

test("dollars/int/pct/popShort", () => {
  assert.equal(n(dollars(1234.4)), "1.234 €");
  assert.equal(dollars(null), "–");
  assert.equal(int(null), "–");
  assert.equal(pct(null), "–");
  assert.equal(n(pct(0.5, 0)), "50 %");
  assert.equal(n(popShort(85000)), "85 Tsd.");
  assert.equal(n(popShort(12.3e6)), "12 Mio.");
  assert.equal(n(popShort(999600)), "1,0 Mio.");
  assert.equal(n(yieldValue({ unit: "t" }, 1500)), "1,5 Tsd.");
});

test("search norm", () => {
  assert.equal(norm("Gießen"), "giessen");
  assert.equal(norm("Giessen"), "giessen");
  assert.equal(norm("Köln"), "koln");
  assert.equal(norm("Koln"), "koln");
  assert.equal(norm("Halle (Saale)"), "halle saale");
  assert.equal(norm(null), "");
});

test("fehlend bleibt fehlend: null, undefined, NaN", () => {
  for (const v of [null, undefined, NaN]) {
    assert.equal(compact(v), "–");
    assert.equal(money(v), "–");
    assert.equal(dollars(v), "–");
    assert.equal(int(v), "–");
    assert.equal(pct(v), "–");
    assert.equal(popShort(v), "–");
    assert.equal(yieldValue({ unit: "eur" }, v), "–");
    assert.equal(yieldValue({ unit: "t" }, v), "–");
    assert.equal(fix(v, 2), "–");
  }
});
