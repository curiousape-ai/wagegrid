"""Exercise refresh behavior with local workbook and API fixtures."""

import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import helpers
import fetch_oews as fetch


METROS = [{"area_code": "12420", "bls_area_code": "0012420"}]
OCCUPATIONS = [{"soc": "15-1252"}]


class FetchTests(unittest.TestCase):
    def test_parse_workbook_with_absolute_sheet_target_and_suppressed_cell(self):
        relationship_ns = fetch.NS_REL_TYPE
        workbook_ns = fetch.NS_MAIN[1:-1]
        contents = io.BytesIO()
        with zipfile.ZipFile(contents, "w") as workbook:
            workbook.writestr("xl/workbook.xml", f"""
                <workbook xmlns="{workbook_ns}" xmlns:r="{relationship_ns}">
                  <sheets><sheet name="MSA" r:id="rId1"/></sheets>
                </workbook>""")
            workbook.writestr("xl/_rels/workbook.xml.rels", f"""
                <Relationships xmlns="{fetch.NS_REL[1:-1]}">
                  <Relationship Id="rId1" Target="/xl/worksheets/sheet1.xml"/>
                </Relationships>""")
            workbook.writestr("xl/worksheets/sheet1.xml", f"""
                <worksheet xmlns="{workbook_ns}"><sheetData>
                  <row>
                    <c r="A1" t="inlineStr"><is><t>AREA</t></is></c>
                    <c r="B1" t="inlineStr"><is><t>OCC_CODE</t></is></c>
                    <c r="C1" t="inlineStr"><is><t>A_MEDIAN</t></is></c>
                    <c r="D1" t="inlineStr"><is><t>H_MEDIAN</t></is></c>
                  </row>
                  <row>
                    <c r="A2"><v>12420</v></c>
                    <c r="B2" t="inlineStr"><is><t>15-1252</t></is></c>
                    <c r="C2"><v>134120</v></c>
                    <c r="D2" t="inlineStr"><is><t>*</t></is></c>
                  </row>
                </sheetData></worksheet>""")
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "oews.zip"
            with zipfile.ZipFile(archive, "w") as outer:
                outer.writestr("MSA_M2025_dl.xlsx", contents.getvalue())
            row, = fetch.extract_from_zip(archive, METROS, OCCUPATIONS)
        self.assertEqual(row["annual_median"], 134120)
        self.assertIsNone(row["hourly_median"])
        self.assertIn("hourly_median", row["suppressed"])
        self.assertNotIn("annual_median", row["suppressed"])

    def test_api_ignores_unrequested_series(self):
        requested = fetch.series_id("0012420", "15-1252", "13")
        unexpected = fetch.series_id("0012420", "15-1254", "13")
        response = {"status": "REQUEST_SUCCEEDED", "Results": {"series": [
            {"seriesID": unexpected, "data": [{"year": "2025", "value": "1"}]},
            {"seriesID": requested, "data": [{"year": "2025", "value": "134120"}]},
        ]}}
        with patch.object(fetch, "http_json", return_value=response):
            row, = fetch.fetch_via_api(METROS, OCCUPATIONS, pause=0)
        self.assertEqual(row["annual_median"], 134120)
        self.assertIsNone(row["hourly_median"])

    def test_empty_api_refresh_keeps_previous_seed(self):
        response = {"status": "REQUEST_SUCCEEDED", "Results": {"series": []}}
        with patch.object(fetch.sys, "argv", ["fetch_oews.py", "--api-only"]), \
             patch.object(fetch, "load_catalog", return_value=(METROS, OCCUPATIONS)), \
             patch.object(fetch, "http_json", return_value=response), \
             patch.object(fetch.time, "sleep"), \
             patch.object(fetch, "write_seed") as write_seed, \
             patch.object(fetch, "write_source") as write_source:
            self.assertEqual(fetch.main(), 1)
        write_seed.assert_not_called()
        write_source.assert_not_called()

    def test_wage_parser_rejects_nonfinite_and_negative_values(self):
        for value in ("NaN", "Infinity", "1e999", "-1"):
            with self.subTest(value=value):
                self.assertIsNone(fetch.parse_number(value))
