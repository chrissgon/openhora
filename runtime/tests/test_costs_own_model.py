"""`costs` of a run on a model whose price the person typed, or said nobody knows (REAL-REVIEW-1). Offline: no model, no container.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_costs_own_model.py
"""
from __future__ import annotations

import pytest

import standin_tree as st
from test_ops_flows import world  # noqa: F401  (the fixture of the flows' tests)
from test_other_models import NEXT, OWN, PAGE, TYPED, boxes, go, tokens  # noqa: F401  (a fixture)
from test_token_budget_stop import meters

ops = st.load("ops")


@pytest.mark.parametrize("model, settings, dollars, said", [(NEXT, {"price": TYPED, "price_source": PAGE}, 4.12, "you"), (NEXT, {"price": "unknown"}, None, "unknown"), (OWN, {}, 4.12, None)])
def test_costs_shows_the_dollars_of_a_model_with_a_typed_price_and_says_when_it_is_unknown(world, boxes, monkeypatch, model, settings, dollars, said):  # noqa: F811
    meters(monkeypatch, {**tokens(1000), **({"usd": dollars} if dollars else {})})
    assert go(world, "ok 0.01", model=model, settings=settings)["status"] == "ok"
    [row] = [r for r in ops.costs(world["path"])["rows"] if r["model"] == model]
    assert (row["recomputed_usd"], row.get("price_from"), row["unknown_runs"]) == (dollars, said, 0)
