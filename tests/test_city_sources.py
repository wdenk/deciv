"""Quellen für Städte (P4b): eurostat_metro, eurostat_lau, geonames, gisco_urau.

Fixtures entstehen im Test (kleine XLSX/ZIP/GeoJSON in einem Temp-Verzeichnis); die Spaltenköpfe
sind die der echten Dateien (am 2026-11-26 gesichtet).
"""

import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock
from xml.sax.saxutils import escape

from pipeline.sources.eurostat_lau import EurostatLau
from pipeline.sources.eurostat_metro import EurostatMetro
from pipeline.sources.geonames import GeoNames
from pipeline.sources.gisco_urau import GiscoUrau

NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
RNS = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def make_xlsx(path: Path, sheets: dict[str, list[list]]) -> None:
    """Kleine XLSX: Text als inlineStr, int/float als Zahlenzelle (wie Excel eine AGS ohne führende Null speichert)."""
    cols = "ABCDEFGHIJKLMNO"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        entries, rels = [], []
        for i, (name, rows) in enumerate(sheets.items(), 1):
            entries.append(f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>')
            rels.append(f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>')
            out = []
            for r, row in enumerate(rows, 1):
                cells = []
                for c, v in enumerate(row):
                    ref = f"{cols[c]}{r}"
                    if v is None:
                        continue
                    if isinstance(v, (int, float)):
                        cells.append(f'<c r="{ref}"><v>{v}</v></c>')
                    else:
                        cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(v)}</t></is></c>')
                out.append(f'<row r="{r}">{"".join(cells)}</row>')
            z.writestr(f"xl/worksheets/sheet{i}.xml", f'<worksheet {NS}><sheetData>{"".join(out)}</sheetData></worksheet>')
        z.writestr("xl/workbook.xml", f'<workbook {NS} {RNS}><sheets>{"".join(entries)}</sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels",
                   f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{"".join(rels)}</Relationships>')


class SourceTestCase(unittest.TestCase):
    """Leitet data/raw in ein Temp-Verzeichnis um und legt die Rohdatei der Quelle dort ab."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.raw = Path(self._tmp.name)
        p = mock.patch("pipeline.core.source.RAW", self.raw)
        p.start()
        self.addCleanup(p.stop)

    def path(self, source_id: str, name: str) -> Path:
        p = self.raw / source_id / name
        p.parent.mkdir(parents=True, exist_ok=True)
        return p


METRO_HEADER = ["NUTS_ID", "MREG_CODE", "Country code", "Name of the metro region"]
METRO_SHEET = "List of 2016 metroregions"


class EurostatMetroTest(SourceTestCase):
    def run_metro(self, rows):
        make_xlsx(self.path("eurostat_metro", "Metro-regions-NUTS-2016.xlsx"), {
            "Change log": [["Version", 3]], METRO_SHEET: [METRO_HEADER] + rows})
        return EurostatMetro().process()

    def test_members_translated_to_2024(self):
        d = self.run_metro([
            ["DE300", "DE001MC", "DE", "Berlin"], ["DEG01", "DE032M", "DE", "Erfurt"],
            ["DEG0F", "DE032M", "DE", "Erfurt"], ["AT130", "AT001MC", "AT", "Wien"]])
        m = d["metros"]
        self.assertEqual(set(m), {"DE001MC", "DE032M"})
        self.assertEqual(m["DE032M"], {"name": "Erfurt", "members": ["DEG01", "DEG0T"]})
        self.assertEqual(m["DE001MC"], {"name": "Berlin", "members": ["DE300"]})

    def test_foreign_metro_with_german_member_is_kept_with_german_members_only(self):
        # Im echten Blatt gehört DE139 (Lörrach) zur Schweizer Metro Basel (CH003M, Country code CH).
        d = self.run_metro([["DE139", "CH003M", "CH", "Basel"], ["CH031", "CH003M", "CH", "Basel"]])
        self.assertEqual(d["metros"], {"CH003M": {"name": "Basel", "members": ["DE139"]}})

    def test_merged_regions_are_deduplicated(self):
        # DEG0N und DEG0P werden 2024 zu DEG0R: ein Eintrag, nicht zwei.
        d = self.run_metro([["DEG0N", "DE099M", "DE", "X"], ["DEG0P", "DE099M", "DE", "X"]])
        self.assertEqual(d["metros"]["DE099M"]["members"], ["DEG0R"])

    def test_region_in_two_metros_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "DEG0R"):
            self.run_metro([["DEG0N", "DE098M", "DE", "A"], ["DEG0P", "DE099M", "DE", "B"]])
        with self.assertRaisesRegex(ValueError, "DE111"):
            self.run_metro([["DE111", "DE098M", "DE", "A"], ["DE111", "DE099M", "DE", "B"]])

    def test_no_old_codes_remain(self):
        from pipeline.core.nuts import NUTS2021_TO_2024
        d = self.run_metro([[c, "DE099M", "DE", "X"] for c in NUTS2021_TO_2024])
        self.assertFalse(set(d["metros"]["DE099M"]["members"]) & set(NUTS2021_TO_2024))


LAU_HEADER = ["PERIOD", "NUTS3", "LAU CODE", "EU LAU CODE", "LAU NAME NATIONAL", "LAU NAME LATIN", "CHANGE",
              "POPULATION", "TOTAL AREA (m2)", "DEGURBA", "COASTAL AREA", "CITY ID", "CITY NAME", "FUA ID", "FUA_NAME"]


def lau_row(nuts3, code, name, pop, area, city_id=""):
    return ["2024", nuts3, code, f"DE_{code}", name, name, "N", pop, area, 1, 0, city_id, "", "", ""]


class EurostatLauTest(SourceTestCase):
    def run_lau(self, rows, extra_sheets=None):
        sheets = {"File_info": [["Titel"]], "DE": [["Titelzeile"], [], LAU_HEADER] + rows}
        sheets.update(extra_sheets or {})
        make_xlsx(self.path("eurostat_lau", "EU-27-LAU-2025-NUTS-2024.xlsx"), sheets)
        return EurostatLau().process()

    def test_ags_names_and_kreise(self):
        d = self.run_lau([
            lau_row("DEF01", 1001000, "Flensburg, Stadt", 91113, 56730000, "DE042C"),  # AGS als Zahl, ohne führende Null
            lau_row("DEF01", "01001001", "Test", "", ""),
            lau_row("DE111", "08111000", "Stuttgart, Landeshauptstadt", 612663, 207350000, "DE007C")],
            extra_sheets={"AT": [["x"], ["y"]]})
        g = d["gemeinden"]
        self.assertEqual(g[0]["ags"], "01001000")
        self.assertEqual(d["kreise"]["01001"], "DEF01")
        self.assertEqual(d["kreise"]["08111"], "DE111")
        s = next(x for x in g if x["ags"] == "08111000")
        self.assertAlmostEqual(s["area_km2"], 207.35, places=2)
        self.assertEqual(s["name"], "Stuttgart, Landeshauptstadt")
        self.assertEqual((s["nuts3"], s["population"], s["city_id"]), ("DE111", 612663, "DE007C"))

    def test_missing_values_are_null_not_zero(self):
        d = self.run_lau([lau_row("DEF01", "01001001", "Test", "", "")])
        self.assertEqual(d["gemeinden"][0], {"ags": "01001001", "name": "Test", "nuts3": "DEF01",
                                              "population": None, "area_km2": None, "city_id": None})

    def test_missing_name_falls_back_to_latin_then_null(self):
        a = lau_row("DEF01", "01001001", "", 5, 1000000)
        a[5] = "Latinname"
        b = lau_row("DEF01", "01001002", "", 5, 1000000)
        b[5] = ""
        g = {x["ags"]: x for x in self.run_lau([a, b])["gemeinden"]}
        self.assertEqual(g["01001001"]["name"], "Latinname")
        self.assertIsNone(g["01001002"]["name"])

    def test_blank_rows_and_foreign_nuts3_are_skipped(self):
        d = self.run_lau([["", "", "", "", "", "", "", "", "", "", "", "", "", "", ""],
                          lau_row("DEF01", "01001001", "Test", 5, 1000000)])
        self.assertEqual([x["ags"] for x in d["gemeinden"]], ["01001001"])

    def test_kreis_in_two_nuts3_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "AGS-Kreis 08111 in zwei NUTS-3-Regionen"):
            self.run_lau([lau_row("DE111", "08111000", "A", 1, 1), lau_row("DE112", "08111001", "B", 1, 1)])

    def test_duplicate_ags_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "08111000"):
            self.run_lau([lau_row("DE111", "08111000", "A", 1, 1), lau_row("DE111", "08111000", "B", 1, 1)])


def make_zip(path: Path, files: dict[str, str]) -> None:
    with zipfile.ZipFile(path, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)


def city_line(gid, name, ascii_, lat, lon, cc, pop):
    cols = [str(gid), name, ascii_, "Alt1,Alt2", str(lat), str(lon), "P", "PPL", cc, "", "14", "00", "15002", "15002000",
            str(pop), "", "114", "Europe/Berlin", "2022-01-27"]
    return "\t".join(cols)


def plz_line(cc, plz, ort, ags, lat, lon):
    return "\t".join([cc, plz, ort, "Saxony-Anhalt", "ST", "", "00", "Kreisfreie Stadt Halle", ags, str(lat), str(lon), "4"])


class GeoNamesTest(SourceTestCase):
    def setUp(self):
        super().setUp()
        make_zip(self.path("geonames", "cities15000.zip"), {"cities15000.txt": "\n".join([
            city_line(2911522, "Halle (Saale)", "Halle (Saale)", 51.48158, 11.97947, "DE", 237865),
            city_line(2988507, "Paris", "Paris", 48.85341, 2.3488, "FR", 2138551)]) + "\n"})
        make_zip(self.path("geonames", "DE.zip"), {
            "readme.txt": "Readme", "DE.txt": "\n".join([
                plz_line("DE", "06108", "Halle (Saale)", "15002", 51.48, 11.97),
                plz_line("DE", "99999", "Ohne Schlüssel", "", 50.0, 10.0)]) + "\n"})

    def test_cities_only_in_area(self):
        d = GeoNames().process()
        self.assertEqual([c["name"] for c in d["cities"]], ["Halle (Saale)"])
        self.assertEqual(d["cities"][0], {"name": "Halle (Saale)", "asciiname": "Halle (Saale)",
                                          "lon": 11.97947, "lat": 51.48158, "population": 237865})

    def test_postal(self):
        d = GeoNames().process()
        self.assertEqual(d["postal"][0], {"plz": "06108", "ort": "Halle (Saale)", "kreis_ags": "15002",
                                          "lon": 11.97, "lat": 51.48})
        self.assertIsNone(d["postal"][1]["kreis_ags"])  # fehlender Schlüssel bleibt null


def urau_feature(code, name, nuts3, cntr, lon=11.0, lat=51.0):
    return {"type": "Feature", "properties": {"URAU_CODE": code, "URAU_NAME": name, "NUTS3_2021": nuts3, "CNTR_CODE": cntr},
            "geometry": {"type": "Point", "coordinates": [lon, lat]}}


class GiscoUrauTest(SourceTestCase):
    def test_in_area_points_with_2024_nuts3(self):
        gj = {"type": "FeatureCollection", "features": [
            urau_feature("DE012C", "Erfurt", "DEG01", "DE", 11.03, 50.98),
            urau_feature("DE099C", "Alt", "DEG0F", "DE"),
            urau_feature("AT001C", "Wien", "AT130", "AT")]}
        self.path("gisco_urau", "URAU_LB_2021_4326.geojson").write_text(json.dumps(gj), encoding="utf-8")
        d = GiscoUrau().process()
        self.assertEqual(d["cities"], [
            {"urau_code": "DE012C", "name": "Erfurt", "nuts3": "DEG01", "lon": 11.03, "lat": 50.98},
            {"urau_code": "DE099C", "name": "Alt", "nuts3": "DEG0T", "lon": 11.0, "lat": 51.0}])


if __name__ == "__main__":
    unittest.main()
