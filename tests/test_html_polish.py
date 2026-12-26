"""Generated pages keep the SEO, structured-data, and accessibility polish."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import DIST, load_occupations, load_seed


class HtmlPolishTests(unittest.TestCase):
    def test_pages_emit_open_graph_and_twitter_tags(self) -> None:
        html = (DIST / "index.html").read_text(encoding="utf-8")
        self.assertIn('property="og:title"', html)
        self.assertIn('property="og:url"', html)
        self.assertIn('name="twitter:card"', html)

    def test_wage_tables_have_captions_scope_and_scroll_wrappers(self) -> None:
        html = (
            DIST / "metros" / "seattle-tacoma-bellevue-wa" / "registered-nurses" / "index.html"
        ).read_text(encoding="utf-8")
        self.assertIn('class="table-caption"', html)
        self.assertIn("<caption", html)
        self.assertIn('scope="col"', html)
        self.assertIn('scope="row"', html)
        self.assertIn('class="table-wrap"', html)
        self.assertIn('tabindex="0"', html)

    def test_pair_pages_include_dataset_json_ld_and_current_breadcrumb(self) -> None:
        html = (
            DIST / "metros" / "austin-round-rock-san-marcos-tx" / "software-developers" / "index.html"
        ).read_text(encoding="utf-8")
        self.assertIn('"@type": "Dataset"', html)
        self.assertIn("Occupational Employment and Wage Statistics, May 2025.", html)
        self.assertIn('aria-current="page">Software developers', html)
        self.assertIn('href="/metros/">Metros', html)
        self.assertIn("$134,120", html)
        self.assertIn('id="content" tabindex="-1"', html)

    def test_home_has_website_json_ld_and_published_metro_card_medians(self) -> None:
        html = (DIST / "index.html").read_text(encoding="utf-8")
        self.assertIn('"@type": "WebSite"', html)
        self.assertIn("OEWS May 2025 annual median $134,120 for Software developers", html)
        self.assertIn("OEWS May 2025 annual median $167,280 for Software developers", html)

    def test_llms_lists_every_occupation_and_sitemap_uses_seed_date(self) -> None:
        llms = (DIST / "llms.txt").read_text(encoding="utf-8")
        for occ in load_occupations():
            self.assertIn(f"/occupations/{occ['slug']}/", llms)
        sitemap = (DIST / "sitemap.xml").read_text(encoding="utf-8")
        retrieved = load_seed()["source"]["retrieved"]
        self.assertIn(f"<lastmod>{retrieved}</lastmod>", sitemap)
        self.assertNotIn("404.html", sitemap)

    def test_not_found_page_links_to_hubs(self) -> None:
        html = (DIST / "404.html").read_text(encoding="utf-8")
        self.assertIn("Page not found", html)
        self.assertIn('href="/metros/"', html)
        self.assertIn('href="/occupations/"', html)
        self.assertIn('href="/about/"', html)
        self.assertIn('href="/compare/"', html)


if __name__ == "__main__":
    unittest.main()
