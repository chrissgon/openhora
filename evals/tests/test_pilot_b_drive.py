"""The driver of the path B pilot (evals/pilots/path-b/drive.py, arms.py, report.py): offline, with no container, no model and
no token. The arms run with the stand-ins of the stub mode, and the runtime's own stand-in tree for arm B.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_pilot_b_drive.py
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PILOT = REPO / "evals" / "pilots" / "path-b"
sys.path.insert(0, str(REPO / "runtime"))
sys.path.insert(0, str(REPO / "runtime" / "tests"))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


drive = _load("pilot_b_drive_under_test", PILOT / "drive.py")
arms = drive.arms
report = drive.report

TOKEN = "CLAUDE_CODE_OAUTH_TOKEN"
PLANTED = "sk-ant-oat01-PLANTED"
# PILOT-SPEC 5.5, written again here: the keys of a result line and the closed list of causes.
LINE_KEYS = {"arm", "task", "run", "attempt", "counted", "outcome", "cause", "ended", "deliverables_present", "hidden_checks",
             "grade_mean", "assertions", "tokens", "cost_usd", "contained_runs", "wall_ms", "interruptions",
             "predicted_interruptions", "nodes", "pick", "turns", "changeset_blocked", "release_started", "stub", "commit",
             "model", "adapter", "grader", "measurement_version", "date"}
CAUSES = {"ok", "unanswered-question", "pick-invalid", "compile-refused", "node-failed", "node-blocked", "node-cancelled",
          "node-other", "capped", "turn-cap", "question-loop", "settings-written", "deliverable-missing", "hidden-checks-failed",
          "below-threshold", "timeout", "infra-adapter", "infra-early-end", "infra-refused", "infra-auth", "infra-stopped",
          "infra-lab-error", "infra-grade-refused"}
OUTCOMES = {"completed", "unanswered", "incomplete", "infrastructure"}
WRITTEN = []        # every line the tests below write, for test_line_form


def check_line(line):
    assert set(line) == LINE_KEYS, set(line) ^ LINE_KEYS
    assert line["outcome"] in OUTCOMES and line["cause"] in CAUSES
    assert line["ended"] in ("end", "effect", "end-question", "none")
    assert line["counted"] == (line["outcome"] != "infrastructure")
    assert str(Path.home()) not in json.dumps(line)
    WRITTEN.append(line)


FACTS = {"commit": "a" * 40, "measurement_version": 12, "grader": "claude-sonnet-5-5", "adapter": "claude-code",
         "date": "2026-12-23"}


# --- the scripted person ------------------------------------------------------------------------------------------

KEY = {"questions": [
    {"match": "(?i)\\b(shade|hex)\\b", "answer": "Use #2F5D3A exactly.", "example": "Which exact shade should I use?"},
    {"match": "(?i)\\bfont\\b", "answer": "Keep the serif.", "example": "Which font should stay?"},
    {"match": "(?i)\\bwhere\\b", "answer": "In the identity file.", "example": "Where should it go?"}]}


def test_answer_for():
    answer, record = drive.answer_for(KEY, ["Which shade do you want?", "Anything else?"])
    assert answer == "Use #2F5D3A exactly."
    assert record == {"asked": ["Which shade do you want?", "Anything else?"], "matched": [0], "answered": True,
                      "unmatched_lines": ["Anything else?"]}
    # the first entry that fits decides; several entries are joined in key order, not in the order of the lines
    answer, record = drive.answer_for(KEY, ["Where should it go?", "Which hex do you want, and which font?"])
    assert answer == "Use #2F5D3A exactly.\nIn the identity file." and record["matched"] == [0, 2]
    # the same answer twice is said once
    assert drive.answer_for(KEY, ["Which shade?", "Which hex?"])[0] == "Use #2F5D3A exactly."
    # no line fits: None
    answer, record = drive.answer_for(KEY, ["Do you like cake?"])
    assert answer is None and record["answered"] is False and record["matched"] == []
    # a Recommended: line is never read as an answer
    assert drive.answer_for(KEY, ["Recommended: use #2F5D3A, ok?"])[0] is None
    assert drive.asked_lines("one\n  Which shade?  \nRecommended: x\nlast?") == ["Which shade?", "last?"]


def test_turn_prompt():
    assert drive.turn_prompt("Make it green.", [(["Which shade?", "Which font?"], "Use #2F5D3A exactly.")]) == (
        "Make it green.\n\nEarlier in this work you asked, and the person answered:\nQ: Which shade?\nQ: Which font?\n"
        "A: Use #2F5D3A exactly.\nContinue the work.")
    two = drive.turn_prompt("R", [(["a?"], "x"), (["b?"], "y")])
    assert two == "R\n\nEarlier in this work you asked, and the person answered:\nQ: a?\nA: x\nQ: b?\nA: y\nContinue the work."


def test_globs_and_picks():
    assert drive.glob_matches("site/**/*.css", "site/a.css") and drive.glob_matches("site/**/*.css", "site/x/y.css")
    assert not drive.glob_matches("site/**/*.css", "other/a.css")
    assert drive.glob_matches("docs/brand/identity.md", "docs/brand/identity.md")
    assert drive.pick_accurate(["new:docs/a/<x>.md=wholesale", "doc:docs/b.md"], ["doc:docs/b.md", "new:docs/a/<x>.md=other"])
    assert not drive.pick_accurate(["doc:docs/b.md"], ["doc:docs/b.md", "doc:docs/c.md"])


# --- the outcomes -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind,expected", [
    ("adapter", ("infrastructure", "infra-adapter")), ("early_end", ("infrastructure", "infra-early-end")),
    ("refused", ("infrastructure", "infra-refused")), ("auth", ("infrastructure", "infra-auth")),
    ("stopped", ("infrastructure", "infra-stopped")), ("paused", ("infrastructure", "infra-adapter")),
    ("timeout", ("incomplete", "timeout")), ("settings", ("incomplete", "settings-written"))])
def test_failure_outcome(kind, expected):
    assert drive.failure_outcome(kind) == expected


def test_outcome_precedence(tmp_path):
    with pytest.raises(ValueError):
        drive.failure_outcome("internal")
    # the end of a runtime arm (step 7.1)
    tasks = lambda *states: [{"id": i + 1, "state": s} for i, s in enumerate(states)]  # noqa: E731
    assert drive.end_of_runtime_arm(tasks("done", "done"), set()) == ("end", None)
    assert drive.end_of_runtime_arm(tasks("done", "waiting"), {2}) == ("effect", None)
    assert drive.end_of_runtime_arm(tasks("done", "waiting"), set()) == (None, "node-other")
    assert drive.end_of_runtime_arm(tasks("waiting", "failed"), set()) == (None, "node-failed")
    assert drive.end_of_runtime_arm(tasks("blocked", "failed"), set()) == (None, "node-blocked")
    assert drive.end_of_runtime_arm(tasks("done", "cancelled"), set()) == (None, "node-cancelled")
    assert drive.count_nodes(["done", "failed", "blocked", "cancelled", "waiting"]) == {
        "planned": 5, "done": 1, "failed": 1, "blocked": 1, "other": 2}

    # the order of the checks after the end: the deliverables, the hidden checks, the grader
    fixture = tmp_path / "fixture"
    (fixture / "docs").mkdir(parents=True)
    (fixture / "docs" / "context.md").write_text("context\n", encoding="utf-8")
    task_dir = tmp_path / "task"
    (task_dir / "hidden").mkdir(parents=True)
    (task_dir / "hidden" / "test_x.py").write_text("", encoding="utf-8")
    task = {"deliverables": [{"glob": "docs/out/*.md", "min_count": 2}], "grader_files": ["docs/context.md"], "hidden": "hidden"}
    calls = []

    def graded(mean_true, total=4, refused=0):
        def grade(grade_dir, case, response, delta, inputs):
            calls.append("grade")
            if len([c for c in calls if c == "grade"]) <= refused:
                return {"refused": 1, "reason": "no"}
            return {"assertion_results": [{"passed": i < mean_true} for i in range(total)]}
        return grade

    def hidden(result):
        def run(cwd):
            calls.append("hidden")
            return result
        return run

    def made(files):
        cwd = tmp_path / "grade" / "cwd"
        shutil.rmtree(tmp_path / "grade", ignore_errors=True)
        cwd.mkdir(parents=True)
        for rel in files:
            (cwd / rel).parent.mkdir(parents=True, exist_ok=True)
            (cwd / rel).write_text("x\n", encoding="utf-8")
        calls.clear()
        return str(cwd)

    def go(files, hid, grade):
        cwd = made(files)
        return drive.assess(task, "request", ["a", "b", "c", "d"], cwd, str(fixture), {}, "reply", task_dir=str(task_dir),
                            hidden=hid, grade=grade)

    both = ["docs/out/a.md", "docs/out/b.md"]
    short = go(["docs/out/a.md"], hidden(False), graded(0))
    assert (short["outcome"], short["cause"], short["deliverables_present"], short["hidden_checks"]) == (
        "incomplete", "deliverable-missing", False, "none") and calls == []
    failing = go(both, hidden(False), graded(0))
    assert (failing["outcome"], failing["cause"], failing["hidden_checks"]) == ("incomplete", "hidden-checks-failed", "failed")
    assert calls == ["hidden"]
    low = go(both, hidden(True), graded(2))
    assert (low["outcome"], low["cause"], low["grade_mean"]) == ("incomplete", "below-threshold", 0.5) and calls == ["hidden", "grade"]
    edge = go(both, hidden(True), graded(4, total=5))
    assert (edge["outcome"], edge["cause"], edge["grade_mean"]) == ("completed", "ok", 0.8) and edge["hidden_checks"] == "passed"
    again = go(both, hidden(True), graded(4, refused=2))
    assert again["outcome"] == "completed" and calls.count("grade") == 3
    refused = go(both, hidden(True), graded(4, refused=5))
    assert (refused["outcome"], refused["cause"]) == ("infrastructure", "infra-grade-refused") and calls.count("grade") == 3


# --- the cost -----------------------------------------------------------------------------------------------------

def test_cost(tmp_path):
    folder = tmp_path / "run"
    (folder / "outputs").mkdir(parents=True)
    (folder / "outputs" / "raw.json").write_text(json.dumps({"type": "result", "usage": {
        "input_tokens": 3000000, "output_tokens": 1000000, "cache_read_input_tokens": 2000000,
        "cache_creation_input_tokens": 400000}}), encoding="utf-8")
    empty = tmp_path / "nothing"
    empty.mkdir()
    tally = drive.Tally()
    tally.add(str(folder))
    assert tally.tokens == {"input": 3000000, "output": 1000000, "cache_read": 2000000, "cache_write": 400000, "unknown_responses": 0}
    # the Haiku entry of runtime/prices.json: 0.1, 0.5, 0.01 and 0.125 dollars per million tokens
    assert tally.cost() == round(3 * 0.1 + 1 * 0.5 + 2 * 0.01 + 0.4 * 0.125, 4) == 0.87
    tally.add(str(empty))
    assert tally.tokens["unknown_responses"] == 1 and tally.runs == 2 and tally.cost() == 0.87


# --- the preflight and the token -----------------------------------------------------------------------------------

def tree_of(root):
    return sorted(str(p) for p in Path(root).rglob("*")) if Path(root).exists() else []


def text_of(root):
    return "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in map(Path, tree_of(root)) if p.is_file())


def test_preflight_messages(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv(TOKEN, PLANTED)
    out = tmp_path / "out"
    monkeypatch.setattr(drive.lab, "credential_missing", lambda model=None: [TOKEN])
    assert drive.main(["--preflight"]) == 2
    seen = capsys.readouterr()
    assert f"Error: {TOKEN} is not set and was not found in the secret store. Export it, or start with: uv run --with " \
           "keyring==25.7.0 python3 evals/pilots/path-b/drive.py" in seen.err
    assert PLANTED not in seen.out + seen.err
    assert drive.main(["--out", str(out), "--arms", "B"]) == 2          # a real run starts with the same preflight
    seen = capsys.readouterr()
    assert TOKEN in seen.err and PLANTED not in seen.out + seen.err
    assert PLANTED not in text_of(out) and not list(out.glob("lines")) if out.exists() else True

    monkeypatch.setattr(drive.lab, "credential_missing", lambda model=None: [])

    class Runtime:
        def __getitem__(self, model):
            return {"value": None, "source": "runtime", "reason": None}

    monkeypatch.setattr(drive.ops_core, "Keys", Runtime)
    assert drive.main(["--preflight"]) == 2
    seen = capsys.readouterr()
    assert drive.ops_core.own_key_name(TOKEN) in seen.err and "must run on" in seen.err
    assert PLANTED not in seen.out + seen.err

    class Lab:
        def __getitem__(self, model):
            return {"value": None, "source": "lab", "reason": None}

    monkeypatch.setattr(drive.ops_core, "Keys", Lab)
    monkeypatch.setattr(drive.lab, "image", lambda: {"digest": None, "problem": "the eval image is not here", "setup": "x"})
    assert drive.main(["--preflight"]) == 2
    assert "the eval image is not here" in capsys.readouterr().err
    monkeypatch.setattr(drive.lab, "image", lambda: {"digest": "sha256:" + "1" * 64})
    monkeypatch.setattr(drive, "git", lambda cwd, *a, **k: subprocess.CompletedProcess([], 0, " M file\n", ""))
    assert drive.main(["--preflight"]) == 2
    assert "uncommitted" in capsys.readouterr().err


def test_out_rules(tmp_path, capsys):
    assert drive.main(["--out", "relative", "--stub"]) == 2
    assert drive.main(["--out", str(REPO / "somewhere"), "--stub"]) == 2          # inside the checkout
    full = tmp_path / "full"
    full.mkdir()
    (full / "x").write_text("x", encoding="utf-8")
    assert drive.main(["--out", str(full), "--stub"]) == 2
    err = capsys.readouterr().err
    assert "absolute" in err and "outside the checkout" in err and "empty or absent" in err
    assert drive.main(["--stub", "--out", str(tmp_path / "o"), "--arms", "R"]) == 2


def test_stub_refuses_a_set_credential(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv(TOKEN, PLANTED)
    out = tmp_path / "out"
    assert drive.main(["--stub", "--out", str(out)]) == 2
    seen = capsys.readouterr()
    assert f"Error: --stub runs with no credential; unset {TOKEN} for the stub run." in seen.err
    assert PLANTED not in seen.out + seen.err and not out.exists()
    assert drive.main(["--stub", "--one", "P:T1:1:1", "--out", str(out)]) == 2


# --- a task of the tests' own ------------------------------------------------------------------------------------

def tiny_task(root, key_match="(?i)shade", end_question=None):
    """A task with two skills (a document and a second one), a key with one question, and deliverables a stub can write."""
    folder = root / "tasks" / "T1"
    shutil.rmtree(folder, ignore_errors=True)
    (folder / "fixture" / "docs" / "brand").mkdir(parents=True)
    (folder / "fixture" / "docs" / "brand" / "strategy.md").write_text("# Strategy\n\n## Positioning\nold\n", encoding="utf-8")
    (folder / "fixture" / "AGENTS.md").write_text("# Project\n", encoding="utf-8")
    task = {"id": "T1", "title": "Colour", "request": "Make the primary colour forest green.",
            "deliverables": [{"glob": "docs/brand/identity.md", "min_count": 1, "examples": ["docs/brand/identity.md"]}],
            "grader_files": ["docs/brand/strategy.md"], "hidden": None, "diagnostic": []}
    key = {"task": "T1", "expected_targets": ["doc:docs/brand/identity.md"], "dependents_accepted": [],
           "questions": [{"match": key_match, "answer": "Use #2F5D3A exactly.", "example": "Which exact shade should I use?"}],
           "end_question": end_question}
    expected = {"flow": {"flow": "pb-t1-0", "tasks": [{"key": "a", "skill": "brand-identity", "text": "Do a.", "depends_on": []},
                                                      {"key": "b", "skill": "brand-guidelines", "text": "Do b.", "depends_on": ["a"]}]},
                "report": {"skills": ["brand-guidelines", "brand-identity"], "predicted_interruptions": 3,
                           "nodes": [{"key": "a", "skill": "brand-identity", "area": "brand", "writes": ["docs/brand/identity.md"]},
                                     {"key": "b", "skill": "brand-guidelines", "area": "brand", "writes": ["docs/brand/guidelines.md"]}]}}
    for name, data in (("task", task), ("key", key), ("assertions", {"task": "T1", "assertions": ["a", "b", "c"]}),
                       ("expected", expected)):
        (folder / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    return folder


@pytest.fixture
def pilot(monkeypatch, tmp_path):
    monkeypatch.setattr(drive, "TASKS", str(tmp_path / "tasks"))
    monkeypatch.setattr(drive, "run_facts", lambda: dict(FACTS))
    monkeypatch.delenv(TOKEN, raising=False)
    folder = tiny_task(tmp_path)

    def stubs(stub):
        monkeypatch.setattr(arms, "run_turn", stub.run_turn)
        monkeypatch.setattr(arms, "pick_call", stub.pick_call)
        monkeypatch.setattr(drive, "grade_call", stub.grade_call)

    return {"folder": folder, "out": str(tmp_path / "out"), "stubs": stubs}


def test_p_arm_with_stub_turns(pilot):
    stub = drive.Stub(drive.load_task("T1"))
    pilot["stubs"](stub)
    line = drive.run_one("P", "T1", 1, 1, pilot["out"], stub=True)
    check_line(line)
    assert (line["outcome"], line["cause"], line["ended"]) == ("completed", "ok", "end")
    assert line["turns"] == 2 and line["stub"] is True and line["interruptions"]["question"] == 1
    assert line["contained_runs"] == 2 and line["tokens"]["input"] == 2000 and line["grade_mean"] == 1.0
    assert line["nodes"] is None and line["pick"] == {"ids": [], "accurate": None} and line["turns"] == 2
    saved = json.loads((Path(pilot["out"]) / "lines" / "P-T1-r1-a1.json").read_text(encoding="utf-8"))
    assert saved == line
    asked = [json.loads(x) for x in (Path(pilot["out"]) / "questions" / "P-T1-r1-a1.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(asked) == 1 and asked[0]["answered"] is True and asked[0]["arm"] == "P" and asked[0]["matched"] == [0]
    # turn 2 was given the earlier question and its answer, and the deliverable it wrote is in the graded folder
    assert (Path(pilot["out"]) / "runs" / "P-T1-r1-a1" / "grade" / "cwd" / "docs" / "brand" / "identity.md").is_file()


def test_p_arm_settings_unanswered_and_end_question(pilot, monkeypatch, tmp_path):
    class Settings(drive.Stub):
        def writes(self, cwd, paths, label):
            super().writes(cwd, paths + [".claude/settings.json"], label)

    pilot["stubs"](Settings(drive.load_task("T1")))
    line = drive.run_one("P", "T1", 1, 1, pilot["out"], stub=True)
    check_line(line)
    assert (line["outcome"], line["cause"]) == ("incomplete", "settings-written")

    tiny_task(tmp_path, key_match="(?i)nothing that fits")          # the question matches no entry of the key
    pilot["stubs"](drive.Stub(drive.load_task("T1")))
    line = drive.run_one("P", "T1", 2, 1, pilot["out"], stub=True)
    check_line(line)
    assert (line["outcome"], line["cause"], line["turns"]) == ("unanswered", "unanswered-question", 1)
    questions = (Path(pilot["out"]) / "questions" / "P-T1-r2-a1.jsonl").read_text(encoding="utf-8")
    assert '"answered": false' in questions and "Which exact shade should I use?" in questions

    tiny_task(tmp_path, end_question="(?i)exact shade")             # the confirmation gate of the pull request
    pilot["stubs"](drive.Stub(drive.load_task("T1")))
    line = drive.run_one("P", "T1", 3, 1, pilot["out"], stub=True)
    check_line(line)
    assert line["ended"] == "end-question" and line["turns"] == 1 and line["cause"] == "deliverable-missing"


# --- arm B, in the runtime's own stand-in world -------------------------------------------------------------------------

def test_b_arm_document_only_with_runtime_standin(monkeypatch, tmp_path):
    import standin_tree as st
    from sources_fixture import standin_convert

    lab, ops, ops_core = st.load("lab"), st.load("ops"), st.load("ops_core")
    plan, sources, ops_flows = st.load("plan"), st.load("sources"), st.load("ops_flows")
    monkeypatch.setenv("WB_LOCAL_EVIDENCE_DIR", str(tmp_path / "evidence"))
    built = st.build(tmp_path, monkeypatch, lab)
    tree = built["tree"]
    st.skill(tree, "market-positioning", "docs/workbench/state.md", "docs/brand/positioning-<angle>.md", area="brand")
    st.skill(tree, "brand-strategy", "docs/workbench/state.md", "docs/brand/strategy.md", area="brand")
    monkeypatch.setattr(ops_core, "ROOT", str(tree))
    monkeypatch.setattr(sources, "provider_convert", lambda cfg, call=None: standin_convert)
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: sorted(p.name for p in (Path(root) / "skills").iterdir()))
    monkeypatch.setattr(ops_flows, "now", lambda: st.__dict__.get("CLOCK"))
    assert drive.lab is lab and drive.ops is ops

    task_root = tmp_path / "pilot"
    folder = tiny_task(task_root)
    expected_targets = ["new:docs/brand/positioning-<angle>.md=bakery", "new:docs/brand/positioning-<angle>.md=wholesale",
                        "doc:docs/brand/strategy.md"]
    probe = tmp_path / "probe"
    shutil.copytree(folder / "fixture", probe)
    drive.init_repo(str(probe))
    view = drive.C.view_of(str(probe))
    expected = drive.C.compile(view, str(tree), expected_targets, [], "pb-t1-0")
    assert [n["skill"] for n in expected["report"]["nodes"]].count("market-positioning") == 2
    task = json.loads((folder / "task.json").read_text(encoding="utf-8"))
    task["deliverables"] = [{"glob": "docs/brand/positioning-*.md", "min_count": 2,
                             "examples": ["docs/brand/positioning-bakery.md", "docs/brand/positioning-wholesale.md"]},
                            {"glob": "docs/brand/strategy.md", "min_count": 1, "examples": ["docs/brand/strategy.md"]}]
    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    key.update(expected_targets=expected_targets, questions=[
        {"match": "(?i)\\baudience\\b", "answer": "Neighbourhood bakeries.", "example": "Which audience should the angle favour?"}])
    for name, data in (("task", task), ("key", key), ("expected", expected)):
        (folder / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")

    monkeypatch.setattr(drive, "TASKS", str(task_root / "tasks"))
    monkeypatch.setattr(drive, "ROOT", str(tree))
    monkeypatch.setattr(drive, "MODEL", "m")
    monkeypatch.setattr(drive, "run_facts", lambda: dict(FACTS))
    monkeypatch.delenv(TOKEN, raising=False)
    stub = drive.Stub(drive.load_task("T1"))
    monkeypatch.setattr(lab, "run_skill", stub.run_skill)
    monkeypatch.setattr(arms, "pick_call", stub.pick_call)
    monkeypatch.setattr(drive, "grade_call", stub.grade_call)
    out = str(tmp_path / "out")
    line = drive.run_one("B", "T1", 1, 1, out, stub=True)
    check_line(line)
    assert (line["outcome"], line["cause"], line["ended"]) == ("completed", "ok", "end"), line
    assert line["interruptions"]["plan"] == 1 and line["interruptions"]["question"] == 1
    assert line["nodes"] == {"planned": 3, "done": 3, "failed": 0, "blocked": 0, "other": 0}
    assert line["pick"]["accurate"] is True and line["contained_runs"] == 1 + 4 and line["stub"] is True
    flows = Path(out) / "runs" / "B-T1-r1-a1" / "project" / "docs" / "workbench" / "flows" / "pb-t1-1.json"
    assert flows.is_file()
    log = subprocess.run(["git", "-C", str(flows.parents[3]), "log", "--format=%s", "--", "docs/workbench/flows/pb-t1-1.json"],
                         capture_output=True, text=True).stdout
    assert "compiled flow" in log


# --- the names the pilot reaches for ---------------------------------------------------------------------------------

def test_lab_private_names_exist():
    lab = drive.lab
    for name in ("LAB", "_lab_call", "_container", "_base_commit", "_run_tmp", "_copy_in", "RESPONSE_LIMIT", "LOCAL_MODEL_PREFIX",
                 "LabError", "LOCAL_MODEL_REFUSAL", "reference", "credential_missing", "settings_names", "image", "session",
                 "reported_usage", "platforms_cited", "run_command", "carries_settings", "run_skill"):
        assert hasattr(lab, name), name
    for name in ("run_next", "request", "route", "approve", "pending", "answer", "release", "status", "task", "accept_config"):
        assert callable(getattr(drive.ops, name)), name
    for name in ("view_of", "targets", "pick_prompt", "parse_pick", "compile", "CompileError", "PickError"):
        assert hasattr(drive.C, name), name
    for name in ("usage_of", "recompute"):
        assert callable(getattr(drive.costs, name))
    for name in ("load", "current", "apply"):
        assert callable(getattr(drive.changeset, name))
    assert callable(drive.endings.classify) and callable(drive.prices.price_of) and callable(drive.ops_core.own_key_name)
    for name in ("pick_call", "run_turn", "stage_all"):
        assert callable(getattr(arms, name))
    ev = arms._ev()
    for name in ("grading_call", "grade", "shown_in", "load_stage", "adapter_eval", "exclude_from_git", "changes", "file_index",
                 "probe_call", "account_limit", "wait_while_paused", "Slots", "new_run_root", "run_prompt", "redact_folder",
                 "return_run", "contained_env", "read_text", "load_measure", "redaction_values"):
        assert hasattr(ev, name), name


def test_the_pilot_writes_no_credential_into_its_files():
    for name in ("drive.py", "arms.py", "report.py", "decide.py"):
        text = (PILOT / name).read_text(encoding="utf-8")
        assert "os.environ.get(" not in text.replace('os.environ.get(name)', ""), name
        assert "os.environ[" not in text.replace("os.environ[name] for name", "").replace('os.environ["WB_LOCAL_EVIDENCE_DIR"]', ""), name


def test_line_form():
    existing = PILOT / "results" / "runs.jsonl"
    lines = list(WRITTEN)
    if existing.is_file():
        lines += [json.loads(x) for x in existing.read_text(encoding="utf-8").splitlines() if x.strip()]
    for line in lines:
        check_line(line)
    assert drive.LINE_KEYS == tuple(sorted(drive.LINE_KEYS, key=drive.LINE_KEYS.index)) and set(drive.LINE_KEYS) == LINE_KEYS
    assert set(drive.CAUSES) == CAUSES


# --- the report and the decision ---------------------------------------------------------------------------------------

def synthetic(arm, done, cost=0.10, skip=None):
    lines, k = [], 0
    for run in (1, 2, 3):
        for task in ("T1", "T2", "T3", "T4", "T5"):
            k += 1
            if (task, run) == skip:
                continue
            good = k <= done
            lines.append({"arm": arm, "task": task, "run": run, "attempt": 1, "counted": True,
                          "outcome": "completed" if good else "incomplete", "cause": "ok" if good else "below-threshold",
                          "cost_usd": cost, "tokens": {"input": 10, "output": 1, "cache_read": 0, "cache_write": 0,
                                                       "unknown_responses": 0}, "wall_ms": 1000, "stub": False,
                          "interruptions": {"plan": 1}, "predicted_interruptions": 3, "turns": 2 if arm == "P" else None,
                          "pick": {"ids": [], "accurate": True if arm == "B" else None}, "nodes": None,
                          "changeset_blocked": False, "release_started": False, "date": "2026-12-23", "commit": "a" * 40,
                          "model": "claude-haiku-5-5", "adapter": "claude-code", "grader": "claude-sonnet-5-5",
                          "measurement_version": 12})
    return lines


def test_report_and_decision():
    lines = synthetic("B", 10) + synthetic("P", 6)
    text = report.render(lines, [])
    assert "Decision: rule 3, answer **b-ahead**" in text and "b = 10, p = 6" in text
    assert "Provenance: not checkable" in text and text.startswith("# Path B pilot")
    short = synthetic("B", 10) + synthetic("P", 6, skip=("T3", 2))
    assert "Decision: not computed (B has 15 counted runs, P has 14; 15 each are needed)" in report.render(short, [])
    # an arm of 15 lines that are not T1..T5 x 1..3 is not enough either
    odd = synthetic("B", 10) + [dict(x, task="T9") for x in synthetic("P", 6)]
    assert "not computed" in report.render(odd, [])
    # nothing completed: the cost per correct result is infinite, and the rule still answers
    zero = report.render(synthetic("B", 0) + synthetic("P", 0), [])
    assert "rule 1" in zero and "infinity" in zero
    # infrastructure attempts are shown and never counted
    infra = dict(synthetic("B", 0)[0], counted=False, outcome="infrastructure", cause="infra-adapter")
    assert "infrastructure attempts (never counted): 1" in report.render([infra] + synthetic("B", 10) + synthetic("P", 6), [])
    stub = report.render([dict(x, stub=True) for x in lines], [])
    assert stub.startswith("# STUB: not a result")
    asked = report.render(lines, [{"arm": "P", "task": "T2", "run": 1, "attempt": 1, "asked": ["Which colour?"], "answered": False}])
    assert "Which colour?" in asked and "None." not in asked
    r_only = report.render(lines + synthetic("R", 5), [])
    assert "Outside the rule" in r_only and "Decision: rule 3" in r_only
    assert math.isinf(report.arm_summary(synthetic("B", 0))["cost_per_correct"])


def test_report_command(tmp_path, capsys):
    results = tmp_path / "runs.jsonl"
    results.write_text("".join(json.dumps(x) + "\n" for x in synthetic("B", 10) + synthetic("P", 6)), encoding="utf-8")
    assert report.main(["--results", str(results), "--stub"]) == 0
    assert capsys.readouterr().out.startswith("# STUB: not a result")
    target = tmp_path / "report.md"
    assert report.main(["--results", str(results), "--write", str(target)]) == 0
    assert "rule 3" in target.read_text(encoding="utf-8") and capsys.readouterr().out == ""
    assert report.main(["--results", str(tmp_path / "missing.jsonl")]) == 2
