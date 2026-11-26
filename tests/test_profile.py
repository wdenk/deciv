import os
import unittest
from unittest import mock

from pipeline.core import profile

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


if __name__ == "__main__":
    unittest.main()
