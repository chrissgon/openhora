"""Tests of the stuck writer (PB23, I-5): an input a skill does not require never waits for a writer that cannot start on its own (a task planned behind a task that
failed or was cancelled, or behind one that is itself stuck); a required input still does, and an optional input still waits for a writer that can run. Pure:
runtime/plan.py `derive` and runtime/ops_waits.py `_graph`. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_derived_waits_stuck.py
"""
from __future__ import annotations

import standin_tree as st

plan = st.load("plan")
ops_waits = st.load("ops_waits")

PATH = "docs/marketing/analytics.md"
REAL = plan.skill_facts(str(st.REPO))      # the real skills' declared lists: NS43 made the analytics file an optional input of mkt-content-plan
# every other file the real skill reads exists in the project; only the analytics file has never been written
FACTS = {
    "mkt-content-plan": REAL["mkt-content-plan"],
    "mkt-analytics": REAL["mkt-analytics"],
    "demo-plan-strict": {"inputs": [PATH], "outputs": ["docs/marketing/calendar.md"], "required": {PATH}},
}


def test_the_real_skills_declare_the_analytics_file_as_an_optional_input_and_an_output():
    assert PATH in FACTS["mkt-content-plan"]["inputs"] and PATH not in FACTS["mkt-content-plan"]["required"]
    assert PATH in FACTS["mkt-analytics"]["outputs"]


def rows(ask_state, analyse_state="planned", skill="mkt-content-plan"):
    """Friday's request (1) with an ask (2, no skill) and an analyse task (3) behind it; Monday's request (4) with a plan task (5)."""
    return [
        {"id": 1, "parent_id": None, "state": "planned", "skill": None, "depends_on": [], "after_request": None},
        {"id": 2, "parent_id": 1, "state": ask_state, "skill": None, "depends_on": [], "after_request": None},
        {"id": 3, "parent_id": 1, "state": analyse_state, "skill": "mkt-analytics", "depends_on": [2], "after_request": None},
        {"id": 4, "parent_id": None, "state": "planned", "skill": None, "depends_on": [], "after_request": None},
        {"id": 5, "parent_id": 4, "state": "ready", "skill": skill, "depends_on": [], "after_request": None},
    ]


def waits_of(table, skill_row=5):
    nodes, open_requests, after_of = ops_waits._graph(table)
    return plan.derive(nodes, FACTS, lambda path: path != PATH, after_of=after_of, open_requests=open_requests, only=[skill_row])


def test_an_optional_input_never_waits_for_an_analyse_task_behind_a_failed_ask():
    got = waits_of(rows("failed"))
    assert got["waits"] == [] and got["missing"] == [] and got["cycles"] == []


def test_an_optional_input_never_waits_for_a_writer_behind_a_cancelled_task():
    assert waits_of(rows("cancelled"))["waits"] == []


def test_the_same_with_the_ask_still_waiting_is_a_wait():
    got = waits_of(rows("waiting"))
    assert [(w["ref"], w["awaited"], w["path"]) for w in got["waits"]] == [(5, 3, PATH)]


def test_the_same_with_the_input_required_is_a_wait_even_behind_a_failed_ask():
    got = waits_of(rows("failed", skill="demo-plan-strict"))
    assert [(w["ref"], w["awaited"], w["path"]) for w in got["waits"]] == [(5, 3, PATH)]


def test_a_planned_task_behind_a_stuck_one_is_stuck_too():
    table = rows("failed") + [{"id": 6, "parent_id": 1, "state": "planned", "skill": "mkt-analytics", "depends_on": [3], "after_request": None}]
    assert ops_waits._stuck(table) == {3, 6}
    nodes, _open, _after = ops_waits._graph(table)
    assert {n["ref"]: n["stuck"] for n in nodes if n["ref"] in (3, 5, 6)} == {3: True, 5: False, 6: True}
    assert waits_of(table)["waits"] == []


def test_a_ready_writer_and_a_running_writer_are_never_stuck():
    table = rows("done", analyse_state="ready")
    assert ops_waits._stuck(table) == set()
    assert [(w["awaited"], w["path"]) for w in waits_of(table)["waits"]] == [(3, PATH)]
