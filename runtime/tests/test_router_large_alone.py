"""Work the router gives to one skill alone, tests for example, that is too large for it (package REAL-JOB-2-REPAIRS-1): the size
is read from the request and the plan is of the flow that does the same work to its pull request. A small one stays one task. The
stand-in lab of test_change_level_runs.py: no model and no container.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_router_large_alone.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
from test_change_level_runs import keys, sized, world  # noqa: F401  (world is a fixture)
from test_chat import tree as chat_tree  # noqa: F401  (the fixtures)
from test_simple_route_runs import item, ops, ops_simple, route, row, said, world as routed_world  # noqa: F401

ALONE, REST = "demo-writes", "Run them with the other tests in CI."


@pytest.fixture(autouse=True)
def large(monkeypatch):
    monkeypatch.setattr(ops_simple, "LARGE_FLOWS", {ALONE: "demo"}, raising=False)


def planned(world, first, second=None, rest="", third="") -> tuple:
    world["lab"].size(first, second)
    out = route(world, said(ALONE, rest=rest), second=[said(ALONE, rest=third or rest)])
    return out, item(world, out["pending_id"])


def test_a_large_one_is_the_flow_with_its_size_and_a_choice_of_it(world):
    out, decision = planned(world, sized("large", why="forty files"))
    payload = decision["payload"]
    assert keys(payload) == ["a", "b", "c"] and payload["route"]["line"] == "Route: flow-demo (flow, ready)"
    assert (payload["levels"][0]["level"], payload["levels"][0]["why"]) == ("large", "forty files")
    assert row(world, out["run_id"])["tokens"] == 220 and len(world["lab"].calls) == 4
    changed = ops.plan_level(world["path"], out["pending_id"], payload["plan_sha256"], "standard")
    assert keys(item(world, changed["pending_id"])["payload"]) == ["a", "b"]


OTHER = "Announce it on the invented company's page and update the price table."


@pytest.mark.parametrize("size, steps", [("standard", ["a", "b"]), ("large", ["a", "b", "c"])])
@pytest.mark.parametrize("rest", [REST, OTHER])
def test_one_that_leaves_a_part_is_the_flow_and_the_part_is_still_said(world, size, steps, rest):
    out, decision = planned(world, sized(size), rest=rest)
    assert keys(decision["payload"]) == steps
    assert f"Not planned: {rest}" in decision["body"] and [u["reply"] for u in decision["payload"]["unrouted"]] == [rest]
    changed = ops.plan_level(world["path"], out["pending_id"], decision["payload"]["plan_sha256"], "large" if size == "standard" else "standard")
    assert f"Not planned: {rest}" in item(world, changed["pending_id"])["body"], "a change of the size keeps it"


@pytest.mark.parametrize("first, second, rest", [
    (sized("small"), None, ""), (sized("small"), None, REST), (sized("standard"), None, ""),
    (sized("small", True), None, REST),                                    # small, and it touches security
    (sized("large"), "not json", REST), ("not json", None, REST), ("raise", None, REST)])
def test_a_small_one_and_one_whose_size_is_not_known_stay_one_task(world, first, second, rest):
    out, decision = planned(world, first, second, rest)
    payload = decision["payload"]
    assert keys(payload) == [ALONE] and "levels" not in payload and not {"level", "security"} & set(payload["route"])
    assert ("Not planned: " + REST in decision["body"]) == bool(rest)
    assert [t["skill"] for t in payload["tasks"]] == [ALONE] and out["kind"] == "plan"


def test_a_large_one_that_touches_security_keeps_every_step(world):
    _, decision = planned(world, sized("large", True), sized("small"))
    [entry] = decision["payload"]["levels"]
    assert (entry["level"], entry["security"], entry["reason"]) == ("large", True, "LEVEL_SECURITY")


def test_a_skill_that_is_not_of_the_file_reads_no_size(world):
    world["lab"].size(sized("large"))
    out = route(world, said("demo-asks"))
    assert keys(item(world, out["pending_id"])["payload"]) == ["demo-asks"] and world["lab"].asked() == []


def test_where_the_switch_is_off_or_the_project_lacks_the_flow_nothing_changes(world, monkeypatch, tmp_path):
    monkeypatch.setattr(ops_simple, "LARGE_FLOWS", {ALONE: "no-such-flow"})
    _, decision = planned(world, sized("large"))
    assert keys(decision["payload"]) == [ALONE] and world["lab"].asked() == []
    monkeypatch.setattr(ops_simple, "LARGE_FLOWS", {ALONE: "demo"})
    world["switch"].unlink()
    _, decision = planned(world, sized("large"))
    assert keys(decision["payload"]) == [ALONE] and world["lab"].asked() == []


def test_the_file_names_skills_and_flows_with_a_choice_of_size():
    held = json.loads((st.REPO / "runtime" / "large_flows.json").read_text(encoding="utf-8"))
    assert {"eng-integration-tests", "eng-unit-tests"} <= set(held)
    for skill, flow in held.items():
        assert (st.REPO / "skills" / skill / "SKILL.md").is_file(), skill
        data = ops_simple.flow_files.levels_of(flow, str(st.REPO))
        assert data and data["tasks"][-1]["skill"] == "ops-pull-request", flow
        assert len({tuple(keys) for keys in data["by_level"].values()}) > 1, flow
