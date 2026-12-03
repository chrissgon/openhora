"""Tests of the four delegation keys of a flow file (package DLG2): `run`, `exit`, `review` and `on_fail` on a skill task
(runtime/flow_files.py: DELEGATION_KEYS, the checks of problems(), normalise()), and of the four code flows as keyed by
the specification's table (flows/fix-bug.json, build-feature.json, code-change.json, improve-code.json). Offline; every
name outside this repository's own is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_flow_task_keys.py
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "runtime"))
import flow_files  # noqa: E402

BRIEF = "docs/workbench/tasks/<task>-<step>.md"


def skill(root, name, area="engineering", side_effects=""):
    folder = root / "skills" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SKILL.md").write_text(
        f"---\nname: {name}\nmetadata:\n  area: {area}\n  kind: capability\n  inputs: []\n  outputs: []\n  updates: []\n"
        f"  requires: []\n  side_effects: [{side_effects}]\n  version: \"1.0.0\"\n---\n")


@pytest.fixture
def root(tmp_path):
    skill(tmp_path, "eng-implement")
    skill(tmp_path, "eng-code-review")
    skill(tmp_path, "core-critique", area="core")
    skill(tmp_path, "product-feature-spec", area="product")
    skill(tmp_path, "mkt-social-copy", area="marketing")
    skill(tmp_path, "ops-pull-request", area="delivery", side_effects="push, create")
    return tmp_path


def task(key, skill_name="eng-implement", depends=(), **more):
    return {"key": key, "skill": skill_name, "title": key.title(), "text": f"do {key}.", "depends_on": list(depends), **more}


def found(root, tasks, name="demo"):
    return flow_files.problems({"flow": name, "title": "Demo", "tasks": tasks}, name, str(root))


GOOD = [task("build", run="delegate", on_fail="brief-then-person", exit=[{"section": BRIEF + "#Result"}]),
        task("review", "eng-code-review", ["build"], milestone=True, review="standard",
             exit=[{"exists": "docs/engineering/reviews/<change>.md"}, {"verdict": "docs/engineering/reviews/<change>.md"}]),
        task("ship", "ops-pull-request", ["review"], milestone=True)]


# --- the four keys, with valid values -------------------------------------------------------------------------------

def test_the_four_keys_with_valid_values_are_accepted_and_carried_by_normalise(root):
    assert found(root, GOOD) == []
    (root / "flows").mkdir()
    (root / "flows" / "demo.json").write_text(json.dumps({"flow": "demo", "title": "Demo", "tasks": GOOD}))
    loaded = flow_files.load("demo", str(root))
    assert [(t.get("run"), t.get("on_fail"), t.get("review")) for t in loaded["tasks"]] == [
        ("delegate", "brief-then-person", None), (None, None, "standard"), (None, None, None)]
    assert loaded["tasks"][0]["exit"] == [{"section": BRIEF + "#Result"}]
    assert loaded["tasks"][1]["exit"][1] == {"verdict": "docs/engineering/reviews/<change>.md"}
    assert set(loaded["tasks"][2]) == {"key", "skill", "title", "text", "depends_on", "milestone"}   # no key is added to a task that has none
    assert flow_files.to_file(loaded)["tasks"][0]["run"] == "delegate"


def test_normalise_copies_the_exit_it_keeps(root):
    (root / "flows").mkdir()
    (root / "flows" / "demo.json").write_text(json.dumps({"flow": "demo", "title": "Demo", "tasks": GOOD}))
    one = flow_files.load("demo", str(root))
    one["tasks"][0]["exit"].append({"exists": "x"})
    assert len(flow_files.load("demo", str(root))["tasks"][0]["exit"]) == 1


def test_the_template_hash_moves_when_a_key_is_added(root):
    (root / "flows").mkdir()
    plain = [task("build"), GOOD[1], GOOD[2]]
    (root / "flows" / "demo.json").write_text(json.dumps({"flow": "demo", "title": "Demo", "tasks": plain}))
    before = flow_files.template_sha256(flow_files.load("demo", str(root)))
    (root / "flows" / "demo.json").write_text(json.dumps({"flow": "demo", "title": "Demo", "tasks": GOOD}))
    assert flow_files.template_sha256(flow_files.load("demo", str(root))) != before


@pytest.mark.parametrize("key, value, word", [
    ("run", "parallel", "session or delegate"), ("review", "light", "standard or hard-limit"),
    ("on_fail", "ask", "person, brief-then-person or retry-once"), ("exit", [], "at least one check"),
    ("exit", "docs/x.md", "at least one check"), ("exit", [{"exists": "a", "verdict": "b"}], "one kind"),
    ("exit", [{"glob": "docs/*.md"}], "unknown exit kind 'glob'"), ("exit", ["docs/x.md"], "one kind"),
])
def test_an_unknown_word_or_a_malformed_exit_is_reported(root, key, value, word):
    tasks = copy.deepcopy(GOOD)
    tasks[1][key] = value
    assert any(word in p for p in found(root, tasks)), found(root, tasks)


@pytest.mark.parametrize("check, word", [
    ({"exists": "../outside.md"}, "relative path inside the project"), ({"exists": "/etc/passwd"}, "relative path inside the project"),
    ({"exists": "docs/<topic>.md"}, "placeholder outside"), ({"exists": "docs/x.md#Heading"}, "takes no heading"),
    ({"section": "docs/x.md"}, "needs a heading"), ({"check_line": "docs/x.md#"}, "needs a heading"),
    ({"readiness": "docs/x.md"}, "file"), ({"readiness": {"file": "docs/x.md"}}, "file"),
    ({"readiness": {"file": "docs/x.md", "label": ""}}, "label"), ({"no_open": ""}, "not text"),
    ({"verdict": 3}, "not text"),
])
def test_a_malformed_target_is_reported(root, check, word):
    tasks = copy.deepcopy(GOOD)
    tasks[1]["exit"] = [check]
    assert any(word in p for p in found(root, tasks)), found(root, tasks)


def test_every_kind_with_the_four_placeholders_is_accepted(root):
    tasks = copy.deepcopy(GOOD)
    tasks[0]["exit"] = [{"exists": "docs/a/<task>/<step>/<feature>/<change>.md"}, {"section": "docs/<task>.md#Root cause"},
                        {"readiness": {"file": "docs/product/specs/<feature>.md", "label": "Ready for architecture"}},
                        {"no_open": "docs/<feature>.md"}, {"check_line": BRIEF + "#Result"}, {"verdict": "docs/r/<change>.md"}]
    assert found(root, tasks) == []


def test_a_step_task_takes_none_of_the_four_keys(root):
    tasks = [{"key": "s", "step": "ingest", "title": "S", "run": "delegate"}]
    assert any("a step task has no key 'run'" in p for p in found(root, tasks))


# --- the cases of the list of the specification ----------------------------------------------------------------------

def test_run_delegate_on_a_skill_with_a_side_effect_is_reported(root):
    tasks = copy.deepcopy(GOOD)
    tasks[2]["run"] = "delegate"
    assert any("'ship'" in p and "side effects" in p for p in found(root, tasks))


def test_run_delegate_on_the_pull_request_skill_of_the_repository_is_reported():
    tasks = [task("a", "eng-implement"), task("ship", "ops-pull-request", ["a"], run="delegate", milestone=True)]
    out = flow_files.problems({"flow": "demo", "title": "Demo", "tasks": tasks}, "demo", str(REPO))
    assert any("'ship'" in p and "side effects (push, create)" in p for p in out), out


def test_run_delegate_on_a_review_task_is_reported(root):
    tasks = copy.deepcopy(GOOD)
    tasks[1]["run"] = "delegate"
    assert any("'review'" in p and "on a review task" in p for p in found(root, tasks))


def test_review_on_a_task_that_is_not_a_review_task_is_reported(root):
    tasks = copy.deepcopy(GOOD)
    tasks[0]["review"] = "standard"
    assert any("'build'" in p and "only for a review task" in p for p in found(root, tasks))


def test_on_fail_other_than_person_on_a_session_task_is_reported(root):
    tasks = copy.deepcopy(GOOD)
    tasks[1]["on_fail"] = "retry-once"
    tasks[2]["on_fail"] = "person"
    out = found(root, tasks)
    assert any("'review'" in p and "on a session task" in p for p in out)
    assert not any("'ship'" in p for p in out)


def test_a_delegated_milestone_is_reported(root):
    tasks = copy.deepcopy(GOOD)
    tasks[0]["milestone"] = True
    assert any("'build'" in p and "not a milestone" in p for p in found(root, tasks))


def test_a_delegated_task_of_an_area_with_a_review_skill_needs_a_review_task_before_the_first_milestone(root):
    none = [GOOD[0], task("note", "eng-implement", ["build"], milestone=True), GOOD[2]]
    none[2] = {**GOOD[2], "depends_on": ["note"]}
    assert any("'build'" in p and "needs a review task" in p for p in found(root, none))
    late = [GOOD[0], task("note", "eng-implement", ["build"], milestone=True), {**GOOD[1], "depends_on": ["note"]}]
    late.append({**GOOD[2], "depends_on": ["review"]})
    assert any("'build'" in p and "needs a review task" in p for p in found(root, late))   # the review is behind a milestone
    through = [GOOD[0], task("step", "eng-implement", ["build"]), {**GOOD[1], "depends_on": ["step"]}, {**GOOD[2]}]
    assert not any("'build'" in p for p in found(root, through))    # a review task reached through another task is enough
    assert found(root, GOOD) == []                                    # the review is itself the milestone


def test_a_product_task_is_reviewed_by_a_critique_task_and_an_eng_task_by_a_code_review(root):
    spec = [task("spec", "product-feature-spec", run="delegate", exit=[{"exists": "docs/product/specs/<feature>.md"}]),
            task("critique", "core-critique", ["spec"], milestone=True)]
    assert found(root, spec) == []


def test_a_delegated_task_of_an_area_with_no_review_skill_needs_a_milestone_after_it(root):
    copy_task = task("copy", "mkt-social-copy", run="delegate")
    assert any("no review skill needs a milestone" in p for p in found(root, [copy_task]))
    assert any("no review skill needs a milestone" in p for p in found(root, [copy_task, task("later", "eng-implement", ["copy"])]))
    assert found(root, [copy_task, task("later", "eng-implement", ["copy"], milestone=True)]) == []


def test_a_delegated_skill_whose_side_effects_cannot_be_read_is_reported(root):
    out = found(root, [task("imp", "ops-imported-skill", run="delegate", milestone=False), task("later", "eng-implement", ["imp"], milestone=True)])
    assert any("'imp'" in p and "side effects cannot be read" in p for p in out)
    (root / "skills" / "eng-broken").mkdir()
    (root / "skills" / "eng-broken" / "SKILL.md").write_text("---\nname: eng-broken\n  bad: [\n---\n")
    out = found(root, [task("b", "eng-broken", run="delegate")])
    assert any("'b'" in p and "side effects cannot be read" in p for p in out)
    assert not any("side effects cannot be read" in p for p in found(root, GOOD))


@pytest.mark.parametrize("work, review, ok", [
    ("eng-implement", "eng-code-review", True), ("eng-implement", "core-critique", False),
    ("eng-architecture", "core-critique", True), ("eng-architecture", "eng-code-review", False),
    ("product-feature-spec", "core-critique", True), ("product-feature-spec", "eng-code-review", False)])
def test_the_review_task_after_delegated_work_is_the_skill_of_its_kind(root, work, review, ok):
    skill(root, "eng-architecture")
    tasks = [task("work", work, run="delegate", exit=[{"exists": "docs/x/<task>.md"}]), task("rev", review, ["work"], milestone=True)]
    assert any("needs a review task" in p for p in found(root, tasks)) is (not ok)
    assert flow_files.review_skill_for(work, str(root)) == ("eng-code-review" if work == "eng-implement" else "core-critique")


def test_a_hard_limit_review_task_is_not_retry_once(root):
    tasks = copy.deepcopy(GOOD)
    tasks[1].update(review="hard-limit", on_fail="retry-once")
    assert any("hard-limit" in p and "retry-once" in p for p in found(root, tasks))


# --- the four code flows, as keyed -------------------------------------------------------------------------------------

def flow(name):
    return flow_files.load(name, str(REPO))


def spec_of(name):
    return [(t["key"], t["skill"], t["depends_on"], t["milestone"], t.get("run", "session")) for t in flow(name)["tasks"]]


TABLE = {
    "fix-bug": [("root-cause", "eng-root-cause", [], True, "session"), ("tests", "eng-unit-tests", ["root-cause"], False, "delegate"),
                ("implement", "eng-implement", ["tests"], False, "delegate"), ("review", "eng-code-review", ["implement"], True, "session"),
                ("pull-request", "ops-pull-request", ["review"], True, "session")],
    "build-feature": [("spec", "product-feature-spec", [], True, "session"), ("design", "eng-architecture", ["spec"], True, "session"),
                      ("tests", "eng-unit-tests", ["design"], False, "delegate"), ("implement", "eng-implement", ["tests"], False, "delegate"),
                      ("integration", "eng-integration-tests", ["implement"], False, "delegate"),
                      ("docs", "eng-docs", ["integration"], False, "delegate"), ("review", "eng-code-review", ["docs"], True, "session"),
                      ("pull-request", "ops-pull-request", ["review"], True, "session")],
    "code-change": [("implement", "eng-implement", [], False, "delegate"), ("review", "eng-code-review", ["implement"], True, "session"),
                    ("pull-request", "ops-pull-request", ["review"], True, "session")],
    "improve-code": [("impact", "eng-impact-analysis", [], False, "session"), ("options", "eng-tradeoffs", ["impact"], True, "session"),
                     ("refactor", "eng-refactor", ["options"], False, "delegate"), ("review", "eng-code-review", ["refactor"], True, "session"),
                     ("pull-request", "ops-pull-request", ["review"], True, "session")],
}
REVIEW_EXIT = [{"exists": "docs/engineering/reviews/<change>.md"}, {"verdict": "docs/engineering/reviews/<change>.md"}]
EXITS = {   # the exact table of the specification (5.2); every delegated task's exit reads its brief, a review task's reads its file
    "root-cause": [{"section": "docs/engineering/plans/<task>.md#Root cause"}],
    "spec": [{"readiness": {"file": "docs/product/specs/<feature>.md", "label": "Ready for architecture"}}],
    "design": [{"exists": "docs/engineering/designs/<feature>.md"}],
    "impact": [{"section": "docs/engineering/plans/<task>.md#Impact"}],
    "options": None, "pull-request": None,
}


@pytest.mark.parametrize("name", sorted(TABLE))
def test_the_four_code_flows_have_the_tasks_dependencies_and_milestones_of_the_table(name):
    assert spec_of(name) == TABLE[name]


@pytest.mark.parametrize("name", sorted(TABLE))
def test_the_four_code_flows_pass_problems_with_no_finding(name):
    raw = json.loads((REPO / "flows" / f"{name}.json").read_text(encoding="utf-8"))
    assert flow_files.problems(raw, name, str(REPO)) == []


@pytest.mark.parametrize("name", sorted(TABLE))
def test_each_task_has_the_exit_the_table_gives_it(name):
    for t in flow(name)["tasks"]:
        if t.get("run") == "delegate":
            assert t["exit"] == [{"section": BRIEF + "#Result"}], (name, t["key"])
            assert t["on_fail"] in ("person", "brief-then-person", "retry-once")
        elif t["skill"] == "eng-code-review":
            assert t["exit"] == REVIEW_EXIT and t["review"] == "standard", (name, t["key"])
        else:
            assert t.get("exit") == EXITS[t["key"]], (name, t["key"])
        assert not any(c.get("no_open") for c in t.get("exit", [])), "no no_open on the specification (a ready spec may keep OPENs)"


@pytest.mark.parametrize("name", sorted(TABLE))
def test_each_pull_request_text_commits_the_reviewed_change_after_the_review_is_approved(name):
    text = {t["key"]: t["text"] for t in flow(name)["tasks"]}["pull-request"]
    assert "`approved` line" in text and "one commit over its base" in text and "stop at the confirmation gate" in text
    assert text.index("Commit the reviewed change") < text.index("prepare its pull request")


def test_build_feature_reads_the_documentation_before_its_review_and_does_not_say_it_is_reviewed():
    text = {t["key"]: t["text"] for t in flow("build-feature")["tasks"]}
    assert "reviews/" not in text["docs"] and "is reviewed" not in text["docs"]
    assert "implemented, tested and documented" in text["review"] and "Fix nothing in this task" in text["review"]


def test_the_review_added_to_code_change_names_the_brief_as_the_intent_of_the_change():
    text = {t["key"]: t["text"] for t in flow("code-change")["tasks"]}["review"]
    assert "docs/workbench/tasks/<task>-implement.md" in text and "intent" in text


def test_no_delegated_code_flow_task_is_a_milestone_and_each_delegated_task_has_a_review_before_the_first_milestone():
    for name in TABLE:
        tasks = flow(name)["tasks"]
        assert not [t["key"] for t in tasks if t.get("run") == "delegate" and t["milestone"]]
        assert [t["key"] for t in tasks if t["skill"] == "eng-code-review"] == ["review"]


def test_the_flow_files_say_nothing_a_model_id_or_a_tool_would():
    for name in TABLE:
        raw = (REPO / "flows" / f"{name}.json").read_text(encoding="utf-8")
        assert re.search(r"\b(claude|anthropic|opus|sonnet|haiku|gpt|deepseek)\b", raw, re.I) is None


def test_a_task_that_reads_a_review_finding_does_not_have_to_come_after_the_review_that_writes_it():
    """eng-implement may take `one finding of a review` as its input; a flow that has the review after the implementation reads
    it on a rerun after `request changes` (the review loop), so the dependency rule does not ask for a reorder (code-change)."""
    flow = flow_files.load("code-change", str(REPO))
    skills = {name: {**{k: v for k, v in __import__("skill_meta").declared(str(REPO / "skills" / name)).items() if k in ("inputs", "outputs", "updates")},
                     "skill_md": (REPO / "skills" / name / "SKILL.md").read_text(encoding="utf-8")}
              for name in ("eng-implement", "eng-code-review", "ops-pull-request")}
    assert flow_files.dependency_problems(flow, skills) == []
    plain = {**flow, "tasks": [flow["tasks"][0], {**flow["tasks"][1], "skill": "ops-pull-request"}]}
    assert flow_files.dependency_problems(plain, {**skills, "ops-pull-request": {**skills["ops-pull-request"], "outputs": ["docs/engineering/reviews/<change>.md"]}}), \
        "a later writer that is not a review task is still a miss"
