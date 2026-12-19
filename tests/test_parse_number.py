"""OEWS cell parsing: published numbers stay numeric; BLS suppressions become None."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import helpers  # noqa: F401  # puts scripts/ on sys.path
import fetch_oews


class ParseNumberTests(unittest.TestCase):
    def test_published_integers_and_decimals(self) -> None:
        self.assertEqual(fetch_oews.parse_number("31960"), 31960)
        self.assertEqual(fetch_oews.parse_number("31,960"), 31960)
        self.assertEqual(fetch_oews.parse_number("64.48"), 64.48)
        self.assertEqual(fetch_oews.parse_number(2.28), 2.28)
        self.assertEqual(fetch_oews.parse_number("0.67"), 0.67)

    def test_suppression_tokens_are_missing(self) -> None:
        for token in (None, "", "*", "**", "***", "#", "N/A", "NA", "-", "–", "—", "  "):
            with self.subTest(token=token):
                self.assertIsNone(fetch_oews.parse_number(token))

    def test_unparseable_text_is_missing(self) -> None:
        self.assertIsNone(fetch_oews.parse_number("withheld"))
        self.assertIsNone(fetch_oews.parse_number("n.a."))


if __name__ == "__main__":
    unittest.main()
