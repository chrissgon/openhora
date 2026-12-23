"""The cost of the calls of round 3 of the path B pilot, in USD, as a low and a high figure. Standard library only, Python 3.9.

  cost(calls)   {"low", "high", "by_model": {model: {"low", "high"}}} of a list of the "calls" of a result line

Prices come from runtime/prices.json through runtime/prices.py. A request with more than 100,000 prompt tokens costs more on
Haiku 5.5; the price table has no tiers, so that price is in LONG below. A call whose requests are known is priced request by
request, each by its own size (low equals high); without them, low is all at the base price and high all at the long price.
An unknown response counts 0 in low; in high it costs as much as the dearest request of the same call.
"""
from __future__ import annotations

import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
_spec = importlib.util.spec_from_file_location("pilot_b_r3_prices", os.path.join(ROOT, "runtime", "prices.py"))
prices = importlib.util.module_from_spec(_spec)
sys.modules["pilot_b_r3_prices"] = prices
_spec.loader.exec_module(prices)

# the prompt size (input, cache read and cache write together) above which a model's long price applies, per million tokens:
# the price table (runtime/prices.json) has no tiers
LONG_ABOVE = 100_000
LONG = {
    "claude-haiku-5-5": {"input_usd_per_mtok": 0.5, "output_usd_per_mtok": 2.5,
                         "cache_read_usd_per_mtok": 0.05, "cache_write_usd_per_mtok": 0.625},
}
TABLE = prices.load()


def _at(usage: dict, entry: dict, model: str) -> float:
    usd = prices.expected_cost(usage, entry)
    if usd is None:
        raise ValueError(f"no price for {model} and these tokens: {usage}")
    return usd


def _call(call: dict) -> tuple:
    """(low, high) of one call."""
    model = call["model"]
    base = prices.price_of(TABLE, [model])
    if base is None:
        raise ValueError(f"no price for the model {model!r} in runtime/prices.json")
    long = LONG.get(model, base)
    requests, unknown = call["requests"], call["tokens"]["unknown_responses"]
    if requests:
        each = [_at(r, long if r["prompt"] > LONG_ABOVE else base, model) for r in requests]
        return sum(each), sum(each) + unknown * max(each)
    low, high = _at(call["tokens"], base, model), _at(call["tokens"], long, model)
    if unknown:
        high = max(high, call["limit_usd"])
    return low, high


def cost(calls: list) -> dict:
    by_model = {}
    for call in calls:
        low, high = _call(call)
        got = by_model.setdefault(call["model"], {"low": 0.0, "high": 0.0})
        got["low"] += low
        got["high"] += high
    return {"low": sum(m["low"] for m in by_model.values()), "high": sum(m["high"] for m in by_model.values()),
            "by_model": by_model}
