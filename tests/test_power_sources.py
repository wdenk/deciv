"""P8a: Kraftwerksquellen `mastr` (Wind, Solar, Wasser, Biomasse, Speicher, Geothermie) und `opsd` (Kohle, Gas, Öl).

Fixtures unter tests/fixtures/P8a/ haben die Feldnamen und Codes des echten Exports (MaStR-Gesamtexport vom
2026-11-26, OPSD-Datei vom 2020-10-01); die Werte sind erfunden. Die MaStR-XML liegen als UTF-8 im Repository
und werden hier wie im echten Export als UTF-16 mit BOM ins ZIP geschrieben. Kein Netz.
"""

import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock
from xml.parsers.expat import ExpatError

from pipeline.core.fetch import OfflineError, UnexpectedContentError
from pipeline.core.source import Source
from pipeline.sources import BY_ID
from pipeline.sources import mastr as mastr_mod
from pipeline.sources.mastr import Mastr, dot_number, export_stand, find_export_url, iter_records
from pipeline.sources.opsd import Opsd

FIX = Path(__file__).parent / "fixtures" / "P8a"
ZIP_NAME = "Gesamtdatenexport_20261126_26.2.zip"
CATEGORIES = {"nuclear", "coal", "gas", "oil", "hydro", "pumped_storage", "wind", "solar", "battery", "geothermal", "bio", "other"}


def utf16(text: str) -> bytes:
    """Wie im echten Export: UTF-16 mit BOM (Python schreibt die BOM bei "utf-16")."""
    return text.encode("utf-16")


def make_export(path: Path, *, catalog: str | None = None, skip: tuple[str, ...] = ()) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(FIX.glob("*.xml")):
            if f.name in skip:
                continue
            text = catalog if (f.name == "Katalogwerte.xml" and catalog is not None) else f.read_text(encoding="utf-8")
            z.writestr(f.name, utf16(text))
    return path


class MastrTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.raw = Path(cls._tmp.name)
        make_export(cls.raw / ZIP_NAME)
        with mock.patch.object(Mastr, "raw_dir", new=cls.raw):
            cls.d = Mastr().process()
        cls.by_id = {p["id"]: p for p in cls.d["plants"]}

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def plant(self, suffix: str) -> dict:
        return self.by_id[f"SEL000000000{suffix}"]

    def test_registered(self):
        self.assertIn("mastr", BY_ID)
        self.assertIn("2026-11-26", BY_ID["mastr"].info.description)  # Datenstand der Umsetzung genannt

    def test_expected_plants_only(self):
        # Wind A01 (zwei Einheiten = eine Lokation), Offshore B01, Wind+Batterie H01, Solarfeld S01 (über zwei Dateien),
        # Wasser W01, Biomasse V01, Pumpspeicher P01, Batterie Q01, Geothermie G11, Grubengas G12
        self.assertEqual(sorted(i[-3:] for i in self.by_id),
                         sorted(["A01", "B01", "H01", "S01", "W01", "V01", "P01", "Q01", "G11", "G12"]))
        self.assertEqual(len(self.d["plants"]), 10)

    def test_format_00_5_7_12(self):
        self.assertRegex(self.d["stand"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual(self.d["stand"], "2026-11-26")  # aus dem Dateinamen
        self.assertIn(self.d["mw_basis"], ("netto", "brutto"))
        for p in self.d["plants"]:
            self.assertEqual(set(p) - {"source"}, {"id", "name", "operator", "lon", "lat", "offshore", "fuels"})
            self.assertEqual(p["source"], "mastr")
            self.assertIsInstance(p["offshore"], bool)
            self.assertIsInstance(p["lon"], float)
            self.assertIsInstance(p["lat"], float)
            self.assertTrue(set(p["fuels"]) <= CATEGORIES)
            mws = [v["mw"] for v in p["fuels"].values()]
            self.assertEqual(mws, sorted(mws, reverse=True))  # absteigend nach mw
            for v in p["fuels"].values():
                self.assertEqual(set(v), {"mw", "units", "years"})
                self.assertGreater(v["mw"], 0)

    def test_two_wind_units_are_one_plant(self):
        p = self.plant("A01")
        self.assertEqual(p["fuels"]["wind"]["units"], 2)
        self.assertAlmostEqual(p["fuels"]["wind"]["mw"], 7.0)  # Nettonennleistung 3000 + 4000 kW
        self.assertEqual(p["fuels"]["wind"]["years"], [2005, 2012])
        self.assertAlmostEqual(p["lon"], 9.12)  # Mittel der Einheiten
        self.assertAlmostEqual(p["lat"], 52.11)
        self.assertEqual(p["name"], "Windpark Alpha")
        self.assertFalse(p["offshore"])
        self.assertIsNone(p["operator"])  # Betreibernamen werden nicht gelesen (Datenschutz)

    def test_offshore_flag(self):
        p = self.plant("B01")
        self.assertTrue(p["offshore"])
        self.assertEqual(list(p["fuels"]), ["wind"])
        self.assertEqual([q["id"] for q in self.d["plants"] if q["offshore"]], [p["id"]])

    def test_pumped_storage_and_battery_come_from_storage_not_hydro(self):
        self.assertEqual(list(self.plant("P01")["fuels"]), ["pumped_storage"])
        self.assertAlmostEqual(self.plant("P01")["fuels"]["pumped_storage"]["mw"], 120.0)  # netto, nicht brutto 125
        self.assertEqual(list(self.plant("Q01")["fuels"]), ["battery"])
        self.assertEqual(list(self.plant("W01")["fuels"]), ["hydro"])

    def test_lokation_across_files_has_several_fuels_sorted(self):
        p = self.plant("H01")  # Windeinheit (Wind-Datei) und Batterie (Speicher-Datei) an einer Lokation
        self.assertEqual(list(p["fuels"]), ["wind", "battery"])
        self.assertAlmostEqual(p["fuels"]["wind"]["mw"], 6.0)
        self.assertAlmostEqual(p["fuels"]["battery"]["mw"], 2.0)

    def test_solar_parts_in_two_files_sum_over_one_megawatt(self):
        p = self.plant("S01")  # 0,6 + 0,65 MW: jede Einheit unter 1 MW, die Lokation darüber
        self.assertAlmostEqual(p["fuels"]["solar"]["mw"], 1.25)
        self.assertEqual(p["fuels"]["solar"]["units"], 2)
        self.assertEqual(p["fuels"]["solar"]["years"], [2012, 2016])

    def test_brutto_fallback_only_without_netto(self):
        self.assertAlmostEqual(self.plant("V01")["fuels"]["bio"]["mw"], 1.5)  # Biomasse: nur Bruttoleistung im Datensatz
        self.assertEqual(self.d["stats"]["brutto_fallback_units"], 1)

    def test_geothermal_and_other(self):
        self.assertEqual(list(self.plant("G11")["fuels"]), ["geothermal"])
        self.assertEqual(list(self.plant("G12")["fuels"]), ["other"])  # Grubengas

    def test_dropped_units_and_reasons(self):
        dropped = self.d["stats"]["dropped"]
        self.assertEqual(dropped["Ausland"], 4)  # Österreich (Wind, Speicher, Gas), Schweiz (Wasser)
        self.assertEqual(dropped["ohne Koordinate"], 3)  # Wind D01, Solar Dach, Heimspeicher
        self.assertEqual(dropped["Koordinate außerhalb Deutschlands"], 1)  # vertauschte Breite/Länge
        self.assertEqual(dropped["Lokationen unter 1 MW (Anzahl Lokationen)"], 2)  # Kleinstanlage 0,4 MW, Freifläche 30 kW
        for gone in ("C01", "D01", "E01", "F01", "G01", "I01", "T01", "U01", "R01", "X01", "Y01"):
            self.assertNotIn(f"SEL000000000{gone}", self.by_id)  # stillgelegt, in Planung, Ausland, zu klein, ohne Koordinate
        self.assertEqual(self.d["stats"]["units_read"], 31)  # 24 kartierbare + 6 Verbrennung + 1 Kernkraft

    def test_no_coal_gas_oil_and_no_nuclear(self):
        # Verbrennung (Braunkohleblock mit Koordinate) und Kernkraft (synthetisch „in Betrieb“) werden nicht gelesen
        cats = {c for p in self.d["plants"] for c in p["fuels"]}
        self.assertFalse(cats & {"coal", "gas", "oil", "nuclear"})
        self.assertNotIn("SEL000000000K01", self.by_id)
        self.assertNotIn("SEL000000000N01", self.by_id)

    def test_plants_sorted_by_total_power(self):
        totals = [sum(v["mw"] for v in p["fuels"].values()) for p in self.d["plants"]]
        self.assertEqual(totals, sorted(totals, reverse=True))
        self.assertEqual(self.d["plants"][0]["id"], "SEL000000000P01")

    def test_vintage_and_files(self):
        self.assertIn("2026-11-26", self.d["vintage"])
        self.assertEqual(self.d["_files"], [ZIP_NAME])

    def test_stats_sums(self):
        s = self.d["stats"]
        self.assertEqual(s["plants"], 10)
        self.assertEqual(s["mw_by_category"]["pumped_storage"], 120.0)
        self.assertEqual(s["plants_by_category"]["wind"], 3)  # A01, B01, H01

    def test_coverage_in_operation_equals_mapped_plus_not_mapped(self):
        s = self.d["stats"]
        self.assertEqual(set(s["mapped"]) - set(s["in_operation"]), set())
        self.assertEqual(self.d["coverage_note"], mastr_mod.COVERAGE_NOTE)
        for cat, inop in s["in_operation"].items():
            mp = s["mapped"].get(cat, {"units": 0, "mw": 0.0})
            nm = s["not_mapped"].get(cat, {"units": 0, "mw": 0.0, "reason": {}})
            self.assertEqual(inop["units"], mp["units"] + nm["units"], cat)
            self.assertAlmostEqual(inop["mw"], mp["mw"] + nm["mw"], places=2, msg=cat)
            self.assertEqual(sum(r["units"] for r in nm.get("reason", {}).values()), nm["units"], cat)
            self.assertAlmostEqual(sum(r["mw"] for r in nm.get("reason", {}).values()), nm["mw"], places=2, msg=cat)

    def test_in_operation_is_the_national_sum_regardless_of_coordinates(self):
        inop = self.d["stats"]["in_operation"]
        self.assertEqual(inop["wind"], {"units": 7, "mw": 27.4})  # Stillgelegt, in Planung und Ausland zählen nicht
        self.assertEqual(inop["solar"], {"units": 4, "mw": 1.289})  # auch Dachanlage ohne Koordinate und Kleinfläche
        self.assertEqual(inop["battery"], {"units": 3, "mw": 22.008})
        self.assertEqual(inop["hydro"], {"units": 1, "mw": 12.0})  # Schweizer Anlage zählt nicht
        # nicht kartierte Kategorien (Quelle opsd): getrennt nach Stein- und Braunkohle, nur Statistik
        self.assertEqual(inop["coal_lignite"], {"units": 1, "mw": 294.0})
        self.assertEqual(inop["coal_hard"], {"units": 1, "mw": 500.0})  # nur Bruttoleistung vorhanden
        self.assertEqual(inop["gas"], {"units": 1, "mw": 2.0})  # Wien und stillgelegte Einheit zählen nicht
        self.assertEqual(inop["oil"], {"units": 1, "mw": 0.8})
        self.assertEqual(inop["nuclear"], {"units": 1, "mw": 1360.0})  # synthetisch „in Betrieb“; echt 0
        for cat in ("coal_lignite", "coal_hard", "gas", "oil", "nuclear"):
            self.assertNotIn(cat, self.d["stats"]["mapped"])
            self.assertIn(cat, self.d["stats"]["not_mapped"])

    def test_not_mapped_reasons_split_units_mw_and_locations(self):
        nm = self.d["stats"]["not_mapped"]
        self.assertEqual(nm["wind"], {"units": 3, "mw": 6.4, "reason": {
            "ohne Koordinate": {"units": 1, "mw": 3.0},
            "fehlerhafte Koordinate (außerhalb Deutschlands)": {"units": 1, "mw": 3.0},
            "Lokation unter 1 MW": {"units": 1, "mw": 0.4, "locations": 1}}})
        self.assertEqual(nm["solar"]["reason"], {
            "ohne Koordinate": {"units": 1, "mw": 0.009},
            "Lokation unter 1 MW": {"units": 1, "mw": 0.03, "locations": 1}})
        self.assertEqual(nm["battery"], {"units": 1, "mw": 0.008, "reason": {"ohne Koordinate": {"units": 1, "mw": 0.008}}})
        self.assertNotIn("hydro", nm)  # alles kartiert
        self.assertEqual(self.d["stats"]["mapped"]["wind"], {"units": 4, "mw": 21.0, "plants": 3})

    def test_wind_is_split_into_onshore_and_offshore_in_every_table(self):
        st = self.d["stats"]
        self.assertEqual(st["in_operation"]["wind_offshore"], {"units": 1, "mw": 8.0})  # OWEA 7 (889, Seelage, AWZ)
        self.assertEqual(st["in_operation"]["wind_onshore"], {"units": 6, "mw": 19.4})
        self.assertEqual(st["mapped"]["wind_offshore"], {"units": 1, "mw": 8.0, "plants": 1})
        for name in ("in_operation", "mapped", "not_mapped"):
            w, on, off = (st[name].get(k, {"units": 0, "mw": 0.0}) for k in ("wind", "wind_onshore", "wind_offshore"))
            self.assertEqual(w["units"], on["units"] + off["units"], name)  # Einheiten exakt
            self.assertAlmostEqual(w["mw"], on["mw"] + off["mw"], places=2, msg=name)
        reasons = {k: st["not_mapped"][k]["reason"] for k in ("wind", "wind_onshore")}
        self.assertEqual(reasons["wind"], reasons["wind_onshore"])  # nichts davon liegt auf See
        self.assertNotIn("wind_offshore", st["not_mapped"])
        self.assertEqual(st["wind_unclear"], {"units": 0, "mw": 0.0})
        self.assertNotIn("wind_onshore", st["plants_by_category"])  # nur die Kategorien, ohne Teilsummen
        self.assertNotIn("wind_offshore", st["mw_by_category"])

    def test_wind_without_any_location_is_counted_and_booked_onshore(self):
        stats = {"units_read": 0, "dropped": {}, "brutto_fallback_units": 0, "in_operation": {}, "not_mapped": {}}
        locs: dict = {}
        unit = {"EinheitBetriebsstatus": "35", "Land": "84", "Energietraeger": "2497", "Nettonennleistung": "3000.000",
                "Laengengrad": "9.0", "Breitengrad": "52.0", "LokationMaStRNummer": "SEL1"}
        Mastr._add_unit(unit, locs, stats, lambda reason: None)
        self.assertEqual(stats["wind_unclear"], {"units": 1, "mw": 3.0})
        self.assertEqual(stats["in_operation"]["wind_onshore"], {"units": 1, "mw": 3.0})
        Mastr._add_unit({**unit, "WindAnLandOderAufSee": "888"}, locs, stats, lambda reason: None)
        self.assertEqual(stats["wind_unclear"]["units"], 1)  # „an Land“ ist eindeutig
        self.assertEqual(mastr_mod.wind_part({"Bundesland": mastr_mod.AWZ}), ("wind_offshore", False))

    def test_description_carries_coverage_and_operator_note(self):
        desc = BY_ID["mastr"].info.description
        self.assertIn(mastr_mod.COVERAGE_NOTE, desc)
        self.assertIn("nicht die installierte Gesamtleistung", desc)
        self.assertIn("operator", desc)
        self.assertIn("Privatpersonen", desc)

    def test_changed_catalog_aborts(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            broken = (FIX / "Katalogwerte.xml").read_text(encoding="utf-8").replace("<Wert>Pumpspeicher</Wert>", "<Wert>Druckluft</Wert>")
            make_export(raw / ZIP_NAME, catalog=broken)
            with mock.patch.object(Mastr, "raw_dir", new=raw), self.assertRaisesRegex(ValueError, "1537"):
                Mastr().process()

    def test_missing_group_aborts(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            make_export(raw / ZIP_NAME, skip=("EinheitenWasser.xml",))
            with mock.patch.object(Mastr, "raw_dir", new=raw), self.assertRaisesRegex(ValueError, "EinheitenWasser"):
                Mastr().process()

    def test_newest_cached_export_is_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            make_export(raw / "Gesamtdatenexport_20260101_25.9.zip")
            make_export(raw / ZIP_NAME)
            make_export(raw / "Gesamtdatenexport_20250101_24.1.zip")
            with mock.patch.object(Mastr, "raw_dir", new=raw):
                self.assertEqual([p.name for p in Mastr().cached_exports()][-1], ZIP_NAME)
                self.assertEqual(Mastr().process()["stand"], "2026-11-26")

    def test_process_without_export_says_what_to_do(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(Mastr, "raw_dir", new=Path(tmp)):
            with self.assertRaisesRegex(FileNotFoundError, "fetch mastr"):
                Mastr().process()


class MastrParsingTest(unittest.TestCase):
    def test_reads_utf16_with_bom(self):
        raw = utf16((FIX / "EinheitenWind.xml").read_text(encoding="utf-8"))
        self.assertEqual(raw[:2], b"\xff\xfe")
        units = list(iter_records(io.BytesIO(raw)))
        self.assertEqual(len(units), 10)
        self.assertEqual(units[0]["Laengengrad"], "9.100000")
        self.assertNotIn("Strasse", units[0])  # nur die gebrauchten Felder

    def test_chunk_boundaries_do_not_matter(self):
        raw = utf16((FIX / "EinheitenWind.xml").read_text(encoding="utf-8"))
        self.assertEqual(list(iter_records(io.BytesIO(raw), chunk=7)), list(iter_records(io.BytesIO(raw))))

    def test_doctype_with_entity_is_rejected(self):
        evil = ("<?xml version='1.0' encoding='UTF-16'?><!DOCTYPE x [<!ENTITY e SYSTEM 'file:///etc/passwd'>]>"
                "<Einheiten><Einheit><Ort>&e;</Ort></Einheit></Einheiten>")
        with self.assertRaisesRegex(ValueError, "DOCTYPE"):
            list(iter_records(io.BytesIO(utf16(evil))))

    def test_any_doctype_is_rejected(self):
        # auch ohne Entity-Definition: die Dateien des Exports haben keinen DOCTYPE, ein externes DTD wird nie geladen
        text = "<?xml version='1.0' encoding='UTF-16'?><!DOCTYPE Einheiten SYSTEM 'http://127.0.0.1:9/x.dtd'><Einheiten/>"
        with self.assertRaisesRegex(ValueError, "DOCTYPE"):
            list(iter_records(io.BytesIO(utf16(text))))

    def test_truncated_xml_is_an_error(self):
        raw = utf16("<?xml version='1.0' encoding='UTF-16'?><Einheiten><Einheit><Ort>Hameln</Ort>")
        with self.assertRaises(ExpatError):
            list(iter_records(io.BytesIO(raw)))

    def test_numbers_use_dot_decimals_and_reject_comma(self):
        self.assertEqual(dot_number("3000.000"), 3000.0)
        self.assertEqual(dot_number("51.270068"), 51.270068)
        self.assertIsNone(dot_number(""))
        self.assertIsNone(dot_number(None))
        self.assertEqual(dot_number("0.000"), 0.0)  # echte Null bleibt Null
        with self.assertRaises(ValueError):
            dot_number("1.234,5")  # deutsches Format: Formatwechsel soll auffallen, nicht falsch gelesen werden
        with self.assertRaises(ValueError):
            dot_number("3,5")


class MastrFetchTest(unittest.TestCase):
    def test_url_from_static_html_ignores_stichtag_links(self):
        html = (FIX / "datendownload.html").read_text(encoding="utf-8")
        self.assertEqual(find_export_url(html), "https://download.marktstammdatenregister.de/Gesamtdatenexport_20261126_26.2.zip")

    def test_newest_link_wins(self):
        html = ('<a href="https://download.marktstammdatenregister.de/Gesamtdatenexport_20261125_26.1.zip">a</a>'
                '<a href="https://download.marktstammdatenregister.de/Gesamtdatenexport_20261126_26.2.zip">b</a>')
        self.assertTrue(find_export_url(html).endswith("Gesamtdatenexport_20261126_26.2.zip"))

    def test_no_link_is_an_error(self):
        with self.assertRaises(UnexpectedContentError):
            find_export_url("<html>Wartungsarbeiten</html>")
        with self.assertRaises(UnexpectedContentError):  # nur Stichtag-Archive
            find_export_url('<a href="https://download.marktstammdatenregister.de/Stichtag/Gesamtdatenexport_20261001_26.1.zip">x</a>')

    def test_stand_from_file_name(self):
        self.assertEqual(export_stand("Gesamtdatenexport_20261126_26.2.zip"), "2026-11-26")
        with self.assertRaises(ValueError):
            export_stand("irgendwas.zip")
        with self.assertRaises(ValueError):
            export_stand("Gesamtdatenexport_20261340_26.2.zip")  # kein Datum

    def _fetch(self, raw: Path, *, force=False, size=3_313_720_805, exists=True):
        """fetch() mit nachgestelltem Netz: Seite -> Fixture-HTML, Export -> Datei der gegebenen Größe."""
        calls = []

        def fake_download(self_, url, rel_path, *, force=False, headers=None, expect_binary=False):
            calls.append((url, rel_path, force, expect_binary))
            dest = raw / rel_path
            if rel_path.endswith(".html"):
                dest.write_text((FIX / "datendownload.html").read_text(encoding="utf-8"), encoding="utf-8")
            else:
                with open(dest, "wb") as f:
                    f.truncate(size)  # Sparse-Datei, belegt kaum Platz
            return dest

        with mock.patch.object(Mastr, "raw_dir", new=raw), \
                mock.patch.object(Source, "download", fake_download), \
                mock.patch.object(mastr_mod, "url_exists", return_value=exists) as head:
            Mastr().fetch(force=force)
        return calls, head

    def test_fetch_discovers_url_checks_it_and_downloads_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            calls, head = self._fetch(Path(tmp))
            self.assertEqual(calls[0][:2], (mastr_mod.PAGE, "Datendownload.html"))
            self.assertEqual(calls[1], ("https://download.marktstammdatenregister.de/" + ZIP_NAME, ZIP_NAME, False, True))
            head.assert_called_once_with("https://download.marktstammdatenregister.de/" + ZIP_NAME)

    def test_fetch_with_cached_export_makes_no_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            (raw / ZIP_NAME).write_bytes(b"PK")
            calls, head = self._fetch(raw)
            self.assertEqual(calls, [])
            head.assert_not_called()

    def test_force_downloads_again_and_drops_older_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            (raw / "Gesamtdatenexport_20260101_25.9.zip").write_bytes(b"PK")
            with mock.patch.object(Source, "discard", lambda self_, rel: (raw / rel).unlink()):
                calls, _ = self._fetch(raw, force=True)
            self.assertTrue(calls[1][2])  # force wird durchgereicht
            self.assertEqual([p.name for p in raw.glob("Gesamtdatenexport_*.zip")], [ZIP_NAME])

    def test_too_small_download_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            with mock.patch.object(Source, "discard", lambda self_, rel: (raw / rel).unlink()):
                with self.assertRaisesRegex(UnexpectedContentError, "erwartet über 3 GB"):
                    self._fetch(raw, size=5_000)
            self.assertEqual(list(raw.glob("Gesamtdatenexport_*.zip")), [])

    def test_unreachable_url_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(UnexpectedContentError, "nicht abrufbar"):
                self._fetch(Path(tmp), exists=False)

    def test_offline_without_cache_raises(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(Mastr, "raw_dir", new=Path(tmp)), \
                mock.patch("pipeline.core.fetch.OFFLINE", True):
            with self.assertRaises(OfflineError):
                Mastr().fetch()


class OpsdTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        raw = Path(cls._tmp.name)
        (raw / "conventional_power_plants_DE.csv").write_bytes((FIX / "conventional_power_plants_DE.csv").read_bytes())
        with mock.patch.object(Opsd, "raw_dir", new=raw):
            cls.d = Opsd().process()
        cls.by_name = {p["name"]: p for p in cls.d["plants"]}

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_registered_and_stand_is_unmistakable(self):
        self.assertIn("opsd", BY_ID)
        self.assertEqual(self.d["stand"], "2020-10-01")
        self.assertIn("2020", self.d["vintage"])
        self.assertIn("veraltet", self.d["vintage"])
        info = BY_ID["opsd"].info
        self.assertIn("2020-10-01", info.title)
        self.assertIn("2020-10-01", info.description)
        self.assertIn("stillgelegt", info.description)
        self.assertEqual(self.d["_files"], ["conventional_power_plants_DE.csv"])

    def test_only_operating_coal_gas_oil_in_germany(self):
        self.assertEqual(sorted(self.by_name), ["Gas ohne Netto", "Gasstadt", "Kohlwerk Nord", "Neurath", "Ölwerk"])
        cats = sorted(c for p in self.d["plants"] for c in p["fuels"])
        self.assertEqual(cats, ["coal", "coal", "coal", "gas", "gas", "oil"])
        self.assertEqual(set(cats) & {"nuclear", "hydro", "pumped_storage", "other"}, set())

    def test_status_field_is_used(self):
        s = self.d["stats"]
        self.assertEqual(s["not_operating"], {"reserve": 1, "shutdown": 1, "seasonal_conservation": 1})
        self.assertEqual(s["other_fuel"], {"Hydro": 1, "Nuclear": 1, "Waste": 1, "Mixed fossil fuels": 1})
        self.assertEqual(s["foreign"], 1)  # Österreich
        self.assertEqual(s["rows"], 16)

    def test_blocks_become_one_plant(self):
        p = self.by_name["Neurath"]
        self.assertEqual(p["fuels"]["coal"], {"mw": 588.0, "units": 2, "years": [1972, 1972]})  # Block C (reserve) fehlt
        self.assertEqual(p["id"], "BNA0696")
        self.assertEqual(p["operator"], "RWE Power AG")
        self.assertEqual((p["lon"], p["lat"]), (6.615041, 51.039475))
        self.assertFalse(p["offshore"])
        self.assertEqual(p["source"], "opsd")

    def test_mixed_plant_fuels_sorted_by_power(self):
        self.assertEqual(list(self.by_name["Gasstadt"]["fuels"]), ["gas", "coal"])
        self.assertEqual(self.by_name["Gasstadt"]["fuels"]["gas"]["years"], [2004, 2004])

    def test_missing_values_stay_null(self):
        self.assertIsNone(self.by_name["Ölwerk"]["fuels"]["oil"]["years"])  # kein Inbetriebnahmejahr: null, nicht 0
        self.assertNotIn("Gas ohne alles", self.by_name)  # keine Leistung: Block fällt weg, wird nicht zu 0 MW
        self.assertEqual(self.d["stats"]["no_capacity"], 1)

    def test_gross_capacity_only_as_fallback(self):
        self.assertEqual(self.by_name["Gas ohne Netto"]["fuels"]["gas"]["mw"], 120.0)
        self.assertEqual(self.d["stats"]["gross_fallback_blocks"], 1)
        self.assertEqual(self.by_name["Neurath"]["fuels"]["coal"]["mw"], 588.0)  # netto 294, nicht brutto 312

    def test_name_whitespace_cleaned(self):
        self.assertIn("Kohlwerk Nord", self.by_name)
        self.assertEqual(self.by_name["Kohlwerk Nord"]["fuels"]["coal"]["years"], [2003, 2003])  # "2003.0"

    def test_format(self):
        self.assertEqual(self.d["mw_basis"], "netto")
        totals = [sum(v["mw"] for v in p["fuels"].values()) for p in self.d["plants"]]
        self.assertEqual(totals, sorted(totals, reverse=True))
        for p in self.d["plants"]:
            self.assertEqual(set(p) - {"source"}, {"id", "name", "operator", "lon", "lat", "offshore", "fuels"})
            self.assertTrue(set(p["fuels"]) <= CATEGORIES)

    def test_decimal_comma_is_rejected(self):
        from pipeline.sources.opsd import dot_number as opsd_number
        self.assertEqual(opsd_number("294.0"), 294.0)
        self.assertEqual(opsd_number("6.615041000000001"), 6.615041000000001)
        self.assertIsNone(opsd_number(""))
        with self.assertRaises(ValueError):
            opsd_number("294,0")

    def test_fetch_downloads_the_2020_file(self):
        calls = []
        with mock.patch.object(Source, "download", lambda s, url, rel, **kw: calls.append((url, rel, kw))):
            Opsd().fetch(force=True)
        self.assertEqual(calls, [("https://data.open-power-system-data.org/conventional_power_plants/2020-10-01/"
                                  "conventional_power_plants_DE.csv", "conventional_power_plants_DE.csv",
                                  {"force": True, "expect_binary": True})])


if __name__ == "__main__":
    unittest.main()
