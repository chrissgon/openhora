"""Tests of a task's run that its key proxy stopped at its limit in dollars (issue 1590, package 3): one start, no pause, what is left given to
the proxy of each start, and the token budget of the gate file when a price is missing. The run is the lab's own with a stand-in adapter;
the counts are those the real key proxy classes write. Offline (no model, no container). Invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_money_stop.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
from test_ops_flows import world  # noqa: F401  (the fixture of the flows' tests)
from test_token_budget_stop import key_proxy, meters, paused, plan_starts, run_task, starts

costs = st.load("costs")
lab = st.load("lab")
ops_runs = st.load("ops_runs")
phrases = st.load("phrases")

SUFFIX = " (the key proxy stopped the run at its limit in dollars)"
PRICE = {"input_usd_per_mtok": 2.0, "output_usd_per_mtok": 10.0, "cache_read_usd_per_mtok": 0.1, "cache_write_usd_per_mtok": 4.0}


def count(limit: float, refused: int = 0, **kinds) -> dict:
    """What the key proxy writes after one answer of these tokens and `refused` requests it turned away at the limit in dollars."""
    proxy = key_proxy()
    meter = proxy.MoneyMeter(run="r", model="m", budget=lab.TASK_TOKEN_STOP, usd=limit, prices={"m": PRICE})
    meter.add({**{k: 0 for k in proxy.KINDS}, **kinds}, meter.admit(1, "/v1/messages", "m"))
    assert [meter.admit(1, None, "m") for _ in range(refused)] == [0] * refused
    meter.release(0, 1)
    return meter.snapshot()


@pytest.fixture
def boxes(world, monkeypatch):  # noqa: F811
    """The "money" each start hands to the kit; the stand-in model has a price and a ceiling of one dollar."""
    seen, kit, real = [], lab.load(), lab.reference
    run = kit.run_failure
    monkeypatch.setattr(kit, "run_failure", lambda *a, **k: (seen.append(k["box"].get("money")), run(*a, **k))[1])
    monkeypatch.setattr(lab, "reference", lambda model=None: {**real(model), "task_ceiling_usd": 1.0})
    monkeypatch.setattr(lab, "upstream_prices", lambda model: {"m": PRICE})
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: None)
    return seen


def test_every_name_a_lab_model_may_call_has_a_price():
    for model in lab.models():
        sent = json.loads((st.REPO / "evals" / "eval-gate.json").read_text(encoding="utf-8"))["models"][model]["upstream_models"]
        found = lab.upstream_prices(model)
        assert set(found) == set(sent) and all(key_proxy().price_problem(p) is None for p in found.values()), model


@pytest.mark.parametrize("word", ["429", "none"])
def test_a_few_dear_tokens_stop_the_run_with_one_start_and_no_pause(world, tmp_path, monkeypatch, boxes, word):  # noqa: F811
    plan_starts(world, word, "ok")
    meters(monkeypatch, count(1.0, refused=11, cache_write=260_000))      # 0.26 million tokens, 1.04 dollars
    out = run_task(world)
    assert starts(world) == 1 and not paused(world, tmp_path) and out["status"] == "failed" and out["failure"]["reason"].endswith(SUFFIX)
    assert boxes == [{"prices": {"m": PRICE}, "tokens": 100_000_000, "usd": 1.0}]


def test_many_cheap_tokens_do_not_stop_it(world, monkeypatch, boxes):  # noqa: F811
    found = count(1.0, cache_read=9_900_000)      # twice the token budget of the lab, 0.99 dollars
    assert not lab.load().at_budget(found)
    plan_starts(world, "ok")
    meters(monkeypatch, found)
    assert run_task(world)["status"] == "ok"


def test_the_next_start_gets_what_the_key_proxy_counted_as_left(world, monkeypatch, boxes):  # noqa: F811
    plan_starts(world, "none", "ok")
    meters(monkeypatch, count(1.0, cache_write=100_000))      # 0.40 by the proxy; the adapter says 0.01
    assert run_task(world)["status"] == "ok" and [b["usd"] for b in boxes] == [1.0, 0.6]


def test_the_tasks_own_limit_is_named_with_all_that_its_starts_spent(world, monkeypatch, boxes):  # noqa: F811
    plan_starts(world, "none", "429", "ok")
    meters(monkeypatch, count(2.0, cache_write=100_000), count(1.6, refused=1, cache_write=410_000))
    out = run_task(world, max_cost_usd=2)
    assert starts(world) == 2 and out["failure"]["reason"] == phrases.en("TASK_COST_STOPPED").format(spent="2.04", limit="2.00")


def test_a_request_that_only_waited_too_long_is_not_the_stop(world, monkeypatch, boxes):  # noqa: F811
    found = {**count(1.0, cache_write=1000), "refused": {"model": 0, "budget": 0, "uncountable": 0, "no_room": 2}}
    assert not lab.load().at_budget(found)
    plan_starts(world, "none", "ok")
    meters(monkeypatch, found)
    assert run_task(world)["status"] == "ok" and starts(world) == 2


def test_a_model_with_no_price_keeps_the_token_budget_of_the_gate_file(world, monkeypatch, boxes):  # noqa: F811
    monkeypatch.setattr(lab, "upstream_prices", lambda model: None)
    plan_starts(world, "ok")
    assert run_task(world)["status"] == "ok" and boxes == [None]


@pytest.mark.parametrize("change, usd", [({}, 0.4), ({"unknown_responses": 1}, None), ({"in_flight": 1}, None), ({"usd": "0.4"}, None), ({"usd": True}, None),
                                         ({"usd": -1}, None), ({"usd": float("nan")}, None)])
def test_only_a_whole_count_is_a_cost(tmp_path, change, usd):
    (tmp_path / "meter.json").write_text(json.dumps({**count(1.0, cache_write=100_000), **change}), encoding="utf-8")
    assert costs.counted_usd(str(tmp_path)) == usd


@pytest.mark.parametrize("usd, cheapest, tokens", [(0.5, 0.0042, 119_047_620), (1.0, 0.0042, 238_095_239), (2.0, 0.1, 100_000_000), (25.0, 0.1, 250_000_000)])
def test_the_second_stop_never_comes_before_the_dollars(usd, cheapest, tokens):
    assert lab.token_stop(usd, {"m": {"input_usd_per_mtok": 2.0, "cache_read_usd_per_mtok": cheapest, "cache_write_usd_per_mtok": 0, "long_over_prompt_tokens": 1}}) == tokens


def test_a_larger_limit_approved_on_the_card_moves_the_second_stop(world, boxes):  # noqa: F811
    plan_starts(world, "ok")
    run_task(world, max_cost_usd=25)
    assert boxes[0]["tokens"] == 250_000_000 and boxes[0]["usd"] == 25.0


@pytest.mark.parametrize("status, paused_too", [(503, False), (429, True)])
def test_a_tool_that_gives_up_while_it_waited_for_room_pauses_no_account(world, tmp_path, monkeypatch, boxes, status, paused_too):  # noqa: F811
    """The key proxy answers a request that found no room with 503. What the tool leaves then holds no marker of an exhausted account; a 429
    does, which is why it is not one."""
    found = {**count(1.0, cache_write=1000), "refused": {"model": 0, "budget": 0, "uncountable": 0, "no_room": 11}}
    plan_starts(world, "429", "ok", markers=json.loads((st.REPO / "adapters" / "claude-code" / "eval.json").read_text(encoding="utf-8"))["account_limit"])
    raw = json.loads((world["adapter"] / "raw.json").read_text(encoding="utf-8"))
    (world["adapter"] / "raw.json").write_text(json.dumps({**raw, "api_error_status": status, "result": f"API Error: {status} no room for this request yet"}), encoding="utf-8")
    meters(monkeypatch, found)
    assert run_task(world)["status"] == "ok" and starts(world) == 2 and paused(world, tmp_path) is paused_too
