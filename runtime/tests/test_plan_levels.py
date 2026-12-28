"""The level of a plan (issue #1450, package A1): a flow's `by_level` and `text_at` decide which steps the router's plan
holds, the plan card says the level and why, and the person changes it with `plan-level`. Offline: the flow files of the
repository for the steps, and the stand-in tree of test_plan_deliveries.py for the operations.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_plan_levels.py
"""
from __future__ import annotations

import copy
import json
import re
import threading
from pathlib import Path

import pytest

import standin_tree as st
import test_plan_deliveries as many

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
plan = st.load("plan")
flow_files = st.load("flow_files")
operations = st.load("operations")
phrases = st.load("phrases")
router = st.load("router")
skill_meta = st.load("skill_meta")

ROOT = str(st.REPO)
FLOWS = ("build-feature", "fix-bug", "improve-code", "code-change")
LEVELS = ("small", "standard", "large")
GATE_SKILL = "ops-pull-request"
STEPS = {   # (flow, level): the keys of the tasks, the gate task included
    ("build-feature", "small"): ["implement", "pull-request"],
    ("build-feature", "standard"): ["spec", "tests", "implement", "pull-request"],
    ("fix-bug", "small"): ["implement", "pull-request"],
    ("fix-bug", "standard"): ["root-cause", "tests", "implement", "pull-request"],
    ("improve-code", "small"): ["refactor", "pull-request"],
    ("improve-code", "standard"): ["impact", "refactor", "pull-request"],
    ("code-change", "small"): ["implement", "pull-request"],
    ("code-change", "standard"): ["implement", "pull-request"],
}
NO_REVIEW = "The change is on the current branch. It had no separate review: say so."
DOC_PATH = re.compile(r"docs/[A-Za-z0-9_./<>-]*[A-Za-z0-9>/]")


def gated(name: str) -> set:
    return flow_files.gated_skills(flow_files.load(name, ROOT)["tasks"], ROOT)


def at(name: str, level: str) -> dict:
    """The steps, never in one go (runtime/tests/test_large_plan.py holds that)."""
    return flow_files.at_level(name, level, gated(name), ROOT, one_job=False)


def raw(name: str) -> dict:
    return json.loads((st.REPO / "flows" / f"{name}.json").read_text(encoding="utf-8"))


# --- the steps of each flow at each level -----------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", FLOWS)
@pytest.mark.parametrize("level", LEVELS)
def test_each_flow_at_each_level_has_whole_dependencies_and_one_gate_task_last(name, level):
    tasks = at(name, level)["tasks"]
    keys = [t["key"] for t in tasks]
    assert keys == STEPS.get((name, level), [t["key"] for t in flow_files.load(name, ROOT)["tasks"]])
    for n, t in enumerate(tasks):
        assert set(t["depends_on"]) <= set(keys[:n]), f"{t['key']} depends on {t['depends_on']}"
        assert t["depends_on"] or n == 0, f"{t['key']} lost its dependency"
    assert [t["skill"] for t in tasks].count(GATE_SKILL) == 1 and tasks[-1]["skill"] == GATE_SKILL
    assert level != "small" or len(tasks) <= 3
    assert gated(name) == {GATE_SKILL}


@pytest.mark.parametrize("name", FLOWS)
def test_large_is_the_flow_as_it_loads_and_hashes_as_today(name):
    flow = flow_files.load(name, ROOT)
    assert at(name, "large") == flow
    bare = raw(name)
    bare.pop("by_level")
    for key in ("one_job", "one_job_steps", "one_job_review"):
        bare.pop(key, None)
    for task in bare["tasks"]:
        task.pop("text_at", None)
    assert flow_files.template_sha256(flow) == flow_files.template_sha256(flow_files.normalise(bare, name, ROOT))
    pack = [t["skill"] for t in flow["tasks"]]
    assert plan.plan_hash(plan.from_flow(at(name, "large"), ROOT, pack)) == plan.plan_hash(plan.from_flow(flow, ROOT, pack))
    assert all("text_at" not in t for t in flow["tasks"])


def test_the_level_texts_are_the_ones_decided():
    build = {t["key"]: t for t in at("build-feature", "small")["tasks"]}
    assert build["implement"]["text"] == ("Level: small. Make the change this request describes; first write a test that fails "
                                          "without it. Propose the commit, do not make it.")
    standard = {t["key"]: t for t in at("build-feature", "standard")["tasks"]}
    whole = {t["key"]: t for t in flow_files.load("build-feature", ROOT)["tasks"]}
    assert standard["spec"]["text"] == whole["spec"]["text"]
    for key in ("tests", "implement"):
        assert "design" not in standard[key]["text"] and "Level:" not in standard[key]["text"]
    fix = {t["key"]: t for t in at("fix-bug", "small")["tasks"]}["implement"]["text"]
    assert fix.startswith("Level: small. ") and "file and line" in fix and "fails without it" in fix
    refactor = {t["key"]: t for t in at("improve-code", "small")["tasks"]}["refactor"]["text"]
    assert refactor.startswith("Level: small. ") and "decision record" not in refactor and "plan" not in refactor
    standard = {t["key"]: t for t in at("improve-code", "standard")["tasks"]}["refactor"]["text"]
    assert "Impact section" in standard and "decision record" not in standard
    for name in ("build-feature", "fix-bug", "improve-code"):
        gate_today = flow_files.load(name, ROOT)["tasks"][-1]["text"]
        for level in ("small", "standard"):
            text = at(name, level)["tasks"][-1]["text"]
            assert text.startswith(NO_REVIEW + " Prepare its pull request"), (name, level, text)
            assert gate_today.endswith(text[len(NO_REVIEW) + 1:]), (name, level)


def unwritten(tasks: list) -> list:
    """The documents a task's text names that neither it nor a task before it writes."""
    out, written = [], []
    for t in tasks:
        meta = skill_meta.declared(str(st.REPO / "skills" / t["skill"]))
        written += meta["outputs"] + meta["updates"]
        for path in DOC_PATH.findall(t["text"]):
            if not any(plan.same_artifact(path, o) for o in written):
                out.append((t["key"], path))
    return out


@pytest.mark.parametrize("name", FLOWS)
@pytest.mark.parametrize("level", LEVELS)
def test_no_level_text_names_a_document_no_kept_task_writes(name, level):
    assert unwritten(at(name, level)["tasks"]) == []


def test_a_text_that_names_a_skipped_document_is_found():
    tasks = copy.deepcopy(at("build-feature", "standard")["tasks"])
    tasks[1]["text"] += " Read docs/engineering/designs/ first."
    assert unwritten(tasks) == [("tests", "docs/engineering/designs/")]


@pytest.mark.parametrize("change, said", [
    (lambda d: d["tasks"][3].update(text_at={"large": "x"}), "text_at"),
    (lambda d: d["tasks"][3].update(text_at={"tiny": "x"}), "text_at"),
    (lambda d: d["tasks"][3].update(text_at={"small": " "}), "text_at"),
    (lambda d: d["tasks"][3].update(text_at="x"), "text_at"),
    (lambda d: d["tasks"][1].update(text_at={"small": "x"}), "does not run"),     # the design is not a step of small
    (lambda d: d["tasks"][3].update(text_at={"small": "use {nothing}"}), "nothing"),
    (lambda d: (d.pop("by_level"), d["tasks"][3].update(text_at={"small": "x"})), "by_level"),
])
def test_a_wrong_text_at_refuses_the_flow(change, said):
    data = raw("build-feature")
    for task in data["tasks"]:
        task.pop("text_at", None)
    change(data)
    found = flow_files.problems(data, "build-feature", ROOT)
    assert found and any(said in p for p in found), found


def test_the_gate_task_may_say_its_own_text_at_a_level_it_is_added_to():
    data = raw("build-feature")
    data["tasks"][-1]["text_at"] = {"small": "x"}
    assert flow_files.problems(data, "build-feature", ROOT) == []


def test_a_flow_with_no_by_level_keeps_every_step_at_every_level():
    flow = flow_files.load("market-positioning", ROOT)
    assert flow_files.levels_of("market-positioning", ROOT) is None
    for level in LEVELS:
        assert flow_files.at_level("market-positioning", level, set(), ROOT) == flow


# --- the plan: its level, the card and the change --------------------------------------------------------------------------------


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = many.tree.__wrapped__(tmp_path, monkeypatch)
    task = lambda key, skill, deps: {"key": key, "skill": skill, "title": f"Step {key}", "text": f"do {key}.",   # noqa: E731
                                     "depends_on": deps, "milestone": False}
    flow = {"flow": "demo", "title": "Demo flow",
            "tasks": [task("a", "demo-asks", []), task("b", "demo-writes", ["a"]), task("c", "demo-asks", ["b"])],
            "by_level": {"small": ["a"], "standard": ["a", "b"], "large": ["a", "b", "c"]}}
    (built["tree"] / "flows" / "demo.json").write_text(json.dumps(flow), encoding="utf-8")
    many.reply(built, many.FLOW)
    return built


def said(monkeypatch, security) -> None:
    """The router's read also holds `security` (nothing reads it from the request yet)."""
    real = router.read_route
    monkeypatch.setattr(router, "read_route", lambda *a, **k: dict(real(*a, **k), security=security))


def planned(tree, text: str = "Tell me which market to go after first.") -> tuple:
    out = many.routed(tree, text)
    return str(tree["project"]), out["pending_id"], ops.pending(str(tree["project"]), out["pending_id"])


def keys(item: dict) -> list:
    return [t["key"] for t in item["payload"]["tasks"]]


def open_plans(path: str) -> list:
    return [p["id"] for p in ops.pending(path)["pending"] if p["kind"] == "plan"]


def test_a_routed_flow_keeps_every_step_and_the_card_says_why_in_one_line(tree):
    path, pending_id, item = planned(tree)
    assert keys(item) == ["a", "b", "c"]
    assert item["payload"]["levels"] == [{"delivery": 1, "item": "Tell me which market to go after first.", "level": "large",
                                          "reason": "LEVEL_NOT_READ", "by": "default", "security": None,
                                          "offers": ["standard", "large"]}]
    lines = item["body"].split("\n")
    at_source = next(n for n, line in enumerate(lines) if line.startswith("Source:"))
    assert lines[at_source + 1] == "Level: Size not known: every step."
    assert [line for line in lines if line.startswith("Level:")] == [lines[at_source + 1]]


def test_the_conversations_reply_says_the_level_line_in_the_persons_language(tree):
    many.configure(tree, {**many.AGENTS, "planning": {"pack": "planning", "max_runs_per_day": 10}})
    path = str(tree["project"])
    out = ops.say(path, "Tell me which market to go after first.")
    assert "Size not known: every step." in out["reply"].split("\n")
    assert "Large: every step, with a review." not in out["reply"]
    pt = {"language": "pt-BR"}
    say = lambda key: phrases.text(key, pt)   # noqa: E731
    line = plan.level_line({"level": "large", "reason": "LEVEL_NOT_READ", "offers": ["standard", "large"]}, say)
    assert line == "Tamanho não conhecido: todos os passos."  # validate: allow english-only -- the decided sentence
    line = plan.level_line({"level": "standard", "reason": "LEVEL_YOURS", "offers": ["standard", "large"]}, say)
    assert line == "Normal: menos passos, sem uma revisão separada. Você escolheu o tamanho."  # validate: allow english-only -- the decided sentences


def test_the_new_sentences_are_the_decided_ones():
    wanted = {
        "LEVEL_SMALL": "Small: make the change, then the pull request.",
        "LEVEL_STANDARD": "Standard: fewer steps, with no separate review.",
        "LEVEL_LARGE": "Large: every step, with a review.",
        "LEVEL_NOT_READ": "Size not known: every step.",
        "LEVEL_SECURITY": "This change touches security, so it cannot be small.",
        "LEVEL_NO_SMALL": "Not small: it may touch security.",
        "LEVEL_NAMED": "You chose this work, so it has every step.",
        "LEVEL_YOURS": "You chose this size.",
        "LEVEL_CHANGE": "Change the size",
        "PLAN_REPLACED": "This plan was replaced. Look at the new one.",
    }
    part = st.REPO / "runtime" / "phrases_parts"
    english = json.loads((part / "issue-1450.en.json").read_text(encoding="utf-8"))["table"]
    portuguese = json.loads((part / "issue-1450.pt-BR.json").read_text(encoding="utf-8"))["table"]
    assert english == wanted and set(portuguese) == set(wanted)
    assert phrases.text("LEVEL_YOURS", {"language": "pt-BR"}) == "Você escolheu o tamanho."  # validate: allow english-only -- the decided sentence


def test_the_person_changes_the_level_and_the_new_plan_runs(tree):
    path, old, item = planned(tree)
    out = ops.plan_level(path, old, item["payload"]["plan_sha256"], "standard")
    new = out["pending_id"]
    assert new != old and open_plans(path) == [new]
    after = ops.pending(path, new)
    assert keys(after) == ["a", "b"] and after["payload"]["plan_sha256"] == out["plan_sha256"] != item["payload"]["plan_sha256"]
    [level] = after["payload"]["levels"]
    assert (level["level"], level["reason"], level["by"], level["offers"]) == ("standard", "LEVEL_YOURS", "person", ["standard", "large"])
    assert "Level: Standard: fewer steps, with no separate review. You chose this size." in after["body"].split("\n")
    assert after["payload"]["run_dir"] == item["payload"]["run_dir"]                  # the run's own facts stay
    ops.approve(path, new, after["payload"]["plan_sha256"])
    assert [t["key"] for t in ops.status(path)["requests"][0]["tasks"]] == ["a", "b"]


def test_a_change_runs_no_router(tree):
    path, old, item = planned(tree)
    before = st.calls(tree["adapter"])
    ops.plan_level(path, old, item["payload"]["plan_sha256"], "standard")
    assert st.calls(tree["adapter"]) == before


@pytest.mark.parametrize("with_hash", [True, False])
def test_the_old_card_is_never_approved_after_a_change(tree, with_hash):
    path, old, item = planned(tree)
    sha = item["payload"]["plan_sha256"]
    ops.plan_level(path, old, sha, "standard")
    with pytest.raises(ops_core.OpsError, match="This plan was replaced. Look at the new one."):
        ops.approve(path, old, sha if with_hash else None)
    with pytest.raises(ops_core.OpsError, match="This plan was replaced"):
        ops.reject(path, old)
    with pytest.raises(ops_core.OpsError, match="This plan was replaced"):
        ops.plan_level(path, old, sha, "standard")
    assert ops.status(path)["requests"][0]["tasks"] == [] and len(open_plans(path)) == 1


def test_a_wrong_hash_changes_nothing(tree):
    path, old, _ = planned(tree)
    with pytest.raises(ops_core.OpsError, match="hash"):
        ops.plan_level(path, old, "0" * 64, "standard")
    assert open_plans(path) == [old]


def test_an_approval_and_a_change_one_wins(tree):
    path, old, item = planned(tree)
    sha = item["payload"]["plan_sha256"]
    ops.approve(path, old, sha)
    with pytest.raises(ops_core.OpsError):
        ops.plan_level(path, old, sha, "standard")
    assert open_plans(path) == [] and [t["key"] for t in ops.status(path)["requests"][0]["tasks"]] == ["a", "b", "c"]


def test_two_changes_at_once_one_wins(tree):
    path, old, item = planned(tree)
    sha, won, lost, ready = item["payload"]["plan_sha256"], [], [], threading.Barrier(2)

    def change(level):
        ready.wait()
        try:
            won.append(ops.plan_level(path, old, sha, level))
        except ops_core.OpsError as e:
            lost.append(str(e))

    threads = [threading.Thread(target=change, args=(level,)) for level in ("large", "standard")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(won) == 1 and len(lost) == 1, (won, lost)
    assert open_plans(path) == [won[0]["pending_id"]]


def test_a_new_plan_that_fails_leaves_the_old_one_open(tree, monkeypatch):
    path, old, item = planned(tree)

    def fails(*_a, **_k):
        raise plan.PlanError("no")

    monkeypatch.setattr(plan, "combine", fails)
    with pytest.raises(ops_core.OpsError, match="no plan can be built"):
        ops.plan_level(path, old, item["payload"]["plan_sha256"], "standard")
    assert open_plans(path) == [old]
    assert ops.pending(path, old)["status"] == "open"


@pytest.mark.parametrize("security, sentence", [
    (True, "This change touches security, so it cannot be small."),
    (None, "Not small: it may touch security."),
    ("false", "Not small: it may touch security."),
    (0, "Not small: it may touch security."),
])
def test_small_is_refused_unless_security_is_exactly_false(tree, monkeypatch, security, sentence):
    said(monkeypatch, security)
    path, old, item = planned(tree)
    assert "small" not in item["payload"]["levels"][0]["offers"]
    with pytest.raises(ops_core.OpsError, match=sentence):
        ops.plan_level(path, old, item["payload"]["plan_sha256"], "small")
    assert open_plans(path) == [old]


def test_small_is_offered_and_taken_when_security_is_false(tree, monkeypatch):
    said(monkeypatch, False)
    path, old, item = planned(tree)
    assert item["payload"]["levels"][0]["offers"] == ["small", "standard", "large"]
    new = ops.plan_level(path, old, item["payload"]["plan_sha256"], "small")["pending_id"]
    assert keys(ops.pending(path, new)) == ["a"]


@pytest.mark.parametrize("security", [None, 0, "", "false", True])
def test_a_route_that_says_small_while_security_is_not_false_keeps_every_step(security):
    routed = [{"item": "x", "reply": "", "route": {"kind": "route", "line": "r", "level": "small", "security": security,
                                                   "checked": {"ok": True, "flow": "code-change"}}}]
    out = plan.combine({"id": 1, "title": "x", "text": "x"}, routed,
                       {"code-change": flow_files.load("code-change", ROOT)}, {}, ROOT,
                       pack=["eng-implement", GATE_SKILL], limits={"max_running": 1, "timeout_seconds": 60, "retries": 0},
                       past=[], imported={})
    [level] = out["plan"]["payload"]["levels"]
    assert level["level"] == "large" and level["offers"] == [], "code-change has one set of steps: no choice"


def test_a_flow_the_person_named_keeps_every_step_and_offers_no_change(tree):
    path = str(tree["project"])
    request = ops.request(path, "Tell me which market to go after first.")["request"]
    out = ops.route(path, request, flow="demo")
    item = ops.pending(path, out["pending_id"])
    assert keys(item) == ["a", "b", "c"]
    [level] = item["payload"]["levels"]
    assert (level["level"], level["reason"], level["offers"]) == ("large", "LEVEL_NAMED", [])
    assert "Level: You chose this work, so it has every step." in item["body"].split("\n")
    with pytest.raises(ops_core.OpsError, match="no choice"):
        ops.plan_level(path, out["pending_id"], item["payload"]["plan_sha256"], "standard")


def test_two_deliveries_one_changed_the_other_and_the_links_stay(tree):
    many.reply(tree, many.FLOW, "reply-alpha.md")
    many.reply(tree, many.WRITES, "reply-beta.md")
    path, old, item = planned(tree, many.TWO)
    assert keys(item) == ["d1-a", "d1-b", "d1-c", "d2-demo-writes"]
    assert [v["delivery"] for v in item["payload"]["levels"]] == [1]                  # a skill has no level
    new = ops.plan_level(path, old, item["payload"]["plan_sha256"], "standard", delivery=1)["pending_id"]
    after = ops.pending(path, new)
    assert keys(after) == ["d1-a", "d1-b", "d2-demo-writes"]
    other = lambda i: dict(next(t for t in i["payload"]["tasks"] if t["key"] == "d2-demo-writes"))   # noqa: E731
    was, now = other(item), other(after)
    assert set(now.pop("depends_on")) <= set(was.pop("depends_on")) and now == was      # it no longer waits for the left out step
    assert [d["item"] for d in after["payload"]["deliveries"]] == [d["item"] for d in item["payload"]["deliveries"]]


def test_the_not_planned_lines_stay_after_a_change(tree):
    many.reply(tree, many.FLOW, "reply-alpha.md")
    many.reply(tree, many.PROSE, "reply-beta.md")
    path, old, item = planned(tree, many.TWO)
    new = ops.plan_level(path, old, item["payload"]["plan_sha256"], "standard")["pending_id"]  # one delivery has a choice
    after = ops.pending(path, new)
    assert after["payload"]["unrouted"] == item["payload"]["unrouted"] != []
    assert [line for line in after["body"].split("\n") if line.startswith("Not planned")] == \
           [line for line in item["body"].split("\n") if line.startswith("Not planned")]


def test_the_operation_is_the_terminals_of_the_group_request():
    row = next(r for r in operations.OPERATIONS if r["name"] == "plan-level")
    assert row["channels"] == ("terminal",) and row["natural"]["class"] == "G" and row["model"] is False
    assert "plan-level" in operations.GROUPS["request"]["operations"]


def test_a_rerouted_delivery_keeps_every_step():
    route = {"checked": {"ok": True, "flow": "build-feature"}, "line": "r"}
    flow = flow_files.load("build-feature", ROOT)
    pack = [t["skill"] for t in flow["tasks"]]
    assert plan.delivery_tasks(route, 1, {"build-feature": flow}, ROOT, pack, False) == plan.from_flow(flow, ROOT, pack)


# --- after the review ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", FLOWS)
def test_with_a_size_nobody_read_the_plan_and_its_hash_are_todays(monkeypatch, name):
    flow = flow_files.load(name, ROOT)
    pack = [t["skill"] for t in flow["tasks"]]

    def combined() -> dict:
        routed = [{"item": "x", "reply": "", "route": {"kind": "route", "line": "r", "checked": {"ok": True, "flow": name}}}]
        return plan.combine({"id": 1, "title": "x", "text": "x"}, routed, {name: flow}, {}, ROOT, pack=pack,
                            limits={"max_running": 1, "timeout_seconds": 60, "retries": 0}, past=[], imported={})["plan"]["payload"]

    with_levels = combined()
    monkeypatch.setattr(flow_files, "levels_of", lambda *_a, **_k: None)   # the planning of before this change
    today = combined()
    assert with_levels["levels"] and "levels" not in today
    assert (with_levels["tasks"], with_levels["plan_sha256"]) == (today["tasks"], today["plan_sha256"])


TOKEN = "ghp_" + "a1B2c3D4e5F6g7H8i9J0" * 2      # security-scan: allow secrets -- an invented token, the value under test


def with_a_rest(monkeypatch, rest: str) -> None:
    """The router's answer also leaves `rest` of the request out (the stand-in's answer never does)."""
    route = st.load("ops_simple_route")
    real = route.run
    monkeypatch.setattr(route, "run", lambda *a, **k: dict(real(*a, **k), rest=rest))


@pytest.mark.parametrize("text", ["Tell me which market to go after first.", many.TWO])
def test_a_credential_in_what_is_left_out_is_never_stored(tree, monkeypatch, text):
    with_a_rest(monkeypatch, f"also use {TOKEN}")
    path, old, item = planned(tree, text)
    assert "routed" in item["payload"] and TOKEN not in json.dumps(item)
    new = ops.plan_level(path, old, item["payload"]["plan_sha256"], "standard", delivery=1)["pending_id"]
    assert TOKEN not in json.dumps([ops.pending(path, old), ops.pending(path, new)])


def test_a_credential_in_a_quick_answer_is_never_stored(tree):
    many.reply(tree, many.FLOW, "reply-alpha.md")
    many.reply(tree, f"Route: demo-asks (direct)\nWhy: short\nNext: use {TOKEN}\n", "reply-beta.md")
    _, _, item = planned(tree, many.TWO)
    assert "routed" in item["payload"] and TOKEN not in json.dumps(item)


def test_what_is_left_out_stays_after_a_change(tree, monkeypatch):
    with_a_rest(monkeypatch, "send the invented letter")
    path, old, item = planned(tree)
    new = ops.plan_level(path, old, item["payload"]["plan_sha256"], "standard")["pending_id"]
    after = ops.pending(path, new)
    assert "Not planned: send the invented letter" in after["body"].split("\n")
    assert after["payload"]["unrouted"] == item["payload"]["unrouted"] != [] and "a part" in after["title"]


def test_a_change_records_who_made_it(tree):
    path, old, item = planned(tree)
    ops.plan_level(path, old, item["payload"]["plan_sha256"], "standard", channel="terminal")
    ctx = ops_core.context(path)
    assert ctx["store"].pending_get(ctx["conn"], old)["actor"] == "terminal"


def test_a_messaging_app_cannot_change_the_size(tree):
    path, old, item = planned(tree)
    with pytest.raises(ops_core.OpsError):
        ops.plan_level(path, old, item["payload"]["plan_sha256"], "standard", channel="messaging", sender="telegram:1")
    assert open_plans(path) == [old]


@pytest.mark.parametrize("act", ["approve", "reject", "change"])
def test_an_act_that_loses_the_race_says_the_plan_was_replaced_in_the_persons_language(tree, monkeypatch, act):
    path, old, item = planned(tree)
    sha = item["payload"]["plan_sha256"]
    real_context = ops_core.context

    def portuguese(project):
        ctx = real_context(project)
        ctx["cfg"]["language"] = "pt-BR"
        return ctx

    monkeypatch.setattr(ops_core, "context", portuguese)
    ctx = real_context(path)
    done = []

    def first_the_other(module, name):
        real = getattr(module, name)

        def wrapped(*a, **k):
            if not done:
                done.append(1)
                ops.plan_level(path, old, sha, "standard")
            return real(*a, **k)

        monkeypatch.setattr(module, name, wrapped)

    if act == "approve":
        first_the_other(st.load("ops_waits"), "approve_plan")
    elif act == "reject":
        first_the_other(ctx["store"], "plan_reject")
    else:
        first_the_other(ctx["store"], "plan_replace")
    with pytest.raises(ops_core.OpsError, match="Este plano foi trocado. Veja o novo."):  # validate: allow english-only -- the decided sentence
        if act == "approve":
            ops.approve(path, old, sha)
        elif act == "reject":
            ops.reject(path, old)
        else:
            ops.plan_level(path, old, sha, "standard")
    assert len(open_plans(path)) == 1 and ops.status(path)["requests"][0]["tasks"] == []


def test_a_gated_skill_that_cannot_be_read_is_not_left_out_of_a_level():
    tasks = [{"key": "a", "skill": "invented-skill-that-is-not-there"}]
    assert flow_files.gated_skills(tasks, ROOT) == {"invented-skill-that-is-not-there"}


def test_a_failed_change_never_repeats_the_value_of_a_plain_error(tree, monkeypatch):
    path, old, item = planned(tree)

    def fails(*_a, **_k):
        raise ValueError("invalid literal for int(): 'the value refused'")

    monkeypatch.setattr(plan, "combine", fails)
    with pytest.raises(ops_core.OpsError, match="no plan can be built: ValueError at ") as caught:
        ops.plan_level(path, old, item["payload"]["plan_sha256"], "standard")
    assert "the value refused" not in str(caught.value) and open_plans(path) == [old]
