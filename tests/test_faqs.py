"""FAQ answers quote published seed wages and stay honest about suppressions."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import load_metros, load_occupations, seed_rows
import build


class FaqTests(unittest.TestCase):
    def setUp(self) -> None:
        self.metros = {m["slug"]: m for m in load_metros()}
        self.occs = {o["slug"]: o for o in load_occupations()}
        self.rows = seed_rows()

    def test_austin_software_developer_faqs_use_seed_figures(self) -> None:
        metro = self.metros["austin-round-rock-san-marcos-tx"]
        occ = self.occs["software-developers"]
        obs = self.rows[(metro["area_code"], occ["soc"])]
        others = [
            (m, self.rows[(m["area_code"], occ["soc"])])
            for m in load_metros()
            if m["slug"] != metro["slug"]
        ]
        faqs = build.pair_faqs(metro, occ, obs, False, others)
        answers = " ".join(item["a"] for item in faqs)
        self.assertIn("$134,120", answers)
        self.assertIn("$64.48", answers)
        self.assertIn("31,960", answers)
        self.assertIn("$143,630", answers)
        self.assertIn("exclude the self-employed", answers)
        self.assertNotIn("not published", answers.lower())

    def test_teacher_faqs_do_not_invent_hourly_pay(self) -> None:
        metro = self.metros["seattle-tacoma-bellevue-wa"]
        occ = self.occs["elementary-school-teachers"]
        obs = self.rows[(metro["area_code"], occ["soc"])]
        faqs = build.pair_faqs(metro, occ, obs, True, [])
        hourly = next(item for item in faqs if "hourly wage" in item["q"])
        self.assertIn("does not publish hourly", hourly["a"])
        self.assertNotIn("$", hourly["a"])
        median = next(item for item in faqs if "median annual wage" in item["q"])
        self.assertIn("$102,920", median["a"])

    def test_occupation_faqs_rank_published_software_developer_medians(self) -> None:
        occ = self.occs["software-developers"]
        scored = []
        for metro in load_metros():
            obs = self.rows[(metro["area_code"], occ["soc"])]
            scored.append((obs.get("annual_median"), metro, obs))
        faqs = build.occupation_faqs(occ, scored)
        ranking = faqs[0]["a"]
        self.assertIn("San Jose-Sunnyvale-Santa Clara, CA", ranking)
        self.assertIn("$213,110", ranking)
        self.assertIn("Austin $134,120", ranking)
        self.assertIn("Chicago $134,380", ranking)
        self.assertIn("Seattle $167,280", ranking)

    def test_missing_median_faq_does_not_invent_a_wage(self) -> None:
        metro = self.metros["austin-round-rock-san-marcos-tx"]
        occ = self.occs["software-developers"]
        obs = dict(self.rows[(metro["area_code"], occ["soc"])])
        obs["annual_median"] = None
        faqs = build.pair_faqs(metro, occ, obs, False, [])
        self.assertIn("did not publish an annual median", faqs[0]["a"])
        self.assertNotIn("$134,120", faqs[0]["a"])


if __name__ == "__main__":
    unittest.main()
