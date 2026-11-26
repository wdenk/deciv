import gzip
import tempfile
import unittest
from pathlib import Path

from pipeline.core import eurostat

TSV = "freq,unit,geo\\TIME_PERIOD\t2022 \t2023 \nA,THS_T,DE_1DEHAM\t61234.5 p\t: c\nA,THS_T,DE_1DEBRV\t:\t45000.0\n"


class EurostatTest(unittest.TestCase):
    def test_urls(self):
        self.assertEqual(eurostat.api_url("nama_10r_3gdp", {"geo": ["DE111", "DE112"], "unit": "MIO_EUR"}),
            eurostat.API + "nama_10r_3gdp?format=JSON&lang=de&geo=DE111&geo=DE112&unit=MIO_EUR")
        self.assertEqual(eurostat.bulk_url("mar_go_aa"), eurostat.BULK + "mar_go_aa?format=TSV&compressed=true")

    def test_jsonstat_sparse_and_list(self):
        doc = {"id": ["unit", "geo", "time"], "size": [1, 2, 2],
               "dimension": {"unit": {"category": {"index": {"MIO_EUR": 0}}},
                             "geo": {"category": {"index": {"DE111": 0, "DEG0Q": 1}}},
                             "time": {"category": {"index": {"2022": 0, "2023": 1}}}},
               "value": {"1": 51234.5, "3": 4321.0}}
        v = eurostat.jsonstat_values(doc)
        self.assertEqual(v[("MIO_EUR", "DE111", "2023")], 51234.5)
        self.assertIsNone(v[("MIO_EUR", "DE111", "2022")])
        doc["value"] = [None, 51234.5, None, 4321.0]
        self.assertEqual(eurostat.jsonstat_values(doc)[("MIO_EUR", "DEG0Q", "2023")], 4321.0)

    def test_bulk_tsv(self):
        with tempfile.TemporaryDirectory() as d:
            gz, plain = Path(d) / "a.tsv.gz", Path(d) / "a.tsv"
            gz.write_bytes(gzip.compress(TSV.encode()))
            plain.write_text(TSV)
            for path in (gz, plain):
                rows = list(eurostat.read_bulk_tsv(path))
                self.assertEqual(rows[0], ({"freq": "A", "unit": "THS_T", "geo": "DE_1DEHAM"},
                                           {"2022": 61234.5, "2023": None}))
                self.assertEqual(rows[1][1], {"2022": None, "2023": 45000.0})


if __name__ == "__main__":
    unittest.main()
