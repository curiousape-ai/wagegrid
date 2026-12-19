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
        self.assertEqual(len(metros), 3)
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
