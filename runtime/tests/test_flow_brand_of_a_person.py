"""Tests of the brand-of-a-person flow file (flows/brand-of-a-person.json, #905): a person's profile, then the strategy,
the identity, the voice and the guide that stand on it, started by name with the platform the person posts on. No model call.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_flow_brand_of_a_person.py
"""
from __future__ import annotations

import datetime

import pytest

import flow_kit as kit
import standin_tree as st

plan = st.load("plan")
flow_files = st.load("flow_files")
router = st.load("router")
simple_router = st.load("simple_router")
NAME = "brand-of-a-person"
SPEC = [
    ("profile", "brand-profile", [], True),
    ("strategy", "brand-strategy", ["profile"], True),
    ("identity", "brand-identity", ["strategy"], True),
    ("voice", "brand-voice", ["profile", "strategy"], False),
    ("guidelines", "brand-guidelines", ["profile", "strategy", "identity", "voice"], True),
]
WRITES = {"profile": "docs/brand/profile.md", "strategy": "docs/brand/strategy.md", "identity": "docs/brand/identity.md",
          "voice": "docs/brand/voice.md", "guidelines": "docs/brand/guidelines.md"}
NOW = datetime.datetime(2026, 12, 28, 12, 0, tzinfo=datetime.timezone.utc)


def bound(platform: str = "linkedin") -> dict:
    return flow_files.bind(flow_files.load(NAME, kit.ROOT), {"platform": platform}, NOW)["flow"]


def test_the_flow_file_lists_the_five_tasks_in_order():
    flow = flow_files.load(NAME, kit.ROOT)
    assert flow["title"] == "Brand of a person" and NAME in flow_files.names(kit.ROOT)
    assert [(t["key"], t["skill"], t["depends_on"], t["milestone"]) for t in flow["tasks"]] == SPEC


def test_choosing_the_flow_builds_the_plan_of_its_specification_and_every_task_has_the_brand_agent():
    skills = [s for _key, s, _deps, _stop in SPEC]
    tasks = plan.from_flow(bound(), kit.ROOT, kit.pack("brand"))
    assert [(t["key"], t["skill"], t["depends_on"]) for t in tasks] == [(k, s, d) for k, s, d, _ in SPEC]
    agents = {name: kit.pack(name) for name in (*kit.AGENT_PACKS, "brand", "business")}
    assert {s: plan.agent_of(s, agents) for s in skills} == {s: "brand" for s in skills}
    assert router.check_route({"name": f"flow-{NAME}", "shape": "flow", "state": "ready"}, flow_files.names(kit.ROOT),
                              kit.pack("brand")) == {"ok": True, "flow": NAME}
    with pytest.raises(plan.PlanError):
        plan.from_flow(bound(), kit.ROOT, [s for s in kit.pack("brand") if s != "brand-profile"])


def test_the_platform_is_required_and_is_in_the_texts_of_the_tasks_that_stop_without_it():
    flow = flow_files.load(NAME, kit.ROOT)
    assert set(flow["params"]) == {"platform"} and flow["params"]["platform"].get("default") is None
    with pytest.raises(flow_files.FlowError, match="platform"):
        flow_files.bind(flow, {}, NOW)
    text = {t["key"]: t["text"] for t in bound()["tasks"]}
    assert [k for k, v in text.items() if "Platform: linkedin." in v] == ["profile", "strategy", "identity"]


def test_the_flow_passes_the_dependency_rule_and_the_validators_flow_checks():
    kit.passes_validator(NAME)


def test_each_task_names_the_file_it_writes():
    text = {t["key"]: t["text"] for t in flow_files.load(NAME, kit.ROOT)["tasks"]}
    assert set(WRITES) == set(text) and all(WRITES[key] in text[key] for key in text)


def test_the_flow_names_no_project_no_person_no_skill_and_no_tool():
    kit.names_nothing(NAME)


def test_the_light_router_waits_for_nothing_because_the_flow_needs_a_parameter():
    assert simple_router.waiting({}, kit.ROOT) == []
