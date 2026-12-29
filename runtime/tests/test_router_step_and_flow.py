"""Two answers of the router that name the same work, one the flow and the other a step of it (package REAL-JOB-2-REPAIRS-2): the
request is planned as the flow, whose size is then read. The stand-in lab of test_change_level_runs.py: no model and no container.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_router_step_and_flow.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
from test_change_level_runs import keys, sized, world  # noqa: F401  (world is a fixture)
from test_chat import tree as chat_tree  # noqa: F401  (the fixtures)
from test_simple_route_runs import item, ops_simple, route, said, world as routed_world  # noqa: F401

FLOW, STEP = "flow-demo", "demo-writes"      # the flow of the fixture runs demo-asks and demo-writes
REST = "and take it to a pull request"


@pytest.mark.parametrize("first, second", [(FLOW, STEP), (STEP, FLOW), (FLOW, "demo-asks")])
@pytest.mark.parametrize("size, steps", [("small", ["a"]), ("standard", ["a", "b"]), ("large", ["a", "b", "c"])])
def test_a_flow_and_a_step_of_it_are_planned_as_the_flow_at_the_size_read(world, first, second, size, steps):
    world["lab"].size(sized(size))
    rest = {FLOW: "", STEP: REST, "demo-asks": "and write it"}
    out = route(world, said(first, rest=rest[first]), second=[said(second, rest=rest[second])])
    decision = item(world, out["pending_id"])
    assert decision["kind"] == "plan" and keys(decision["payload"]) == steps and len(world["lab"].calls) == 4
    assert "Not planned" not in decision["body"], "what the step would have left out is in the flow"
    assert decision["payload"]["route"]["line"] == "Route: flow-demo (flow, ready)"


def test_the_rest_the_plan_shows_is_the_flow_s_own(world):
    world["lab"].size(sized())
    out = route(world, said(STEP, rest="the step's"), second=[said(FLOW, rest="the flow's")])
    assert [u["reply"] for u in item(world, out["pending_id"])["payload"]["unrouted"]] == ["the flow's"]


def unread(world, *replies, second) -> str:
    out = route(world, *replies, second=second)
    payload = item(world, out["pending_id"])["payload"]
    assert out["ending"] == "unclassified" and "tasks" not in payload and world["lab"].asked() == []
    return payload["why"]


def test_a_skill_the_flow_does_not_run_still_names_no_route(world):
    assert unread(world, said(FLOW), second=[said("demo-code", rest=REST)]) == "the router names no route (flow-demo, demo-code)"


@pytest.mark.parametrize("other", ["none", "ask"])
def test_a_flow_beside_a_word_still_names_no_route(world, other):
    reply = said(other, text="Which one?", recommended="The first", rest=REST)
    assert unread(world, said(FLOW), second=[reply]) == f"the router names no route (flow-demo, {other})"


def test_a_step_that_leaves_nothing_may_be_all_that_was_asked(world):
    assert unread(world, said(FLOW), second=[said(STEP)]) == "the router names no route (flow-demo, demo-writes)"


def test_a_writer_of_code_that_leaves_nothing_is_the_flow_only_where_the_size_is_read(world, monkeypatch):
    monkeypatch.setattr(ops_simple.plan, "CODE_WRITERS", (STEP,))
    world["lab"].size(sized())
    out = route(world, said(FLOW), second=[said(STEP)])
    assert keys(item(world, out["pending_id"])["payload"]) == ["a"], "a small change stays one task"
    world["lab"].calls.clear()
    world["switch"].unlink()
    assert unread(world, said(FLOW), second=[said(STEP)]).endswith("(flow-demo, demo-writes)")


def test_after_an_answer_asked_once_more_a_step_with_a_rest_is_the_flow_with_every_step(world):
    out = route(world, said(FLOW), second=["not json", said(STEP, rest=REST)])
    assert keys(item(world, out["pending_id"])["payload"]) == ["a", "b", "c"] and world["lab"].asked() == []


def test_a_flow_with_no_choice_of_size_is_taken_for_a_step_with_a_rest(world):
    path = world["tree"] / "flows" / "demo.json"
    path.write_text(json.dumps({k: v for k, v in json.loads(path.read_text(encoding="utf-8")).items() if k != "by_level"}), encoding="utf-8")
    out = route(world, said(FLOW), second=[said(STEP, rest=REST)])
    assert keys(item(world, out["pending_id"])["payload"]) == ["a", "b", "c"] and world["lab"].asked() == []


def test_a_flow_the_project_lacks_is_not_taken():
    offer = [{"id": FLOW, "shape": "flow", "text": "x", "here": False}, {"id": STEP, "shape": "capability", "text": "x", "here": True}]
    assert ops_simple.wider([answer(FLOW), answer(STEP, REST)], offer, True) is None


def answer(choice, rest="") -> dict:
    return {"choice": choice, "rest": rest}


@pytest.mark.parametrize("flow, step, same", [
    ("flow-code-change", "eng-implement", True), ("flow-code-change", "eng-integration-tests", True),      # of its large form
    ("flow-build-feature", "eng-integration-tests", True), ("flow-fix-bug", "eng-root-cause", True),
    ("flow-code-change", "mkt-messaging", False), ("flow-fix-bug", "eng-docs", False), ("flow-code-change", "flow-build-feature", False),
    ("flow-brand", "brand-voice", True)])
def test_the_flows_of_the_repository(monkeypatch, flow, step, same):
    monkeypatch.setattr(ops_simple.core, "ROOT", str(st.REPO))
    offer = [{"id": name, "shape": "flow" if name.startswith("flow-") else "capability", "text": "x", "here": True} for name in (flow, step)]
    assert ops_simple.wider([answer(step, REST), answer(flow)], offer, True) == (1 if same else None)
    assert ops_simple.wider([answer(flow), answer(step, REST)], offer, False) == (0 if same else None)
    writer = step in ops_simple.plan.CODE_WRITERS
    assert ops_simple.wider([answer(flow), answer(step)], offer, True) == (0 if same and writer else None)
    assert ops_simple.wider([answer(flow), answer(step)], offer, False) is None
