"""Generated HTML may only show seed wages or gaps between published annual medians."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import DIST, load_seed

DOLLAR = re.compile(r"\$\d{1,3}(?:,\d{3})*(?:\.\d{2})?")
CITATION = "U.S. Bureau of Labor Statistics, Occupational Employment and Wage Statistics, May 2025."


def allowed_dollar_amounts() -> set[str]:
    allowed: set[str] = set()
    annual_medians: list[int] = []
    for row in load_seed()["observations"]:
        for field in ("hourly_mean", "hourly_median"):
            value = row.get(field)
            if value is not None:
                allowed.add(f"${value:,.2f}")
        for field in ("annual_mean", "annual_median"):
            value = row.get(field)
            if value is not None:
                rounded = int(round(value))
                allowed.add(f"${rounded:,}")
                if field == "annual_median":
                    annual_medians.append(rounded)
    for left in annual_medians:
        for right in annual_medians:
            gap = abs(left - right)
            if gap:
                allowed.add(f"${gap:,}")
    return allowed


class HtmlWageTests(unittest.TestCase):
    def test_every_html_page_cites_bls_oews(self) -> None:
        pages = [path for path in DIST.rglob("*.html") if path.name != "404.html"]
        self.assertGreaterEqual(len(pages), 400)
        for path in pages:
            text = path.read_text(encoding="utf-8")
            self.assertIn(CITATION, text, path)

    def test_dollar_amounts_come_from_seed_or_published_median_gaps(self) -> None:
        allowed = allowed_dollar_amounts()
        unexpected: list[str] = []
        for path in DIST.rglob("*.html"):
            for match in DOLLAR.findall(path.read_text(encoding="utf-8")):
                if match not in allowed:
                    unexpected.append(f"{path.relative_to(DIST)}: {match}")
        self.assertEqual(unexpected, [])

    def test_teacher_pages_omit_hourly_wages(self) -> None:
        pair = DIST / "metros" / "austin-round-rock-san-marcos-tx" / "elementary-school-teachers" / "index.html"
        hub = DIST / "occupations" / "elementary-school-teachers" / "index.html"
        pair_text = pair.read_text(encoding="utf-8")
        hub_text = hub.read_text(encoding="utf-8")
        self.assertIn("$61,270", pair_text)
        self.assertNotIn("Hourly median", pair_text)
        self.assertNotIn("Hourly mean", pair_text)
        self.assertIn("annual-only", pair_text)
        self.assertNotIn("Hourly median", hub_text)
        self.assertIn("does not publish hourly", hub_text)


if __name__ == "__main__":
    unittest.main()
