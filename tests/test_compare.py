"""The /compare/ tool is generated from the seed and stays honest about suppressions."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import DIST, load_metros, load_occupations, load_seed, seed_rows

CITATION = "U.S. Bureau of Labor Statistics, Occupational Employment and Wage Statistics, May 2025."


class CompareToolTests(unittest.TestCase):
    def test_compare_page_cites_bls_and_is_not_a_col_index(self) -> None:
        html = (DIST / "compare" / "index.html").read_text(encoding="utf-8")
        self.assertIn(CITATION, html)
        self.assertIn("occupational wage ratio", html)
        self.assertIn("not a cost-of-living index", html)
        self.assertIn('id="compare-form"', html)
        self.assertIn('id="equiv-form"', html)
        self.assertIn("/static/compare.js", html)
        self.assertIn("If you make $X in Metro A, the OEWS median ratio in Metro B is $Y", html)
        for metro in load_metros():
            self.assertIn(metro["slug"], html)
        for occ in load_occupations():
            self.assertIn(occ["slug"], html)

    def test_compare_json_matches_seed_and_keeps_suppressions_blank(self) -> None:
        payload = json.loads((DIST / "compare" / "oews-may2025.json").read_text(encoding="utf-8"))
        metros = load_metros()
        occupations = load_occupations()
        rows = seed_rows()
        self.assertEqual(payload["citation"], CITATION)
        self.assertEqual(len(payload["metros"]), len(metros))
        self.assertEqual(len(payload["occupations"]), len(occupations))
        self.assertEqual(len(payload["observations"]), len(metros) * len(occupations))
        for metro in metros:
            for occ in occupations:
                key = f"{metro['area_code']}|{occ['soc']}"
                exported = payload["observations"][key]
                seed = rows[(metro["area_code"], occ["soc"])]
                for field in (
                    "employment",
                    "hourly_mean",
                    "annual_mean",
                    "hourly_median",
                    "annual_median",
                    "location_quotient",
                ):
                    self.assertEqual(exported[field], seed[field], key)
                self.assertEqual(exported["suppressed"], seed["suppressed"], key)
        miami_web = payload["observations"]["33100|15-1254"]
        self.assertIsNone(miami_web["annual_median"])
        self.assertIsNone(miami_web["hourly_median"])
        teacher = payload["observations"]["12420|25-2021"]
        self.assertIsNone(teacher["hourly_median"])
        self.assertTrue(teacher["annual_only"])
        self.assertEqual(teacher["annual_median"], 61270)

    def test_home_metro_and_occupation_pages_link_to_compare(self) -> None:
        home = (DIST / "index.html").read_text(encoding="utf-8")
        metro = (DIST / "metros" / "austin-round-rock-san-marcos-tx" / "index.html").read_text(
            encoding="utf-8"
        )
        occupation = (DIST / "occupations" / "software-developers" / "index.html").read_text(
            encoding="utf-8"
        )
        pair = (
            DIST / "metros" / "austin-round-rock-san-marcos-tx" / "software-developers" / "index.html"
        ).read_text(encoding="utf-8")
        self.assertIn('href="/compare/"', home)
        self.assertIn('href="/compare/?metro=austin-round-rock-san-marcos-tx"', metro)
        self.assertIn("/compare/?occupation=software-developers", occupation)
        self.assertIn("/compare/?occupation=software-developers", pair)
        self.assertIn("$134,120", pair)

    def test_seed_covers_expanded_catalog(self) -> None:
        seed = load_seed()
        metros = load_metros()
        occupations = load_occupations()
        self.assertEqual(len(seed["observations"]), len(metros) * len(occupations))
        self.assertEqual(seed["source"]["period"], "May 2025")
        self.assertIn("workbook", seed["source"]["method"].lower())


if __name__ == "__main__":
    unittest.main()
