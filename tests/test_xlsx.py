import tempfile
import unittest
import zipfile
from pathlib import Path

from pipeline.core.xlsx import num, xlsx_records, xlsx_rows, xlsx_sheets

NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
RNS = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def make_xlsx(path: Path) -> None:
    sheet_de = (f'<worksheet {NS}><sheetData>'
                '<row r="1"><c r="A1" t="inlineStr"><is><t>Titel</t></is></c></row>'
                '<row r="2"><c r="A2" t="s"><v>0</v></c><c r="B2" t="s"><v>1</v></c></row>'
                '<row r="3"><c r="A3" t="s"><v>2</v></c><c r="B3"><v>635911</v></c></row>'
                '</sheetData></worksheet>')
    sheet_at = f'<worksheet {NS}><sheetData><row r="1"><c r="A1"><v>1</v></c></row></sheetData></worksheet>'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("xl/workbook.xml", f'<workbook {NS} {RNS}><sheets>'
                   '<sheet name="DE" sheetId="1" r:id="rId1"/><sheet name="AT" sheetId="2" r:id="rId2"/>'
                   '</sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/>'
                   '<Relationship Id="rId2" Target="worksheets/sheet2.xml"/></Relationships>')
        z.writestr("xl/sharedStrings.xml", f'<sst {NS}><si><t>NUTS3</t></si><si><t>POPULATION</t></si>'
                   '<si><t>DE111</t></si></sst>')
        z.writestr("xl/worksheets/sheet1.xml", sheet_de)
        z.writestr("xl/worksheets/sheet2.xml", sheet_at)


class XlsxTest(unittest.TestCase):
    def test_reader(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.xlsx"
            make_xlsx(p)
            self.assertEqual(xlsx_sheets(p), ["DE", "AT"])
            self.assertEqual(list(xlsx_records(p, "NUTS3", sheet="DE")),
                             [{"NUTS3": "DE111", "POPULATION": "635911"}])
            self.assertEqual(list(xlsx_rows(p, "AT")), [{"A": "1"}])
            self.assertEqual(next(xlsx_rows(p))["A"], "Titel")


class NumTest(unittest.TestCase):
    def test_num(self):
        self.assertEqual(num("635911"), 635911.0)
        self.assertIsNone(num("x"))
        self.assertIsNone(num(None))


if __name__ == "__main__":
    unittest.main()
