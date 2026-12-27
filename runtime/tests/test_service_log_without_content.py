"""The logs of the local service and of the MCP server keep no words of the content in an error (RUN-OUT-3): an error nobody expected is its type and
place, and so is the one behind it (runtime/error_place.py).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_service_log_without_content.py
"""
from __future__ import annotations

import ast
import errno
import http.client
import io
import json
import re
import subprocess
import sys
import threading
import time
import types

import pytest

import standin_tree as st
import test_mcp as tm
from test_effects import gate_project, provider_calls, tree  # noqa: F401  (the fixtures the two imports below read)
from test_service import Standin, WAIT, api, call, headers_for, run_serve, wait_job, world  # noqa: F401  (world: the service's fixture)

ops = st.load("ops")
ops_core = st.load("ops_core")
service = st.load("service")
mcp = st.load("mcp")

MARK = "Zanzibar"                    # planted in a message, in the error behind it and in a path: it must be in no log and no answer
THIS = "test_service_log_without_content.py"


def error_place():
    return st.load("error_place")


def raised(fn) -> BaseException:
    try:
        fn()
    except BaseException as e:
        return e
    raise AssertionError("nothing was raised")


def chained():
    try:
        raise KeyError(f"{MARK} cause")
    except KeyError as cause:
        raise RuntimeError(f"the invoice of {MARK}") from cause


def by_context():
    try:
        raise KeyError(f"{MARK} context")
    except KeyError:
        raise ValueError(f"plain {MARK}")


def from_none():
    try:
        raise KeyError(f"{MARK} hidden")
    except KeyError:
        raise ValueError("plain") from None


def a_missing_file():
    open(f"/nowhere/{MARK}/note.md")


# --- the leaf ---------------------------------------------------------------------------------------------------------


def test_a_place_is_the_type_and_the_last_calls_and_never_the_message():
    def down(n):
        if n:
            down(n - 1)
        else:
            raise KeyError(MARK)

    said = error_place().place(raised(lambda: down(12)))
    assert re.fullmatch(rf"KeyError at ({THIS}:\d+ > ){{7}}{THIS}:\d+", said), said      # eight calls, as ops_core.place named them
    said = error_place().place(raised(a_missing_file))
    assert re.fullmatch(rf"FileNotFoundError ENOENT at {THIS}:\d+( > {THIS}:\d+)+", said) and MARK not in said, said
    assert error_place().place(KeyError(MARK)) == "KeyError"                              # never raised: no call to name
    assert error_place().place(OSError(errno.ENOSPC, MARK)) == "OSError ENOSPC"


def test_a_trail_names_the_error_behind_by_raise_from_and_by_context_and_respects_from_none():
    for make, expected in ((chained, ("RuntimeError", "KeyError")), (by_context, ("ValueError", "KeyError")), (from_none, ("ValueError",))):
        said = error_place().trail(raised(make))
        assert [part.split()[0] for part in said.split("; from ")] == list(expected), said
        assert all(f" at {THIS}:" in part for part in said.split("; from ")), said
        assert MARK not in said and "\n" not in said, said


def test_an_error_behind_that_is_false_to_a_test_of_truth_is_still_named():
    class Empty(Exception):
        def __len__(self):
            return 0

    error = RuntimeError(MARK)
    error.__cause__ = Empty(MARK)
    assert error_place().trail(error) == "RuntimeError; from Empty"


def test_a_trail_of_a_chain_that_loops_or_of_an_endless_recursion_is_bounded():
    first, second = KeyError(MARK), ValueError(MARK)
    first.__cause__, second.__cause__ = second, first
    assert error_place().trail(first) == "KeyError; from ValueError"
    head = error = RuntimeError(MARK)
    for _ in range(20):
        error.__cause__ = error = KeyError(MARK)
    assert error_place().trail(head).count("; from ") == 4

    def forever():
        forever()

    said = error_place().trail(raised(forever))
    assert said.startswith("RecursionError at ") and said.count(" > ") == 59 and len(said) < 4000, len(said)


def test_a_file_with_an_odd_name_is_unknown():
    for name in (f"/x/{MARK} owes us.py", f"/x/{MARK}\n.py", "<frozen " + MARK + ">"):
        said = error_place().place(raised(lambda: exec(compile("1 / 0", name, "exec"))))      # security-scan: allow dynamic-eval -- a fixed line of this test, to make a call in a file with an odd name
        assert said.endswith(" > unknown:1") and MARK not in said, said


class BadErrno(OSError):
    @property
    def errno(self):
        raise RuntimeError(MARK)


def odd_errors():
    """Errors whose own parts would break, or fill, the line that says them."""
    return (OSError([MARK], "x"), BadErrno(2, MARK), type(f"{MARK} owes\nus", (Exception,), {})(), type("Z" * 40000, (Exception,), {})())


def test_saying_an_error_never_raises_and_takes_nothing_odd_from_it():
    for error in odd_errors():
        for say in (error_place().place, error_place().trail):
            said = say(error)
            assert MARK not in said and "\n" not in said and len(said) < 100, (type(error).__name__[:20], said[:200])
    assert error_place().place(OSError([MARK], "x")) == "OSError"      # a system's word only for a number
    behind = KeyError(MARK)
    behind.__cause__ = BadErrno(2, MARK)
    assert error_place().trail(behind) == "KeyError; from unknown"


def test_the_leaf_imports_nothing_of_the_runtime_and_the_layer_reads_its_place():
    tree = ast.parse((st.RUNTIME / "error_place.py").read_text(encoding="utf-8"))
    imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert imported == {"__future__", "errno", "os", "re", "sys", "threading", "traceback"}
    assert ops_core.place is ops_core.error_place.place and ops_core.PLACES == ops_core.error_place.PLACES == 8


# --- the two shells ---------------------------------------------------------------------------------------------------


def places_only(lines, *types) -> str:
    """The log names each type and the calls of this file, and holds nothing that was planted."""
    text = "\n".join(lines)
    assert MARK not in text and "Traceback" not in text, text
    for kind in types:
        assert re.search(rf"{kind} at [^;]*{THIS}:\d+", text), (kind, text)
    return text


def breaking(make):
    return lambda *args, **kwargs: make()


BROKEN = ((chained, ("RuntimeError", "KeyError")), (by_context, ("ValueError", "KeyError")), (a_missing_file, ("FileNotFoundError ENOENT",)))


@pytest.mark.parametrize("make, types", BROKEN)
def test_a_request_that_breaks_is_logged_by_type_and_place(world, make, types):
    world.fake.answers["pending"] = breaking(make)
    status, _, body = call(world, "GET", api(world, "/pending/7"))
    assert status == 500 and body == {"error": "internal", "message": "internal error"}
    [line] = world.lines
    assert line.startswith("internal error: ") and "\n" not in line
    places_only(world.lines, *types)


@pytest.mark.parametrize("make, types", BROKEN)
def test_an_upload_that_breaks_is_logged_by_type_and_place(world, make, types):
    world.fake.answers["media_in"] = breaking(make)
    headers = {**headers_for("POST", b"x" * 4), "Content-Type": "video/mp4"}
    status, _, payload = service.handle_stream(world.svc, "POST", api(world, "/media"), headers, io.BytesIO(b"x" * 4), 4)
    assert status == 500 and MARK.encode() not in payload
    [line] = world.lines
    assert line.startswith("internal error: ")
    places_only(world.lines, *types)


def test_a_job_of_the_service_that_breaks_is_logged_by_type_and_place_and_its_route_stays_clean(world):
    world.fake.answers["sync"] = breaking(chained)
    status, _, started = call(world, "POST", api(world, "/sync"), {})
    assert status == 202
    job = wait_job(world, started["job"])
    assert job["error"] == {"error": "internal", "message": "internal error", "status": 500} and MARK not in json.dumps(job)
    [line] = [line for line in world.lines if " failed: " in line]
    assert line.startswith(f"job {started['job']} (sync) failed: ") and "\n" not in line
    places_only(world.lines, "RuntimeError", "KeyError")


def mcp_server(tmp_path):
    fake = Standin(tmp_path / "data")
    folder = tmp_path / "alpha"
    folder.mkdir()
    lines = []
    server = mcp.Server(fake, [{"id": mcp.project_id(str(folder)), "name": "alpha", "path": str(folder)}], log=lines.append, grace=0.05)
    return types.SimpleNamespace(server=server, fake=fake, lines=lines)


def test_an_mcp_request_and_an_mcp_job_that_break_are_logged_by_type_and_place(tmp_path):
    w = mcp_server(tmp_path)
    w.fake.answers["status"] = breaking(chained)
    answer = tm.tool(w.server, "status")
    assert answer["error"]["message"] == "internal error" and MARK not in json.dumps(answer)
    assert any(line.startswith("internal error: RuntimeError at ") for line in w.lines)
    places_only(w.lines, "RuntimeError", "KeyError")
    w.lines.clear()
    w.fake.answers["say"] = breaking(by_context)
    answer = tm.tool(w.server, "say", {"text": "x"})
    deadline = time.monotonic() + WAIT
    while not any(" failed: " in line for line in w.lines) and time.monotonic() < deadline:
        time.sleep(0.01)
    assert MARK not in json.dumps(answer)
    places_only(w.lines, "ValueError", "KeyError")


def rounds(world, op, answer, calls=4):
    """The loop `op` run until it has called `calls` times (each round calls once for each of the two projects)."""
    seen, done = [], threading.Event()

    def call_(*args, **kwargs):
        seen.append(1)
        if len(seen) >= calls:
            done.set()
        return answer(*args, **kwargs)

    if op == "reap":
        world.fake.reap = call_
        loop_op = "dispatch"
    else:
        world.fake.answers[op] = call_
        loop_op = op
    stop = threading.Event()
    runner = threading.Thread(target=service.dispatch_loop, args=(world.svc, 0.01, stop, loop_op))
    runner.start()
    assert done.wait(WAIT)
    stop.set()
    runner.join(WAIT)
    assert not runner.is_alive()


@pytest.mark.parametrize("op", ("dispatch", "poll", "route_queued"))
def test_a_loop_that_breaks_logs_type_and_place_once_for_each_project(world, op):
    rounds(world, op, breaking(chained))
    assert [line.split(":")[0] for line in world.lines] == [f"{op} of {p['id']}" for p in world.projects], world.lines
    places_only(world.lines, "RuntimeError", "KeyError")


def test_a_reap_that_breaks_logs_type_and_place(world):
    rounds(world, "reap", breaking(chained), calls=1)
    assert world.lines[0].startswith("reap: RuntimeError at ")
    places_only(world.lines, "RuntimeError", "KeyError")


def test_a_service_check_that_breaks_logs_type_and_place(world):
    world.fake.answers["service_check"] = breaking(chained)
    service.check_projects(world.fake, world.projects[:1], 0, world.lines.append)
    [line] = world.lines
    assert line.startswith("service check of alpha: RuntimeError at ")
    places_only(world.lines, "RuntimeError", "KeyError")


def test_a_stop_of_the_runs_that_breaks_logs_type_and_place(world):
    world.fake.stop_runs = breaking(chained)
    world.svc.end_runs()
    [line] = world.lines
    assert line.startswith("stop_runs failed: RuntimeError at ")
    places_only(world.lines, "RuntimeError", "KeyError")


COMMAND = "python3 /work/openhora/runtime/cli.py accept-config --project /work/northwind-shop --sha256 " + "a" * 64


@pytest.mark.parametrize("error, said", (
    (ops.OpsError(f"the task of {MARK} is not waiting", 1), f"OpsError: the task of {MARK} is not waiting"),       # a reason the platform worded keeps its words
    (ops.OpsError(f"the account {MARK}@mail.example is not listed", 3), f"OpsError: {ops_core.NOT_CONFIGURED}"),
    (ops_core.NotAccepted(f"{MARK} " + "z" * 400 + ". Run: " + COMMAND, 3, next=COMMAND),
     f"NotAccepted: {MARK} " + "z" * 400 + ". Run: " + COMMAND),
))
def test_a_refusal_in_a_loop_or_in_a_reap_keeps_its_words_except_one_of_the_configuration(world, error, said):
    def refuse(*args, **kwargs):
        raise error.with_traceback(None)

    rounds(world, "route_queued", refuse)
    assert world.lines == [f"route_queued of {p['id']}: {said}" for p in world.projects]
    world.lines.clear()
    rounds(world, "reap", refuse, calls=1)
    assert world.lines[0] == f"reap: {said}"


def test_an_error_outside_the_request_is_one_line_in_the_log_the_service_was_given(tmp_path, monkeypatch, capfd):
    """socketserver's own handle_error prints the whole traceback on standard error."""
    project = tmp_path / "alpha"
    project.mkdir()
    run = run_serve(Standin(tmp_path / "data"), [str(project)], service.Server, interface_dir=str(tmp_path))
    try:
        monkeypatch.setattr(service, "handle", breaking(chained))
        connection = http.client.HTTPConnection("127.0.0.1", run.service.port, timeout=WAIT)
        connection.request("GET", "/x")
        with pytest.raises((http.client.HTTPException, ConnectionError)):
            connection.getresponse()
        connection.close()
        deadline = time.monotonic() + WAIT
        while not any("in a request" in line for line in run.logs) and time.monotonic() < deadline:
            time.sleep(0.01)
    finally:
        run.finish()
    [line] = [line for line in run.logs if "internal error" in line]
    assert line.startswith("internal error in a request: RuntimeError at ")
    places_only(run.logs, "RuntimeError", "KeyError")
    assert MARK not in capfd.readouterr().err


START = """
import runpy, sys, threading
sys.path.insert(0, sys.argv[1])
import ops
which, project = sys.argv[2], sys.argv[3]

def thread(kind):
    def breaks():
        raise kind("MARK in a thread")
    t = threading.Thread(target=breaks)
    t.start()
    t.join()

class Removed:
    def __del__(self):
        raise KeyError("MARK while removed")

def behind():
    try:
        raise KeyError("MARK behind the start")
    except KeyError as cause:
        raise ValueError("MARK at the start") from cause

def config(path):
    thread(RuntimeError)
    thread(SystemExit)
    removed = Removed()
    del removed
    behind()

ops.config = config
sys.argv = [which, "--project", project, *sys.argv[4:]]
runpy.run_path(sys.path[0] + "/" + which + ".py", run_name="__main__")
"""


@pytest.mark.parametrize("which", ("service", "mcp", "messaging"))
def test_the_real_start_of_a_shell_keeps_what_nothing_caught_without_words(tmp_path, which):
    """The main program, a thread and a finalizer: Python's own hooks print the message and the source line."""
    more = ["--platform", "chirp", "--state-dir", str(tmp_path / "state")] if which == "messaging" else []      # the bridge: its standard error is the service's log
    done = subprocess.run([sys.executable, "-c", START.replace("MARK", MARK), str(st.RUNTIME), which, str(tmp_path), *more],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    said = done.stderr.splitlines()
    assert done.returncode == 1 and done.stdout == "", done.stderr
    assert [line.split(":")[0] for line in said] == ["internal error in a thread", "internal error while an object was removed", "internal error"], done.stderr
    assert MARK not in done.stderr
    assert "; from KeyError at " in said[2], said[2]
    assert all(re.search(rf": {kind} at .*<?\w", line) for kind, line in zip(("RuntimeError", "KeyError", "ValueError"), said)), done.stderr


def test_a_hook_that_is_given_no_error_still_names_its_type(monkeypatch):
    for module, name in ((sys, "excepthook"), (threading, "excepthook"), (sys, "unraisablehook")):
        monkeypatch.setattr(module, name, getattr(module, name))
    lines = []
    error_place().quiet(lines.append)
    sys.unraisablehook(types.SimpleNamespace(exc_type=KeyError, exc_value=None))
    threading.excepthook(types.SimpleNamespace(exc_type=OSError, exc_value=None))
    assert lines == ["internal error while an object was removed: KeyError", "internal error in a thread: OSError"]


def test_the_request_line_names_a_route_or_a_served_file_and_no_other_path():
    line = service.request_line
    assert line("GET", f"/api/v1/projects?q={MARK}", 200, 0) == "GET /api/v1/projects 200 0ms"
    assert line("GET", "/api/v1/projects/000000000000/pending/7", 404, 0) == "GET /api/v1/projects/000000000000/pending/7 404 0ms"
    assert line("GET", "/js/app.js", 200, 0) == "GET /js/app.js 200 0ms"
    for path, status in ((f"/{MARK}%20owes%20us", 404), (f"/api/v1/{MARK}", 401), (f"/{MARK}", 403), (f"/api/v1/projects/{MARK}", 404),
                         (f"/{MARK}", 405), (f"/api/v1/{MARK}", 500)):
        assert line("GET", path, status, 0) == f"GET (another path) {status} 0ms"


def test_the_mcp_log_names_a_method_it_knows_and_no_other(tmp_path):
    w = mcp_server(tmp_path)
    answers = tm.talk(w.server, tm.rpc(f"the invoice of {MARK}", None, 4), tm.rpc("ping", None, 5), tm.rpc("tools/list", None, 6),
                      tm.rpc("notifications/cancelled", {}, None))
    assert answers[0]["error"]["code"] == -32601
    assert [line.split()[0] for line in w.lines] == ["initialize", "notifications/initialized", "?", "ping", "tools/list", "notifications/cancelled"]
    assert MARK not in "\n".join(w.lines)


@pytest.mark.parametrize("error", odd_errors()[:2])
def test_a_job_ends_and_frees_its_slot_whatever_its_error_and_the_log_do(world, error):
    def breaks_(*args, **kwargs):
        raise error

    def log_raises(kind):
        def log(line):
            raise kind("the log is closed")
        return log

    for log in (world.lines.append, *map(log_raises, (ValueError, SystemExit, KeyboardInterrupt))):
        world.svc.log = log
        world.fake.answers["say"] = breaks_
        status, _, started = call(world, "POST", api(world, "/conversation"), {"text": "x"})
        assert status == 202
        job = wait_job(world, started["job"])
        assert job["state"] == "failed" and job["error"] == {"error": "internal", "message": "internal error", "status": 500}
        assert not world.svc.exclusive
    assert MARK not in "\n".join(world.lines)


def test_the_loops_line_holds_no_control_character_and_a_not_accepted_refusal_keeps_its_maximum():
    assert service.fault_text(ops.OpsError("one\ntwo\x1bthree", 1)) == "OpsError: one two three"
    assert service.fault_text(ops_core.NotAccepted("x" * 7000, 3, next="y")) == "NotAccepted: " + "x" * 6000
