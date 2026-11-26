// Teilen-Bild: die Beschriftung über dem Namen passt zur Art des Orts (Abnahmebefund 4): Metropolregion, Landkreis,
// kreisfreie Stadt statt durchweg „STADT“; Bundesländer heißen wie im Rest der Oberfläche.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { selectionLabel } from "../js/app/share.js";
import { setTerms } from "../js/i18n.js";

const world = JSON.parse(readFileSync(new URL("../data/world.json", import.meta.url), "utf8"));
const cities = JSON.parse(readFileSync(new URL("../data/cities.json", import.meta.url), "utf8"));
const byId = (id) => cities.find((c) => c.id === id);
setTerms(world.profile.terms);

test("Teilen-Bild: Metropolregion, Landkreis und kreisfreie Stadt tragen ihre Art", () => {
  assert.equal(selectionLabel({ kind: "city", name: "Berlin", city: byId("DE001MC") }), "Metropolregion");
  assert.equal(selectionLabel({ kind: "city", name: "Celle", city: byId("DE931") }), "Landkreis");
  assert.equal(selectionLabel({ kind: "city", name: "Wilhelmshaven", city: byId("DE945") }), "Kreisfreie Stadt");
});

test("Teilen-Bild: jedes Banner der Daten bekommt eine der drei Arten, nie „Stadt“", () => {
  const labels = new Set(cities.map((c) => selectionLabel({ kind: "city", name: c.name, city: c })));
  assert.deepEqual([...labels].sort(), ["Kreisfreie Stadt", "Landkreis", "Metropolregion"]);
});

test("Teilen-Bild: Land und Ort ohne Datensatz", () => {
  assert.equal(selectionLabel({ kind: "state", name: "Niedersachsen" }), "Bundesland");
  assert.equal(selectionLabel({ kind: "city", name: "Irgendwo" }), "Stadt");
});
