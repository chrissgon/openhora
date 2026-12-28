"""Tests of the ceiling in money of a task's run (issue 1590, package 1): a task with no cost limit of its own has the ceiling its model has
in evals/eval-gate.json, for all its starts together. Offline, with the stand-in adapter of test_task_cost_total.py. Invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_task_ceiling.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
from test_ops_flows import world  # noqa: F401  (the fixture of the flows' tests)
from test_task_cost_total import given, run

lab = st.load("lab")
ops_runs = st.load("ops_runs")

GATE = json.loads((st.REPO / "evals" / "eval-gate.json").read_text(encoding="utf-8"))


@pytest.fixture
def ceiling(monkeypatch):
    """The stand-in model with a ceiling of one dollar, on an account: the run has no other limit."""
    real = lab.reference
    monkeypatch.setattr(lab, "reference", lambda model=None: {**real(model), "task_ceiling_usd": 1.0})
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: None)


def test_each_lab_model_has_the_ceiling_the_maintainer_approved():
    assert {m: e.get("task_ceiling_usd") for m, e in GATE["models"].items()} == {
        "claude-sonnet-5-5": 5.0, "claude-haiku-5-5": 2.0, "openrouter/deepseek/deepseek-v4.1-flash": 0.5, "openrouter/openai/gpt-6-luna": 0.5}
    assert lab.reference("claude-haiku-5-5")["task_ceiling_usd"] == 2.0


@pytest.mark.parametrize("own, budget, ceiling, cost, named", [
    (None, None, 2.0, 2.0, None), (None, 0.5, 2.0, 0.5, None), (None, 9.0, 2.0, 2.0, None),      # the lowest of the others
    (8.0, None, 2.0, 8.0, 8.0), (0.2, None, 2.0, 0.2, 0.2), (8.0, 0.5, 2.0, 0.5, None),      # the task's own replaces the ceiling, never the day's cap
    (None, None, None, None, None)])
def test_the_ceiling_is_the_limit_of_a_task_that_names_none(own, budget, ceiling, cost, named):
    limits = ops_runs.task_limits({"max_cost_usd": own, "timeout_seconds": None}, budget, ceiling)
    assert (limits["max_cost"], limits["cost_named"]) == (cost, named)


def test_a_new_start_gets_only_what_is_left_of_the_ceiling(world, ceiling):
    out = run(world, "adapter 0.30", "early 0.30", "ok 0.01", timeout_seconds=60)
    assert given(world) == ["1.00", "0.70", "0.40"] and out["status"] == "ok"


def test_pauses_of_the_account_never_pass_the_ceiling(world, ceiling):
    out = run(world, *["limit 0.30"] * 5, timeout_seconds=60)
    assert given(world) == ["1.00", "0.70", "0.40"] and out["status"] == "failed"      # 0.10 is left: less than one start spent


def test_a_tasks_own_larger_limit_passes_the_ceiling(world, ceiling):
    assert run(world, "ok 0.01", max_cost_usd=3)["status"] == "ok" and given(world) == ["3.00"]


def test_a_model_with_no_ceiling_and_no_limit_is_given_none(world, monkeypatch):
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: None)
    assert run(world, "ok 0.01", timeout_seconds=60)["status"] == "ok" and given(world) == ["none"]
