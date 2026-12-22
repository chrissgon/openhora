"""The driver of the path B pilot (evals/pilots/path-b/drive.py, arms.py, report.py): offline, with no container, no model and
no token. The arms run with the stand-ins of the stub mode, and the runtime's own stand-in tree for arm B.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_pilot_b_drive.py
"""
from __future__ import annotations

import argparse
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
             "predicted_interruptions", "nodes", "pick", "turns", "skills_loaded", "changeset_blocked", "release_started", "stub",
             "commit", "model", "adapter", "grader", "measurement_version", "date"}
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
    # only the text before the first "?" is matched: the "Recommended: ..." tail never takes part (ruling after REVIEW-GB1)
    answer, record = drive.answer_for(KEY, ["Which font should stay? Recommended: keep the serif, with the shade #2F5D3A as is."])
    assert answer == "Keep the serif." and record["matched"] == [1]
    assert drive.answer_for(KEY, ["Anything else? Recommended: use the shade, because the hex is set."])[0] is None
    assert drive.answer_for(KEY, ["Which shade? Recommended: x. Which font? Recommended: y"])[1]["matched"] == [0]
    # entries are tried in key order, the first that fits decides
    ordered = {"questions": [{"match": "(?i)variant", "answer": "Light."}, {"match": "(?i)keep", "answer": "Keep."}]}
    assert drive.answer_for(ordered, ["Which variant do you keep?"])[0] == "Light."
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
    again = go(both, hidden(True), graded(4, refused=1))          # one driver-level retry at most, on top of the grader's own
    assert again["outcome"] == "completed" and calls.count("grade") == 2
    refused = go(both, hidden(True), graded(4, refused=5))
    assert (refused["outcome"], refused["cause"]) == ("infrastructure", "infra-grade-refused") and calls.count("grade") == 2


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
    (tmp_path / "RULE.md").write_text("the rule\n", encoding="utf-8")
    monkeypatch.setattr(drive, "RULE_PATH", str(tmp_path / "RULE.md"))          # round 2: a real run needs the committed rule first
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


def test_out_rules(monkeypatch, tmp_path, capsys):
    assert drive.main(["--out", "relative", "--stub"]) == 2
    assert drive.main(["--out", str(REPO / "somewhere"), "--stub"]) == 2          # inside the checkout
    full = tmp_path / "full"
    full.mkdir()
    (full / "x").write_text("x", encoding="utf-8")
    assert drive.main(["--out", str(full), "--stub"]) == 2
    err = capsys.readouterr().err
    assert "absolute" in err and "outside the checkout" in err and "empty or absent" in err
    assert drive.main(["--stub", "--out", str(tmp_path / "o"), "--arms", "R"]) == 2
    # ruling 3: R is refused on a real run too, before any preflight
    monkeypatch.setattr(drive, "preflight", lambda *a, **k: pytest.fail("the preflight ran for arm R"))
    assert drive.main(["--out", str(tmp_path / "o2"), "--arms", "B,R"]) == 2
    err = capsys.readouterr().err
    assert "arm R" in err and "per-node spend cap" in err and "question" in err and not (tmp_path / "o2").exists()
    assert drive.main(["--one", "R:T1:1:1", "--out", str(tmp_path / "o3")]) == 2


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

    # the confirmation gate of the pull request: end_question is read only when no key entry answers the line
    tiny_task(tmp_path, key_match="(?i)nothing that fits", end_question="(?i)exact shade")
    pilot["stubs"](drive.Stub(drive.load_task("T1")))
    line = drive.run_one("P", "T1", 3, 1, pilot["out"], stub=True)
    check_line(line)
    assert line["ended"] == "end-question" and line["turns"] == 1 and line["cause"] == "deliverable-missing"
    assert line["interruptions"]["question"] == 0
    tiny_task(tmp_path, end_question="(?i)exact shade")             # the key answers this line: it is a question, not the gate
    pilot["stubs"](drive.Stub(drive.load_task("T1")))
    line = drive.run_one("P", "T1", 4, 1, pilot["out"], stub=True)
    check_line(line)
    assert (line["ended"], line["turns"], line["interruptions"]["question"], line["outcome"]) == ("end", 2, 1, "completed")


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


def test_report_and_decision(monkeypatch):
    monkeypatch.setattr(report, "TASKS", ("T1", "T2", "T3", "T4", "T5"))        # round 1's shape: N = 15 gives round 1's rule exactly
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
    shown = report.render([dict(infra, cost_usd=1.2345)] + synthetic("B", 10) + synthetic("P", 6), [])
    assert "infrastructure attempts (never counted): 1" in shown
    # ruling 5: the cost of the infrastructure attempts has a column of its own, per arm, and is never summed into the rule
    assert "| B | 1 | 1.2345 |" in shown and "| P | 0 | 0.0000 |" in shown and "| R | 0 | 0.0000 |" in shown
    assert "b = 10, p = 6, cb = 0.1500" in shown
    stub = report.render([dict(x, stub=True) for x in lines], [])
    assert stub.startswith("# STUB: not a result")
    asked = report.render(lines, [{"arm": "P", "task": "T2", "run": 1, "attempt": 1, "asked": ["Which colour?"], "answered": False}])
    assert "Which colour?" in asked and "None." not in asked
    r_only = report.render(lines + synthetic("R", 5), [])
    assert "Outside the rule" in r_only and "Decision: rule 3" in r_only
    assert math.isinf(report.arm_summary(synthetic("B", 0))["cost_per_correct"])


def test_report_command(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(report, "TASKS", ("T1", "T2", "T3", "T4", "T5"))
    results = tmp_path / "runs.jsonl"
    results.write_text("".join(json.dumps(x) + "\n" for x in synthetic("B", 10) + synthetic("P", 6)), encoding="utf-8")
    assert report.main(["--results", str(results), "--stub"]) == 0
    assert capsys.readouterr().out.startswith("# STUB: not a result")
    target = tmp_path / "report.md"
    assert report.main(["--results", str(results), "--write", str(target)]) == 0
    assert "rule 3" in target.read_text(encoding="utf-8") and capsys.readouterr().out == ""
    assert report.main(["--results", str(tmp_path / "missing.jsonl")]) == 2


# --- the rulings after the review (REVIEW-GB3.md) -------------------------------------------------------------------------

BUDGET = "the task's cost limit was reached: max_cost_usd 1.0"


def test_budget_stop_and_lab_errors_by_kind_and_reason():
    # ruling 1: a budget stop is capped whatever the kind says; ruling 2: a LabError that came back as "internal" is infrastructure
    for kind in ("adapter", "early_end", "refused", "timeout", None):
        assert drive.failure_outcome(kind, BUDGET) == ("incomplete", "capped")
    for reason in ("config: no image", "container: the daemon is down", "copy: disk full"):
        assert drive.failure_outcome("internal", reason) == ("infrastructure", "infra-lab-error")
    for reason in (None, "", "KeyError: 'x'", "the container: is not a prefix"):
        with pytest.raises(ValueError):
            drive.failure_outcome("internal", reason)
    assert drive.failure_outcome("adapter", "some other reason") == ("infrastructure", "infra-adapter")


def test_budget_stopped_reads_the_reported_cost_and_the_cli_subtype(tmp_path):
    dest = tmp_path / "turn"
    (dest / "outputs").mkdir(parents=True)
    assert drive.budget_stopped(str(dest), 2.0) is False
    (dest / "outputs" / "timing.json").write_text(json.dumps({"cost_usd": 1.99}), encoding="utf-8")
    assert drive.budget_stopped(str(dest), 2.0) is False
    (dest / "outputs" / "timing.json").write_text(json.dumps({"cost_usd": 2.0}), encoding="utf-8")
    assert drive.budget_stopped(str(dest), 2.0) is True
    other = tmp_path / "other"
    (other / "failed-1" / "outputs").mkdir(parents=True)       # an attempt the lab set aside
    (other / "failed-1" / "outputs" / "raw.json").write_text(json.dumps({"type": "result", "subtype": "error_max_budget_usd"}),
                                                              encoding="utf-8")
    assert drive.budget_stopped(str(other), 2.0) is True
    fine = tmp_path / "fine"
    (fine / "outputs").mkdir(parents=True)
    (fine / "outputs" / "raw.json").write_text(json.dumps({"type": "result", "subtype": "success"}), encoding="utf-8")
    assert drive.budget_stopped(str(fine), 2.0) is False


def failing_turn(kind, reason=None, cost=None, subtype=None):
    def run_turn(skills, prompt, files, dest, *, model=None, max_cost, timeout, retries=None):
        assert retries == 0              # ruling 1: a budget stop is never retried by the lab
        out = os.path.join(dest, "outputs")
        os.makedirs(out)
        if cost is not None:
            with open(os.path.join(out, "timing.json"), "w", encoding="utf-8") as f:
                json.dump({"cost_usd": cost}, f)
        if subtype is not None:
            with open(os.path.join(out, "raw.json"), "w", encoding="utf-8") as f:
                json.dump({"type": "result", "subtype": subtype}, f)
        return {"status": "failed", "failure": {"kind": kind, "reason": reason, "detail": None}, "response": "", "changes": None,
                "staged": [], "run_dir": dest, "cwd": os.path.join(dest, "cwd"), "outputs": out}
    return run_turn


def test_budget_stop_is_capped_in_both_arms(pilot, monkeypatch, tmp_path):
    # P: the turn's budget is 2.00 (two nodes). A stop at it, seen in the reported cost or in the CLI's subtype, is a counted failure
    pilot["stubs"](drive.Stub(drive.load_task("T1")))
    for number, turn in enumerate((failing_turn("adapter", cost=2.0), failing_turn("adapter", subtype="error_max_budget_usd")), 1):
        monkeypatch.setattr(arms, "run_turn", turn)
        line = drive.run_one("P", "T1", number, 1, pilot["out"], stub=True)
        check_line(line)
        assert (line["outcome"], line["cause"], line["counted"]) == ("incomplete", "capped", True), line
    # the control: the same adapter failure with no sign of a budget stop is infrastructure
    monkeypatch.setattr(arms, "run_turn", failing_turn("adapter", cost=0.3))
    line = drive.run_one("P", "T1", 3, 1, pilot["out"], stub=True)
    check_line(line)
    assert (line["outcome"], line["cause"], line["counted"]) == ("infrastructure", "infra-adapter", False)

    # B: the runtime names the limit in the failure's reason
    arm = drive.ArmRun("B", "T1", 1, 1, pilot["out"])
    arm.project, arm.plan_keys = str(tmp_path / "project"), {}
    run_dir = tmp_path / "node"
    run_dir.mkdir()

    def next_with(kind, reason):
        return lambda project, model=None: {"ran": 1, "run_dir": str(run_dir), "status": "failed",
                                            "failure": {"kind": kind, "reason": reason}}

    monkeypatch.setattr(drive.ops, "run_next", next_with("adapter", BUDGET))
    with pytest.raises(drive.Done) as stopped:
        arm.tally = drive.Tally()
        arm.loop()
    assert (stopped.value.outcome, stopped.value.cause) == ("incomplete", "capped")
    # R2-1: with no reported cost (the subscription), the CLI's own subtype alone is a budget stop in B too
    (run_dir / "outputs").mkdir()
    (run_dir / "outputs" / "raw.json").write_text(json.dumps({"type": "result", "subtype": "error_max_budget_usd"}), encoding="utf-8")
    monkeypatch.setattr(drive.ops, "run_next", next_with("adapter", "the adapter failed"))
    with pytest.raises(drive.Done) as stopped:
        arm.tally = drive.Tally()
        arm.loop()
    assert (stopped.value.outcome, stopped.value.cause) == ("incomplete", "capped")
    (run_dir / "outputs" / "raw.json").unlink()
    with pytest.raises(drive.Done) as stopped:                # the control: the same failure with no sign of a budget stop
        arm.tally = drive.Tally()
        arm.loop()
    assert (stopped.value.outcome, stopped.value.cause) == ("infrastructure", "infra-adapter")
    # ruling 2: a LabError of the node's run comes back as "internal"
    monkeypatch.setattr(drive.ops, "run_next", next_with("internal", "container: the daemon is down"))
    with pytest.raises(drive.Done) as stopped:
        arm.tally = drive.Tally()
        arm.loop()
    assert (stopped.value.outcome, stopped.value.cause) == ("infrastructure", "infra-lab-error")
    monkeypatch.setattr(drive.ops, "run_next", next_with("internal", "KeyError: 'x'"))
    with pytest.raises(ValueError):
        arm.tally = drive.Tally()
        arm.loop()


def test_tally_counts_what_the_attempts_reported(tmp_path):
    def run(name, usage=None, reported=None):
        folder = tmp_path / name
        (folder / "outputs").mkdir(parents=True)
        if usage:
            (folder / "outputs" / "raw.json").write_text(json.dumps({"type": "result", "usage": usage}), encoding="utf-8")
        if reported is not None:
            (folder / "outputs" / "timing.json").write_text(json.dumps({"cost_usd": reported}), encoding="utf-8")
        return str(folder)

    tally = drive.Tally()
    tally.add(run("metered", {"input_tokens": 1000000, "output_tokens": 0}))          # 0.10 from tokens
    assert tally.cost() == tally.guard_cost() == 0.1
    tally.add(run("more", {"input_tokens": 1000000, "output_tokens": 0}, reported=0.5))   # the attempts reported more than the last one's tokens
    assert tally.cost() == 0.2 and tally.guard_cost() == round(0.2 + 0.4, 4)
    tally.add(run("nothing"), ceiling=1.0)                  # no meter and no report: the run's cap counts
    assert tally.cost() == 0.2 and tally.guard_cost() == 1.6 and tally.tokens["unknown_responses"] == 1
    tally.add(run("nothing-either"))                         # with no ceiling, nothing is guessed
    assert tally.guard_cost() == 1.6


def test_spend_is_carried_across_infrastructure_reruns(pilot, monkeypatch, tmp_path):
    argv = drive.child(("P", "T1", 1, 2), "/o", True, 3.5)
    assert argv[argv.index("--spent-before") + 1] == "3.5"
    assert "--spent-before" not in drive.child(("P", "T1", 1, 1), "/o", False)
    calls = []

    def fake(job, out, stub, spent=0.0):
        calls.append((job, spent))
        infra = job[3] < 3
        return {"job": job, "stdout": "", "line": {"outcome": "infrastructure" if infra else "incomplete",
                                                    "cause": "infra-adapter" if infra else "capped",
                                                    "cost_usd": 3.0 if job[3] == 1 else 0.5}}

    monkeypatch.setattr(drive, "run_child", fake)
    args = argparse.Namespace(runs=1, tasks=["T1"], arms=["P"], jobs=1, max_infra=2, out=pilot["out"])
    os.makedirs(pilot["out"])
    assert drive.drive(args, True) == 0
    assert calls == [(("P", "T1", 1, 1), 0.0), (("P", "T1", 1, 2), 3.0), (("P", "T1", 1, 3), 3.5)]

    # the child that carries 4.00 or more does no work: its line is the counted failure "capped"
    pilot["stubs"](drive.Stub(drive.load_task("T1")))
    line = drive.run_one("P", "T1", 2, 1, pilot["out"], stub=True, spent_before=drive.CAP_USD)
    check_line(line)
    assert (line["outcome"], line["cause"], line["contained_runs"], line["turns"]) == ("incomplete", "capped", 0, None)
    # a little left: the turn's budget is what is left, never more than one dollar per node
    seen = []
    real = arms.run_turn

    def spy(skills, prompt, files, dest, *, model=None, max_cost, timeout, retries=None):
        seen.append(max_cost)
        return real(skills, prompt, files, dest, model=model, max_cost=max_cost, timeout=timeout)

    monkeypatch.setattr(arms, "run_turn", spy)
    drive.run_one("P", "T1", 3, 1, pilot["out"], stub=True, spent_before=drive.CAP_USD - 0.5)
    assert seen and abs(seen[0] - 0.5) < 0.01 and all(x <= 2.0 for x in seen)


def test_the_parent_times_out_a_child(monkeypatch, tmp_path):
    monkeypatch.setattr(drive, "child", lambda job, out, stub, spent=0.0: [sys.executable, "-c", "import time; time.sleep(60)"])
    monkeypatch.setattr(drive, "CHILD_TIMEOUT_S", 1)
    got = drive.run_child(("P", "T1", 1, 1), str(tmp_path), False)
    assert got["crash"] is True and "timed out" in got["stderr"]


def test_lab_runs_of_the_pilot_are_never_retried():
    seen = {}

    def run_skill(skill, prompt, files, dest, **kw):
        seen.update(kw)
        return "done"

    assert drive.no_retries(run_skill)("s", "p", [], "d", model="m", retries=2) == "done"
    assert seen == {"model": "m", "retries": 0}


def test_stub_plants_tripwires_and_never_chooses_by_order(pilot, monkeypatch):
    ev = arms._ev()
    for obj, name in ((drive.lab, "run_skill"), (drive.lab, "credential_missing"), (drive.lab.LAB, "resolve_pass_env"),
                      (arms, "pick_call"), (arms, "run_turn"), (drive, "grade_call"), (ev, "run_prompt")):
        monkeypatch.setattr(obj, name, getattr(obj, name))
    stub = drive.Stub(drive.load_task("T1"))
    stub.install()
    with pytest.raises(RuntimeError, match="a model path was reached"):
        drive.lab.LAB.resolve_pass_env(["CLAUDE_CODE_OAUTH_TOKEN"])
    with pytest.raises(RuntimeError, match="a model path was reached"):
        ev.run_prompt("runner", "prompt", "cwd", "model", "out")
    # ruling 5: with no match by the node's text, it fails loudly; it never takes the next node of the skill in line
    with pytest.raises(RuntimeError, match="no node"):
        stub.choose("brand-identity", "a prompt that holds no node's text")
    assert stub.choose("brand-identity", "before Do a. after")["key"] == "a"
    assert stub.choose("brand-identity", "again") is None and stub.choose("a-skill-with-no-node", "x") is None


def test_stub_matches_a_node_text_that_names_the_process_slug_of_the_run(pilot):
    # The expected texts carry the slug they were compiled under (pb-t1-0); the run compiles the flow as pb-t1-<run>, so the
    # prompt of its call holds the run's slug. The match is still by the node's text, with the slug read as the run's.
    path = pilot["folder"] / "expected.json"
    expected = json.loads(path.read_text(encoding="utf-8"))
    expected["flow"]["tasks"][0]["text"] = "Write the plan docs/engineering/plans/pb-t1-0.md."
    path.write_text(json.dumps(expected), encoding="utf-8")
    stub = drive.Stub(drive.load_task("T1"), run=2)
    with pytest.raises(RuntimeError, match="no node"):
        stub.choose("brand-identity", "Write the plan docs/engineering/plans/pb-t1-0.md.")
    assert stub.choose("brand-identity", "x Write the plan docs/engineering/plans/pb-t1-2.md. y")["key"] == "a"


def test_stub_gate_reply_is_a_payload_the_runtime_recovers_and_parses(pilot, tmp_path):
    import effect_pull_request
    import effects
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    drive.init_repo(str(cwd))
    drive.git(str(cwd), "checkout", "-q", "-b", "wb/request-7")
    stub = drive.Stub(drive.load_task("T1"))
    dest = tmp_path / "run"
    reply = stub.gate_reply(str(cwd), str(dest))
    assert "?" in reply.rstrip().splitlines()[-1]
    found = effects.recover_payload(reply, str(dest / "outputs" / "tmp"), lambda root, rel: True)
    assert found["recovered"] is True
    parsed = effect_pull_request.parse(found["text"])
    assert (parsed["base"], parsed["head"]) == (drive.CODE_BLOCK["base"], "wb/request-7")


def test_stub_rewrites_a_must_change_deliverable_and_checks_only_declared_inputs(pilot, monkeypatch, tmp_path):
    task = json.loads((pilot["folder"] / "task.json").read_text(encoding="utf-8"))
    task["deliverables"] = [{"glob": "docs/brand/strategy.md", "min_count": 1, "examples": ["docs/brand/strategy.md"],
                             "must_change": True}]
    (pilot["folder"] / "task.json").write_text(json.dumps(task), encoding="utf-8")
    monkeypatch.setattr(drive.C, "CODE_AREAS", ("brand",))
    stub = drive.Stub(drive.load_task("T1"))
    fixture = pilot["folder"] / "fixture"
    files = [(str(fixture / "docs" / "brand" / "strategy.md"), "docs/brand/strategy.md")]
    stub.calls = 1   # past the first call, which answers with the question
    stub.run_skill("brand-identity", "Do a.", files, str(tmp_path / "r"))
    assert "Stub content" in (tmp_path / "r" / "cwd" / "docs" / "brand" / "strategy.md").read_text(encoding="utf-8")
    # the second node's skill declares the first node's output as an input, and its copy lacks it: that one is reported (K2)
    record = json.loads((tmp_path / "r" / "stub.json").read_text(encoding="utf-8"))
    assert record["missing_required"] == []
    stub.run_skill("brand-guidelines", "Do b.", files, str(tmp_path / "r2"))
    assert json.loads((tmp_path / "r2" / "stub.json").read_text(encoding="utf-8"))["missing_required"] == ["docs/brand/identity.md"]


def test_process_files_are_never_deliverables(tmp_path):
    cwd = tmp_path / "grade" / "cwd"
    for rel in ("docs/workbench/flows/pb-t1-1.json", "docs/workbench/notes.md", "docs/out/a.md", "hidden/test_x.py", "src/app.py"):
        (cwd / rel).parent.mkdir(parents=True, exist_ok=True)
        (cwd / rel).write_text("x\n", encoding="utf-8")
    broad = [{"glob": "docs/**/*.md", "min_count": 1}]
    assert drive.deliverable_counts(broad, drive.files_of(str(cwd))) == [(broad[0], 1)]
    assert drive.wanted([{"glob": "**/*.py"}], "hidden/test_x.py") is False
    assert drive.wanted([{"glob": "docs/**/*.md"}], "docs/workbench/notes.md") is False
    assert drive.wanted([{"glob": "**/*.py"}], "src/app.py") is True
    # through assess: the grader is never shown the hidden tests or a process file
    task_dir = tmp_path / "task"
    (task_dir / "hidden").mkdir(parents=True)
    (task_dir / "hidden" / "test_y.py").write_text("", encoding="utf-8")
    task = {"deliverables": [{"glob": "**/*.py", "min_count": 1}, {"glob": "docs/**/*.md", "min_count": 2}], "grader_files": [],
            "hidden": "hidden"}
    short = drive.assess(task, "r", ["a"], str(cwd), str(tmp_path), {}, "reply", task_dir=str(task_dir),
                         hidden=lambda c: True, grade=lambda *a: pytest.fail("graded"))
    assert (short["cause"], short["deliverables_present"]) == ("deliverable-missing", False)     # one md file only, not two
    shown = {}

    def grade(grade_dir, case, response, delta, inputs):
        shown.update(delta=delta, inputs=inputs)
        return {"assertion_results": [{"passed": True}]}

    (cwd / "docs" / "out" / "b.md").write_text("x\n", encoding="utf-8")
    shutil.rmtree(cwd / "hidden")           # a real graded folder holds no hidden checks until assess copies them in
    done = drive.assess(task, "r", ["a"], str(cwd), str(tmp_path), {}, "reply", task_dir=str(task_dir),
                        hidden=lambda c: True, grade=grade)
    assert done["outcome"] == "completed"
    assert sorted(shown["delta"]["created"]) == ["docs/out/a.md", "docs/out/b.md", "src/app.py"]
    assert not any("workbench" in p or p.startswith("hidden/") for p in list(shown["delta"]["created"]) + list(shown["inputs"]))


def test_git_is_isolated_from_the_persons_configuration(monkeypatch, tmp_path):
    marker = tmp_path / "hook-ran"
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    (hooks / "pre-commit").write_text(f"#!/bin/sh\ntouch {marker}\n", encoding="utf-8")
    os.chmod(hooks / "pre-commit", 0o755)
    home = tmp_path / "home"
    home.mkdir()
    (home / ".gitconfig").write_text(f"[core]\n\thooksPath = {hooks}\n", encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    control = tmp_path / "control"
    control.mkdir()
    (control / "f").write_text("x", encoding="utf-8")
    plain = {"HOME": str(home), "PATH": os.environ["PATH"]}
    for args in (["init", "-q"], ["add", "-A"], ["-c", "user.name=a", "-c", "user.email=a@b.example", "commit", "-q", "-m", "x"]):
        subprocess.run(["git", *args], cwd=control, env=plain, capture_output=True)
    assert marker.exists(), "the control: a plain git commit runs the hook of the person's configuration"
    marker.unlink()
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "f").write_text("x", encoding="utf-8")
    drive.init_repo(str(repo))
    assert not marker.exists()
    env = drive.safe_env()
    assert env["GIT_CONFIG_GLOBAL"] == os.devnull and env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert any(a.startswith("core.hooksPath=") for a in drive.GIT_IDENTITY) or any(
        a.startswith("core.hooksPath=") for a in drive.git_options())


def test_the_pick_has_a_dollar_cap_and_pauses_on_the_account_limit(monkeypatch, tmp_path):
    import contextlib
    import types

    calls = {}
    root = tmp_path / "root"
    root.mkdir()

    class Measure:
        def redaction_values(self, names):
            return []

        def replace_values(self, text, values):
            return text, 0

    def run_prompt(*a, **k):
        calls["run_prompt"] = k
        return False

    fake = types.SimpleNamespace(
        probe_call=lambda *a, **k: True, adapter_eval=lambda adapter: {"account_limit": ["limit"]}, load_measure=Measure,
        wait_while_paused=lambda *a: None, Slots=lambda *a, **k: contextlib.nullcontext(), new_run_root=lambda dest, out_name: str(root),
        contained_env=lambda r, names: {}, run_prompt=run_prompt, redact_folder=lambda *a: None, return_run=lambda r: None,
        account_limit=lambda out, markers: True, read_text=lambda path, limit: "",
        start_pause=lambda key, what: calls.setdefault("pause", (key, what)))
    monkeypatch.setattr(arms, "EV", fake)
    monkeypatch.setattr(arms.lab, "_lab_call", lambda f, *a: None)
    monkeypatch.setattr(arms.lab, "reference", lambda model: {"adapter": "claude-code", "pass_env": ["CLAUDE_CODE_OAUTH_TOKEN"],
                                                              "control": {}, "model": model})
    got = arms.pick_call("pick one", str(tmp_path / "dest"))
    assert calls["run_prompt"]["max_cost"] == "1.00" and calls["run_prompt"]["no_tools"] is True
    assert calls["pause"][0] == "claude-code" and got["failure_kind"] == "paused"


def test_recompile_problems_and_the_preflight_that_reads_them(monkeypatch, tmp_path, capsys):
    import standin_tree as st

    lab, ops, ops_core = st.load("lab"), st.load("ops"), st.load("ops_core")
    built = st.build(tmp_path, monkeypatch, lab)
    tree = built["tree"]
    st.skill(tree, "market-positioning", "docs/workbench/state.md", "docs/brand/positioning-<angle>.md", area="brand")
    st.skill(tree, "brand-strategy", "docs/workbench/state.md", "docs/brand/strategy.md", area="brand")
    monkeypatch.setattr(ops_core, "ROOT", str(tree))
    assert drive.lab is lab
    folder = tiny_task(tmp_path / "pilot")
    targets = ["new:docs/brand/positioning-<angle>.md=bakery", "doc:docs/brand/strategy.md"]
    probe = tmp_path / "probe"
    shutil.copytree(folder / "fixture", probe)
    drive.init_repo(str(probe))
    expected = drive.C.compile(drive.C.view_of(str(probe)), str(tree), targets, [], "pb-t1-0")
    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    key["expected_targets"] = targets
    (folder / "key.json").write_text(json.dumps(key), encoding="utf-8")

    def write_expected(data):
        (folder / "expected.json").write_text(json.dumps(data), encoding="utf-8")

    monkeypatch.setattr(drive, "TASKS", str(tmp_path / "pilot" / "tasks"))
    monkeypatch.setattr(drive, "ROOT", str(tree))
    write_expected(expected)
    assert drive.recompile_problems(["T1"]) == []

    def changed(edit):
        data = json.loads(json.dumps(expected))
        edit(data)
        write_expected(data)
        return drive.recompile_problems(["T1"])

    hashed = changed(lambda d: d["report"].__setitem__("closure_sha256", "0" * 64))
    assert len(hashed) == 1 and hashed[0].startswith("T1: ") and "differs" in hashed[0]
    listed = changed(lambda d: d["report"]["nodes"].pop())
    assert len(listed) == 1 and listed[0].startswith("T1: ")
    write_expected(expected)
    assert drive.recompile_problems(["T1"]) == []

    # the preflight, with its other checks passing, refuses on a stale expected.json and passes on a fresh one
    class Keys:
        def __getitem__(self, model):
            return {"value": None, "source": "lab", "reason": None}

    real_git = drive.git
    monkeypatch.setattr(drive, "git", lambda cwd, *a, **k: subprocess.CompletedProcess([], 0, "", "") if a[0] == "status"
                        else real_git(cwd, *a, **k))
    monkeypatch.setattr(drive.lab, "credential_missing", lambda model=None: [])
    monkeypatch.setattr(drive.ops_core, "Keys", Keys)
    monkeypatch.setattr(drive.lab, "image", lambda: {"digest": "sha256:" + "1" * 64})
    monkeypatch.setattr(drive, "MODEL", "m")
    monkeypatch.setattr(drive, "grader_of_gate", lambda: ("claude-sonnet-5-5", 12))
    monkeypatch.setattr(drive, "ALL_TASKS", ("T1",))
    (tmp_path / "RULE.md").write_text("the rule\n", encoding="utf-8")
    monkeypatch.setattr(drive, "RULE_PATH", str(tmp_path / "RULE.md"))
    monkeypatch.setattr(drive, "head_commit", lambda: "c" * 40)
    changed(lambda d: d["report"].__setitem__("closure_sha256", "0" * 64))
    assert drive.main(["--preflight"]) == 2
    assert "out of date against this checkout" in capsys.readouterr().err
    write_expected(expected)
    assert drive.main(["--preflight"]) == 0


def test_the_readme_and_the_report_command():
    text = (PILOT / "README.md").read_text(encoding="utf-8")
    command = [x for x in text.splitlines() if x.startswith("python3 evals/pilots/path-b/report.py --results evals/pilots")]
    assert command and "--questions evals/pilots/path-b/results/questions.jsonl" in command[0]
    assert "Arm R" in text and "refused on a real run" in text


def test_a_deliverable_that_must_change_and_did_not(tmp_path):
    fixture = tmp_path / "fixture"
    (fixture / "docs").mkdir(parents=True)
    (fixture / "docs" / "identity.md").write_text("same\n", encoding="utf-8")
    cwd = tmp_path / "grade" / "cwd"
    (cwd / "docs").mkdir(parents=True)
    (cwd / "docs" / "identity.md").write_text("same\n", encoding="utf-8")
    (cwd / "docs" / "new.md").write_text("fresh\n", encoding="utf-8")
    plain = [{"glob": "docs/identity.md", "min_count": 1}]
    must = [{"glob": "docs/identity.md", "min_count": 1, "must_change": True}]
    files = drive.files_of(str(cwd))
    assert drive.deliverable_counts(plain, files, str(cwd), str(fixture))[0][1] == 1
    assert drive.deliverable_counts(must, files, str(cwd), str(fixture))[0][1] == 0       # the hash equals the fixture's
    assert drive.deliverable_counts(must, files)[0][1] == 1                                # no fixture given: nothing to compare
    # a file that is not in the fixture, or differs from it, counts
    both = [{"glob": "docs/*.md", "min_count": 2, "must_change": True}]
    assert drive.deliverable_counts(both, files, str(cwd), str(fixture))[0][1] == 1
    (cwd / "docs" / "identity.md").write_text("edited\n", encoding="utf-8")
    assert drive.deliverable_counts(both, files, str(cwd), str(fixture))[0][1] == 2
    # through assess: unchanged is deliverable-missing, and the grader is not called
    (cwd / "docs" / "identity.md").write_text("same\n", encoding="utf-8")
    task = {"deliverables": must, "grader_files": [], "hidden": None}
    out = drive.assess(task, "r", ["a"], str(cwd), str(fixture), {}, "reply", grade=lambda *a: pytest.fail("graded"))
    assert (out["outcome"], out["cause"], out["deliverables_present"]) == ("incomplete", "deliverable-missing", False)


@pytest.mark.parametrize("sig", ["SIGINT", "SIGTERM", "SIGHUP"])
def test_the_parent_ends_its_children_on_a_signal(monkeypatch, tmp_path, sig):
    import signal
    import threading
    import time

    pids = [tmp_path / "pid-1", tmp_path / "pid-2"]

    def child(job, out, stub, spent=0.0):
        mark = pids[job[2] - 1]
        return [sys.executable, "-c", f"import os, time; open({str(mark)!r}, 'w').write(str(os.getpid())); time.sleep(120)"]

    monkeypatch.setattr(drive, "child", child)
    monkeypatch.setattr(drive, "KILL_GRACE_S", 5)
    out = tmp_path / "out"
    out.mkdir()
    args = argparse.Namespace(runs=2, tasks=["T1"], arms=["P"], jobs=2, max_infra=2, out=str(out))
    before = signal.getsignal(getattr(signal, "SIGTERM"))

    def fire():
        deadline = time.time() + 20
        while time.time() < deadline and not all(p.exists() and p.read_text() for p in pids):
            time.sleep(0.1)
        os.kill(os.getpid(), getattr(signal, sig))

    threading.Thread(target=fire, daemon=True).start()
    started = time.time()
    assert drive.drive(args, True) == 130
    assert time.time() - started < 30
    for mark in pids:
        with pytest.raises(ProcessLookupError):
            os.kill(int(mark.read_text()), 0)
    assert not drive.CHILDREN and signal.getsignal(signal.SIGTERM) == before       # the handlers are put back


def test_the_spend_a_child_carries_is_its_guard_cost(pilot, monkeypatch, tmp_path):
    """R2-4: the figure the next attempt starts from is guard_cost() (the child's spent.json), never only the token cost."""
    pilot["stubs"](drive.Stub(drive.load_task("T1")))
    real = arms.run_turn

    def reporting(skills, prompt, files, dest, *, model=None, max_cost, timeout, retries=None):
        made = real(skills, prompt, files, dest, model=model, max_cost=max_cost, timeout=timeout)
        with open(os.path.join(dest, "outputs", "timing.json"), "w", encoding="utf-8") as f:
            json.dump({"cost_usd": 0.7}, f)         # the attempts reported more than the tokens say
        return made

    monkeypatch.setattr(arms, "run_turn", reporting)
    line = drive.run_one("P", "T1", 1, 1, pilot["out"], stub=True)
    saved = json.loads((Path(pilot["out"]) / "runs" / "P-T1-r1-a1" / "spent.json").read_text(encoding="utf-8"))
    assert saved["guard_usd"] >= 1.4 > line["cost_usd"]                    # two turns of 0.7
    assert drive.spent_of(pilot["out"], ("P", "T1", 1, 1), line) == saved["guard_usd"]
    # without the file (a crash), the line's own cost is what is carried
    assert drive.spent_of(pilot["out"], ("P", "T9", 1, 1), {"cost_usd": 0.25}) == 0.25
    # a child that stopped before its setup still leaves the file
    capped = drive.run_one("P", "T1", 2, 1, pilot["out"], stub=True, spent_before=drive.CAP_USD)
    assert drive.spent_of(pilot["out"], ("P", "T1", 2, 1), capped) == drive.CAP_USD


def test_a_spent_before_that_is_not_finite_and_a_must_change_in_a_key_are_refused(pilot, capsys):
    for bad in ("nan", "inf", "-inf"):
        assert drive.main(["--one", "P:T1:1:1", "--out", pilot["out"], "--stub", f"--spent-before={bad}"]) == 2
        assert "--spent-before" in capsys.readouterr().err
    key_path = pilot["folder"] / "key.json"
    key = json.loads(key_path.read_text(encoding="utf-8"))
    key["must_change"] = ["docs/brand/identity.md"]
    key_path.write_text(json.dumps(key), encoding="utf-8")
    assert drive.main(["--one", "P:T1:1:1", "--out", pilot["out"], "--stub"]) == 2
    err = capsys.readouterr().err
    assert "T1" in err and "must_change" in err and "task.json" in err
    with pytest.raises(drive.Refusal):
        drive.recompile_problems(["T1"])


# --- GB3c: a node that cannot start, and --resume ---------------------------------------------------------------------------

def could_not_start(*a, **k):
    raise drive.ops_core.OpsError("task 2 (brand-profile) could not start: brand-profile has no runtime manifest", 1)


def runtime_arm(monkeypatch, pilot, run_next):
    arm_run = drive.ArmRun("B", "T1", 1, 1, pilot["out"], stub=True)
    arm_run.project = os.path.join(arm_run.base, "project")
    arm_run.plan_keys = {}
    monkeypatch.setattr(arm_run, "setup", lambda: None)
    monkeypatch.setattr(arm_run, "play_runtime", arm_run.loop)
    monkeypatch.setattr(drive.ops, "run_next", run_next)
    return arm_run


def test_a_node_that_cannot_start_is_a_counted_failure_of_b(pilot, monkeypatch):
    line = runtime_arm(monkeypatch, pilot, could_not_start).execute(dict(FACTS))
    check_line(line)
    assert (line["arm"], line["outcome"], line["cause"], line["counted"]) == ("B", "incomplete", "node-failed", True)


def test_any_other_ops_error_still_crashes(pilot, monkeypatch):
    def other(*a, **k):
        raise drive.ops_core.OpsError("the project is busy", 1)

    arm_run = runtime_arm(monkeypatch, pilot, other)
    with pytest.raises(drive.ops_core.OpsError):
        arm_run.execute(dict(FACTS))
    # through run_one: the crash leaves error.txt and no line
    monkeypatch.setattr(drive.ArmRun, "setup", lambda self: None)
    monkeypatch.setattr(drive.ArmRun, "play_runtime", lambda self: setattr(self, "plan_keys", {}) or drive.ArmRun.loop(self))
    with pytest.raises(drive.ops_core.OpsError):
        drive.run_one("B", "T1", 2, 1, pilot["out"], stub=True)
    assert (Path(pilot["out"]) / "runs" / "B-T1-r2-a1" / "error.txt").is_file()
    assert not (Path(pilot["out"]) / "lines" / "B-T1-r2-a1.json").exists()


def make_attempt(out, job, line=None, spent=None, folder=True):
    name = "%s-%s-r%d-a%d" % job
    if folder:
        os.makedirs(os.path.join(out, "runs", name), exist_ok=True)
    if spent is not None:
        with open(os.path.join(out, "runs", name, "spent.json"), "w", encoding="utf-8") as f:
            json.dump({"guard_usd": spent}, f)
    if line is not None:
        os.makedirs(os.path.join(out, "lines"), exist_ok=True)
        with open(os.path.join(out, "lines", name + ".json"), "w", encoding="utf-8") as f:
            json.dump(line, f)


def small(outcome, cause="ok", cost=0.0):
    return {"outcome": outcome, "cause": cause, "counted": outcome != "infrastructure", "cost_usd": cost}


def test_resume_plan_skips_counted_runs_and_continues_the_others(tmp_path):
    out = str(tmp_path)
    make_attempt(out, ("B", "T1", 1, 1), small("completed"), 1.0)
    make_attempt(out, ("B", "T2", 1, 1), small("incomplete", "node-failed"), 0.5)
    make_attempt(out, ("B", "T3", 1, 1), small("unanswered", "unanswered-question"))
    make_attempt(out, ("B", "T4", 1, 1), small("infrastructure", "infra-adapter", 0.2), 2.5)           # infra: the file wins
    make_attempt(out, ("B", "T5", 1, 1), small("infrastructure", "infra-adapter", 0.3), folder=False)  # infra, no spent.json: the line
    make_attempt(out, ("P", "T1", 1, 1), None, 1.25)                                                     # a crash that left a spent.json
    make_attempt(out, ("P", "T2", 1, 1), None)                                                           # a crash that left none: the cap
    make_attempt(out, ("P", "T3", 1, 1), small("infrastructure", "infra-adapter"), 1.0)
    make_attempt(out, ("P", "T3", 1, 2), None)                                                           # then a crash: a3, the cap
    jobs, spent, exhausted = drive.resume_plan(out, ["B", "P"], ["T1", "T2", "T3", "T4", "T5"], 1, 2)
    assert exhausted == []
    assert sorted(jobs) == [("B", "T4", 1, 2), ("B", "T5", 1, 2), ("P", "T1", 1, 2), ("P", "T2", 1, 2), ("P", "T3", 1, 3),
                            ("P", "T4", 1, 1), ("P", "T5", 1, 1)]
    assert spent[("B", "T4", 1)] == 2.5 and spent[("B", "T5", 1)] == 0.3
    assert spent[("P", "T1", 1)] == 1.25 and spent[("P", "T2", 1)] == drive.CAP_USD and spent[("P", "T3", 1)] == drive.CAP_USD
    assert ("P", "T4", 1) not in spent                        # never run: starts at attempt 1 with nothing spent


def test_resume_plan_obeys_max_infra(tmp_path):
    out = str(tmp_path)
    for a in (1, 2, 3):
        make_attempt(out, ("B", "T1", 1, a), small("infrastructure", "infra-adapter"), float(a))
    assert drive.resume_plan(out, ["B"], ["T1"], 1, 2) == ([], {("B", "T1", 1): 3.0}, [("B", "T1", 1, 3)])
    jobs, spent, exhausted = drive.resume_plan(out, ["B"], ["T1"], 1, 3)
    assert jobs == [("B", "T1", 1, 4)] and exhausted == [] and spent[("B", "T1", 1)] == 3.0


def args_for(out, arms=("B", "P"), **kw):
    return argparse.Namespace(runs=1, tasks=["T1"], arms=list(arms), jobs=1, max_infra=2, out=str(out), resume=True, **kw)


def test_resume_refuses_a_folder_of_another_commit_model_arms_or_stub(pilot, monkeypatch, tmp_path):
    out = tmp_path / "made"
    out.mkdir()
    drive.write_meta(str(out), args_for(out), True)
    drive.resume_check(str(out), args_for(out), True)                               # the same: fine
    other = {**FACTS, "commit": "b" * 40}
    monkeypatch.setattr(drive, "run_facts", lambda: dict(other))
    with pytest.raises(drive.Refusal, match="commit"):             # a commit this clone does not hold
        drive.resume_check(str(out), args_for(out), True)
    monkeypatch.setattr(drive, "run_facts", lambda: dict(FACTS))
    with pytest.raises(drive.Refusal, match="arms"):
        drive.resume_check(str(out), args_for(out, arms=("B",)), True)
    with pytest.raises(drive.Refusal, match="stub"):
        drive.resume_check(str(out), args_for(out), False)
    monkeypatch.setattr(drive, "MODEL", "another-model")
    with pytest.raises(drive.Refusal, match="model"):
        drive.resume_check(str(out), args_for(out), True)


def test_resume_reads_a_folder_with_no_drive_json_from_its_lines(pilot, monkeypatch, tmp_path):
    out = tmp_path / "old"
    out.mkdir()
    with pytest.raises(drive.Refusal, match="nothing says"):
        drive.resume_check(str(out), args_for(out), True)
    line = {**small("completed"), "arm": "B", "commit": FACTS["commit"], "model": drive.MODEL, "stub": True}
    make_attempt(str(out), ("B", "T1", 1, 1), line)
    drive.resume_check(str(out), args_for(out), True)                               # arms of the lines are inside the asked ones
    with pytest.raises(drive.Refusal, match="arms"):
        drive.resume_check(str(out), args_for(out, arms=("P",)), True)
    make_attempt(str(out), ("B", "T2", 1, 1), {**line, "commit": "c" * 40})
    with pytest.raises(drive.Refusal, match="commit"):
        drive.resume_check(str(out), args_for(out), True)


def test_resume_through_main_redoes_only_the_missing_run(pilot, monkeypatch, tmp_path, capsys):
    calls = []

    def fake(job, out, stub, spent=0.0):
        calls.append((job, spent))
        line = {**small("completed", cost=0.1), "arm": job[0], "task": job[1], "run": job[2], "attempt": job[3],
                "commit": FACTS["commit"], "model": drive.MODEL, "stub": True}
        make_attempt(out, job, line, 0.1)
        return {"job": job, "stdout": "", "line": line}

    monkeypatch.setattr(drive, "run_child", fake)
    monkeypatch.setattr(drive.report, "render", lambda lines, questions, stub=False: "")
    out = str(tmp_path / "resumable")
    argv = ["--stub", "--arms", "B,P", "--tasks", "T1", "--runs", "2", "--jobs", "1", "--out", out]
    assert drive.main(argv) == 0 and len(calls) == 4
    assert json.loads((Path(out) / "drive.json").read_text(encoding="utf-8")) == {
        "commit": FACTS["commit"], "model": drive.MODEL, "arms": ["B", "P"], "stub": True}
    assert drive.main(argv) == 2 and "empty or absent" in capsys.readouterr().err          # a fresh run still needs a new folder
    os.remove(Path(out) / "lines" / "P-T1-r2-a1.json")
    calls.clear()
    assert drive.main(argv + ["--resume"]) == 0
    assert calls == [(("P", "T1", 2, 2), 0.1)]                                                # one run, at its next attempt, with its spend
    assert len((Path(out) / "runs.jsonl").read_text(encoding="utf-8").splitlines()) == 4
    calls.clear()
    assert drive.main(argv + ["--resume"]) == 0 and calls == []                               # everything counted: nothing is redone
    assert drive.main(["--stub", "--resume", "--one", "B:T1:1:1", "--out", out]) == 2
    assert drive.main(argv[:-1] + [str(tmp_path / "absent"), "--resume"]) == 2


def frozen_repo(monkeypatch, tmp_path):
    """A small checkout of its own, with the frozen files and a task, at one commit; the driver is pointed at it."""
    repo = tmp_path / "checkout"
    here = repo / "evals" / "pilots" / "path-b"
    round_ = here / "round-2"
    (round_ / "tasks" / "T1").mkdir(parents=True)
    for name in drive.FROZEN_ROUND:
        (round_ / name).write_text(name + " v1\n", encoding="utf-8")
    for name in drive.FROZEN_DRIVER:
        (here / name).write_text(name + " v1\n", encoding="utf-8")
    (round_ / "tasks" / "T1" / "task.json").write_text("{}\n", encoding="utf-8")
    drive.init_repo(str(repo))
    monkeypatch.setattr(drive, "ROOT", str(repo))
    monkeypatch.setattr(drive, "HERE", str(here))
    monkeypatch.setattr(drive, "ROUND", str(round_))
    return repo, round_, drive.git(str(repo), "rev-parse", "HEAD").stdout.strip()


def resumable(tmp_path, old_commit):
    out = tmp_path / "made"
    out.mkdir()
    line = {**small("completed"), "arm": "B", "commit": old_commit, "model": drive.MODEL, "stub": True}
    make_attempt(str(out), ("B", "T1", 1, 1), line)
    return out


def test_resume_across_commits_when_the_frozen_and_task_files_are_identical(monkeypatch, tmp_path, capsys):
    repo, here, old = frozen_repo(monkeypatch, tmp_path)
    (repo / "elsewhere.txt").write_text("the fix\n", encoding="utf-8")                  # another file changes: the commit differs
    drive.git(str(repo), "add", "-A")
    drive.git(str(repo), "commit", "-q", "-m", "the fix")
    new = drive.git(str(repo), "rev-parse", "HEAD").stdout.strip()
    assert new != old
    monkeypatch.setattr(drive, "run_facts", lambda: {**FACTS, "commit": new})
    out = resumable(tmp_path, old)
    drive.resume_check(str(out), args_for(out, arms=("B",)), True)
    printed = capsys.readouterr().out.strip().splitlines()
    assert len(printed) == 1 and old in printed[0] and new in printed[0] and "frozen files and the task files match" in printed[0]
    # the same commit prints nothing
    monkeypatch.setattr(drive, "run_facts", lambda: {**FACTS, "commit": old})
    drive.resume_check(str(out), args_for(out, arms=("B",)), True)
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("change", ["round-2/compile.py", "round-2/preset_fixes.json", "round-2/RULE.md",
                                    "round-2/tasks/T1/task.json", "round-2/tasks/T1/new.json", "remove round-2/tasks/T1/task.json",
                                    "drive.py", "arms.py", "decide.py", "report.py"])
def test_resume_refuses_a_changed_frozen_or_task_file(monkeypatch, tmp_path, change):
    repo, round_, old = frozen_repo(monkeypatch, tmp_path)
    here = round_.parent
    if change.startswith("remove "):
        (here / change.split()[1]).unlink()
    else:
        (here / change).write_text("changed\n", encoding="utf-8")
    drive.git(str(repo), "add", "-A")
    drive.git(str(repo), "commit", "-q", "-m", "a change")
    new = drive.git(str(repo), "rev-parse", "HEAD").stdout.strip()
    monkeypatch.setattr(drive, "run_facts", lambda: {**FACTS, "commit": new})
    out = resumable(tmp_path, old)
    with pytest.raises(drive.Refusal, match="frozen or task files") as seen:
        drive.resume_check(str(out), args_for(out, arms=("B",)), True)
    assert change.split()[-1].split("/")[-1] in str(seen.value)          # the message names the first file that differs


def test_resume_refuses_an_unknown_commit_and_still_needs_model_arms_and_stub(monkeypatch, tmp_path):
    repo, here, old = frozen_repo(monkeypatch, tmp_path)
    monkeypatch.setattr(drive, "run_facts", lambda: {**FACTS, "commit": old})
    out = resumable(tmp_path / "unknown", "d" * 40) if (tmp_path / "unknown").mkdir() is None else None
    with pytest.raises(drive.Refusal, match="not in this clone"):
        drive.resume_check(str(out), args_for(out, arms=("B",)), True)
    good = resumable(tmp_path / "ok", old) if (tmp_path / "ok").mkdir() is None else None
    drive.resume_check(str(good), args_for(good, arms=("B",)), True)
    with pytest.raises(drive.Refusal, match="stub"):
        drive.resume_check(str(good), args_for(good, arms=("B",)), False)
    with pytest.raises(drive.Refusal, match="arms"):
        drive.resume_check(str(good), args_for(good, arms=("P",)), True)
    monkeypatch.setattr(drive, "MODEL", "another-model")
    with pytest.raises(drive.Refusal, match="model"):
        drive.resume_check(str(good), args_for(good, arms=("B",)), True)
