"""The plan of a large change of code (package SONNET-3): one job in one go for the flows that say how, the chosen model in the
tasks, and what the card says of it (runtime/flow_files.py, runtime/plan.py, runtime/ops_large.py). Offline: the flow files of
the repository for the steps, the stand-in tree of test_plan_deliveries.py for the operations. "m" is the chosen model of the
cases, and "fm" a cheaper one that `auto` takes.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_large_plan.py
"""
from __future__ import annotations

import copy
import json

import pytest

import standin_tree as st
import test_plan_deliveries as many
from test_plan_levels import tree as levels_tree  # noqa: F401  (the fixture)

lab = st.load("lab")
ops = st.load("ops")
plan = st.load("plan")
flow_files = st.load("flow_files")
large_code = st.load("large_code")
ops_large = st.load("ops_large")
ops_simple = st.load("ops_simple_route")
phrases = st.load("phrases")
router = st.load("router")

ROOT = str(st.REPO)
ONE_GO = ("code-change", "build-feature")
IN_STEPS = ("fix-bug", "improve-code")
READ = {"level": "large", "level_by": "read", "security": False, "size_read": "large"}
LINE = "Tell me which market to go after first."


# --- one job in one go --------------------------------------------------------------------------------------------------


def combined(name: str, large=None, **route) -> dict:
    flow = flow_files.load(name, ROOT)
    entry = {"kind": "route", "line": "r", "checked": {"ok": True, "flow": name}, **route}
    return plan.combine({"id": 1, "title": "x", "text": "x"}, [{"item": "x", "reply": "", "route": entry}], {name: flow}, {}, ROOT,
                        pack=[t["skill"] for n in (name, "build-feature") for t in flow_files.load(n, ROOT)["tasks"]], limits={"max_running": 1, "timeout_seconds": 60, "retries": 0},
                        past=[], imported={}, large=large)["plan"]["payload"]


def whole(name: str) -> str:
    """The hash of the plan with every step, as the flow file gives them."""
    flow = flow_files.load(name, ROOT)
    return plan.plan_hash([{**t, "agent": None} for t in plan.from_flow(flow, ROOT, [x["skill"] for x in flow["tasks"]])])


@pytest.mark.parametrize("name", ONE_GO)
@pytest.mark.parametrize("by", ["read", "person"])
def test_a_large_feature_or_change_is_one_job_and_its_pull_request(name, by):
    payload = combined(name, **{**READ, "level_by": by})
    work, pull = payload["tasks"]
    assert (work["key"], work["skill"], pull["key"], pull["depends_on"]) == ("implement", "eng-implement", "pull-request", ["implement"])
    assert work["text"].startswith("Do the whole job this request describes, in one go") and "whole test suite" in work["text"]
    assert work["timeout_seconds"] == 3600 and "max_cost_usd" not in work, "the limit in money is the model's own (#1590)"
    assert work["milestone"] is True and pull["milestone"] is True, "in the default mode the job waits for the person, and so does its pull request"
    assert "had no separate review: say so" in pull["text"] and "timeout_seconds" not in pull
    assert payload["levels"][0]["one_job"] is True
    assert "large" in payload["levels"][0]["offers"] and len(payload["levels"][0]["offers"]) > 1


@pytest.mark.parametrize("name", ONE_GO + IN_STEPS)
@pytest.mark.parametrize("route", [{}, {**READ, "security": True}, {**READ, "security": None, "level_by": "person"},
                                   {**READ, "security": 0}], ids=["not read", "security", "nobody said", "not a word"])
def test_security_or_a_size_nobody_read_keeps_every_step(name, route):
    payload = combined(name, **route)
    assert payload["plan_sha256"] == whole(name), "the tasks of today, to the byte"
    assert "one_job" not in payload["levels"][0]


@pytest.mark.parametrize("name", IN_STEPS)
def test_a_bug_and_a_clean_up_stay_in_steps_when_large(name):
    payload = combined(name, **READ)
    assert payload["plan_sha256"] == whole(name)
    assert "one_job" not in payload["levels"][0]


@pytest.mark.parametrize("name", ONE_GO + IN_STEPS)
@pytest.mark.parametrize("level", ["small", "standard"])
def test_a_smaller_size_is_never_one_job(name, level):
    payload = combined(name, **{**READ, "level": level})
    assert "one_job" not in payload["levels"][0]
    assert not any(t["text"].startswith("Do the whole job") or "timeout_seconds" in t for t in payload["tasks"])


# --- steps, when the person asks for more care ---------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ONE_GO)
@pytest.mark.parametrize("security", [False, True, None])
def test_the_person_gets_every_step_whatever_was_read_of_security(name, security):
    payload = combined(name, **{**READ, "security": security, "form": "steps"})
    assert payload["plan_sha256"] == whole("build-feature"), "a change has the steps of a feature then: a design, tests, a review"
    [entry] = payload["levels"]
    assert entry["steps"] is True and "one_job" not in entry
    assert entry["forms"] == ["one-go"] and entry.get("needs_review", False) is (security is not False)


@pytest.mark.parametrize("name, route, forms", [
    ("code-change", READ, ["steps"]), ("build-feature", READ, ["steps"]), ("code-change", {**READ, "security": True}, ["steps", "one-go"]),
    ("code-change", {}, ["steps", "one-go"]), ("build-feature", {**READ, "security": True}, ["one-go"]), ("build-feature", {}, ["one-go"]),
    ("fix-bug", READ, None), ("improve-code", READ, None), ("code-change", {**READ, "level": "standard"}, None)])
def test_each_form_is_offered_wherever_the_plan_does_not_have_it(name, route, forms):
    assert combined(name, **route)["levels"][0].get("forms") == forms


def test_the_model_is_all_that_changes_in_the_hash_of_the_steps():
    def large(tasks):
        for t in tasks:
            t["model"] = "a-model"
        return {"model": "a-model", "model_note": "LARGE_CHOSEN"}

    for name in ONE_GO + IN_STEPS:
        payload = combined(name, large=large, **{**READ, "security": True})
        assert payload["plan_sha256"] == plan.plan_hash(payload["tasks"]) != whole(name)
        assert plan.plan_hash([{k: v for k, v in t.items() if k != "model"} for t in payload["tasks"]]) == whole(name)
        assert combined(name, large=large, **{**READ, "level": "standard"})["plan_sha256"] == \
               combined(name, **{**READ, "level": "standard"})["plan_sha256"], "a smaller size asks for no model"


def test_a_code_change_has_its_size_read_now():
    offer = [{"id": "flow-" + name, "here": True, "shape": "flow"} for name in ONE_GO + IN_STEPS]
    assert all(ops_simple._has_sizes(e["id"], offer) for e in offer)


def test_a_flow_the_person_names_and_its_template_know_nothing_of_it():
    for name in ONE_GO:
        flow = flow_files.load(name, ROOT)
        assert "one_job" not in flow and not any(t["text"].startswith("Do the whole job") for t in flow["tasks"])


@pytest.mark.parametrize("spec, said", [
    ("no-such-flow", "not another flow"), ("fix-bug", "not another flow"), ("code-change", "not another flow"), ([], "must be the name"),
    ({}, "must be the name"), ({"ghost": {"text": "x"}}, "not a task"), ({"implement": {"timeout_seconds": 60}}, "must hold"),
    ({"implement": {"text": " "}}, "must hold"), ({"implement": {"text": "x {today}"}}, "must hold"),
    ({"implement": {"text": "x", "max_cost_usd": 5}}, "must hold"), ({"implement": {"text": "x", "timeout_seconds": 0}}, "timeout_seconds"),
])
def test_a_wrong_one_job_refuses_the_flow(spec, said):
    data = json.loads((st.REPO / "flows" / "code-change.json").read_text(encoding="utf-8"))
    data["one_job"] = copy.deepcopy(spec)
    assert any(said in p for p in flow_files.problems(data, "code-change", ROOT)), flow_files.problems(data, "code-change", ROOT)
    data["one_job"] = "build-feature"
    assert any("one_job_steps" in p for p in flow_files.problems(data, "code-change", ROOT))
    data.pop("by_level")
    assert any("by_level" in p for p in flow_files.problems(data, "code-change", ROOT))


# --- the model ------------------------------------------------------------------------------------------------------------


CHOICE = {"model": "m", "adapter": "h", "by": "maintainer", "date": "2027-01-04", "why": "An invented choice."}


@pytest.fixture
def tree(levels_tree, monkeypatch, tmp_path):  # noqa: F811
    st.cheaper_second_model(monkeypatch, lab, passes={"m": ["M_KEY"], "fm": ["FM_KEY"]})
    monkeypatch.setenv("M_KEY", "x")
    monkeypatch.setenv("FM_KEY", "x")
    monkeypatch.setattr(plan, "CODE_WRITERS", ("demo-writes",))
    record = tmp_path / "large.json"
    monkeypatch.setattr(large_code, "RECORD", str(record))
    levels_tree["record"] = record
    write(levels_tree)
    return levels_tree


def write(tree, chosen=(CHOICE,), not_finished=("fm",)) -> None:
    tree["record"].write_text(json.dumps({"version": 2, "chosen": list(chosen), "not_finished": list(not_finished)}), encoding="utf-8")


def read_as(monkeypatch, **route) -> None:
    real = router.read_route
    monkeypatch.setattr(router, "read_route", lambda *a, **k: dict(real(*a, **k), **route))


def planned(tree, **request) -> dict:
    path = str(tree["project"])
    out = ops.route(path, ops.request(path, LINE, title="Invented request", **request)["request"])
    return ops.pending(path, out["pending_id"])


def models(item: dict) -> list:
    return [t.get("model") for t in item["payload"]["tasks"]]


def said(item: dict) -> str:
    return next(line for line in item["body"].split("\n") if line.startswith("Level:"))


def test_a_large_change_goes_to_the_chosen_model_and_the_card_says_it(tree, monkeypatch):
    read_as(monkeypatch, **READ)
    item = planned(tree)
    assert models(item) == ["m", "m", "m"]
    assert item["payload"]["plan_sha256"] == plan.plan_hash(item["payload"]["tasks"])
    bare = [{k: v for k, v in t.items() if k != "model"} for t in item["payload"]["tasks"]]
    assert plan.plan_hash(bare) != item["payload"]["plan_sha256"], "the person approves the model with the plan"
    assert "m will do it: it is our choice for large code work." in said(item)


def test_where_nothing_is_proven_large_work_goes_to_the_chosen_model_and_small_work_to_the_fallback(tree, monkeypatch):
    monkeypatch.setattr(lab, "image", lambda: {"name": "standin", "digest": "sha256:" + "6" * 64, "platform": "linux/amd64"})
    read_as(monkeypatch, **READ)
    path, item = str(tree["project"]), planned(tree)
    assert models(item) == ["m", "m", "m"]
    small = ops.plan_level(path, item["id"], item["payload"]["plan_sha256"], "standard")
    many.approve(tree, small["pending_id"])
    routing = ops.run_next(path)["routing"]
    assert (routing["model"], routing["mode"], routing["autonomy"]) == ("fm", "fallback", "supervised")


def test_the_tasks_run_on_the_model_the_person_approved(tree, monkeypatch):
    read_as(monkeypatch, **READ)
    item = planned(tree)
    many.approve(tree, item["id"])
    ran = ops.run_next(str(tree["project"]))
    assert (ran["routing"]["model"], ran["routing"]["named_by"]) == ("m", "task")


@pytest.mark.parametrize("level", ["small", "standard"])
def test_smaller_work_carries_no_model_and_says_nothing_of_it(tree, monkeypatch, level):
    read_as(monkeypatch, **{**READ, "level": level})
    item = planned(tree)
    assert set(models(item)) == {None} and "will do" not in said(item)
    many.approve(tree, item["id"])
    assert ops.run_next(str(tree["project"]))["routing"]["model"] == "fm", "the cheap one, as today"


def test_a_size_nobody_read_goes_to_the_chosen_model_too(tree):
    item = planned(tree)
    assert models(item) == ["m", "m", "m"] and said(item).startswith("Level: ")


@pytest.mark.parametrize("route, warned", [({}, False), ({**READ, "security": True}, True), (READ, True),
                                           ({**READ, "security": True, "size_read": "standard"}, False),
                                           ({**READ, "security": True, "size_read": "small"}, False),
                                           ({**READ, "level_by": "person", "security": None}, True)])
def test_a_warning_about_large_work_is_shown_only_when_the_work_is_known_to_be_large(tree, monkeypatch, route, warned):
    if route:
        read_as(monkeypatch, **route)
    item = planned(tree, model="fm")
    assert ("this large work" in said(item)) is warned and set(models(item)) == {None}
    assert (item["payload"]["levels"][0].get("model_note") == "LARGE_NOT_FINISHED") is warned


@pytest.mark.parametrize("size", ["small", "standard", "large"])
@pytest.mark.parametrize("name", ONE_GO + IN_STEPS)
def test_the_size_that_was_read_decides_no_step(name, size):
    with_security = {**READ, "security": True}
    bare = {k: v for k, v in with_security.items() if k != "size_read"}
    assert combined(name, **{**with_security, "size_read": size})["plan_sha256"] == combined(name, **bare)["plan_sha256"] == whole(name)
    assert combined(name, **{**with_security, "size_read": size})["levels"] == combined(name, **bare)["levels"]


def test_the_steps_a_person_asks_for_are_said_when_nobody_read_the_size():
    asked, before = combined("code-change", form="steps")["levels"][0], combined("code-change")["levels"][0]
    assert plan.level_line(before) == "Size not known: every step."
    assert plan.level_line(asked) == "Large: every step, with a review."
    assert plan.level_line(combined("code-change", form="steps", level="large", level_by="read", security=True)["levels"][0]) == \
           "Large: every step, with a review. This change touches security, so it cannot be small."


def test_the_model_of_the_request_stays_and_the_card_warns(tree, monkeypatch):
    read_as(monkeypatch, **READ)
    item = planned(tree, model="fm")
    assert set(models(item)) == {None}
    assert "fm will do this large work. It did not finish a job this size in our test. Check the result with care." in said(item)


def test_the_projects_default_model_stays_and_the_card_warns(tree, monkeypatch):
    path = tree["project"] / "docs" / "workbench" / "runtime.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "default_model": "fm"}), encoding="utf-8")
    ops.accept_config(str(tree["project"]), ops.project_config.load(str(tree["project"]))["sha256"])
    write(tree, not_finished=())
    read_as(monkeypatch, **READ)
    item = planned(tree)
    assert set(models(item)) == {None}
    assert "fm will do this large work. We have not tested it on a job this size. Check the result with care." in said(item)


def test_the_word_auto_on_the_request_leaves_the_choice_to_us(tree, monkeypatch):
    read_as(monkeypatch, **READ)
    assert models(planned(tree, model="auto")) == ["m", "m", "m"]


def test_with_no_key_for_the_chosen_model_the_work_goes_on_and_the_card_warns(tree, monkeypatch):
    monkeypatch.delenv("M_KEY")
    read_as(monkeypatch, **READ)
    item = planned(tree)
    assert item["kind"] == "plan" and set(models(item)) == {None}
    assert "fm will do this large work. It did not finish" in said(item)


@pytest.mark.parametrize("content", ["", '{"version": 1}'])
def test_a_record_that_cannot_be_read_chooses_nothing_and_the_plan_is_still_made(tree, monkeypatch, content):
    tree["record"].write_text(content, encoding="utf-8")
    read_as(monkeypatch, **READ)
    item = planned(tree)
    assert set(models(item)) == {None} and "We have not tested it on a job this size." in said(item)


def test_a_smaller_size_the_person_picks_takes_the_model_away_and_back(tree, monkeypatch):
    read_as(monkeypatch, **READ)
    path, item = str(tree["project"]), planned(tree)
    less = ops.pending(path, ops.plan_level(path, item["id"], item["payload"]["plan_sha256"], "standard")["pending_id"])
    assert set(models(less)) == {None} and "will do" not in said(less)
    more = ops.pending(path, ops.plan_level(path, less["id"], less["payload"]["plan_sha256"], "large")["pending_id"])
    assert models(more) == ["m", "m", "m"] and more["payload"]["plan_sha256"] == item["payload"]["plan_sha256"]


def test_a_model_the_person_named_with_no_key_is_not_said_to_do_the_work(tree, monkeypatch):
    read_as(monkeypatch, **READ)
    path = str(tree["project"])
    request = ops.request(path, LINE, model="fm")["request"]
    monkeypatch.setattr(ops_large.core, "_keys", lambda: Keyed("m"))
    ctx = ops_large.core.context(path)
    row = ops_large.core._stored(ctx, ctx["store"].task_get, request)
    tasks = [{"key": "b", "skill": "demo-writes"}]
    assert ops_large.models(ctx, row)(tasks) == {} and "model" not in tasks[0]


class Keyed(dict):
    """The keys of a machine that has one for these models alone."""

    def __init__(self, *models):
        super().__init__()
        self.models = models

    def __missing__(self, model):
        return {"source": "lab" if model in self.models else None, "reason": None if model in self.models else "no key", "value": None}

    def found(self, model):
        return model in self.models


def test_the_person_asks_for_steps_and_for_one_go_again(tree, monkeypatch):
    path = tree["tree"] / "flows" / "demo.json"
    flow = json.loads(path.read_text(encoding="utf-8"))
    (path.parent / "careful.json").write_text(json.dumps({**flow, "flow": "careful", "tasks": [
        {**t, "text": "with care."} for t in flow["tasks"]]}), encoding="utf-8")
    path.write_text(json.dumps({**flow, "one_job": {"b": {"text": "all of it."}}, "one_job_steps": "careful"}), encoding="utf-8")
    read_as(monkeypatch, **READ)
    project, item = str(tree["project"]), planned(tree)
    texts = lambda i: [t["text"] for t in i["payload"]["tasks"]]   # noqa: E731
    assert "all of it." in texts(item)
    out = ops.plan_level(project, item["id"], item["payload"]["plan_sha256"], form="steps")
    steps = ops.pending(project, out["pending_id"])
    assert set(texts(steps)) == {"with care."} and models(steps) == ["m", "m", "m"] and out["form"] == "steps"
    assert "Large: every step, with a review." in said(steps)
    with pytest.raises(ops_large.core.OpsError):
        many.approve(tree, item["id"])
    back = ops.plan_level(project, steps["id"], steps["payload"]["plan_sha256"], form="one-go")
    assert back["plan_sha256"] == item["payload"]["plan_sha256"]


def test_one_go_alone_is_refused_when_security_may_be_touched_and_a_choice_needs_a_choice(tree, monkeypatch):
    path = tree["tree"] / "flows" / "demo.json"
    flow = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**flow, "one_job": {"b": {"text": "all of it."}}}), encoding="utf-8")
    read_as(monkeypatch, security=True)
    project, item = str(tree["project"]), planned(tree)
    for what in ({"form": "one-go"}, {}, {"form": "steps", "level": "standard"}):
        with pytest.raises(ops_large.core.OpsError):
            ops.plan_level(project, item["id"], item["payload"]["plan_sha256"], **what)
    assert ops.pending(project, item["id"])["status"] == "open"


def test_a_flow_the_person_names_gets_no_model(tree):
    path = str(tree["project"])
    out = ops.route(path, ops.request(path, LINE)["request"], flow="demo")
    assert set(models(ops.pending(path, out["pending_id"]))) == {None}


def test_the_sentences_are_the_ones_the_maintainer_approved():
    part = st.REPO / "runtime" / "phrases_parts"
    english = json.loads((part / "sonnet-3.en.json").read_text(encoding="utf-8"))["table"]
    assert english == {
        "LEVEL_ONE_JOB": "Large: one job in one go, with no separate review. Read the changes before you accept them.",
        "LARGE_CHOSEN": "{model} will do it: it is our choice for large code work.",
        "LARGE_NOT_FINISHED": "{model} will do this large work. It did not finish a job this size in our test. Check the result with care.",
        "LARGE_NOT_TESTED": "{model} will do this large work. We have not tested it on a job this size. Check the result with care.",
    }
    entry = {"level": "large", "one_job": True, "reason": "", "offers": ["small", "large"], "model": "m", "model_note": "LARGE_CHOSEN"}
    line = plan.level_line(entry, lambda key: phrases.text(key, {"language": "pt-BR"}))
    assert line.startswith("Grande: um trabalho") and line.endswith("m vai fazer: é a nossa escolha para trabalho grande de código.")  # validate: allow english-only -- the approved sentence


@pytest.mark.parametrize("name", ONE_GO)
@pytest.mark.parametrize("mode, does", [("milestones", "hold"), ("supervised", "hold"), ("autonomous", "release")])
def test_the_job_waits_for_the_person_in_the_default_mode(name, mode, does):
    autonomy = st.load("autonomy")
    work = combined(name, **READ)["tasks"][0]
    facts = {"enabled": True, "checkpoints": autonomy.CHECKPOINTS[mode], "standing": False}
    assert autonomy.review_action(work, {"kind": "review", "payload": {"ending": "done"}}, facts, True, False) == does


@pytest.mark.parametrize("mode", ["milestones", "autonomous"])
def test_no_mode_opens_the_pull_request(mode):
    autonomy = st.load("autonomy")
    facts = {"enabled": True, "checkpoints": autonomy.CHECKPOINTS[mode], "standing": False}
    assert autonomy.review_action({"skill": "ops-pull-request"}, {"kind": "effect", "payload": {"ending": "gate"}}, facts, True, False, True) == "hold"
    assert st.load("effect_pull_request").POLICY is False


UNKNOWN = "We do not know the size of this work, or whether fm is suitable for it. Check the result with care."


@pytest.mark.parametrize("failed", [("fm",), ()], ids=["did not finish", "no record"])
@pytest.mark.parametrize("route, shown", [
    ({}, True), ({**READ, "security": True, "size_read": "standard"}, False), ({**READ, "security": True, "size_read": "large"}, False),
    (READ, False), ({**READ, "level": "standard", "size_read": "standard"}, False)],
    ids=["nobody read it", "standard with security", "large with security", "large", "standard"])
def test_any_model_but_the_chosen_one_is_said_to_be_uncertain_when_nobody_read_the_size(tree, monkeypatch, route, shown, failed):
    write(tree, not_finished=failed)
    if route:
        read_as(monkeypatch, **route)
    item = planned(tree, model="fm")
    assert (UNKNOWN in said(item)) is shown and set(models(item)) == {None}
    assert not shown or said(item) == "Level: " + UNKNOWN, "the size is said once"


def test_a_size_the_person_chose_is_known(tree):
    path, item = str(tree["project"]), planned(tree, model="fm")
    chosen = ops.pending(path, ops.plan_level(path, item["id"], item["payload"]["plan_sha256"], "large")["pending_id"])
    assert UNKNOWN in said(item) and "We do not know" not in said(chosen) and "fm will do this large work. It did not finish" in said(chosen)


def test_the_chosen_model_is_never_said_to_be_uncertain(tree):
    assert said(planned(tree)) == "Level: m will do it: it is our choice for large code work. Size not known: every step."


def test_steps_asked_for_and_an_unknown_size_read_well():
    entry = {**combined("code-change", form="steps")["levels"][0], "model": "fm", "model_note": "MODEL_SIZE_UNKNOWN"}
    assert plan.level_line(entry) == "Large: every step, with a review. " + UNKNOWN
