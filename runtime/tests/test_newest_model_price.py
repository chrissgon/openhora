"""The newest model of the family a person can add has a price in the product's own table (REAL-REVIEW-2). Offline: no model, no container.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_newest_model_price.py
"""
from __future__ import annotations

import standin_tree as st

lab = st.load("lab")
prices = st.load("prices")


def test_the_newest_model_of_the_family_has_a_price_so_adding_it_asks_for_none():
    """The product's own table and gate file: no stand-in."""
    entry = lab.outside_entry("claude-opus-5-6")
    found = lab.upstream_prices("claude-opus-5-6", entry)
    assert found and set(found) == set(entry["upstream_models"])
    kinds = {k: v for k, v in found["claude-opus-5-6"].items() if k.endswith("_usd_per_mtok")}
    assert kinds == {"input_usd_per_mtok": 4, "output_usd_per_mtok": 20, "cache_read_usd_per_mtok": 0.2, "cache_write_usd_per_mtok": 5, "cache_write_1h_usd_per_mtok": 8}
    row = prices.load()["models"]["anthropic/claude-opus-5-6"]
    assert row["source"] == "https://platform.claude.com/docs/en/about-claude/pricing" and row["accessed"] == "2026-12-28"
