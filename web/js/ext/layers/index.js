// Map-art extension: tile improvements (motorways and major roads, railroads, ports, airports),
// military forts and restricted ground, wonders and protected land, and freight trade routes, each as a static layer
// drawn into the cached map (nothing animates; an idle map draws no frames), with a switch in the "Map" menu.
//
// Data: infrastructure.json, military.json, wonders.json and trade.json (loaded eagerly by main.js right after the
// first frame; app.loadData returns the same promise). What world.json `profile.disabled` switches off is neither
// requested nor drawn and gets no switch (toggleSpec, layersFor); a switch also appears only once its file has loaded
// (a missing file, null, leaves no dead switch). Defaults: roads, rail, ports & airports, military and wonders on
// (roads, rail and hubs only from the region view in: see each layer's minRpx), trade routes off.
import { createModel } from "./model.js";
import { makeLayers } from "./layers.js";
import { tips } from "./tips.js";
import { t } from "../../i18n.js";
import { isDisabled, enabledData } from "../../world.js";

// `file`: the data file (= module name in the profile's `disabled` list) a switch and its layers depend on.
const TOGGLES = [
  { id: "roads", file: "infrastructure", label: t("layer.roads"), icon: "t-road", def: true, title: t("layer.roads.title"), layers: ["roads"] },
  { id: "rail", file: "infrastructure", label: t("layer.rail"), icon: "t-rail", def: true, title: t("layer.rail.title"), layers: ["rail"] },
  { id: "hubs", file: "infrastructure", label: t("layer.hubs"), icon: "d-harbor", def: true, title: t("layer.hubs.title"), layers: ["hubs"] },
  { id: "military", file: "military", label: t("layer.military"), icon: "m-army", def: true, title: t("layer.military.title"), layers: ["forts", "restricted", "plates"] },
  { id: "wonders", file: "wonders", label: t("layer.wonders"), icon: "w-landmark", def: true, title: t("layer.wonders.title"), layers: ["wonders", "protected", "plates"] },
  { id: "trade", file: "trade", label: t("layer.trade"), icon: "t-trade", def: false, title: t("layer.trade.title"), layers: ["trade"] },
];
const FILES = [...new Set(TOGGLES.map((x) => x.file))];

/** The switches whose data file the profile has not switched off. */
export const toggleSpec = (w) => TOGGLES.filter((x) => !isDisabled(w, x.file));

/** The layers (from makeLayers) that at least one remaining switch controls. */
export function layersFor(w, layers) {
  const keep = new Set(toggleSpec(w).flatMap((x) => x.layers));
  return layers.filter((l) => keep.has(l.id));
}

export function install(app) {
  const model = createModel(app.w);
  const on = Object.fromEntries(TOGGLES.map((x) => [x.id, x.def]));
  const layers = layersFor(app.w, makeLayers(model, on, { tips, app }));
  for (const l of layers) app.registerStaticLayer(l);

  const addToggles = (file) => {
    for (const x of toggleSpec(app.w).filter((s) => s.file === file)) {
      app.ui.addMapToggle({
        id: x.id, label: x.label, icon: x.icon, title: x.title, default: x.def,
        get: () => on[x.id],
        set: (v) => {
          on[x.id] = !!v;
          app.requestDraw();
        },
      });
    }
  };
  const apply = (name, data) => {
    model.setData(name, data);
    if (data != null) addToggles(name);
    app.requestDraw();
  };
  for (const name of enabledData(app.w, FILES)) {
    if (app.data[name] !== undefined) apply(name, app.data[name]);
    else app.loadData(name).then((d) => apply(name, d), (err) => console.warn(`map layers: ${name} failed to load`, err));
  }

  // For debugging and the gallery: the model and switches.
  app.mapArt = { model, on, layers };
}
