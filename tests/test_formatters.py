"""Wage formatters print published OEWS figures and leave suppressions blank."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import helpers  # noqa: F401
import build


BLANK = '<span class="blank" title="Not published by BLS">—</span>'


class FormatterTests(unittest.TestCase):
    def test_hourly_and_annual_money(self) -> None:
        self.assertEqual(build.money_hour(64.48), "$64.48")
        self.assertEqual(build.money_hour(80.4), "$80.40")
        self.assertEqual(build.money_year(134120), "$134,120")
        self.assertEqual(build.money_year(134120.4), "$134,120")
        self.assertEqual(build.plain_hour(47.06), "$47.06")
        self.assertEqual(build.plain_year(97890), "$97,890")

    def test_counts_and_ratios(self) -> None:
        self.assertEqual(build.count(31960), "31,960")
        self.assertEqual(build.ratio(2.28), "2.28")
        self.assertEqual(build.ratio(0.7), "0.70")

    def test_missing_values_stay_blank(self) -> None:
        self.assertEqual(build.money_hour(None), BLANK)
        self.assertEqual(build.money_year(None), BLANK)
        self.assertEqual(build.count(None), BLANK)
        self.assertEqual(build.ratio(None), BLANK)
        self.assertEqual(build.plain_hour(None), "not published")
        self.assertEqual(build.plain_year(None), "not published")

    def test_html_escape_quotes_and_ampersands(self) -> None:
        self.assertEqual(build.e('Police and Sheriff\'s Patrol Officers'), "Police and Sheriff&#x27;s Patrol Officers")
        self.assertEqual(build.e("A & B"), "A &amp; B")
        self.assertEqual(build.e(None), "")


if __name__ == "__main__":
    unittest.main()
