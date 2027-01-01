"""Invalid data must fail before replacing the generated site."""

import unittest
from unittest.mock import patch

from helpers import load_metros, load_occupations, load_seed
import build


class BuildInputTests(unittest.TestCase):
    def setUp(self):
        self.seed = load_seed()
        inputs = {
            "metros.json": {"metros": load_metros()},
            "occupations.json": {"occupations": load_occupations()},
            "oews-may2025-seed.json": self.seed,
        }
        self.enterContext(patch.object(build, "load_json", side_effect=lambda path: inputs[path.name]))
        self.first = self.seed["observations"][0]
        self.label = f"{self.first['area_code']}/{self.first['soc']}"

    def test_duplicate_observation_cannot_overwrite_a_wage(self):
        self.seed["observations"].append(dict(self.first, annual_median=1))
        with self.assertRaisesRegex(SystemExit, f"Duplicate seed observation: {self.label}"):
            build.Site()

    def test_non_numeric_and_nonfinite_wages_are_rejected(self):
        for value in ("12345", True, float("inf"), float("nan"), -1, 0):
            with self.subTest(value=value):
                self.first["annual_median"] = value
                with self.assertRaisesRegex(SystemExit, f"Invalid annual_median.*{self.label}"):
                    build.Site()

    def test_blank_wage_without_suppression_is_rejected(self):
        self.first["annual_median"] = None
        with self.assertRaisesRegex(SystemExit, f"Inconsistent suppressions.*{self.label}"):
            build.Site()

    def test_old_seed_cannot_be_published_under_current_citation(self):
        self.seed["source"]["period"] = "May 2024"
        with self.assertRaisesRegex(SystemExit, "Seed source must match"):
            build.Site()
