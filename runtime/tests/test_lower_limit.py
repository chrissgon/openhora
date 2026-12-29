"""Tests of a lower limit in money for a model of the workbench's own list: `other-model --limit-usd <n>`, from 0.01 to that model's own ceiling,
what a run, a plan's card and the money of a request make of it, and what it never raises. Offline: no model, no container.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_lower_limit.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
from test_changeset import tree as code_tree  # noqa: F401  (a fixture)
from test_flow_task_limits import approved_task, with_limit
from test_model_choice import agent_of, tree  # noqa: F401  (a fixture)
from test_no_limit import on_a_listed_model, plan_of
from test_ops_flows import world  # noqa: F401  (the fixture of the flows' tests)
from test_other_models import GATE, NEXT, OWN, add, listed, outside, own  # noqa: F401  (fixtures)
from test_request_money import approve, claim, money, two_tasks  # noqa: F401  (a fixture)
from test_task_cost_total import given, plan_starts

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_large = st.load("ops_large")
ops_runs = st.load("ops_runs")
other_models = st.load("other_models")
plan = st.load("plan")
phrases = st.load("phrases")
request_money = st.load("request_money")

CEILING = 5.0
ROOT = str(st.REPO)
GATE_FILE = json.loads((st.REPO / "evals" / "eval-gate.json").read_text(encoding="utf-8"))["models"]


def with_ceiling(monkeypatch, usd=CEILING):
    """The stand-in model "m" is one of the workbench's own list, with a ceiling."""
    on_a_listed_model(monkeypatch)
    known = lab.reference
    monkeypatch.setattr(lab, "reference", lambda model=None: {**known(model), "task_ceiling_usd": usd})


@pytest.fixture
def mine(own, monkeypatch):  # noqa: F811
    with_ceiling(monkeypatch)
    return own


@pytest.fixture
def ran(world, monkeypatch):  # noqa: F811
    outside(monkeypatch, world)
    with_ceiling(monkeypatch)
    return world


# --- the command ------------------------------------------------------------------------------------------------------------------------------


def test_a_lower_amount_is_shown_written_accepted_and_taken_out(mine):
    shown = add(mine["project"], "m", accept=False, limit_usd="0.8")
    assert shown["written"] is False and listed(mine["project"]) is None and "--limit-usd 0.8" in shown["next"]
    assert shown["limit_usd"] == 0.8 and shown["notice"] is None and "no_limit" not in shown
    done = add(mine["project"], "m", limit_usd="0.8")
    assert done["accepted"] is True and listed(mine["project"]) == {"m": {"limit_usd": 0.8}}
    assert add(mine["project"], "m", limit_usd="5")["limit_usd"] == 5 and listed(mine["project"]) == {"m": {"limit_usd": 5.0}}, "the ceiling itself"
    assert add(mine["project"], "m", limit_usd="0.01")["limit_usd"] == 0.01
    assert add(mine["project"], "m", remove=True)["accepted"] is True and listed(mine["project"]) == {}


def test_a_listed_model_whose_id_has_the_form_of_one_a_person_adds_takes_it_too(mine, monkeypatch):
    monkeypatch.setitem(GATE, OWN, {**GATE["m"]})      # listed by now
    monkeypatch.setattr(lab, "resolve_model", lambda model=None: model or "m")
    known = lab.reference
    monkeypatch.setattr(lab, "reference", lambda model=None: {**known("m"), "model": OWN} if model == OWN else known(model))
    priced = lab.upstream_prices
    monkeypatch.setattr(lab, "upstream_prices", lambda model, *more: {OWN: priced("m")["m"]} if model == OWN else priced(model, *more))
    assert add(mine["project"], OWN, limit_usd="1.5")["accepted"] is True and listed(mine["project"]) == {OWN: {"limit_usd": 1.5}}
    with pytest.raises(ops.OpsError) as refused:
        add(mine["project"], OWN, limit_usd="9")
    assert str(refused.value) == phrases.en("MODEL_LIMIT_ABOVE").format(model=OWN, ceiling="5.00")


def test_each_model_of_our_list_takes_a_lower_amount():
    assert GATE_FILE
    for name, entry in GATE_FILE.items():
        assert other_models.checked(ROOT, {name: {"limit_usd": 0.01}})
        assert request_money.run_ceiling({"task_ceiling_usd": entry["task_ceiling_usd"]}, {"limit_usd": 0.01}, False) == 0.01


@pytest.mark.parametrize("typed", ["5.01", "9", "2000", "inf"])
def test_more_than_the_ceiling_is_refused_and_says_why(mine, typed):
    with pytest.raises(ops.OpsError) as refused:
        add(mine["project"], "m", limit_usd=typed)
    assert str(refused.value) == phrases.en("MODEL_LIMIT_ABOVE").format(model="m", ceiling="5.00") and listed(mine["project"]) is None


@pytest.mark.parametrize("typed", ["0.001", "-1", "nan", "a lot", ""])
def test_less_than_a_cent_or_no_number_is_refused(mine, typed):
    with pytest.raises(ops.OpsError):
        add(mine["project"], "m", limit_usd=typed)
    assert listed(mine["project"]) is None


@pytest.mark.parametrize("value", [True, "1", None, 0.0, 0.001])
def test_nothing_else_in_the_file_is_an_amount_of_a_listed_model(mine, value):
    with pytest.raises(ValueError):
        other_models.checked(ROOT, {"m": {"limit_usd": value}})


@pytest.mark.parametrize("more", [{}, {"limit_usd": "1", "web": True}, {"limit_usd": "1", "limit_use": 700_000}, {"limit_usd": "1", "price": "unknown"}])
def test_the_amount_is_still_the_one_setting(mine, more):
    with pytest.raises(ops.OpsError, match="only its limit in money"):
        add(mine["project"], "m", **more)
    assert listed(mine["project"]) is None


def test_no_limit_and_a_lower_amount_go_back_and_forth_and_a_lower_one_asks_nobody(mine):
    path = str(mine["project"])
    ops.set_model(path, "business", "m", consent=True, accept=True, channel="terminal")
    assert add(mine["project"], "m", limit_usd="0.8")["consents_cleared"] is False and "consent" in agent_of(mine)
    assert add(mine["project"], "m", limit_usd="0.5")["consents_cleared"] is False and "consent" in agent_of(mine)
    assert add(mine["project"], "m", limit_usd="0")["consents_cleared"] is True and "consent" not in agent_of(mine)
    ops.set_model(path, "business", "m", consent=True, accept=True, channel="terminal")
    assert add(mine["project"], "m", limit_usd="0.8")["consents_cleared"] is False and "consent" in agent_of(mine)
    assert listed(mine["project"]) == {"m": {"limit_usd": 0.8}}


# --- the one rule of a run's ceiling ----------------------------------------------------------------------------------------------------------


def test_the_amount_of_a_listed_model_never_raises_its_ceiling():
    listed_facts = {"task_ceiling_usd": 2.0}
    assert request_money.run_ceiling(listed_facts, {"limit_usd": 9}, False) == 2.0      # a file written by hand
    assert request_money.run_ceiling(listed_facts, {"limit_usd": 0.8}, False) == 0.8
    assert request_money.run_ceiling(listed_facts, {"limit_usd": 0}, False) == 2.0      # a plan approved before the 0
    assert request_money.run_ceiling(listed_facts, {"limit_usd": 1, "price": "unknown"}, False) == 1, "left from before it was listed"
    assert request_money.run_ceiling({"outside": True, "task_ceiling_usd": 5.0}, {"limit_usd": 9}, False) == 9


# --- a run ------------------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("named", ["m", None])
def test_the_lower_amount_is_the_limit_of_the_run_of_all_its_starts_and_of_a_retry(ran, named):
    add(ran["project"], "m", limit_usd="0.8")
    _, task = approved_task(ran, with_limit(timeout_seconds=60))
    plan_starts(ran, "adapter 0.30", "adapter 0.30", "ok 0.01")
    assert ops.run_next(ran["path"], **({"model": named} if named else {}))["status"] == "failed"
    ops.retry(ran["path"], task["id"])
    assert ops.run_task(ran["path"], task["id"], **({"model": named} if named else {}))["status"] == "ok"
    assert given(ran) == ["0.80", "0.50", "0.80"]


@pytest.mark.parametrize("flows_own", [0.6, 3.0])
def test_a_flows_own_amount_wins_lower_or_higher(ran, flows_own):
    add(ran["project"], "m", limit_usd="0.8")
    approved_task(ran, with_limit(max_cost_usd=flows_own))
    plan_starts(ran, "ok 0.01")
    assert ops.run_next(ran["path"])["status"] == "ok" and given(ran) == [f"{flows_own:.2f}"]


def test_taken_out_the_ceiling_is_back(ran):
    add(ran["project"], "m", limit_usd="0.8")
    add(ran["project"], "m", remove=True)
    approved_task(ran, with_limit(timeout_seconds=60))
    plan_starts(ran, "ok 0.01")
    assert ops.run_next(ran["path"])["status"] == "ok" and given(ran) == ["5.00"]


@pytest.mark.parametrize("budget, amount", [(None, "0.80"), (0.5, "0.50"), (3.0, "0.80")])
def test_the_limit_of_a_paid_key_still_holds_when_it_is_the_smaller(ran, monkeypatch, budget, amount):
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: budget)
    add(ran["project"], "m", limit_usd="0.8")
    approved_task(ran, with_limit(timeout_seconds=60))
    plan_starts(ran, "ok 0.01")
    assert ops.run_next(ran["path"])["status"] == "ok" and given(ran) == [amount]


def test_a_plan_approved_under_a_lower_amount_gets_the_ceiling_after_the_0_and_the_notice_says_so(ran):
    add(ran["project"], "m", limit_usd="0.8")
    approved_task(ran, with_limit(timeout_seconds=60))
    said = add(ran["project"], "m", limit_usd="0")["no_limit"]
    assert "Plans you have already approved keep a limit: 5.00 dollars for each task with no amount of its own." in "\n".join(said)
    plan_starts(ran, "ok 0.01")
    assert ops.run_next(ran["path"])["status"] == "ok" and given(ran) == ["5.00"]


@pytest.mark.parametrize("more, tokens", [({}, 5_000_000), ({"limit_use": 700_000}, 700_000)])
def test_with_a_price_nobody_knows_the_notice_of_the_0_names_tokens_and_no_dollars(own, more, tokens):  # noqa: F811
    said = "\n".join(add(own["project"], NEXT, price="unknown", limit_usd="0", **more)["no_limit"])
    assert f"Plans you have already approved keep a limit: {tokens} tokens for each task with no amount of its own." in said
    assert "dollars for each task" not in said


def test_taking_out_a_lower_amount_ends_no_consent_and_stops_no_routine(mine):
    path = str(mine["project"])
    add(mine["project"], "m", limit_usd="0.8")
    ops.set_model(path, "business", "m", consent=True, accept=True, channel="terminal")
    ctx = ops_core.context(path)
    ctx["store"].routine_add(ctx["conn"], name="mine", flow="single", params={}, schedule={"every": "day", "at": "08:00"}, model="m", consent=True)
    done = add(mine["project"], "m", remove=True)
    assert done["consents_cleared"] == {"agents": [], "routines": []} and done["routines_stopped"] is None
    ctx = ops_core.context(path)
    assert "consent" in agent_of(mine) and [r["consent"] for r in ctx["store"].routines_list(ctx["conn"])] == [1] and listed(mine["project"]) == {}


def test_taking_out_the_0_ends_the_consents_as_before(mine):
    add(mine["project"], "m", limit_usd="0")
    ops.set_model(str(mine["project"]), "business", "m", consent=True, accept=True, channel="terminal")
    assert add(mine["project"], "m", remove=True)["consents_cleared"]["agents"] == ["business"] and "consent" not in agent_of(mine)


# --- the plan's card and the money of a request -------------------------------------------------------------------------------------------------


def test_the_card_of_a_task_on_that_model_says_the_lower_amount(mine):
    add(mine["project"], "m", limit_usd="0.8")
    _, pending_id, path = plan_of(mine, "m")
    item = ops.pending(path, pending_id)
    assert [held["usd"] for held in item["payload"]["most"]] == [0.8] and "at most $0.8 a run" in item["body"]


@pytest.mark.parametrize("word", ["m", "auto"])
def test_the_amount_said_counts_the_lowered_one(mine, monkeypatch, word):
    monkeypatch.setattr(lab, "models", lambda: ["m"])
    add(mine["project"], "m", limit_usd="0.8")
    ctx = ops_core.context(str(mine["project"]))
    monkeypatch.setattr(ops_core, "_keys", lambda: type("Keys", (), {"found": lambda self, model: True})())
    assert ops_large.most(ctx, {"id": 1})({"model": word}) == 0.8


def test_the_card_on_auto_says_the_model_of_now_and_its_lowered_amount(mine):
    add(mine["project"], "m", limit_usd="0.8")
    _, pending_id, path = plan_of(mine, "auto")
    item = ops.pending(path, pending_id)
    [held] = item["payload"]["models"]
    assert (held["model"], held["usd"]) == ("m", 0.8)
    said = next(x for x in item["body"].split("\n") if x.startswith("Model now: m for tasks "))
    assert said.endswith(" Now: m, at most $0.8 a run for tasks 1.")
    assert plan.plan_hash(item["payload"]["tasks"]) == item["payload"]["plan_sha256"], "outside the hash"


@pytest.mark.parametrize("word, settings", [("m", "0.8"), ("auto", "0")])
def test_no_second_amount_for_a_named_model_or_with_no_limit(mine, word, settings):
    add(mine["project"], "m", limit_usd=settings)
    _, pending_id, path = plan_of(mine, word)
    item = ops.pending(path, pending_id)
    assert "Model now: m for tasks " in item["body"] and " Now: " not in item["body"] and all("usd" not in one for one in item["payload"]["models"])


def test_a_task_with_an_amount_of_its_own_has_no_amount_of_the_model_beside_it(mine):
    ctx = ops_core.context(str(mine["project"]))
    said = ops_large.models_now(ctx, {"id": 1})
    [plain] = said([{"key": "a", "skill": "demo-asks"}])
    [own_amount] = said([{"key": "a", "skill": "demo-asks", "max_cost_usd": 2}])
    assert (plain["usd"], plain["usd_tasks"]) == (CEILING, ["a"]) and "usd" not in own_amount and "usd_tasks" not in own_amount


def test_beside_a_task_with_an_amount_of_its_own_the_card_names_the_tasks_the_models_amount_is_for(ran):
    st.skill(ran["tree"], "demo-other", "docs/workbench/state.md", "docs/business/other.md")
    add(ran["project"], "m", limit_usd="0.8")
    rid, tasks = approve(ran, 0, flow=two_tasks(max_cost_usd=3), by="user")
    ctx = ops_core.context(ran["path"])
    [item] = [p for p in ctx["store"].pending_list(ctx["conn"], "all", rid) if p["kind"] == "plan"]
    assert " Now: m, at most $0.8 a run for tasks 2." in item["body"]
    plan_starts(ran, "ok 0.01", "ok 0.01")
    for key in ("one", "two"):
        assert ops.run_task(ran["path"], tasks[key]["id"])["status"] == "ok"
    assert given(ran) == ["3.00", "0.80"]


def test_each_model_of_the_auto_tasks_is_said_with_its_amount():
    payload = {"tasks": [{"key": "a"}, {"key": "b"}], "models": [{"model": "x", "tasks": ["a"], "unproven": [], "usd": 0.8, "usd_tasks": ["a"]},
                                                                 {"model": "y", "tasks": ["b"], "unproven": ["b"], "usd": 5.0, "usd_tasks": ["b"]}]}
    assert plan.models_line(payload) == ("Model now: x for tasks 1; y for tasks 2. Not yet proven on this machine: tasks 2. "
                                         "Now: x, at most $0.8 a run for tasks 1. Now: y, at most $5 a run for tasks 2.")


def test_the_money_of_a_request_counts_the_lower_amount_as_what_a_task_may_spend(money, monkeypatch):  # noqa: F811
    outside(monkeypatch, money)
    monkeypatch.setattr(other_models, "is_listed", lambda root, name: name == "m")
    real = lab.upstream_prices
    price = {"input_usd_per_mtok": 1, "output_usd_per_mtok": 1}
    monkeypatch.setattr(lab, "upstream_prices", lambda model, *more: {"m": price} if model == "m" else real(model, *more))
    add(money["project"], "m", limit_usd="0.4")
    rid, tasks = approve(money, 3.0)
    claim(money, tasks["one"])
    assert request_money.account(ops_core.context(money["path"]), rid)["used"] == 0.4
