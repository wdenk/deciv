import ast
import os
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
    def test_active_builders(self):
        self.assertEqual(
            set(BUILDERS),
            {"world", "cities", "counties", "infrastructure", "lenses", "resources", "states", "catalog"},
        )

    def test_active_sources(self):
        self.assertEqual({s.id for s in SOURCES}, {"etopo", "natural_earth", "natural_earth_roads"})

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


if __name__ == "__main__":
    unittest.main()
