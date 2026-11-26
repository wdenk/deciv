import ast
import dataclasses
import json
import os
import subprocess
import sys
from dataclasses import replace
import unittest
from pathlib import Path
from unittest import mock

from pipeline import check
from pipeline.build import BUILDERS, counties
from pipeline.core import profile
from pipeline.sources import SOURCES

EXPECTED_SOURCES = {
    "acs", "bea_gdp", "bls_qcew", "cbsa_delineation", "cdc_places", "census_boundaries",
    "census_gazetteer", "dmdc", "eia_860m", "eia_coal", "eia_shale_plays", "faf5", "ipeds",
    "mirta", "msha_mines", "nlcd", "noaa_billion", "nps", "nps_visits", "nrhp_nhl", "nsf_herd",
    "oldcc", "openfema", "pep", "transport_hubs", "usrc_2020",
}


class SkeletonTest(unittest.TestCase):
    def test_default_is_de(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(profile.get().id, "de")

    def test_unknown_profile_raises(self):
        with mock.patch.dict(os.environ, {profile.ENV: "xx"}, clear=True):
            with self.assertRaises(ValueError):
                profile.get()

    def test_disabled_modules(self):
        self.assertEqual(
            profile.DE.disabled,
            ("cityView", "advisors", "citizens", "districts", "military", "trade", "disasters", "wonders"),
        )

    def test_disabled_sources_exact(self):
        self.assertEqual(len(profile.DE.disabled_sources), 26)
        self.assertEqual(set(profile.DE.disabled_sources), EXPECTED_SOURCES)
        self.assertNotIn("etopo", profile.DE.disabled_sources)
        self.assertNotIn("natural_earth", profile.DE.disabled_sources)


class DiscoveryTest(unittest.TestCase):
    # Obermenge statt exakter Menge: spätere Pakete fügen Builder und Quellen hinzu,
    # ohne diese Datei zu ändern. Abgeschaltetes darf nie auftauchen.
    def test_active_builders(self):
        self.assertLessEqual(
            {"world", "cities", "counties", "infrastructure", "lenses", "resources", "states", "catalog"},
            set(BUILDERS),
        )
        self.assertFalse(set(BUILDERS) & set(profile.DE.disabled))

    def test_active_sources(self):
        ids = {s.id for s in SOURCES}
        self.assertLessEqual({"etopo", "natural_earth", "natural_earth_roads"}, ids)
        self.assertFalse(ids & set(profile.DE.disabled_sources))

    def test_builder_checks_skip_disabled(self):
        names = {n for n, _ in check.builder_checks()}
        self.assertFalse(names & set(profile.DE.disabled))

    def test_broken_disabled_module_does_not_disturb_discovery(self):
        # Künstlicher Modulname in der Abschaltliste, dessen Import scheitern würde.
        import importlib
        import pkgutil
        import sys
        import tempfile
        from pathlib import Path

        from pipeline import build as build_pkg
        from pipeline import sources as sources_pkg

        fake = "zz_broken_fixture"
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / f"{fake}.py").write_text("raise RuntimeError('Import darf nicht passieren')\n")
            patched = replace(profile.DE, disabled=profile.DE.disabled + (fake,),
                              disabled_sources=profile.DE.disabled_sources + (fake,))
            with mock.patch.dict(profile.PROFILES, {"de": patched}):
                for pkg in (build_pkg, sources_pkg):
                    with mock.patch.object(pkg, "__path__", list(pkg.__path__) + [d]):
                        if pkg is build_pkg:
                            self.assertNotIn(fake, build_pkg._discover())
                            self.assertNotIn(fake, {n for n, _ in check.builder_checks()})
                        else:
                            sources_pkg._discover()
                self.assertNotIn(f"pipeline.build.{fake}", sys.modules)
                self.assertNotIn(f"pipeline.sources.{fake}", sys.modules)


BUILD_DIR = Path(__file__).resolve().parent.parent / "pipeline" / "build"


class ImportChainTest(unittest.TestCase):
    def test_no_disabled_imports(self):
        for mod in ("counties", "lenses"):
            tree = ast.parse((BUILD_DIR / f"{mod}.py").read_text())
            froms = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.level == 1}
            self.assertFalse(froms & set(profile.DE.disabled), mod)

    def test_no_community_columns(self):
        keys = {f["key"] for f in counties.fields()}
        for k in ("faith", "faith_tradition", "amenities", "mhlth", "loneliness", "disasters",
                  "veterans", "veterans_pct", "armed_forces", "armed_forces_pct"):
            self.assertNotIn(k, keys)

    def test_requires_trimmed(self):
        from pipeline.build import lenses
        gone = {"usrc_2020", "cdc_places", "fema_declarations"}
        self.assertFalse(gone & set(counties.REQUIRES))
        self.assertFalse(gone & set(lenses.REQUIRES))

    def test_pep_and_mine_sources_optional(self):
        from pipeline.build import cities, resources, states
        self.assertNotIn("pep_population", cities.REQUIRES)
        self.assertNotIn("pep_population", states.REQUIRES)
        self.assertFalse({"eia_coal", "msha_mines", "eia_shale_plays"} & set(resources.REQUIRES))


class DerivedTest(unittest.TestCase):
    def test_r8(self):
        p = profile.DE
        self.assertEqual(p.radius_km, 8.0)
        self.assertEqual(p.margin_km, p.margin_factor * 8.0)  # Start: 64.0
        self.assertAlmostEqual(p.raster_step_km, 0.6667, places=4)
        self.assertEqual(p.label_km, (4.48, 35.2))
        self.assertEqual(p.cluster_min_mw, {"wind": 82, "solar": 92, "battery": 41, "geothermal": 10, "biomass": 51,
                                            "wind_offshore": 102})
        self.assertFalse(hasattr(p, "offshore_rings"))  # P10d: seit P8b ungenutzt, entfernt
        self.assertFalse(hasattr(p, "offshore_reach_km"))

    def test_r25(self):
        p = dataclasses.replace(profile.DE, radius_km=25.0, margin_factor=8.0)
        self.assertEqual(p.margin_km, 200.0)
        self.assertAlmostEqual(p.raster_step_km, 2.0833, places=4)
        self.assertEqual(p.label_km, (14.0, 110.0))
        self.assertEqual(p.cluster_min_mw, {"wind": 800, "solar": 900, "battery": 400, "geothermal": 100, "biomass": 500,
                                            "wind_offshore": 1000})

    def test_area_and_web(self):
        self.assertTrue(profile.DE.in_area("DE111"))
        self.assertFalse(profile.DE.in_area("AT130"))
        w = profile.DE.web_dict()
        self.assertEqual(set(w), {"id", "radius", "disabled", "terms", "art", "web"})
        self.assertEqual(w["terms"]["l1"], "Bundesland")
        self.assertIs(w["art"]["us_regions"], False)
        self.assertEqual(w["web"]["max_rpx"], 150)
        self.assertIsInstance(w["disabled"], list)
        json.dumps(w)  # muss serialisierbar sein

    def test_web_city_and_banner(self):
        # P10b: Schwellen für Stadtkacheln und Banner (docs/DATA_CONTRACTS.md, world.json profile.web)
        web = profile.DE.web_dict()["web"]
        city, banner = web["city"], web["banner"]
        self.assertEqual(set(city), {"dot", "tile_visible", "class_min", "spill_min_pop", "spill_div", "landkreis_weight"})
        self.assertEqual(set(banner), {"pop_floor", "yields_rpx", "compact_rpx", "budget"})
        self.assertEqual(set(city["class_min"]), {"town", "city", "metropolis", "megalopolis"})
        mins = [city["class_min"][k] for k in ("town", "city", "metropolis", "megalopolis")]
        self.assertEqual(mins, sorted(mins))
        self.assertTrue(0 < city["landkreis_weight"] <= 1)
        self.assertGreater(city["spill_div"], 0)
        self.assertGreater(city["spill_min_pop"], 0)
        self.assertEqual(set(banner["budget"]), {"min", "per_area", "plate_area"})
        self.assertEqual(set(banner["budget"]["plate_area"]), {"compact", "full"})
        self.assertGreater(banner["budget"]["min"], 0)
        self.assertGreater(banner["budget"]["per_area"], 0)
        for key, steps, null_ok in (("dot", city["dot"], True), ("tile_visible", city["tile_visible"], False),
                                    ("pop_floor", banner["pop_floor"], False)):
            rpx = [s[0] for s in steps]
            self.assertTrue(steps and rpx == sorted(set(rpx)) and rpx[0] > 0, key)
            for _, pop in steps:
                self.assertTrue((pop is None and null_ok) or (isinstance(pop, int) and pop > 0), key)
        json.dumps(web)

    def test_start_values(self):
        p = profile.DE
        self.assertEqual((p.projection, p.projection_epsg, p.nuts_version, p.capital), ("laea", 3035, 2024, "DE001MC"))
        self.assertEqual(p.bbox_lonlat, (2.0, 45.0, 19.0, 57.0))  # P10c: Ostrand der Karte bei 160 km Rand rund 18,7°
        self.assertEqual(p.etopo_stride, 1)
        self.assertEqual(p.plant_min_mw, {"hydro": 100, "coal": 500, "gas": 500, "oil": 500, "pumped_storage": 300})
        self.assertIs(p.county_banners, True)
        self.assertEqual(len(p.lenses), 22)
        self.assertEqual(p.lenses[0], "density")
        self.assertEqual(p.lenses[-1], "developed")
        # margin_factor, coast_depth_m, relief, urban_min_pct, river_max_rank kalibriert P3d: hier nicht
        # festschreiben; test_r8 rechnet margin_km deshalb mit p.margin_factor * p.radius_km.

    def test_p10d_values(self):
        # P10d: Wind/Solar 1000 MW Basis (gemessen 500/750/1000), Häfen 30/5 Mio. t (gemessen), Landesrechteck und
        # Plattenflächen der Banner aus dem Code ins Profil.
        p = profile.DE
        # Korrekturrunde 1: Wind 800, Solar 900 (je Land gemessen), Wind auf See mit eigenem Schlüssel
        self.assertEqual((p.cluster_min_base_mw["wind"], p.cluster_min_base_mw["solar"]), (800, 900))
        self.assertEqual(p.cluster_min_base_mw["wind_offshore"], 1000)
        self.assertEqual(p.cluster_state_min_mw, {"wind": 1000, "solar": 1000})
        self.assertEqual(p.web["port_tiers_t"], [30_000_000, 5_000_000])
        self.assertEqual(p.country_bbox_lonlat, (5.866, 47.270, 15.042, 55.059))
        self.assertEqual(p.web["banner"]["budget"], {"min": 6, "per_area": 0.38,
                                                     "plate_area": {"compact": 170 * 50, "full": 200 * 62}})

    def test_raster_umbau_values(self):
        # P10c (docs/research/raster-umbau.md): Kreisgrenzen 1:3 Mio. (1:10 Mio.: 29 Kreise über ±10 % Rasterabweichung,
        # 1:3 Mio.: 0) und 20·R = 160 km Kartenrand (breiterer Auslauf; Kalibrier- und Stadtpunkte PASS).
        p = profile.DE
        self.assertEqual(p.gisco_scale, "03M")
        self.assertEqual(p.margin_factor, 20.0)
        self.assertEqual(p.margin_km, 160.0)

    def test_projection_params_match_geo_defaults(self):
        from pipeline.core.geo import LAEA, MapProjection
        p = profile.DE
        self.assertEqual(MapProjection(0, 0, 0, kind=p.projection, params=p.projection_params,
                                       epsg=p.projection_epsg)(9.0, 51.0),
                         MapProjection(0, 0, 0)(9.0, 51.0))
        self.assertEqual(LAEA(**p.projection_params)(5.0, 50.0), LAEA()(5.0, 50.0))


class ArgvTest(unittest.TestCase):
    def test_select(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            profile.select_from_argv(["pipeline", "build", "--profile", "de"])
            self.assertEqual(os.environ[profile.ENV], "de")
        with mock.patch.dict(os.environ, {}, clear=True):
            profile.select_from_argv(["pipeline", "--profile=de"])
            self.assertEqual(os.environ[profile.ENV], "de")
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(SystemExit) as cm:
                profile.select_from_argv(["pipeline", "--profile", "xx"])
            self.assertIn("unbekanntes Profil: xx (bekannt: de)", str(cm.exception.code))
            with self.assertRaises(SystemExit):
                profile.select_from_argv(["pipeline", "--profile"])
            with self.assertRaises(SystemExit):
                profile.select_from_argv(["pipeline", "--profile="])
            with self.assertRaises(SystemExit):
                profile.select_from_argv(["pipeline", "--profile", "--force"])

    def test_no_option_leaves_env(self):
        with mock.patch.dict(os.environ, {profile.ENV: "de"}, clear=True):
            profile.select_from_argv(["pipeline", "list"])
            self.assertEqual(os.environ[profile.ENV], "de")
        with mock.patch.dict(os.environ, {}, clear=True):
            profile.select_from_argv(["pipeline", "list"])
            self.assertNotIn(profile.ENV, os.environ)


ROOT = Path(__file__).resolve().parent.parent


class CliProfileTest(unittest.TestCase):
    def _run(self, *args, env_profile=None):
        env = {k: v for k, v in os.environ.items() if k != profile.ENV}
        if env_profile is not None:
            env[profile.ENV] = env_profile
        return subprocess.run([sys.executable, "-m", "pipeline", *args], cwd=ROOT, env=env,
                              capture_output=True, text=True)

    def test_unknown_profile_fails(self):
        r = self._run("list", "--profile", "xx")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("unbekanntes Profil", r.stderr)

    def test_known_profile_runs(self):
        r = self._run("list", "--profile", "de")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self._run("list", "--profile=de")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_option_applies_before_registry_import(self):
        """EUCIV_PROFILE wird beim Import von pipeline.build/pipeline.sources einmalig gelesen:
        --profile muss die Variable vorher setzen, sonst scheitert der Import am Wert aus der Umgebung."""
        self.assertNotEqual(self._run("list", env_profile="xx").returncode, 0)
        r = self._run("list", "--profile", "de", env_profile="xx")
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
