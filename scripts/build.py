#!/usr/bin/env python3
"""Build the WageGrid static site from catalogs and the OEWS seed."""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "catalog"
DATA = ROOT / "data"
SRC_STATIC = ROOT / "src" / "static"
DIST = ROOT / "dist"

SITE_NAME = "WageGrid"
SITE_URL = os.environ.get("WAGEGRID_SITE_URL", "https://wagegrid.pages.dev").rstrip("/")
PERIOD = "May 2025"
CITATION = (
    "U.S. Bureau of Labor Statistics, Occupational Employment and Wage Statistics, May 2025."
)
BLS_OES = "https://www.bls.gov/oes/"
BLS_TABLES = "https://www.bls.gov/oes/tables.htm"
ADVICE = (
    "These figures are informational republications of BLS OEWS. "
    "They are not legal, career, or hiring advice."
)
# Catalog order, not a search ranking or invented volume.

WAGE_FIELDS = (
    "employment", "hourly_mean", "annual_mean", "hourly_median", "annual_median",
    "employment_per_1000", "location_quotient",
)

RELATED_GROUPS = (
    ("15-1252", "15-2051", "15-1254", "27-1024"),
    ("29-1141", "29-1292", "29-1123", "31-9092"),
    ("47-2111", "47-2152", "49-9021", "47-2031", "47-2061", "17-2051"),
    ("13-2011", "13-2051", "13-1111", "11-2021"),
    ("35-1011", "35-3011", "41-1011"),
    ("33-3051", "21-1021", "25-2021"),
    ("53-3032", "47-2061", "41-1011"),
)


def load_json(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"Missing required file: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}") from exc


def e(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def money_hour(value: float | int | None) -> str:
    if value is None:
        return '<span class="blank" title="Not published by BLS">—</span>'
    return f"${value:,.2f}"


def money_year(value: float | int | None) -> str:
    if value is None:
        return '<span class="blank" title="Not published by BLS">—</span>'
    return f"${int(round(value)):,}"


def count(value: float | int | None) -> str:
    if value is None:
        return '<span class="blank" title="Not published by BLS">—</span>'
    return f"{int(round(value)):,}"


def ratio(value: float | int | None) -> str:
    if value is None:
        return '<span class="blank" title="Not published by BLS">—</span>'
    return f"{float(value):.2f}"


def plain_hour(value: float | int | None) -> str:
    return "not published" if value is None else f"${value:,.2f}"


def plain_year(value: float | int | None) -> str:
    return "not published" if value is None else f"${int(round(value)):,}"


def annual_only(occ: dict, row: dict) -> bool:
    if occ.get("annual_only"):
        return True
    hourly_missing = row.get("hourly_mean") is None and row.get("hourly_median") is None
    annual_present = row.get("annual_mean") is not None or row.get("annual_median") is not None
    return hourly_missing and annual_present


def median_compare_parts(this_median: float | int, others: list[tuple[dict, dict]]) -> list[str]:
    parts = []
    for metro, obs in others:
        other = obs.get("annual_median")
        if other is None:
            parts.append(f"{metro['short_name']} has no published annual median")
            continue
        diff = int(round(this_median)) - int(round(other))
        if diff == 0:
            parts.append(f"the same as {metro['short_name']} ({plain_year(other)})")
        elif diff > 0:
            parts.append(f"{plain_year(diff)} higher than {metro['short_name']} ({plain_year(other)})")
        else:
            parts.append(f"{plain_year(abs(diff))} lower than {metro['short_name']} ({plain_year(other)})")
    return parts


def pair_faqs(metro: dict, occ: dict, obs: dict, only_annual: bool, other_rows: list[tuple[dict, dict]]) -> list[dict]:
    faqs: list[dict] = []
    if obs.get("annual_median") is not None:
        faqs.append(
            {
                "q": f"What is the median annual wage for {occ['short_title']} in {metro['short_name']}?",
                "a": (
                    f"The OEWS {PERIOD} annual median for {occ['title']} in {metro['name']} "
                    f"is {plain_year(obs['annual_median'])}."
                ),
            }
        )
    else:
        faqs.append(
            {
                "q": f"Is an annual median published for {occ['short_title']} in {metro['short_name']}?",
                "a": (
                    f"BLS did not publish an annual median for {occ['title']} in {metro['name']} "
                    f"in OEWS {PERIOD}."
                ),
            }
        )
    if only_annual:
        faqs.append(
            {
                "q": f"Does OEWS publish an hourly wage for {occ['short_title']} in {metro['short_name']}?",
                "a": (
                    f"No. OEWS {PERIOD} does not publish hourly mean or median for {occ['title']} "
                    f"in {metro['name']}. WageGrid shows annual wages only and does not convert annual to hourly."
                ),
            }
        )
    elif obs.get("hourly_median") is not None:
        faqs.append(
            {
                "q": f"What is the hourly median for {occ['short_title']} in {metro['short_name']}?",
                "a": (
                    f"The OEWS {PERIOD} hourly median for {occ['title']} in {metro['name']} "
                    f"is {plain_hour(obs['hourly_median'])}."
                ),
            }
        )
    if obs.get("employment") is not None:
        faqs.append(
            {
                "q": f"How many {occ['short_title']} work in {metro['short_name']}?",
                "a": (
                    f"OEWS {PERIOD} estimates {int(round(obs['employment'])):,} wage-and-salary "
                    f"{occ['title']} in {metro['name']}. Self-employed workers are excluded."
                ),
            }
        )
    else:
        faqs.append(
            {
                "q": f"How many {occ['short_title']} work in {metro['short_name']}?",
                "a": f"Employment for {occ['title']} in {metro['name']} is suppressed in OEWS {PERIOD}.",
            }
        )
    if obs.get("location_quotient") is not None:
        faqs.append(
            {
                "q": f"What is the location quotient for {occ['short_title']} in {metro['short_name']}?",
                "a": (
                    f"The OEWS {PERIOD} location quotient is {float(obs['location_quotient']):.2f}. "
                    f"Values above 1.00 mean {occ['title']} are more concentrated in {metro['name']} "
                    f"than in the national occupational mix."
                ),
            }
        )
    if obs.get("annual_mean") is not None:
        faqs.append(
            {
                "q": f"What is the mean annual wage for {occ['short_title']} in {metro['short_name']}?",
                "a": (
                    f"The OEWS {PERIOD} annual mean for {occ['title']} in {metro['name']} "
                    f"is {plain_year(obs['annual_mean'])}."
                ),
            }
        )
    this_median = obs.get("annual_median")
    if this_median is not None and other_rows:
        parts = median_compare_parts(this_median, other_rows)
        if parts:
            faqs.append(
                {
                    "q": (
                        f"How does {metro['short_name']}'s {occ['short_title']} median "
                        f"compare to the other WageGrid metros?"
                    ),
                    "a": (
                        f"{metro['short_name']}'s published OEWS {PERIOD} annual median "
                        f"({plain_year(this_median)}) is " + " and ".join(parts) + ". "
                        "These are published medians minus published medians. "
                        "WageGrid does not adjust for cost of living."
                    ),
                }
            )
    faqs.append(
        {
            "q": "Does this wage include self-employed workers?",
            "a": (
                "No. OEWS estimates cover wage-and-salary workers and exclude the self-employed. "
                "WageGrid does not add a self-employment figure."
            ),
        }
    )
    faqs.append(
        {
            "q": "Why is a wage cell blank?",
            "a": "BLS withholds some OEWS estimates for quality or confidentiality. WageGrid does not fill those cells.",
        }
    )
    return faqs


def occupation_faqs(occ: dict, scored: list[tuple[object, dict, dict]]) -> list[dict]:
    faqs: list[dict] = []
    published = [(metro, obs) for _score, metro, obs in scored if obs.get("annual_median") is not None]
    if published:
        ranked = sorted(published, key=lambda item: item[1]["annual_median"], reverse=True)
        best_metro, best_obs = ranked[0]
        listing = ", ".join(f"{m['short_name']} {plain_year(o['annual_median'])}" for m, o in ranked)
        faqs.append(
            {
                "q": f"Which WageGrid metro has the highest {occ['short_title']} annual median?",
                "a": (
                    f"{best_metro['name']} has the highest published OEWS {PERIOD} annual median "
                    f"for {occ['title']} ({plain_year(best_obs['annual_median'])}). "
                    f"Among metros with a published median: {listing}. "
                    "WageGrid does not rank suppressed cells or invent a missing wage."
                ),
            }
        )
    else:
        faqs.append(
            {
                "q": f"Which WageGrid metro has the highest {occ['short_title']} annual median?",
                "a": (
                    f"OEWS {PERIOD} does not publish enough annual medians to rank {occ['title']} "
                    "across the WageGrid metros."
                ),
            }
        )
    employed = [(metro, obs) for _score, metro, obs in scored if obs.get("employment") is not None]
    if employed:
        ranked = sorted(employed, key=lambda item: item[1]["employment"], reverse=True)
        top_metro, top_obs = ranked[0]
        listing = ", ".join(f"{m['short_name']} {int(round(o['employment'])):,}" for m, o in ranked)
        faqs.append(
            {
                "q": f"Which WageGrid metro employs the most {occ['short_title']}?",
                "a": (
                    f"{top_metro['name']} has the highest published OEWS {PERIOD} employment "
                    f"for {occ['title']} ({int(round(top_obs['employment'])):,} wage-and-salary workers). "
                    f"Published employment: {listing}. Self-employed workers are excluded."
                ),
            }
        )
    lqs = [(metro, obs) for _score, metro, obs in scored if obs.get("location_quotient") is not None]
    if lqs:
        ranked = sorted(lqs, key=lambda item: item[1]["location_quotient"], reverse=True)
        top_metro, top_obs = ranked[0]
        listing = ", ".join(f"{m['short_name']} {float(o['location_quotient']):.2f}" for m, o in ranked)
        faqs.append(
            {
                "q": f"Where are {occ['short_title']} most concentrated relative to the national mix?",
                "a": (
                    f"{top_metro['short_name']} has the highest published location quotient "
                    f"({float(top_obs['location_quotient']):.2f}). Published LQs: {listing}."
                ),
            }
        )
    hourly_rows = [(metro, obs) for _score, metro, obs in scored if obs.get("hourly_median") is not None]
    if not hourly_rows:
        faqs.append(
            {
                "q": f"Does OEWS publish hourly pay for {occ['short_title']}?",
                "a": (
                    f"Not in this slice. OEWS {PERIOD} does not publish hourly mean or median for "
                    f"{occ['title']} in the WageGrid metros. WageGrid does not convert annual wages to hourly."
                ),
            }
        )
    else:
        bits = []
        for _score, metro, obs in scored:
            if obs.get("hourly_median") is not None:
                bits.append(f"{metro['short_name']} {plain_hour(obs['hourly_median'])}")
            else:
                bits.append(f"{metro['short_name']} not published")
        faqs.append(
            {
                "q": f"What is the hourly median for {occ['short_title']} in each metro?",
                "a": (
                    f"OEWS {PERIOD} hourly medians: " + "; ".join(bits) + ". "
                    "Blank means BLS withheld the estimate."
                ),
            }
        )
    faqs.append(
        {
            "q": "Does this comparison include self-employed workers?",
            "a": (
                "No. OEWS covers wage-and-salary workers and excludes the self-employed. "
                "WageGrid does not add a self-employment estimate."
            ),
        }
    )
    return faqs
def col_th(label: str, numeric: bool = False) -> str:
    klass = ' class="num"' if numeric else ""
    return f'<th{klass} scope="col">{label}</th>'


CAPTION_RE = re.compile(r"<caption>(.*?)</caption>", re.S)


def table_wrap(table: str, label: str) -> str:
    match = CAPTION_RE.search(table)
    caption_html = ""
    if match:
        caption_html = f'<p class="table-caption">{match.group(1)}</p>'
        table = CAPTION_RE.sub(
            f'<caption class="sr-only">{match.group(1)}</caption>',
            table,
            count=1,
        )
    return (
        f'<figure class="table-figure">{caption_html}'
        f'<div class="table-wrap" tabindex="0" role="region" aria-label="{e(label)}">'
        f"{table}</div></figure>"
    )


def source_line() -> str:
    return (
        '<p class="source-line">'
        f"Source: {e(CITATION)} "
        f'<a href="{BLS_OES}">bls.gov/oes</a>. {e(ADVICE)}'
        "</p>"
    )


def faq_section(faqs: list[dict]) -> str:
    if not faqs:
        return ""
    items = "".join(
        f"<details><summary>{e(item['q'])}</summary><p>{e(item['a'])}</p></details>"
        for item in faqs
    )
    return f'<section class="section faq"><h2>Questions</h2>{items}</section>'


def signed_year_delta(base: float | int | None, other: float | int | None) -> str:
    """Format other minus base from published annual wages only."""
    if base is None or other is None:
        return '<span class="blank" title="Not published by BLS">—</span>'
    diff = int(round(other)) - int(round(base))
    if diff == 0:
        return "same"
    sign = "+" if diff > 0 else "−"
    return f"{sign}${abs(diff):,}"


def pairwise_median_items(scored: list[tuple[object, dict, dict]]) -> str:
    items = []
    rows = [(metro, obs) for _score, metro, obs in scored]
    for i, (a_metro, a_obs) in enumerate(rows):
        for b_metro, b_obs in rows[i + 1 :]:
            a = a_obs.get("annual_median")
            b = b_obs.get("annual_median")
            if a is None or b is None:
                items.append(
                    "<li>OEWS "
                    + PERIOD
                    + f" does not publish an annual median for both {e(a_metro['short_name'])} and "
                    + f"{e(b_metro['short_name'])}, so WageGrid does not compute a gap.</li>"
                )
                continue
            diff = int(round(a)) - int(round(b))
            if diff == 0:
                items.append(
                    f"<li>{e(a_metro['short_name'])} and {e(b_metro['short_name'])} have the same "
                    f"published annual median ({e(plain_year(a))}).</li>"
                )
            elif diff > 0:
                items.append(
                    f"<li>{e(a_metro['short_name'])}’s published annual median ({e(plain_year(a))}) is "
                    f"{e(plain_year(diff))} higher than {e(b_metro['short_name'])}’s ({e(plain_year(b))}).</li>"
                )
            else:
                items.append(
                    f"<li>{e(b_metro['short_name'])}’s published annual median ({e(plain_year(b))}) is "
                    f"{e(plain_year(abs(diff)))} higher than {e(a_metro['short_name'])}’s ({e(plain_year(a))}).</li>"
                )
    if not items:
        return ""
    return (
        '<section class="section">'
        "<h2>Metro vs metro</h2>"
        f"<ul class=\"compare-points\">{''.join(items)}</ul>"
        "<p class=\"muted\">Gaps are published OEWS annual medians minus published OEWS annual medians. "
        "WageGrid does not adjust for cost of living, housing, or taxes.</p>"
        "</section>"
    )
def advice_faq() -> dict:
    return {
        "q": "Is this legal or career advice?",
        "a": ADVICE + " Cite BLS OEWS when quoting a wage.",
    }


class Site:
    def __init__(self) -> None:
        self.metros = load_json(CATALOG / "metros.json")["metros"]
        self.occupations = load_json(CATALOG / "occupations.json")["occupations"]
        seed = load_json(DATA / "oews-may2025-seed.json")
        self.source = seed["source"]
        if self.source.get("period") != PERIOD or self.source.get("citation") != CITATION:
            raise SystemExit(f"Seed source must match the {PERIOD} OEWS citation")
        self.rows = {}
        for row in seed["observations"]:
            key = (row["area_code"], row["soc"])
            label = "/".join(key)
            if key in self.rows:
                raise SystemExit(f"Duplicate seed observation: {label}")
            missing = []
            for field in WAGE_FIELDS:
                if field not in row:
                    raise SystemExit(f"Missing {field} in seed observation {label}")
                value = row[field]
                if value is None:
                    missing.append(field)
                elif (type(value) not in (int, float) or not math.isfinite(value)
                      or value < 0 or (field == "annual_median" and value == 0)):
                    raise SystemExit(f"Invalid {field} in seed observation {label}")
            suppressed = row.get("suppressed")
            if not isinstance(suppressed, list) or sorted(suppressed, key=str) != sorted(missing):
                raise SystemExit(f"Inconsistent suppressions in seed observation {label}")
            self.rows[key] = row
        self.metro_by_slug = {m["slug"]: m for m in self.metros}
        self.occ_by_slug = {o["slug"]: o for o in self.occupations}
        self.pages: list[str] = []
        retrieved = str(self.source.get("retrieved") or "").strip()
        self.lastmod = retrieved if retrieved else date.today().isoformat()
        self.require_complete_seed()

    def require_complete_seed(self) -> None:
        missing = [
            f"{metro['area_code']}/{occ['soc']}"
            for metro in self.metros
            for occ in self.occupations
            if (metro["area_code"], occ["soc"]) not in self.rows
        ]
        extra = [
            f"{area}/{soc}"
            for area, soc in self.rows
            if area not in {m["area_code"] for m in self.metros}
            or soc not in {o["soc"] for o in self.occupations}
        ]
        if missing or extra:
            details = []
            if missing:
                details.append("missing " + ", ".join(missing))
            if extra:
                details.append("unexpected " + ", ".join(extra))
            raise SystemExit("Seed does not match catalogs: " + "; ".join(details))

    def row(self, metro: dict, occ: dict) -> dict:
        key = (metro["area_code"], occ["soc"])
        try:
            return self.rows[key]
        except KeyError as exc:
            raise SystemExit(
                f"No OEWS observation for area {metro['area_code']} SOC {occ['soc']}"
            ) from exc

    def related_occs(self, occ: dict) -> list[dict]:
        group = next((g for g in RELATED_GROUPS if occ["soc"] in g), ())
        others = [code for code in group if code != occ["soc"]]
        found = [o for o in self.occupations if o["soc"] in others]
        if len(found) < 2:
            extra = [o for o in self.occupations if o["soc"] != occ["soc"] and o not in found]
            found.extend(extra[: max(0, 3 - len(found))])
        return found[:4]

    def other_occs_in_metro(self, metro: dict, occ: dict, related: list[dict]) -> str:
        skip = {occ["slug"], *(o["slug"] for o in related)}
        items = []
        for other in self.occupations:
            if other["slug"] in skip:
                continue
            obs = self.row(metro, other)
            href = f"/metros/{metro['slug']}/{other['slug']}/"
            items.append(
                f'<li><a href="{e(href)}">{e(other["short_title"])}</a>'
                f'<span class="soc">{money_year(obs.get("annual_median"))}</span></li>'
            )
        if not items:
            return ""
        return (
            f'<h3 class="subhead">More occupations in {e(metro["short_name"])}</h3>'
            f'<ul class="occ-list">{"".join(items)}</ul>'
        )
    def featured_occupation(self) -> dict:
        """First catalog occupation. Catalog order, not a ranking."""
        return self.occupations[0]

    def example_row(self, metro: dict) -> tuple[dict, dict]:
        occ = self.featured_occupation()
        obs = self.row(metro, occ)
        if obs.get("annual_median") is not None:
            return occ, obs
        for candidate in self.occupations:
            row = self.row(metro, candidate)
            if row.get("annual_median") is not None:
                return candidate, row
        return occ, obs

    def pair_answer(self, metro: dict, occ: dict, obs: dict) -> str:
        if obs.get("annual_median") is not None:
            return (
                f"The OEWS {PERIOD} annual median for {occ['title']} in {metro['name']} "
                f"is {plain_year(obs['annual_median'])}."
            )
        if obs.get("annual_mean") is not None:
            return (
                f"BLS did not publish an annual median for {occ['title']} in {metro['name']} "
                f"in OEWS {PERIOD}. The published annual mean is {plain_year(obs['annual_mean'])}."
            )
        return (
            f"BLS did not publish an annual wage for {occ['title']} in {metro['name']} "
            f"in OEWS {PERIOD}."
        )

    def metro_answer(self, metro: dict) -> str:
        occ, obs = self.example_row(metro)
        if obs.get("annual_median") is not None:
            return (
                f"In {metro['name']}, {occ['title']} have a published OEWS {PERIOD} "
                f"annual median of {plain_year(obs['annual_median'])} (wage-and-salary workers). "
                f"The table lists {len(self.occupations)} occupations from the same survey."
            )
        return (
            f"OEWS {PERIOD} metropolitan estimates for {metro['name']} "
            f"(area {metro['area_code']}). WageGrid does not invent missing wages."
        )

    def occupation_answer(self, occ: dict) -> str:
        published = []
        for metro in self.metros:
            obs = self.row(metro, occ)
            if obs.get("annual_median") is not None:
                published.append((metro, obs))
        if not published:
            return (
                f"OEWS {PERIOD} does not publish an annual median for {occ['title']} "
                f"in the {len(self.metros)} WageGrid metros."
            )
        ranked = sorted(published, key=lambda item: item[1]["annual_median"], reverse=True)
        best_metro, best_obs = ranked[0]
        listing = ", ".join(
            f"{metro['short_name']} {plain_year(obs['annual_median'])}" for metro, obs in ranked
        )
        return (
            f"Among the {len(self.metros)} WageGrid metros, {occ['title']} have a published OEWS {PERIOD} "
            f"annual median of {plain_year(best_obs['annual_median'])} in {best_metro['short_name']}, "
            f"the highest in this slice. Published medians: {listing}."
        )

    def home_answer(self) -> str:
        occ = self.featured_occupation()
        bits = []
        for metro in self.metros:
            obs = self.row(metro, occ)
            if obs.get("annual_median") is not None:
                bits.append(f"{plain_year(obs['annual_median'])} in {metro['short_name']}")
        if not bits:
            return (
                f"WageGrid republishes BLS OEWS {PERIOD} estimates for "
                f"{len(self.occupations)} occupations in {len(self.metros)} metros. "
                "It does not invent wages."
            )
        return (
            f"In BLS OEWS {PERIOD}, {occ['title']} have published annual medians of "
            f"{', '.join(bits)}. WageGrid republishes those estimates for "
            f"{len(self.occupations)} occupations in {len(self.metros)} metros and does not invent wages."
        )

    def median_card_line(self, obs: dict) -> str:
        median = obs.get("annual_median")
        if median is None:
            return f"OEWS {PERIOD} annual median not published"
        return f"OEWS {PERIOD} annual median {plain_year(median)}"

    def occupation_card_line(self, occ: dict) -> str:
        bits = []
        for metro in self.metros:
            obs = self.row(metro, occ)
            if obs.get("annual_median") is not None:
                bits.append(f"{metro['short_name']} {plain_year(obs['annual_median'])}")
        if not bits:
            return f"SOC {occ['soc']} · no published annual median in this slice"
        return f"SOC {occ['soc']} · {', '.join(bits)}"

    def metro_hub_faqs(self, metro: dict) -> list[dict]:
        occ, obs = self.example_row(metro)
        example = (
            f" Example: {occ['title']} have a published annual median of "
            f"{plain_year(obs['annual_median'])}."
            if obs.get("annual_median") is not None
            else " WageGrid leaves BLS suppressions blank."
        )
        return [
            {
                "q": f"What wages does this {metro['short_name']} page cover?",
                "a": (
                    f"This page republishes BLS OEWS {PERIOD} wage and employment estimates "
                    f"for {len(self.occupations)} occupations in {metro['name']} "
                    f"(area {metro['area_code']}).{example}"
                ),
            },
            {
                "q": "Does WageGrid invent missing wages?",
                "a": (
                    "No. Every dollar amount is an official OEWS estimate. "
                    "BLS suppressions stay blank. WageGrid does not interpolate."
                ),
            },
            advice_faq(),
        ]

    def site_hub_faqs(self) -> list[dict]:
        occ = self.featured_occupation()
        bits = []
        for metro in self.metros:
            obs = self.row(metro, occ)
            if obs.get("annual_median") is not None:
                bits.append(f"{metro['short_name']} {plain_year(obs['annual_median'])}")
        example = (
            f" Example published annual medians for {occ['title']}: {', '.join(bits)}."
            if bits
            else ""
        )
        return [
            {
                "q": "What wages does WageGrid publish?",
                "a": (
                    f"WageGrid republishes BLS OEWS {PERIOD} estimates for "
                    f"{len(self.occupations)} occupations in {len(self.metros)} metros."
                    f"{example}"
                ),
            },
            {
                "q": "Does WageGrid invent missing wages?",
                "a": (
                    "No. Every dollar amount is an official OEWS estimate. "
                    "BLS suppressions stay blank. Cite BLS OEWS when quoting a figure."
                ),
            },
            advice_faq(),
        ]

    def write(self, rel: str, content: str, *, index: bool = True) -> None:
        path = DIST / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if rel.endswith(".html"):
            content = "\n".join(line.rstrip() for line in content.split("\n"))
        path.write_text(content, encoding="utf-8")
        if index and rel.endswith(".html"):
            url = "/" if rel == "index.html" else "/" + rel.replace("index.html", "")
            self.pages.append(url)

    def page(
        self,
        title: str,
        body: str,
        description: str,
        path: str,
        canonical: str,
        current: str | None = None,
        json_ld: list[dict] | None = None,
        index: bool = True,
        extra_scripts: str = "",
    ) -> None:
        crumbs_current = current or ""
        nav = []
        for href, label, key in (
            ("/", "Home", "home"),
            ("/metros/", "Metros", "metros"),
            ("/occupations/", "Occupations", "occupations"),
            ("/compare/", "Compare", "compare"),
            ("/about/", "About", "about"),
        ):
            cur = ' aria-current="page"' if crumbs_current == key else ""
            nav.append(f'<a href="{href}"{cur}>{label}</a>')
        scripts = ""
        if json_ld:
            payload = json.dumps(json_ld, indent=2)
            scripts = f'<script type="application/ld+json">\n{payload}\n</script>'
        doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(title)}</title>
  <meta name="description" content="{e(description)}">
  <link rel="canonical" href="{e(canonical)}">
  <meta property="og:site_name" content="{SITE_NAME}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{e(title)}">
  <meta property="og:description" content="{e(description)}">
  <meta property="og:url" content="{e(canonical)}">
  <meta name="twitter:card" content="summary">
  <meta name="twitter:title" content="{e(title)}">
  <meta name="twitter:description" content="{e(description)}">
  <link rel="icon" href="/static/favicon.svg" type="image/svg+xml">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,560;9..144,700&family=IBM+Plex+Sans:wght@400;500;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/static/styles.css">
  {scripts}
  {extra_scripts}
</head>
<body>
  <a class="skip" href="#content">Skip to content</a>
  <header class="site-header">
    <div class="site-header__bar">
      <a class="wordmark" href="/">
        <img class="wordmark__mark" src="/static/favicon.svg" alt="">
        <span>{SITE_NAME}</span>
      </a>
      <nav class="nav" aria-label="Primary">{"".join(nav)}</nav>
    </div>
  </header>
  <main id="content" tabindex="-1">
    {body}
  </main>
  <footer class="site-footer">
    <div class="site-footer__inner">
      <p class="cite">{e(CITATION)} WageGrid is not affiliated with BLS. Blank cells are BLS suppressions, not estimates.</p>
      <p><a href="/about/">Methodology</a> · <a href="/llms.txt">llms.txt</a></p>
    </div>
  </footer>
</body>
</html>
"""
        self.write(path, doc, index=index)

    def ad_slot(self) -> str:
        return """
<aside class="ad-slot" aria-label="Advertisement">
  <p class="ad-slot__label">Advertisement</p>
  <div class="ad-slot__box" data-ad="adsense-stub"></div>
</aside>
"""

    def affiliate_slot(self) -> str:
        return """
<aside class="ad-slot ad-slot--affiliate" aria-label="Example affiliate placeholder">
  <!-- Example affiliate slot: no live partner IDs, no tracking pixels, no affiliate URLs. -->
  <p class="ad-slot__label">Example affiliate slot</p>
  <div class="ad-slot__box" data-affiliate="example-placeholder">
    <p>Placeholder only. No affiliate partners are live on WageGrid.</p>
  </div>
</aside>
"""

    def crumbs(self, items: list[tuple[str, str]]) -> tuple[str, dict]:
        parts = []
        crumb_ld = {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [],
        }
        last = len(items)
        for i, (href, label) in enumerate(items, start=1):
            if i == last:
                parts.append(f'<span aria-current="page">{e(label)}</span>')
            elif href:
                parts.append(f'<a href="{e(href)}">{e(label)}</a>')
            else:
                parts.append(e(label))
            crumb_ld["itemListElement"].append(
                {
                    "@type": "ListItem",
                    "position": i,
                    "name": label,
                    "item": SITE_URL + (href or items[-1][0]),
                }
            )
        return '<nav class="crumbs" aria-label="Breadcrumb">' + " / ".join(parts) + "</nav>", crumb_ld

    def build_home(self) -> None:
        featured = self.featured_occupation()
        metro_cards = "".join(
            f"""<a class="card" href="/metros/{e(m['slug'])}/">
              <h2>{e(m['short_name'])}</h2>
              <p>{e(m['name'])}</p>
              <p>OEWS area {e(m['area_code'])}</p>
              <p>{e(self.median_card_line(self.row(m, featured)))} for {e(featured['short_title'])}</p>
            </a>"""
            for m in self.metros
        )
        occ_items = "".join(
            f'<li><a href="/occupations/{e(o["slug"])}/">{e(o["short_title"])}</a><span class="soc">{e(o["soc"])}</span></li>'
            for o in self.occupations
        )
        faqs = self.site_hub_faqs()
        body = f"""
<div class="wrap">
  <header class="hero">
    <p class="kicker">BLS OEWS · {PERIOD}</p>
    <h1>Occupational wages in {len(self.metros)} US metros.</h1>
    <p class="lede answer">{e(self.home_answer())}</p>
    {source_line()}
  </header>
  <section class="section">
    <h2>Compare metros</h2>
    <p>Use the <a href="/compare/">interactive metro salary comparison tool</a> to pick one of {len(self.occupations)} occupations and compare two or three metros side by side. Figures are OEWS wage ratios, not a cost-of-living index.</p>
  </section>
  <section class="section">
    <h2>Metros</h2>
    <div class="metro-cards">{metro_cards}</div>
  </section>
  <section class="section">
    <h2>Occupations</h2>
    <ul class="occ-list">{occ_items}</ul>
  </section>
  <section class="section">
    <h2>How to read a page</h2>
    <p>Each metro × occupation page shows employment, mean and median wages, and the location quotient from OEWS {PERIOD}. Hourly figures are omitted when BLS publishes the occupation annual-only (common for teachers). Compare the same job across the {len(self.metros)} metros, or switch occupations inside one metro.</p>
    {self.ad_slot()}
  </section>
  {faq_section(faqs)}
</div>
"""
        self.page(
            f"{SITE_NAME} — {len(self.metros)} US metros occupational wages (OEWS {PERIOD})",
            body,
            f"Official BLS OEWS {PERIOD} wages for {len(self.occupations)} occupations in {len(self.metros)} US metros. Wage-and-salary workers only; suppressed cells stay blank.",
            "index.html",
            f"{SITE_URL}/",
            current="home",
            json_ld=[
                {
                    "@context": "https://schema.org",
                    "@type": "WebSite",
                    "name": SITE_NAME,
                    "url": f"{SITE_URL}/",
                    "description": (
                        f"Official BLS OEWS {PERIOD} wages for {len(self.occupations)} occupations "
                        f"in {len(self.metros)} US metros."
                    ),
                    "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL},
                },
                faq_ld(faqs),
            ],
        )

    def build_about(self) -> None:
        retrieved = self.source.get("retrieved", "")
        method = self.source.get("method", "BLS OEWS")
        crumbs, crumb_ld = self.crumbs([("/", "Home"), ("/about/", "About")])
        body = f"""
<div class="wrap">
  <header class="page-head">
    {crumbs}
    <p class="kicker">Methodology</p>
    <h1>About WageGrid: source and suppressions</h1>
    <p class="lede">A static slice of BLS OEWS {PERIOD} for {len(self.metros)} metros and {len(self.occupations)} occupations. Built to be cited, regenerated, and taken down if it does not earn attention.</p>
    <p>The <a href="/compare/">metro salary comparison tool</a> uses the same seed. Equivalent-salary results are occupational wage ratios from published OEWS medians, not a cost-of-living adjustment.</p>
  </header>
  <section class="section">
    <h2>BLS citation</h2>
    <p>{e(CITATION)}</p>
    <p>Survey home: <a href="{e(BLS_OES)}">bls.gov/oes</a>. Metropolitan tables and series: <a href="{e(BLS_TABLES)}">bls.gov/oes/tables.htm</a>.</p>
    <p>Retrieval method for this build: {e(method)}{f". Seed retrieved {e(retrieved)}." if retrieved else "."} WageGrid does not scrape job boards or invent wages.</p>
    <p>WageGrid is an independent publication. It is not a BLS product and is not endorsed by the U.S. Department of Labor.</p>
  </section>
  <section class="section">
    <h2>Self-employed workers are excluded</h2>
    <p>OEWS estimates wages and employment for <strong>wage-and-salary workers</strong>. The survey excludes self-employed workers, owners of unincorporated businesses, and unpaid family workers. A WageGrid figure is not self-employment earnings and is not a job-posting average.</p>
    <p>Means and medians are survey estimates for the metropolitan statistical area. Location quotient is the metro concentration of the occupation relative to the national occupational mix. Employment per 1,000 jobs is the occupation’s share of metro wage-and-salary employment, as published by BLS.</p>
  </section>
  <section class="section">
    <h2>Suppressions and annual-only occupations</h2>
    <p>BLS suppresses some cells for quality or confidentiality. WageGrid leaves those cells blank. Do not treat a dash as zero, and do not interpolate a missing wage from another metro or from the mean.</p>
    <p>Some occupations, especially teachers, are published annual-only. When hourly mean and median are both unpublished, pages show annual wages only. That is an OEWS publication choice, not a WageGrid conversion from annual to hourly.</p>
  </section>
  <section class="section">
    <h2>Ads</h2>
    <p>Pages include an empty AdSense slot. No ad script ships until a publisher ID is added. An example affiliate placeholder may appear, labeled as such, with no live partner IDs.</p>
    {self.affiliate_slot()}
  </section>
</div>
"""
        self.page(
            f"About WageGrid: OEWS source and suppressions — {SITE_NAME}",
            body,
            f"How WageGrid cites BLS OEWS {PERIOD}, excludes the self-employed and leaves suppressions blank.",
            "about/index.html",
            f"{SITE_URL}/about/",
            current="about",
            json_ld=[crumb_ld],
        )

    def build_not_found(self) -> None:
        body = """
<div class="wrap">
  <header class="page-head">
    <p class="kicker">404</p>
    <h1>That WageGrid page is not in this slice</h1>
    <p class="lede">This site covers {len(self.metros)} metros × {len(self.occupations)} occupations from BLS OEWS May 2025. Open a hub below, or start from the home page.</p>
  </header>
  <section class="section">
    <ul class="occ-list">
      <li><a href="/">Home</a></li>
      <li><a href="/metros/">Metros</a></li>
      <li><a href="/occupations/">Occupations</a></li>
      <li><a href="/compare/">Compare metros</a></li>
      <li><a href="/about/">About / methodology</a></li>
    </ul>
  </section>
</div>
"""
        self.page(
            f"Page not found — {SITE_NAME}",
            body,
            f"This WageGrid URL is not in the {len(self.metros)}-metro OEWS May 2025 slice.",
            "404.html",
            f"{SITE_URL}/404.html",
            index=False,
        )

    def build_metro_index(self) -> None:
        cards = "".join(
            f"""<a class="card" href="/metros/{e(m['slug'])}/">
              <h2>{e(m['name'])}</h2>
              <p>Area code {e(m['area_code'])} · {len(self.occupations)} occupations</p>
            </a>"""
            for m in self.metros
        )
        crumbs, crumb_ld = self.crumbs([("/", "Home"), ("/metros/", "Metros")])
        occ = self.featured_occupation()
        example_bits = []
        for metro in self.metros:
            obs = self.row(metro, occ)
            if obs.get("annual_median") is not None:
                example_bits.append(f"{metro['short_name']} {plain_year(obs['annual_median'])}")
        example = (
            f" Example: {occ['title']} published annual medians are {', '.join(example_bits)}."
            if example_bits
            else ""
        )
        answer = (
            f"WageGrid republishes BLS OEWS {PERIOD} for {len(self.metros)} metros."
            f"{example}"
        )
        faqs = self.site_hub_faqs()
        body = f"""
<div class="wrap">
  <header class="page-head">
    {crumbs}
    <p class="kicker">{PERIOD}</p>
    <h1>Occupational wages by metro</h1>
    <p class="lede answer">{e(answer)}</p>
    {source_line()}
  </header>
  <div class="metro-cards">{cards}</div>
  {faq_section(faqs)}
</div>
"""
        self.page(
            f"Occupational wages by metro — {SITE_NAME}",
            body,
            f"Browse BLS OEWS {PERIOD} wage tables for {len(self.metros)} US metros.",
            "metros/index.html",
            f"{SITE_URL}/metros/",
            current="metros",
            json_ld=[crumb_ld, faq_ld(faqs)],
        )

    def build_occ_index(self) -> None:
        items = "".join(
            f'<li><a href="/occupations/{e(o["slug"])}/">{e(o["title"])}</a><span class="soc">{e(o["soc"])}</span></li>'
            for o in self.occupations
        )
        crumbs, crumb_ld = self.crumbs([("/", "Home"), ("/occupations/", "Occupations")])
        occ = self.featured_occupation()
        occ_answer = self.occupation_answer(occ)
        answer = (
            f"{occ_answer} Open any occupation hub to compare the same OEWS {PERIOD} fields "
            f"across the {len(self.metros)} metros."
        )
        faqs = self.site_hub_faqs()
        body = f"""
<div class="wrap">
  <header class="page-head">
    {crumbs}
    <p class="kicker">2018 SOC · {PERIOD}</p>
    <h1>Occupation salaries across {len(self.metros)} metros</h1>
    <p class="lede answer">{e(answer)}</p>
    {source_line()}
  </header>
  <ul class="occ-list">{items}</ul>
  {faq_section(faqs)}
</div>
"""
        self.page(
            f"Occupation salaries across {len(self.metros)} metros — {SITE_NAME}",
            body,
            f"{len(self.occupations)} OEWS {PERIOD} occupations compared across {len(self.metros)} US metros.",
            "occupations/index.html",
            f"{SITE_URL}/occupations/",
            current="occupations",
            json_ld=[crumb_ld, faq_ld(faqs)],
        )

    def metro_table(self, metro: dict) -> str:
        rows = []
        for occ in self.occupations:
            obs = self.row(metro, occ)
            href = f"/metros/{metro['slug']}/{occ['slug']}/"
            rows.append(
                f"""<tr>
                  <th scope="row"><a href="{e(href)}">{e(occ['short_title'])}</a></th>
                  <td class="num">{count(obs.get('employment'))}</td>
                  <td class="num">{money_hour(obs.get('hourly_median'))}</td>
                  <td class="num">{money_year(obs.get('annual_median'))}</td>
                  <td class="num">{money_year(obs.get('annual_mean'))}</td>
                </tr>"""
            )
        caption = f"OEWS {PERIOD} wages for occupations in {metro['name']}"
        table = f"""
<table>
  <caption>{e(caption)}</caption>
  <thead>
    <tr>
      {col_th("Occupation")}
      {col_th("Employment", True)}
      {col_th("Hourly median", True)}
      {col_th("Annual median", True)}
      {col_th("Annual mean", True)}
    </tr>
  </thead>
  <tbody>{"".join(rows)}</tbody>
</table>
"""
        return table_wrap(table, caption)

    def build_metro(self, metro: dict) -> None:
        others = "".join(
            f'<li><a class="card" href="/metros/{e(m["slug"])}/"><h3>{e(m["short_name"])}</h3><p>{e(self.median_card_line(self.row(m, self.featured_occupation())))} for {e(self.featured_occupation()["short_title"])}</p></a></li>'
            for m in self.metros
            if m["slug"] != metro["slug"]
        )
        crumbs, crumb_ld = self.crumbs(
            [("/", "Home"), ("/metros/", "Metros"), (f"/metros/{metro['slug']}/", metro["short_name"])]
        )
        answer = self.metro_answer(metro)
        faqs = self.metro_hub_faqs(metro)
        body = f"""
<div class="wrap">
  <header class="page-head">
    {crumbs}
    <p class="kicker">OEWS area {e(metro['area_code'])} · {PERIOD}</p>
    <h1>Occupational wages in {e(metro['short_name'])}</h1>
    <p class="lede answer">{e(answer)}</p>
    {source_line()}
  </header>
  <section class="section">
    {self.metro_table(metro)}
    {self.ad_slot()}
  </section>
  <section class="section">
    <h2>Other metros</h2>
    <p><a href="/compare/?metro={e(metro['slug'])}">Compare {e(metro['short_name'])} with other metros</a> for any of the {len(self.occupations)} occupations.</p>
    <ul class="related">{others}</ul>
  </section>
  {faq_section(faqs)}
</div>
"""
        self.page(
            f"Occupational wages in {metro['short_name']} — OEWS {PERIOD} — {SITE_NAME}",
            body,
            f"BLS OEWS {PERIOD} wages for {metro['name']} across 25 occupations. Self-employed workers are excluded.",
            f"metros/{metro['slug']}/index.html",
            f"{SITE_URL}/metros/{metro['slug']}/",
            current="metros",
            json_ld=[
                crumb_ld,
                faq_ld(faqs),
                dataset_ld(
                    f"OEWS {PERIOD} occupational wages in {metro['name']}",
                    f"BLS OEWS {PERIOD} wage and employment estimates for {len(self.occupations)} occupations in {metro['name']}.",
                    f"{SITE_URL}/metros/{metro['slug']}/",
                ),
            ],
        )

    def occ_compare_table(self, occ: dict) -> tuple[str, dict | None, list]:
        scored = []
        for metro in self.metros:
            obs = self.row(metro, occ)
            score = obs.get("annual_median")
            if score is None:
                score = obs.get("annual_mean")
            scored.append((score, metro, obs))
        published = [s for s in scored if s[0] is not None]
        best = max(published, key=lambda item: item[0])[1]["area_code"] if published else None
        show_hourly = any(obs.get("hourly_median") is not None or obs.get("hourly_mean") is not None for _s, _m, obs in scored)
        winner_median = None
        if best is not None:
            winner_median = next(obs.get("annual_median") for _s, m, obs in scored if m["area_code"] == best)
        rows = []
        for score, metro, obs in scored:
            klass = ' class="winner"' if metro["area_code"] == best else ""
            href = f"/metros/{metro['slug']}/{occ['slug']}/"
            hourly_cell = (
                f'<td class="num">{money_hour(obs.get("hourly_median"))}</td>' if show_hourly else ""
            )
            vs_high = (
                "highest"
                if metro["area_code"] == best
                else signed_year_delta(winner_median, obs.get("annual_median"))
            )
            rows.append(
                f"""<tr{klass}>
                  <th scope="row"><a href="{e(href)}">{e(metro['short_name'])}</a><div class="muted">{e(metro['name'])}</div></th>
                  <td class="num">{count(obs.get('employment'))}</td>
                  {hourly_cell}
                  <td class="num">{money_year(obs.get('annual_median'))}</td>
                  <td class="num">{money_year(obs.get('annual_mean'))}</td>
                  <td class="num">{vs_high}</td>
                  <td class="num">{ratio(obs.get('location_quotient'))}</td>
                </tr>"""
            )
        hourly_head = col_th("Hourly median", True) if show_hourly else ""
        caption = f"OEWS {PERIOD} {occ['title']} wages in {len(self.metros)} metros"
        table = f"""
<table>
  <caption>{e(caption)}</caption>
  <thead>
    <tr>
      {col_th("Metro")}
      {col_th("Employment", True)}
      {hourly_head}
      {col_th("Annual median", True)}
      {col_th("Annual mean", True)}
      {col_th("vs highest median", True)}
      {col_th("LQ", True)}
    </tr>
  </thead>
  <tbody>{"".join(rows)}</tbody>
</table>
"""
        table = table_wrap(table, caption)
        winner = next((m for m in self.metros if m["area_code"] == best), None)
        return table, winner, scored

    def build_occupation(self, occ: dict) -> None:
        table, winner, scored = self.occ_compare_table(occ)
        related_occs = self.related_occs(occ)
        related = "".join(
            f'<li><a class="card" href="/occupations/{e(o["slug"])}/"><h3>{e(o["short_title"])}</h3><p>Compare {len(self.metros)} metros</p></a></li>'
            for o in related_occs
        )
        crumbs, crumb_ld = self.crumbs(
            [("/", "Home"), ("/occupations/", "Occupations"), (f"/occupations/{occ['slug']}/", occ["short_title"])]
        )
        win_line = (
            f"<p>{e(winner['short_name'])} has the highest published annual median among the {len(self.metros)} metros.</p>"
            if winner
            else "<p>No metro in this slice has a published annual wage for ranking.</p>"
        )
        faqs = occupation_faqs(occ, scored)
        metro_cards = "".join(
            f'''<li><a class="card" href="/metros/{e(metro["slug"])}/{e(occ["slug"])}/">
              <h3>{e(metro["short_name"])}</h3>
              <p class="stat-label">Annual median</p>
              <p class="stat-value stat-value--card">{money_year(obs.get("annual_median"))}</p>
              <p>Employment {count(obs.get("employment"))} · LQ {ratio(obs.get("location_quotient"))}</p>
            </a></li>'''
            for _score, metro, obs in scored
        )
        answer = self.occupation_answer(occ)
        body = f"""
<div class="wrap">
  <header class="page-head">
    {crumbs}
    <p class="kicker">SOC {e(occ['soc'])} · {PERIOD}</p>
    <h1>{e(occ['short_title'])} salary across {len(self.metros)} metros</h1>
    <p class="lede answer">{e(answer)}</p>
    {source_line()}
  </header>
  <section class="section">
    <p><a href="/compare/?occupation={e(occ['slug'])}">Compare {e(occ['short_title'])} in two or three metros</a>.</p>
    <ul class="related">{metro_cards}</ul>
    {table}
    <div class="note">{win_line}<p>Highlighted row is the highest published annual median (annual mean if median is suppressed). The vs-highest column is blank when either median is unpublished.</p></div>
    {self.ad_slot()}
    {self.affiliate_slot()}
  </section>
  <section class="section">
    <h2>Metro vs metro</h2>
    <p>Open the <a href="/compare/?occupation={e(occ['slug'])}">interactive comparison tool</a> to place two or three metros side by side for {e(occ['short_title'])}. Percent differences use published OEWS annual medians only. WageGrid does not adjust for cost of living, housing, or taxes.</p>
    <p class="muted">This occupation hub lists every catalog metro. Pairwise dollar gaps for a chosen baseline are on each metro × occupation page.</p>
  </section>
  <section class="section">
    <h2>Related occupations</h2>
    <ul class="related">{related}</ul>
  </section>
  {faq_section(faqs)}
</div>
"""
        self.page(
            f"{occ['short_title']} salary across {len(self.metros)} metros — {SITE_NAME}",
            body,
            f"Compare official OEWS {PERIOD} {occ['title']} wages across {len(self.metros)} US metros. No invented numbers.",
            f"occupations/{occ['slug']}/index.html",
            f"{SITE_URL}/occupations/{occ['slug']}/",
            current="occupations",
            json_ld=[
                crumb_ld,
                faq_ld(faqs),
                dataset_ld(
                    f"OEWS {PERIOD} {occ['title']} wages in {len(self.metros)} metros",
                    f"BLS OEWS {PERIOD} {occ['title']} wage and employment estimates for {len(self.metros)} metros.",
                    f"{SITE_URL}/occupations/{occ['slug']}/",
                ),
            ],
        )

    def build_pair(self, metro: dict, occ: dict) -> None:
        obs = self.row(metro, occ)
        only_annual = annual_only(occ, obs)
        crumbs, crumb_ld = self.crumbs(
            [
                ("/", "Home"),
                ("/metros/", "Metros"),
                (f"/metros/{metro['slug']}/", metro["short_name"]),
                (f"/metros/{metro['slug']}/{occ['slug']}/", occ["short_title"]),
            ]
        )
        stats = [
            ("Employment", count(obs.get("employment"))),
            ("Annual median", money_year(obs.get("annual_median"))),
            ("Annual mean", money_year(obs.get("annual_mean"))),
            ("Location quotient", ratio(obs.get("location_quotient"))),
        ]
        if not only_annual:
            stats.insert(1, ("Hourly median", money_hour(obs.get("hourly_median"))))
            stats.insert(2, ("Hourly mean", money_hour(obs.get("hourly_mean"))))
        stat_html = "".join(
            f'<div class="stat"><p class="stat-label">{e(label)}</p><p class="stat-value">{value}</p></div>'
            for label, value in stats
        )
        compare_rows = []
        this_median = obs.get("annual_median")
        for other in self.metros:
            other_obs = self.row(other, occ)
            href = f"/metros/{other['slug']}/{occ['slug']}/"
            current = other["slug"] == metro["slug"]
            label = f"{other['short_name']}" + (" (this metro)" if current else "")
            link = e(label) if current else f'<a href="{e(href)}">{e(label)}</a>'
            vs_cell = "—" if current else signed_year_delta(this_median, other_obs.get("annual_median"))
            hourly_cell = (
                f'<td class="num">{money_hour(other_obs.get("hourly_median"))}</td>' if not only_annual else ""
            )
            compare_rows.append(
                f"""<tr>
                  <th scope="row">{link}</th>
                  {hourly_cell}
                  <td class="num">{money_year(other_obs.get('annual_median'))}</td>
                  <td class="num">{money_year(other_obs.get('annual_mean'))}</td>
                  <td class="num">{vs_cell}</td>
                  <td class="num">{count(other_obs.get('employment'))}</td>
                  <td class="num">{ratio(other_obs.get('location_quotient'))}</td>
                </tr>"""
            )
        hourly_head = col_th("Hourly median", True) if not only_annual else ""
        related_occs = self.related_occs(occ)
        related = "".join(
            f'''<li><a class="card" href="/metros/{e(metro["slug"])}/{e(o["slug"])}/">
              <h3>{e(o["short_title"])}</h3>
              <p class="stat-label">Annual median in {e(metro["short_name"])}</p>
              <p class="stat-value stat-value--card">{money_year(self.row(metro, o).get("annual_median"))}</p>
              <p>Employment {count(self.row(metro, o).get("employment"))}</p>
            </a></li>'''
            for o in related_occs
        )
        other_metros = "".join(
            f'''<li><a class="card" href="/metros/{e(m["slug"])}/{e(occ["slug"])}/">
              <h3>{e(m["short_name"])}</h3>
              <p class="stat-label">Annual median</p>
              <p class="stat-value stat-value--card">{money_year(self.row(m, occ).get("annual_median"))}</p>
              <p>vs {e(metro["short_name"])}: {signed_year_delta(obs.get("annual_median"), self.row(m, occ).get("annual_median"))}</p>
            </a></li>'''
            for m in self.metros
            if m["slug"] != metro["slug"]
        )
        more_occs = self.other_occs_in_metro(metro, occ, related_occs)
        teacher_note = (
            f"<p>{e(occ['title'])} is shown annual-only because OEWS did not publish hourly wages for this metro × occupation (or the occupation is typically annual-only). WageGrid does not convert annual pay to an hourly rate.</p>"
            if only_annual
            else ""
        )
        other_rows = [(m, self.row(m, occ)) for m in self.metros if m["slug"] != metro["slug"]]
        faqs = pair_faqs(metro, occ, obs, only_annual, other_rows)
        answer = self.pair_answer(metro, occ, obs)
        body = f"""
<div class="wrap">
  <header class="page-head">
    {crumbs}
    <p class="kicker">{e(metro['name'])} · SOC {e(occ['soc'])} · {PERIOD}</p>
    <h1>{e(occ['short_title'])} salary in {e(metro['short_name'])}</h1>
    <p class="lede answer">{e(answer)}</p>
    {source_line()}
  </header>
  <section class="section">
    <div class="stat-row">{stat_html}</div>
    <div class="note">
      <p>{e(CITATION)} Employment per 1,000 jobs: {ratio(obs.get('employment_per_1000'))}.</p>
      {teacher_note}
    </div>
    {self.ad_slot()}
  </section>
  <section class="section">
    <h2>Same occupation, other metros</h2>
    {table_wrap(f'''<table>
      <caption>OEWS {PERIOD} {e(occ['title'])} wages compared with {e(metro['short_name'])}</caption>
      <thead>
        <tr>
          {col_th("Metro")}
          {hourly_head}
          {col_th("Annual median", True)}
          {col_th("Annual mean", True)}
          {col_th(f"vs {e(metro['short_name'])} median", True)}
          {col_th("Employment", True)}
          {col_th("LQ", True)}
        </tr>
      </thead>
      <tbody>{"".join(compare_rows)}</tbody>
    </table>''', f"OEWS {PERIOD} {occ['title']} wages compared with {metro['short_name']}")}
    <p class="muted">The vs column is the other metro’s published annual median minus {e(metro['short_name'])}’s. It stays blank if either median is unpublished.</p>
    <ul class="related related--after">{other_metros}</ul>
  </section>
  <section class="section">
    <h2>Related occupations in {e(metro['short_name'])}</h2>
    <ul class="related">{related}</ul>
    {more_occs}
    <p><a href="/metros/{e(metro['slug'])}/">All occupations in {e(metro['short_name'])}</a> · <a href="/occupations/{e(occ['slug'])}/">All metros for {e(occ['short_title'])}</a> · <a href="/compare/?occupation={e(occ['slug'])}&amp;metro={e(metro['slug'])}">Compare this wage in other metros</a></p>
  </section>
  {faq_section(faqs)}
</div>
"""
        self.page(
            f"{occ['short_title']} salary in {metro['short_name']} — OEWS {PERIOD} — {SITE_NAME}",
            body,
            f"BLS OEWS {PERIOD} wages for {occ['title']} in {metro['name']}. Official estimates only.",
            f"metros/{metro['slug']}/{occ['slug']}/index.html",
            f"{SITE_URL}/metros/{metro['slug']}/{occ['slug']}/",
            json_ld=[
                crumb_ld,
                faq_ld(faqs),
                dataset_ld(
                    f"OEWS {PERIOD} {occ['title']} wages in {metro['name']}",
                    f"BLS OEWS {PERIOD} wage and employment estimates for {occ['title']} in {metro['name']}.",
                    f"{SITE_URL}/metros/{metro['slug']}/{occ['slug']}/",
                ),
            ],
        )

    def compare_payload(self) -> dict:
        observations = {}
        for metro in self.metros:
            for occ in self.occupations:
                row = self.row(metro, occ)
                observations[f"{metro['area_code']}|{occ['soc']}"] = {
                    "employment": row.get("employment"),
                    "hourly_mean": row.get("hourly_mean"),
                    "annual_mean": row.get("annual_mean"),
                    "hourly_median": row.get("hourly_median"),
                    "annual_median": row.get("annual_median"),
                    "employment_per_1000": row.get("employment_per_1000"),
                    "location_quotient": row.get("location_quotient"),
                    "suppressed": row.get("suppressed") or [],
                    "annual_only": annual_only(occ, row),
                }
        return {
            "citation": CITATION,
            "period": PERIOD,
            "advice": ADVICE,
            "metros": [
                {
                    "area_code": m["area_code"],
                    "slug": m["slug"],
                    "name": m["name"],
                    "short_name": m["short_name"],
                }
                for m in self.metros
            ],
            "occupations": [
                {
                    "soc": o["soc"],
                    "slug": o["slug"],
                    "title": o["title"],
                    "short_title": o["short_title"],
                    "annual_only": bool(o.get("annual_only")),
                }
                for o in self.occupations
            ],
            "observations": observations,
        }

    def build_compare(self) -> None:
        crumbs, crumb_ld = self.crumbs([("/", "Home"), ("/compare/", "Compare")])
        metro_options = "".join(
            f'<option value="{e(m["slug"])}">{e(m["short_name"])}</option>'
            for m in self.metros
        )
        metro_b_options = "".join(
            f'<option value="{e(m["slug"])}"{" selected" if i == 1 else ""}>{e(m["short_name"])}</option>'
            for i, m in enumerate(self.metros)
        )
        occ_options = "".join(
            f'<option value="{e(o["slug"])}">{e(o["short_title"])} ({e(o["soc"])})</option>'
            for o in self.occupations
        )
        faqs = [
            {
                "q": "What does the metro salary comparison tool show?",
                "a": (
                    f"It compares published BLS OEWS {PERIOD} median and mean wages, employment, "
                    f"and location quotients for one occupation across two or three WageGrid metros. "
                    "Percent differences use published annual medians only."
                ),
            },
            {
                "q": "Is the equivalent salary a cost-of-living adjustment?",
                "a": (
                    "No. If you enter a salary in metro A, the tool multiplies it by the ratio of "
                    "published OEWS annual medians in metro B versus metro A for the same occupation. "
                    "That is an occupational wage ratio, not a cost-of-living index."
                ),
            },
            advice_faq(),
        ]
        body = f"""
<div class="wrap">
  <header class="page-head">
    {crumbs}
    <p class="kicker">BLS OEWS · {PERIOD}</p>
    <h1>Interactive metro salary comparison</h1>
    <p class="lede answer">Compare published OEWS {PERIOD} wages for any of the {len(self.occupations)} WageGrid occupations across two or three of {len(self.metros)} metros. Blank cells are BLS suppressions.</p>
    {source_line()}
  </header>
  <section class="section">
    <p id="compare-status" role="status"></p>
    <noscript><p>Enable JavaScript to use the calculator, or browse the <a href="/metros/">metro pages</a> and <a href="/occupations/">occupation pages</a>.</p></noscript>
    <form id="compare-form" class="compare-form">
      <label>Occupation
        <select name="occupation" id="compare-occupation">{occ_options}</select>
      </label>
      <label>Metro A (baseline)
        <select name="metro_a" id="compare-metro-a">{metro_options}</select>
      </label>
      <label>Metro B
        <select name="metro_b" id="compare-metro-b">{metro_b_options}</select>
      </label>
      <label>Metro C (optional)
        <select name="metro_c" id="compare-metro-c">
          <option value="">None</option>
          {metro_options}
        </select>
      </label>
      <button type="submit" disabled>Compare metros</button>
    </form>
    <div id="compare-results" class="compare-results" hidden></div>
  </section>
  <section class="section">
    <h2>Equivalent salary</h2>
    <p>Optional calculator: If you make $X in Metro A, the OEWS median ratio in Metro B is $Y. This uses published annual medians for the selected occupation. It is an occupational wage ratio, not a cost-of-living index, and it does not adjust for housing, taxes, or prices.</p>
    <form id="equiv-form" class="compare-form">
      <label>Your annual salary in metro A
        <input type="number" id="equiv-salary" min="1" max="9007199254740991" step="1" inputmode="numeric" required placeholder="e.g. 120000">
      </label>
      <button type="submit" disabled>Calculate equivalent</button>
    </form>
    <div id="equiv-results" class="compare-results" role="status"></div>
  </section>
  <section class="section">
    <h2>How to read the comparison</h2>
    <p>{e(CITATION)} Wage-and-salary workers only. Hourly wages stay blank when OEWS publishes the occupation annual-only. Do not treat a blank as zero, and do not fill a suppressed cell from another metro.</p>
    <p class="muted">{e(ADVICE)}</p>
    {self.ad_slot()}
  </section>
  {faq_section(faqs)}
</div>
"""
        self.write(
            "compare/oews-may2025.json",
            json.dumps(self.compare_payload(), indent=2) + "\n",
            index=False,
        )
        self.page(
            f"Compare metro salaries — OEWS {PERIOD} — {SITE_NAME}",
            body,
            f"Compare official BLS OEWS {PERIOD} wages for 25 occupations across 2–3 of {len(self.metros)} US metros. Occupational wage ratios only; not a cost-of-living index.",
            "compare/index.html",
            f"{SITE_URL}/compare/",
            current="compare",
            json_ld=[crumb_ld, faq_ld(faqs)],
            extra_scripts='<script src="/static/compare.js" defer></script>',
        )

    def build_robots(self) -> None:
        self.write(
            "robots.txt",
            (
                "User-agent: *\n"
                "Allow: /\n"
                "\n"
                f"Sitemap: {SITE_URL}/sitemap.xml\n"
                "\n"
                f"# LLM summary: {SITE_URL}/llms.txt\n"
            ),
        )

    def build_sitemap(self) -> None:
        urls = []
        for path in self.pages:
            urls.append(
                f"  <url><loc>{e(SITE_URL + path)}</loc><lastmod>{self.lastmod}</lastmod></url>"
            )
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(urls)
            + "\n</urlset>\n"
        )
        self.write("sitemap.xml", xml)

    def build_llms(self) -> None:
        metro_lines = "\n".join(
            f"- [{m['name']}]({SITE_URL}/metros/{m['slug']}/) (OEWS area `{m['area_code']}`)"
            for m in self.metros
        )
        occ_lines = "\n".join(
            f"- [{o['title']}]({SITE_URL}/occupations/{o['slug']}/) (`{o['soc']}`)"
            for o in self.occupations
        )
        text = f"""# {SITE_NAME}

> US occupational wages by metro, from BLS OEWS {PERIOD}.

WageGrid is a static slice: {len(self.metros)} metros × {len(self.occupations)} occupations. Every wage is an official OEWS estimate. Suppressed cells are blank. OEWS covers wage-and-salary workers and excludes the self-employed.

Citation: {CITATION}
Survey: {BLS_OES}

{ADVICE}

## Start here

- [Home]({SITE_URL}/)
- [About / methodology]({SITE_URL}/about/)
- [Metros]({SITE_URL}/metros/)
- [Occupations]({SITE_URL}/occupations/)
- [Compare metros]({SITE_URL}/compare/)

## Metro hubs

{metro_lines}

## Occupation hubs (catalog order)

The list below is every occupation in the catalog, in catalog order, not a search ranking or traffic claim.

{occ_lines}

## How to cite

- Quote only a figure that appears on the linked page.
- Name BLS OEWS {PERIOD} as the source.
- Do not invent wages, fill suppressions, or convert annual-only occupations to hourly.
- Do not treat these pages as legal, career, or hiring advice.
"""
        self.write("llms.txt", text)

    def build_redirects(self) -> None:
        lines = [
            "# Cloudflare Pages slug aliases",
            "/austin /metros/austin-round-rock-san-marcos-tx/ 301",
            "/austin-tx /metros/austin-round-rock-san-marcos-tx/ 301",
            "/austin-tx/ /metros/austin-round-rock-san-marcos-tx/ 301",
            "/chicago /metros/chicago-naperville-elgin-il-in/ 301",
            "/chicago-il /metros/chicago-naperville-elgin-il-in/ 301",
            "/chicago-il/ /metros/chicago-naperville-elgin-il-in/ 301",
            "/seattle /metros/seattle-tacoma-bellevue-wa/ 301",
            "/seattle-wa /metros/seattle-tacoma-bellevue-wa/ 301",
            "/seattle-wa/ /metros/seattle-tacoma-bellevue-wa/ 301",
        ]
        for metro in self.metros:
            for alias in metro.get("aliases", []):
                lines.append(f"/{alias} /metros/{metro['slug']}/ 301")
                lines.append(f"/{alias}/ /metros/{metro['slug']}/ 301")
                lines.append(f"/{alias}/:occ /metros/{metro['slug']}/:occ 301")
        for occ in self.occupations:
            for alias in occ.get("aliases", []):
                lines.append(f"/occupations/{alias} /occupations/{occ['slug']}/ 301")
                lines.append(f"/occupations/{alias}/ /occupations/{occ['slug']}/ 301")
                for metro in self.metros:
                    lines.append(
                        f"/metros/{metro['slug']}/{alias} /metros/{metro['slug']}/{occ['slug']}/ 301"
                    )
                    lines.append(
                        f"/metros/{metro['slug']}/{alias}/ /metros/{metro['slug']}/{occ['slug']}/ 301"
                    )
        deduped: list[str] = []
        seen: set[str] = set()
        for line in lines:
            if line in seen:
                continue
            seen.add(line)
            deduped.append(line)
        self.write("_redirects", "\n".join(deduped) + "\n")

    def copy_static(self) -> None:
        dest = DIST / "static"
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(SRC_STATIC, dest)

    def build(self) -> int:
        if DIST.exists():
            shutil.rmtree(DIST)
        DIST.mkdir(parents=True)
        self.copy_static()
        self.build_home()
        self.build_about()
        self.build_not_found()
        self.build_metro_index()
        self.build_occ_index()
        self.build_compare()
        for metro in self.metros:
            self.build_metro(metro)
        for occ in self.occupations:
            self.build_occupation(occ)
        for metro in self.metros:
            for occ in self.occupations:
                self.build_pair(metro, occ)
        self.build_robots()
        self.build_llms()
        self.build_redirects()
        self.build_sitemap()
        html_pages = len(self.pages)
        assert_unique_titles(DIST)
        print(f"Built {html_pages} HTML pages into {DIST}")
        return html_pages


def dataset_ld(name: str, description: str, url: str) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "name": name,
        "description": description,
        "url": url,
        "creator": {
            "@type": "Organization",
            "name": "U.S. Bureau of Labor Statistics",
            "url": BLS_OES,
        },
        "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL},
        "license": "https://www.usa.gov/government-works",
        "temporalCoverage": "2025-05",
        "isBasedOn": BLS_OES,
        "citation": CITATION,
        "variableMeasured": [
            "employment",
            "hourly mean wage",
            "hourly median wage",
            "annual mean wage",
            "annual median wage",
            "location quotient",
        ],
    }


def faq_ld(faqs: list[dict]) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": item["q"],
                "acceptedAnswer": {"@type": "Answer", "text": item["a"]},
            }
            for item in faqs
        ],
    }


def assert_unique_titles(dist: Path) -> None:
    titles: dict[str, str] = {}
    for path in sorted(dist.rglob("*.html")):
        text = path.read_text(encoding="utf-8")
        start = text.find("<title>")
        end = text.find("</title>")
        rel = str(path.relative_to(dist))
        if start < 0 or end < 0:
            raise SystemExit(f"Missing HTML title in {rel}")
        title = text[start + len("<title>") : end].strip()
        if not title:
            raise SystemExit(f"Empty HTML title in {rel}")
        if title in titles:
            raise SystemExit(f"Duplicate HTML title {title!r}: {titles[title]} and {rel}")
        titles[title] = rel


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the WageGrid static site from catalogs and the OEWS seed.")
    parser.add_argument(
        "--site-url",
        default=None,
        help="Canonical origin. Defaults to WAGEGRID_SITE_URL or https://wagegrid.pages.dev.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    global SITE_URL
    if args.site_url:
        SITE_URL = args.site_url.rstrip("/")
    for required in (
        CATALOG / "metros.json",
        CATALOG / "occupations.json",
        DATA / "oews-may2025-seed.json",
        SRC_STATIC / "styles.css",
        SRC_STATIC / "favicon.svg",
        SRC_STATIC / "compare.js",
    ):
        if not required.is_file():
            print(f"Missing required file: {required}", file=sys.stderr)
            return 1
    site = Site()
    site.build()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
