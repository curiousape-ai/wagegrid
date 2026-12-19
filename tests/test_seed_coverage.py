"""Seed coverage: every catalog metro × occupation has one OEWS observation."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import load_metros, load_occupations, load_seed, seed_rows


class SeedCoverageTests(unittest.TestCase):
    def test_source_citation_is_oews_may_2025(self) -> None:
        source = load_seed()["source"]
        self.assertEqual(source["period"], "May 2025")
        self.assertEqual(source["publisher"], "U.S. Bureau of Labor Statistics")
        self.assertEqual(
            source["citation"],
            "U.S. Bureau of Labor Statistics, Occupational Employment and Wage Statistics, May 2025.",
        )
        self.assertEqual(source["url"], "https://www.bls.gov/oes/")

    def test_one_observation_per_catalog_pair(self) -> None:
        metros = load_metros()
        occupations = load_occupations()
        rows = seed_rows()
        expected = {(m["area_code"], o["soc"]) for m in metros for o in occupations}
        self.assertEqual(set(rows), expected)
        self.assertEqual(len(load_seed()["observations"]), len(expected))

    def test_observation_keys_are_stable(self) -> None:
        required = {
            "area_code",
            "soc",
            "employment",
            "hourly_mean",
            "annual_mean",
            "hourly_median",
            "annual_median",
            "employment_per_1000",
            "location_quotient",
            "suppressed",
        }
        for row in load_seed()["observations"]:
            self.assertEqual(set(row), required)


if __name__ == "__main__":
    unittest.main()
