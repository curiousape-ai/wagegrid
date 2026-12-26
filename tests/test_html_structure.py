"""Generated pages keep unique titles, one H1, working internal links, and canonical URLs."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import DIST

SITE = "https://wagegrid.pages.dev"
TITLE = re.compile(r"<title>(.*?)</title>", re.S)
DESC = re.compile(r'<meta name="description" content="([^"]*)"')
CANON = re.compile(r'<link rel="canonical" href="([^"]*)"')
HREF = re.compile(r'href="(/[^"]*)"')


def page_url(path: Path) -> str:
    rel = path.relative_to(DIST).as_posix()
    if rel == "404.html":
        return "/404.html"
    return "/" if rel == "index.html" else "/" + rel.replace("index.html", "")


def resolve_internal(href: str) -> Path:
    href = href.split("#", 1)[0].split("?", 1)[0]
    if href == "/":
        return DIST / "index.html"
    if href.startswith("/static/"):
        return DIST / href.lstrip("/")
    if href.endswith("/"):
        return DIST / href.lstrip("/") / "index.html"
    return DIST / href.lstrip("/")


class HtmlStructureTests(unittest.TestCase):
    def test_unique_titles_descriptions_and_single_h1(self) -> None:
        titles: dict[str, Path] = {}
        descriptions: dict[str, Path] = {}
        for path in DIST.rglob("*.html"):
            text = path.read_text(encoding="utf-8")
            title_match = TITLE.search(text)
            desc_match = DESC.search(text)
            self.assertIsNotNone(title_match, path)
            self.assertIsNotNone(desc_match, path)
            title = title_match.group(1).strip()
            desc = desc_match.group(1).strip()
            self.assertTrue(title, path)
            self.assertTrue(desc, path)
            self.assertNotIn(title, titles, f"duplicate title {title}")
            self.assertNotIn(desc, descriptions, f"duplicate description {desc}")
            titles[title] = path
            descriptions[desc] = path
            self.assertEqual(text.count("<h1"), 1, path)
            self.assertIn('lang="en"', text)
            self.assertIn('href="#content"', text)

    def test_canonical_urls_match_page_paths(self) -> None:
        for path in DIST.rglob("*.html"):
            text = path.read_text(encoding="utf-8")
            match = CANON.search(text)
            self.assertIsNotNone(match, path)
            self.assertEqual(match.group(1), SITE + page_url(path), path)

    def test_internal_links_resolve(self) -> None:
        missing = []
        for path in DIST.rglob("*.html"):
            for href in HREF.findall(path.read_text(encoding="utf-8")):
                target = resolve_internal(href)
                if not target.exists():
                    missing.append(f"{path.relative_to(DIST)} -> {href}")
        self.assertEqual(missing, [])

    def test_pair_pages_cross_link_metros_and_occupations(self) -> None:
        page = DIST / "metros" / "chicago-naperville-elgin-il-in" / "registered-nurses" / "index.html"
        text = page.read_text(encoding="utf-8")
        self.assertIn("/metros/austin-round-rock-san-marcos-tx/registered-nurses/", text)
        self.assertIn("/metros/seattle-tacoma-bellevue-wa/registered-nurses/", text)
        self.assertIn("/occupations/registered-nurses/", text)
        self.assertIn("/metros/chicago-naperville-elgin-il-in/", text)
        self.assertIn("$100,490", text)


if __name__ == "__main__":
    unittest.main()
