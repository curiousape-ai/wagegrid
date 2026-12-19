"""Suppressed BLS cells stay null and are listed; teacher hourly wages stay unpublished."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import load_seed, seed_rows
import fetch_oews

WAGE_FIELDS = (
    "employment",
    "hourly_mean",
    "annual_mean",
    "hourly_median",
    "annual_median",
    "employment_per_1000",
    "location_quotient",
)


class SuppressionTests(unittest.TestCase):
    def test_suppressed_list_matches_null_fields(self) -> None:
        for row in load_seed()["observations"]:
            expected = [name for name in WAGE_FIELDS if row.get(name) is None]
            self.assertEqual(row["suppressed"], expected, row)

    def test_mark_suppressed_lists_missing_fields_only(self) -> None:
        row = fetch_oews.empty_observation("12420", "25-2021")
        row["annual_median"] = 1
        fetch_oews.mark_suppressed(row)
        self.assertIn("hourly_median", row["suppressed"])
        self.assertNotIn("annual_median", row["suppressed"])

    def test_teacher_hourly_wages_are_unpublished_in_every_metro(self) -> None:
        rows = seed_rows()
        for area in ("12420", "16980", "42660"):
            row = rows[(area, "25-2021")]
            self.assertIsNone(row["hourly_mean"])
            self.assertIsNone(row["hourly_median"])
            self.assertIsNotNone(row["annual_median"])
            self.assertEqual(row["suppressed"], ["hourly_mean", "hourly_median"])

    def test_non_teacher_rows_in_this_seed_have_hourly_wages(self) -> None:
        for row in load_seed()["observations"]:
            if row["soc"] == "25-2021":
                continue
            self.assertIsNotNone(row["hourly_median"], row)
            self.assertEqual(row["suppressed"], [])


if __name__ == "__main__":
    unittest.main()
