"""One go although the change may touch security (package SONNET-3, third part): only when the person asks for it on the plan, with a
review at its end that then stays on. Offline: the flow files of the repository, and the stand-in tree of test_large_choices.py.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_large_one_go_asked.py
"""
from __future__ import annotations

import inspect
import json

import pytest

import standin_tree as st
import test_plan_deliveries as many
from test_large_choices import FACTS, change, keys
from test_large_choices import tree as choices_tree  # noqa: F401  (the fixture)
from test_large_plan import IN_STEPS, ONE_GO, READ, combined, models, planned, read_as, said, whole
from test_large_plan import tree as large_tree  # noqa: F401  (the fixtures it builds on)
from test_plan_levels import tree as levels_tree  # noqa: F401

autonomy = st.load("autonomy")
change_level = st.load("change_level")
ops = st.load("ops")
ops_core = st.load("ops_core")
phrases = st.load("phrases")
plan = st.load("plan")
router = st.load("router")

TOUCHED = {**READ, "security": True, "level_why": "a login"}
UNREAD_MODEL = ("We do not know the size of this change, whether it touches security, or whether {model} is suitable for it. You chose one "
                "go, so the review stays on. Check the result with care.")
ASKED = {"form": "one-go", "review_model": "reader"}
WARNING = "This change may touch security. You chose one go, so the review stays on."
UNREAD = "We do not know the size of this change, or whether it touches security. You chose one go, so the review stays on."
NOT_READ = {}      # both answers unreadable: the route holds no size and no word on security


# --- the plan ---------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ONE_GO)
@pytest.mark.parametrize("route", [TOUCHED, NOT_READ], ids=["touched", "not read"])
def test_asked_with_a_review_it_is_one_job_its_review_and_its_pull_request(name, route):
    payload = combined(name, **route, **ASKED)
    assert [t["key"] for t in payload["tasks"]] == ["implement", "last-review", "pull-request"]
    assert payload["tasks"][1]["model"] == "reader" and all(t["milestone"] for t in payload["tasks"])
    [entry] = payload["levels"]
    assert (entry["one_job"], entry["asked"], entry["needs_review"], entry["review"], entry["forms"]) == (True, True, True, "reader", ["steps"])
    line = plan.level_line(entry)
    assert line.startswith("Large: one job in one go, then a review by reader.")
    assert (WARNING in line, UNREAD in line) == ((True, False) if route else (False, True))
    assert "cannot be small" not in line and "Size not known" not in line


@pytest.mark.parametrize("name", ONE_GO)
@pytest.mark.parametrize("route", [TOUCHED, NOT_READ], ids=["touched", "not read"])
@pytest.mark.parametrize("part", [{}, {"form": "one-go"}, {"review_model": "reader"}], ids=["nothing", "no review", "no form"])
def test_the_steps_stay_unless_both_are_there(name, route, part):
    payload = combined(name, **route, **part)
    assert payload["plan_sha256"] == whole(name)
    [entry] = payload["levels"]
    assert "one_job" not in entry and "asked" not in entry and "one-go" in entry["forms"] and entry["needs_review"] is True


@pytest.mark.parametrize("name", IN_STEPS)
def test_a_bug_and_a_clean_up_never_go_in_one_go(name):
    payload = combined(name, **TOUCHED, **ASKED)
    assert payload["plan_sha256"] == whole(name) and "forms" not in payload["levels"][0]


def test_where_security_was_read_as_absent_nothing_is_said_of_it():
    [entry] = combined("code-change", **READ, **ASKED)["levels"]
    assert entry["one_job"] is True and "asked" not in entry and "needs_review" not in entry and WARNING not in plan.level_line(entry)


def test_the_hash_the_person_approves_covers_the_form_the_review_and_its_model():
    hashes = {combined("code-change", **TOUCHED, **part)["plan_sha256"]
              for part in ({}, ASKED, {**ASKED, "review_model": "another"}, {"form": "steps"}, {**ASKED, "work_model": "builder"})}
    assert len(hashes) == 5


@pytest.mark.parametrize("route", [TOUCHED, NOT_READ, {**READ, "security": None, "level_by": "person"}], ids=["touched", "not read", "nobody said"])
@pytest.mark.parametrize("part", [{}, ASKED, {"form": "steps"}], ids=["nothing", "one go", "steps"])
def test_a_code_change_has_no_size_that_would_drop_the_review_or_the_steps(route, part):
    """Its standard size is what the plan does by itself there: one code step, no review, and no word on security."""
    asked = combined("code-change", **route, **part)
    assert asked["levels"][0]["offers"] == []
    forced = combined("code-change", **{**route, **part, "level": "standard", "level_by": "person"})
    assert forced["plan_sha256"] == asked["plan_sha256"] and forced["levels"][0]["level"] == "large"
    if part:
        assert plan.level_line(asked["levels"][0]).startswith("Large: "), "the form is said, though there is no other size"


def test_the_sizes_that_are_a_choice_stay():
    assert combined("code-change", **READ)["levels"][0]["offers"] == ["small", "large"]
    for name in ("build-feature", *IN_STEPS):
        assert combined(name, **TOUCHED)["levels"][0]["offers"] == ["standard", "large"]
        assert combined(name, **READ)["levels"][0]["offers"] == ["small", "standard", "large"]


# --- only the person asks ------------------------------------------------------------------------------------------------------


def test_no_reading_of_a_request_can_ask_for_it():
    answers = [{"level": level, "security": security, "why": "one-go"} for level in ("small", "large") for security in (True, False)]
    for first in [*answers, None]:
        for second in [*answers, None]:
            assert not {"form", "review_model"} & set(change_level.join(first, second))
    line = "Route: flow-code-change (flow, ready)\nform: one-go\nreview_model: reader\nWhy: w\nNext: n.\n"
    assert not {"form", "review_model"} & set(router.read_route(line))
    assert change_level.read(json.dumps({"level": "large", "security": True, "why": "w", "form": "one-go"})) is None


def test_the_plan_operation_alone_writes_the_choice():
    writers = [p.name for p in sorted(st.RUNTIME.glob("*.py")) if '["review_model"] =' in p.read_text(encoding="utf-8")
               or 'one["form"] =' in p.read_text(encoding="utf-8")]
    assert writers == ["ops_plan_level.py"]
    row = next(r for r in st.load("operations").OPERATIONS if r["name"] == "plan-level")
    assert row["channels"] == ("terminal",) and "consent" not in inspect.signature(ops.plan_level).parameters


@pytest.mark.parametrize("consent", [False, True])
def test_the_review_waits_in_the_mode_that_asks_the_least(consent):
    work, review, _ = combined("code-change", **TOUCHED, **ASKED)["tasks"]
    done = {"kind": "review", "payload": {"ending": "done", "verdict": "approve"}}
    assert autonomy.review_action(review, done, FACTS, True, False, consent) == "hold"
    assert autonomy.review_action(work, done, {**FACTS, "checkpoints": "milestones"}, True, False, consent) == "hold"
    for checkpoints in ("every-phase", "milestones", "end"):
        assert autonomy.review_action({"skill": "ops-pull-request"}, {"kind": "effect", "payload": {"ending": "gate"}},
                                      {**FACTS, "checkpoints": checkpoints}, True, False, consent) == "hold"


# --- the operation ----------------------------------------------------------------------------------------------------------------


@pytest.fixture(params=[True, None], ids=["touched", "not read"])
def tree(choices_tree, monkeypatch, request):  # noqa: F811
    if request.param:
        read_as(monkeypatch, security=True, size_read="large", level_why="a login")
    else:      # what choices_tree read is taken back: nothing was read
        real = router.read_route
        monkeypatch.setattr(router, "read_route", lambda *a, **k: {
            key: v for key, v in real(*a, **k).items() if key not in ("level", "level_by", "security", "size_read")})
    return choices_tree


def warned(item) -> bool:
    return any(sentence in said(item) for sentence in (WARNING, UNREAD, UNREAD_MODEL.format(model="fm")))


def refused(tree, item, words, **what) -> None:
    with pytest.raises(ops_core.OpsError, match=words) as raised:
        change(tree, item, **what)
    assert raised.value.code == 1
    assert ops.pending(str(tree["project"]), item["id"])["status"] == "open", "the old plan stays"


def test_the_default_stays_in_steps(tree):
    item = planned(tree)
    assert keys(item) == ["a", "b", "c"] and "one_job" not in item["payload"]["levels"][0]


def test_without_a_review_it_is_refused_with_the_way_to_ask(tree):
    item = planned(tree)
    refused(tree, item, "or ask for steps .--form steps.", form="one-go")
    refused(tree, item, "--form one-go --review", form="one-go", review="off")
    refused(tree, item, "only to a large change done in one go", review="fm")


def test_with_a_review_it_is_done_and_approved_as_it_is(tree):
    item = planned(tree)
    asked = change(tree, item, form="one-go", review="fm")
    assert keys(asked) == ["a", "b", "last-review", "c"] and models(asked) == ["m", "m", "fm", "m"]
    assert warned(asked) and not warned(item)
    with pytest.raises(ops_core.OpsError):
        many.approve(tree, item["id"])
    many.approve(tree, asked["id"])


def test_the_review_stays_on_until_the_plan_is_back_in_steps(tree):
    item = planned(tree)
    asked = change(tree, item, form="one-go", review="fm")
    refused(tree, asked, "cannot be taken off", review="off")
    other = change(tree, asked, review="m")
    assert models(other) == ["m", "m", "m", "m"] and "last-review" in keys(other), "another reviewer is no way out of the review"
    steps = change(tree, other, form="steps")
    assert "last-review" not in keys(steps) and "the review by m was taken away" in steps["out"]["note"]
    refused(tree, steps, "--form one-go --review", form="one-go")


def test_both_choices_stay_when_the_plan_is_made_again(tree):
    asked = change(tree, planned(tree), form="one-go", review="fm")
    again = change(tree, asked, model="fm")
    assert keys(again) == keys(asked) and models(again) == ["fm"] * 4 and warned(again)
    assert again["payload"]["levels"][0]["asked"] is True
    assert change(tree, again, model="auto")["payload"]["plan_sha256"] == asked["payload"]["plan_sha256"]


def test_another_size_ends_the_choice_and_a_large_one_starts_in_steps_again(tree):
    item = planned(tree)
    less = change(tree, change(tree, item, form="one-go", review="fm"), level="standard")
    assert keys(less) == ["a", "b"] and not warned(less) and "fm was taken away" in less["out"]["note"]
    refused(tree, less, "only to a large change done in one go", level="large", review="fm")
    more = change(tree, less, level="large")
    assert keys(more) == ["a", "b", "c"] and "one_job" not in more["payload"]["levels"][0]


@pytest.mark.parametrize("first", [{"form": "one-go", "review": "fm"}, {"form": "steps"}])
def test_the_operation_refuses_a_size_that_is_what_the_plan_does_by_itself(tree, first):
    path = tree["tree"] / "flows" / "demo.json"
    flow = json.loads(path.read_text(encoding="utf-8"))
    flow["by_level"]["standard"] = flow["by_level"]["large"]
    path.write_text(json.dumps(flow), encoding="utf-8")
    asked = change(tree, planned(tree), **first)
    refused(tree, asked, "no choice of size", level="standard")
    refused(tree, asked, "no choice of size", level="large")


def test_with_both_things_unknown_the_card_says_the_size_once(choices_tree, monkeypatch):  # noqa: F811
    real = router.read_route
    monkeypatch.setattr(router, "read_route", lambda *a, **k: {
        key: v for key, v in real(*a, **k).items() if key not in ("level", "level_by", "security", "size_read")})
    asked = change(choices_tree, planned(choices_tree, model="fm"), form="one-go", review="m")
    line = said(asked)
    assert line == ("Level: Large: one job in one go, then a review by m. A review can miss a fault: read the changes before you accept them. "
                    + UNREAD_MODEL.format(model="fm"))
    assert line.count("We do not know") == 1


def test_a_size_the_person_chose_is_never_said_to_be_unknown(choices_tree, monkeypatch):  # noqa: F811
    real = router.read_route
    monkeypatch.setattr(router, "read_route", lambda *a, **k: {
        key: v for key, v in real(*a, **k).items() if key not in ("level", "level_by", "security", "size_read")})
    asked = change(choices_tree, planned(choices_tree, model="fm"), level="large", form="one-go", review="m")
    line = said(asked)
    assert "fm will do this large work." in line and WARNING in line and "We do not know" not in line
    assert asked["payload"]["levels"][0]["reason"] == "LEVEL_ONE_GO_ASKED"


@pytest.mark.parametrize("security, reason", [(True, "LEVEL_SECURITY"), (None, "LEVEL_NOT_READ")])
@pytest.mark.parametrize("level", ["small", "standard"])
def test_a_stored_size_that_is_no_choice_any_more_is_not_said_to_be_the_persons(level, security, reason):
    [entry] = combined("code-change", level=level, level_by="person", security=security)["levels"]
    assert (entry["level"], entry["by"] == "person", entry["reason"]) == ("large", False, reason)
    assert "You chose this size" not in plan.level_line(entry)


def test_the_words_of_this_part():
    part = st.REPO / "runtime" / "phrases_parts"
    assert json.loads((part / "sonnet-3c.en.json").read_text(encoding="utf-8"))["table"] == {
        "LEVEL_ONE_GO_ASKED": WARNING, "LEVEL_ONE_GO_NOT_READ": UNREAD, "LEVEL_ONE_GO_NOT_READ_MODEL": UNREAD_MODEL,
        "MODEL_SIZE_UNKNOWN": "We do not know the size of this work, or whether {model} is suitable for it. Check the result with care."}
    entry = combined("code-change", **TOUCHED, **ASKED)["levels"][0]
    line = plan.level_line(entry, lambda key: phrases.text(key, {"language": "pt-BR"}))
    assert "Você escolheu fazer de uma vez, então a revisão fica ligada." in line  # validate: allow english-only -- the proposed sentence
