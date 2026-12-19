"""BLS OE metro series IDs encode area, SOC, and data type without inventing wages."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import load_metros, load_occupations
import fetch_oews


class SeriesIdTests(unittest.TestCase):
    def test_round_trip_for_catalog_metros_and_occupations(self) -> None:
        for metro in load_metros():
            for occ in load_occupations():
                for dtype, field in fetch_oews.DATA_TYPES.items():
                    sid = fetch_oews.series_id(metro["bls_area_code"], occ["soc"], dtype)
                    parsed = fetch_oews.parse_series_id(sid)
                    self.assertIsNotNone(parsed, sid)
                    area7, soc, parsed_dtype = parsed
                    self.assertEqual(area7, metro["bls_area_code"])
                    self.assertEqual(soc, occ["soc"])
                    self.assertEqual(parsed_dtype, dtype)
                    self.assertEqual(fetch_oews.DATA_TYPES[parsed_dtype], field)

    def test_known_austin_software_developer_median_series(self) -> None:
        sid = fetch_oews.series_id("0012420", "15-1252", "13")
        self.assertEqual(sid, "OEUM001242000000015125213")
        self.assertEqual(fetch_oews.parse_series_id(sid), ("0012420", "15-1252", "13"))

    def test_rejects_malformed_series_ids(self) -> None:
        self.assertIsNone(fetch_oews.parse_series_id("OEUS000000000000015125213"))
        self.assertIsNone(fetch_oews.parse_series_id("not-a-series"))
        self.assertIsNone(fetch_oews.parse_series_id("OEUM0012420000000151252"))


if __name__ == "__main__":
    unittest.main()
