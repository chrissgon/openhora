"""Tests of what the runner tells the operator when the skill folder changed during an event: the event cannot be resumed, so the
messages name the command of the whole event instead. It covers events that do not stay in the way of a new one (complete by the
lead model, or a trial) and the open ones, which are closed with a record first. No model is called.

Run: uv run --with pytest pytest evals/tests/test_skill_changed_message.py
"""
from __future__ import annotations

import importlib.util
import json
import shlex
from pathlib import Path

import pytest


def load(module, name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{module}.py"))
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


t = load("test_eval_run", "eval_run_tests_for_skill_changed")
ti = load("test_imported_skill", "imported_tests_for_skill_changed")
er = t.er
own_lock_folder = t.own_lock_folder  # the autouse fixture: this file's locks are its own too
PREFIX = "python3 evals/eval_run.py "
CHANGED = "the skill folder changed during the event"
KINDS = {  # kind: (argv, the marker of a failed run of model f only, the argv of the command the runner names)
    "full": (["--skill", "demo", "--baseline-on", "f"], "fail_q_without_f",
             ["--skill", "demo", "--baseline-on", "f", "--model", "m", "--model", "f"]),
    "partial": (["--skill", "demo", "--cases", "2"], "fail_q_with_f",
                ["--skill", "demo", "--cases", "2", "--model", "m", "--model", "f"]),
    "quick": (["--skill", "demo", "--quick"], "fail_q_with_f", ["--skill", "demo", "--quick", "--model", "m", "--model", "f"]),
}


def change_during(monkeypatch, folder, restore=False):
    """Wrap er.stage_run so that the folder's SKILL.md changes while the event runs; with restore, the next run puts it back.
    Returns the function that stops the wrapping."""
    real, path = er.stage_run, Path(folder) / "SKILL.md"
    original, seen = path.read_text(), []

    def spy(*args, **kwargs):
        seen.append(1)
        if len(seen) == 1:
            path.write_text(original + "An edit made while the event runs.\n")
        elif restore:
            path.write_text(original)
        return real(*args, **kwargs)
    monkeypatch.setattr(er, "stage_run", spy)
    return lambda: monkeypatch.setattr(er, "stage_run", real)


def event(tmp_path, monkeypatch, capsys, argv, gate=None, change=True, restore=False, **markers):
    skill = t.control_demo(tmp_path, monkeypatch, **markers)
    t.configure_gate(tmp_path, **(gate or {}))
    stop = change_during(monkeypatch, skill, restore) if change else (lambda: None)
    code = er.main(argv)
    stop()
    captured = capsys.readouterr()
    return code, json.loads(captured.out), captured.err


def named(text):
    """The argument lists of the eval_run.py commands a text names in backticks."""
    return [shlex.split(part[len(PREFIX):]) for part in text.split("`")[1::2] if part.startswith(PREFIX)]


def clear_markers(tmp_path):
    for path in (tmp_path / "adapters" / "h").iterdir():
        if path.name.startswith(("fail-", "auth-")):
            path.unlink()


def benchmark(tmp_path, out):
    return json.loads((tmp_path / out["iteration_dir"] / "benchmark.json").read_text())


@pytest.mark.parametrize("kind", KINDS)
def test_a_changed_folder_and_a_failed_run_name_the_whole_event_and_no_resume(tmp_path, monkeypatch, capsys, kind):
    argv, marker, expected = KINDS[kind]
    code, out, err = event(tmp_path, monkeypatch, capsys, argv, **{marker: 9})
    assert code == 1 and out["evidence"]["written"] is False
    reason = out["evidence"]["reason"]
    assert reason.startswith(f"{CHANGED}: its runs are of another content")
    assert "--resume" not in err and "--resume" not in reason and benchmark(tmp_path, out)["evidence"]["reason"] == reason
    assert named(reason) == [expected]
    incomplete, = [line for line in err.splitlines() if line.startswith("INCOMPLETE:")]
    assert named(incomplete) == [expected] and f"(benchmark.json infra_failures). T{CHANGED[1:]}, so its runs" in incomplete
    assert incomplete.count(CHANGED[1:]) == 1
    clear_markers(tmp_path)
    assert er.main(expected) == 0
    assert json.loads(capsys.readouterr().out)["evidence"]["written"] is True


@pytest.mark.parametrize("kind", KINDS)
def test_a_changed_folder_with_no_failed_run_names_the_command_in_the_reason(tmp_path, monkeypatch, capsys, kind):
    argv, _, expected = KINDS[kind]
    code, out, err = event(tmp_path, monkeypatch, capsys, argv)
    reason = out["evidence"]["reason"]
    assert code == 0 and out["evidence"]["written"] is False and "INCOMPLETE:" not in err and "--resume" not in err
    assert named(reason) == [expected] and reason.count("another content") == 1
    assert benchmark(tmp_path, out)["evidence"]["reason"] == reason


TRIALS = [["--scratch"], ["--runs", "2"], ["--pass-env", "MYVAR"], ["--only", "with"], ["--ablate", "# demo"], ["--no-grade"]]


@pytest.mark.parametrize("option", TRIALS, ids=[o[0] for o in TRIALS])
def test_a_trial_with_a_changed_folder_names_a_command_that_keeps_its_option(tmp_path, monkeypatch, capsys, option):
    monkeypatch.setenv("MYVAR", "myvar-value")
    code, out, err = event(tmp_path, monkeypatch, capsys, ["--skill", "demo"] + option, fail_q_with_m=9)
    assert code == 1 and out["evidence"]["written"] is False and "--resume" not in err
    incomplete, = [line for line in err.splitlines() if line.startswith("INCOMPLETE:")]
    command, = named(incomplete)
    at = command.index(option[0])
    assert command[at:at + len(option)] == option
    if option[0] == "--ablate":
        assert "The --ablate text must still be in SKILL.md." in incomplete
    clear_markers(tmp_path)
    assert er.main(command) == 0
    capsys.readouterr()


ROUND_TRIPS = [
    ["--skill", "demo"],
    ["--skill", "demo", "--quick"],
    ["--skill", "demo", "--cases", "1,2", "--baseline"],
    ["--skill", "demo", "--case", "2", "--baseline-on", "ff"],
    ["--skill", "demo", "--model", "mm"],
    ["--skill", "demo", "--harness", "h2", "--model", "own/x"],
    ["--skill", "demo", "--harness", "h2", "--model", "f"],
    ["--skill", "demo", "--harness", "h2", "--model", "m", "--model", "own/x", "--baseline-on", "own/x"],
    ["--skill", "demo", "--grader", "f"],
    ["--skill", "demo", "--grader", "ff"],
    ["--skill", "demo", "--threshold", "0.5"],
    ["--skill", "demo", "--timeout", "60", "--retries", "0", "--runs", "2"],
    ["--skill", "demo", "--max-cost-usd", "0.50", "--early-end-rate", "0.2", "--jobs", "2"],
    ["--skill", "demo", "--only", "ablated", "--ablate", "it's \"a\" rule"],
    ["--skill", "demo", "--pass-env", "B_VAR", "--pass-env", "A_VAR", "--no-grade", "--scratch"],
    ["--skill", "demo", "--platform", "chirp", "--cases", "7"],
    ["--skill-dir", "{dir}"],
    ["--skill-dir", "{dir}", "--quick", "--allow-web-cases"],
]


def round_trip(argv):
    before = er.parse(argv)
    command = er.same_event_command(before, er.load_status().load_gate(er.ROOT))
    assert command.startswith(PREFIX)
    after = er.parse(shlex.split(command[len(PREFIX):]))
    assert {k: v for k, v in after.items() if k != "jobs"} == {k: v for k, v in before.items() if k != "jobs"}
    return command


def tree(tmp_path, monkeypatch):
    monkeypatch.setattr(er, "ROOT", str(tmp_path))
    monkeypatch.setattr(er.KIT, "ROOT", str(tmp_path))


@pytest.mark.parametrize("argv", ROUND_TRIPS, ids=[" ".join(a) for a in ROUND_TRIPS])
def test_the_command_of_an_event_parses_to_the_options_the_event_had(tmp_path, tmp_path_factory, monkeypatch, argv):
    tree(tmp_path, monkeypatch)
    t.configure_gate(tmp_path, m={"aliases": ["mm"]}, f={"aliases": ["ff"]})
    folder = tmp_path_factory.mktemp("a home") / "demo"
    folder.mkdir()
    (folder / "SKILL.md").write_text(t.SKILL_MD)
    round_trip([str(folder) if a == "{dir}" else a for a in argv])


@pytest.mark.parametrize("argv", [["--skill", "demo", "--harness", "h", "--model", "m"],
                                  ["--skill", "demo", "--harness", "h", "--model", "m", "--model", "x", "--grader", "x",
                                   "--threshold", "0.9"]])
def test_the_command_of_an_event_parses_to_its_options_without_a_gate_file(tmp_path, monkeypatch, argv):
    tree(tmp_path, monkeypatch)
    round_trip(argv)


def test_a_local_model_keeps_its_own_limit_and_takes_no_harness():
    o = {"skill": "demo", "models": ["local/a@0123456789ab"], "adapters": {"local/a@0123456789ab": "agents-dir"},
         "local": {"timeout_seconds": 100}, "timeout": 100, "grader": "m"}
    command = er.same_event_command(o, {"grader": "m"})
    assert shlex.split(command[len(PREFIX):]) == ["--skill", "demo", "--model", "local/a@0123456789ab"]
    assert "--timeout 200" in er.same_event_command({**o, "timeout": 200}, {"grader": "m"})


def test_an_imported_skill_names_its_check_and_audit_before_the_new_event(tmp_path, tmp_path_factory, monkeypatch, capsys):
    monkeypatch.setattr(ti, "t", t)
    monkeypatch.setattr(ti, "er", er)  # its stand-in tree is set up on this file's runner
    ti.standin(tmp_path, monkeypatch, runner=t.CONTROL)
    t.configure_gate(tmp_path)
    folder = ti.imported(tmp_path, tmp_path_factory)
    (tmp_path / "adapters" / "h" / "fail-q-without-f").write_text("9\n")
    stop = change_during(monkeypatch, folder)
    assert er.main(["--skill-dir", str(folder), "--baseline-on", "f"]) == 1
    stop()
    captured = capsys.readouterr()
    out = json.loads(captured.out)
    assert out["evidence"]["written"] is False and "--resume" not in captured.err
    check = f"python3 scripts/skill_import.py check --name demo --home {shlex.quote(str(folder.parent))}"
    audit = f"python3 scripts/skill_import.py audit --name demo --record <file> --home {shlex.quote(str(folder.parent))}"
    expected = ["--skill-dir", str(folder), "--baseline-on", "f", "--model", "m", "--model", "f"]
    incomplete, = [line for line in captured.err.splitlines() if line.startswith("INCOMPLETE:")]
    for text in (out["evidence"]["reason"], incomplete):
        assert named(text) == [expected]
        assert text.index(check) < text.index(audit) and "before the new event" in text
    clear_markers(tmp_path)
    ti.reseal(folder)
    assert er.main(expected) == 0
    assert json.loads(capsys.readouterr().out)["evidence"]["written"] is True


REFUSAL = {"argv": ["--skill", "demo", "--baseline-on", "f", "--jobs", "1"], "gate": {"f": {"pass_env": ["FLOORKEY"]}},
           "auth_q_without_f": 9}


def refused_event(tmp_path, monkeypatch, capsys, change):
    monkeypatch.setenv("FLOORKEY", "floorkey-value")
    code, out, err = event(tmp_path, monkeypatch, capsys, change=change, **REFUSAL)
    lines = [line for line in err.splitlines() if line.startswith("KEY REFUSED")]
    assert code == 1 and len(lines) == 2
    return out, err, lines


def test_a_refused_key_with_the_folder_unchanged_says_that_resume_stops_working_on_a_change(tmp_path, monkeypatch, capsys):
    out, err, (during, final) = refused_event(tmp_path, monkeypatch, capsys, change=False)
    assert during.endswith("; how to run what is left is said when the event ends (if the event is stopped before it ends, "
                           f"`{PREFIX}--resume {out['iteration_dir']}` runs what is left). That command is refused once the "
                           "skill folder changes.")
    assert final.endswith(", then start the new event(s) named above.")


def test_a_refused_key_after_the_folder_changed_names_no_resume(tmp_path, monkeypatch, capsys):
    out, err, (during, final) = refused_event(tmp_path, monkeypatch, capsys, change=True)
    assert out["evidence"]["written"] is False and "--resume" not in err
    assert during.endswith("Store a valid key under that name; how to run what is left is said when the event ends.")
    assert final.endswith("Store a valid key under that name, then start the new event(s) named above.")


def test_a_folder_that_cannot_be_hashed_counts_as_changed():
    class Status:
        def content_hash(self, folder):
            raise OSError("gone")
    assert er.folder_changed(Status(), "x", "0" * 64) is True


@pytest.mark.parametrize("restore", [None, True], ids=["unchanged", "changed and put back"])
def test_a_folder_that_is_as_it_started_still_names_resume(tmp_path, monkeypatch, capsys, restore):
    argv = ["--skill", "demo", "--scratch", "--jobs", "1"]
    code, out, err = event(tmp_path, monkeypatch, capsys, argv, change=bool(restore), restore=bool(restore), fail_q_with_m=9)
    assert code == 1 and f"--resume {out['iteration_dir']}" in err and CHANGED not in err


# --- an open event, not a trial: close it first (part 2) ------------------------------------------------------------------------

OPEN = {"full": "fail_q_with_m", "partial": "fail_q_with_m", "quick": "fail_q_with_m"}  # a failed run of the lead model
FOLDER = "evals-workspace/demo/iteration-1"
CLOSE = ["--close", FOLDER]


def open_event(tmp_path, monkeypatch, capsys, kind, change=True, **markers):
    monkeypatch.chdir(tmp_path)  # the printed commands are run from the root
    argv = KINDS[kind][0]
    code, out, err = event(tmp_path, monkeypatch, capsys, argv, change=change, **{OPEN[kind]: 99, **markers})
    assert code == 1 and out["evidence"]["written"] is False and out["iteration_dir"] == FOLDER
    return out, err, KINDS[kind][2]


def refused(capsys, argv):
    with pytest.raises(SystemExit) as e:
        er.main(argv)
    assert e.value.code == 2
    return capsys.readouterr().err


def run_printed(tmp_path, capsys, commands):
    """Run the two printed commands in order: the close, with no runner call, then the new event, which writes its evidence."""
    close, new = commands
    before = t.calls(tmp_path)
    assert er.main(close) == 0
    assert t.calls(tmp_path) == before
    capsys.readouterr()
    clear_markers(tmp_path)
    assert er.main(new) == 0
    assert json.loads(capsys.readouterr().out)["evidence"]["written"] is True


@pytest.mark.parametrize("kind", KINDS)
def test_an_open_event_names_the_close_and_then_the_new_event_when_it_ends(tmp_path, monkeypatch, capsys, kind):
    out, err, expected = open_event(tmp_path, monkeypatch, capsys, kind)
    incomplete, = [line for line in err.splitlines() if line.startswith("INCOMPLETE:")]
    reason = out["evidence"]["reason"]
    for text in (reason, incomplete):
        assert named(text) == [CLOSE, expected] and "leaves a visible record" in text
    assert "--resume" not in err and "--resume" not in reason and benchmark(tmp_path, out)["evidence"]["reason"] == reason
    run_printed(tmp_path, capsys, named(incomplete))


@pytest.mark.parametrize("kind", KINDS)
def test_the_refused_resume_of_an_open_event_names_the_close_and_then_the_new_event(tmp_path, monkeypatch, capsys, kind):
    _, _, expected = open_event(tmp_path, monkeypatch, capsys, kind)
    err = refused(capsys, ["--resume", FOLDER])
    assert "the skill folder changed since the event" in err and "leaves a visible record" in err
    assert named(err) == [CLOSE, expected]
    run_printed(tmp_path, capsys, named(err))


@pytest.mark.parametrize("kind", KINDS)
def test_the_refused_new_event_names_the_close_and_then_itself(tmp_path, monkeypatch, capsys, kind):
    argv = KINDS[kind][0]
    _, _, expected = open_event(tmp_path, monkeypatch, capsys, kind)
    err = refused(capsys, argv)
    assert named(err) == [CLOSE, expected] and "leaves a visible record" in err and "--resume" not in err
    run_printed(tmp_path, capsys, named(err))


def test_a_refused_key_in_an_open_event_names_the_close_in_its_final_line(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TOKEN", "token-value")
    code, out, err = event(tmp_path, monkeypatch, capsys, ["--skill", "demo", "--jobs", "1"], gate={"m": {"pass_env": ["TOKEN"]}},
                           auth_q_with_m=9)
    assert code == 1 and "--resume" not in err
    during, final = [line for line in err.splitlines() if line.startswith("KEY REFUSED")]
    assert during.endswith("; how to run what is left is said when the event ends.")
    assert named(final)[0] == CLOSE and named(final)[1][:2] == ["--skill", "demo"] and "leaves a visible record" in final


@pytest.mark.parametrize("trial", [False, True], ids=["complete", "trial"])
def test_the_refused_resume_of_an_event_that_is_not_in_the_way_names_the_new_event_alone(tmp_path, monkeypatch, capsys, trial):
    argv = ["--skill", "demo"] + (["--scratch"] if trial else [])
    monkeypatch.chdir(tmp_path)
    event(tmp_path, monkeypatch, capsys, argv, **{"fail_q_with_m" if trial else "fail_q_with_f": 9})
    err = refused(capsys, ["--resume", FOLDER])
    assert "--close" not in err
    if trial:
        assert [c[:2] for c in named(err)] == [["--skill", "demo"]]
    else:  # its end left the record of a dropped test
        assert "was closed with a record of a dropped test" in err and "start a new event" in err


def test_an_open_event_with_the_folder_unchanged_says_what_it_said(tmp_path, monkeypatch, capsys):
    out, err, _ = open_event(tmp_path, monkeypatch, capsys, "full", change=False)
    assert out["evidence"]["reason"] == (f"the event is incomplete: resume it (--resume {FOLDER}), or give it up and keep its "
                                         f"runs (--close {FOLDER})")
    assert f"Run them again, and only them, with: python3 evals/eval_run.py --resume {FOLDER} (a run still failing after 3 " in err
    assert refused(capsys, ["--skill", "demo"]) == (
        f"Error: the event {FOLDER} of demo is open: resume it (--resume {FOLDER}) or, to give it up, close it "
        f"(--close {FOLDER}), which writes its runs as an incomplete event. No new event of the skill starts while "
        "one is open: a test that goes badly is not drawn again.\n")


# --- an event behind the extra CA: the variable is no option, so the messages name it ---------------------------------------------

CA_NOTE = "Set WB_EVAL_EXTRA_CA for the new event"


@pytest.mark.parametrize("evidence", [True, False], ids=["evidence", "trial"])
def test_an_event_behind_the_extra_ca_names_its_variable_in_every_message(tmp_path, monkeypatch, capsys, evidence):
    skill = t.control_demo(tmp_path, monkeypatch, fail_q_with_m=99)
    t.configure_gate(tmp_path, **({"extra_ca_evidence": True} if evidence else {}))
    monkeypatch.chdir(tmp_path)
    t.in_ca_mode(monkeypatch)
    stop = change_during(monkeypatch, skill)
    assert er.main(["--skill", "demo"]) == 1
    stop()
    captured = capsys.readouterr()
    incomplete, = [line for line in captured.err.splitlines() if line.startswith("INCOMPLETE:")]
    texts = [incomplete, refused(capsys, ["--resume", FOLDER])]
    if evidence:  # a trial is not in the way of a new event, and has no evidence reason of its own
        texts += [json.loads(captured.out)["evidence"]["reason"], refused(capsys, ["--skill", "demo"])]
    assert all(text.count(CA_NOTE) == 1 for text in texts), texts
    monkeypatch.delenv("WB_EVAL_EXTRA_CA")  # the event says it, not the shell of the refused resume or of the close
    assert CA_NOTE in refused(capsys, ["--resume", FOLDER])
    assert er.main(CLOSE) == 0
    assert CA_NOTE in capsys.readouterr().err or not evidence
    assert "extra_ca" not in json.loads((tmp_path / FOLDER / "event.json").read_text())["options"]


def test_an_event_with_no_extra_ca_does_not_name_the_variable(tmp_path, monkeypatch, capsys):
    out, err, _ = open_event(tmp_path, monkeypatch, capsys, "full")
    assert "WB_EVAL_EXTRA_CA" not in err + out["evidence"]["reason"] + refused(capsys, ["--resume", FOLDER])


def test_the_new_event_of_a_changed_web_case_behind_the_extra_ca_is_the_named_one(tmp_path, monkeypatch, capsys):
    skill = t.write_demo(tmp_path, monkeypatch, t.FAKE, t.WEB_AND_PLAIN)
    t.configure_gate(tmp_path, web_cases={"demo": [1]}, extra_ca_evidence=True)
    monkeypatch.chdir(tmp_path)
    t.in_ca_mode(monkeypatch)
    stop = change_during(monkeypatch, skill)
    er.main(["--skill", "demo", "--cases", "1"])
    stop()
    reason = json.loads(capsys.readouterr().out)["evidence"]["reason"]
    assert CA_NOTE in reason
    command = named(reason)[-1]
    assert command[:4] == ["--skill", "demo", "--cases", "1"]
    if len(named(reason)) == 2:
        assert er.main(named(reason)[0]) == 0
        capsys.readouterr()
    assert er.main(command) == 0
    assert json.loads(capsys.readouterr().out)["evidence"]["written"] is True
