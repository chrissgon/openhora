"""Tests of the two limits a flow's skill task may carry (R24): `max_cost_usd`, the task's own spend limit, and `timeout_seconds`, its own
time limit. The flow check accepts them and refuses a value that is not a number above zero; the plan carries them and its hash covers
them; the store keeps them; the run takes them as its spend limit and time limit, and a run that reaches one stops with that limit
named. Offline, on the stand-in tree of standin_tree.py, with a stand-in for the lab's run (no model, no container). Invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_flow_task_limits.py
"""
from __future__ import annotations

import copy
import json

import pytest

import standin_tree as st
from test_ops_flows import new_request, pending, tasks_of, world, write_flow  # noqa: F401  (the fixture and the helpers of the flows' tests)

flow_files = st.load("flow_files")
lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_runs = st.load("ops_runs")
plan = st.load("plan")

LIMITED = {"flow": "weekly-scan", "title": "A weekly scan",
           "tasks": [{"key": "scan", "skill": "demo-writes", "title": "Scan", "text": "Scan the week.",
                      "max_cost_usd": 0.5, "timeout_seconds": 600}]}


def with_limit(**limits) -> dict:
    data = copy.deepcopy(LIMITED)
    for key in ("max_cost_usd", "timeout_seconds"):
        data["tasks"][0].pop(key)
    data["tasks"][0].update(limits)
    return data


# --- the flow check -----------------------------------------------------------------------------------------------------------


def test_a_flow_with_both_keys_passes_the_check_and_loads_with_them(world):
    root = str(world["tree"])
    assert flow_files.problems(LIMITED, "weekly-scan", root) == []
    loaded = flow_files.normalise(LIMITED, "weekly-scan", root)
    assert loaded["tasks"][0]["max_cost_usd"] == 0.5 and loaded["tasks"][0]["timeout_seconds"] == 600


def test_each_key_alone_passes_and_a_task_without_them_loads_without_them(world):
    root = str(world["tree"])
    assert flow_files.problems(with_limit(max_cost_usd=2), "weekly-scan", root) == []
    assert flow_files.problems(with_limit(timeout_seconds=30), "weekly-scan", root) == []
    plain = flow_files.normalise(with_limit(), "weekly-scan", root)["tasks"][0]
    assert "max_cost_usd" not in plain and "timeout_seconds" not in plain


@pytest.mark.parametrize("limits, word", [
    ({"max_cost_usd": 0}, "max_cost_usd"), ({"max_cost_usd": -1}, "max_cost_usd"), ({"max_cost_usd": 0.001}, "max_cost_usd"),
    ({"max_cost_usd": "0.5"}, "max_cost_usd"), ({"max_cost_usd": True}, "max_cost_usd"), ({"max_cost_usd": None}, "max_cost_usd"),
    ({"max_cost_usd": 5000}, "max_cost_usd"),
    ({"timeout_seconds": 0}, "timeout_seconds"), ({"timeout_seconds": -5}, "timeout_seconds"), ({"timeout_seconds": "600"}, "timeout_seconds"),
    ({"timeout_seconds": 1.5}, "timeout_seconds"), ({"timeout_seconds": False}, "timeout_seconds"), ({"timeout_seconds": 10 ** 6}, "timeout_seconds"),
    ({"timeout_seconds": "{topic}"}, "timeout_seconds")])
def test_a_value_that_is_not_a_positive_number_is_refused_with_the_key_named(world, limits, word):
    found = flow_files.problems(with_limit(**limits), "weekly-scan", str(world["tree"]))
    assert len(found) == 1 and word in found[0] and "task 'scan'" in found[0], found


def test_a_step_task_has_no_limit_keys(world):
    data = {"flow": "weekly-scan", "title": "x", "tasks": [{"key": "bring", "step": "ingest", "title": "Bring", "args": {"source": "survey"},
                                                            "timeout_seconds": 60}]}
    assert any("a step task has no key 'timeout_seconds'" in p for p in flow_files.problems(data, "weekly-scan", str(world["tree"])))


def test_the_check_command_reports_the_refusal(world, tmp_path):
    root = str(world["tree"])
    (world["tree"] / "flows" / "weekly-scan.json").write_text(json.dumps(with_limit(timeout_seconds=0)), encoding="utf-8")
    with pytest.raises(flow_files.FlowError, match="timeout_seconds"):
        flow_files.load("weekly-scan", root)


def test_a_flow_with_a_limit_is_planned_and_never_started_by_request_at_once(world):
    root = str(world["tree"])
    assert flow_files.needs_plan(flow_files.normalise(LIMITED, "weekly-scan", root)) is True
    assert flow_files.needs_plan(flow_files.normalise(with_limit(), "weekly-scan", root)) is False


# --- the plan and the store ---------------------------------------------------------------------------------------------------


def approved_task(world, data=LIMITED):
    write_flow(world, "weekly-scan", data)
    rid = new_request(world)
    opened = ops.route(world["path"], rid, flow="weekly-scan")["pending_id"]
    item = pending(world, opened)
    ops.approve(world["path"], opened, item["payload"]["plan_sha256"])
    return item, tasks_of(world, rid)["scan"]


def test_the_plan_carries_shows_and_hashes_the_limits_and_the_store_keeps_them(world):
    item, row = approved_task(world)
    task = item["payload"]["tasks"][0]
    assert task["max_cost_usd"] == 0.5 and task["timeout_seconds"] == 600
    assert "Limits of a task: Scan: at most $0.5 a run, new tries included, at most 600 s a run." in item["body"]
    assert row["max_cost_usd"] == 0.5 and row["timeout_seconds"] == 600
    other = copy.deepcopy(item["payload"]["tasks"])
    other[0]["timeout_seconds"] = 601
    assert plan.plan_hash(other) != item["payload"]["plan_sha256"] == plan.plan_hash(item["payload"]["tasks"])


def test_a_task_without_limits_has_none_stored_and_the_plan_says_nothing_of_them(world):
    item, row = approved_task(world, with_limit(timeout_seconds=90))
    assert row["max_cost_usd"] is None and row["timeout_seconds"] == 90
    assert "Limits of a task: Scan: at most 90 s a run." in item["body"] and "$" not in item["body"].split("Limits of a task")[1].split("\n")[0]


def test_the_store_refuses_a_limit_that_is_not_a_number_above_zero(world):
    ctx = ops_core.context(world["path"])
    base = {"key": "scan", "skill": "demo-writes", "title": "Scan", "text": "Scan."}
    for bad in ({"max_cost_usd": 0}, {"max_cost_usd": "1"}, {"timeout_seconds": 0}, {"timeout_seconds": 2.5}, {"timeout_seconds": True}):
        with pytest.raises(Exception, match="max_cost_usd|timeout_seconds"):
            ctx["store"].request_add(ctx["conn"], title="R", text="R.", flow="demo", tasks=[{**base, **bad}])


def test_an_approved_plan_saved_as_a_flow_keeps_the_limits_and_the_saved_flow_passes_the_check(world):
    write_flow(world, "weekly-scan", LIMITED)
    opened = ops.route(world["path"], new_request(world), flow="weekly-scan")["pending_id"]
    ops.approve(world["path"], opened, pending(world, opened)["payload"]["plan_sha256"])
    saved = ops.flow_save(world["path"], "weekly-scan-copy", pending_id=opened)
    on_disk = json.loads((world["project"] / saved["path"]).read_text(encoding="utf-8"))
    assert on_disk["tasks"][0]["max_cost_usd"] == 0.5 and on_disk["tasks"][0]["timeout_seconds"] == 600
    assert ops.check_flow(world["path"], "weekly-scan-copy")["ok"] is True


# --- the run ------------------------------------------------------------------------------------------------------------------


def stub_run(monkeypatch, failure=None, reported=None):
    """lab.run_skill replaced by a stand-in that records what it was given and answers like a run that reached a limit (failure), or ends."""
    seen = []

    def run_skill(skill, prompt, files, dest, **kwargs):
        seen.append(kwargs)
        return {"status": "failed", "failure": {"kind": failure, "reason": "the adapter's own reason", "detail": None}, "response": "",
                "changes": None, "staged": [], "run_dir": dest, "cwd": dest, "outputs": dest, "timing": {},
                "counts": {"attempts": 1, "timeouts": 0, "refusals": 0, "adapter_failures": 0, "early_ends": 0, "pauses": 0, "redactions": 0},
                "model": kwargs.get("model"), "adapter": "h", "web": False, "image_digest": "sha256:stand-in", "base_commit": None,
                "tmp": None, "reported": reported or {}}

    monkeypatch.setattr(lab, "run_skill", run_skill)
    return seen


def test_the_run_is_given_the_task_s_spend_limit_and_time_limit(world, monkeypatch):
    approved_task(world)
    seen = stub_run(monkeypatch, failure="adapter")
    ops.run_next(world["path"])
    assert len(seen) == 1 and seen[0]["max_cost"] == 0.5 and seen[0]["timeout"] == 600


def test_a_run_that_crosses_the_time_limit_stops_with_it_named(world, monkeypatch):
    approved_task(world)
    stub_run(monkeypatch, failure="timeout", reported={"cost_usd": 0.1})
    out = ops.run_next(world["path"])
    assert out["status"] == "failed" and out["failure"]["kind"] == "timeout"
    assert out["failure"]["reason"] == st.load("phrases").en("TASK_TIME_STOPPED")


def test_a_run_that_crosses_the_spend_limit_stops_with_it_named(world, monkeypatch):
    approved_task(world)
    stub_run(monkeypatch, failure="adapter", reported={"cost_usd": 0.5})
    out = ops.run_next(world["path"])
    assert out["status"] == "failed" and "used about 0.50 of 0.50 dollars" in out["failure"]["reason"]


def test_a_run_that_failed_under_both_limits_keeps_the_reason_it_had(world, monkeypatch):
    approved_task(world)
    stub_run(monkeypatch, failure="adapter", reported={"cost_usd": 0.1})
    out = ops.run_next(world["path"])
    assert out["failure"]["reason"] == "the adapter's own reason"


def test_a_task_without_limits_gets_the_budget_and_the_reference_time_as_before(world, monkeypatch):
    approved_task(world, with_limit())
    seen = stub_run(monkeypatch, failure="timeout")
    out = ops.run_next(world["path"])
    assert "timeout" not in seen[0] and out["failure"]["reason"] == st.load("phrases").en("TASK_TIME_STOPPED")      # the time of the model: the same stop


# --- the arithmetic of the limits, with no run ---------------------------------------------------------------------------------


@pytest.mark.parametrize("own, budget, cost, named", [
    (0.5, None, 0.5, 0.5), (0.5, 0.25, 0.25, None), (0.5, 0.5, 0.5, 0.5), (0.5, 2.0, 0.5, 0.5), (None, 0.25, 0.25, None), (None, None, None, None)])
def test_the_spend_limit_is_the_task_s_unless_the_run_s_budget_is_smaller(own, budget, cost, named):
    limits = ops_runs.task_limits({"max_cost_usd": own, "timeout_seconds": None}, budget)
    assert limits["max_cost"] == cost and limits["cost_named"] == named and limits["timeout"] is None


def test_the_sentence_names_the_time_limit_before_the_spend_limit_and_nothing_when_the_task_has_none():
    both = ops_runs.task_limits({"max_cost_usd": 1.0, "timeout_seconds": 30}, None)
    result = {"failure": {"kind": "timeout"}, "reported": {"cost_usd": 1.5}}
    said = st.load("phrases").en("TASK_TIME_STOPPED")
    assert ops_runs.limit_reached(both, result) == said
    assert ops_runs.limit_reached(ops_runs.task_limits({}, 0.25), {"failure": {"kind": "timeout"}, "reported": {"cost_usd": 9}}) == said
    assert ops_runs.limit_reached(ops_runs.task_limits({}, 0.25), {"failure": {"kind": "timeout"}, "cost_stop": {"spent": 0.2, "limit": 0.25, "paused": False}}) is None
