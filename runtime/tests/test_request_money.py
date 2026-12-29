"""Tests of the money of a request (issue 1032, package 2): a request whose plan was approved by a limit has one amount for all the runs of
its tasks. A run starts when what is left covers its ceiling (or nothing else of the request runs), gets what is left when that is less,
and when the money ends one decision asks for the same amount again. A plan a person approved has no amount. Offline, on the stand-in
tree of standin_tree.py with the stand-in adapter of test_task_cost_total.py (no model, no container). Invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_request_money.py
"""
from __future__ import annotations

import json
import os

import pytest

import standin_tree as st
from test_ops_flows import new_request, pending, tasks_of, world, write_flow  # noqa: F401  (the fixture and the helpers of the flows' tests)
from test_task_cost_total import given, plan_starts

lab = st.load("lab")
workcopy = st.load("workcopy")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_runs = st.load("ops_runs")
ops_waits = st.load("ops_waits")
ops_send_back = st.load("ops_send_back")
dispatcher = st.load("dispatcher")
phrases = st.load("phrases")
request_money = st.load("request_money")

CEILING = 1.0


@pytest.fixture
def money(world, monkeypatch):
    """A stand-in model with a ceiling of one dollar on an account (no other limit), two tasks of two skills that share no file, and
    room for them to run at once."""
    real = lab.reference
    monkeypatch.setattr(lab, "reference", lambda model=None: {**real(model), "task_ceiling_usd": CEILING})
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: None)
    st.skill(world["tree"], "demo-other", "docs/workbench/state.md", "docs/business/other.md")
    configure(world, max_running=4)
    return world


def configure(world, **keys) -> None:
    config = world["project"] / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text(encoding="utf-8")), **keys}), encoding="utf-8")
    found = ops.config(world["path"])
    ops.accept_config(world["path"], found["sha256"], widen=found["widening_sha256"])


def two_tasks(**own) -> dict:
    return {"flow": "weekly-pair", "title": "Two things", "tasks": [
        {"key": "one", "skill": "demo-writes", "title": "First", "text": "Do the first.", **own},
        {"key": "two", "skill": "demo-other", "title": "Second", "text": "Do the second."}]}


def approve(world, amount, *, flow=None, by="limit"):
    """A request of the two-task flow, its plan approved as package 3 will approve it (or, with by="user", by the person)."""
    write_flow(world, "weekly-pair", flow or two_tasks())
    rid = new_request(world)
    opened = ops.route(world["path"], rid, flow="weekly-pair")["pending_id"]
    item = pending(world, opened)
    if by == "user":
        ops.approve(world["path"], opened, item["payload"]["plan_sha256"])
    else:
        ctx = ops_core.context(world["path"])
        ops_waits.approve_plan(ctx, item, None, "terminal", by="limit",
                               note=json.dumps({"max_usd": amount, "config_sha256": ctx["cfg"]["sha256"]}))
    return rid, tasks_of(world, rid)


def decisions(world, rid):
    ctx = ops_core.context(world["path"])
    return [p for p in ctx["store"].pending_list(ctx["conn"], "all", rid)
            if p["kind"] == "acceptance" and (p["payload"] or {}).get("what") == "request-money"]


def claim(world, task):
    """The task claimed and its run row opened, as a run in progress: its lock is held, so no recovery takes it for an orphan."""
    ctx = ops_core.context(world["path"])
    assert ops_core._try_lock(ctx["cfg"], f"task-{task['id']}.lock") is not None
    return ops_runs._start(ctx, task["id"], None, False)


def states(world, rid):
    return {key: row["state"] for key, row in tasks_of(world, rid).items()}


def test_the_plan_keeps_the_note_and_who_approved_it(money):
    rid, _tasks = approve(money, 2.5)
    ctx = ops_core.context(money["path"])
    plan = [p for p in ctx["store"].pending_list(ctx["conn"], "resolved", rid) if p["kind"] == "plan"][0]
    assert plan["resolved_by"] == "limit" and json.loads(plan["answer"])["max_usd"] == 2.5
    assert request_money.amount(ctx, rid) == 2.5


def test_limit_89_two_tasks_of_a_request_never_take_the_same_money(money):
    rid, tasks = approve(money, CEILING)
    assert claim(money, tasks["one"])["run_id"]
    out = ops.run_task(money["path"], tasks["two"]["id"])
    assert (out["ran"], out["held"], out["reason"]) == (None, True, dispatcher.MONEY_WAITS)
    assert states(money, rid) == {"one": "running", "two": "ready"} and decisions(money, rid) == []


def test_a_run_gets_what_is_left_when_that_is_less(money):
    rid, tasks = approve(money, 1.30)
    plan_starts(money, "ok 0.90", "ok 0.01")
    assert ops.run_task(money["path"], tasks["one"]["id"])["status"] == "ok"
    assert ops.run_task(money["path"], tasks["two"]["id"])["status"] == "ok"
    assert given(money) == ["1.00", "0.40"]


def test_a_failed_run_and_the_retry_count(money):
    rid, tasks = approve(money, 1.50)
    plan_starts(money, "adapter 0.60", "adapter 0.60", "adapter 0.60", "ok 0.01")
    assert ops.run_task(money["path"], tasks["one"]["id"])["status"] == "failed"
    ctx = ops_core.context(money["path"])
    spent = request_money.account(ctx, rid)["used"]
    assert spent > 0
    ops.retry(money["path"], tasks["one"]["id"])
    ops.run_task(money["path"], tasks["one"]["id"])
    assert request_money.account(ops_core.context(money["path"]), rid)["used"] > spent


def test_an_unknown_cost_counts_the_ceiling(money):
    rid, tasks = approve(money, 3.0)
    plan_starts(money, "adapter -")
    assert ops.run_task(money["path"], tasks["one"]["id"])["status"] == "failed"
    account = request_money.account(ops_core.context(money["path"]), rid)
    assert account["used"] == CEILING and account["left"] == 2.0


def test_a_running_run_counts_its_ceiling(money):
    rid, tasks = approve(money, 3.0)
    claim(money, tasks["one"])
    account = request_money.account(ops_core.context(money["path"]), rid)
    assert account["used"] == CEILING and account["running"]


def test_a_tasks_own_larger_limit_is_what_a_running_one_counts(money):
    rid, tasks = approve(money, 5.0, flow=two_tasks(max_cost_usd=3))
    claim(money, tasks["one"])
    assert request_money.account(ops_core.context(money["path"]), rid)["used"] == 3.0


def test_a_start_by_hand_is_held_and_at_the_end_one_decision_opens(money):
    rid, tasks = approve(money, 1.0)
    plan_starts(money, "ok 1.00")
    assert ops.run_task(money["path"], tasks["one"]["id"])["status"] == "ok"
    for _ in range(2):
        out = ops.run_task(money["path"], tasks["two"]["id"])
        assert (out["ran"], out["held"], out["reason"]) == (None, True, dispatcher.MONEY_ENDED)
    found = decisions(money, rid)
    assert len(found) == 1 and found[0]["status"] == "open" and found[0]["payload"]["stopped"] == []
    assert found[0]["title"] == phrases.en("REQUEST_MONEY_TITLE")
    assert found[0]["body"] == phrases.en("REQUEST_MONEY_BODY").format(used="1.00", total="1.00", more="1.00")


def test_run_next_holds_it_too(money):
    rid, tasks = approve(money, 1.0)
    plan_starts(money, "ok 1.00")
    assert ops.run_next(money["path"])["status"] == "ok"
    out = ops.run_next(money["path"])
    assert out["ran"] is None and dispatcher.MONEY_ENDED in out["reason"] and len(decisions(money, rid)) == 1


def stopped_by_money(money):
    """A request of 1.30: the first run costs 0.90, the second is given 0.40 and reaches it."""
    rid, tasks = approve(money, 1.30)
    plan_starts(money, "ok 0.90", "adapter 0.40", "ok 0.01", "ok 0.01")
    ops.run_task(money["path"], tasks["one"]["id"])
    out = ops.run_task(money["path"], tasks["two"]["id"])
    return rid, tasks, out


def test_the_run_that_stops_for_money_opens_one_decision_that_holds_the_rest(money):
    rid, tasks, out = stopped_by_money(money)
    assert out["status"] == "failed" and out["failure"]["reason"] == phrases.en("REQUEST_MONEY_STOPPED")
    found = decisions(money, rid)
    assert len(found) == 1 and found[0]["payload"]["stopped"] == [tasks["two"]["id"]]
    assert tasks_of(money, rid)["two"]["note"] == phrases.en("REQUEST_MONEY_STOPPED")
    ops.retry(money["path"], tasks["two"]["id"])
    held = ops.run_task(money["path"], tasks["two"]["id"])
    assert held["reason"] == dispatcher.MONEY_ENDED and len(decisions(money, rid)) == 1


def test_a_yes_adds_the_amount_once_and_retries_the_stopped_task(money):
    rid, tasks, _out = stopped_by_money(money)
    item = decisions(money, rid)[0]
    done = ops.approve(money["path"], item["id"], channel="terminal")
    assert done["retried"] == [tasks["two"]["id"]] and states(money, rid)["two"] == "ready"
    account = request_money.account(ops_core.context(money["path"]), rid)
    assert account["total"] == 2.60 and account["open"] is None
    with pytest.raises(ops.OpsError):
        ops.approve(money["path"], item["id"], channel="terminal")
    assert request_money.account(ops_core.context(money["path"]), rid)["total"] == 2.60
    assert ops.run_task(money["path"], tasks["two"]["id"])["status"] == "ok"


def test_a_no_cancels_the_request_and_keeps_what_was_written(money):
    rid, _tasks, _out = stopped_by_money(money)
    ops.reject(money["path"], decisions(money, rid)[0]["id"])
    ctx = ops_core.context(money["path"])
    assert ctx["store"].task_get(ctx["conn"], rid)["state"] == "cancelled"
    assert states(money, rid) == {"one": "cancelled", "two": "cancelled"}
    runs = ctx["store"].task_runs_list(ctx["conn"], _tasks["one"]["id"])
    assert runs[-1]["status"] == "ok" and os.path.isdir(runs[-1]["run_dir"])


@pytest.mark.parametrize("act", ["approve", "reject"])
def test_the_mcp_mode_may_not_answer_it(money, act):
    configure(money, channels={"mcp": ["read", "approve-acceptances", "reject-cancel"]})      # even granted
    rid, _tasks, _out = stopped_by_money(money)
    item = decisions(money, rid)[0]
    with pytest.raises(ops.OpsError, match=f"/{act} is done in the terminal or on the page"):
        getattr(ops, act)(money["path"], item["id"], channel="mcp")
    assert decisions(money, rid)[0]["status"] == "open"


def test_a_plan_a_person_approved_has_no_amount_and_runs_as_before(money):
    rid, tasks = approve(money, None, by="user")
    ctx = ops_core.context(money["path"])
    assert request_money.amount(ctx, rid) is None and request_money.account(ctx, rid) is None
    plan_starts(money, "ok 9.00", "ok 0.01")
    assert ops.run_task(money["path"], tasks["one"]["id"])["status"] == "ok"
    assert ops.run_task(money["path"], tasks["two"]["id"])["status"] == "ok"
    assert given(money) == ["1.00", "1.00"] and decisions(money, rid) == []


def test_the_round_of_the_dispatcher_starts_no_more_than_the_money_allows(money):
    decided = {"start": [1, 2, 3], "held": [], "release": []}
    snapshot = {"money_starts": {1: {"request": 9, "hold": 1.0}, 2: {"request": 9, "hold": 1.0}, 3: {"request": 9, "hold": 1.0}},
                "money_requests": {9: {"left": 2.0, "busy": False}}}
    request_money.trim(snapshot, decided)
    assert decided["start"] == [1, 2] and decided["held"] == [{"task_id": 3, "why": dispatcher.MONEY_WAITS}]


def test_the_money_words_are_words_of_the_held_tasks():
    assert {dispatcher.MONEY_ENDED, dispatcher.MONEY_WAITS, dispatcher.MONEY_UNKNOWN} <= set(dispatcher.REASONS)


def test_dispatch_opens_the_decision_once(money):
    configure(money, area_agents={"business": {"pack": "biz", "mode": "autonomous", "max_runs_per_day": 10}})
    rid, tasks = approve(money, 1.0)
    plan_starts(money, "ok 1.00")
    ops.run_task(money["path"], tasks["one"]["id"])
    ops.dispatch(money["path"])
    ops.dispatch(money["path"])
    assert len(decisions(money, rid)) == 1
    held = {h["task_id"]: h["reason"] for h in ops.status(money["path"])["held"]}
    assert held.get(tasks["two"]["id"]) == dispatcher.MONEY_ENDED


def test_the_state_reply_and_the_held_list_say_why_a_task_waits(money, monkeypatch):
    rid, tasks = approve(money, 1.0)
    ctx = ops_core.context(money["path"])
    ops_runs._record_held(ctx, [{"task_id": tasks["two"]["id"], "agent": None, "reason": dispatcher.MONEY_WAITS}], [])
    held = {h["task_id"]: h for h in ops.status(money["path"])["held"]}
    assert held[tasks["two"]["id"]]["next"] == phrases.en("REQUEST_MONEY_WAITS")


def test_a_run_that_failed_before_the_lab_was_started_counts_nothing(money, monkeypatch):
    rid, tasks = approve(money, 3.0)

    def broken(*_args, **_kwargs):
        raise workcopy.CopyError("invented")
    monkeypatch.setattr(workcopy, "entering", broken)
    assert ops.run_task(money["path"], tasks["one"]["id"])["status"] == "failed"
    assert request_money.account(ops_core.context(money["path"]), rid)["used"] == 0.0


def test_a_run_whose_lab_was_started_and_left_no_cost_counts_the_ceiling(money, monkeypatch):
    rid, tasks = approve(money, 3.0)

    def broken(*_args, **_kwargs):
        raise lab.LabError("config", "invented")
    monkeypatch.setattr(lab, "run_skill", broken)
    assert ops.run_task(money["path"], tasks["one"]["id"])["status"] == "failed"
    assert request_money.account(ops_core.context(money["path"]), rid)["used"] == CEILING


def test_the_lab_is_never_given_more_than_what_is_left(money):
    rid, tasks = approve(money, 2.0, flow=two_tasks(max_cost_usd=3))      # alone, though its own amount does not fit
    plan_starts(money, "ok 0.01")
    assert ops.run_task(money["path"], tasks["one"]["id"])["status"] == "ok"
    assert given(money) == ["2.00"]


def test_a_model_with_no_ceiling_starts_alone_and_counts_what_it_was_given(money, monkeypatch):
    monkeypatch.setattr(request_money, "ceiling_of", lambda *a, **k: (None, None))
    rid, tasks = approve(money, 2.0)
    claim(money, tasks["one"])
    ctx = ops_core.context(money["path"])
    assert request_money.account(ctx, rid)["used"] == 2.0
    assert ops.run_task(money["path"], tasks["two"]["id"])["reason"] == dispatcher.MONEY_WAITS


def test_a_model_with_an_unknown_price_does_not_start(money, monkeypatch):
    rid, tasks = approve(money, 3.0)
    monkeypatch.setattr(request_money, "unpriced", lambda routing: True)
    out = ops.run_task(money["path"], tasks["one"]["id"])
    assert (out["ran"], out["held"], out["reason"]) == (None, True, dispatcher.MONEY_UNKNOWN)
    assert states(money, rid)["one"] == "ready" and decisions(money, rid) == []
    ops_runs._record_held(ops_core.context(money["path"]), [{"task_id": tasks["one"]["id"], "agent": None, "reason": out["reason"]}], [])
    held = {h["task_id"]: h for h in ops.status(money["path"])["held"]}
    assert held[tasks["one"]["id"]]["next"] == phrases.en("REQUEST_COST_UNKNOWN")
    assert phrases.held_reason(dispatcher.MONEY_WAITS) == phrases.en("REQUEST_MONEY_WAITS").rstrip(".")
    assert set(phrases.HELD_SAID) == {dispatcher.MONEY_ENDED, dispatcher.MONEY_WAITS, dispatcher.MONEY_UNKNOWN}


def test_a_yes_retries_every_run_the_money_stopped(money):
    """Two runs that fit together reach their limits: the second one stops while the person is already asked."""
    rid, tasks = approve(money, 2.0)
    plan_starts(money, "adapter 1.00", "adapter 1.00")
    ctx, body = ops_core.context(money["path"]), ops_runs._task_run_module()._run_body
    for started in [claim(money, tasks["one"]), claim(money, tasks["two"])]:
        assert body(ctx, {**started, "child": False})["failure"]["reason"] == phrases.en("REQUEST_MONEY_STOPPED")
    [asked] = decisions(money, rid)
    assert sorted(ops.approve(money["path"], asked["id"], channel="terminal")["retried"]) == sorted(t["id"] for t in tasks.values())


def test_a_stop_at_the_count_of_tokens_is_not_the_end_of_the_money(money, monkeypatch):
    rid, tasks = approve(money, 1.30)
    plan_starts(money, "ok 0.90", "adapter 0.02", "adapter 0.02", "adapter 0.02")
    ops.run_task(money["path"], tasks["one"]["id"])
    real = lab.run_skill
    monkeypatch.setattr(lab, "run_skill", lambda *a, **k: {**real(*a, **k), "budget_stop": True})
    out = ops.run_task(money["path"], tasks["two"]["id"])
    assert out["failure"]["reason"] != phrases.en("REQUEST_MONEY_STOPPED") and decisions(money, rid) == []


def test_every_start_of_a_run_counts_also_with_no_key_proxy(money):
    rid, tasks = approve(money, 5.0, flow=two_tasks(max_cost_usd=3))
    plan_starts(money, "adapter 0.80", "adapter 0.70", "adapter 0.60")
    ops.run_task(money["path"], tasks["one"]["id"])
    assert round(request_money.account(ops_core.context(money["path"]), rid)["used"], 2) == 2.10 and len(given(money)) == 3


def test_a_no_that_cannot_cancel_now_leaves_the_question_open(money, monkeypatch):
    rid, _tasks, _out = stopped_by_money(money)

    def busy(*_args, **_kwargs):
        raise ops_core.OpsError("invented", 1)
    monkeypatch.setattr(st.load("ops_cancel"), "cancel_request", busy)
    with pytest.raises(ops.OpsError):
        ops.reject(money["path"], decisions(money, rid)[0]["id"])
    assert decisions(money, rid)[0]["status"] == "open"


@pytest.mark.parametrize("channel, sender, by, actor", [
    ("terminal", None, "user from terminal", "terminal"),
    ("messaging", "telegram:111", "user from messaging, profile default", "messaging:telegram:default:111")])
def test_a_no_to_the_money_keeps_who_said_it_and_from_where(money, channel, sender, by, actor):
    configure(money, channels={"messaging": ["read", "reject-cancel"]})
    rid, _tasks, _out = stopped_by_money(money)
    item = decisions(money, rid)[0]
    ops.reject(money["path"], item["id"], channel=channel, sender=sender)
    ctx = ops_core.context(money["path"])
    assert ctx["store"].task_get(ctx["conn"], rid)["stop_requested_by"] == by
    found = decisions(money, rid)[0]
    assert (found["resolved_by"], found["actor"]) == (by, actor)
