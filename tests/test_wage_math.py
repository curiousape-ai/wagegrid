"""Median-gap math uses published annual wages only and never fills a suppression."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import load_occupations, seed_rows
import build


class WageMathTests(unittest.TestCase):
    def test_annual_only_when_hourly_wages_are_missing(self) -> None:
        teachers = next(o for o in load_occupations() if o["soc"] == "25-2021")
        nurses = next(o for o in load_occupations() if o["soc"] == "29-1141")
        rows = seed_rows()
        self.assertTrue(build.annual_only(teachers, rows[("12420", "25-2021")]))
        self.assertFalse(build.annual_only(nurses, rows[("12420", "29-1141")]))
        unpublished_hourly = {
            "hourly_mean": None,
            "hourly_median": None,
            "annual_mean": 50000,
            "annual_median": 49000,
        }
        self.assertTrue(build.annual_only(nurses, unpublished_hourly))

    def test_signed_year_delta_from_published_medians(self) -> None:
        # Austin vs Seattle software-developer annual medians from the seed.
        self.assertEqual(build.signed_year_delta(134120, 167280), "+$33,160")
        self.assertEqual(build.signed_year_delta(167280, 134120), "−$33,160")
        self.assertEqual(build.signed_year_delta(134120, 134120), "same")
        blank = '<span class="blank" title="Not published by BLS">—</span>'
        self.assertEqual(build.signed_year_delta(None, 134120), blank)
        self.assertEqual(build.signed_year_delta(134120, None), blank)

    def test_median_compare_parts_skip_unpublished_peers(self) -> None:
        austin = {"short_name": "Austin"}
        chicago = {"short_name": "Chicago"}
        seattle = {"short_name": "Seattle"}
        parts = build.median_compare_parts(
            134120,
            [
                (chicago, {"annual_median": 134380}),
                (seattle, {"annual_median": None}),
            ],
        )
        self.assertEqual(parts[0], "$260 lower than Chicago ($134,380)")
        self.assertEqual(parts[1], "Seattle has no published annual median")
        same = build.median_compare_parts(100, [(austin, {"annual_median": 100})])
        self.assertEqual(same, ["the same as Austin ($100)"])


if __name__ == "__main__":
    unittest.main()
