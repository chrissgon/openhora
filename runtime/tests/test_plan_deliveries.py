"""Tests of several deliveries in one request, the brief, and sub-tasks inside the plan's limits (stage 6, WP-6.5):
runtime/plan.py (split, combine, backlog_tasks, subtasks) and what runtime/ops.py does with them (route, release).
Offline: the stand-in tree of standin_tree.py, with a stand-in router, brief and backlog skill; invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_plan_deliveries.py
"""
from __future__ import annotations

import itertools
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import phrase_kit as pk
import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
plan = st.load("plan")
phrases = st.load("phrases")
router = st.load("router")

FIXTURE_BACKLOG = Path(__file__).resolve().parent / "fixtures" / "backlog.md"
TASK_SCRIPT = st.REPO / "skills" / "eng-implement" / "scripts" / "task.py"
PACKS = {"planning": ["core-clarify", "core-orchestrator"], "biz": ["demo-asks", "demo-writes"],
         "product": ["product-backlog"], "code": ["eng-implement"], "other": ["demo-code"]}
AGENTS = {"planning": {"pack": "planning", "max_runs_per_day": 10}, "business": {"pack": "biz", "max_runs_per_day": 10}, "product": {"pack": "product", "max_runs_per_day": 10},
          "code": {"pack": "code", "max_runs_per_day": 10}}

# The stand-in router answers with reply-<word>.md when <word> is in its prompt (else router-reply.md), and with
# reroute-reply.md when the prompt holds the brief. The brief skill writes a brief and names another path in
# its reply; the backlog skill writes the fixture backlog.
BRANCHES = r'''
if [ "$skill" = core-orchestrator ]; then
  reply="$here/router-reply.md"
  for f in "$here"/reply-*.md; do [ -f "$f" ] || continue; k=$(basename "$f" .md); k=${k#reply-}; grep -q "$k" "$prompt" && reply="$f"; done
  if grep -q '"brief": "' "$prompt" && [ -f "$here/reroute-reply.md" ]; then reply="$here/reroute-reply.md"; fi
  cp "$reply" "$out/response.md"
  exit 0
fi
if [ "$skill" = core-clarify ]; then
  mkdir -p "$cwd/docs/workbench/briefs"
  printf '# Brief: topic\n\n- Owner: core-clarify\n- Status: draft\n' > "$cwd/docs/workbench/briefs/topic.md"
  printf '## Clarified: topic\n- Brief: docs/workbench/briefs/elsewhere.md (2 decisions, 0 open questions)\n' > "$out/response.md"
  exit 0
fi
if [ "$skill" = product-backlog ]; then
  mkdir -p "$cwd/docs/product"
  cp "$here/backlog.md" "$cwd/docs/product/backlog.md"
  printf -- '- Backlog: docs/product/backlog.md (Status: draft)\n' > "$out/response.md"
  exit 0
fi
'''
FLOW = "Route: flow-demo (flow, pending)\nWhy: a market question\nNext: the market task.\n"
WRITES = "Route: demo-writes (capability, ready)\nWhy: a profile\nNext: the profile.\n"
CLARIFY = "Route: core-clarify (capability, ready)\nWhy: the request is loose\nNext: the brief.\n"
BACKLOG = "Route: product-backlog (capability, ready)\nWhy: a backlog\nNext: the backlog.\n"
OUTSIDE = "Route: demo-code (capability, ready)\nWhy: a change\nNext: the change.\n"
PROSE = "This could be several things; I would need to know more about the audience first.\n"


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    bench = built["tree"]
    st.skill(bench, router.ROUTER_SKILL, "docs/workbench/state.md", "")
    st.skill(bench, "core-clarify", "docs/workbench/state.md", "docs/workbench/briefs/<topic>.md")
    st.skill(bench, "product-backlog", "docs/workbench/state.md", "docs/product/backlog.md")
    st.skill(bench, "eng-implement", "docs/workbench/state.md", "")
    shutil.copyfile(TASK_SCRIPT, bench / "skills" / "eng-implement" / "scripts" / "task.py")
    shutil.copyfile(FIXTURE_BACKLOG, built["adapter"] / "backlog.md")
    script = built["adapter"] / "run-prompt.sh"
    text = st.ADAPTER.replace("for name in demo-asks demo-writes;",
                              "for name in demo-asks demo-writes core-orchestrator core-clarify product-backlog;")
    script.write_text(text.replace('case "$skill" in', BRANCHES + 'case "$skill" in', 1), encoding="utf-8")
    monkeypatch.setattr(ops_core, "ROOT", str(bench))
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: list(PACKS[pack]))
    configure(built, AGENTS)
    return built


def configure(tree, agents) -> None:
    path = tree["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["area_agents"] = agents
    path.write_text(json.dumps(raw), encoding="utf-8")
    project = str(tree["project"])
    ops.accept_config(project, ops.project_config.load(project)["sha256"])


def reply(tree, text: str, name: str = "router-reply.md") -> None:
    (tree["adapter"] / name).write_text(text, encoding="utf-8")


def routed(tree, text: str) -> dict:
    path = str(tree["project"])
    return ops.route(path, ops.request(path, text, title="Invented request")["request"])


def prompt_of(tree, run_id: int) -> str:
    return (tree["data"] / "task-runs" / str(run_id) / "prompt.md").read_text(encoding="utf-8")


def approve(tree, pending_id: int) -> dict:
    path = str(tree["project"])
    return ops.approve(path, pending_id, ops.pending(path, pending_id)["payload"]["plan_sha256"])


def run_and_release(tree) -> dict:
    path = str(tree["project"])
    ran = ops.run_next(path)
    assert ran["status"] == "ok" and ran["pending_id"], ran
    return ops.release(path, ran["pending_id"])


TWO = "We are an invented studio.\n- alpha: which market to go after\n- beta: who buys first\n"


# --- the split ------------------------------------------------------------------------------------------------------


def data_of(prompt: str) -> dict:
    """The data line of a prompt of the light router."""
    return json.loads(next(line for line in prompt.split("\n") if line.startswith('{"request"')))


def test_a_request_without_a_list_is_one_delivery(tree):
    one = "Tell me which market to go after.\n- only one listed line\nWe sell to clinics."
    assert plan.split(one) == {"preamble": "", "items": [one]}
    assert plan.split("plain") == {"preamble": "", "items": ["plain"]}
    reply(tree, FLOW)
    out = routed(tree, one)
    assert st.calls(tree["adapter"]) == ["core-orchestrator 1", "core-orchestrator 2"]
    payload = ops.pending(str(tree["project"]), out["pending_id"])["payload"]
    assert [t["key"] for t in payload["tasks"]] == ["market", "profile"]  # stage 3's keys: no delivery prefix
    assert [t["agent"] for t in payload["tasks"]] == ["business", "business"]
    assert payload["deliveries"] == [{"item": one, "route": "Route: flow-demo (flow, ready)",
                                      "tasks": ["market", "profile"], "reroute_after": None}]
    assert payload["unrouted"] == [] and payload["flow"] == "demo"
    assert payload["estimate"]["runs"] == 4 and "2 runs per task" in payload["estimate"]["formula"]


def test_each_listed_line_is_one_delivery_and_the_rest_is_its_context(tree):
    assert plan.split(TWO) == {"preamble": "We are an invented studio.",
                               "items": ["alpha: which market to go after", "beta: who buys first"]}
    reply(tree, FLOW, "reply-alpha.md")
    reply(tree, WRITES, "reply-beta.md")
    out = routed(tree, TWO)
    assert out["kind"] == "plan" and out["deliveries"] == 2 and len(out["runs"]) == 2
    first, second = (data_of(prompt_of(tree, run))["request"] for run in out["runs"])
    assert first == "We are an invented studio.\n\nalpha: which market to go after" and "beta" not in first
    assert second == "We are an invented studio.\n\nbeta: who buys first" and "alpha" not in second


def test_more_deliveries_than_the_limit_are_refused_before_any_run(tree):
    many = "Context.\n" + "".join(f"- item {n}\n" for n in range(plan.MAX_DELIVERIES + 1))
    with pytest.raises(ValueError):
        plan.split(many)
    path = str(tree["project"])
    request = ops.request(path, many, title="Too many")["request"]
    with pytest.raises(ops.OpsError) as refused:
        ops.route(path, request)
    assert refused.value.code == 2 and str(plan.MAX_DELIVERIES) in str(refused.value)
    assert st.calls(tree["adapter"]) == [] and ops.pending(path)["pending"] == []


JOB = """# The export leaves out a group

**Problem.** The export of the invented studio leaves out the customers of one group.

- a customer with no address
- a customer with two addresses

**Steps**

- read the groups once
- keep the order

## Done when

""" + "".join(f"- check {n} holds\n" for n in range(20))


def test_a_long_description_of_one_job_with_lists_in_it_is_one_delivery(tree):
    assert plan.split(JOB) == {"preamble": "", "items": [JOB]}
    reply(tree, FLOW)
    out = routed(tree, JOB)
    item = ops.pending(str(tree["project"]), out["pending_id"])
    [delivery] = item["payload"]["deliveries"]
    assert item["payload"]["joined"] is True and phrases.en("PLAN_READ_AS_ONE") in item["body"].splitlines()[:4], "the card says that it was read as one"
    assert delivery["item"].strip() == JOB.strip() and data_of(prompt_of(tree, out["run_id"]))["request"].count("- check") == 20


@pytest.mark.parametrize("text, items", [
    ("# This week\n\nWe are an invented studio.\n\n- write the post\n- fix the page\n", 2),            # one list under a heading: deliveries, as before
    ("# This week\n- write the post\n  with a picture\n\n- fix the page\n\nWe sell to clinics.\n", 2),   # a wrapped item, an empty line and a last word do not cut the list
    ("Marketing:\n- write the post\nCode:\n- fix the page\n", 2),                                     # no heading: as before
    ("## Marketing\n- write the post\n\n## Code\n- fix the page\n", 1),                                # two lists under headings: one description
    ("# This week\n\n- write the post about\nthe opening\n- fix the page\n", 2),                      # an item that wraps onto a line that is not indented
    ("# This week\n- a\n\nAnd, apart from that:\n- b\n", 1),                                        # a text line after a blank one ends a list
    ("# This week\n- a\n\n~~~\nx\n~~~\n\n- b\n", 2),                                               # a block of code ends no list
    ("Do these:\n```\n- a\n- b\n```\n", 2),                                                         # a list pasted in a block: no delivery is lost
    ("```\n# This week\n- a\n\n## Then\n- b\n```\n", 2),                                            # the whole message in a block: its headings are none
    ("- a\n```\n- b\n```\n", 2),
    ("# This week\n- a\n```\n- b\n```\n", 2),
    ("- a\n- b\n```\n- c\n```\n", 3),
    ("```\n- a\n- b\n\nRun this:\n```\nls\n```\n", 2),                                             # a forgotten mark, and a normal block further down
    ("Apply this:\n```\n--- a/x\n+++ b/x\n- old\n+ new\n- older\n```\n", 2),                      # a pasted diff, no heading: as before
    ("Run this:\n```\n# a comment\n```\n- a\n\nand\n- b\n", 2),                                   # the comment of a script is no heading
    ("# The job\n\n- a\n\n```\n# a comment\n- x\n```\n\n## Done when\n\n- b\n", 1),                 # headings, lists in two places and a script: one job
    ("#urgent write these\n- a\nand\n- b\n", 2)])                                                     # a word with # is no heading
def test_what_is_a_list_of_deliveries_and_what_is_one_job(text, items):
    assert len(plan.split(text)["items"]) == items and plan.joined(text) is (items == 1)


def test_no_line_of_a_list_stops_being_a_delivery_in_silence():
    """Every "- " line is a delivery, wherever it stands, or the request was read as one job, which its plan says (PLAN_READ_AS_ONE)."""
    parts = ["# A heading\n", "- a\n", "- b\n", "```\n", "\n", "Some text.\n"]
    for length in range(1, 6):
        for made in itertools.product(parts, repeat=length):
            text = "".join(made)
            listed = [line[2:] for line in text.splitlines() if line.startswith("- ")]
            if plan.joined(text):
                assert len(listed) > 1 and plan.split(text)["items"] == [text], text
            else:
                assert plan.split(text)["items"] == (listed if len(listed) > 1 else [text]), text


@pytest.mark.parametrize("tag", ["en", "pt-BR"])
def test_the_conversation_says_that_a_request_was_read_as_one_job_and_only_then(tree, tag):
    path, note = str(tree["project"]), phrases.TABLE[tag]["PLAN_READ_AS_ONE"]
    configure(tree, {**AGENTS, "planning": {**AGENTS["planning"], "max_runs_per_day": 60, "max_usd_per_day": 9.0}})
    reply(tree, FLOW)
    with phrases.scope(tag):
        assert note in ops.say(path, "# This week\n\n- write the post\n\n## Then\n\n- fix the page\n", channel="terminal")["reply"].splitlines()
        assert note not in ops.say(path, "write the post of the week", channel="terminal")["reply"]


@pytest.mark.parametrize("tag", ["en", "pt-BR"])
def test_the_refusal_of_a_long_list_says_what_to_do_in_the_persons_language(tree, tag):
    path = str(tree["project"])
    request = ops.request(path, "".join(f"- item {n}\n" for n in range(9)), title="Too many")["request"]
    with phrases.scope(tag), pytest.raises(ops.OpsError) as refused:
        ops.route(path, request)
    assert str(refused.value) == phrases.TABLE[tag]["REQUEST_LISTS_TOO_MANY"].format(n=9, limit=8)
    assert plan.split("".join(f"* item {n}\n" for n in range(9)))["preamble"] == "" and len(plan.split("* a\n* b\n")["items"]) == 1, "what it says works"


def test_deliveries_are_chained_in_the_order_listed(tree):
    reply(tree, FLOW, "reply-alpha.md")
    reply(tree, WRITES, "reply-beta.md")
    path = str(tree["project"])
    out = routed(tree, TWO)
    item = ops.pending(path, out["pending_id"])
    payload = item["payload"]
    # The deliveries keep their order, but no longer wait for each other by position: the second one depends on the
    # first one's task only because the stand-in skill demo-writes reads what the market task's skill writes (the
    # artifact contract, plan._contract_deps).
    assert [(t["key"], t["depends_on"], t["agent"]) for t in payload["tasks"]] == [
        ("d1-market", [], "business"), ("d1-profile", ["d1-market"], "business"),
        ("d2-demo-writes", ["d1-market"], "business")]
    assert [d["tasks"] for d in payload["deliveries"]] == [["d1-market", "d1-profile"], ["d2-demo-writes"]]
    assert payload["flow"] == plan.DELIVERIES_FLOW and item["title"] == "Plan: 2 deliveries (3 tasks)"
    assert "flows/deliveries.json" not in item["body"] and "Estimate: 6 runs (" in item["body"]      # the stored card is English only (runtime/plan.py); the formula follows in parentheses
    approved = approve(tree, out["pending_id"])
    assert [(t["key"], t["state"]) for t in approved["tasks"]] == [
        ("d1-market", "ready"), ("d1-profile", "planned"), ("d2-demo-writes", "planned")]
    agents = [t["agent"] for t in ops_core.context(path)["store"].tasks_list(ops_core.context(path)["conn"]) if t["parent_id"]]
    assert agents == ["business", "business", "business"]


def test_an_item_the_router_did_not_route_reaches_the_person_with_the_whole_reply(tree):
    reply(tree, FLOW, "reply-alpha.md")
    reply(tree, PROSE, "reply-beta.md")
    path = str(tree["project"])
    out = routed(tree, TWO)
    item = ops.pending(path, out["pending_id"])
    assert out["unrouted"] == 1 and [t["key"] for t in item["payload"]["tasks"]] == ["d1-market", "d1-profile"]
    assert item["payload"]["unrouted"] == [{"item": "beta: who buys first", "why": "the router names no route (unusable, unusable)", "reply": "Route: none"}]
    assert "Route: none" in item["body"] and "Not planned 1: beta: who buys first" in item["body"]
    # Nothing routed at all: one question, with every reply whole.
    reply(tree, PROSE, "reply-alpha.md")
    none = routed(tree, TWO)
    asked = ops.pending(path, none["pending_id"])
    assert (none["kind"], asked["kind"]) == ("question", "question") and pk.said(asked["title"], "TITLE_NO_DELIVERY_ROUTED")
    pk.assert_said(asked["body"], "BODY_NOT_NAMED", request=none["request"])
    assert asked["payload"]["raw"].count("Route: none") == 2 and asked["payload"]["actions"] == ["choose-flow", "cancel"]


def test_a_skill_outside_every_enabled_agent_s_pack_is_never_planned(tree):
    reply(tree, FLOW, "reply-alpha.md")
    reply(tree, OUTSIDE, "reply-beta.md")
    path = str(tree["project"])
    out = routed(tree, TWO)
    payload = ops.pending(path, out["pending_id"])["payload"]
    assert "demo-code" not in [t["skill"] for t in payload["tasks"]]
    assert payload["unrouted"][0]["why"] == "the skill demo-code is not in the pack of the agents in scope"
    # A disabled agent's pack is out of scope too.
    configure(tree, {**AGENTS, "business": {"pack": "biz", "enabled": False}})
    reply(tree, WRITES, "reply-alpha.md")
    reply(tree, BACKLOG, "reply-beta.md")
    later = ops.pending(path, routed(tree, TWO)["pending_id"])["payload"]
    assert [t["skill"] for t in later["tasks"]] == ["product-backlog"] and len(later["unrouted"]) == 1
    # Combine refuses a skill two enabled agents own, by name.
    with pytest.raises(ValueError) as twice:
        plan.agent_of("demo-asks", {"business": ["demo-asks"], "other": ["demo-asks"]})
    assert "demo-asks" in str(twice.value) and "business, other" in str(twice.value)


def test_a_route_to_clarify_plans_one_brief_task_and_routes_again_after_its_release(tree):
    reply(tree, CLARIFY)
    reply(tree, FLOW, "reroute-reply.md")
    path = str(tree["project"])
    out = routed(tree, "Make the invented studio known.")
    payload = ops.pending(path, out["pending_id"])["payload"]
    assert [(t["key"], t["skill"], t["milestone"], t["agent"]) for t in payload["tasks"]] == [
        ("brief", "core-clarify", True, "planning")]
    assert payload["deliveries"][0]["reroute_after"] == "brief"
    approve(tree, out["pending_id"])
    released = run_and_release(tree)
    after = released["after"]["reroute"]
    assert after["routed"] is True and st.calls(tree["adapter"])[-1] == "core-orchestrator 4"
    accept = ops.pending(path, after["pending_id"])
    assert accept["kind"] == "acceptance" and accept["payload"]["what"] == "subtasks"
    assert [(t["key"], t["depends_on"]) for t in accept["payload"]["tasks"]] == [
        ("d1-market", ["brief"]), ("d1-profile", ["d1-market"])]
    added = ops.approve(path, after["pending_id"])
    assert [(t["key"], t["state"]) for t in added["added"]] == [("d1-market", "ready"), ("d1-profile", "planned")]


def test_the_route_after_a_brief_carries_the_preamble_and_is_decided(tree, monkeypatch):
    reply(tree, CLARIFY, "reply-alpha.md")
    reply(tree, WRITES, "reply-beta.md")
    reply(tree, FLOW, "reroute-reply.md")
    path = str(tree["project"])
    out = routed(tree, TWO)
    approve(tree, out["pending_id"])
    simple_route, seen = st.load("ops_simple_route"), []
    real = simple_route.run
    monkeypatch.setattr(simple_route, "run", lambda *a, **k: seen.append((a[2], k["decided"], k["brief"])) or real(*a, **k))
    run_and_release(tree)
    [(text, decided, brief)] = seen
    assert text == "We are an invented studio.\n\nalpha: which market to go after" and decided is True and brief.startswith("# Brief: topic")


def test_the_brief_s_path_comes_from_the_returned_files_never_from_the_reply(tree):
    reply(tree, CLARIFY)
    reply(tree, FLOW, "reroute-reply.md")
    path = str(tree["project"])
    out = routed(tree, "Make the invented studio known.")
    approve(tree, out["pending_id"])
    after = run_and_release(tree)["after"]["reroute"]
    prompt = prompt_of(tree, after["run_id"])
    data = data_of(prompt)
    assert data["request"] == "Make the invented studio known." and "elsewhere.md" not in prompt
    assert data["brief"] == (tree["project"] / "docs" / "workbench" / "briefs" / "topic.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("held", [(False, True, False), (True, False, True), (False, False, True)])
def test_the_use_of_a_second_route_says_what_its_own_prompt_held(tree, monkeypatch, held):
    """The route, the brief and the second route of one request each read the project's instructions at their own start."""
    ops_runs, calls = st.load("ops_runs"), []
    monkeypatch.setattr(ops_runs, "_record", lambda args: calls.append(args) or subprocess.CompletedProcess(args, 0, "0a1b2c3d\n", ""))
    file = tree["project"] / "docs" / "workbench" / "instructions.md"
    put = lambda there: file.write_text("Never name a competitor.\n" if there else "", encoding="utf-8")
    path = str(tree["project"])
    reply(tree, CLARIFY)
    reply(tree, FLOW, "reroute-reply.md")
    put(held[0])
    first = routed(tree, "Tell me which market to go after.")
    approve(tree, first["pending_id"])
    put(held[1])
    brief = ops.run_next(path)
    put(held[2])
    again = ops.release(path, brief["pending_id"])["after"]["reroute"]
    assert again["routed"] is True
    said = [args[args.index("--instructions-present") + 1] for args in calls]
    assert said == [str(held[1]).lower()], "the light router records no use: the brief's task alone does"
    assert ["Never name a competitor." in prompt_of(tree, run["run_id"]) for run in (first, brief, again)] == list(held)


def test_a_second_route_to_clarify_is_not_followed(tree):
    reply(tree, CLARIFY)
    reply(tree, CLARIFY, "reroute-reply.md")
    path = str(tree["project"])
    out = routed(tree, "Make the invented studio known.")
    approve(tree, out["pending_id"])
    after = run_and_release(tree)["after"]["reroute"]
    assert after["routed"] is False and "routed again once" in after["why"]
    shown = ops.pending(path, after["pending_id"])
    assert shown["kind"] == "acceptance" and shown["payload"]["what"] == "deliveries"
    assert CLARIFY.split("\n")[0] in shown["body"]
    assert [c for c in st.calls(tree["adapter"]) if c.startswith("core-orchestrator")] == [
        "core-orchestrator 1", "core-orchestrator 2", "core-orchestrator 3", "core-orchestrator 4"]  # never a third run
    ops.approve(path, after["pending_id"])
    assert ops.run_next(path)["reason"] == "no task is ready"


# --- the backlog's sub-tasks --------------------------------------------------------------------------------------------


def test_the_backlog_reader_runs_the_script_eng_implement_ships_in_a_subprocess_and_loads_none_of_it():
    keys = [t["key"] for t in plan.backlog_tasks(str(FIXTURE_BACKLOG))]
    assert keys == ["t-ex-2", "t-ex-3", "t-ex-4"]
    first = plan.backlog_tasks(str(FIXTURE_BACKLOG))[0]
    assert first == {"key": "t-ex-2", "skill": "eng-implement", "title": "T-ex-2: Add the list of example items",
                     "text": "implement task T-ex-2 of docs/product/backlog.md.", "depends_on": [], "milestone": False}
    assert not [m for m in sys.modules if "eng_implement" in m], "the skill's script was loaded here"
    with pytest.raises(ValueError):
        plan.backlog_tasks(str(FIXTURE_BACKLOG.parent / "no-such-backlog.md"))
    with pytest.raises(ValueError):                      # a checkout whose skill has no script: the read fails, loudly
        plan.backlog_tasks(str(FIXTURE_BACKLOG), root=str(FIXTURE_BACKLOG.parent))


def test_backlog_tasks_that_are_done_are_not_proposed_and_dependencies_are_kept():
    found = {t["key"]: t["depends_on"] for t in plan.backlog_tasks(str(FIXTURE_BACKLOG))}
    assert "t-ex-1" not in found  # done
    assert found == {"t-ex-2": [], "t-ex-3": ["t-ex-2"], "t-ex-4": ["t-ex-3"]}  # a done dependency is dropped


def test_backlog_tasks_keep_the_order_of_the_file_whatever_the_order_the_ids_are_mentioned_in(tmp_path):
    backlog = tmp_path / "backlog.md"
    backlog.write_text("# Backlog\n\n- T-ex-1: First\n  Depends on: T-ex-3, T-zz-9\n  Status: todo\n\n"
                       "- T-ex-3: Third\n  Depends on: none\n\n- T-ex-2: Second\n  Depends on: T-ex-1\n", encoding="utf-8")
    found = {t["key"]: t["depends_on"] for t in plan.backlog_tasks(str(backlog))}
    assert list(found) == ["t-ex-1", "t-ex-3", "t-ex-2"]
    assert found == {"t-ex-1": ["t-ex-3"], "t-ex-3": [], "t-ex-2": ["t-ex-1"]}  # an id the file does not define is dropped


def backlog_request(tree) -> int:
    reply(tree, BACKLOG)
    out = routed(tree, "Write the invented product's backlog.")
    payload = ops.pending(str(tree["project"]), out["pending_id"])["payload"]
    assert payload["limits"]["subtask_skills"] == ["eng-implement"] and payload["limits"]["max_subtasks"] == 20
    approve(tree, out["pending_id"])
    return out["request"]


def test_sub_tasks_inside_the_plan_s_limits_are_created_without_a_new_approval(tree):
    path = str(tree["project"])
    request = backlog_request(tree)
    after = run_and_release(tree)["after"]["subtasks"]
    assert after["pending_id"] is None and len(after["created"]) == 3
    rows = [t for t in ops_core.context(path)["store"].tasks_list(ops_core.context(path)["conn"], request) if t["parent_id"]]
    assert [(t["key"], t["state"], t["agent"]) for t in rows][1:] == [
        ("t-ex-2", "ready", "code"), ("t-ex-3", "planned", "code"), ("t-ex-4", "planned", "code")]
    assert [p for p in ops.pending(path)["pending"] if p["kind"] == "acceptance"] == []


def test_sub_tasks_beyond_the_limits_wait_for_the_person_s_acceptance(tree, monkeypatch):
    path = str(tree["project"])
    monkeypatch.setattr(plan, "SUBTASKS_PER_PLAN", 1)
    reply(tree, BACKLOG)
    out = routed(tree, "Write the invented product's backlog.")
    assert ops.pending(path, out["pending_id"])["payload"]["limits"]["max_subtasks"] == 1
    approve(tree, out["pending_id"])
    after = run_and_release(tree)["after"]["subtasks"]
    assert len(after["created"]) == 1
    asked = ops.pending(path, after["pending_id"])
    assert asked["kind"] == "acceptance" and asked["payload"]["what"] == "subtasks"
    assert [t["key"] for t in asked["payload"]["tasks"]] == ["t-ex-3", "t-ex-4"]  # beyond the cap, with its dependent
    accepted = ops.approve(path, after["pending_id"])
    assert [t["key"] for t in accepted["added"]] == ["t-ex-3", "t-ex-4"]


def test_the_limits_are_read_from_the_approved_plan_and_nowhere_else(tree, monkeypatch):
    assert plan.subtasks({}, 0, [{"key": "a", "skill": "eng-implement", "depends_on": []}]) == {
        "create": [], "ask": [{"key": "a", "skill": "eng-implement", "depends_on": []}]}
    path = str(tree["project"])
    backlog_request(tree)
    monkeypatch.setattr(plan, "SUBTASKS_PER_PLAN", 0)  # after the approval: the plan's payload holds 20
    after = run_and_release(tree)["after"]["subtasks"]
    assert len(after["created"]) == 3 and after["pending_id"] is None
    assert os.path.isfile(os.path.join(path, "docs", "product", "backlog.md"))


def test_the_acceptance_card_of_a_delivery_routed_again_after_its_brief_shows_the_language_line(tree):
    reply(tree, CLARIFY)
    reply(tree, FLOW, "reroute-reply.md")
    path = str(tree["project"])
    made = ops.request(path, "Make the invented studio known.", title="Invented request", language="es")
    out = ops.route(path, made["request"])
    approve(tree, out["pending_id"])
    after = run_and_release(tree)["after"]["reroute"]
    accept = ops.pending(path, after["pending_id"])
    assert "Language of the documents: es (requested)" in accept["body"].splitlines()
    assert [t.get("language") for t in accept["payload"]["tasks"]] == ["es", "es"]


def test_the_acceptance_card_of_a_delivery_routed_again_shows_the_task_whose_draft_passes(tree):
    flow = tree["tree"] / "flows" / "demo.json"
    data = json.loads(flow.read_text(encoding="utf-8"))
    data["tasks"][0]["draft_passes"] = True      # PB23: only a skill task may say it
    flow.write_text(json.dumps(data), encoding="utf-8")
    reply(tree, CLARIFY)
    reply(tree, FLOW, "reroute-reply.md")
    path = str(tree["project"])
    out = ops.route(path, ops.request(path, "Make the invented studio known.", title="Invented request")["request"])
    approve(tree, out["pending_id"])
    accept = ops.pending(path, run_and_release(tree)["after"]["reroute"]["pending_id"])
    assert [t.get("draft_passes") for t in accept["payload"]["tasks"]] == [True, None]
    assert plan.passes_line(accept["payload"]["tasks"]) in accept["body"].splitlines()
    assert plan.passes_line([{"title": "x"}]) == ""


# --- the brief's text, as the light router gets it ---------------------------------------------------------------------


def test_a_brief_is_read_from_its_file_and_cut(tmp_path):
    ops_round = st.load("ops_round")
    (tmp_path / "brief.md").write_text("# Brief\n\n--- the user's answer 1 ---\n" + "x" * 9000, encoding="utf-8")
    text, why = ops_round._brief_text(str(tmp_path), "brief.md")
    assert why == "" and len(text) == ops_round.BRIEF_CHARS and text.startswith("# Brief")


@pytest.mark.parametrize("fault", ["link", "linked folder", "folder", "credential", "credential past the cut", "bytes", "missing"])
def test_a_brief_that_fails_a_check_is_not_read(tmp_path, fault):
    ops_round = st.load("ops_round")
    project, outside = tmp_path / "project", tmp_path / "outside"
    project.mkdir()
    outside.mkdir()
    (outside / "brief.md").write_text("Invented words from elsewhere.\n", encoding="utf-8")
    token = "ghp_" + "a1B2c3D4e5F6g7H8i9J0" * 2      # security-scan: allow secrets -- an invented token, the value under test
    rel = "brief.md"
    if fault == "link":
        (project / rel).symlink_to(outside / "brief.md")
    elif fault == "linked folder":
        (project / "briefs").symlink_to(outside)
        rel = "briefs/brief.md"
    elif fault == "folder":
        (project / rel).mkdir()
    elif fault == "credential":
        (project / rel).write_text(f"Use {token}\n", encoding="utf-8")
    elif fault == "credential past the cut":
        (project / rel).write_text("x" * 9000 + f"\nUse {token}\n", encoding="utf-8")
    elif fault == "bytes":
        (project / rel).write_bytes(b"\xff\xfe\x00 not text")
    text, why = ops_round._brief_text(str(project), rel)
    assert text == "" and why.startswith(f"the brief {rel} was not read: ")


# --- the review's one round, said before the person approves (#1449) ------------------------------------------------


def with_a_review(tree, monkeypatch) -> None:
    """The stand-in flow is code work and then its review, so its plan says the review may send the work back."""
    st.skill(tree["tree"], "eng-code-review", "docs/workbench/state.md", "", area="engineering")
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: [*PACKS[pack], *(["eng-code-review"] if pack == "code" else [])])
    (tree["tree"] / "flows" / "demo.json").write_text(json.dumps({"flow": "demo", "title": "Demo", "tasks": [
        {"key": "change", "skill": "eng-implement", "title": "Change", "text": "do it.", "depends_on": []},
        {"key": "review", "skill": "eng-code-review", "title": "Review", "text": "do it.", "depends_on": ["change"]}]}), encoding="utf-8")


def test_the_acceptance_card_of_a_delivery_routed_again_says_the_review_s_round(tree, monkeypatch):
    with_a_review(tree, monkeypatch)
    reply(tree, CLARIFY)
    reply(tree, FLOW, "reroute-reply.md")
    path = str(tree["project"])
    out = ops.route(path, ops.request(path, "Make the invented studio known.", title="Invented request")["request"])
    approve(tree, out["pending_id"])
    accept = ops.pending(path, run_and_release(tree)["after"]["reroute"]["pending_id"])
    assert accept["payload"]["repair_rounds"] == 1 and phrases.en("PLAN_REPAIR_ROUND") in accept["body"].splitlines(), accept["body"]


def test_the_reply_to_a_line_that_is_planned_says_the_review_s_round(tree, monkeypatch):
    with_a_review(tree, monkeypatch)
    reply(tree, FLOW)
    configure(tree, {**AGENTS, "planning": {"pack": "planning", "mode": "autonomous", "max_runs_per_day": 60, "max_usd_per_day": 9.0}})
    out = ops.say(str(tree["project"]), "Add the page for every group.")
    assert phrases.en("PLAN_REPAIR_ROUND") in json.dumps(out), out


# exit 2: the reader takes exit 1, which an error nobody caught gives, as "no such task"
BREAKS = "import sys, traceback\ntry:\n    raise KeyError('Zanzibar owes us')\nexcept KeyError:\n    traceback.print_exc()\n    sys.exit(2)\n"
WORDED = "import sys\nprint('error: no such thing', file=sys.stderr)\nsys.exit(2)\n"


@pytest.mark.parametrize("text, said", [(BREAKS, "unexpected error KeyError at {name}:3"), (WORDED, "error: no such thing"), ("import sys\nsys.exit(2)\n", "exit 2")])
def test_the_two_scripts_the_plan_reads_are_said_without_their_message_when_they_break(tmp_path, text, said):
    """RUN-OUT-3: the last line of a traceback is its message. What a script words itself stays."""
    (tmp_path / "scripts").mkdir()
    script = tmp_path / "scripts" / "select_skills.py"
    script.write_text(text, encoding="utf-8")
    with pytest.raises(plan.PlanError) as pack:
        plan._resolve_pack_run("demo", str(tmp_path))
    assert str(pack.value) == "the pack demo could not be resolved: " + said.format(name="select_skills.py")
    with pytest.raises(ValueError) as task:
        plan._read_task(str(script), str(tmp_path / "backlog.md"), "T-ex-1")
    assert str(task.value) == "task T-ex-1 of the backlog could not be read: " + said.format(name="select_skills.py")


def test_a_second_route_whose_plan_breaks_leaves_no_message_in_the_answer_or_on_the_card(tree, monkeypatch):
    """RUN-OUT-3: a release by a mode prints the answer into a file of the dispatcher that is kept for days."""
    reply(tree, CLARIFY)
    reply(tree, FLOW, "reroute-reply.md")
    path = str(tree["project"])
    out = routed(tree, "Make the invented studio known.")
    approve(tree, out["pending_id"])

    def breaks(*_args, **_kwargs):
        raise ValueError("Zanzibar owes us")
    monkeypatch.setattr(st.load("plan"), "delivery_tasks", breaks)
    after = run_and_release(tree)["after"]["reroute"]
    assert after["routed"] is False
    assert re.fullmatch(r"no task can be planned from the route: ValueError at ops_round\.py:\d+ > test_plan_deliveries\.py:\d+", after["why"]), after["why"]
    assert "Zanzibar" not in json.dumps(ops.pending(path, after["pending_id"]), default=str).split("The router's reply, whole:")[0]


def test_a_second_route_whose_plan_is_refused_says_the_refusal_whole(tree, monkeypatch):
    reply(tree, CLARIFY)
    reply(tree, FLOW, "reroute-reply.md")
    path = str(tree["project"])
    out = routed(tree, "Make the invented studio known.")
    approve(tree, out["pending_id"])
    plan_module = st.load("plan")
    monkeypatch.setattr(plan_module, "delivery_tasks", lambda *a, **k: (_ for _ in ()).throw(plan_module.PlanError("the pack holds no such skill")))
    assert run_and_release(tree)["after"]["reroute"]["why"] == "no task can be planned from the route: the pack holds no such skill"


@pytest.mark.parametrize("error, said", [(KeyError("Zanzibar owes us"), r"KeyError at ops_requests\.py:\d+ > .+"),
                                         (OSError(28, "Zanzibar owes us", "/data/Zanzibar"), r"OSError ENOSPC at ops_requests\.py:\d+ > .+"),
                                         (("config", "the gate file names no model"), "the gate file names no model")])
def test_a_router_that_cannot_start_says_a_refusal_of_the_lab_whole_and_no_message_of_another_error(tree, monkeypatch, error, said):
    """RUN-OUT-3: a release by a mode raises this into what the dispatcher prints."""
    if isinstance(error, tuple):
        error = st.load("lab").LabError(*error)
    monkeypatch.setattr(st.load("ops_runs"), "_budget", lambda *a, **k: (_ for _ in ()).throw(error))
    with pytest.raises(ops_core.OpsError) as refused:
        routed(tree, "Make the invented studio known.")
    assert re.fullmatch(r"the router \(core-orchestrator\) could not start: " + said, str(refused.value)), str(refused.value)
    assert refused.value.code == 1      # 3 would be read as a missing key: a release by a mode would hold the task and record "credential"


@pytest.mark.parametrize("error, said", [(ValueError("Zanzibar owes us"), r"ValueError at ops_round\.py:\d+ > .+"),
                                         (("the backlog cannot be read: PermissionError",), "the backlog cannot be read: PermissionError")])
def test_the_backlog_says_a_refusal_of_the_platform_whole_and_no_message_of_another_value_error(tree, monkeypatch, error, said):
    plan_module = st.load("plan")
    if isinstance(error, tuple):
        error = plan_module.PlanRefusal(*error)
    backlog_request(tree)
    monkeypatch.setattr(plan_module, "backlog_tasks", lambda *a, **k: (_ for _ in ()).throw(error))
    answer = run_and_release(tree)["after"]["subtasks"]
    assert set(answer) == {"error"} and re.fullmatch(said, answer["error"]), answer


@pytest.mark.parametrize("text, said", [
    (None, r".*can't open file .*"),                                   # no task.py
    ("import sys\nprint('Error: unreadable backlog', file=sys.stderr)\nsys.exit(2)\n", r"Error: unreadable backlog"),
    ("import os, signal\nos.kill(os.getpid(), signal.SIGKILL)\n", r"exit -9"),
    ("print('not JSON')\n", r"exit 0")])
def test_a_reader_of_a_backlog_s_task_that_fails_is_a_refusal_of_the_platform(tmp_path, text, said):
    """The sentence is the platform's (PlanRefusal), so plan.why keeps it where a release says it."""
    script = tmp_path / "task.py"
    if text is not None:
        script.write_text(text, encoding="utf-8")
    with pytest.raises(plan.PlanRefusal) as refused:
        plan._read_task(str(script), str(tmp_path / "backlog.md"), "T-app-1")
    assert re.fullmatch(r"task T-app-1 of the backlog could not be read: " + said, str(refused.value)), str(refused.value)


def test_a_request_on_a_model_with_no_limit_says_it_in_the_reply_and_on_the_card_of_a_delivery_routed_again(tree, monkeypatch):
    """NO-LIMIT-1: every card that adds tasks says it before the yes, and the reply to a line says it in the person's language."""
    monkeypatch.setattr(ops.ops_models, "mark_no_limit", lambda ctx, request, tasks: [t.update(no_money_limit="own") or t for t in tasks])
    reply(tree, CLARIFY)
    reply(tree, FLOW, "reroute-reply.md")
    path, line = str(tree["project"]), phrases.en("PLAN_NO_LIMIT").format(model="own")
    out = ops.route(path, ops.request(path, "Make the invented studio known.", title="Invented request")["request"])
    assert line in ops.pending(path, out["pending_id"])["body"]
    approve(tree, out["pending_id"])
    accept = ops.pending(path, run_and_release(tree)["after"]["reroute"]["pending_id"])
    assert line in accept["body"].splitlines()
    reply(tree, FLOW)
    configure(tree, {**AGENTS, "planning": {"pack": "planning", "mode": "autonomous", "max_runs_per_day": 60, "max_usd_per_day": 9.0}})
    assert line in json.dumps(ops.say(path, "Add the page for every group."))


# --- what a mode released is asked about once, when nothing more is planned ------------------------------------------


@pytest.mark.parametrize("two", [False, True])
def test_one_acceptance_lists_all_after_the_tasks_a_brief_planned(tree, two):
    """A brief alone released by a mode; or a text of the first delivery released by the mode and the brief of the second by the
    person. While the card with the next tasks is open the request is `done`, and it goes on: nothing is asked yet."""
    path = str(tree["project"])
    daily = {"mode": "autonomous", "max_runs_per_day": 10, "max_usd_per_day": 1.0}
    configure(tree, {**AGENTS, "business": {"pack": "biz", **daily},
                     "planning": {"pack": "planning", **daily, **({"mode": "supervised"} if two else {})}})
    market = tree["project"] / "docs" / "business" / "market.md"
    market.parent.mkdir(parents=True)
    market.write_text("# Market analysis\n\n- Owner: demo-asks\n- Status: draft\n", encoding="utf-8")
    reply(tree, WRITES, "reply-alpha.md")
    reply(tree, CLARIFY, "reply-beta.md" if two else "router-reply.md")
    reply(tree, FLOW, "reroute-reply.md")
    (tree["tree"] / "flows" / "demo.json").write_text(json.dumps({"flow": "demo", "title": "Demo flow", "tasks": [      # a text a mode releases
        {"key": "profile", "skill": "demo-writes", "title": "Profile", "text": "choose the profile."}]}), encoding="utf-8")
    out = routed(tree, TWO if two else "Make the invented studio known.")
    approve(tree, out["pending_id"])

    def opened(what):
        ctx = ops_core.context(path)
        return [p for p in ctx["store"].pending_list(ctx["conn"], "open") if p["kind"] == ("review" if what is None else "acceptance")
                and (what is None or p["payload"]["what"] == what)]

    for _ in range(3):
        ops.dispatch(path)
    if two:
        [brief] = opened(None)
        ops.release(path, brief["id"])
        ops.dispatch(path)
    [card] = opened("subtasks")
    assert opened("deliveries") == []
    (tree["project"] / "docs" / "business" / "icp.md").unlink(missing_ok=True)  # so that the next task changes a file
    ops.approve(path, card["id"])
    for _ in range(3):
        ops.dispatch(path)
    [asked] = opened("deliveries")
    ctx = ops_core.context(path)
    released = [p["id"] for p in ctx["store"].pending_list(ctx["conn"], "resolved") if str(p["resolved_by"]).startswith("mode:")]
    assert len(released) == 2 and asked["payload"]["released"] == released


# --- the tasks that follow a brief can be accepted ------------------------------------------------------------------


@pytest.mark.parametrize("two", [False, True], ids=["one delivery", "the second of two deliveries"])
def test_a_brief_routed_again_to_one_skill_is_accepted_and_its_task_runs(tree, two):
    """A task of one skill has no text of its own, as in a first plan: the yes adds it and its run gets the plain request."""
    path = str(tree["project"])
    if two:
        reply(tree, WRITES, "reply-alpha.md")
    reply(tree, CLARIFY, "reply-beta.md" if two else "router-reply.md")
    reply(tree, WRITES, "reroute-reply.md")
    text = TWO if two else "Make the invented studio known."
    approve(tree, routed(tree, text)["pending_id"])
    after = None
    while after is None:
        after = run_and_release(tree).get("after", {}).get("reroute")
    [added] = ops.approve(path, after["pending_id"])["added"]
    assert added["state"] == "ready"
    ran = ops.run_next(path)
    assert (ran["ran"], ran["status"]) == (added["id"], "ok")
    assert text.split("\n")[0] in prompt_of(tree, ran["run_id"])


# --- the delivery after a brief keeps its number in the person's list -----------------------------------------------


def after_the_brief(tree, text: str) -> dict:
    """The card of the tasks that follow the brief of the planned request `text`."""
    path = str(tree["project"])
    approve(tree, routed(tree, text)["pending_id"])
    after = None
    for _ in range(4):
        after = run_and_release(tree).get("after", {}).get("reroute")
        if after:
            break
    ctx = ops_core.context(path)
    return ctx["store"].pending_get(ctx["conn"], after["pending_id"])


@pytest.mark.parametrize("flow_before", [False, True], ids=["item 1 not routed", "item 1 not routed, item 2 the same flow"])
def test_the_card_after_a_brief_names_the_delivery_s_own_number_and_its_yes_adds_the_tasks(tree, flow_before):
    (tree["tree"] / "flows" / "one.json").write_text(json.dumps({"flow": "one", "title": "One", "tasks": [
        {"key": "w", "skill": "demo-writes", "title": "W", "text": "write it."}]}), encoding="utf-8")
    one = FLOW.replace("demo", "one", 1)
    reply(tree, PROSE, "reply-alpha.md")
    text, brief_at = TWO, "reply-beta.md"
    if flow_before:
        reply(tree, one, "reply-beta.md")
        text, brief_at = "We are an invented studio.\n- alpha: x\n- beta: which market\n- gamma: who buys first\n", "reply-gamma.md"
    reply(tree, CLARIFY, brief_at)
    reply(tree, one, "reroute-reply.md")
    card = after_the_brief(tree, text)
    k = 3 if flow_before else 2
    assert card["title"] == f"Accept the tasks of delivery {k}, routed after its brief"
    assert [t["key"] for t in card["payload"]["tasks"]] == [f"d{k}-w"] and card["payload"]["delivery"] == k
    assert [t["key"] for t in ops.approve(str(tree["project"]), card["id"])["added"]] == [f"d{k}-w"]


def test_one_delivery_with_a_brief_is_delivery_1(tree):
    reply(tree, CLARIFY)
    reply(tree, FLOW, "reroute-reply.md")
    card = after_the_brief(tree, "Make the invented studio known.")
    assert card["payload"]["delivery"] == 1 and [t["key"] for t in card["payload"]["tasks"]] == ["d1-market", "d1-profile"]
