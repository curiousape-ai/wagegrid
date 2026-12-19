"""Shared loaders for WageGrid tests. Values come from committed catalogs and the OEWS seed."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
TESTS = Path(__file__).resolve().parent
CATALOG = ROOT / "catalog"
DATA = ROOT / "data"
DIST = ROOT / "dist"
SEED_PATH = DATA / "oews-may2025-seed.json"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_metros() -> list[dict]:
    return load_json(CATALOG / "metros.json")["metros"]


def load_occupations() -> list[dict]:
    return load_json(CATALOG / "occupations.json")["occupations"]


def load_seed() -> dict:
    return load_json(SEED_PATH)


def seed_rows() -> dict[tuple[str, str], dict]:
    return {(row["area_code"], row["soc"]): row for row in load_seed()["observations"]}
