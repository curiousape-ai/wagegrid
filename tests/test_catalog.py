"""Catalog integrity: unique slugs, SOC codes, and metro area codes."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import load_metros, load_occupations


class CatalogTests(unittest.TestCase):
    def test_metros_have_unique_slugs_and_area_codes(self) -> None:
        metros = load_metros()
        self.assertGreaterEqual(len(metros), 15)
        self.assertLessEqual(len(metros), 20)
        codes = {m["area_code"] for m in metros}
        self.assertTrue({"12420", "16980", "42660"}.issubset(codes))
        expected = {
            "12420": "Austin-Round Rock-San Marcos, TX",
            "16980": "Chicago-Naperville-Elgin, IL-IN",
            "42660": "Seattle-Tacoma-Bellevue, WA",
            "35620": "New York-Newark-Jersey City, NY-NJ",
            "31080": "Los Angeles-Long Beach-Anaheim, CA",
            "41860": "San Francisco-Oakland-Fremont, CA",
            "41940": "San Jose-Sunnyvale-Santa Clara, CA",
            "19100": "Dallas-Fort Worth-Arlington, TX",
            "26420": "Houston-Pasadena-The Woodlands, TX",
            "47900": "Washington-Arlington-Alexandria, DC-VA-MD-WV",
            "14460": "Boston-Cambridge-Newton, MA-NH",
            "12060": "Atlanta-Sandy Springs-Roswell, GA",
            "33100": "Miami-Fort Lauderdale-West Palm Beach, FL",
            "38060": "Phoenix-Mesa-Chandler, AZ",
            "19740": "Denver-Aurora-Centennial, CO",
            "37980": "Philadelphia-Camden-Wilmington, PA-NJ-DE-MD",
            "33460": "Minneapolis-St. Paul-Bloomington, MN-WI",
            "41740": "San Diego-Chula Vista-Carlsbad, CA",
            "39580": "Raleigh-Cary, NC",
            "16740": "Charlotte-Concord-Gastonia, NC-SC",
        }
        by_code = {m["area_code"]: m["name"] for m in metros}
        for code, name in expected.items():
            self.assertEqual(by_code.get(code), name)
        slugs = [m["slug"] for m in metros]
        areas = [m["area_code"] for m in metros]
        bls_areas = [m["bls_area_code"] for m in metros]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertEqual(len(areas), len(set(areas)))
        self.assertEqual(len(bls_areas), len(set(bls_areas)))
        for metro in metros:
            self.assertTrue(metro["name"])
            self.assertTrue(metro["short_name"])
            self.assertEqual(len(metro["area_code"]), 5)
            self.assertEqual(metro["bls_area_code"], metro["area_code"].zfill(7))

    def test_occupations_have_unique_slugs_and_soc_codes(self) -> None:
        occupations = load_occupations()
        self.assertEqual(len(occupations), 25)
        slugs = [o["slug"] for o in occupations]
        socs = [o["soc"] for o in occupations]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertEqual(len(socs), len(set(socs)))
        for occ in occupations:
            self.assertRegex(occ["soc"], r"^\d{2}-\d{4}$")
            self.assertTrue(occ["title"])
            self.assertTrue(occ["short_title"])
            self.assertIsInstance(occ.get("aliases", []), list)

    def test_elementary_teachers_are_marked_annual_only(self) -> None:
        teachers = next(o for o in load_occupations() if o["soc"] == "25-2021")
        self.assertTrue(teachers.get("annual_only"))
        others = [o for o in load_occupations() if o["soc"] != "25-2021"]
        self.assertTrue(all(not o.get("annual_only") for o in others))


if __name__ == "__main__":
    unittest.main()
