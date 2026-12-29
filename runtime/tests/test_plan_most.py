"""What the plan card says a task may use at most (package REAL-JOB-2): the dollars and the seconds of its run's own limits, once,
on the stored card, on the page and in a conversation. Offline: the stand-in tree of test_large_plan.py; no model call.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_plan_most.py
"""
from __future__ import annotations

import json
import shutil

import pytest

import standin_tree as st
from interface_kit import needs_node, run_plates_node as run_node
from test_large_plan import READ, models, planned, read_as
from test_large_plan import tree as large_tree  # noqa: F401  (the fixture)
from test_plan_levels import tree as levels_tree  # noqa: F401  (the fixture it builds on)

lab, ops, core, ops_large, ops_say, phrases, plan = (st.load(name) for name in ("lab", "ops", "ops_core", "ops_large", "ops_say", "phrases", "plan"))
CEILINGS = {"m": 5.0, "fm": 2.0}
LIMITS = {"max_running": 3, "timeout_seconds": 1800, "retries": 2}


def task(key: str, **fields) -> dict:
    return {"key": key, "title": key.capitalize(), "skill": "demo-" + key, "text": "x", "depends_on": [], "milestone": False, "web": False, **fields}


def built(tasks: list, most=None) -> dict:
    return plan.build({"id": 1, "title": "x", "text": "x"}, tasks, None, "named", LIMITS, [], flow="demo", deliveries=[], most=most)


def line(body: str, start: str) -> str:
    return next(x for x in body.split("\n") if x.startswith(start))


@pytest.fixture
def tree(large_tree, monkeypatch):  # noqa: F811
    real = lab.reference
    monkeypatch.setattr(lab, "reference", lambda model=None: {**real(model), "task_ceiling_usd": CEILINGS.get(real(model)["model"])})
    monkeypatch.setattr(core, "_model_billing", lambda *a, **k: "subscription")
    return large_tree


# --- the text of the plan -----------------------------------------------------------------------------------------------


def test_each_task_has_one_time_and_one_amount_and_equal_ones_are_said_together():
    made = built([task("work", timeout_seconds=3600), task("read"), task("pull"), {**task("save"), "skill": None, "step": "export", "args": {}}], most=lambda t: 5.0)
    assert made["payload"]["most"] == [{"tasks": ["work"], "usd": 5.0, "seconds": 3600}, {"tasks": ["read", "pull"], "usd": 5.0, "seconds": 1800}]
    assert line(made["body"], "Limits of a task: ") == ("Limits of a task: Work: at most $5 a run, new tries included, at most 3600 s a run; "
                                                        "Read, Pull: at most $5 a run, new tries included, at most 1800 s a run.")
    assert line(made["body"], "Up to 3") == "Up to 3 tasks at a time; each run retried at most 2 times. At least 3 runs.", "no second time beside the first"


def test_with_no_amount_and_no_time_of_its_own_the_one_time_of_every_run_is_said_as_before():
    made = built([task("work"), task("read")], most=lambda t: None)
    assert "most" not in made["payload"] and "Limits of a task" not in made["body"]
    assert line(made["body"], "Up to 3") == "Up to 3 tasks at a time; each run at most 1800 s, retried at most 2 times. At least 2 runs."


def test_the_estimate_names_no_document_of_the_workbench():
    assert line(built([task("work")])["body"], "Estimate: ") == "Estimate: 2 runs (2 runs per task)."


# --- the amount is the one the run is given ---------------------------------------------------------------------------------


def test_a_large_change_says_the_limit_of_the_model_that_will_do_it(tree, monkeypatch):
    read_as(monkeypatch, **READ, level_why="many files")
    item = planned(tree)
    assert set(models(item)) == {"m"} and [held["usd"] for held in item["payload"]["most"]] == [5.0]
    assert "at most $5 a run, new tries included" in line(item["body"], "Limits of a task: ")
    assert plan.plan_hash(item["payload"]["tasks"]) == item["payload"]["plan_sha256"]


@pytest.mark.parametrize("ceilings, billing, key, usd", [
    ({"m": 5.0, "fm": 2.0}, "subscription", True, 5.0),      # any of the two may do it
    ({"m": 5.0, "fm": 2.0}, "subscription", False, 2.0),     # only one can
    ({"m": 5.0, "fm": 2.0}, "metered", True, 0.5),           # the limit of a run on a paid key is smaller
    ({"m": 5.0}, "subscription", True, None)])               # one has no limit: no amount is true
def test_a_task_that_names_no_model_says_the_greatest_limit_it_can_get(tree, monkeypatch, ceilings, billing, key, usd):
    monkeypatch.setitem(CEILINGS, "fm", ceilings.get("fm"))
    monkeypatch.setattr(core, "_model_billing", lambda *a, **k: billing)
    if not key:
        monkeypatch.delenv("M_KEY")
    read_as(monkeypatch, level="standard", level_by="read", security=False, level_why="one place")
    item = planned(tree)
    assert set(models(item)) == {None}
    assert [held["usd"] for held in item["payload"].get("most") or [{"usd": None}]] == [usd]


@pytest.mark.parametrize("language, said", [("en", "Each run of a task can use at most 5.00 USD."), ("pt-BR", "Cada execução de uma tarefa pode usar no máximo US$ 5,00.")])      # validate: allow english-only -- the Portuguese sentence the person reads
def test_a_conversation_says_it_in_the_persons_language(tree, monkeypatch, language, said):
    read_as(monkeypatch, **READ, level_why="many files")
    monkeypatch.setattr(ops_say, "_planning_may_start", lambda ctx: (True, ""))
    with phrases.scope(language):
        out = ops.say(str(tree["project"]), "Tell me which market to go after first.")
    assert said in out["reply"].split("\n"), out["reply"]


OURS = "added-model"


@pytest.mark.parametrize("settings, usd", [({"limit_usd": 3}, 3.0), ({}, 5.0), ({"limit_usd": 0}, 5.0), ({"price": "unknown"}, None), ({"price": "unknown", "limit_usd": 3}, None)])
def test_a_model_the_person_added_says_the_limit_the_person_wrote(tree, monkeypatch, settings, usd):
    """The run takes it from the same settings (runtime/ops_task_run.py): a 0 the plan does not mark keeps the limit, as its run does; a price nobody knows says no amount."""
    real = lab.reference
    monkeypatch.setattr(lab, "reference", lambda model=None: {"model": OURS, "adapter": "h", "outside": True, "task_ceiling_usd": 5.0} if model == OURS else real(model))
    ctx = core.context(str(tree["project"]))
    ctx["cfg"]["other_models"] = {OURS: settings}
    said = ops_large.most(ctx, {"id": 1})
    assert said({"model": OURS}) == usd and said({"model": "m"}) == 5.0


@pytest.mark.parametrize("model", [OURS, "m"])
@pytest.mark.parametrize("task_usd, billing, usd", [(2, "subscription", 2), (None, "metered", 0.5), (2, "metered", 0.5), (None, "subscription", None)])
def test_a_limit_taken_away_leaves_the_tasks_own_amount_and_the_limit_of_a_paid_key(tree, monkeypatch, model, task_usd, billing, usd):
    real = lab.reference
    monkeypatch.setattr(lab, "reference", lambda model=None: {"model": OURS, "adapter": "h", "outside": True, "task_ceiling_usd": 5.0} if model == OURS else real(model))
    monkeypatch.setattr(core, "_model_billing", lambda *a, **k: billing)
    ctx = core.context(str(tree["project"]))
    ctx["cfg"]["other_models"] = {model: {"limit_usd": 0}}
    assert ops_large.most(ctx, {"id": 1})({"model": model, "max_cost_usd": task_usd, "no_money_limit": model}) == usd


def test_a_plan_on_a_model_with_no_limit_says_that_and_no_amount(tree, monkeypatch):
    """The two lines of one card: the mark of the plan (ops_models.mark_no_limit) takes the amount away, and the plan says there is none."""
    real = core.context

    def context(*args, **kwargs):
        ctx = real(*args, **kwargs)
        ctx["cfg"]["other_models"] = {"m": {"limit_usd": 0}}
        return ctx

    monkeypatch.setattr(core, "context", context)
    read_as(monkeypatch, **READ)
    card = planned(tree)
    payload = card["payload"]
    assert {t.get("no_money_limit") for t in payload["tasks"] if t.get("skill")} == {"m"}
    assert not any(held["usd"] for held in payload.get("most") or [])
    assert "No limit in money on m" in card["body"] and "at most $" not in card["body"]


# --- the money with no key, and the model of each task (the plan says its money and its model) ------------------------------


NO_KEY = "No key for a model was found. Add one before the first task runs."


def no_key(monkeypatch) -> None:
    for name in ("M_KEY", "FM_KEY"):
        monkeypatch.delenv(name)


@pytest.mark.parametrize("own, usd", [(1.5, 1.5), (None, None)])
def test_with_no_key_there_is_no_model_and_the_tasks_own_amount_holds(tree, monkeypatch, own, usd):
    no_key(monkeypatch)
    assert ops_large.most(core.context(str(tree["project"])), {"id": 1})({"max_cost_usd": own}) == usd


def test_the_plan_says_the_model_of_each_task_and_the_ones_not_proven_here(tree, monkeypatch):
    read_as(monkeypatch, **READ)
    item = planned(tree)
    held = item["payload"]["models"]
    assert [(one["model"], one["tasks"]) for one in held] == [("m", ["a", "b", "c"])]
    said = line(item["body"], "Model now: ")
    assert said.startswith("Model now: m for tasks 1, 2, 3.")
    assert ("Not yet proven on this machine: tasks" in said) is bool(held[0]["unproven"])
    assert item["payload"]["plan_sha256"] == plan.plan_hash(item["payload"]["tasks"]), "the line is outside the hash"
    monkeypatch.setattr(ops_large, "models_now", lambda *a: None)
    bare = planned(tree)
    assert "models" not in bare["payload"] and bare["payload"]["plan_sha256"] == item["payload"]["plan_sha256"]


def test_where_nothing_is_proven_the_line_names_the_tasks(tree, monkeypatch):
    monkeypatch.setattr(lab, "image", lambda: {"name": "standin", "digest": "sha256:" + "6" * 64, "platform": "linux/amd64"})
    read_as(monkeypatch, level="standard", level_by="read", security=False, level_why="one place")
    item = planned(tree)
    assert line(item["body"], "Model now: ") == "Model now: fm for tasks 1, 2. Not yet proven on this machine: tasks 1, 2. Now: fm, at most $2 a run for tasks 1, 2."


def test_two_models_are_said_apart_and_only_the_unproven_tasks_are_named():
    payload = {"tasks": [{"key": "a"}, {"key": "b"}, {"key": "c"}], "models": [{"model": "x", "tasks": ["a", "c"], "unproven": []},
                                                                               {"model": "y", "tasks": ["b"], "unproven": ["b"]}]}
    assert plan.models_line(payload) == "Model now: x for tasks 1, 3; y for tasks 2. Not yet proven on this machine: tasks 2."
    payload["models"][1]["unproven"] = []
    assert plan.models_line(payload) == "Model now: x for tasks 1, 3; y for tasks 2."


def named(tree) -> dict:
    """The plan of a flow the person names: no run of the router, so it needs no key."""
    path = str(tree["project"])
    out = ops.route(path, ops.request(path, "Invented.", title="Invented request")["request"], flow="demo")
    return ops.pending(path, out["pending_id"])


def test_a_task_whose_model_has_no_key_is_not_named_beside_tasks_with_one(tree, monkeypatch):
    real = ops_large.ops_models.route

    def route(ctx, skill, meta, keys, task=None, **kwargs):
        routing = real(ctx, skill, meta, keys, task, **kwargs)
        return dict(routing, key_missing=True) if task["key"] == "b" else routing

    monkeypatch.setattr(ops_large.ops_models, "route", route)
    item = named(tree)
    said = line(item["body"], "Model now: ")
    assert " for tasks 1, 3." in said and "tasks 2." not in said.split(" No key was found")[0]
    assert line(item["body"], "Model now: ").endswith(" No key was found for the model of tasks 2.") and NO_KEY not in item["body"]
    assert [(one["model"] is None, one["tasks"]) for one in item["payload"]["models"]] == [(False, ["a", "c"]), (True, ["b"])]
    assert item["payload"]["plan_sha256"] == plan.plan_hash(item["payload"]["tasks"]), "the line is outside the hash"


def test_a_default_model_with_no_key_beside_another_models_key_names_the_tasks(tree, monkeypatch):
    path = tree["project"] / "docs" / "workbench" / "runtime.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "default_model": "fm"}), encoding="utf-8")
    ops.accept_config(str(tree["project"]), ops.project_config.load(str(tree["project"]))["sha256"])
    monkeypatch.delenv("FM_KEY")
    item = named(tree)
    assert "No key was found for the model of tasks 1, 2, 3." in item["body"].split("\n") and NO_KEY not in item["body"] and "Model now:" not in item["body"]
    assert [(one["model"], one["own"]) for one in item["payload"]["models"]] == [(None, True)]


@pytest.mark.parametrize("keyed, said", [("added-model", [{"model": None, "tasks": ["a"], "unproven": [], "own": True}]), (None, [{"model": None, "tasks": ["a"], "unproven": []}])])
def test_the_key_of_a_model_the_project_added_counts(tree, monkeypatch, keyed, said):
    class Keys:
        def found(self, model):
            return model == keyed

    monkeypatch.setattr(core, "_keys", Keys)
    monkeypatch.setattr(ops_large.ops_models, "route", lambda *a, **k: {"model": "x", "key_missing": True, "proven": False})
    ctx = core.context(str(tree["project"]))
    ctx["cfg"]["other_models"] = {OURS: {}}
    assert ops_large.models_now(ctx, {"id": 1})([{"key": "a", "skill": "demo-asks"}]) == said


@pytest.mark.parametrize("error", [KeyError, TypeError, ValueError])
def test_any_error_of_the_route_leaves_the_line_out_and_is_told_by_type_and_place(tree, monkeypatch, capsys, error):
    def broken(*a, **k):
        raise error("a private word")

    monkeypatch.setattr(ops_large.ops_models, "route", broken)
    assert ops_large.models_now(core.context(str(tree["project"])), {"id": 1})([{"key": "a", "skill": "demo-asks"}]) == []
    err = capsys.readouterr().err
    assert error.__name__ in err and "a private word" not in err


def test_a_skill_the_project_imported_is_read_from_its_own_folder(tree, monkeypatch, tmp_path):
    seen = []

    def route(ctx, skill, meta, keys, task=None, **kwargs):
        seen.append(skill)
        return {"model": "m", "key_missing": False, "proven": False}

    monkeypatch.setattr(ops_large.ops_models, "route", route)
    folder = tmp_path / "home" / "mkt-outside"
    shutil.copytree(tree["tree"] / "skills" / "demo-asks", folder)
    text = (folder / "SKILL.md").read_text(encoding="utf-8").replace("name: demo-asks", "name: mkt-outside")
    (folder / "SKILL.md").write_text(text, encoding="utf-8")
    ctx = core.context(str(tree["project"]))
    ctx["cfg"]["imported_skills"] = {"skills": {"mkt-outside": {"folder": str(folder)}}}
    held = ops_large.models_now(ctx, {"id": 1})([{"key": "a", "skill": "mkt-outside"}])
    assert seen == ["mkt-outside"] and held == [{"model": "m", "tasks": ["a"], "unproven": ["a"], "usd": 5.0, "usd_tasks": ["a"]}]


def test_with_no_key_the_plan_says_so(tree, monkeypatch):
    no_key(monkeypatch)
    item = named(tree)
    assert NO_KEY in item["body"].split("\n") and "Model now:" not in item["body"]
    assert [one["model"] for one in item["payload"]["models"]] == [None]


def test_a_model_that_cannot_be_said_is_left_out_and_the_plan_is_made(tree, monkeypatch):
    def broken(*a, **k):
        raise core.OpsError("cannot be said", 2)

    monkeypatch.setattr(ops_large.ops_models, "route", broken)
    item = named(tree)
    assert item["kind"] == "plan" and "models" not in item["payload"] and "Model now:" not in item["body"]


# --- the page -----------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_page_says_the_limits_of_each_task_and_no_other_time(tmp_path):
    got = run_node(tmp_path, """
import { limitsLine } from "@JS@/cards/plan-rows.js";
const item = (most) => ({ payload: { most, tasks: [{ key: "a", title: "Work" }, { key: "b", title: "Pull" }], limits: { max_running: 3, timeout_seconds: 1800, retries: 2 }, estimate: { runs_at_least: 2 } } });
console.log(JSON.stringify([limitsLine(item([{ tasks: ["a"], usd: 5, seconds: 3600 }, { tasks: ["b"], usd: 5, seconds: 1800 }])), limitsLine(item([{ tasks: ["a", "b"], usd: null, seconds: 3600 }])), limitsLine(item(undefined))]));
""")
    assert got == ["Work: at most $5 and 3600 s a run. Pull: at most $5 and 1800 s a run. Up to 3 tasks at a time; each run retried at most 2 times. At least 2 runs.",
                   "Work, Pull: at most 3600 s a run. Up to 3 tasks at a time; each run retried at most 2 times. At least 2 runs.",
                   "Up to 3 tasks at a time; each run at most 1800 s, retried at most 2 times. At least 2 runs."]
