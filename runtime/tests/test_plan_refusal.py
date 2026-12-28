"""A skill a run would refuse at its start is refused when the plan is made (issue #1439): no card, no approval and no
task, and the reason is its own value of the record. Offline, on the stand-in tree of test_router_step.py."""
from __future__ import annotations

import json
import os
import shutil

import pytest

import phrase_kit as pk
import standin_tree as st
import test_ops_routines as routines_kit
import test_plan_deliveries as many
from test_ops_flows import world  # noqa: F401  (a fixture)
from test_ops_routines import clock  # noqa: F401  (a fixture)
from test_router_step import FLOW_REPLY, SKILL_REPLY, reply, requested, tree  # noqa: F401  (tree is a fixture)

ops = st.load("ops")
ops_core = st.load("ops_core")
plan = st.load("plan")
manifest = st.load("manifest")
flow_files = st.load("flow_files")


def refused(monkeypatch, skill: str) -> None:
    """Make one real skill one that cannot be run: its manifest reads as missing, inside this test alone."""
    real = plan.manifest.load

    def load(root, name, *args, **kwargs):
        if name == skill:
            raise plan.manifest.ManifestError(f"{name} has no runtime manifest")
        return real(root, name, *args, **kwargs)
    monkeypatch.setattr(plan.manifest, "load", load)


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
    assert item["title"] == "This cannot be done yet"
    assert item["body"] == f"I can't do request {request['request']} yet: openhora does not do this kind of work yet."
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


def test_one_delivery_that_cannot_be_run_leaves_the_others_planned(monkeypatch):
    refused(monkeypatch, "eng-codebase-map")
    def routed(item, skill):
        return {"item": item, "reply": f"reply {skill}", "route": {"kind": "route", "line": skill,
                                                                  "checked": {"ok": True, "skill": skill}}}
    out = plan.combine({"id": 1, "title": "Two", "text": "- a\n- b"},
                       [routed("a", "biz-market-analysis"), routed("b", "eng-codebase-map")], {}, {}, str(st.REPO), pack=[],
                       limits={"max_running": 1, "timeout_seconds": 60, "retries": 0}, past=[], imported={})
    assert [t["skill"] for t in out["tasks"]] == ["biz-market-analysis"]
    [left] = out["unrouted"]
    assert (left["item"], left["why"], left["not_runnable"]["skill"]) == (
        "b", "the skill eng-codebase-map cannot be run yet", "eng-codebase-map")
    assert "Not planned 1: b. This cannot be done yet." in out["plan"]["body"] and "eng-codebase-map" not in out["plan"]["body"]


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


# --- what follows the refusal ----------------------------------------------------------------------------------------------------

deliveries = many.tree      # the stand-in of several deliveries, under a name of its own
STARTS = "I start the profile now."


def no_path(text: str) -> None:
    assert "runtime-manifest" not in text and "knows nothing" not in text


def test_a_manifest_that_is_not_json_is_refused_too_and_the_message_holds_no_path(tree):
    with open(manifest.path(str(tree["tree"]), "demo-writes"), "w", encoding="utf-8") as f:
        f.write("{not json")
    with pytest.raises(plan.NotRunnable) as refused:
        plan.from_skill("demo-writes", "t", str(tree["tree"]))
    assert str(refused.value) == "the skill demo-writes cannot be run yet" and "runtime-manifest" in refused.value.reason


def test_deliveries_with_nothing_to_plan_keep_the_record_of_each_refusal(deliveries):
    without_manifest(deliveries)
    many.reply(deliveries, many.WRITES)
    out = many.routed(deliveries, many.TWO)
    item = ops.pending(str(deliveries["project"]), out["pending_id"])
    assert item["kind"] == "question"
    assert [r["skill"] for r in item["payload"]["not_runnable"]] == ["demo-writes", "demo-writes"]


def test_the_plan_never_prints_the_agents_words_of_a_refused_delivery_and_counts_what_was_asked(deliveries):
    os.remove(manifest.path(str(deliveries["tree"]), "eng-implement"))
    many.reply(deliveries, many.WRITES, "reply-alpha.md")
    many.reply(deliveries, many.OUTSIDE.replace("demo-code", "eng-implement") + STARTS + "\n", "reply-beta.md")
    many.configure(deliveries, {**many.AGENTS, "planning": {"pack": "planning", "max_runs_per_day": 10}})
    path = str(deliveries["project"])
    said = ops.say(path, many.TWO)
    [listed] = ops.pending(path)["pending"]
    item = ops.pending(path, listed["id"])
    assert item["kind"] == "plan", said
    assert item["title"] == "Plan: 2 deliveries (1 task)"
    assert STARTS not in item["body"] and STARTS not in said["reply"]
    assert "Not planned 1: beta: who buys first. This cannot be done yet." in said["reply"].splitlines()
    for word in ("/cancel", "I can't do request"):
        assert word not in said["reply"] and word not in item["body"]


def two(first: str, second: str, exists=lambda path: False) -> dict:
    def routed(item, skill):
        return {"item": item, "reply": f"reply {skill}", "route": {"kind": "route", "line": skill,
                                                                  "checked": {"ok": True, "skill": skill}}}
    return plan.combine({"id": 1, "title": "Two", "text": "- a\n- b"}, [routed("a", first), routed("b", second)], {}, {},
                        str(st.REPO), pack=[], limits={"max_running": 1, "timeout_seconds": 60, "retries": 0}, past=[],
                        imported={}, exists=exists)


def test_a_delivery_that_needs_what_a_refused_one_writes_is_not_planned_either(monkeypatch):
    refused(monkeypatch, "brand-profile")
    out = two("brand-profile", "brand-voice")
    assert out["tasks"] == [] and out["plan"] is None
    second = out["unrouted"][1]
    assert second["why"] == "the skill brand-profile cannot be run yet"
    assert (second["not_runnable"]["skill"], second["not_runnable"]["needs"]) == ("brand-profile", "a")


def test_a_delivery_whose_input_the_project_already_has_is_planned(monkeypatch):
    refused(monkeypatch, "brand-profile")
    out = two("brand-profile", "brand-voice", exists=lambda path: path == "docs/brand/profile.md")
    assert [t["skill"] for t in out["tasks"]] == ["brand-voice"]


def test_a_delivery_that_only_may_read_what_a_refused_one_writes_is_planned(monkeypatch):
    refused(monkeypatch, "eng-codebase-map")
    assert [t["skill"] for t in two("eng-codebase-map", "product-prd")["tasks"]] == ["product-prd"]


def test_a_refused_core_agents_md_takes_no_delivery_down():
    """eng-implement marks the project's AGENTS.md as required, and its own table says what to do without it (#882)."""
    assert [t["skill"] for t in two("core-agents-md", "eng-implement")["tasks"]] == ["eng-implement"]


def test_the_card_says_no_missing_input_for_agents_md_and_still_says_one_for_another(deliveries, monkeypatch):
    """eng-implement planned where core-agents-md is refused: it does not stop without AGENTS.md, so no line says it does (#882)."""
    bench, path = deliveries["tree"], str(deliveries["project"])
    (deliveries["project"] / "AGENTS.md").unlink(missing_ok=True)
    st.skill(bench, "core-agents-md", "docs/workbench/state.md", "AGENTS.md", area="engineering")
    os.remove(manifest.path(str(bench), "core-agents-md"))
    shutil.rmtree(bench / "skills" / "eng-implement")
    implement = st.skill(bench, "eng-implement", "docs/workbench/state.md, AGENTS.md, docs/product/prd.md", "", area="engineering")
    with open(implement / "SKILL.md", "a", encoding="utf-8") as f:
        f.write("\n## Inputs\n\n| Artifact | Required | If missing |\n|---|---|---|\n"
                "| `AGENTS.md` | yes | Read the manifest |\n| docs/product/prd.md | yes | Stop rule 1 |\n")
    monkeypatch.setitem(many.PACKS, "code", [*many.PACKS["code"], "core-agents-md"])
    many.reply(deliveries, many.OUTSIDE.replace("demo-code", "core-agents-md"), "reply-alpha.md")
    many.reply(deliveries, many.OUTSIDE.replace("demo-code", "eng-implement"), "reply-beta.md")
    many.configure(deliveries, {**many.AGENTS, "planning": {"pack": "planning", "max_runs_per_day": 10}})
    said = ops.say(path, many.TWO)
    [listed] = ops.pending(path)["pending"]
    item = ops.pending(path, listed["id"])
    assert [t["skill"] for t in item["payload"]["tasks"]] == ["eng-implement"], said
    assert [m["path"] for m in item["payload"]["missing"]] == ["docs/product/prd.md"]      # the stored card: the page and the phone
    assert "needs AGENTS.md" not in item["body"] and "needs AGENTS.md" not in said["reply"]      # and the terminal
    assert "eng-implement needs docs/product/prd.md" in item["body"]


def test_every_skill_that_requires_agents_md_says_how_to_go_on_without_it():
    """What plan.DONE_WITHOUT rests on: a row that starts to stop on a missing AGENTS.md fails here."""
    rows = {}
    for path in sorted((st.REPO / "skills").glob("*/SKILL.md")):
        for line in path.read_text(encoding="utf-8").splitlines():
            cells = [c.strip() for c in line.split("|")[1:-1]]
            if len(cells) == 3 and "AGENTS.md" in cells[0] and cells[1] == "yes":
                rows[path.parent.name] = cells[2]
    assert "eng-implement" in rows and plan.DONE_WITHOUT == ("AGENTS.md",)
    assert [name for name, missing in rows.items() if not missing.startswith(("Detect", "Read", "Search"))] == []


def test_a_delivery_routed_again_after_its_brief_records_the_refusal_and_shows_no_path_and_no_words_of_the_agent(deliveries):
    many.reply(deliveries, many.CLARIFY)
    many.reply(deliveries, many.WRITES + STARTS + "\n", "reroute-reply.md")
    path = str(deliveries["project"])
    out = ops.route(path, ops.request(path, "Make the invented studio known.", title="Invented request")["request"])
    many.approve(deliveries, out["pending_id"])
    without_manifest(deliveries)
    after = many.run_and_release(deliveries)["after"]["reroute"]
    card = ops.pending(path, after["pending_id"])
    assert card["payload"]["not_runnable"]["skill"] == "demo-writes"
    assert (card["title"], card["body"]) == ("This cannot be done yet", "openhora does not do this kind of work yet.")


def test_a_routine_of_such_a_flow_is_not_made_or_approved_and_an_active_one_keeps_firing(world, clock):
    path = world["path"]
    made = routines_kit.make(world)
    routines_kit.approve(world, made["id"])
    draft = routines_kit.make(world, name="evening")
    os.remove(manifest.path(str(world["tree"]), "demo-writes"))
    for refused in (lambda: routines_kit.make(world, name="noon"), lambda: ops.routine_change(path, made["id"], at=routines_kit.OTHER_AT),
                    lambda: ops.routine_approve(path, draft["id"], ops.routine_approve(path, draft["id"])["approve"]["sha256"], channel="terminal")):
        with pytest.raises(ops_core.OpsError) as e:
            refused()
        assert str(e.value) == "the skill demo-writes cannot be run yet"
    for channel in ("page", "messaging"):
        with pytest.raises(ops_core.OpsError) as e:
            ops.routine_create(path, name="noon", flow="demo", every="day", at=routines_kit.AT, model="m", channel=channel)
        assert str(e.value) == "openhora does not do this kind of work yet."
    [fired] = routines_kit.tick(world, clock.to(hours=2))
    assert fired["status"] == "created"


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_the_conversation_says_the_approved_sentence_and_the_next_step(deliveries, language):
    without_manifest(deliveries)
    path_of = deliveries["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path_of.read_text(encoding="utf-8"))
    raw["language"] = language
    path_of.write_text(json.dumps(raw), encoding="utf-8")
    many.configure(deliveries, {**many.AGENTS, "planning": {"pack": "planning", "max_runs_per_day": 10}})
    many.reply(deliveries, many.WRITES + STARTS + "\n")
    said = ops.say(str(deliveries["project"]), "Who buys first?")
    text = said["reply"]
    sentence = st.load("phrases").text("BODY_CANNOT_YET", {"language": language}, request=said["request_id"])
    assert sentence in text and STARTS not in text
    assert (sentence == f"I can't do request {said['request_id']} yet: openhora does not do this kind of work yet.") == (language == "en")
    assert f"/cancel {said['request_id']}" in text and "say it another way" not in text
    assert said["pending_id"], "the request stays open: the next step offers to cancel it"


def test_the_list_on_a_phone_says_the_approved_sentence_too():
    pending = st.load("messaging_pending")
    item = {"id": 4, "kind": "question", "title": "This cannot be done yet", "body": "I can't do request 7 yet: openhora does not do this kind of work yet.",
            "payload": {"ending": "unclassified", "not_runnable": {"skill": "demo-writes", "reason": "x"}}}
    listed = pending.line(item, {"language": "pt-BR"})
    assert st.load("phrases").text("BODY_CANNOT_YET", {"language": "pt-BR"}, request=7) in listed and "#4" in listed


def test_an_active_routine_whose_manifest_is_not_json_asks_and_stops_as_before(world, clock):
    made = routines_kit.make(world)
    routines_kit.approve(world, made["id"])
    with open(manifest.path(str(world["tree"]), "demo-writes"), "w", encoding="utf-8") as f:
        f.write("{not json")
    [fired] = routines_kit.tick(world, clock.to(hours=2))
    assert fired["status"] == "asked"
    assert routines_kit.routine(world, made["id"])["state"] == "stopped"


def test_a_named_flow_on_the_page_reads_the_approved_sentence_alone(tree):
    without_manifest(tree)
    path = str(tree["project"])
    request = requested(tree)
    with pytest.raises(ops_core.OpsError) as e:
        ops.route(path, request["request"], flow="demo", channel="page")
    assert str(e.value) == "openhora does not do this kind of work yet."
