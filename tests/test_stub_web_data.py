"""spikes/stub_web_data.py darf die echten Dateien in web/data nicht mehr versehentlich überschreiben (Schlussreview M4)."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("stub_web_data", ROOT / "spikes" / "stub_web_data.py")
stub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stub)


def _mtimes(directory):
    return {p.name: p.stat().st_mtime_ns for p in directory.glob("*.json")}


class StubTargetTest(unittest.TestCase):
    def test_without_a_target_it_refuses(self):
        with self.assertRaises(SystemExit) as cm:
            stub.main(["stub_web_data.py"])
        self.assertIn("usage", str(cm.exception))

    def test_web_data_as_target_is_refused_before_anything_is_written(self):
        real = ROOT / "web" / "data"
        before = _mtimes(real)
        for arg in (str(real), str(real) + "/", str(real / ".." / "data")):
            with self.assertRaises(SystemExit) as cm:
                stub.main(["stub_web_data.py", arg])
            self.assertIn("refusing", str(cm.exception))
        self.assertEqual(before, _mtimes(real))

    def test_explicit_target_gets_both_files_and_web_data_is_untouched(self):
        real = ROOT / "web" / "data"
        before = _mtimes(real)
        with tempfile.TemporaryDirectory() as tmp, mock.patch("builtins.print"):
            stub.main(["stub_web_data.py", tmp])
            cities = json.loads((Path(tmp) / "cities.json").read_text())
            nation = json.loads((Path(tmp) / "nation.json").read_text())
        self.assertEqual(len(cities), 1)
        self.assertIn("yields", nation)
        self.assertEqual(before, _mtimes(real))


if __name__ == "__main__":
    unittest.main()
