import test from "node:test";
import assert from "node:assert/strict";
import { t, setTerms, term, fix } from "../js/i18n.js";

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
