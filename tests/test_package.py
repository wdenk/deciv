"""pipeline/package.py: which files go into the source zip (Schlussreview I9: Belegbilder und Spikes bleiben draußen)."""

import tempfile
import unittest
from pathlib import Path

from pipeline import package


class SourceItemsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for rel in (
            "README.md",
            "docs/DATA_CONTRACTS.md",
            "docs/abnahme/a1/ABNAHME.md",
            "docs/abnahme/a1/A1-start.jpg",
            "spikes/stub.py",
            "pipeline/x.py",
            "pipeline/__pycache__/x.pyc",
            "web/index.html",
        ):
            f = self.root / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("x")

    def rels(self, items):
        return sorted(f.relative_to(self.root).as_posix() for f in package._files(self.root, items, package.SOURCE_SKIP_PATHS))

    def test_abnahme_and_spikes_are_left_out_even_if_listed(self):
        got = self.rels(["README.md", "docs", "spikes", "pipeline", "web"])
        self.assertEqual(got, ["README.md", "docs/DATA_CONTRACTS.md", "pipeline/x.py", "web/index.html"])

    def test_skip_list_names_both(self):
        self.assertIn("docs/abnahme", package.SOURCE_SKIP_PATHS)
        self.assertIn("spikes", package.SOURCE_SKIP_PATHS)

    def test_a_single_skipped_file_item_is_left_out_too(self):
        self.assertEqual(self.rels(["docs/abnahme/a1/ABNAHME.md"]), [])

    def test_real_source_items_exclude_abnahme_and_spikes(self):
        files = {f.relative_to(package.ROOT).as_posix() for f in package._files(package.ROOT, package.SOURCE_ITEMS, package.SOURCE_SKIP_PATHS)}
        self.assertIn("docs/DATA_CONTRACTS.md", files)
        self.assertIn("README.md", files)
        self.assertEqual([f for f in files if f.startswith(("docs/abnahme", "spikes"))], [])


if __name__ == "__main__":
    unittest.main()
