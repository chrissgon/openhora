"""What a person reads when they add a model with no known price (REAL-REVIEW-3). Offline: no model, no container.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_price_refusal.py
"""
from __future__ import annotations

import pytest

import standin_tree as st
from test_model_choice import tree  # noqa: F401  (a fixture)
from test_other_models import NEXT, OWN, PAGE, add, own  # noqa: F401  (a fixture)

ops = st.load("ops")
other_models = st.load("other_models")
phrases = st.load("phrases")
prices = st.load("prices")


@pytest.mark.parametrize("tag", ["en", "pt-BR"])
def test_the_refusal_for_want_of_a_price_shows_the_form_whole_in_the_persons_language(own, tag):  # noqa: F811
    with phrases.scope(tag), pytest.raises(ops.OpsError) as refused:
        add(own["project"], NEXT)
    said, table = str(refused.value), phrases.TABLE[tag]
    assert said == table["MODEL_NO_PRICE"].format(model=NEXT) + " " + table["MODEL_PRICE_FORM"]
    typed = said.split('--price "')[1].split('"')[0]
    assert other_models.parse_price(typed, PAGE, "2026-01-02")["output"], "what it shows is taken as it is"
    del prices.load()["models"]["small-haiku"]
    with phrases.scope(tag), pytest.raises(ops.OpsError) as refused:
        add(own["project"])
    assert str(refused.value) == table["MODEL_NO_SMALL_PRICE"].format(model=OWN, small="small-haiku")


@pytest.mark.parametrize("tag", ["en", "pt-BR"])
def test_with_no_limit_in_money_the_refusal_promises_no_limit_in_tokens(own, tag):  # noqa: F811
    """`--limit-usd 0 --price unknown` leaves no limit in tokens (NO-LIMIT-1), so the two sentences end at the word to write."""
    table = phrases.TABLE[tag]
    assert add(own["project"], NEXT, price="unknown", limit_usd="0")["limit_tokens"] is None
    with phrases.scope(tag), pytest.raises(ops.OpsError) as refused:
        add(own["project"], NEXT, limit_usd="0")
    assert str(refused.value) == table["MODEL_NO_PRICE"].format(model=NEXT) + " " + table["MODEL_PRICE_FORM_NO_LIMIT"]
    assert str(refused.value).endswith("--price unknown.")
    del prices.load()["models"]["small-haiku"]
    with phrases.scope(tag), pytest.raises(ops.OpsError) as refused:
        add(own["project"], limit_usd="0")
    assert str(refused.value) == table["MODEL_NO_SMALL_PRICE_NO_LIMIT"].format(model=OWN, small="small-haiku") and str(refused.value).endswith("--price unknown.")
