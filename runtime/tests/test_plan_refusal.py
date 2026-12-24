"""A skill a run would refuse at its start is refused when the plan is made (issue #1439): no card, no approval and no
task, and the reason is its own value of the record. Offline, on the stand-in tree of test_router_step.py."""
from __future__ import annotations

import os

import pytest

import standin_tree as st
from test_router_step import FLOW_REPLY, SKILL_REPLY, reply, requested, tree  # noqa: F401  (tree is a fixture)

ops = st.load("ops")
ops_core = st.load("ops_core")
plan = st.load("plan")
manifest = st.load("manifest")
flow_files = st.load("flow_files")


def without_manifest(tree, skill: str = "demo-writes") -> None:
    os.remove(manifest.path(str(tree["tree"]), skill))


@pytest.mark.parametrize("answer", [SKILL_REPLY, FLOW_REPLY], ids=["skill", "flow"])
def test_a_route_to_a_skill_with_no_manifest_opens_no_plan_and_creates_no_task(tree, answer):
    without_manifest(tree)
    path = str(tree["project"])
    request = requested(tree)
    reply(tree, answer)
    out = ops.route(path, request["request"])
    assert (out["kind"], out["ending"]) == ("question", "unclassified")
    item = ops.pending(path, out["pending_id"])
    assert item["kind"] == "question" and item["payload_sha256"] is None     # the person is told; nothing to approve
    assert item["body"] == st.load("ops_say").NOT_NAMED.format(request=request["request"])    # today's sentence
    assert item["payload"]["not_runnable"]["skill"] == "demo-writes"
    assert "has no runtime manifest" in item["payload"]["not_runnable"]["reason"]
    assert ops.status(path)["requests"][0]["tasks"] == []


def test_a_named_flow_with_such_a_skill_is_refused_with_its_name(tree):
    without_manifest(tree)
    path = str(tree["project"])
    request = requested(tree)
    with pytest.raises(ops_core.OpsError, match="no plan can be built: the skill demo-writes cannot be run yet"):
        ops.route(path, request["request"], flow="demo")
    assert ops.status(path)["requests"][0]["tasks"] == [] and ops.status(path)["pending"] == []


def test_one_delivery_that_cannot_be_run_leaves_the_others_planned():
    def routed(item, skill):
        return {"item": item, "reply": f"reply {skill}", "route": {"kind": "route", "line": skill,
                                                                  "checked": {"ok": True, "skill": skill}}}
    out = plan.combine({"id": 1, "title": "Two", "text": "- a\n- b"},
                       [routed("a", "biz-market-analysis"), routed("b", "core-research")], {}, {}, str(st.REPO), pack=[],
                       limits={"max_running": 1, "timeout_seconds": 60, "retries": 0}, past=[], imported={})
    assert [t["skill"] for t in out["tasks"]] == ["biz-market-analysis"]
    [left] = out["unrouted"]
    assert (left["item"], left["why"], left["not_runnable"]["skill"]) == (
        "b", "the skill core-research cannot be run yet", "core-research")
    assert "Not planned 1: b (the skill core-research cannot be run yet)" in out["plan"]["body"]


def test_every_skill_of_a_built_in_flow_can_be_planned():
    names = flow_files.names(str(st.REPO))
    assert names
    for name in names:
        for task in flow_files.load(name, str(st.REPO))["tasks"]:
            if not task.get("step"):
                plan.from_skill(task["skill"], task["title"], str(st.REPO))


def test_an_imported_skill_in_a_flow_plans_as_before():
    flow = {"flow": "own", "title": "Own", "tasks": [{"key": "a", "skill": "ops-tidy-notes", "title": "Tidy",
                                                      "text": "tidy.", "depends_on": [], "milestone": False}]}
    assert plan.from_flow(flow, str(st.REPO), []) == [
        {"key": "a", "skill": "ops-tidy-notes", "title": "Tidy", "text": "tidy.", "depends_on": [],
         "milestone": False, "mandatory_milestone": False, "web": False, "imported": True}]
