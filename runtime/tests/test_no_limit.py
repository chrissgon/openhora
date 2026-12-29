"""Tests of a limit in money the person took away (package NO-LIMIT-1): where 0 may be written, what is never read as 0, what a run is given
and what still stops it, the consents, the plan and its hash, and the key proxy that counts without a stop. Offline: no model, no container.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_no_limit.py
"""
from __future__ import annotations

import importlib.util
import json
import sys

import pytest

import standin_tree as st
from test_changeset import tree as code_tree  # noqa: F401  (a fixture)
from test_flow_task_limits import approved_task, with_limit
from test_model_choice import agent_of, planned, tree  # noqa: F401  (a fixture)
from test_ops_flows import world  # noqa: F401  (the fixture of the flows' tests)
from test_other_models import GATE, NEXT, OWN, PAGE, ROOT, TYPED, add, boxes, go, listed, outside, own, tokens  # noqa: F401  (fixtures)
from test_ops_routines import approve as approve_routine, clock, make, routine, tick  # noqa: F401  (a fixture)
from test_task_cost_total import given, plan_starts
from test_token_budget_stop import meters

flow_files = st.load("flow_files")
lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_models = st.load("ops_models")
ops_routines = st.load("ops_routines")
ops_runs = st.load("ops_runs")
other_models = st.load("other_models")
phrases = st.load("phrases")
plan = st.load("plan")
prices = st.load("prices")


# --- who writes it, and what is never read as it ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("typed", ["0", "0.0", "0.00"])
def test_the_person_writes_zero_reads_what_it_means_and_accepts_it(own, typed):  # noqa: F811
    shown = add(own["project"], accept=False, limit_usd=typed)
    assert shown["written"] is False and listed(own["project"]) is None and "--limit-usd 0" in shown["next"]
    assert shown["limit_usd"] == 0 and shown["limit_tokens"] is None
    tries = lab.reference(OWN)["retries"] + 1
    assert shown["no_limit"] == phrases.en("NO_LIMIT_NOTICE").format(model=OWN, tries=tries, ceiling="5.00 dollars").split("\n") and len(shown["no_limit"]) == 5
    assert shown["notice"] == phrases.en("MODEL_ADD_NOTICE").format(model=OWN) and f"up to {tries} times" in shown["no_limit"][1]
    assert add(own["project"], limit_usd=typed)["accepted"] is True
    [settings] = listed(own["project"]).values()
    assert type(settings["limit_usd"]) is int and other_models.no_limit(settings)
    again = add(own["project"])
    assert again["limit_usd"] == 5 and listed(own["project"]) == {OWN: {}} and "no_limit" not in again


@pytest.mark.parametrize("typed", ["", " ", " 0", "0 ", "-0", "+0", "00", "0.", ".0", "0e0", "0x0", "0.001", "0.0000001", "1e-400", "nan", "none", "unlimited", "0,0", "٠"])
def test_nothing_else_the_person_types_is_no_limit(own, typed):  # noqa: F811
    with pytest.raises(ops.OpsError):
        add(own["project"], limit_usd=typed)
    assert listed(own["project"]) is None


@pytest.mark.parametrize("text", ["0.0", "-0.0", "1e-400", "false", "null", '""', '"0"', "0.001", "[]", "NaN"])
def test_nothing_else_in_the_file_is_no_limit(text):
    settings = {"limit_usd": json.loads(text)}
    assert not other_models.no_limit(settings)
    with pytest.raises(ValueError):
        other_models.checked(ROOT, {OWN: settings})


def test_a_missing_key_is_the_default_and_a_file_that_was_not_accepted_starts_nothing(own):  # noqa: F811
    assert not other_models.no_limit({}) and not other_models.no_limit(None)
    add(own["project"])
    path = own["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["other_models"][OWN]["limit_usd"] = 0      # somebody else writes it: a skill, a tool, a hand
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ops.OpsError):
        ops.dispatch(str(own["project"]))


def test_a_flow_file_and_another_channel_never_write_it(own):  # noqa: F811
    assert any("max_cost_usd" in p for p in flow_files.problems(with_limit(max_cost_usd=0), "weekly-scan", ROOT))
    for channel in ("page", "messaging", "mcp", "chat", None):
        with pytest.raises(ops.OpsError):
            ops.other_model(str(own["project"]), OWN, limit_usd="0", accept=True, channel=channel)
    assert listed(own["project"]) is None


def test_the_consents_end_since_they_were_given_with_a_limit(own):  # noqa: F811
    path = str(own["project"])
    add(own["project"])
    ops.set_model(path, "business", OWN, consent=True, accept=True, channel="terminal")
    ctx = ops_core.context(path)
    ctx["store"].routine_add(ctx["conn"], name="mine", flow="single", params={}, schedule={"every": "day", "at": "08:00"}, model=OWN, consent=True)
    done = add(own["project"], limit_usd="0")
    assert done["consents_cleared"] is True and "consent" not in agent_of(own) and "mine" in done["routines_stopped"]
    ctx = ops_core.context(path)
    assert [r["consent"] for r in ctx["store"].routines_list(ctx["conn"])] == [0]
    ops.set_model(path, "business", OWN, consent=True, accept=True, channel="terminal")
    assert add(own["project"], limit_usd="0", limit_use=500_000)["consents_cleared"] is False and "consent" in agent_of(own)


# --- a run ---------------------------------------------------------------------------------------------------------------------------------


def test_a_run_has_no_amount_and_no_count_of_tokens_in_its_place(world, boxes, monkeypatch):  # noqa: F811
    meters(monkeypatch, {**tokens(400_000_000), "usd": 900.0}, {**tokens(1000), "usd": 0.1})      # far over every limit that could be left
    out = go(world, "early 900.00", "ok 0.01", settings={"limit_usd": "0"})
    assert out["status"] == "ok" and given(world) == ["none", "none"]
    for box in boxes:
        assert box["money"]["usd"] == 1e9 and box["money"]["tokens"] == 10**15 and box["money"]["prices"][OWN]["output_usd_per_mtok"] == 20


@pytest.mark.parametrize("price", [{"price": TYPED, "price_source": PAGE}, {"price": "unknown"}])
def test_neither_stop_in_tokens_comes_back_beside_a_typed_or_an_unknown_price(world, boxes, price):  # noqa: F811
    assert go(world, "ok 0.01", model=NEXT, settings={"limit_usd": "0", **price})["status"] == "ok" and given(world) == ["none"]
    [box] = boxes
    assert (box["tokens"] if price["price"] == "unknown" else box["money"]["tokens"]) == 10**15
    assert (box["money"] is None) is (price["price"] == "unknown")


def test_with_no_price_the_notice_says_that_dollars_cannot_be_shown(own):  # noqa: F811
    with pytest.raises(ops.OpsError):      # an unknown price is not "no limit", and 0 is not a price
        add(own["project"], NEXT, limit_usd="0")
    bare = add(own["project"], NEXT, price="unknown", limit_usd="0")
    assert bare["no_limit"][-1] == phrases.en("NO_LIMIT_NO_PRICE") and len(bare["no_limit"]) == 6 and (bare["limit_usd"], bare["limit_tokens"]) == (0, None)
    assert add(own["project"], NEXT, price="unknown")["limit_tokens"] == 5_000_000


@pytest.mark.parametrize("price", [{}, {"price": "unknown"}])
def test_the_persons_own_limit_in_tokens_stays_for_all_the_starts(world, boxes, monkeypatch, price):  # noqa: F811
    meters(monkeypatch, tokens(300_000), tokens(1000))
    model = NEXT if price else OWN
    assert go(world, "early 9.99", "ok 0.01", model=model, settings={"limit_usd": "0", "limit_use": 700_000, **price})["status"] == "ok"
    assert [b["tokens"] if price else b["money"]["tokens"] for b in boxes] == [700_000, 400_000]


def test_the_time_limit_and_the_amount_a_task_names_stay(world, boxes, monkeypatch):  # noqa: F811
    seen, real = [], lab.run_skill
    monkeypatch.setattr(lab, "run_skill", lambda *a, **k: (seen.append(k), real(*a, **k))[1])
    assert go(world, "ok 0.01", settings={"limit_usd": "0"}, timeout_seconds=60, max_cost_usd=2)["status"] == "ok"
    assert given(world) == ["2.00"] and seen[0]["timeout"] == 60 and "no_limit" not in seen[0] and boxes[0]["money"]["usd"] == 2.0


@pytest.mark.parametrize("budget", [0.5, 3.0])
def test_a_paid_key_keeps_its_own_limit(world, boxes, monkeypatch, budget):  # noqa: F811
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: budget)
    assert go(world, "ok 0.01", settings={"limit_usd": "0"})["status"] == "ok" and given(world) == [f"{budget:.2f}"]


def test_on_a_metered_credential_that_limit_is_half_a_dollar_unless_the_person_wrote_another(own):  # noqa: F811
    ctx = ops_core.context(str(own["project"]))
    assert ops_runs._budget(ctx, None, {"billing": "metered", "model": OWN}, None) == ops_runs.PER_RUN_USD == 0.5
    ctx["cfg"]["raw"]["max_cost_usd_per_run"] = 40
    assert ops_runs._budget(ctx, None, {"billing": "metered", "model": OWN}, None) == 40


@pytest.mark.parametrize("more", [{"other": {}}, {"other": {"limit_usd": 0}}, {"other": {}, "no_limit": True}, {"no_limit": True},
                                  {"other": {"limit_usd": 0}, "no_limit": True, "max_cost": 5.0}, {"other": {"limit_usd": 0.0}, "no_limit": True}])
def test_the_lab_facade_reads_a_missing_amount_as_an_error_never_as_no_limit(world, boxes, tmp_path, more):  # noqa: F811
    with pytest.raises(lab.LabError) as refused:
        lab.run_skill("demo-writes", "Write.", [], str(tmp_path / "run"), model=OWN, **more)
    assert refused.value.kind == "config" and boxes == []


# --- the plan ------------------------------------------------------------------------------------------------------------------------------


def plan_of(own, model):  # noqa: F811
    path = str(own["project"])
    asked = ops.request(path, "Invented request.", model=model)
    ops.route(path, asked["request"], flow="single")
    return ops_core.context(path), [p for p in ops.status(path)["pending"] if p["kind"] == "plan"][-1]["id"], path


def test_the_plan_says_it_and_its_hash_covers_it(own):  # noqa: F811
    seen = {}
    for limit in ("8", "0"):
        add(own["project"], limit_usd=limit)
        ctx, pending_id, path = plan_of(own, OWN)
        seen[limit] = ops.pending(path, pending_id)
    said = phrases.en("PLAN_NO_LIMIT").format(model=OWN)
    assert said in seen["0"]["body"] and said not in seen["8"]["body"]
    tasks = seen["0"]["payload"]["tasks"]
    assert [t["no_money_limit"] for t in tasks if t.get("skill")] and all("no_money_limit" not in t for t in seen["8"]["payload"]["tasks"])
    assert plan.plan_hash(tasks) == seen["0"]["payload"]["plan_sha256"] != seen["8"]["payload"]["plan_sha256"]
    assert ops.approve(path, seen["0"]["id"], seen["0"]["payload"]["plan_sha256"], channel="terminal")


def test_a_plan_on_another_model_says_nothing_and_keeps_its_hash(own):  # noqa: F811
    _, before, path = plan_of(own, "m")
    first = ops.pending(path, before)["payload"]["plan_sha256"]
    add(own["project"], limit_usd="0")
    _, after, _ = plan_of(own, "m")
    assert ops.pending(path, after)["payload"]["plan_sha256"] == first and "No limit in money" not in ops.pending(path, after)["body"]


# --- the key proxy, as it is merged ----------------------------------------------------------------------------------------------------------


def test_the_key_proxy_counts_and_never_stops_at_what_no_limit_gives_it(monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)      # a cache folder in evals/container/ would change the image's hash
    spec = importlib.util.spec_from_file_location("nl_keyproxy", st.REPO / "evals" / "container" / "keyproxy" / "keyproxy.py")
    keyproxy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(keyproxy)
    price = {f"{k}_usd_per_mtok": 1000 for k in other_models.KINDS}
    meter = keyproxy.MoneyMeter(None, "run", OWN, lab.COUNT_ONLY["tokens"], usd=lab.COUNT_ONLY["usd"], prices={OWN: price})
    for _answer in range(50):
        ticket = meter.admit(1000, "/v1/messages", OWN, most=(200_000, 64_000, ()))
        assert ticket, "never turned away"
        meter.add({**dict.fromkeys(keyproxy.KINDS, 0), "input": 200_000}, ticket)
        meter.release(1000, ticket)
    kept = meter.snapshot()
    assert kept["usd"] == pytest.approx(10_000) and kept["limit_usd_reached"] is False and sum(kept["refused"].values()) == 0


# --- a model the workbench lists ---------------------------------------------------------------------------------------------------------------


def on_a_listed_model(monkeypatch):
    monkeypatch.setattr(other_models, "is_listed", lambda root, name: name in ("m", "short"))
    real, price = lab.upstream_prices, prices.load()["models"][OWN]
    monkeypatch.setattr(lab, "upstream_prices", lambda model, *more: {"m": price} if model == "m" else real(model, *more))


def test_a_listed_model_takes_zero_and_nothing_else(own, monkeypatch):  # noqa: F811
    on_a_listed_model(monkeypatch)
    for more in ({}, {"limit_usd": "8"}, {"limit_usd": "0", "web": True}, {"limit_usd": "0", "limit_use": 700_000}, {"price": "unknown", "limit_usd": "0"}):
        with pytest.raises(ops.OpsError):
            add(own["project"], "m", **more)
    with monkeypatch.context() as none, pytest.raises(ops.OpsError, match="do not know the price"):      # what it spends could not be counted
        none.setattr(lab, "upstream_prices", lambda *a: None)
        add(own["project"], "m", limit_usd="0")
    done = add(own["project"], "m", limit_usd="0")
    assert listed(own["project"]) == {"m": {"limit_usd": 0}} and done["notice"] is None and len(done["no_limit"]) == 5
    assert add(own["project"], "m", remove=True)["accepted"] is True and listed(own["project"]) == {}


def test_the_plan_says_it_of_a_listed_model_named_or_chosen_by_auto(own, monkeypatch):  # noqa: F811
    on_a_listed_model(monkeypatch)
    add(own["project"], "m", limit_usd="0")
    for word in ("m", "auto", None):
        _, pending_id, path = plan_of(own, word)
        item = ops.pending(path, pending_id)
        assert phrases.en("PLAN_NO_LIMIT").format(model="m") in item["body"], word
        assert {t.get("no_money_limit") for t in item["payload"]["tasks"] if t.get("skill")} == {"m"}
    _, pending_id, path = plan_of(own, "fm")      # another listed model keeps its limit
    assert "No limit in money" not in ops.pending(path, pending_id)["body"]


@pytest.mark.parametrize("named", ["m", None])
def test_the_run_of_a_listed_model_counts_without_a_stop_also_when_auto_chose_it(world, monkeypatch, named):  # noqa: F811
    outside(monkeypatch, world)
    on_a_listed_model(monkeypatch)
    known = lab.reference
    monkeypatch.setattr(lab, "reference", lambda model=None: {**known(model), "task_ceiling_usd": 5.0})
    seen, kit = [], lab.load()
    real = kit.run_failure
    monkeypatch.setattr(kit, "run_failure", lambda *a, **k: (seen.append(k["box"].get("money")), real(*a, **k))[1])
    add(world["project"], "m", limit_usd="0")
    approved_task(world, with_limit(timeout_seconds=60))
    plan_starts(world, "ok 0.01")
    assert ops.run_next(world["path"], **({"model": named} if named else {}))["status"] == "ok" and given(world) == ["none"]
    assert seen[0]["usd"] == 1e9


def test_nothing_but_the_limit_in_money_is_taken_for_a_listed_model_whatever_its_id_looks_like(own, monkeypatch):  # noqa: F811
    listed_now = json.loads((st.REPO / "evals" / "eval-gate.json").read_text(encoding="utf-8"))["models"]
    others = [name for name in listed_now if not other_models.takes(ROOT, name)]
    for name in others:
        assert other_models.checked(ROOT, {name: {"limit_usd": 0}})
        for settings in ({}, {"limit_usd": 0.001}, {"limit_usd": 0, "web": True}):
            with pytest.raises(ValueError):
                other_models.checked(ROOT, {name: settings})
    assert others
    monkeypatch.setitem(GATE, OWN, {**GATE["m"]})      # an id of the form a person can add, listed by now
    monkeypatch.setattr(lab, "resolve_model", lambda model=None: model or "m")
    for more in ({}, {"limit_usd": "0", "web": True}):
        with pytest.raises(ops.OpsError, match="only its limit in money"):
            add(own["project"], OWN, **more)


# --- what the person approved before the 0 ------------------------------------------------------------------------------------------------------


def zero(world, monkeypatch, model="m"):  # noqa: F811
    """The person writes 0 for the listed model of the stand-in tree."""
    outside(monkeypatch, world)
    on_a_listed_model(monkeypatch)
    known = lab.reference
    monkeypatch.setattr(lab, "reference", lambda name=None: {**known(name), "task_ceiling_usd": 5.0})
    return lambda: add(world["project"], model, limit_usd="0")


def test_a_routine_approved_before_the_zero_stops_and_asks_and_one_approved_with_it_runs_with_no_limit(world, clock, monkeypatch):  # noqa: F811
    write = zero(world, monkeypatch)
    made = make(world)
    approve_routine(world, made["id"])
    assert "no_money_limit" not in made["content"], "nothing moves in a hash with no 0"
    write()
    [asked] = tick(world, clock.to(minutes=61))
    assert asked["status"] == "asked" and "the limit in money of its model" in asked["reason"] and routine(world, made["id"])["state"] == "stopped"
    shown = ops.routine_approve(world["path"], made["id"])
    line = phrases.en("NO_LIMIT_CONSENT").format(model="m")
    assert shown["approve"]["no_limit"] == line and "On a paid key" in line and "no_limit" not in made["approve"]
    assert shown["content"]["no_money_limit"] is True and shown["approve"]["sha256"] != made["sha256"]
    approve_routine(world, made["id"])
    [fired] = tick(world, clock.to(days=1, minutes=61))
    assert fired["status"] == "created"
    ctx = ops_core.context(world["path"])
    task = next(t for t in ctx["store"].tasks_list(ctx["conn"], fired["request"]) if t["parent_id"])
    assert ops_models.unlimited(ctx, task, "m")
    record = routine(world, made["id"])
    for changed in ({"approved_content": {}}, {"approved_content": None}, {"approved_at": None}, {"approved_at": "9999-01-01T00:00:00Z"}):
        monkeypatch.setattr(ctx["store"], "routine_of_request", lambda conn, request: {"routine": {**record, **changed}, "fire": {"fired_at": record["approved_at"]}})
        assert ops_models.unlimited(ctx, task, "m") is None
    monkeypatch.setattr(ctx["store"], "routine_of_request", lambda conn, request: {"routine": record, "fire": {"fired_at": record["approved_at"]}})
    assert ops_models.unlimited(ctx, task, "m")


TASKS = [{"key": "a", "skill": "demo-writes"}, {"key": "b", "skill": "demo-writes", "max_cost_usd": 2}, {"key": "c", "step": "fetch"}]      # one task with no amount is enough


def test_a_routine_whose_every_task_has_an_amount_of_its_own_says_nothing_and_asks_nothing_again(world, clock, monkeypatch):  # noqa: F811
    write = zero(world, monkeypatch)
    flow = with_limit(max_cost_usd=2)
    folder = world["project"] / "docs" / "workbench" / "flows"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{flow['flow']}.json").write_text(json.dumps(flow), encoding="utf-8")
    params = [f"{name}=dental" for name in flow.get("params") or {}]
    made = make(world, flow=flow["flow"], params=params)
    approve_routine(world, made["id"])
    write()
    ctx = ops_core.context(world["path"])
    assert ops_routines._no_money_limit(ctx, "m", TASKS) == ["m"] and ops_routines._no_money_limit(ctx, "m", TASKS[1:]) == []
    shown = ops.routines_read(world["path"], made["id"])
    assert "no_money_limit" not in shown["content"] and shown["sha256"] == made["sha256"] and shown["current"] is True
    [fired] = tick(world, clock.to(minutes=61))
    assert fired["status"] == "created", fired


def test_a_routine_on_auto_needs_it_too_when_a_listed_model_has_no_limit(own, monkeypatch):  # noqa: F811
    on_a_listed_model(monkeypatch)
    ctx = ops_core.context(str(own["project"]))
    assert not ops_routines._no_money_limit(ctx, "auto", TASKS)
    add(own["project"], limit_usd="0")
    assert not ops_routines._no_money_limit(ops_core.context(str(own["project"])), "auto", TASKS), "auto never takes a model the person added"
    add(own["project"], "m", limit_usd="0")
    ctx = ops_core.context(str(own["project"]))
    assert ops_routines._no_money_limit(ctx, "auto", TASKS) == ops_routines._no_money_limit(ctx, "m", TASKS) == ["m"] and not ops_routines._no_money_limit(ctx, "fm", TASKS)


def planned_run(world, monkeypatch, before: bool, by_hand: bool):  # noqa: F811
    """A plan approved before or after the 0, on the model its request names; then its first task runs."""
    write = zero(world, monkeypatch)
    if not before:
        write()
    asked = ops.request(world["path"], "Invented request.", model="m")["request"]
    pending_id = ops.route(world["path"], asked, flow="demo")["pending_id"]
    ops.approve(world["path"], pending_id, ops.pending(world["path"], pending_id)["payload"]["plan_sha256"])
    if before:
        write()
    plan_starts(world, "ok 0.01")
    ops.run_next(world["path"], **({"model": "m"} if by_hand else {}))
    return given(world)


@pytest.mark.parametrize("before, by_hand, amount", [(True, False, "5.00"), (False, False, "none"), (True, True, "none")])
def test_a_plan_approved_before_the_zero_keeps_its_limit_unless_the_person_starts_the_run_and_names_the_model(world, monkeypatch, before, by_hand, amount):  # noqa: F811
    assert planned_run(world, monkeypatch, before, by_hand) == [amount]


CODE = plan.CODE_WRITERS[0]


@pytest.mark.parametrize("cards, task, free", [
    ([], {"key": "a"}, True),                                                                        # a flow started at once: there is no card
    ([("plan", "approved", [{"key": "a"}])], {"key": "a"}, False),
    ([("plan", "approved", [{"key": "a", "no_money_limit": "m"}])], {"key": "a"}, True),
    ([("plan", "approved", [{"key": "a", "no_money_limit": "other"}])], {"key": "a"}, False),          # said of another model
    ([("plan", "cancelled", [{"key": "a", "no_money_limit": "m"}]), ("plan", "approved", [{"key": "a"}])], {"key": "a"}, False),
    ([("plan", "approved", [{"key": "a", "no_money_limit": "m"}]), ("acceptance", "accepted", [{"key": "b"}])], {"key": "b"}, False),      # a later card has its own word
    ([("plan", "approved", [{"key": "a"}]), ("acceptance", "accepted", [{"key": "b", "no_money_limit": "m"}])], {"key": "b"}, True),
    ([("plan", "approved", [{"key": "a", "no_money_limit": "m"}]), ("plan", "approved", [{"key": "a"}])], {"key": "a"}, False),      # the newest card
    ([("plan", "approved", [{"key": "a", "no_money_limit": "m"}])], {"key": "c"}, False),               # added with no card of its own
    ([("plan", "approved", [{"key": "w", "skill": CODE, "no_money_limit": "m"}, {"key": "r"}])], {"key": "r-repair-1", "skill": plan.REPAIR_SKILL}, True),
    ([("plan", "approved", [{"key": "w", "skill": CODE}, {"key": "r", "no_money_limit": "m"}])], {"key": "r-repair-1", "skill": plan.REPAIR_SKILL}, False)])
def test_a_task_is_held_to_the_card_that_added_it(own, monkeypatch, cards, task, free):  # noqa: F811
    on_a_listed_model(monkeypatch)
    add(own["project"], "m", limit_usd="0")
    ctx = ops_core.context(str(own["project"]))
    rows = [{"kind": k, "resolution": r, "payload": {"tasks": tasks}} for k, r, tasks in cards] + [{"kind": "acceptance", "resolution": "accepted", "payload": {"what": "deliveries"}}]
    monkeypatch.setattr(ctx["store"], "pending_list", lambda conn, status=None, task_id=None: rows)
    monkeypatch.setattr(ctx["store"], "routine_of_request", lambda conn, request: None)
    task = {"parent_id": 9, "skill": "demo-writes", **task}
    assert (ops_models.unlimited(ctx, task, "m") is not None) is free
    assert ops_models.unlimited(ctx, task, "m", "auto") == ops_models.unlimited(ctx, task, "m") and ops_models.unlimited(ctx, task, "m", "m")
    assert ops_models.unlimited(ctx, task, "fm", "fm") is None

    def broken(*a, **k):
        raise ctx["store"].StoreError("the store cannot say", 1)
    monkeypatch.setattr(ctx["store"], "routine_of_request", broken)
    with pytest.raises(ops_core.OpsError):
        ops_models.unlimited(ctx, task, "m")


# --- the account's limit, met again and again -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("starts, begun, paused", [(["limit 9.00"] * 8, 3, 3), (["adapter 9.00", "limit 9.00", "limit 9.00", "ok 0.01"], 3, 2),
                                                   (["limit 9.00", "adapter 9.00", "early 9.00", "ok 0.01"], 3, 1)])
def test_a_start_that_met_the_accounts_limit_counts_as_a_try(world, boxes, starts, begun, paused):  # noqa: F811
    out = go(world, *starts, settings={"limit_usd": "0"})
    assert out["status"] == "failed" and given(world) == ["none"] * begun
    assert f"started {begun} times" in out["failure"]["reason"] and f"limit of the account ended {paused} of them" in out["failure"]["reason"]
    assert "spending limit" not in out["failure"]["reason"]


@pytest.mark.parametrize("more", [{}, {"limit_use": 700_000}])
def test_a_pause_that_leaves_a_try_goes_on(world, boxes, monkeypatch, more):  # noqa: F811
    meters(monkeypatch, tokens(1000), tokens(1000), tokens(1000))
    assert go(world, "limit 9.00", "limit 9.00", "ok 0.01", settings={"limit_usd": "0", **more})["status"] == "ok" and given(world) == ["none"] * 3


def test_with_a_limit_a_pause_is_not_a_try_as_before(world, boxes):  # noqa: F811
    assert go(world, *["limit 0.10"] * 4, "ok 0.01")["status"] == "ok" and len(given(world)) == 5


# --- what is said ---------------------------------------------------------------------------------------------------------------------------------


def test_the_consent_of_an_agent_says_it_before_and_after(own):  # noqa: F811
    path, line = str(own["project"]), phrases.en("NO_LIMIT_CONSENT").format(model=OWN)
    for limit, said in (("8", False), ("0", True)):
        add(own["project"], limit_usd=limit)
        with pytest.raises(ops.OpsError) as refused:
            ops.set_model(path, "business", OWN, channel="terminal")
        assert (line in str(refused.value)) is said
    assert ops.set_model(path, "business", OWN, consent=True, accept=True, channel="terminal")["no_limit"] == line


def test_the_page_is_given_the_line_with_the_choice_that_needs_the_consent_apart_from_the_warning(own):  # noqa: F811
    path, line = str(own["project"]), phrases.en("NO_LIMIT_CONSENT").format(model=OWN)
    for limit in ("8", "0"):
        add(own["project"], limit_usd=limit)
        answer = ops.agents(path)
        [agent] = answer["agents"]
        rows = {c["model"]: c for c in agent["model_commands"]}
        assert rows[OWN]["consent"] is True and rows[OWN].get("no_limit") == (line if limit == "0" else None)
        assert not any("no_limit" in row for model, row in rows.items() if model != OWN)
        assert agent["consent_warning"] == answer["consent_warning"] and line not in agent["consent_warning"], "the hash the page sends is of the warning alone"


def test_the_answer_gives_the_time_of_each_try_as_data(own):  # noqa: F811
    asked = lab.reference(OWN)
    assert add(own["project"], accept=False, limit_usd="0")["time_limit"] == {"seconds_each_try": asked["timeout_seconds"], "tries": asked["retries"] + 1}
    assert "time_limit" not in add(own["project"], accept=False)


def test_a_task_with_an_amount_of_its_own_carries_no_mark_and_its_plan_does_not_contradict_itself(own):  # noqa: F811
    add(own["project"], limit_usd="0")
    ctx = ops_core.context(str(own["project"]))
    tasks = ops_models.mark_no_limit(ctx, {"id": 0}, [{"key": "a", "skill": "demo-writes", "model": OWN, "max_cost_usd": 2}, {"key": "b", "skill": "demo-writes", "model": OWN}])
    assert "no_money_limit" not in tasks[0] and tasks[1]["no_money_limit"] == OWN and not plan.no_limit_line(tasks[:1])
