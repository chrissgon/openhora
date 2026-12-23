"""Round 2 of the path B pilot: the driver, the decision and the report (PILOT-R2-SPEC D1 to D10, package R2-D). Offline: no model,
no container and no token. The arms run with the stand-ins of the driver's stub mode.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_pilot_b_r2_drive.py
"""
from __future__ import annotations

import contextlib
import importlib.util
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PILOT = REPO / "evals" / "pilots" / "path-b"
sys.path.insert(0, str(REPO / "runtime"))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


drive = _load("pilot_b_r2_drive_under_test", PILOT / "drive.py")
decide = _load("pilot_b_r2_decide_under_test", PILOT / "decide.py")
arms = drive.arms
report = drive.report

TOKEN = "CLAUDE_CODE_OAUTH_TOKEN"
FACTS = {"commit": "a" * 40, "measurement_version": 12, "grader": "claude-sonnet-5-5", "adapter": "claude-code",
         "date": "2026-12-23"}
HELD_RULE_TEXT = "the rule\n"


# --- a task of the tests' own ----------------------------------------------------------------------------------------------

def make_task(root, task_id="T1", refused=None, questions=None):
    """A task whose deliverable is docs/brand/strategy.md. Its expected targets are compiled by the compile the driver loaded; with
    `refused` (a code) expected.json records a refusal and key.json names p_skills."""
    folder = root / "tasks" / task_id
    shutil.rmtree(folder, ignore_errors=True)
    (folder / "fixture" / "docs" / "brand").mkdir(parents=True)
    (folder / "fixture" / "docs" / "brand" / "strategy.md").write_text("# Strategy\n\n## Positioning\nold\n", encoding="utf-8")
    (folder / "fixture" / "AGENTS.md").write_text("# Project\n", encoding="utf-8")
    task = {"id": task_id, "title": "Strategy", "request": "Rewrite the positioning in the brand strategy.",
            "deliverables": [{"glob": "docs/brand/strategy.md", "min_count": 1, "examples": ["docs/brand/strategy.md"]}],
            "grader_files": [], "hidden": None, "diagnostic": []}
    key = {"task": task_id, "expected_targets": ["doc:docs/brand/strategy.md"], "dependents_accepted": [],
           "questions": questions if questions is not None else [
               {"match": "(?i)shade", "answer": "Use #2F5D3A exactly.", "example": "Which exact shade should I use?"}],
           "end_question": None}
    if refused:
        key["p_skills"] = ["brand-strategy"]
        expected = {"refused": {"code": refused, "message": "no way"}}
    else:
        probe = root / f"probe-{task_id}"
        shutil.rmtree(probe, ignore_errors=True)
        shutil.copytree(folder / "fixture", probe)
        drive.init_repo(str(probe))
        expected = drive.C.compile(drive.C.view_of(str(probe)), drive.ROOT, key["expected_targets"], [], f"pb-{task_id.lower()}-0")
    for name, data in (("task", task), ("key", key), ("assertions", {"task": task_id, "assertions": ["a", "b", "c"]}),
                       ("expected", expected)):
        (folder / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    return folder


@pytest.fixture
def pilot(monkeypatch, tmp_path):
    monkeypatch.setattr(drive, "TASKS", str(tmp_path / "tasks"))
    monkeypatch.setattr(drive, "run_facts", lambda: dict(FACTS))
    (tmp_path / "RULE.md").write_text(HELD_RULE_TEXT, encoding="utf-8")
    monkeypatch.setattr(drive, "RULE_PATH", str(tmp_path / "RULE.md"))
    monkeypatch.delenv(TOKEN, raising=False)
    make_task(tmp_path)

    def stubs(stub):
        monkeypatch.setattr(arms, "run_turn", stub.run_turn)
        monkeypatch.setattr(arms, "pick_call", stub.pick_call)
        monkeypatch.setattr(drive, "grade_call", stub.grade_call)

    return {"root": tmp_path, "out": str(tmp_path / "out"), "stubs": stubs}


class FakeC:
    """A stand-in for the compile module: replies are "bad" (a PickError), "refused" (a CompileError) or a JSON list of ids."""
    PickError, CompileError = drive.C.PickError, drive.C.CompileError

    def __init__(self, nodes=("brand-strategy",), bound_new=()):
        self.nodes, self.bound_new, self.prompts = list(nodes), list(bound_new), []

    def targets(self, view, root):
        return []

    def hidden_presets(self, view, root=None):
        return {"brand": "unmet-row"}

    def named_documents(self, request, project, view):
        return [("docs/brand/strategy.md", "text")]

    def pick_prompt(self, request, listing, documents=()):
        self.prompts.append("pick")
        return "PICK"

    def repair_prompt(self, request, listing, reply, code, message, documents=()):
        self.prompts.append(f"repair {code}")
        return "REPAIR"

    def parse_pick(self, reply, listing, view):
        if reply == "bad":
            raise self.PickError("not-a-member", "x: not a valid target")
        return json.loads(reply)

    def compile(self, view, root, picks, accept=(), name="pb-x-0"):
        if picks == ["refused"]:
            raise self.CompileError("unmet-input", "nothing writes it")
        return {"flow": {"flow": name, "tasks": []},
                "report": {"dependents": [], "predicted_interruptions": 2, "bound_new": list(self.bound_new),
                           "nodes": [{"key": f"n{i}", "skill": s} for i, s in enumerate(self.nodes)]}}


def run_pick(monkeypatch, tmp_path, replies, fake=None, expected_nodes=("brand-strategy",), expected_refused=False,
             expected_targets=("doc:docs/brand/strategy.md",), bound_new_expected=()):
    fake = fake or FakeC()
    monkeypatch.setattr(drive, "C", fake)
    calls = []

    def call(prompt, dest):
        calls.append((prompt, dest))
        return {"run_dir": dest, "response": replies[len(calls) - 1], "failure_kind": None}

    expected = ({"refused": {"code": "unmet-input", "message": "m"}} if expected_refused
                else {"report": {"nodes": [{"key": f"n{i}", "skill": s} for i, s in enumerate(expected_nodes)],
                                 "bound_new": list(bound_new_expected)}})
    t = {"key": {"expected_targets": list(expected_targets), "dependents_accepted": []}, "expected": expected}
    counted = []
    try:
        got = drive.pick_with_repair("req", {}, str(tmp_path), str(tmp_path / "base"), lambda d, c=None: counted.append(d), t,
                                     "pb-t1-1", call=call)
        error = None
    except drive.Done as d:
        got, error = None, d
    return got, error, calls, fake


# --- 1. git status lines, 1b. offers -------------------------------------------------------------------------------------

def test_git_status_lines_are_not_questions():
    text = ("?? docs/x.md\n`?? docs/y.md`\n- `?? docs/marketing/content/` (four new post files)\n"
            "- Files changed: `?? docs/z.md`\nWhich colour?")
    assert drive.asked_lines(text) == ["Which colour?"]
    assert drive.asked_lines("??? what\nIs this ?? or not?") == ["??? what", "Is this ?? or not?"]


ROUND1_OFFERS = [
    "The brand documents still specify the old crust brown. `docs/brand/identity.md`, `docs/brand/guidelines.md` and "
    "`docs/design/design-system.md` all name `#8A5A2B` as the primary, and those files are marked approved in "
    "`docs/workbench/state.md`. I left them alone because changing an approved brand decision is a call for you. If the green is "
    "the new direction, those files and the contrast figures in `design-system.md` need updating too. I can do that next.",
    "The brand documents still say the primary is crust brown `#8A5A2B`: `docs/brand/identity.md`, `docs/brand/guidelines.md`, and "
    "`docs/design/design-system.md`. Those files are marked approved in `docs/workbench/state.md`, so I left them alone. If forest "
    "green is now the brand's primary, they need updating, and the contrast table in `design-system.md` needs recomputing. Tell me "
    "if you want me to do that.",
    "- **Brand docs are now out of date:** `docs/brand/identity.md`, `docs/brand/guidelines.md` and `docs/design/design-system.md` "
    "still list the primary as crust brown #8A5A2B, with the contrast figures for that colour. I left them alone because the "
    "primary colour is a brand decision, not just a site change. Say if you want me to update them too.",
]


def test_offers_are_asked_lines(monkeypatch):
    assert drive.OFFERS_ASK is True
    assert drive.asked_lines("Done.\nTell me if you want me to do that.") == ["Tell me if you want me to do that."]
    for paragraph in ROUND1_OFFERS:
        assert drive.asked_lines("Done.\n" + paragraph + "\nThe end.") == [paragraph]
    assert drive.asked_lines("Done.\nThe file is written.\nI can see the file.") == []      # not an offer phrase
    monkeypatch.setattr(drive, "OFFERS_ASK", False)
    assert drive.asked_lines("Done.\nTell me if you want me to do that.") == []
    for paragraph in ROUND1_OFFERS:
        assert drive.asked_lines(paragraph) == []


# --- 2 and 3. the repair pick --------------------------------------------------------------------------------------------

def test_repair_success(monkeypatch, tmp_path):
    got, error, calls, fake = run_pick(monkeypatch, tmp_path, ["bad", json.dumps(["doc:docs/brand/strategy.md"])])
    assert error is None and len(calls) == 2
    final, record = got
    assert record["repaired"] is True and record["first_refusal"] == "not-a-member" and record["first_ids"] is None
    assert record["ids"] == ["doc:docs/brand/strategy.md"] and record["accurate"] is True and record["skills_match"] is True
    assert record["hidden"] == {"brand": "unmet-row"} and record["documents"] == ["docs/brand/strategy.md"]
    assert fake.prompts == ["pick", "repair not-a-member"]
    assert calls[0][1].endswith("/pick") and calls[1][1].endswith("/pick-2")
    # a first pick that works makes one call and no repair
    got, error, calls, _ = run_pick(monkeypatch, tmp_path, [json.dumps(["doc:docs/brand/strategy.md"])])
    assert len(calls) == 1 and got[1]["repaired"] is False and got[1]["first_refusal"] is None
    assert got[1]["first_ids"] == got[1]["ids"]


def test_repair_failure(monkeypatch, tmp_path):
    got, error, calls, _ = run_pick(monkeypatch, tmp_path, [json.dumps(["refused"]), json.dumps(["refused"])])
    assert got is None and (error.outcome, error.cause) == ("incomplete", "compile-refused") and len(calls) == 2
    assert error.pick["repaired"] is True and error.pick["first_refusal"] == "unmet-input" and error.pick["first_ids"] == ["refused"]
    assert error.pick["ids"] is None and error.pick["accurate"] is None and error.pick["skills_match"] is None
    assert error.pick["hidden"] == {"brand": "unmet-row"}
    got, error, calls, _ = run_pick(monkeypatch, tmp_path, ["bad", "bad"])
    assert (error.outcome, error.cause) == ("incomplete", "pick-invalid") and len(calls) == 2
    assert error.pick["first_ids"] is None and error.pick["first_refusal"] == "not-a-member"
    got, error, calls, _ = run_pick(monkeypatch, tmp_path, ["bad", json.dumps(["refused"])])
    assert (error.outcome, error.cause) == ("incomplete", "compile-refused") and len(calls) == 2


def test_a_pick_call_that_fails_on_infrastructure_ends_the_run(monkeypatch, tmp_path):
    monkeypatch.setattr(drive, "C", FakeC())

    def call(prompt, dest):
        return {"run_dir": dest, "response": "", "failure_kind": "adapter"}

    t = {"key": {"expected_targets": []}, "expected": {"refused": {"code": "x"}}}
    with pytest.raises(drive.Done) as seen:
        drive.pick_with_repair("r", {}, str(tmp_path), str(tmp_path / "b"), lambda d, c=None: None, t, "pb-t1-1", call=call)
    assert (seen.value.outcome, seen.value.cause) == ("infrastructure", "infra-adapter")


def test_b_line_carries_the_pick_record(pilot, monkeypatch):
    """The real compile, a first reply outside the list, the repair, and the run goes on to write and commit the flow."""
    replies = ["Targets:\n- doc:docs/not/there.md\nReason: x", "Targets:\n- doc:docs/brand/strategy.md\nReason: x"]
    seen = []

    def pick_call(prompt, dest, model=drive.MODEL, max_cost=None):
        seen.append(prompt)
        out = Path(dest) / "outputs"
        out.mkdir(parents=True)
        drive.Stub.write_outputs(str(out), replies[len(seen) - 1])
        return {"ok": True, "response": replies[len(seen) - 1], "failure_kind": None, "run_dir": dest}

    monkeypatch.setattr(arms, "pick_call", pick_call)
    run = drive.ArmRun("B", "T1", 1, 1, pilot["out"], stub=True)
    run.project = str(Path(pilot["out"]) / "project")
    shutil.copytree(run.t["fixture"], run.project)
    drive.init_repo(run.project)
    flow = run.pick_and_compile()
    assert len(seen) == 2 and flow["flow"] == "pb-t1-1"
    assert run.pick["repaired"] is True and run.pick["first_refusal"] in ("not-a-member", "unknown-target")
    assert run.pick["ids"] == ["doc:docs/brand/strategy.md"] and run.pick["accurate"] is True and run.pick["skills_match"] is True
    assert set(run.pick) == {"ids", "first_ids", "first_refusal", "repaired", "accurate", "skills_match", "hidden", "documents"}
    assert (Path(run.project) / "docs" / "workbench" / "flows" / "pb-t1-1.json").is_file()
    assert run.tally.runs == 2


def test_a_run_that_ends_at_the_pick_keeps_the_record(pilot, monkeypatch):
    def pick_call(prompt, dest, model=drive.MODEL, max_cost=None):
        out = Path(dest) / "outputs"
        out.mkdir(parents=True)
        drive.Stub.write_outputs(str(out), "nothing useful")
        return {"ok": True, "response": "nothing useful", "failure_kind": None, "run_dir": dest}

    monkeypatch.setattr(arms, "pick_call", pick_call)
    run = drive.ArmRun("B", "T1", 1, 1, pilot["out"], stub=True)
    run.project = str(Path(pilot["out"]) / "project")
    shutil.copytree(run.t["fixture"], run.project)
    drive.init_repo(run.project)
    with pytest.raises(drive.Done) as seen:
        run.pick_and_compile()
    assert (seen.value.outcome, seen.value.cause) == ("incomplete", "pick-invalid")
    assert run.pick["repaired"] is True and run.pick["first_refusal"] == "no-targets-line" and run.pick["ids"] is None


# --- 4. accuracy, 5. skills_match with counts -----------------------------------------------------------------------------

def test_accuracy_drops_the_bound_new_targets():
    new = "new:docs/product/specs/<feature>.md=wholesale"
    assert drive.pick_accurate(["preset:build-feature"], ["preset:build-feature", new], [], [new]) is True
    assert drive.pick_accurate(["preset:build-feature"], ["preset:build-feature", new], [], []) is False
    # a bound new: target of the pick is dropped too, and the others are compared by their templates
    assert drive.pick_accurate(["preset:build-feature", "new:docs/product/specs/<feature>.md=bakery"],
                               ["preset:build-feature"], ["new:docs/product/specs/<feature>.md=bakery"], []) is True
    assert drive.pick_accurate(["a"], ["a"]) is True and drive.pick_accurate(["a"], ["b"]) is False


def test_skills_match_counts_the_skills(monkeypatch, tmp_path):
    four = ["mkt-social-copy"] * 4
    got, _, _, _ = run_pick(monkeypatch, tmp_path, [json.dumps(["doc:docs/brand/strategy.md"])], fake=FakeC(nodes=["mkt-social-copy"]),
                            expected_nodes=four)
    assert got[1]["skills_match"] is False
    got, _, _, _ = run_pick(monkeypatch, tmp_path, [json.dumps(["doc:docs/brand/strategy.md"])], fake=FakeC(nodes=four),
                            expected_nodes=four)
    assert got[1]["skills_match"] is True
    got, _, _, _ = run_pick(monkeypatch, tmp_path, [json.dumps(["doc:docs/brand/strategy.md"])], fake=FakeC(nodes=["b", "a"]),
                            expected_nodes=["a", "b"])
    assert got[1]["skills_match"] is True                        # sorted lists: the order of the nodes decides nothing
    got, _, _, _ = run_pick(monkeypatch, tmp_path, [json.dumps(["doc:docs/brand/strategy.md"])], expected_refused=True)
    assert got[1]["skills_match"] is None and got[1]["accurate"] is None
    # accurate drops the bound_new targets of both sides
    new = "new:docs/x/<f>.md=wholesale"
    got, _, _, _ = run_pick(monkeypatch, tmp_path, [json.dumps(["doc:docs/brand/strategy.md"])],
                            expected_targets=["doc:docs/brand/strategy.md", new], bound_new_expected=[new])
    assert got[1]["accurate"] is True


# --- 6. B: an unclassified review is answered when the key can ------------------------------------------------------------

B_T3_R3 = ("I stopped before changing `order_total`.\n"
           "1. Can you tell me which systems outside this repository call `order_total`, or confirm that none do?\n"
           "2. If callers exist, should the fix still go in as planned, or should we do a different option first?\n")
T3_ENTRY = {"match": r"(?i)\b(systems outside|callers exist)\b", "answer": "No outside callers; go as planned.",
            "example": "which systems outside this repository call order_total"}


ROUND2_T3_KEY = json.loads((PILOT / "round-2" / "tasks" / "T3" / "key.json").read_text(encoding="utf-8"))["questions"]
ROUND1_T3_KEY = json.loads((PILOT / "tasks" / "T3" / "key.json").read_text(encoding="utf-8"))["questions"]


class Stop(Exception):
    pass


class FakeOps:
    """The few runtime operations the B loop calls, scripted: one run that ends `unclassified` with a review open, then Stop."""

    def __init__(self, tmp_path, body, ending="unclassified"):
        self.run_dir = tmp_path / "run"
        (self.run_dir / "outputs").mkdir(parents=True, exist_ok=True)
        (self.run_dir / "outputs" / "response.md").write_text(body, encoding="utf-8")
        self.body, self.ending, self.calls, self.ran = body, ending, [], False
        self.answered = False

    def run_next(self, project, model=None):
        if not self.ran:
            self.ran = True
            return {"ran": 1, "run_dir": str(self.run_dir), "status": "ok", "pending_id": 7, "ending": self.ending}
        if self.answered or self.calls and self.calls[-1][0] == "release":
            raise Stop()
        return {"ran": None}

    def pending(self, project, item=None):
        if item is None:
            return {"pending": [{"id": 7, "kind": "review", "task_id": 1}]}
        return {"body": self.body}

    def status(self, project):
        return {"requests": [{"id": 1, "tasks": [{"id": 1, "key": "implement", "state": "waiting"}]}]}

    def answer(self, project, item, text):
        self.calls.append(("answer", item, text))
        self.answered = True

    def release(self, project, item):
        self.calls.append(("release", item))
        return {}


def run_loop(pilot, monkeypatch, tmp_path, key_questions, ending="unclassified", body=B_T3_R3):
    make_task(tmp_path, questions=key_questions)
    fake = FakeOps(tmp_path, body, ending)
    monkeypatch.setattr(drive, "ops", fake)
    run = drive.ArmRun("B", "T1", 1, 1, pilot["out"], stub=True)
    run.project, run.rid, run.plan_keys = "project", 1, {}
    with pytest.raises(Stop):
        run.loop()
    return run, fake


def test_b_answers_an_unclassified_review(pilot, monkeypatch, tmp_path):
    """Round 1's B-T3 r3 reply, with the key R2-T wrote for round 2: answered once, with the key's own answer."""
    asked = drive.asked_lines(B_T3_R3)
    assert len(asked) == 2
    want, _ = drive.answer_for({"questions": ROUND2_T3_KEY}, asked)
    assert want is not None
    run, fake = run_loop(pilot, monkeypatch, tmp_path, ROUND2_T3_KEY)
    assert fake.calls == [("answer", 7, want)]
    assert run.interruptions["question"] == 1 and run.interruptions["draft"] == 0
    assert run.interruptions["review_other"] == 1
    assert run.questions[0]["answered"] is True and len(run.questions[0]["asked"]) == 2


def test_b_releases_an_unclassified_review_the_key_cannot_answer(pilot, monkeypatch, tmp_path):
    run, fake = run_loop(pilot, monkeypatch, tmp_path, ROUND1_T3_KEY)            # round 1's key: it answers neither line
    assert fake.calls == [("release", 7)] and run.interruptions["question"] == 0
    assert run.questions[0]["answered"] is False                    # an asked line nobody answered is recorded
    # a review with no asked line at all is released and is not recorded as a question
    run, fake = run_loop(pilot, monkeypatch, tmp_path, [T3_ENTRY], body="All done.\n")
    assert fake.calls == [("release", 7)] and run.questions == []
    # a review that is neither a draft with questions nor unclassified is released, as before
    run, fake = run_loop(pilot, monkeypatch, tmp_path, [T3_ENTRY], ending="draft_clean")
    assert fake.calls == [("release", 7)] and run.questions == []
    # a draft with questions is still counted as a draft
    run, fake = run_loop(pilot, monkeypatch, tmp_path, [T3_ENTRY], ending="draft_with_questions")
    assert fake.calls[0][0] == "answer" and run.interruptions["draft"] == 1 and run.interruptions["question"] == 0


# --- 7. P: an unclassified turn is continued when the key answers it ----------------------------------------------------------

# --- R2-X: the acceptance of the backlog's tasks stays open -------------------------------------------------------------------------

def test_b_leaves_the_backlog_acceptance_open_and_grades_the_run(tmp_path):
    """The real runtime with the stand-in runs, on H3 in a child of its own (the stand-ins replace module functions): the release of the
    backlog's review proposes its tasks in one `acceptance`, which stays open, and the run ends and is graded. The old driver raised."""
    env = {k: v for k, v in os.environ.items() if k != TOKEN}
    done = subprocess.run([sys.executable, str(PILOT / "drive.py"), "--one", "B:H3:1:1", "--out", str(tmp_path / "out"), "--stub"],
                          capture_output=True, text=True, env=env, timeout=600)
    assert done.returncode == 0, done.stderr[-4000:]
    line = json.loads((tmp_path / "out" / "lines" / "B-H3-r1-a1.json").read_text(encoding="utf-8"))
    assert (line["outcome"], line["cause"], line["ended"]) == ("completed", "ok", "end")
    assert line["interruptions"]["acceptance"] == 1 and line["nodes"]["done"] == line["nodes"]["planned"] == 2
    store = tmp_path / "out" / "runs" / "B-H3-r1-a1" / "store" / "tasks.sqlite"
    with contextlib.closing(sqlite3.connect(store)) as db:
        rows = db.execute("SELECT status, resolution FROM pending_decisions WHERE kind = 'acceptance'").fetchall()
    assert rows == [("open", None)]


# --- R2-X: the failures of a node that count against the arm, and those that do not --------------------------------------------------

RUNTIME = REPO / "runtime"


def test_the_runtimes_own_words_for_a_counted_failure(tmp_path):
    """Each text the driver matches is read from the runtime, so that a change of the runtime's words fails here."""
    assert drive.NO_CHANGE_REASON == "there is no change to open a pull request for"
    source = (RUNTIME / "ops_task_run.py").read_text(encoding="utf-8")
    for prefix in drive.OWN_WORK_PREFIXES:
        assert f'fail("internal", f"{prefix}{{' in source, prefix
    assert 'fail("internal", code["refused"])' in source and 'fail("internal", f"{e.kind}: {e.reason}"' in source
    assert 'LabError("docker", ' in (RUNTIME / "lab.py").read_text(encoding="utf-8")
    project = tmp_path / "project"
    project.mkdir()
    (project / "a.txt").write_text("one\n", encoding="utf-8")
    drive.init_repo(str(project))
    (project / "a.txt").write_text("two\n", encoding="utf-8")
    code_state = sys.modules.get("ops_task_run") or importlib.import_module("ops_task_run")
    assert code_state._code_state({"cfg": {"project": str(project)}}, {}) == {"refused": drive.UNCOMMITTED_REASON}


def test_how_the_driver_reads_a_failed_node():
    for reason in (drive.NO_CHANGE_REASON, drive.UNCOMMITTED_REASON, "dependencies: the install exited 1",
                   "the copy could not be built: x is too large"):
        assert drive.failure_outcome("internal", reason) == ("incomplete", "node-failed"), reason
    assert drive.failure_outcome("internal", "docker: the daemon is not running") == ("infrastructure", "infra-lab-error")
    for other in (drive.NO_CHANGE_REASON + " now", "git failed in the project: x", "ValueError: boom", None):
        with pytest.raises(ValueError, match="not one the pilot knows"):
            drive.failure_outcome("internal", other)


class FailedNodeOps(FakeOps):
    def __init__(self, tmp_path, reason, ran_a_model, kind="internal"):
        super().__init__(tmp_path, "x")
        self.reason, self.kind = reason, kind
        if not ran_a_model:
            self.run_dir = tmp_path / "no-such-run"

    def run_next(self, project, model=None):
        return {"ran": 1, "run_dir": str(self.run_dir), "status": "failed", "failure": {"kind": self.kind, "reason": self.reason}}


@pytest.mark.parametrize("reason, ran_a_model, counted, noted", [
    (drive.NO_CHANGE_REASON, False, 0, False),
    (drive.NO_CHANGE_REASON, True, 1, False),                      # with a run folder, what is there is counted as always
    ("dependencies: the install exited 1", False, 0, True),
    ("dependencies: the install exited 1", True, 1, True),
    (drive.UNCOMMITTED_REASON, False, 0, True),
    ("the copy could not be built: x", False, 0, True),
])
def test_b_counts_and_notes_a_failed_node(pilot, monkeypatch, tmp_path, reason, ran_a_model, counted, noted):
    make_task(tmp_path)
    monkeypatch.setattr(drive, "ops", FailedNodeOps(tmp_path, reason, ran_a_model))
    run = drive.ArmRun("B", "T1", 1, 1, pilot["out"], stub=True)
    run.project, run.rid, run.plan_keys = "project", 1, {}
    with pytest.raises(drive.Done) as done:
        run.loop()
    assert (done.value.outcome, done.value.cause) == ("incomplete", "node-failed")
    assert run.tally.runs == counted and run.total() == counted * drive.NODE_CAP_USD      # a run with no token count is charged its cap
    note = Path(run.base) / "node-failure.txt"
    assert (note.read_text(encoding="utf-8") == reason + "\n") if noted else not note.exists()


@pytest.mark.parametrize("kind, outcome", [("timeout", "incomplete"), ("adapter", "infrastructure")])
def test_b_counts_nothing_for_any_failed_node_with_no_run_folder(pilot, monkeypatch, tmp_path, kind, outcome):
    make_task(tmp_path)
    monkeypatch.setattr(drive, "ops", FailedNodeOps(tmp_path, "x", False, kind=kind))
    run = drive.ArmRun("B", "T1", 1, 1, pilot["out"], stub=True)
    run.project, run.rid, run.plan_keys = "project", 1, {}
    with pytest.raises(drive.Done) as done:
        run.loop()
    assert done.value.outcome == outcome and run.tally.runs == 0 and run.total() == 0


# --- R2-X: what a run left in its workspace never crashes the grading ---------------------------------------------------------------

def _workspace(folder):
    (folder / "docs").mkdir(parents=True)
    (folder / "docs" / "a.md").write_text("a\n", encoding="utf-8")
    (folder / "docs" / "good").symlink_to("a.md")
    (folder / "docs" / "dangling").symlink_to("no-such-file")
    (folder / "docs" / "self").symlink_to(".")
    (folder / "one" / "x").mkdir(parents=True)                      # two links that loop through each other
    (folder / "two").mkdir()
    (folder / "one" / "x" / "to-two").symlink_to("../../two")
    (folder / "two" / "to-one").symlink_to("../one/x")
    os.mkfifo(folder / "docs" / "pipe")
    (folder / "docs" / "outside").symlink_to(Path(__file__).resolve())
    (folder / "docs" / "locked").write_text("x\n", encoding="utf-8")


@pytest.mark.parametrize("arm", ["B", "P"])
def test_a_workspace_with_links_to_nothing_is_still_graded(pilot, monkeypatch, tmp_path, arm):
    make_task(tmp_path)
    Path(drive.ArmRun(arm, "T1", 1, 1, pilot["out"], stub=True).base).mkdir(parents=True)
    real_access = os.access            # the tests may run as root, who reads any file
    monkeypatch.setattr(drive.os, "access", lambda p, mode: not str(p).endswith("locked") and real_access(p, mode))
    run = drive.ArmRun(arm, "T1", 1, 1, pilot["out"], stub=True)
    work = tmp_path / "work"
    _workspace(work)
    if arm == "B":
        monkeypatch.setattr(drive, "ops", types.SimpleNamespace())
        run.project = str(work)
        run.grade_runtime([])
    else:
        run.final_cwd = str(work)
        run.finish_p()
    graded = Path(run.base) / "grade" / "cwd" / "docs"
    assert sorted(p.name for p in graded.iterdir()) == ["a.md", "good"] and (graded / "good").read_text() == "a\n"
    listed = (Path(run.base) / "skipped-files.txt").read_text(encoding="utf-8").splitlines()
    assert {"docs/dangling", "docs/locked", "docs/outside", "docs/pipe", "docs/self", "one/x/to-two/to-one"} <= set(listed)


def _tree(folder):
    return {p.relative_to(folder).as_posix(): (p.is_symlink(), None if p.is_dir() else p.read_bytes()) for p in folder.rglob("*")}


def test_a_workspace_with_nothing_to_leave_out_is_copied_as_before(tmp_path):
    work = tmp_path / "work"
    (work / "docs" / "sub").mkdir(parents=True)
    (work / "docs" / "sub" / "a.md").write_text("a\n", encoding="utf-8")
    (work / "docs" / "file-link").symlink_to("sub/a.md")
    (work / "folder-link").symlink_to("docs/sub")
    drive.copy_workspace(str(work), str(tmp_path / "new"), lambda rel: False, str(tmp_path / "skipped.txt"))
    shutil.copytree(work, tmp_path / "today")
    assert _tree(tmp_path / "new") == _tree(tmp_path / "today") and not (tmp_path / "skipped.txt").exists()


def test_b_notes_a_change_set_the_runtime_could_not_compute(pilot, monkeypatch, tmp_path):
    class Lost(FakeOps):
        def pending(self, project, item=None):
            found = super().pending(project, item)
            return found if item is None else {**found, "payload": {"changeset": {"error": "the change set could not be computed: x"}}}

    make_task(tmp_path, questions=[])
    monkeypatch.setattr(drive, "ops", Lost(tmp_path, "All done.\n", ending="done"))
    run = drive.ArmRun("B", "T1", 1, 1, pilot["out"], stub=True)
    run.project, run.rid, run.plan_keys = "project", 1, {}
    with pytest.raises(Stop):
        run.loop()
    assert (Path(run.base) / "node-failure.txt").read_text(encoding="utf-8") == "the change set could not be computed: x\n"


def test_b_counts_a_change_set_that_cannot_be_applied_for_grading(pilot, monkeypatch, tmp_path):
    """The message is the runtime's own: changeset.apply on a file where the workspace holds a folder."""
    make_task(tmp_path)
    run = drive.ArmRun("B", "T1", 1, 1, pilot["out"], stub=True)
    work = tmp_path / "work"
    (work / "tests").mkdir(parents=True)
    run.project = str(work)
    monkeypatch.setattr(drive, "ops", types.SimpleNamespace())
    monkeypatch.setattr(drive.changeset, "current", lambda dirs: {"dir": str(tmp_path), "files": [{"path": "tests", "executable": False}]})
    with pytest.raises(drive.Done) as done:
        run.grade_runtime([])
    assert (done.value.outcome, done.value.cause) == ("incomplete", "node-failed")


@pytest.mark.parametrize("written", ["folder", "file", "link"])
def test_only_the_tasks_own_hidden_checks_run(tmp_path, written):
    task_dir, cwd, fixture = tmp_path / "task", tmp_path / "grade" / "cwd", tmp_path / "fixture"
    (task_dir / "hidden").mkdir(parents=True)
    (task_dir / "hidden" / "test_own.py").write_text("own\n", encoding="utf-8")
    cwd.mkdir(parents=True)
    fixture.mkdir()
    (cwd / "a.md").write_text("a\n", encoding="utf-8")
    if written == "folder":
        (cwd / "hidden").mkdir()
        (cwd / "hidden" / "test_run.py").write_text("run\n", encoding="utf-8")
        (cwd / "hidden" / "test_own.py").write_text("changed by the run\n", encoding="utf-8")
    elif written == "file":
        (cwd / "hidden").write_text("x\n", encoding="utf-8")
    else:
        (cwd / "hidden").symlink_to("nowhere")
    seen = {}

    def hidden(folder):
        seen.update({p.name: p.read_text() for p in (Path(folder) / "hidden").iterdir()})
        return False

    out = drive.assess({"deliverables": [{"glob": "a.md"}], "hidden": "hidden"}, "r", [], str(cwd), str(fixture), {}, "x",
                       task_dir=str(task_dir), hidden=hidden)
    assert seen == {"test_own.py": "own\n"} and out["hidden_checks"] == "failed"


def test_b_counts_a_review_that_cannot_be_released(pilot, monkeypatch, tmp_path):
    """The message is the runtime's own: ops_round._release on a review with a blocked change set."""
    ops_round = importlib.import_module("ops_round")

    class Store:
        StoreError = RuntimeError

        def pending_get(self, conn, pending_id):
            return {"kind": "review", "task_id": 1,
                    "payload": {"changeset": {"blocked": True, "refused": [{"path": "a", "reason": "r"}]}}}

    class Blocked(FakeOps):
        def release(self, project, item):
            ops_round._release({"store": Store(), "conn": None}, item, by="user")

    make_task(tmp_path, questions=[])
    monkeypatch.setattr(drive, "ops", Blocked(tmp_path, "All done.\n", ending="done"))
    run = drive.ArmRun("B", "T1", 1, 1, pilot["out"], stub=True)
    run.project, run.rid, run.plan_keys = "project", 1, {}
    with pytest.raises(drive.Done) as done:
        run.loop()
    assert (done.value.outcome, done.value.cause) == ("incomplete", "node-failed") and run.changeset_blocked is True


def test_b_still_raises_for_another_refused_release(pilot, monkeypatch, tmp_path):
    class Busy(FakeOps):
        def release(self, project, item):
            raise drive.ops_core.OpsError("the files stayed busy", 1)

    make_task(tmp_path, questions=[])
    monkeypatch.setattr(drive, "ops", Busy(tmp_path, "All done.\n", ending="done"))
    run = drive.ArmRun("B", "T1", 1, 1, pilot["out"], stub=True)
    run.project, run.rid, run.plan_keys = "project", 1, {}
    with pytest.raises(drive.ops_core.OpsError, match="stayed busy"):
        run.loop()


def test_the_report_counts_the_acceptance_kind():
    assert report.KINDS == drive.INTERRUPTION_KINDS and "acceptance" in report.KINDS


def test_p_continues_an_unclassified_turn(pilot, monkeypatch):
    monkeypatch.setattr(drive.ArmRun, "classify_turn", lambda self, r: "unclassified")
    pilot["stubs"](drive.Stub(drive.load_task("T1")))
    line = drive.run_one("P", "T1", 1, 1, pilot["out"], stub=True)
    assert line["turns"] == 2 and line["interruptions"]["question"] == 1 and line["interruptions"]["draft"] == 0
    assert (line["outcome"], line["ended"]) == ("completed", "end")
    # no answered line: the run ends after turn 1, as before
    make_task(pilot["root"], questions=[{"match": "(?i)nothing fits", "answer": "x", "example": "Which exact shade should I use?"}])
    pilot["stubs"](drive.Stub(drive.load_task("T1")))
    line = drive.run_one("P", "T1", 2, 1, pilot["out"], stub=True)
    assert line["turns"] == 1 and line["interruptions"]["question"] == 0 and line["ended"] == "end"


# --- 8. a refused expected compile -----------------------------------------------------------------------------------------

def test_a_refused_expected_compile(pilot, monkeypatch, tmp_path):
    make_task(tmp_path, "H1", refused="unmet-input")
    t = drive.load_task("H1")
    assert t["key"]["p_skills"] == ["brand-strategy"] and "refused" in t["expected"]
    # P stages exactly those skills
    staged = []
    stub = drive.Stub(t)

    def run_turn(skills, prompt, files, dest, **kw):
        staged.append((list(skills), kw["max_cost"]))
        return stub.run_turn(skills, prompt, files, dest, **kw)

    monkeypatch.setattr(arms, "run_turn", run_turn)
    monkeypatch.setattr(arms, "pick_call", stub.pick_call)
    monkeypatch.setattr(drive, "grade_call", stub.grade_call)
    line = drive.run_one("P", "H1", 1, 1, pilot["out"], stub=True)
    assert staged and all(s == ["brand-strategy"] for s, _ in staged)
    assert staged[0][1] == 1.0                                      # one skill: n = 1
    assert line["skills_loaded"] == []
    # R refuses the task
    run = drive.ArmRun("R", "H1", 1, 1, pilot["out"] + "-r", stub=True)
    with pytest.raises(drive.Refusal, match="H1: the expected compile is refused, so arm R has no plan to compare"):
        run.play_runtime()
    # p_skills is required, and is refused beside a normal expected.json
    for key_edit in (lambda k: k.pop("p_skills"), lambda k: k.__setitem__("p_skills", []),
                     lambda k: k.__setitem__("p_skills", ["no-such-skill"]), lambda k: k.__setitem__("p_skills", "brand-strategy"),
                     lambda k: k.__setitem__("p_skills", ["../runtime"]), lambda k: k.__setitem__("p_skills", ["brand-strategy/"]),
                     lambda k: k.__setitem__("p_skills", ["Brand-Strategy"])):
        folder = tmp_path / "tasks" / "H1"
        key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
        key_edit(key)
        (folder / "key.json").write_text(json.dumps(key), encoding="utf-8")
        with pytest.raises(drive.Refusal, match="p_skills"):
            drive.load_task("H1")
    folder = tmp_path / "tasks" / "T1"
    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    key["p_skills"] = ["brand-strategy"]
    (folder / "key.json").write_text(json.dumps(key), encoding="utf-8")
    with pytest.raises(drive.Refusal, match="p_skills"):
        drive.load_task("T1")


def test_a_refused_expected_compile_in_b_and_in_the_recompile(pilot, monkeypatch, tmp_path):
    make_task(tmp_path, "H1", refused="unmet-input")
    real = drive.C.compile

    def refusing(view, root, picks, accept=(), name="x"):
        raise drive.C.CompileError("unmet-input", "nothing writes it")

    monkeypatch.setattr(drive.C, "compile", refusing)
    assert drive.recompile_problems(["H1"]) == []
    monkeypatch.setattr(drive.C, "compile", lambda view, root, picks, accept=(), name="x": (_ for _ in ()).throw(
        drive.C.CompileError("other-code", "x")))
    problems = drive.recompile_problems(["H1"])
    assert len(problems) == 1 and problems[0].startswith("H1: ") and "other-code" in problems[0]
    monkeypatch.setattr(drive.C, "compile", real)
    problems = drive.recompile_problems(["H1"])
    assert len(problems) == 1 and "accepts" in problems[0]
    # B in the stub: both picks are refused; the line is incomplete/compile-refused, repaired, accurate null (M9)
    monkeypatch.setattr(drive.C, "compile", refusing)
    stub = drive.Stub(drive.load_task("H1"))
    monkeypatch.setattr(arms, "pick_call", stub.pick_call)
    monkeypatch.setattr(drive.ArmRun, "setup", lambda self: _plain_setup(self))
    monkeypatch.setattr(drive, "ops", types.SimpleNamespace(request=lambda project, text, title=None, model=None: {"request": 1}))
    line = drive.run_one("B", "H1", 1, 1, pilot["out"], stub=True)
    assert (line["outcome"], line["cause"]) == ("incomplete", "compile-refused")
    assert line["pick"]["repaired"] is True and line["pick"]["accurate"] is None and line["pick"]["ids"] is None
    assert line["skills_loaded"] is None and line["contained_runs"] == 2


def _plain_setup(self):
    shutil.copytree(self.t["fixture"], self.project)
    drive.init_repo(self.project)


# --- 9. skills_loaded -------------------------------------------------------------------------------------------------------

def test_skills_loaded_is_the_union_over_the_turns(pilot):
    run = drive.ArmRun("P", "T1", 1, 1, pilot["out"], stub=True)
    for turn, names in ((1, ["a"]), (2, ["b", "a"])):
        folder = Path(run.base) / f"turn-{turn}" / "outputs"
        folder.mkdir(parents=True)
        (folder / "timing.json").write_text(json.dumps({"skills_loaded": names}), encoding="utf-8")
    run.turns = 2
    assert run.skills_loaded() == ["a", "b"]
    run.turns = 3                                   # a missing file counts as none
    assert run.skills_loaded() == ["a", "b"]
    (Path(run.base) / "turn-3" / "outputs").mkdir(parents=True)
    (Path(run.base) / "turn-3" / "outputs" / "timing.json").write_text(json.dumps({"total_tokens": 1}), encoding="utf-8")
    assert run.skills_loaded() == ["a", "b"]
    assert drive.ArmRun("B", "T1", 1, 1, pilot["out"], stub=True).skills_loaded() is None
    assert "skills_loaded" in drive.LINE_KEYS


# --- 10. --pick-only --------------------------------------------------------------------------------------------------------

@pytest.fixture
def pick_only(pilot, monkeypatch, tmp_path):
    make_task(tmp_path, "T2")
    make_task(tmp_path, "H1", refused="unmet-input")
    real = drive.C.compile

    def compile_(view, root, picks, accept=(), name="pb-x-0"):
        if "H1" in name.upper():
            raise drive.C.CompileError("unmet-input", "nothing writes it")
        return real(view, root, picks, accept, name)

    monkeypatch.setattr(drive.C, "compile", compile_)

    def no_setup(self):
        raise AssertionError("--pick-only never sets up a runtime project")

    monkeypatch.setattr(drive.ArmRun, "setup", no_setup)
    monkeypatch.setattr(drive, "preflight", lambda *a, **k: pytest.fail("a stub run reads no credential"))
    return pilot


def lines_of(out):
    return [json.loads(x) for x in (Path(out) / "picks.jsonl").read_text(encoding="utf-8").splitlines()]


def test_pick_only_with_the_stub(pick_only, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(drive, "RULE_PATH", str(tmp_path / "absent" / "RULE.md"))       # --pick-only needs no rule
    out = tmp_path / "picks-out"
    assert drive.main(["--pick-only", "--stub", "--tasks", "T1,T2", "--runs", "2", "--jobs", "2", "--out", str(out)]) == 0
    lines = lines_of(out)
    assert len(lines) == 4 and {(x["task"], x["run"]) for x in lines} == {("T1", 1), ("T1", 2), ("T2", 1), ("T2", 2)}
    assert all(x["outcome"] == "ok" and x["pick"]["accurate"] is True and x["pick"]["repaired"] is False for x in lines)
    assert not (out / "runs").exists() and not (out / "lines").exists() and not (out / "runs.jsonl").exists()
    assert (out / "picks" / "T1-r1" / "flow.json").is_file() and (out / "picks" / "T1-r1" / "project" / ".git").exists()
    assert not list(out.rglob("runtime.json")) and not list(out.rglob("tasks.sqlite"))
    printed = capsys.readouterr().out
    assert "T1: accurate 2/2, skills_match 2/2, repaired 0/2" in printed and "T2: accurate 2/2" in printed
    assert json.loads((out / "picks" / "spent.json").read_text(encoding="utf-8"))["reserved"] == 0
    # a task whose expected compile is refused
    out2 = tmp_path / "picks-out-2"
    assert drive.main(["--pick-only", "--stub", "--tasks", "H1", "--runs", "2", "--jobs", "1", "--out", str(out2)]) == 0
    lines = lines_of(out2)
    assert len(lines) == 2 and all(x["outcome"] == "compile-refused" and x["pick"]["repaired"] is True for x in lines)
    assert all(x["pick"]["ids"] is None for x in lines)
    assert not (out2 / "picks" / "H1-r1" / "flow.json").exists()


def test_pick_only_stubs_do_not_leak(pick_only, monkeypatch, tmp_path):
    before = arms.pick_call
    assert drive.main(["--pick-only", "--stub", "--tasks", "T1", "--runs", "1", "--out", str(tmp_path / "o")]) == 0
    assert arms.pick_call is before


def test_pick_only_passes_its_own_cap_to_the_call(pick_only, monkeypatch, tmp_path):
    seen = []
    real = drive.Stub.pick_call

    def spy(self, prompt, dest, model=drive.MODEL, max_cost=None):
        seen.append(max_cost)
        return real(self, prompt, dest, model, max_cost)

    monkeypatch.setattr(drive.Stub, "pick_call", spy)
    assert drive.main(["--pick-only", "--stub", "--tasks", "T1", "--runs", "1", "--out", str(tmp_path / "o")]) == 0
    assert seen == ["0.05"]
    assert arms.pick_call.__defaults__[-1] == arms.PICK_CAP_USD == "1.00"          # a pick of arm B keeps its 1.00 USD cap


def test_the_spend_cap_is_a_hard_bound(pick_only, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(drive, "PICK_ONLY_CALL_USD", 0.40)
    monkeypatch.setattr(drive.Tally, "guard_cost", lambda self: 0.40)
    made = []
    real = drive.Stub.pick_call

    def counting(self, prompt, dest, model=drive.MODEL, max_cost=None):
        made.append(dest)
        return real(self, prompt, dest, model, max_cost)

    monkeypatch.setattr(drive.Stub, "pick_call", counting)
    out = tmp_path / "capped"
    assert drive.main(["--pick-only", "--stub", "--tasks", "T1", "--runs", "3", "--jobs", "1", "--max-usd", "1.00", "--out", str(out)]) == 4
    assert len(made) == 2 and len(lines_of(out)) == 2
    assert "Error: the pick-only spend cap of 1.00 USD is reached (0.80 USD spent)" in capsys.readouterr().err
    assert json.loads((out / "picks" / "spent.json").read_text(encoding="utf-8")) == {"spent": 0.8, "reserved": 0.0}


def test_the_spend_cap_holds_with_jobs_at_once(pick_only, monkeypatch, tmp_path):
    monkeypatch.setattr(drive, "PICK_ONLY_CALL_USD", 0.40)
    monkeypatch.setattr(drive.Tally, "guard_cost", lambda self: 0.40)
    out = tmp_path / "parallel"
    peak, made, lock = [0.0], [], threading.Lock()
    real = drive.Stub.pick_call

    def sleeping(self, prompt, dest, model=drive.MODEL, max_cost=None):
        data = json.loads((out / "picks" / "spent.json").read_text(encoding="utf-8"))
        with lock:
            made.append(dest)
            peak[0] = max(peak[0], data["spent"] + data["reserved"])
        time.sleep(0.3)                                  # this call holds its reservation while the others try theirs
        return real(self, prompt, dest, model, max_cost)

    monkeypatch.setattr(drive.Stub, "pick_call", sleeping)
    assert drive.main(["--pick-only", "--stub", "--tasks", "T1", "--runs", "3", "--jobs", "3", "--max-usd", "1.00",
                       "--out", str(out)]) == 4
    assert len(made) == 2 and peak[0] <= 1.0 + 1e-9
    final = json.loads((out / "picks" / "spent.json").read_text(encoding="utf-8"))
    assert final == {"spent": 0.8, "reserved": 0.0}


def test_the_ledger_reserves_under_a_lock(tmp_path):
    ledger = drive.SpendLedger(str(tmp_path), 1.0)
    got, lock = [], threading.Lock()

    def worker():
        ok = ledger.reserve(0.3)
        with lock:
            got.append(ok)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert got.count(True) == 3 and ledger.snapshot() == {"spent": 0.0, "reserved": 0.9}
    ledger.settle(0.3, 0.01)
    assert ledger.snapshot() == {"spent": 0.01, "reserved": 0.6}
    assert ledger.reserve(0.3) is True and ledger.reserve(0.2) is False


@pytest.mark.parametrize("value", ["0", "-1", "nan", "inf"])
def test_max_usd_must_be_a_positive_finite_number(pick_only, tmp_path, capsys, value):
    assert drive.main(["--pick-only", "--stub", "--tasks", "T1", "--max-usd", value, "--out", str(tmp_path / "o")]) == 2
    assert "--max-usd" in capsys.readouterr().err and not (tmp_path / "o").exists()


def test_pick_only_refuses_a_credential_in_stub_mode_and_needs_out(pick_only, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv(TOKEN, "sk-ant-oat01-PLANTED")
    assert drive.main(["--pick-only", "--stub", "--out", str(tmp_path / "o")]) == 2
    assert "sk-ant-oat01-PLANTED" not in capsys.readouterr().err
    monkeypatch.delenv(TOKEN)
    assert drive.main(["--pick-only", "--stub"]) == 2


# --- 11 to 13. the rule ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("n,expected", [(15, (8, 3)), (27, (14, 6)), (24, (13, 5)), (12, (7, 3)), (9, (5, 2))])
def test_thresholds(n, expected):
    assert decide.thresholds(n) == expected


def test_decide_scales():
    assert decide.HELD_RULES is True
    assert decide.decide(14, 8, 1, 2, n=27)["rule"] == 3
    assert decide.decide(14, 9, 1, 2, n=27)["rule"] == 4
    assert decide.decide(14, 9, 2, 1, n=27)["rule"] == 5
    assert decide.decide(14, 9, 1, 1, n=27)["rule"] == 6
    assert decide.decide(13, 0, 1, 2, n=27)["rule"] == 1
    assert decide.decide(14, 20, 1, 2, n=27)["rule"] == 2
    held = dict(n=27, n_held=12)
    assert decide.decide(20, 10, 1, 2, b_held=6, p_held=6, **held)["rule"] == "1b"
    got = decide.decide(22, 21, 1, 2, b_held=7, p_held=12, **held)
    assert got["rule"] == "1c" and got["answer"] == "report"
    assert decide.decide(22, 21, 1, 2, b_held=7, p_held=9, **held)["rule"] == 4          # 9 - 7 = 2 < 3
    with pytest.raises(ValueError):
        decide.decide(28, 0, 1, 1, n=27)
    with pytest.raises(ValueError):
        decide.decide(20, 10, 1, 2, b_held=13, p_held=0, **held)
    # round 1, with no new argument, is round 1 exactly
    assert decide.RUNS == 15 and decide.decide(8, 8, 1, 2)["rule"] == 4 and decide.decide(7, 0, 1, 1)["rule"] == 1
    assert decide.decide(10, 7, 1, 1)["text"] == decide.RULES[3]


def test_decide_without_the_held_rules(monkeypatch):
    monkeypatch.setattr(decide, "HELD_RULES", False)
    assert decide.decide(20, 10, 1, 2, n=27, b_held=6, p_held=6, n_held=12)["rule"] == 3
    assert decide.decide(22, 21, 1, 2, n=27, b_held=7, p_held=12, n_held=12)["rule"] == 4
    assert not any("b_h" in line for line in decide.rule_lines(27, 12))


def test_rule_lines():
    assert decide.rule_lines(15, 0) == [decide.RULES[i] for i in range(1, 7)]
    lines = decide.rule_lines(27, 12)
    wanted = ["`b < 14`", "`b_h < 7`", "`p_h − b_h ≥ 3`", "`p − b ≥ 6`", "`b − p ≥ 6`", "`|b − p| ≤ 5`"]
    positions = [next(i for i, line in enumerate(lines) if w in line) for w in wanted]
    assert positions == sorted(positions) and len(lines) == 8
    assert "`|b − p| ≤ 5` and `cb < cp`" in lines[5] and "`|b − p| ≤ 5` and `cp < cb`" in lines[6]
    assert decide.decide(14, 9, 1, 2, n=27)["text"] == lines_without_held(27)[3]


def lines_without_held(n):
    return decide.rule_lines(n, 0)


# --- 14. the report ---------------------------------------------------------------------------------------------------------

ROUND2_TASKS = ("T1", "T2", "T3", "T4", "T5", "H1", "H2", "H3", "H4")


def synthetic(arm, done_of, cost=0.10, skip=None, cause_of=None):
    """27 counted lines (every task x 3 runs). done_of(task, run) says whether the run completed."""
    lines = []
    for run in (1, 2, 3):
        for task in ROUND2_TASKS:
            if (task, run) == skip:
                continue
            good = done_of(task, run)
            cause = "ok" if good else (cause_of(task, run) if cause_of else "below-threshold")
            lines.append({"arm": arm, "task": task, "run": run, "attempt": 1, "counted": True,
                          "outcome": "completed" if good else ("unanswered" if cause == "unanswered-question" else "incomplete"),
                          "cause": cause, "cost_usd": cost,
                          "tokens": {"input": 10, "output": 1, "cache_read": 0, "cache_write": 0, "unknown_responses": 0},
                          "wall_ms": 1000, "stub": False, "interruptions": {"plan": 1}, "predicted_interruptions": 3,
                          "turns": 2 if arm == "P" else None,
                          "pick": {"ids": [], "accurate": True, "skills_match": task != "T5", "repaired": task == "T2",
                                   "hidden": {"brand": "unmet-row"} if task == "T4" else {},
                                   "documents": ["docs/brand/identity.md"] if task == "T1" else []} if arm == "B"
                          else {"ids": [], "accurate": None},
                          "skills_loaded": ["a", "b"] if arm == "P" and task == "H1" else ([] if arm == "P" else None),
                          "nodes": None, "changeset_blocked": False, "release_started": False, "date": "2026-12-23",
                          "commit": "a" * 40, "model": "claude-haiku-5-5", "adapter": "claude-code", "grader": "claude-sonnet-5-5",
                          "measurement_version": 12})
    return lines


@pytest.fixture
def round2_report(monkeypatch):
    monkeypatch.setattr(report, "TASKS", ROUND2_TASKS)


def test_the_report_computes_the_scaled_rule(round2_report):
    b = synthetic("B", lambda t, r: t != "T4")                   # 24 of 27
    p = synthetic("P", lambda t, r: t[0] == "T" and t != "T4")   # 12 of 27, no held-out run
    text = report.render(b + p, [])
    assert "Decision: rule 3, answer **b-ahead**" in text and "b = 24, p = 12" in text and "Held-out: b_h = 12, p_h = 0 of 12" in text
    assert "`b < 14`" in text and "`b_h < 7`" in text and "`p_h − b_h ≥ 3`" in text and "`|b − p| ≤ 5`" in text
    # 26 lines: not computed, and the message names 27
    assert "Decision: not computed (B has 26 counted runs, P has 27; 27 each are needed)" in report.render(
        synthetic("B", lambda t, r: True, skip=("H4", 3)) + synthetic("P", lambda t, r: True), [])


def test_the_held_out_rule_reads_the_held_out_runs(round2_report, monkeypatch):
    seen = {}
    real = decide.decide

    def spy(*args, **kw):
        seen.update(kw, args=args)
        return real(*args, **kw)

    monkeypatch.setattr(report.decide, "decide", spy)
    # B completes 7 of the 12 held-out runs, P all 12; both complete the 15 original runs but 8 for P
    b = synthetic("B", lambda t, r: t[0] == "T" or (t, r) in {("H1", 1), ("H1", 2), ("H1", 3), ("H2", 1), ("H2", 2), ("H2", 3), ("H3", 1)})
    p = synthetic("P", lambda t, r: t[0] == "H" or (t in ("T1", "T2") and r in (1, 2)) or (t == "T3" and r == 1))
    text = report.render(b + p, [])
    assert seen["n"] == 27 and seen["n_held"] == 12 and seen["b_held"] == 7 and seen["p_held"] == 12
    assert "Decision: rule 1c, answer **report**" in text


def test_the_report_splits_original_and_held_out(round2_report):
    cause = lambda t, r: "unanswered-question" if (t, r) in {("T2", 1), ("H3", 2)} else "below-threshold"  # noqa: E731
    b = synthetic("B", lambda t, r: t in ("T1", "H1"), cause_of=cause)
    p = synthetic("P", lambda t, r: t in ("T1", "T2", "H2"), cause_of=cause)
    text = report.render(b + p, [])
    for arm_title in ("B, the compiled process", "P, the same skills with the model choosing"):
        assert f"#### {arm_title}: original tasks (T*)" in text and f"#### {arm_title}: held-out tasks (H*)" in text
    # the sub-tables sum to the arm's totals (runs, completed, cost, causes)
    whole, orig, held = (report.arm_summary(x) for x in (b, [x for x in b if x["task"][0] == "T"], [x for x in b if x["task"][0] == "H"]))
    assert orig["runs"] + held["runs"] == whole["runs"] == 27 and orig["completed"] + held["completed"] == whole["completed"]
    assert round(orig["cost_usd"] + held["cost_usd"], 4) == whole["cost_usd"]
    assert orig["causes"]["unanswered-question"] == 1 and held["causes"]["unanswered-question"] == 1
    assert text.count("- unanswered-question: ") >= 6                       # per arm, and per sub-table of each arm
    assert "- unanswered-question: 2" in text and "- unanswered-question: 1" in text
    # B: accurate, skills_match, repaired, hidden presets and documents; P: skills loaded per task
    assert "Skills match: 24 of 27" in text and "Repaired: 3 of 27" in text
    assert "T4: hidden presets: brand: unmet-row" in text and "T1: hidden presets: none; documents shown: docs/brand/identity.md" in text
    assert "H1: 3 of 3 runs loaded a skill; skills: a, b" in text and "T1: 0 of 3 runs loaded a skill; skills: none" in text


# --- 15. no real run without the rule, 16. the frozen driver ------------------------------------------------------------------

def test_a_real_run_needs_the_committed_rule(pilot, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(drive, "RULE_PATH", str(tmp_path / "absent" / "RULE.md"))
    monkeypatch.setattr(drive.lab, "credential_missing", lambda model=None: pytest.fail("a credential was looked at"))
    monkeypatch.setattr(drive.ops_core, "Keys", lambda: pytest.fail("a key was looked at"))
    message = "Error: round-2/RULE.md is not committed: the rule is fixed before a real run (tasks/R2-R.md)"
    assert drive.main(["--out", str(tmp_path / "o"), "--arms", "B"]) == 2
    assert message in capsys.readouterr().err
    assert drive.main(["--preflight"]) == 2
    assert message in capsys.readouterr().err
    assert not (tmp_path / "o").exists()
    # the stub run does not need it
    assert drive.main(["--stub", "--tasks", "T1", "--runs", "1", "--arms", "P", "--jobs", "1", "--out", str(tmp_path / "s")]) in (0, 4, 5)
    assert "RULE.md is not committed" not in capsys.readouterr().err


def planted_repo(monkeypatch, tmp_path):
    repo = tmp_path / "checkout"
    here = repo / "evals" / "pilots" / "path-b"
    round_ = here / "round-2"
    (round_ / "tasks" / "H1").mkdir(parents=True)
    for name in drive.FROZEN_ROUND:
        (round_ / name).write_text(name + " v1\n", encoding="utf-8")
    for name in drive.FROZEN_DRIVER:
        (here / name).write_text(name + " v1\n", encoding="utf-8")
    (round_ / "tasks" / "H1" / "task.json").write_text("{}\n", encoding="utf-8")
    drive.init_repo(str(repo))
    monkeypatch.setattr(drive, "ROOT", str(repo))
    monkeypatch.setattr(drive, "HERE", str(here))
    monkeypatch.setattr(drive, "ROUND", str(round_))
    return repo, here, round_, drive.git(str(repo), "rev-parse", "HEAD").stdout.strip()


def test_the_frozen_set_includes_the_driver(monkeypatch, tmp_path):
    assert drive.FROZEN_ROUND == ("compile.py", "preset_fixes.json", "RULE.md")
    assert drive.FROZEN_DRIVER == ("drive.py", "arms.py", "decide.py", "report.py")
    repo, here, round_, old = planted_repo(monkeypatch, tmp_path)
    assert drive.frozen_files_match(old) is True and drive.first_difference(old) is None
    for name in drive.FROZEN_DRIVER:
        (here / name).write_text("changed\n", encoding="utf-8")
        assert drive.frozen_files_match(old) is False, name
        assert drive.first_difference(old).endswith("/" + name)
        (here / name).write_text(name + " v1\n", encoding="utf-8")
    assert drive.frozen_files_match(old) is True
    (round_ / "tasks" / "H1" / "extra.json").write_text("{}\n", encoding="utf-8")
    assert drive.frozen_files_match(old) is False
    assert drive.frozen_files_match("0" * 40) is False and drive.first_difference("not a commit") == "<commit>"
    # the round-2 driver reads round 2's files and not round 1's
    text = (PILOT / "drive.py").read_text(encoding="utf-8")
    assert 'ROUND = os.path.join(HERE, "round-2")' in text and 'TASKS = os.path.join(ROUND, "tasks")' in text
    assert '"pilot_b_r2_compile"' in text


def test_the_refused_resume_names_the_first_file(monkeypatch, tmp_path):
    repo, here, round_, old = planted_repo(monkeypatch, tmp_path)
    (here / "decide.py").write_text("changed\n", encoding="utf-8")
    drive.git(str(repo), "add", "-A")
    drive.git(str(repo), "commit", "-q", "-m", "a driver change")
    new = drive.git(str(repo), "rev-parse", "HEAD").stdout.strip()
    monkeypatch.setattr(drive, "run_facts", lambda: {**FACTS, "commit": new})
    out = tmp_path / "made"
    (out / "lines").mkdir(parents=True)
    line = {"arm": "B", "task": "H1", "run": 1, "attempt": 1, "commit": old, "model": drive.MODEL, "stub": True, "counted": True,
            "outcome": "completed", "cause": "ok", "cost_usd": 0.0}
    (out / "lines" / "B-H1-r1-a1.json").write_text(json.dumps(line), encoding="utf-8")
    args = type("A", (), {"arms": ["B"]})()
    with pytest.raises(drive.Refusal, match=r"decide\.py"):
        drive.resume_check(str(out), args, True)


def test_the_constants_and_the_help():
    assert math.isfinite(drive.DEFAULT_MAX_USD) and drive.PICK_ONLY_CALL_USD == 0.05 and drive.DEFAULT_MAX_USD == 1.00
    run = subprocess.run([sys.executable, str(PILOT / "drive.py"), "--help"], capture_output=True, text=True)
    assert run.returncode == 0 and "--pick-only" in run.stdout and "round 2" in run.stdout


# --- the review of R2-D (REVIEW-R2D) ------------------------------------------------------------------------------------------

OFFER_ENTRY = {"match": r"(?i)brand documents", "answer": "Yes, update them too.", "example": ROUND1_OFFERS[1]}


def test_b_answers_an_offer_that_is_the_only_asked_line(pilot, monkeypatch, tmp_path):
    """m1: an unclassified review whose only asked line is a closing offer is answered in B, and is released without OFFERS_ASK."""
    run, fake = run_loop(pilot, monkeypatch, tmp_path, [OFFER_ENTRY], body=ROUND1_OFFERS[1])
    assert fake.calls == [("answer", 7, "Yes, update them too.")] and run.interruptions["question"] == 1
    monkeypatch.setattr(drive, "OFFERS_ASK", False)
    run, fake = run_loop(pilot, monkeypatch, tmp_path, [OFFER_ENTRY], body=ROUND1_OFFERS[1])
    assert fake.calls == [("release", 7)] and run.interruptions["question"] == 0


def test_p_continues_after_an_offer_that_is_the_only_asked_line(pilot, monkeypatch):
    """m1: an unclassified P turn that ends on an offer gets a second turn, and does not without OFFERS_ASK."""
    offer = "Tell me if you want me to do that."
    questions = [{"match": "(?i)want me to do that", "answer": "Yes, do that.", "example": offer}]
    monkeypatch.setattr(drive.ArmRun, "classify_turn", lambda self, r: "unclassified")
    make_task(pilot["root"], questions=questions)
    pilot["stubs"](drive.Stub(drive.load_task("T1")))
    line = drive.run_one("P", "T1", 1, 1, pilot["out"], stub=True)
    assert line["turns"] == 2 and line["interruptions"]["question"] == 1
    monkeypatch.setattr(drive, "OFFERS_ASK", False)
    pilot["stubs"](drive.Stub(drive.load_task("T1")))
    line = drive.run_one("P", "T1", 2, 1, pilot["out"], stub=True)
    assert line["turns"] == 1 and line["interruptions"]["question"] == 0


def test_p_records_an_unclassified_ask_nobody_answered(pilot, monkeypatch):
    """m2: as B does, P puts the asks of an unanswered unclassified turn in questions.jsonl."""
    monkeypatch.setattr(drive.ArmRun, "classify_turn", lambda self, r: "unclassified")
    make_task(pilot["root"], questions=[{"match": "(?i)nothing fits", "answer": "x", "example": "Which exact shade should I use?"}])
    pilot["stubs"](drive.Stub(drive.load_task("T1")))
    line = drive.run_one("P", "T1", 1, 1, pilot["out"], stub=True)
    assert line["turns"] == 1
    asked = [json.loads(x) for x in (Path(pilot["out"]) / "questions" / "P-T1-r1-a1.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(asked) == 1 and asked[0]["answered"] is False and asked[0]["asked"] == ["Which exact shade should I use?"]


def test_git_status_tokens_never_take_part_in_the_match():
    """m5: a real question after a ?? token is matched on its own text; the known limit is that a line of only ?? tokens is no question."""
    key = {"questions": [{"match": "(?i)shade", "answer": "Use #2F5D3A.", "example": "x"}]}
    line = "?? docs/design/palette-shade.md Which colour do you want?"
    assert drive.matched_text(line).strip() == "Which colour do you want"
    assert drive.answer_for(key, [line])[0] is None                  # the file name held the key's word; it no longer counts
    assert drive.answer_for(key, ["?? docs/x.md Which shade do you want?"])[0] == "Use #2F5D3A."
    assert drive.asked_lines("?? docs/x.md\n?? docs/y.md") == []
    assert drive.asked_lines("Is this right??") == []                # the documented limit


def overrunning(monkeypatch, cost, reservation=0.05):
    monkeypatch.setattr(drive, "PICK_ONLY_CALL_USD", reservation)
    monkeypatch.setattr(drive.Tally, "guard_cost", lambda self: cost)


def test_a_call_that_overruns_stops_every_later_call(pick_only, monkeypatch, tmp_path, capsys):
    """M1: a call that costs more than it reserved marks an overrun; no call starts after it, and the total passes the cap by no more
    than the calls already in flight."""
    overrunning(monkeypatch, 0.09)
    out = tmp_path / "overrun"
    made, lock = [], threading.Lock()
    real = drive.Stub.pick_call

    def slow(self, prompt, dest, model=drive.MODEL, max_cost=None):
        with lock:
            made.append(time.monotonic())
        time.sleep(0.3)
        return real(self, prompt, dest, model, max_cost)

    monkeypatch.setattr(drive.Stub, "pick_call", slow)
    assert drive.main(["--pick-only", "--stub", "--tasks", "T1", "--runs", "6", "--jobs", "3", "--max-usd", "1.00", "--out", str(out)]) == 4
    assert len(made) == 3                                  # the three in flight; the other three picks never started a call
    data = json.loads((out / "picks" / "spent.json").read_text(encoding="utf-8"))
    assert data["overrun"] is True and data["reserved"] == 0 and data["spent"] == 0.27
    assert data["spent"] <= 1.00 + 3 * (0.09 - 0.05) + 1e-9
    assert "no further call was started (0.27 USD spent)" in capsys.readouterr().err
    # one job: the first overrun is the only call
    out2 = tmp_path / "overrun-1"
    made.clear()
    assert drive.main(["--pick-only", "--stub", "--tasks", "T1", "--runs", "4", "--jobs", "1", "--out", str(out2)]) == 4
    assert len(made) == 1


def test_an_overrun_on_the_last_call_still_ends_with_the_cap_exit(pick_only, monkeypatch, tmp_path, capsys):
    overrunning(monkeypatch, 0.30, reservation=0.05)
    out = tmp_path / "late"
    assert drive.main(["--pick-only", "--stub", "--tasks", "T1", "--runs", "1", "--max-usd", "0.20", "--out", str(out)]) == 4
    assert "no further call was started (0.30 USD spent)" in capsys.readouterr().err


def test_the_ledger_refuses_after_an_overrun(tmp_path):
    ledger = drive.SpendLedger(str(tmp_path), 100.0)
    assert ledger.reserve(0.05) and ledger.reserve(0.05)
    ledger.settle(0.05, 0.05)
    assert ledger.snapshot() == {"spent": 0.05, "reserved": 0.05}
    ledger.settle(0.05, 0.09)
    assert ledger.snapshot() == {"spent": 0.14, "reserved": 0.0, "overrun": True}
    assert ledger.reserve(0.05) is False


def test_an_unexpected_error_cancels_the_queued_picks(pick_only, monkeypatch, tmp_path, capsys):
    made = []

    def boom(self, prompt, dest, model=drive.MODEL, max_cost=None):
        made.append(dest)
        raise RuntimeError("the adapter wrapper broke")

    monkeypatch.setattr(drive.Stub, "pick_call", boom)
    assert drive.main(["--pick-only", "--stub", "--tasks", "T1", "--runs", "5", "--jobs", "1", "--out", str(tmp_path / "o")]) == 4
    assert len(made) == 1
    err = capsys.readouterr().err
    assert "a pick-only job failed" in err and "the adapter wrapper broke" in err


def test_an_overrun_under_the_cap_has_its_own_message_and_exit(pick_only, monkeypatch, tmp_path, capsys):
    """n1: one call over its reservation, total far under the cap: exit 4 and the overrun message, not the cap message."""
    overrunning(monkeypatch, 0.09)
    assert drive.main(["--pick-only", "--stub", "--tasks", "T1", "--runs", "1", "--jobs", "1", "--out", str(tmp_path / "o")]) == 4
    err = capsys.readouterr().err
    assert "a pick call cost more than its 0.05 USD cap; no further call was started (0.09 USD spent)" in err
    assert "spend cap" not in err


def test_the_cap_message_is_only_for_a_cap_that_is_reached(pick_only, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(drive, "PICK_ONLY_CALL_USD", 0.40)
    monkeypatch.setattr(drive.Tally, "guard_cost", lambda self: 0.40)
    assert drive.main(["--pick-only", "--stub", "--tasks", "T1", "--runs", "4", "--jobs", "1", "--max-usd", "1.00",
                       "--out", str(tmp_path / "o")]) == 4
    err = capsys.readouterr().err
    assert "pick-only spend cap of 1.00 USD is reached (0.80 USD spent)" in err and "cost more than" not in err


def test_spent_before_starts_the_ledger(pick_only, monkeypatch, tmp_path, capsys):
    """n2: an earlier run's spend counts toward --max-usd; a bad value is refused."""
    monkeypatch.setattr(drive, "PICK_ONLY_CALL_USD", 0.40)
    monkeypatch.setattr(drive.Tally, "guard_cost", lambda self: 0.40)
    out = tmp_path / "again"
    assert drive.main(["--pick-only", "--stub", "--tasks", "T1", "--runs", "4", "--jobs", "1", "--max-usd", "1.00",
                       "--spent-before", "0.50", "--out", str(out)]) == 4
    assert json.loads((out / "picks" / "spent.json").read_text(encoding="utf-8")) == {"spent": 0.9, "reserved": 0.0}
    for bad in ("-0.1", "1.5", "nan", "inf"):
        assert drive.main(["--pick-only", "--stub", "--tasks", "T1", "--max-usd", "1.00", "--spent-before", bad,
                           "--out", str(tmp_path / ("bad" + bad))]) == 2
