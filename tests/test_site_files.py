"""Sitemap, robots, redirects, and llms.txt stay complete and cite OEWS."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import DIST, load_metros, load_occupations

SITE = "https://wagegrid.pages.dev"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


class SiteFileTests(unittest.TestCase):
    def test_sitemap_lists_every_html_page(self) -> None:
        html_urls = set()
        for path in DIST.rglob("*.html"):
            if path.name == "404.html":
                continue
            rel = path.relative_to(DIST).as_posix()
            html_urls.add("/" if rel == "index.html" else "/" + rel.replace("index.html", ""))
        tree = ET.parse(DIST / "sitemap.xml")
        locs = [node.text for node in tree.findall("sm:url/sm:loc", NS)]
        sitemap_paths = {loc.removeprefix(SITE) for loc in locs}
        self.assertEqual(sitemap_paths, html_urls)
        self.assertIn("/compare/", sitemap_paths)
        self.assertGreaterEqual(len(locs), 400)

    def test_robots_allows_crawl_and_points_at_sitemap(self) -> None:
        text = (DIST / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("User-agent: *", text)
        self.assertIn("Allow: /", text)
        self.assertIn(f"Sitemap: {SITE}/sitemap.xml", text)
        self.assertIn(f"{SITE}/llms.txt", text)

    def test_redirects_cover_metro_and_occupation_aliases(self) -> None:
        text = (DIST / "_redirects").read_text(encoding="utf-8")
        for metro in load_metros():
            self.assertIn(f"/{metro['aliases'][-1]} /metros/{metro['slug']}/ 301", text)
            for occ in load_occupations():
                for alias in occ.get("aliases", []):
                    self.assertIn(
                        f"/occupations/{alias} /occupations/{occ['slug']}/ 301",
                        text,
                    )
                    self.assertIn(
                        f"/metros/{metro['slug']}/{alias} /metros/{metro['slug']}/{occ['slug']}/ 301",
                        text,
                    )

    def test_llms_txt_cites_oews_and_lists_metro_hubs(self) -> None:
        text = (DIST / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("BLS OEWS May 2025", text)
        self.assertIn("https://www.bls.gov/oes/", text)
        self.assertIn("Do not invent wages", text)
        self.assertIn("/compare/", text)
        for metro in load_metros():
            self.assertIn(f"{SITE}/metros/{metro['slug']}/", text)
            self.assertIn(metro["area_code"], text)


if __name__ == "__main__":
    unittest.main()
