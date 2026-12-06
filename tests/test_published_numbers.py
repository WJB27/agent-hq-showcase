"""The public case study uses the model's figures, not invented ones."""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "fitboard.html").read_text(encoding="utf-8")
SCENARIOS = ROOT / "site" / "data" / "scenarios.csv"
UNITS = ROOT / "site" / "data" / "unit-economics.csv"


def money(value: str) -> str:
    number = float(value)
    sign = "−" if number < 0 else ""
    return sign + f"${abs(number):,.2f}"


def test_base_year_three_matches_the_csv():
    rows = list(csv.DictReader(SCENARIOS.open(encoding="utf-8")))
    base = next(row for row in rows if row["scenario"] == "base" and row["year"] == "3")
    assert money(base["total_revenue"]) in PAGE
    assert money(base["total_cost"]) in PAGE
    assert money(base["contribution_margin"]) in PAGE
    assert money(base["affiliate_revenue"]) in PAGE
    assert "151,121" in PAGE
    assert "243,077" in PAGE or "243,076.98" in PAGE


def test_unit_headline_is_12_17():
    units = {row["input"]: row["value"] for row in csv.DictReader(UNITS.open(encoding="utf-8")) }
    assert units["affiliate_revenue_per_1000_visitors"] == "12.17"
    assert units["orders_per_1000_visitors"].startswith("1.7")
    assert units["net_effective_commission"].startswith("0.023859")
    assert "$12.17" in PAGE
    assert "710,876" in PAGE or "710876" in PAGE
    assert "15,238,546" in PAGE or "15238546" in PAGE


def test_formula_reproduces_the_published_commission():
    orders = 1000 * 0.10 * 0.017
    per_thousand = orders * 300 * 0.023859
    assert round(per_thousand + 1e-9, 2) == 12.17
    assert round(300 * 0.023859 + 1e-9, 2) == 7.16
    year3 = 720000 * 0.10 * 0.017 * 300 * 0.023859
    assert round(year3 + 1e-9, 2) == 8761.02
