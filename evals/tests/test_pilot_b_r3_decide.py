"""Round 3 of the path B pilot: the price of the calls and the rules (evals/pilots/path-b/round-3/). Offline: no model.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_pilot_b_r3_decide.py
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROUND = Path(__file__).resolve().parents[1] / "pilots" / "path-b" / "round-3"


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROUND / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


price = _load("pilot_b_r3_price_under_test", "price.py")

HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
M = 1_000_000


def request(prompt, output=0, cache_read=0, cache_write=0):
    return {"prompt": prompt, "input": prompt - cache_read - cache_write, "output": output,
            "cache_read": cache_read, "cache_write": cache_write}


def call(model=HAIKU, requests=None, tokens=None, unknown=0, limit=8.0, call_id="c1"):
    if tokens is None:
        tokens = {k: sum(r[k] for r in requests or []) for k in ("input", "output", "cache_read", "cache_write")}
    return {"id": call_id, "model": model, "requests": requests, "limit_usd": limit,
            "tokens": dict(tokens, unknown_responses=unknown)}


# --- 8. prices ---------------------------------------------------------------------------------------------------------------

def test_a_request_of_100000_prompt_tokens_is_at_the_base_price():
    got = price.cost([call(requests=[request(100_000, output=M)])])
    assert got["low"] == got["high"] == pytest.approx(100_000 * 0.1 / M + 0.5)


def test_a_request_of_100001_prompt_tokens_is_at_the_long_price():
    got = price.cost([call(requests=[request(100_001, output=M)])])
    assert got["low"] == got["high"] == pytest.approx(100_001 * 0.5 / M + 2.5)


def test_the_strong_model_has_no_long_price():
    got = price.cost([call(model=SONNET, requests=[request(200_000)])])
    assert got["low"] == got["high"] == pytest.approx(200_000 * 2 / M)


def test_without_requests_low_is_base_and_high_is_long():
    tokens = {"input": M, "output": M, "cache_read": M, "cache_write": M}
    got = price.cost([call(tokens=tokens)])
    assert got["low"] == pytest.approx(0.1 + 0.5 + 0.01 + 0.125)
    assert got["high"] == pytest.approx(0.5 + 2.5 + 0.05 + 0.625)


def test_an_unknown_response_costs_the_dearest_known_request_in_high():
    requests = [request(1000), request(200_000)]
    got = price.cost([call(requests=requests, unknown=2)])
    small, big = 1000 * 0.1 / M, 200_000 * 0.5 / M
    assert got["low"] == pytest.approx(small + big)
    assert got["high"] == pytest.approx(small + big + 2 * big)


def test_both_models_in_one_arm():
    got = price.cost([call(requests=[request(M // 10, output=M)], call_id="a"),
                      call(model=SONNET, requests=[request(1000, output=M)], call_id="b")])
    assert set(got["by_model"]) == {HAIKU, SONNET}
    assert got["by_model"][SONNET]["high"] == pytest.approx(1000 * 2 / M + 10)
    assert got["high"] == pytest.approx(sum(m["high"] for m in got["by_model"].values()))
