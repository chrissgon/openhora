"""Tests of what a skill's run started by the platform leaves in `<data_dir>/task-runs/children/`, and of what the run's record keeps of an error nobody
expected (RUN-OUT, #1411): ids, closed words and counts in the file, never a line the model wrote or the message of an error. The child is a real process that
the real `ops_runs.spawn` starts: a small `cli.py` in the stand-in tree points the real one at that tree and its stand-in adapter. No model, no container,
no network.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_run_output.py
"""
from __future__ import annotations

import json
import os
import runpy
from pathlib import Path

import pytest

import standin_tree as st

lab, ops, ops_core, ops_runs, ops_task_run, phrases, refusal_note = (
    st.load(name) for name in ("lab", "ops", "ops_core", "ops_runs", "ops_task_run", "phrases", "refusal_note"))

QUOTED = "Zanzibar invoice for marta@client.example"
CLI = '''\
import os, sys
from pathlib import Path
sys.path[:0] = [{tests!r}, os.path.join({repo!r}, "runtime")]
import pytest
import standin_tree as st

lab, core, runs, task_run, cli = (st.load(n) for n in ("lab", "ops_core", "ops_runs", "ops_task_run", "cli"))
st.build(Path({scratch!r}), pytest.MonkeyPatch(), lab)      # the patches of the stand-in lab; its own tree is not used
lab.load().ROOT = core.ROOT = {tree!r}


def breaks(*args, **kwargs):
    try:
        raise KeyError({quoted!r})
    except KeyError:
        raise ValueError({quoted!r} + "\\n" + {quoted!r})


where = os.environ.get("RUN_OUT_BREAKS")
if where == "run":
    lab.run_skill = breaks
elif where == "return":
    task_run.workcopy.returning = breaks
elif where == "start":
    task_run._prepare_run = lambda *args: (_ for _ in ()).throw(KeyError({quoted!r}))
elif where == "use":
    runs._record = lambda args: runs.subprocess.CompletedProcess(args, 7, "", {quoted!r})
sys.exit(cli.main())
'''


@pytest.fixture
def world(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    tree, project = built["tree"], built["project"]
    monkeypatch.setattr(ops_core, "ROOT", str(tree))
    (tree / "flows" / "one.json").write_text(json.dumps({"flow": "one", "title": "One", "tasks": [
        {"key": "profile", "skill": "demo-writes", "title": "Profile", "text": "choose the profile."}]}), encoding="utf-8")
    script = built["adapter"] / "run-prompt.sh"      # the run also changes a line of the state file that is not its own, which is refused, and leaves its environment
    script.write_text(st.ADAPTER.replace("  demo-writes)\n", "  demo-writes)\n    env > \"$here/env.txt\"\n    sed -i 's/^# .*/# Zanzibar/' \"$cwd/docs/workbench/state.md\"\n", 1), encoding="utf-8")
    (project / "docs" / "business").mkdir(parents=True)
    (project / "docs" / "business" / "market.md").write_text("# Market analysis\n\n- Owner: demo-asks\n- Status: draft\n", encoding="utf-8")
    (tree / "runtime").mkdir(exist_ok=True)
    scratch = tmp_path / "child"
    scratch.mkdir()
    (tree / "runtime" / "cli.py").write_text(CLI.format(tests=str(Path(__file__).parent), repo=str(st.REPO), scratch=str(scratch), tree=str(tree), quoted=QUOTED), encoding="utf-8")
    path = str(project)
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    request = ops.request(path, "Invented request.", "one")["request"]
    ctx = ops_core.context(path)
    [task] = [t["id"] for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] == request]
    return {**built, "path": path, "task": task, "tmp": tmp_path}


def started(world, monkeypatch, breaks=None):
    """The real spawn of the task's run, waited for. Returns (exit code, the .out, the .err)."""
    if breaks:
        monkeypatch.setenv("RUN_OUT_BREAKS", breaks)
    cfg = ops_core.context(world["path"])["cfg"]
    proc = world["real_spawn"](cfg, world["path"], world["task"])
    try:
        code = proc.wait(timeout=120)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    folder = Path(cfg["data_dir"]) / "task-runs" / "children"
    (out,), (err,) = folder.glob("*.out"), folder.glob("*.err")
    return code, out.read_text(encoding="utf-8"), err.read_text(encoding="utf-8")


def row(world):
    ctx = ops_core.context(world["path"])
    return ctx["store"].task_get(ctx["conn"], world["task"])


def quoted(*texts):
    return [word for word in ("Zanzibar", "marta") for text in texts if word in text]


def test_a_run_that_ends_well_leaves_ids_words_and_counts(world, monkeypatch):
    code, out, err = started(world, monkeypatch)
    result = json.loads(out)
    assert code == 0 and (result["ran"], result["status"], result["task_state"]) == (world["task"], "ok", "waiting"), (out, err)
    assert result["state"]["rejected"] >= 1 and result["returned"] == 2 and not quoted(out, err)
    assert set(result) <= {*ops_runs.CHILD_KEYS, *ops_runs.CHILD_COUNTS, "reason", "failure", "routing", "state", "documents"}
    payload = ops.pending(world["path"], result["pending_id"])["payload"]
    assert "Zanzibar" in json.dumps(payload["state"])      # the person reads it in the decision


def test_what_the_run_starts_does_not_see_who_started_it(world, monkeypatch):
    """The recorder of a use is started with the whole environment of the run's process, so it would see the variable; the adapter gets a list of its own."""
    seen = world["tmp"] / "seen.txt"
    (world["tree"] / "scripts").mkdir(exist_ok=True)
    (world["tree"] / "scripts" / "evidence.py").write_text(f"import os\nopen({str(seen)!r}, 'w').write('\\n'.join(os.environ))\nprint('0a1b2c3d')\n", encoding="utf-8")
    monkeypatch.setenv("KEPT_FOR_THE_TEST", "1")
    _code, out, _err = started(world, monkeypatch)
    names = seen.read_text(encoding="utf-8").splitlines()
    assert json.loads(out)["use"] == "0a1b2c3d" and "KEPT_FOR_THE_TEST" in names and ops_runs.STARTED_BY not in names
    assert ops_runs.STARTED_BY not in (world["adapter"] / "env.txt").read_text(encoding="utf-8")


def test_a_step_is_never_given_the_variable_even_when_the_dispatchers_own_process_has_it(world, monkeypatch):
    given = {}

    class Popen:
        def __init__(self, argv, env=None, **_kwargs):
            given[argv[2]] = env.get(ops_runs.STARTED_BY)

        def poll(self):
            return 0
    monkeypatch.setenv(ops_runs.STARTED_BY, "typed")
    monkeypatch.setattr(ops_runs.subprocess, "Popen", Popen)
    cfg = ops_core.context(world["path"])["cfg"]
    for verb in ("run-step", "run-task"):
        world["real_spawn"](cfg, world["path"], world["task"], verb)
    assert given == {"run-step": None, "run-task": ops_runs.DISPATCHER}


def test_an_error_nobody_expected_leaves_its_type_and_place_in_the_file_and_in_the_record(world, monkeypatch):
    code, out, err = started(world, monkeypatch, "run")
    result = json.loads(out)
    assert code == 0 and result["failure"] == {"kind": "internal"} and result["task_state"] == "failed"
    assert "ValueError at ops_task_run.py:" in err and "Traceback" not in err and not quoted(out, err)
    ctx, note = ops_core.context(world["path"]), row(world)["note"]
    [run] = ctx["store"].task_runs_list(ctx["conn"], world["task"])
    assert note == run["error"] and not quoted(json.dumps(run, default=str), note) and str(world["tree"]) not in note
    assert note.startswith("This task stopped because of an unexpected error. Ask for it again. ") and "ValueError at ops_task_run.py:" in note


def test_an_error_in_the_return_of_the_files_leaves_no_message(world, monkeypatch):
    code, out, err = started(world, monkeypatch, "return")
    assert code == 1 and out == "" and "ValueError at " in err and "ops_task_run.py:" in err and "Traceback" not in err and not quoted(err)


def test_a_run_that_could_not_start_leaves_no_message_in_the_file_or_in_the_note(world, monkeypatch):
    code, out, err = started(world, monkeypatch, "start")
    assert code == 1 and out == "" and "could not start (KeyError)" in err and not quoted(err)
    assert "KeyError at " in row(world)["note"] and not quoted(row(world)["note"])


def test_an_error_the_lab_wraps_leaves_no_message_in_the_note_or_in_the_record(world, monkeypatch):
    """RUN-OUT-2 (#1416): the lab's reason keeps its kind first, which the round reads (ops_round.STOPPING_REASONS), and its place."""
    monkeypatch.setattr(lab, "_copy_in", lambda *args: (_ for _ in ()).throw(OSError(28, QUOTED, f"/data/{QUOTED}")))
    reason = ops.run_task(world["path"], world["task"])["failure"]["reason"]
    ctx = ops_core.context(world["path"])
    assert reason.startswith("container: the run could not be prepared or started: OSError ENOSPC at ") and row(world)["note"] == reason
    assert not quoted("\n".join(ctx["conn"].iterdump()))


SAID = "the project's files stayed busy: try again"
REFUSALS = {"ops": lambda: ops_core.OpsError(SAID, 1), "manifest": lambda: ops_task_run.manifest.ManifestError(SAID),
            "skill": lambda: ops_task_run.skill_meta.SkillError(SAID), "lab": lambda: lab.LabError("config", SAID)}


@pytest.mark.parametrize("where, kind", [("_prepare_run", kind) for kind in REFUSALS] + [("run_skill", kind) for kind in ("ops", "manifest", "lab")])
def test_a_refusal_the_platform_words_itself_stays_in_the_note(world, monkeypatch, where, kind):
    def busy(*args, **kwargs):
        raise REFUSALS[kind]()
    monkeypatch.setattr(ops_task_run if where == "_prepare_run" else lab, where, busy)
    if where == "_prepare_run":
        with pytest.raises(ops_core.OpsError, match="stayed busy"):
            ops.run_task(world["path"], world["task"])
    else:
        assert "stayed busy" in ops.run_task(world["path"], world["task"])["failure"]["reason"]
    assert SAID in row(world)["note"] and "unexpected" not in row(world)["note"]


@pytest.mark.parametrize("error", [ops_core.OpsError("busy", 1), ValueError(QUOTED)])
def test_the_attempts_an_error_carries_are_recorded_and_the_person_who_typed_the_run_sees_its_traceback(world, monkeypatch, capsys, error):
    error.attempts = 2

    def breaks(*args, **kwargs):
        raise error
    monkeypatch.setattr(lab, "run_skill", breaks)
    ops.run_task(world["path"], world["task"])
    ctx = ops_core.context(world["path"])
    [run] = ctx["store"].task_runs_list(ctx["conn"], world["task"])
    assert run["attempts"] == 2 and "Traceback" in capsys.readouterr().err


def test_a_refused_child_exits_4_with_a_fixed_sentence_and_a_changed_configuration_is_one_sentence(world, monkeypatch):
    ctx = ops_core.context(world["path"])
    ctx["store"].task_claim(ctx["conn"], world["task"])
    ctx["store"].task_fail_orphans(ctx["conn"], [world["task"]], [], "stopped")
    code, out, err = started(world, monkeypatch)
    assert (code, json.loads(out)["ran"], json.loads(out)["reason"], err) == (4, None, ops_runs.NOT_READY, "")
    config = Path(world["path"]) / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text(encoding="utf-8")), "accounts": {"google": {"address": "marta@client.example"}}}), encoding="utf-8")
    monkeypatch.setenv(ops_runs.STARTED_BY, ops_runs.DISPATCHER)
    with pytest.raises(ops_core.OpsError) as refused:
        ops.run_task(world["path"], world["task"])
    assert refused.value.code == 3 and str(refused.value) == ops_core.NOT_CONFIGURED


def test_a_recorder_that_fails_is_named_by_its_exit_code(world, monkeypatch):
    code, _out, err = started(world, monkeypatch, "use")
    assert code == 0 and "could not be recorded: exit 7" in err and not quoted(err)


@pytest.mark.parametrize("value", [None, "", "1", "DISPATCHER"])
def test_a_typed_run_keeps_the_whole_answer_and_its_record_holds_no_message(world, monkeypatch, capsys, value):
    if value is not None:
        monkeypatch.setenv(ops_runs.STARTED_BY, value)

    def breaks(*args, **kwargs):
        raise ValueError(QUOTED)
    monkeypatch.setattr(lab, "run_skill", breaks)
    out = ops.run_task(world["path"], world["task"])
    assert isinstance(out["left_out"], list) and out["routing"]["reasons"] is not None and "ValueError at ops_task_run.py:" in out["failure"]["reason"]
    assert QUOTED in capsys.readouterr().err and not quoted(row(world)["note"])      # the terminal of the person who typed it


def test_run_next_is_the_persons_own_start_whatever_the_variable_says(world, monkeypatch):
    monkeypatch.setenv(ops_runs.STARTED_BY, ops_runs.DISPATCHER)
    out = ops.run_next(world["path"])
    assert "docs/business/icp.md" in [r["path"] for r in out["returned"]] and "Zanzibar" in json.dumps(out["state"]) and ops_runs.STARTED_BY not in os.environ


def test_the_answer_of_a_child_is_a_list_of_what_may_stay():
    out = {"ran": 1, "status": "ok", "a_new_key": QUOTED, "returned": [{"path": QUOTED}], "sources": [{"source": QUOTED}], "failure": {"kind": "timeout", "reason": QUOTED},
           "routing": {"model": "m", "reasons": [QUOTED]}, "state": {"accepted": 2, "rejected": [{"line": QUOTED}]}, "documents": {"failed": [{"reason": QUOTED}]}}
    said = ops_runs._child_answer(out)
    assert not quoted(json.dumps(said)) and said["failure"] == {"kind": "timeout"} and said["routing"]["model"] == "m"
    assert (said["returned"], said["sources"], said["state"], said["documents"]) == (1, 1, {"accepted": 2, "rejected": 1}, {"failed": 1})
    refused = ops_runs._child_answer({"ran": None, "reason": f"task 1 is waiting: {QUOTED}", "held": False, "task": 1, "documents": [{"path": QUOTED}]})
    assert refused == {"ran": None, "held": False, "task": 1}
    assert ops_runs._child_answer({"ran": None, "reason": "cap: runs per day", "held": True, "task": 1})["reason"] == "cap: runs per day"
    assert ops_runs._child_answer({"ran": None, "reason": ops_runs.NOT_READY, "held": False, "task": 1})["reason"] == "no task is ready"
    assert ops_runs._child_answer({"ran": None, "reason": ops_runs.NOT_TAKEN, "documents": []})["reason"] == ops_runs.NOT_TAKEN


def test_status_and_task_say_the_note_in_the_projects_language(world, monkeypatch):
    config = Path(world["path"]) / "docs" / "workbench" / "runtime.json"
    config.write_text(json.dumps({**json.loads(config.read_text(encoding="utf-8")), "language": "pt-BR"}), encoding="utf-8")
    ops.accept_config(world["path"], ops.project_config.load(world["path"])["sha256"])

    def breaks(*args, **kwargs):
        raise ValueError(QUOTED)
    monkeypatch.setattr(lab, "run_skill", breaks)
    ops.run_task(world["path"], world["task"])
    [shown] = [t["note"] for r in ops.status(world["path"])["requests"] for t in r["tasks"] if t["id"] == world["task"]]
    said = phrases.TABLE["pt-BR"]["RUN_UNEXPECTED"].partition("{error}")[0]
    assert shown.startswith(said) and ops.task(world["path"], world["task"], channel="terminal")["task"]["note"] == shown
    assert row(world)["note"].startswith("This task stopped because of an unexpected error.")


# --- the note, as the person reads it ------------------------------------------------------------------------------------------------------------


def failed(note, state="failed"):
    return {"state": state, "note": note, "step_state": None}


def test_the_note_is_said_in_the_persons_language_and_the_place_last():
    note = refusal_note.unexpected("OSError ENOSPC at ops_task_run.py:236 > lab.py:12")
    assert refusal_note.note(failed(note), {"language": "en"}) == note
    said = refusal_note.note(failed(note), {"language": "pt-BR"})
    assert said.startswith("Esta tarefa parou por um erro inesperado. Peça de novo. ") and said.endswith(": OSError ENOSPC at ops_task_run.py:236 > lab.py:12")  # validate: allow english-only -- the Portuguese sentence under test


@pytest.mark.parametrize("change", [lambda n: n + " more", lambda n: n.replace("lab.py", "/home/lab.py"), lambda n: n.replace("ValueError at", "ValueError: Zanzibar at"), lambda n: "x" + n])
def test_a_note_that_is_not_exactly_that_one_is_shown_as_it_is(change):
    note = refusal_note.unexpected("ValueError at lab.py:12")
    assert refusal_note.note(failed(change(note)), {"language": "pt-BR"}) == change(note)
    assert refusal_note.note(failed(note, "ready"), {"language": "pt-BR"}) == note


def test_a_place_names_the_last_calls_and_never_a_path_or_a_message(tmp_path):
    def deep(n):
        if n:
            return deep(n - 1)
        raise OSError(28, QUOTED, "/data/" + QUOTED)
    with pytest.raises(OSError) as found:
        deep(20)
    said = ops_core.place(found.value)
    assert said.startswith("OSError ENOSPC at test_run_output.py:") and said.count(" > ") == ops_core.PLACES - 1 and not quoted(said) and "/" not in said
    assert refusal_note.PLACE.fullmatch(said)
    assert ops_core.place(ValueError(QUOTED)) == "ValueError"
    odd = tmp_path / "Zanzibar invoice.py"
    odd.write_text("raise ValueError('x')\n", encoding="utf-8")
    with pytest.raises(ValueError) as found:
        runpy.run_path(str(odd))
    assert "unknown:1" in ops_core.place(found.value) and not quoted(ops_core.place(found.value))
