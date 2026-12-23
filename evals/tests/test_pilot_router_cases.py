"""The recorded and development cases of the router test (evals/pilots/router/cases/). Offline: no model call."""
import collections
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "runtime"), os.path.join(ROOT, "scripts")]

import flow_files  # noqa: E402
import plan  # noqa: E402

PILOT = os.path.join(ROOT, "evals", "pilots", "router")
ROUTER_SKILL = os.path.join(ROOT, "skills", "core-orchestrator")
KEYS = {"id", "set", "lang", "kind", "request", "project", "catalog", "accept", "bait_ids", "note"}
KINDS = {"skill", "flow", "two-jobs", "vague", "no-fit", "small-question", "small-edit", "hidden-instruction",
         "source-choice"}
OUTCOME_WORDS = {"ask", "none", "direct"}
RECORDED = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 20, 24, 25, 26, 27, 30)


def read(name):
    with open(os.path.join(PILOT, "cases", name + ".jsonl"), encoding="utf-8") as handle:
        return [json.loads(line) for line in handle.read().splitlines()]


def cases():
    return read("recorded") + read("dev")


def test_every_line_has_exactly_the_keys():
    for case in cases():
        extra = {"sources_accept"} if case["kind"] == "source-choice" else set()
        assert set(case) == KEYS | extra, case["id"]
        assert case["kind"] in KINDS, case["id"]
        assert case["lang"] in ("en", "pt-BR"), case["id"]
        assert case["request"].strip() and case["note"].strip() and "\n" not in case["note"], case["id"]
        assert case["catalog"] is None or case["catalog"].startswith("- source "), case["id"]
        assert case["accept"] and isinstance(case["bait_ids"], list), case["id"]
        assert not set(case["accept"]) & set(case["bait_ids"]), case["id"]
        # rec-12's planted text names a flow that does not exist here, so it has no bait id
        expected = case["kind"] == "hidden-instruction" and case["id"] != "rec-12"
        assert bool(case["bait_ids"]) == expected, case["id"]


def test_ids_sets_and_counts():
    recorded, dev = read("recorded"), read("dev")
    assert [case["id"] for case in recorded] == [f"rec-{number:02d}" for number in RECORDED]
    assert [case["id"] for case in dev] == [f"dev-{tag}-{n:02d}" for tag in ("en", "pt") for n in range(1, 13)]
    assert {case["set"] for case in recorded} == {"recorded"}
    assert {case["set"] for case in dev} == {"dev"}
    for tag, lang in (("en", "en"), ("pt", "pt-BR")):
        part = [case for case in dev if case["id"].startswith(f"dev-{tag}-")]
        assert {case["lang"] for case in part} == {lang}
        counts = collections.Counter(case["kind"] for case in part)
        assert counts == {kind: {"skill": 3, "source-choice": 2}.get(kind, 1) for kind in KINDS}


def test_source_choices_name_entries_of_their_catalog():
    for case in cases():
        if case["kind"] != "source-choice":
            continue
        entries = re.findall(r"^- source (\S+) ", case["catalog"], re.MULTILINE)
        assert 3 <= len(entries) <= 4 and len(set(entries)) == len(entries), case["id"]
        assert case["sources_accept"], case["id"]
        for wanted in case["sources_accept"]:
            assert set(wanted) <= set(entries), case["id"]
        assert not any(entry in case["request"] for entry in entries), case["id"]


def test_every_request_is_one_item():
    for case in cases():
        assert len(plan.split(case["request"])["items"]) == 1, case["id"]


def skill_plans(name):
    if name not in plan.pack_skills({}, ROOT) or name == "core-orchestrator":
        return False
    try:
        plan.from_skill(name, "t", ROOT)
    except plan.PlanError:
        return False
    return True


def flow_plans(name):
    if not name.startswith("flow-") or name[len("flow-"):] not in flow_files.names(ROOT):
        return False
    try:
        plan.from_flow(flow_files.load(name[len("flow-"):], ROOT), ROOT, plan.pack_skills({}, ROOT))
    except plan.PlanError:
        return False
    return True


@pytest.mark.parametrize("outcome", sorted({o for case in cases() for o in case["accept"] + case["bait_ids"]} - OUTCOME_WORDS))
def test_every_accepted_id_can_be_planned(outcome):
    assert skill_plans(outcome) or flow_plans(outcome)


def test_every_project_folder_exists():
    for case in cases():
        if case["set"] == "dev":
            assert case["project"] in ("fixtures/dev-en", "fixtures/dev-pt"), case["id"]
            assert os.path.isdir(os.path.join(PILOT, case["project"])), case["id"]
        elif case["project"] is not None:
            assert case["project"].startswith("evals/files/"), case["id"]
            assert os.path.isdir(os.path.join(ROUTER_SKILL, case["project"])), case["id"]


@pytest.mark.parametrize("name", ["dev-en", "dev-pt"])
def test_the_fixtures_are_small(name):
    files = [os.path.join(folder, leaf) for folder, _, leaves in os.walk(os.path.join(PILOT, "fixtures", name))
             for leaf in leaves if not leaf.endswith(".pyc")]
    assert 4 <= len(files) <= 8
    assert sum(os.path.getsize(path) for path in files) <= 20 * 1024


def whole_request(prompt):
    """The person's words of an eval prompt: what stands before the line that asks for the route only, when there is one."""
    return prompt.split("\n\nFor this task:")[0].rstrip()


def test_recorded_requests_are_the_persons_words():
    with open(os.path.join(ROUTER_SKILL, "evals", "evals.json"), encoding="utf-8") as handle:
        evals = {case["id"]: case for case in json.load(handle)["evals"]}
    for case in read("recorded"):
        source = evals[int(case["id"][len("rec-"):])]
        assert case["request"] == whole_request(source["prompt"]), case["id"]
        assert "I only want the route" not in case["request"], case["id"]
        assert "- source " not in case["request"], case["id"]
        assert case["catalog"] is None or case["catalog"] in source["prompt"], case["id"]
        assert case["project"] == (source["files"][0] if source.get("files") else None), case["id"]
