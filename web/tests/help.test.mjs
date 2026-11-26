// Die Hilfe nennt nur Bedienwege, die es in dieser Fassung gibt (Abnahmebefund 2): Einträge eines abgeschalteten
// Moduls erscheinen nicht, im zweiten Abschnitt (ohne Abschaltliste) kommen sie wieder.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { helpRows } from "../js/app/help.js";
import { setTerms, t } from "../js/i18n.js";

const world = JSON.parse(readFileSync(new URL("../data/world.json", import.meta.url), "utf8"));
const de = { profile: world.profile };
const texts = (w) => helpRows(w).flatMap(([, rs]) => rs.map(([, text]) => text));
setTerms(world.profile.terms);

test("Hilfe der Deutschland-Fassung: keine Stadtansicht (cityView ist abgeschaltet)", () => {
  assert.ok(de.profile.disabled.includes("cityView"));
  assert.ok(!texts(de).includes(t("help.city")));
  assert.ok(!texts(de).some((x) => /Stadtansicht/.test(x)));
});

test("Hilfe: ohne Abschaltliste erscheint der Eintrag zur Stadtansicht wieder", () => {
  const all = { profile: { ...de.profile, disabled: [] } };
  assert.ok(texts(all).includes(t("help.city")));
  assert.equal(texts(all).length, texts(de).length + 1);
  assert.deepEqual(texts({ profile: null }), texts(all)); // ohne Profil ist nichts abgeschaltet
});

test("Hilfe: jede Gruppe hat Einträge, jede Zeile Tasten und Text", () => {
  for (const [title, rs] of helpRows(de)) {
    assert.ok(title && rs.length > 0);
    for (const [keys, text] of rs) assert.ok(keys.length > 0 && text);
  }
});
