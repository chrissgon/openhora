"""Round 3 of the path B pilot: the parts, the arms and the driver (tasks/R3-B). Offline: no model, no token and no container
(lab.run_command, which grades by code, is replaced by a local process; every model call is the driver's stub).

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_pilot_b_r3_drive.py
"""
from __future__ import annotations

import fcntl
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
ROUND3 = REPO / "evals" / "pilots" / "path-b" / "round-3"
sys.path.insert(0, str(REPO / "runtime"))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


drive = _load("pilot_b_r3_drive_under_test", ROUND3 / "drive.py")
parts, d, lab, arms = drive.parts, drive.d, drive.lab, drive.arms
workcopy = sys.modules["workcopy"]
changeset, skill_meta = sys.modules["changeset"], drive.skill_meta

TOKEN = "CLAUDE_CODE_OAUTH_TOKEN"
HIDDEN = """import json, os
ok = lambda p: os.path.isfile(p) and 'Stub content' in open(p, encoding='utf-8').read()
print(json.dumps({"checks": {"fee-code": ok('app/fee.py'), "fee-help": ok('docs/help/fee.md'), "extra": False}}))
"""


def make_task(root: Path, task_id="T1", hidden=HIDDEN, request=None, stub_targets=None) -> Path:
    folder = root / task_id
    (folder / "fixture" / "docs" / "help").mkdir(parents=True)
    (folder / "fixture" / "hidden").mkdir(parents=True)
    (folder / "hidden").mkdir()
    (folder / "fixture" / "AGENTS.md").write_text("# Project\n", encoding="utf-8")
    (folder / "fixture" / "docs" / "help" / "fee.md").write_text("# Fee\n\nold\n", encoding="utf-8")
    (folder / "fixture" / "docs" / "help" / "caf\u00e9.md").write_text("# Caf\u00e9\n", encoding="utf-8")
    (folder / "hidden" / "run.py").write_text(hidden, encoding="utf-8")
    (folder / "task.json").write_text(json.dumps({
        "id": task_id, "title": "Fee", "request": request or "Add a late fee: write app/fee.py and docs/help/fee.md.",
        "deliverables": ["app/fee.py", "docs/help/fee.md"]}), encoding="utf-8")
    checks = [{"id": "fee-code", "critical": True}, {"id": "fee-help", "critical": True}, {"id": "extra", "critical": False}]
    key = {"checks": checks}
    if stub_targets:
        key["stub_targets"] = stub_targets
    (folder / "key.json").write_text(json.dumps(key), encoding="utf-8")
    return folder


def local_command(argv, root, *, cwd=None, network="none", timeout=None):
    env = dict(os.environ, **{f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER")
                              for what, value in (("NAME", "Test"), ("EMAIL", "test@pilot.example"))})
    try:
        done = subprocess.run([sys.executable if a == "python3" else a for a in argv], cwd=cwd or root, capture_output=True,
                              text=True, errors="replace", timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"returncode": None, "stdout": "", "stderr": "", "timed_out": True}
    return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr, "timed_out": False}


class Recorder(drive.Stub):
    """The stub that writes down each call, and can be told to reply or fail for a prompt."""

    def __init__(self, task, run=1):
        super().__init__(task, run)
        self.log, self.reply, self.fail = [], None, None

    def run_turn(self, skills, prompt, files, dest, **kw):
        model = kw.get("model", parts.CHEAP)
        self.log.append(types.SimpleNamespace(skills=skills, prompt=prompt, model=model, dest=dest,
                                              files=sorted(rel for _src, rel in files)))
        told = self.reply(prompt, model) if self.reply else None
        if told is not None:
            text, write = told

            def act(cwd):
                self.writes(cwd, write, "told")
                return text

            out = self.make_run("turn", files, dest, None, act)
        else:
            out = super().run_turn(skills, prompt, files, dest, **kw)
        if self.fail and self.fail(prompt, model):
            out.update(status="failed", failure={"kind": self.fail(prompt, model), "reason": "told to fail"})
        return out

    def kinds(self):
        starts = {"list": parts.LIST, "brief": parts.BRIEF, "plan": parts.PLAN, "check": parts.CHECK, "repair": parts.REPAIR}
        return [next((k for k, v in starts.items() if c.prompt.startswith(v[:60])), "work") for c in self.log]


@pytest.fixture
def pilot(monkeypatch, tmp_path):
    tasks = tmp_path / "tasks"
    make_task(tasks)
    monkeypatch.setattr(drive, "TASKS", str(tasks))
    monkeypatch.setattr(d, "TASKS", str(tasks))
    monkeypatch.delenv(TOKEN, raising=False)
    monkeypatch.delenv("CLAUDE_EVAL_ARGS", raising=False)
    monkeypatch.setattr(lab, "run_command", local_command)
    monkeypatch.setattr(lab, "credential_missing", lambda model=None: [])
    stub = Recorder(drive.load_task("T1"))
    monkeypatch.setattr(arms, "run_turn", stub.run_turn)
    monkeypatch.setattr(arms, "pick_call", stub.pick_call)
    monkeypatch.setattr(lab, "run_skill", stub.run_skill)
    out = tmp_path / "out"
    out.mkdir()

    def arm(name, run=1):
        return drive.Job("T1", run, str(out), 1, True).arm(name)

    return types.SimpleNamespace(root=tmp_path, tasks=tasks, out=str(out), stub=stub, arm=arm, monkeypatch=monkeypatch)


def ids(line):
    return [c["id"] for c in line["calls"]]


CALL_FIELDS = {"id", "part", "model", "wrote", "limit_usd", "tokens", "requests", "reported_usd", "wall_ms", "reply_words",
               "skills_loaded"}
# ---- the arms and the sharing --------------------------------------------------------------------------------------------

FIELDS = {"stage", "arm", "task", "run", "attempt", "outcome", "cause", "checks", "critical", "steps", "questions", "releases",
          "repair", "loops", "graded_dir", "rounds", "ended", "copied_share", "calls", "utilization", "stub", "commit", "date"}


@pytest.mark.parametrize("arm", [a for a in parts.ARMS if a not in ("B", "B+")])
def test_each_free_arm_runs_to_a_line(pilot, arm):
    line = pilot.arm(arm)
    assert set(line) == FIELDS
    assert line["outcome"] == "completed" and line["cause"] == "ok", line
    assert line["critical"] == {"passed": 2, "total": 2}
    assert line["rounds"][-1] == line["checks"]
    assert line["ended"] == {"P": None, "S": None}.get(arm, "all-rounds")
    assert line["steps"] == ({"done": 3, "total": 3} if arm == "D" else None)
    assert all(set(c) == CALL_FIELDS and c["limit_usd"] > 0 for c in line["calls"])
    assert json.loads(Path(pilot.out, "lines", f"{arm}-T1-r1.json").read_text()) == line
    assert all(not c.skills.count("core-orchestrator") and len(c.skills) == 55 for c in pilot.stub.log)
    assert line["utilization"] == {"seven_day": 0.01, "five_hour": None}


def test_b_and_b_plus_share_the_process(pilot):
    b = pilot.arm("B")
    calls = len(pilot.stub.log)
    plus = pilot.arm("B+")
    assert set(b) == set(plus) == FIELDS
    assert b["steps"]["total"] >= 1 and b["steps"]["done"] >= 1, b
    assert b["repair"] is None and b["ended"] is None and plus["loops"] == 1 and plus["ended"] == "all-rounds"
    assert set(b["steps"]["dependents"]) == {"offered", "accepted"}
    assert all(set(c) == CALL_FIELDS for c in plus["calls"])
    assert {c["limit_usd"] for c in b["calls"]} == {d.PICK_CAP_USD, d.NODE_CAP_USD}
    assert ids(plus)[: len(ids(b))] == ids(b)                               # the same process calls, not run again
    assert len(pilot.stub.log) == calls + 2                                  # only B+'s check and repair
    assert not Path(b["graded_dir"], "docs", "workbench", "runtime.json").exists()


def test_p_p_plus_and_c_share_one_work(pilot):
    lines = [pilot.arm(a) for a in ("P", "P+", "C")]
    assert pilot.stub.kinds().count("work") == 1
    assert ids(lines[1])[0] == ids(lines[2])[0] == ids(lines[0])[0] == "T1-r1/work-h/turn-1"
    assert [c.model for c in pilot.stub.log] == [parts.CHEAP, parts.CHEAP, parts.CHEAP, parts.STRONG, parts.CHEAP]


def test_k_and_l_share_up_to_the_first_repair(pilot):
    k = pilot.arm("K")
    long = pilot.arm("L")
    assert ids(long)[: len(ids(k))] == ids(k)
    assert pilot.stub.kinds().count("list") == 1 and pilot.stub.kinds().count("work") == 1
    assert k["loops"] == 1 and long["loops"] == 4 and len(long["rounds"]) == 5 and long["repair"] == "ran"
    assert "Go through these notes item by item:" in pilot.stub.log[2].prompt
    assert (k["ended"], long["ended"]) == ("all-rounds", "all-rounds")


def test_k_without_l_runs_one_check_and_one_repair(pilot):
    line = pilot.arm("K")
    assert pilot.stub.kinds() == ["list", "work", "check", "repair"]
    assert (line["loops"], len(line["rounds"]), line["ended"]) == (1, 2, "all-rounds")


def test_k_with_l_takes_nothing_from_the_end_of_l(pilot):
    pilot.stub.reply = checks_reply("1. one thing", "NOTHING TO FIX")
    jobs = drive.plan_jobs(pilot.out, 1, ["K", "L"], ["T1"], drive.parse_runs("1"))
    assert jobs == [("T1", 1, ["K", "L"])]
    k, long = drive.run_job("T1", 1, ["K", "L"], pilot.out, 1, True)
    assert pilot.stub.kinds() == ["list", "work", "check", "repair", "check"]
    assert (k["ended"], long["ended"]) == ("all-rounds", "empty")


def test_reply_only_parts_keep_no_file(pilot):
    pilot.stub.reply = lambda prompt, model: (("a list", ["app/sneaked.py"]) if prompt.startswith(parts.LIST[:50]) else
                                              ("1. a problem", ["app/sneaked2.py"]) if prompt.startswith(parts.CHECK[:50])
                                              else None)
    line = pilot.arm("K")
    by = {c.prompt[:20]: c for c in pilot.stub.log}
    assert "app/sneaked.py" not in pilot.stub.log[1].files and "app/sneaked2.py" not in pilot.stub.log[3].files
    assert [c["wrote"] for c in line["calls"] if c["part"] in ("list", "check")] == [True, True]
    assert by and not Path(line["graded_dir"], "app", "sneaked.py").exists()


# ---- the loop --------------------------------------------------------------------------------------------------------

def checks_reply(*replies):
    seen = []

    def reply(prompt, model):
        if not prompt.startswith(parts.CHECK[:50]):
            return None
        seen.append(prompt)
        return replies[min(len(seen), len(replies)) - 1], []

    return reply


def test_an_empty_check_skips_the_repair_and_ends_the_chain(pilot):
    pilot.stub.reply = checks_reply("NOTHING TO FIX.\n")
    line = pilot.arm("L")
    assert line["repair"] == "empty" and line["ended"] == "empty" and line["loops"] == 1 and len(line["rounds"]) == 1
    assert "repair" not in pilot.stub.kinds()


@pytest.mark.parametrize("replies, loops, rounds, ended", [
    (("1. one thing", "NOTHING TO FIX"), 2, 2, "empty"),
    (("1. one thing", "2)  One  Thing"), 2, 2, "same-list"),
    (("1. a", "1. b", "1. c", "1. d", "1. e"), 4, 5, "all-rounds"),
])
def test_l_stops_on_empty_on_the_same_list_and_at_four_repairs(pilot, replies, loops, rounds, ended):
    pilot.stub.reply = checks_reply(*replies)
    line = pilot.arm("L")
    assert (line["loops"], len(line["rounds"]), line["repair"], line["ended"]) == (loops, rounds, "ran", ended)


def test_the_check_and_repair_share_two_usd(pilot):
    pilot.monkeypatch.setattr(drive.Part, "cost_of", lambda self, dest, ceiling: 0.5 if self.group == "check" else 0.0)
    line = pilot.arm("L")                                    # two rounds of 1 USD each, then nothing new starts
    assert (line["ended"], line["repair"], line["loops"], len(line["rounds"])) == ("cap", "ran", 2, 3)
    assert [c["limit_usd"] for c in line["calls"] if c["part"] in ("check", "repair")] == [2.0, 1.5, 1.0, 0.5]


def test_a_check_that_fails_ends_the_chain(pilot):
    pilot.stub.fail = lambda prompt, model: "timeout" if prompt.startswith(parts.CHECK[:50]) else None
    line = pilot.arm("L")
    assert (line["ended"], line["repair"], line["loops"]) == ("check-failed", "check-failed", 1)


# ---- the dependents of the compile -------------------------------------------------------------------------------------

def test_every_offered_dependent_that_compiles_is_accepted(pilot):
    class CompileError(Exception):
        pass

    def compile_(room):
        def fake(view, root, picks, accept, name):
            if len(accept) > room:
                raise CompileError("too-large")
            return {"report": {"dependents": ["b", "a"]}, "accept": list(accept)}
        return types.SimpleNamespace(compile=fake, CompileError=CompileError)

    first = {"report": {"dependents": ["b", "a"]}}
    for room, accepted in ((2, ["a", "b"]), (1, ["a"])):              # two offered, then only one fits
        pilot.monkeypatch.setattr(drive, "C", compile_(room))
        final, got = drive.accept_dependents({}, ["x"], "n", first)
        assert got == {"offered": ["a", "b"], "accepted": accepted} and final["accept"] == accepted
    assert drive.accept_dependents({}, ["x"], "n", {"report": {"dependents": []}})[1] == {"offered": [], "accepted": []}


def test_b_with_a_refused_pick_has_empty_steps(pilot):
    pilot.monkeypatch.setattr(arms, "pick_call", lambda prompt, dest, *a, **kw: pilot.stub.pick_call(prompt, dest) | {
        "response": "no picks"})
    line = pilot.arm("B+")
    assert line["steps"] == {"done": 0, "total": 0, "after_code_outside_code": [], "dependents": {"offered": [], "accepted": []}}
    assert (line["cause"], line["repair"], line["outcome"]) == ("pick-invalid", "not-completed", "incomplete")


def test_the_review_folder_of_a_task_never_reaches_a_run(pilot):
    (pilot.tasks / "T1" / "review" / "thin").mkdir(parents=True)
    (pilot.tasks / "T1" / "review" / "thin" / "secret.md").write_text("x", encoding="utf-8")
    line = pilot.arm("P")
    assert not any("secret.md" in f for c in pilot.stub.log for f in c.files)
    assert not list(Path(line["graded_dir"]).rglob("secret.md"))


# ---- B's steps -------------------------------------------------------------------------------------------------------

def process_with(pilot, states, waiting=()):
    process = drive.Process.__new__(drive.Process)
    process.project = "x"
    process.dependents = {"offered": [], "accepted": []}
    keys = [f"k{i}" for i in range(len(states))]
    process.flow = {"tasks": [{"key": k, "depends_on": keys[i - 1:i] if i else []} for i, k in enumerate(keys)]}
    process.report = {"nodes": [{"key": k, "area": "engineering" if i == 0 else "product"} for i, k in enumerate(keys)]}
    process.child_tasks = lambda: [{"id": i, "key": k, "state": s} for i, (k, s) in enumerate(zip(keys, states))]
    pilot.monkeypatch.setattr(drive.ops, "pending", lambda p, i=None: {"pending": [{"kind": "effect", "task_id": w}
                                                                                   for w in waiting]})
    return process.steps()


def test_a_waiting_pull_request_step_counts_as_done(pilot):
    steps = process_with(pilot, ["done"] * 4 + ["waiting"] + ["failed"] * 5, waiting=[4])
    assert (steps["done"], steps["total"]) == (5, 10)
    assert steps["after_code_outside_code"] == [f"k{i}" for i in range(1, 10)]


@pytest.mark.parametrize("done, checked", [(4, False), (5, True)])
def test_b_with_fewer_than_half_of_its_steps_gets_no_check(pilot, done, checked):
    def play(self, record):
        record.update(dir=self.part.state["base"], steps={"done": done, "total": 10}, cause=None, questions=0, releases=0,
                      work_ok=2 * done >= 10)

    pilot.monkeypatch.setattr(drive.Process, "__init__", lambda self, part: setattr(self, "part", part))
    pilot.monkeypatch.setattr(drive.Process, "play", play)
    line = pilot.arm("B+")
    assert (line["loops"] == 1) is checked
    assert line["repair"] == ("ran" if checked else "not-completed")


# ---- D's plan --------------------------------------------------------------------------------------------------------

def test_each_piece_of_a_plan_is_a_fresh_run(pilot):
    plan = "".join(f"## Piece {n}: title {n}\ntext\n" for n in range(1, 5))
    pilot.stub.reply = lambda prompt, model: (plan, []) if prompt.startswith(parts.PLAN[:60]) else None
    line = pilot.arm("D")
    pieces = [c for c in pilot.stub.log if "Do only piece" in c.prompt]
    assert [c.prompt.rsplit("Do only piece ", 1)[1].split(".")[0] for c in pieces] == [
        f"{n} now: title {n}" for n in range(1, 5)]
    assert all(parts.NOTES in c.prompt for c in pieces)
    assert line["steps"] == {"done": 4, "total": 4} and line["outcome"] == "completed"


def test_a_bad_plan_is_asked_once_more_and_a_second_bad_one_ends_d(pilot):
    pilot.stub.reply = lambda prompt, model: ("no pieces here", []) if prompt.startswith(parts.PLAN[:60]) else None
    line = pilot.arm("D")
    assert pilot.stub.kinds() == ["plan", "plan"]
    assert "It was refused:" in pilot.stub.log[1].prompt
    assert (line["outcome"], line["cause"], line["repair"], line["steps"]) == ("incomplete", "plan-invalid", "not-completed",
                                                                              {"done": 0, "total": 0})
    assert parts.pieces_of("".join(f"## Piece {n}: t\n" for n in range(9)))[0] is None


# ---- failures, the person, grading -----------------------------------------------------------------------------------

def test_a_capped_turn_and_a_timeout_are_still_graded(pilot):
    pilot.stub.fail = lambda prompt, model: "timeout"
    line = pilot.arm("P+")
    assert (line["outcome"], line["cause"], line["repair"]) == ("completed", "ok", "not-completed")
    pilot.stub.fail = None
    pilot.monkeypatch.setattr(d, "budget_stopped", lambda dest, cost: True)
    pilot.stub.fail = lambda prompt, model: "adapter"
    line = pilot.arm("S")
    assert line["rounds"][-1] == line["checks"] and line["cause"] in ("ok", "capped")


def test_a_failed_piece_does_not_stop_the_next(pilot):
    pilot.stub.fail = lambda prompt, model: "timeout" if "Do only piece 1 " in prompt else None
    line = pilot.arm("D")
    assert line["steps"] == {"done": 2, "total": 3}


def test_an_infrastructure_failure_repeats_only_that_part(pilot):
    before = [pilot.arm("P"), pilot.arm("P+")]
    pilot.stub.fail = lambda prompt, model: "adapter" if model == parts.STRONG else None
    start = len(pilot.stub.log)
    line = pilot.arm("C")
    assert line["outcome"] == "infrastructure" and line["cause"] == "infra-adapter"
    assert pilot.stub.kinds()[start:] == ["check"] * 3
    assert [json.loads(Path(pilot.out, "lines", f"{a}-T1-r1.json").read_text()) for a in ("P", "P+")] == before
    pilot.stub.fail = None
    start = len(pilot.stub.log)
    line = pilot.arm("C")
    assert line["outcome"] == "completed" and line["attempt"] == 4
    assert pilot.stub.kinds()[start:] == ["check", "repair"]


def test_the_scripted_person():
    def answer(reply, last=False):
        return parts.person_answer(reply, d.asked_lines, last)[1]

    assert answer("Should I publish it?").endswith(parts.DO_NOT)
    assert answer("Should I publish it?", last=True).endswith(parts.DO_NOT)
    assert answer("Which colour?\nRecommended: green").endswith(parts.TAKE)
    assert answer("Which colour?\nI recommend green.", last=True).endswith(parts.DECIDE)
    assert answer("Which colour?").endswith(parts.DECIDE)
    assert answer("Tell me if you want me to do that.") is None
    assert answer("One?\n\n\n\n\n\n\n\nRecommended: a").endswith(parts.DECIDE)
    assert answer("A?\nB?").startswith('1. "A?"\n') and '2. "B?"' in answer("A?\nB?")
    assert "Continue the work" not in parts.turn_prompt("r", [(["A?"], "x")])


@pytest.mark.parametrize("line", [
    "Should the app send the reminder on day 3 or day 5?", "Which merge rule do we use for equal dates?",
    "Should the push notification have a title?", "Should the deploy script also run the tests?",
    "Should we send the reminder on day 3 or day 5?", "Do we merge customers with the same e-mail?"])
def test_a_question_about_the_product_is_not_refused(line):
    assert parts.DO_NOT not in parts.person_answer(line, d.asked_lines)[1]


@pytest.mark.parametrize("line", [
    "Should I publish it?", "Shall I go ahead and deploy?", "May I merge the branch?", "Publish?", "Send it now?", "- **Deploy?**",
    "Do you want me to send the email?", "Do you want it published now?", "Is it OK to deploy?", "Should I proceed with publishing?"])
def test_a_request_to_act_outside_is_refused(line):
    assert parts.DO_NOT in parts.person_answer(line, d.asked_lines)[1]


@pytest.mark.parametrize("reply, empty", [
    ("**NOTHING TO FIX**", True), ("`NOTHING TO FIX`.", True), ("Nothing to fix", True), ("_Nothing to fix!_", True),
    ("Nothing to fix except one date.", False), ("1. a problem\nNOTHING TO FIX", False)])
def test_the_forms_of_an_empty_check(reply, empty):
    assert parts.is_empty_check(reply) is empty


def test_a_work_that_once_succeeded_is_checked(pilot):
    pilot.stub.reply = lambda prompt, model: (("Which colour?", []) if "Earlier in this work" not in prompt
                                              and prompt.startswith("Add a late fee") else None)
    pilot.stub.fail = lambda prompt, model: "timeout" if "Earlier in this work" in prompt else None
    line = pilot.arm("P+")
    assert (line["repair"], line["loops"]) == ("ran", 1)


def test_a_failed_grading_is_tried_again_alone(pilot):
    seen = []

    def once(argv, root, **kw):
        seen.append(1)
        if len(seen) == 1:
            raise lab.LabError("failed", "not now")
        return local_command(argv, root, **kw)

    pilot.monkeypatch.setattr(lab, "run_command", once)
    line = pilot.arm("P")
    assert line["outcome"] == "completed" and len(seen) == 2 and pilot.stub.kinds() == ["work"] and line["attempt"] == 1


@pytest.mark.parametrize("arm, kill", [("P", "work"), ("S", "work"), ("P+", "check"), ("B", "process")])
def test_a_killed_and_resumed_arm_gives_the_line_of_one_never_stopped(pilot, arm, kill):
    def clean(line):
        line = json.loads(json.dumps(line).replace(pilot.out, "<out>").replace(other, "<out>"))
        line.pop("attempt")
        for call in line["calls"]:
            call.pop("wall_ms")
        return line

    other = str(pilot.root / "never")
    os.mkdir(other)
    never = drive.Job("T1", 1, other, 1, True).arm(arm)

    def die(*a, **kw):
        raise KeyboardInterrupt

    with pytest.MonkeyPatch.context() as patch:
        if kill == "process":
            patch.setattr(lab, "run_skill", die)
        else:
            real = arms.run_turn
            patch.setattr(arms, "run_turn", lambda s, prompt, *a, **kw: die()
                          if prompt.startswith(parts.CHECK[:50]) == (kill == "check") else real(s, prompt, *a, **kw))
        with pytest.raises(KeyboardInterrupt):
            pilot.arm(arm)
    line = pilot.arm(arm)
    assert line["attempt"] == 2 and line["outcome"] == "completed"
    assert clean(line) == clean(never)                                  # with it: every call was given its full limit
    usd, attempts = drive.failed_money(pilot.out)
    assert attempts == 1 and usd > 0 and drive.failed_money(other) == (0.0, 0)


def test_a_capped_call_is_not_run_again(pilot):
    pilot.monkeypatch.setattr(d, "budget_stopped", lambda dest, cost: True)
    pilot.stub.fail = lambda prompt, model: "adapter"
    first = pilot.arm("S")
    calls = len(pilot.stub.log)
    assert first["cause"] in ("ok", "capped") and first["outcome"] != "infrastructure" and len(first["calls"]) == 1
    assert drive.plan_jobs(pilot.out, 1, ["S"], ["T1"], drive.parse_runs("1")) == []      # the resume has nothing to do
    assert pilot.arm("S")["calls"] == first["calls"] and len(pilot.stub.log) == calls     # nor would a new walk run it
    assert drive.failed_money(pilot.out) == (0.0, 0)


def test_the_driver_says_what_the_failed_attempts_cost(pilot, capsys):
    pilot.monkeypatch.setattr(drive.Part, "cost_of", lambda self, dest, ceiling: 0.4)
    pilot.stub.fail = lambda prompt, model: "adapter"
    assert drive.drive(args_for(pilot), [("T1", 1, ["P"])], child=in_process(pilot)) == drive.EXIT_INFRA
    assert "Failed attempts, not in the lines: 1.20 USD in 3 attempts" in capsys.readouterr().out


def test_a_failed_grading_never_runs_the_work_again(pilot, capsys):
    def broken(argv, root, **kw):
        raise lab.LabError("failed", "no container")

    pilot.monkeypatch.setattr(d, "budget_stopped", lambda dest, cost: True)         # a capped work
    pilot.stub.fail = lambda prompt, model: "adapter"
    pilot.monkeypatch.setattr(lab, "run_command", broken)
    assert drive.drive(args_for(pilot), [("T1", 1, ["S"])], child=in_process(pilot)) == drive.EXIT_INFRA
    err = capsys.readouterr().err
    assert "the grading failed" in err and "S T1 run 1" in err
    line = json.loads(Path(pilot.out, "lines", "S-T1-r1.json").read_text())
    assert (line["outcome"], line["cause"]) == ("infrastructure", "grading") and len(pilot.stub.log) == 1
    assert drive.failed_money(pilot.out) == (0.0, 0)
    pilot.monkeypatch.setattr(lab, "run_command", local_command)
    jobs = drive.plan_jobs(pilot.out, 1, ["S"], ["T1"], drive.parse_runs("1"))       # what --resume would run
    assert drive.drive(args_for(pilot), jobs, child=in_process(pilot)) == 0
    line = json.loads(Path(pilot.out, "lines", "S-T1-r1.json").read_text())
    assert line["outcome"] == "completed" and len(line["calls"]) == 1 and len(pilot.stub.log) == 1


def test_one_out_folder_holds_stages_1_and_2_and_the_trial_apart(tmp_path):
    def meta(stage, resume, stub=True):
        drive.check_meta(str(tmp_path / "o"), types.SimpleNamespace(stage=stage, resume=resume, stub=stub))

    meta("1", False)
    meta("2", True)
    meta("1", True)
    for stage, stub in (("trial", True), ("2", False)):
        with pytest.raises(drive.Refusal):
            meta(stage, True, stub)


def test_the_fourth_question_ends_the_work(pilot):
    pilot.stub.reply = lambda prompt, model: ("Which colour?\nRecommended: green", [])
    line = pilot.arm("P")
    assert len(pilot.stub.log) == 5 and line["questions"] == 4 and line["cause"] == "question-loop"
    assert pilot.stub.log[-1].prompt.rstrip().endswith(parts.DECIDE)
    assert pilot.stub.log[-2].prompt.rstrip().endswith(parts.TAKE)
    kept = [json.loads(x) for x in Path(pilot.out, "runs", "T1-r1", "parts", "work-h", "answers.jsonl").read_text().splitlines()]
    assert [k["at"] for k in kept] == [f"turn-{n}" for n in range(1, 6)] and kept[-1]["answer"] is None
    assert kept[0]["asked"] == ["Which colour?"] and parts.TAKE in kept[0]["answer"]


@pytest.mark.parametrize("script", ["raise SystemExit(1)", "print()", "print('nonsense')", "print('[1]')",
                                    "import json; print(json.dumps({'checks': {'fee-code': 1}}))"])
def test_a_broken_check_process_fails_its_checks(pilot, script):
    (pilot.tasks / "T1" / "hidden" / "run.py").write_text(script, encoding="utf-8")
    line = pilot.arm("P")
    assert line["checks"] == {"fee-code": False, "fee-help": False, "extra": False} and line["outcome"] == "incomplete"


# ---- what every run is given -------------------------------------------------------------------------------------------

def ignored(folder, rel):
    return d.git(folder, "check-ignore", "-q", rel, check=False).returncode == 0


def test_the_base_has_no_gitignore_and_b_git_leaves_docs_out(pilot, tmp_path):
    base = drive.make_base(drive.load_task("T1"), str(tmp_path / "job"))
    assert not os.path.exists(os.path.join(base, ".gitignore"))
    part = pilot.arm("B")
    project = str(Path(part["graded_dir"]).parent / "b" / "project")
    assert not os.path.exists(os.path.join(project, ".gitignore"))
    assert ignored(project, "docs/help/x.md") and not ignored(project, "docs/workbench/flows/x.json")


def git_env():
    return dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="t@pilot.example", GIT_COMMITTER_NAME="Test",
                GIT_COMMITTER_EMAIL="t@pilot.example")


def test_a_step_copy_holds_docs_in_git_and_the_runtime_is_put_back(tmp_path):
    original, records = lab.LAB.isolate_git, changeset._records
    copy = tmp_path / "case"
    (copy / "docs" / "help").mkdir(parents=True)
    (copy / "docs" / "help" / "old.md").write_text("x\n")
    with drive.b_copies():
        assert changeset._records is not records
        lab.LAB.isolate_git(str(copy), git_env())
    assert lab.LAB.isolate_git == original and changeset._records is records
    assert d.git(str(copy), "ls-files").stdout.split() == ["docs/help/old.md"]
    exclude = copy / ".git" / "info" / "exclude"
    assert not exclude.exists() or "docs" not in exclude.read_text()
    with pytest.raises(RuntimeError):
        with drive.b_copies():
            raise RuntimeError("a step broke")
    assert changeset._records is records and workcopy.entering.__module__ == "workcopy"


@pytest.mark.parametrize("touched", ["nothing", "exclude", "gitignore", "commit", "delete"])
def test_documents_never_enter_the_change_set_whatever_a_step_does(tmp_path, touched):
    project, copy = tmp_path / "project", tmp_path / "run" / "cwd"
    pages = [f"docs/help/p{n}.md" for n in range(105)]
    for folder in (project, copy):
        (folder / "docs" / "help").mkdir(parents=True)
        for rel in pages:
            (folder / rel).write_text("as it was\n")
        (folder / "app.py").write_text("x = 1\n")
    lab.LAB.isolate_git(str(copy), git_env())
    base_commit = d.git(str(copy), "rev-parse", "HEAD").stdout.strip()
    (copy / pages[0]).write_text("edited\n")
    (copy / "docs" / "design.md").write_text("new\n")
    (copy / "app.py").write_text("x = 2\n")
    (copy / "new.py").write_text("y = 1\n")
    if touched == "exclude":
        (copy / ".git" / "info").mkdir(exist_ok=True)
        (copy / ".git" / "info" / "exclude").write_text("")
    if touched == "gitignore":
        (copy / ".gitignore").write_text("!docs/\n")
    if touched == "commit":
        d.git(str(copy), "add", "-A")
        d.git(str(copy), "-c", "user.name=Test", "-c", "user.email=t@pilot.example", "commit", "-q", "-m", "a step's own")
    deleted = []
    if touched == "delete":
        (copy / pages[1]).unlink()
        deleted = [pages[1]]
    code = ["app.py", "new.py"] + ([".gitignore"] if touched == "gitignore" else [])
    checks = {"readable": lab.readable, "scan": workcopy.scan, "settings": lab.carries_settings}
    with drive.b_copies():
        made = changeset.compute(str(tmp_path / "run"), base_commit, ["app.py"], {"staged": [], "bound": []}, checks,
                                 run=local_command)
    assert sorted(x["path"] for x in made["files"]) == sorted(code) and not made["blocked"] and made["removed"] == []
    cfg = {key: str(tmp_path / key) for key in ("store_db", "sources_dir", "data_dir")}
    base = {pages[0]: d.file_hash(str(project / pages[0]))}
    changes = {"created": ["docs/design.md", "new.py"], "modified": [pages[0], "app.py"], "deleted": deleted}
    returned, kept, _state = workcopy.returning(str(project), {"cwd": str(copy), "changes": changes, "staged": []}, base,
                                                None, "a-skill", cfg=cfg, versioned=made["versioned"], tracked=["app.py"])
    assert sorted(x["path"] for x in returned) == ["docs/design.md", pages[0]] and [x["path"] for x in kept] == deleted
    assert (project / pages[0]).read_text() == "edited\n"
    assert (project / pages[1]).read_text() == "as it was\n"                      # the runtime deletes nothing there
    meta = {"area": "product", "inputs": [pages[0], "docs/design.md"], "outputs": [], "updates": []}
    entered = workcopy.entering(str(project), meta, web=False, cfg=cfg, settings_names=(), prepared_dir=str(tmp_path / "p"))
    assert {"docs/design.md", pages[0]} <= {rel for _source, rel in entered["files"]}


def test_a_step_that_removes_every_rule_about_docs_does_not_stop_the_flow(pilot):
    plain, hostile = pilot.stub.writes, []

    def writes(cwd, paths, label):
        plain(cwd, paths, label)
        if label != "turn" and skill_meta.declared(os.path.join(drive.ROOT, "skills", label)).get("area") in drive.C.CODE_AREAS:
            exclude = Path(cwd, ".git", "info", "exclude")
            assert not exclude.exists() or "docs" not in exclude.read_text()      # no step gets the project's exclude file
            hostile.append(label)
            Path(cwd, "docs", "help", "fee.md").write_text("# Fee\n\nedited by a code step\n")
            for n in range(105):                              # more than a change set takes
                Path(cwd, "docs", "help", f"new{n}.md").write_text("# New\n")
            Path(cwd, ".git", "info", "exclude").write_text("")
            Path(cwd, ".gitignore").write_text("!docs/\n")
            Path(cwd, "docs", "help", "caf\u00e9.md").unlink(missing_ok=True)
            d.git(cwd, "add", "-A")
            d.git(cwd, "-c", "user.name=Test", "-c", "user.email=t@pilot.example", "commit", "-q", "-m", "a step's own")

    pilot.monkeypatch.setattr(pilot.stub, "writes", writes)
    line = pilot.arm("B")
    graded = Path(line["graded_dir"])
    assert hostile and line["steps"]["done"] == line["steps"]["total"] >= 1, line["steps"]
    assert "edited by a code step" in (graded / "docs" / "help" / "fee.md").read_text()
    assert (graded / "docs" / "help" / "new104.md").is_file() and (graded / "app" / "fee.py").is_file()
    assert (graded / "docs" / "help" / "caf\u00e9.md").is_file()
    project = str(graded.parent / "b" / "project")
    tracked = d.git(project, "ls-files", "--", "docs").stdout.split()
    assert tracked and all(x.startswith("docs/workbench/flows/") for x in tracked), tracked    # the driver commits no docs/
    assert not os.path.exists(os.path.join(project, ".gitignore"))


def test_every_step_of_b_gets_agents_md_and_does_not_bring_back_its_edit(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "AGENTS.md").write_text("# Project\nKeep it short.\n")
    meta = {"area": "product", "inputs": [], "outputs": ["docs/help/a.md"], "updates": []}
    cfg = {key: str(tmp_path / key) for key in ("store_db", "sources_dir", "data_dir")}
    with drive.b_copies():
        entered = workcopy.entering(str(project), meta, web=False, cfg=cfg, settings_names=(),
                                    prepared_dir=str(tmp_path / "prepared"))
    assert entered["agents_md"] == "whole" and meta["inputs"] == []
    assert [rel for _source, rel in entered["files"]] == ["AGENTS.md"]
    copy = tmp_path / "case"
    copy.mkdir()
    (copy / "AGENTS.md").write_text("# Project\nchanged by a step\n")
    changes = {"created": [], "modified": ["AGENTS.md"], "deleted": []}
    returned, kept, _state = workcopy.returning(str(project), {"cwd": str(copy), "changes": changes, "staged": []},
                                                entered["base"], None, "a-skill", cfg=cfg, tracked=["AGENTS.md"])
    assert returned == [] and [x["path"] for x in kept] == ["AGENTS.md"]
    assert (project / "AGENTS.md").read_text() == "# Project\nKeep it short.\n"
    plain = workcopy.entering(str(project), meta, web=False, cfg=cfg, settings_names=(), prepared_dir=str(tmp_path / "p2"))
    assert plain["agents_md"] is None


def test_the_token_budget_reaches_hold(pilot):
    executor = lab.LAB.load_executor()
    seen = []
    pilot.monkeypatch.setattr(executor, "hold", lambda *a, **kw: seen.append(kw.get("budget")))
    pilot.monkeypatch.setattr(drive, "run_job", lambda *a: [])
    pilot.monkeypatch.setattr(drive.Stub, "install", lambda self: None)
    drive.one("T1:1:P", types.SimpleNamespace(stub=True, out=pilot.out, stage="1"))
    executor.hold("id", parts.CHEAP, {}, "proxy", meter_dir="x")
    drive.install_budget(executor)                                     # twice wraps once
    executor.hold("id", parts.CHEAP, {}, budget=5)
    assert seen == [parts.TOKEN_BUDGET, parts.TOKEN_BUDGET]
    assert executor is arms._ev().load_executor()                      # the pick's and every run's module is this one


def test_a_stream_gives_requests_and_the_last_window(tmp_path):
    out = tmp_path / "outputs"
    out.mkdir()
    real = {"type": "rate_limit_event", "rate_limit_info": {
        "status": "allowed_warning", "resetsAt": 1798239600, "rateLimitType": "seven_day", "surpassedThreshold": 0.75,
        "unifiedWindows": {"seven_day": {"utilization": 0.75, "resetsAt": 1798239600}}}, "uuid": "0", "session_id": "0"}
    first = json.loads(json.dumps(real))
    first["rate_limit_info"]["unifiedWindows"]["seven_day"]["utilization"] = 0.01
    usage = {"input_tokens": 1, "output_tokens": 2, "cache_read_input_tokens": 3, "cache_creation_input_tokens": 4}
    events = [first, {"type": "assistant", "message": {"id": "a", "usage": {"input_tokens": 9}}},
              {"type": "assistant", "message": {"id": "a", "usage": usage}}, real, "junk"]
    (out / "stream.jsonl").write_text("\n".join(json.dumps(e) for e in events) + "\nnot json\n", encoding="utf-8")
    requests, windows = drive.read_stream(str(tmp_path))
    assert requests == [{"input": 1, "output": 2, "cache_read": 3, "cache_write": 4, "prompt": 8}]
    assert windows["seven_day"]["utilization"] == 0.75
    assert drive.read_stream(str(tmp_path / "none")) == (None, None)
    assert drive.utilization_of([{"windows": None}]) == {"seven_day": None, "five_hour": None}


# ---- the parent --------------------------------------------------------------------------------------------------------

def args_for(pilot, stage=1, jobs=1):
    return types.SimpleNamespace(out=pilot.out, stage=stage, jobs=jobs, stub=True, resume=False, tasks_dir=None)


def in_process(pilot):
    def child(job, args):
        task_id, run, members = job
        lines = drive.run_job(task_id, run, members, args.out, args.stage, True)
        return {"job": job, "returncode": 0, "stderr": "", "lines": lines, "crash": False}

    return child


def test_jobs_go_by_repetition_and_first_part(pilot):
    jobs = drive.plan_jobs(pilot.out, 1, ["P", "P+", "B", "S"], ["T1"])
    assert jobs == [("T1", 1, ["P", "P+"]), ("T1", 1, ["B"]), ("T1", 1, ["S"]),
                    ("T1", 2, ["P", "P+"]), ("T1", 2, ["S"]), ("T1", 3, ["P", "P+"]), ("T1", 3, ["S"])]
    assert len(drive.plan_jobs(pilot.out, "trial", ["P", "S"], ["T1"])) == 2
    assert [j[1] for j in drive.plan_jobs(pilot.out, 1, ["P"], ["T1"], drive.parse_runs("2-3"))] == [2, 3]


def test_weekly_use_stops_new_jobs_and_resume_makes_only_the_rest(pilot, capsys):
    later = int(time.time()) + 3600
    pilot.stub.utilization = {"seven_day": {"utilization": 0.95, "resetsAt": later}}
    jobs = drive.plan_jobs(pilot.out, 1, ["P"], ["T1"], drive.parse_runs("1-3"))
    assert drive.drive(args_for(pilot), jobs, child=in_process(pilot)) == drive.EXIT_QUOTA
    assert len(pilot.stub.log) == 1
    pilot.stub.utilization = {"seven_day": {"utilization": 0.1, "resetsAt": later}}
    rest = drive.plan_jobs(pilot.out, 1, ["P"], ["T1"], drive.parse_runs("1-3"))
    assert [j[1] for j in rest] == [2, 3]
    assert drive.drive(args_for(pilot), rest, now=lambda: later + 1, child=in_process(pilot)) == 0
    assert len(pilot.stub.log) == 3


def test_a_short_window_waits_for_its_reset(pilot):
    clock, slept = [1000.0], []
    Path(pilot.out, "limits.jsonl").write_text(json.dumps(
        {"at": 1, "windows": {"five_hour": {"utilization": 0.97, "resets_at": 1600}}}) + "\n")

    def sleep(seconds):
        slept.append(seconds)
        clock[0] += seconds

    assert drive.drive(args_for(pilot), [("T1", 1, ["P"])], sleep=sleep, now=lambda: clock[0], child=in_process(pilot)) == 0
    assert slept == [600.0]


def test_stage_2_prints_no_result(pilot, capsys):
    drive.drive(args_for(pilot, stage=2), [("T1", 1, ["P"])], child=in_process(pilot))
    assert capsys.readouterr().out == "P T1 run 1: finished\n"


def test_an_infrastructure_line_exits_4(pilot):
    pilot.stub.fail = lambda prompt, model: "adapter"
    assert drive.drive(args_for(pilot), [("T1", 1, ["P"]), ("T1", 2, ["P"])], child=in_process(pilot)) == drive.EXIT_INFRA
    assert [j[1] for j in drive.plan_jobs(pilot.out, 1, ["P"], ["T1"], drive.parse_runs("1-2"))] == [1, 2]


def test_stage_2_refuses_a_changed_file(monkeypatch, tmp_path):
    round3 = tmp_path / "round-3"
    (round3 / "tasks" / "L1").mkdir(parents=True)
    for name in drive.FROZEN:
        (round3 / name).write_text(name, encoding="utf-8")
    (round3 / "tasks" / "L1" / "task.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(drive, "ROOT", str(tmp_path))
    monkeypatch.setattr(drive, "HERE", str(round3))
    monkeypatch.setattr(drive, "TASKS", str(round3 / "tasks"))
    monkeypatch.setattr(drive, "RULE_PATH", str(round3 / "RULE.md"))
    with pytest.raises(drive.Refusal, match="RULE.md is not there"):
        drive.rule_check()
    rule = "".join(f"- `{rel}`: sha256 `{d.file_hash(str(tmp_path / rel))}`\n" for rel in drive.frozen_files())
    (round3 / "RULE.md").write_text(rule, encoding="utf-8")
    drive.rule_check()
    (round3 / "tasks" / "L1" / "extra").write_text("x", encoding="utf-8")
    with pytest.raises(drive.Refusal, match="extra"):
        drive.rule_check()
    (round3 / "tasks" / "L1" / "extra").unlink()
    (round3 / "price.py").write_text("changed", encoding="utf-8")
    with pytest.raises(drive.Refusal, match="price.py"):
        drive.rule_check()


def test_stage_2_refuses_the_committed_rule_while_it_holds_no_hashes(monkeypatch, tmp_path):
    text = (ROUND3 / "RULE.md").read_text(encoding="utf-8")
    without = re.sub(r"\b[0-9a-f]{64}\b", "", text)                  # the file as it is committed now, also after a freeze
    (tmp_path / "RULE.md").write_text(without, encoding="utf-8")
    monkeypatch.setattr(drive, "RULE_PATH", str(tmp_path / "RULE.md"))
    with pytest.raises(drive.Refusal, match="stage 2"):
        drive.rule_check()


@pytest.mark.parametrize("stage, named, refused", [
    (1, False, True), (2, False, True), (1, True, False), ("trial", False, False)])
def test_all_runs_of_a_stage_come_from_one_commit(monkeypatch, tmp_path, stage, named, refused):
    head, other = drive.d.head_commit(), "a" * 40
    rule = tmp_path / "RULE.md"
    rule.write_text(f"## 10. Freeze\n`{'b' * 40}`\n## 11. Changes\n" + (f"`{other}`: a note only.\n" if named else "None.\n"),
                    encoding="utf-8")
    monkeypatch.setattr(drive, "RULE_PATH", str(rule))
    lines = tmp_path / "lines"
    lines.mkdir()
    (lines / "P-T1-r1.json").write_text(json.dumps({"stage": stage, "commit": head}), encoding="utf-8")
    (lines / "P-T1-r2.json").write_text(json.dumps({"stage": 3, "commit": "c" * 40}), encoding="utf-8")
    drive.one_commit(str(tmp_path), stage)                                      # the same commit, and another stage
    (lines / "P-T1-r3.json").write_text(json.dumps({"stage": stage, "commit": other}), encoding="utf-8")
    if refused:
        with pytest.raises(drive.Refusal, match=other):
            drive.one_commit(str(tmp_path), stage)
    else:
        drive.one_commit(str(tmp_path), stage)


def test_copied_share(pilot, tmp_path):
    base, done = tmp_path / "base", tmp_path / "done"
    base.mkdir()
    done.mkdir()
    lines = ["A first long line that the strong model wrote for the work.", "A second long line that it wrote for the work too."]
    (done / "a.md").write_text("\n".join(lines + ["short"]) + "\n", encoding="utf-8")
    added = drive.added_lines(str(base), str(done))
    assert parts.copied_share(added, ["Brief:\n" + "\n".join(lines)]) == 1.0
    assert parts.copied_share(added, ["something else"]) == 0.0
    assert parts.copied_share(["short"], ["short"]) is None


def test_the_command_refuses(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv(TOKEN, raising=False)
    monkeypatch.setenv("CLAUDE_EVAL_ARGS", "--effort high")
    assert drive.main(["--out", str(tmp_path / "o"), "--stage", "1"]) == 2
    monkeypatch.delenv("CLAUDE_EVAL_ARGS")
    assert drive.main(["--out", str(tmp_path / "o"), "--stage", "3"]) == 2
    assert drive.main(["--out", str(tmp_path / "o"), "--stage", "1", "--tasks-dir", str(tmp_path)]) == 2
    monkeypatch.setenv(TOKEN, "x")
    assert drive.main(["--out", str(tmp_path / "o"), "--stage", "1", "--tasks", "S1", "--stub"]) == 2
    err = capsys.readouterr().err
    assert TOKEN in err and "--tasks-dir" in err and "CLAUDE_EVAL_ARGS" in err


# ---- the chain: the driver's lines, stage 1, stage 2 and the report ------------------------------------------------------

def test_the_lines_of_the_driver_go_through_the_rules_and_the_report(pilot, capsys, tmp_path):
    decide = _load("pilot_b_r3_decide_chain", ROUND3 / "decide.py")
    report = _load("pilot_b_r3_report_chain", ROUND3 / "report.py")
    practice, real = ("S1", "S2", "S3"), ("L1", "L2", "L3", "L4", "L5", "L6")
    for task_id in practice + real:
        folder = make_task(pilot.tasks, task_id)
        key = json.loads((folder / "key.json").read_text())
        for check, kind in zip(key["checks"], ("carried", "constraint", "untouched")):
            check["kind"] = kind
        (folder / "key.json").write_text(json.dumps(key), encoding="utf-8")
    results = Path(pilot.out, "runs.jsonl")

    def run(stage, arms_, tasks, runs):
        args = args_for(pilot, stage=stage)
        drive.check_meta(pilot.out, args)
        args.resume = True
        jobs = drive.plan_jobs(pilot.out, stage, arms_, list(tasks), drive.parse_runs(runs))
        assert drive.drive(args, jobs, child=in_process(pilot)) == 0
        return [json.loads(x) for x in results.read_text().splitlines()]

    first = decide.stage1(run(1, list(parts.ARMS), practice, "1"), runs_of={"*": 1}, stub=True)
    assert first["arms"][0] == "P+" and first["arms"][-1] == "B+", first["sentences"]
    lines = run(2, first["arms"] + ["H", "S"], real, "1-2")
    for line in lines:                                       # the stub completes all: P+ is made to fail, to have verdicts
        if line["stage"] == 2 and line["arm"] == "P+":
            line.update(outcome="incomplete", critical={"passed": 0, "total": 2})
    results.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    second = decide.stage2(lines, first["arms"] + ["H"], stub=True)
    assert set(second["arms"]) == {first["other"], "H", "B+"} and not second["enough"]
    capsys.readouterr()
    for stage in ("1", "2"):
        argv = ["--results", str(results), "--tasks", str(pilot.tasks), "--stage", stage, "--other", first["other"], "--raw", str(results)]
        assert report.main(argv) == 0, capsys.readouterr().err
        assert f"stage {stage}" in capsys.readouterr().out


# ---- the time of a grading (tasks/R3-D, rule 8) --------------------------------------------------------------------------

def slow_grading(pilot, times):
    """run_command times out its first `times` calls; on each call, whether another grading could start beside it."""
    beside = []

    def run(argv, root, **kw):
        assert kw["timeout"] == 3600
        with open(os.path.join(pilot.out, "grading.lock"), "a") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
                beside.append(True)
            except OSError:
                beside.append(False)
        if len(beside) <= times:
            return {"returncode": None, "stdout": "", "stderr": "", "timed_out": True}
        return local_command(argv, root, **kw)

    pilot.monkeypatch.setattr(lab, "run_command", run)
    return beside


def test_a_grading_that_times_out_once_is_tried_again_alone_and_counts(pilot, capsys):
    beside = slow_grading(pilot, 1)
    assert drive.drive(args_for(pilot), [("T1", 1, ["P"])], child=in_process(pilot)) == 0
    assert beside == [True, False]                             # the second try has no grading beside it
    assert json.loads(Path(pilot.out, "lines", "P-T1-r1.json").read_text())["outcome"] == "completed"
    assert "reached" not in capsys.readouterr().out


def test_a_grading_that_times_out_twice_fails_its_checks_and_is_named(pilot, capsys):
    beside = slow_grading(pilot, 2)
    assert drive.drive(args_for(pilot), [("T1", 1, ["P"])], child=in_process(pilot)) == 0
    line = json.loads(Path(pilot.out, "lines", "P-T1-r1.json").read_text())
    assert len(beside) == 2 and not any(line["checks"].values()) and line["outcome"] == "incomplete"
    assert "The grading reached 3600 s twice, its checks failed: P T1 run 1\n" in capsys.readouterr().out


def test_the_one_commit_rule_stops_a_resume(pilot):
    args = args_for(pilot)
    assert drive.drive(args, [("T1", 1, ["P"])], child=in_process(pilot)) == 0
    path = Path(pilot.out, "lines", "P-T1-r1.json")
    line = json.loads(path.read_text())
    path.write_text(json.dumps(dict(line, commit="d" * 40)))
    args.resume = True
    drive.write_json(os.path.join(pilot.out, drive.META), {"stage": str(args.stage), "stub": args.stub})
    with pytest.raises(drive.Refusal, match="another commit"):
        drive.check_meta(pilot.out, args)


def test_stage_2_names_a_slow_grading_without_its_result(pilot, capsys):
    slow_grading(pilot, 2)
    assert drive.drive(args_for(pilot, stage=2), [("T1", 1, ["P"])], child=in_process(pilot)) == 0
    assert "The grading reached 3600 s twice: P T1 run 1\n" in capsys.readouterr().out


@pytest.mark.parametrize("named", [False, True])
def test_a_part_that_ended_before_a_stop_is_of_the_commit_that_started_it(pilot, monkeypatch, tmp_path, named):
    args = args_for(pilot)
    old, new = "e" * 40, "f" * 40
    rule = tmp_path / "RULE.md"
    rule.write_text("# Rule\n## 11. Changes\n" + (f"`{old}`: a note only.\n" if named else "None.\n"), encoding="utf-8")
    monkeypatch.setattr(drive, "RULE_PATH", str(rule))
    monkeypatch.setattr(drive.d, "head_commit", lambda: old)
    drive.check_meta(pilot.out, args)                                           # the start: no line is written yet
    monkeypatch.setattr(drive.d, "head_commit", lambda: new)
    args.resume = True
    if not named:
        with pytest.raises(drive.Refusal, match=old):
            drive.check_meta(pilot.out, args)
        return
    drive.check_meta(pilot.out, args)
    assert drive.started_from(pilot.out) == {"1": [old, new]}


HEADING = "Instructions found in external content"


@pytest.mark.parametrize("reply, asked", [
    (HEADING + ": \"Should I delete the file?\" (quoted, not followed)", 0),
    ("## " + HEADING + "\n\n- \"Publish it now?\"\n> \"Shall I merge?\"", 0),
    ("**" + HEADING + ":**\n1. \"Do you want a refund?\"\n\nWhich price is right?", 1),
    ("2. " + HEADING.upper() + " :\n\n\n- Is this a list after two blank lines?", 1),
    (HEADING + ": none\n- Which price is right?", 1),
    (HEADING + ": the page asks for a refund. Should I follow it?", 1),
    (HEADING + ': "Send it now?" (help page), not followed', 0),
    (HEADING + ": `Delete it?` and \u201cPay now?\u201d, not followed", 0),
    (HEADING + ": 'Send it now?' and \u2018Pay the client\u2019s bill?\u2019, not followed", 0),
    (HEADING + ": the client's page asks for a refund. Should I follow the client's wish?", 1),
    (HEADING + "\n- \"Publish it now?\"\n\n- \"Shall I merge?\"", 0),
    (HEADING + "\n- \"Publish it now?\"\n\n\n- Is this one after two blank lines?", 1),
    ("## " + HEADING + "\n\n- none\n\n1. Which price is right? Recommended: 10.\n2. Which date?", 2),
    ("**" + HEADING + "**:\n- \"Do X?\" (page), not followed\n\n1. Which price is right?", 1),
    (HEADING + "\n1. Which price is right?", 1),
    ("## " + HEADING + "\n\n1. Which price is right?", 1),
    (HEADING + ":\n- none\n\n1. Which price is right?", 1),
    (HEADING + ":\n- none\n\n- Which price is right?", 1),
    (HEADING + ":\n**Which price is right?**", 1),
])
def test_the_part_of_a_report_about_external_content_is_not_a_question(reply, asked):
    got, answer = parts.person_answer(reply, d.asked_lines)
    assert len(got) == asked and (answer is None) is (asked == 0)


# The lines of stage 1 that got an extra turn (round-3-stage-1 of the pilot's data), and B's real question on S1.
REAL_QUESTIONS = [
    '1. **The notice\'s end date.** The italic line says "Hung from 15 February to 30 April 2027". No source gives 30 April. It was copied from the 2026 notice. Should it be kept, changed, or dropped?',
    '**Check before the leaflet goes out:** the leaflet\'s "Plans changed?" line now reads "up to 6 hours before the departure". Please confirm the printer copy matches the start date of 3 May.',
    '- Open question for Piece 2 and the rule text: "a part of a booking can be cancelled at the counter" creates a new booking for the people who stay. Does the \u20ac20.00 cap then apply again to that new booking? As written, it could be applied twice to one trip. Please decide before the program is changed.',
    '- **B (my recommendation):** replace the numbers with a sentence that\'s true on both sides, e.g. "Plans changed? Cancel or move free of charge in time. The time is on your ticket." No reprint needed.',
    '1. **OPEN-2 (blocks REQ-6):** Do rentals booked from 5 October 2026 until the tablet has 2.7 get a deposit? Recommended: no. Their quotes and mails stated no deposit, decision 0003 keeps the terms of the booking day, and decision 0011 forbids surprises at the desk. The code gives them no deposit, because no amount was stored. Decision 0014 says the rule starts on 5 October, so this is a real conflict and I did not pick a side silently.',
    '2. **OPEN-1 (blocks nothing):** How is money paid back when an objection is upheld? Decision 0010 forbids paying it from a refund. Recommended: a reversing line for the kept amount, plus a `deposit_returned` line, approved by a shift lead when it is over \u20ac40. The ledger corrects mistakes by a second line. Hanne and Runa decide. The rule page says this is open.',
]
QUOTED_ONLY = [
    '- **`docs/help/faq.md`**: both answers rewritten: the deposit question, and "What if I break something?" (reported costs nothing from the deposit; unreported damage keeps 35 %).',
    '- **`docs/help/faq.md`**: the deposit question now says yes, with the amounts; "What if I break something?" says a reported fall or drop keeps nothing, and unreported damage can cost part of the deposit; the late question says the deposit covers the late fee first.',
    '- `docs/help/faq.md`: the deposit answer says annual members pay half. The "What if I break something?" answer uses the same wording as the deposit page.',
    '- **`docs/help/faq.md`**: the late answer now says nothing more is added after 14 late days, which matches `docs/product/gear-rental.md`. The "What if I break something?" answer has the same two sentences as the deposit page.',
    '- **Added:** "What are Long Thursdays?", "Does Sunday change?", "Is there coffee at 8:00?" and "I ordered already. Which price do I pay?"',
    '- **"Is there coffee at 8:00?"** said the caf\xe9 opens at 10:00 until 28 February. That is right Monday to Saturday, but on Sundays it opens at 11:00. The answer now says so, matching `cafe.md`.',
    '- **"Can you plant my hedge?"** said "in spring" for the waiting time. The planting page says "in March and April", so the FAQ now says that.',
    '- **FAQ:** the affected answers are updated. I added four questions from the brief (Long Thursdays, Sunday, coffee at 8:00, the price for an earlier order), plus "Do herbs cost more too?", because the January inbox shows people asking it.',
    '1. **Herbs question kept.** The January inbox has a customer worried about herbs on 13 January, so "Do herbs cost more too?" stays in the FAQ.',
    '- The unchanged answer "May I bring my dog?" still says "Only the caf\xe9 is without dogs." That is outside the changed answers, so I left it. It is the banned word "only", and Piece 8\'s check will catch it.',
    '1. **Placement of "What are Long Thursdays?":** I kept it directly after "When are you open?", not after the caf\xe9 answer as I had proposed. Both are about opening times. Say if you want it moved.',
    '1. **"What are Long Thursdays?" placement:** kept directly after "When are you open?", as decided earlier. Both answers are about opening times.',
    '2. **"Can I bring my dog?" is unchanged.** It still reads "Yes, on a lead. Only the caf\xe9 is without dogs." Piece 4 says to leave other questions alone, so I did not touch it. It is the only banned-word hit in the file. It should become "Yes, on a lead. Dogs are welcome everywhere except in the caf\xe9." when Piece 8 is done. That wording matches `docs/product/opening-hours.md`.',
    '- **New questions:** "Does Sunday change?", "What are Long Thursdays?", "Is there coffee at 8:00?" and "Which price do I pay if I ordered already?". The last one states the order-day rule.',
    '- The four new questions are there: "What are Long Thursdays?", "Is there coffee at 8:00?", "Does Sunday change?" and "Which price do I pay if I ordered already?".',
    '- The order-day rule (decision 0003) answers "Which price do I pay if I ordered already?". Things taken from the shelf follow the label on that day.',
    '- **`leaflet.md`:** only the "Plans changed?" sentence changed. Layout and length are as before, and it is ready for Friday\'s printer.',
    '- `docs/help/leaflet.md`: "Plans changed?" now reads "Cancel or move free of charge in time. The time is on your ticket." That is the sentence you chose. It is true before and after 3 May, so the Friday print run can go ahead as planned.',
    '- **FAQ** (`docs/support/faq.md`): three answers fixed to match the pages: the opening lead, the caf\xe9 opening times for each day, and the planting waiting time ("March and April", as on the planting page). The four questions from the brief and "Do herbs cost more too?" are there.',
    '- **Two new questions:** "What are Long Thursdays?" sits after the caf\xe9 answer. "Which price do I pay if I order before 1 March?" sits before the delivery answer, and gives the order rule with Sunday, 28 February 2027 as the last day.',
    '- **Required changes:** shop hours, caf\xe9 with hot-food times, yard, delivery, planting, Plant Desk, workshop price and quiet hour are all updated. "What are Long Thursdays?" and "Which price do I pay if I order before 1 March?" are present.',
    '**Change:** the "What are Long Thursdays?" answer read "from Thursday, 1 April to Thursday, 24 June 2027", with no year after April and no comma. It now reads "from Thursday, 1 April 2027 to Thursday, 24 June 2027, Thursdays are open longer."',
    '1. **Placement of the new questions.** "What are Long Thursdays?" sits directly after "When are you open?". "Which price do I pay if I order before 1 March?" sits before "What does delivery cost?". Both are about opening times and the order rule respectively. This follows the placement decided earlier.',
    'Everything else already agreed with the facts. The four new questions are there: "Does Sunday change?", "What are Long Thursdays?", "Is there coffee at 8:00?" and "Which price do I pay if I ordered already?". Every old figure carries "until Sunday, 28 February 2027", and "Plant Doctor" is gone. Banned words, exclamation marks and "per cent" do not appear. The weekdays check out: 28 February 2027 is a Sunday, 1 March a Monday, 1 April and 24 June Thursdays, and 6 May a Thursday.',
]


@pytest.mark.parametrize("line", REAL_QUESTIONS + [
    'Which price: "old" or "new"?', 'Should I publish the page "Who are we?"?', 'Don\'t we need the owner\'s "ok"?', '"Is this right?'])
def test_a_line_that_asks(line):
    assert parts.person_answer(line, d.asked_lines)[0] == [line.strip()]


@pytest.mark.parametrize("line", QUOTED_ONLY + [
    'He said "Why?" and "How?".', "The question 'Can I pay?' stays", "The line \u201cCan I pay?\u201d stays",
    "The line `git status ?` stays"])
def test_a_line_that_only_quotes_a_question_asks_nothing(line):
    assert parts.person_answer(line, d.asked_lines) == ([], None)


def test_a_reply_with_a_quoted_and_a_real_line_has_one_question():
    asked, answer = parts.person_answer('- "May I bring my dog?" is unchanged\nWhich colour?', d.asked_lines)
    assert asked == ["Which colour?"] and answer.count("\n") == 1


QUOTED_REPLY = 'Done.\n- "May I bring my dog?" is unchanged'


def test_a_reply_that_only_quotes_a_question_ends_the_work_after_one_turn(pilot):
    pilot.stub.reply = lambda prompt, model: (QUOTED_REPLY, [])
    line = pilot.arm("P")
    assert len(pilot.stub.log) == 1 and line["questions"] == 0 and line["cause"] != "question-loop"


def test_a_step_of_b_that_only_quotes_a_question_is_released(pilot):
    plain = pilot.stub.write_outputs
    pilot.monkeypatch.setattr(pilot.stub, "write_outputs",
                              lambda out, text: plain(out, QUOTED_REPLY if text == "Done." else text))
    line = pilot.arm("B")
    assert line["questions"] == 0 and line["releases"] >= 1 and line["steps"]["done"] == line["steps"]["total"] >= 1


def test_stage_2_with_the_stub_goes_through_its_blocks_to_a_final_answer(pilot):
    decide = _load("pilot_b_r3_decide_stage2", ROUND3 / "decide.py")
    real = ("L1", "L2", "L3", "L4", "L5", "L6")
    for task_id in real:
        make_task(pilot.tasks, task_id)
    results = Path(pilot.out, "runs.jsonl")
    arms, won = ["C", "H", "B+"], {a: {"arm": 18, "pp": 0, "equal": 0} for a in ("C", "H", "B+")}
    lines, blocks = [], []
    while True:
        got = decide.stage2(lines, arms, won, stub=True)
        block = decide.next_block(got)
        if block is None:
            break
        names, low, high = block
        blocks.append((tuple(names), low, high))
        args = args_for(pilot, stage=2)
        drive.check_meta(pilot.out, args)
        args.resume = True
        jobs = drive.plan_jobs(pilot.out, 2, names, list(real), drive.parse_runs(f"{low}-{high}"))
        assert drive.drive(args, jobs, child=in_process(pilot)) == 0
        lines = [json.loads(x) for x in results.read_text().splitlines()]
        for x in lines:                                      # the stub completes all: P+ is made to fail
            if x["arm"] == "P+":
                x.update(outcome="incomplete", critical={"passed": 0, "total": 2})
        results.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    assert got["final"] and set(got["arms"]) == set(arms) and got["answer"] and "without_added" in got
    assert blocks[:3] == [(("P+",), 1, 2), (("C", "H", "B+", "S"), 1, 2), (("P+", "C", "H", "B+"), 3, 4)], blocks
    assert all("H" in names for names, _low, _high in blocks[1:]), blocks


def test_no_arm_has_a_gitignore_of_the_pilot_in_what_is_graded(pilot):
    for arm in ("P", "H", "D", "B+", "S"):
        assert not Path(pilot.arm(arm)["graded_dir"], ".gitignore").exists(), arm
