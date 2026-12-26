"""Tests of what an error nobody expected leaves of a person's content (RUN-OUT-2, #1416): its type and place, never its message, in the store, on the
output of the process and in the reply; and that a reason the platform words itself stays. Every unexpected error here holds a made-up word in its message, in the
message of the error it came from and, when it is one of the system, in its path. No model, no container, no network.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_errors_without_content.py
"""
from __future__ import annotations

import datetime
import json

import pytest

import standin_tree as st
from test_ask import ask, tree, two  # noqa: F401  (the fixtures)
from test_chat import tree as chat_tree  # noqa: F401
from test_dispatcher_entry import STANDIN_OPS, setup, start  # noqa: F401
from test_simple_route_runs import row, world  # noqa: F401
from test_simple_route_runs import said as route_reply
from test_simple_route_runs import request as asked

MARK = "Zanzibar"
lab, ops, ops_core, ops_simple, simple, changeset, deps = (
    st.load(name) for name in ("lab", "ops", "ops_core", "ops_simple_route", "simple_router", "changeset", "deps"))
ops_sources, flow_files, plan = (st.load(name) for name in ("ops_sources", "flow_files", "plan"))


def breaks(*_args, **_kwargs):
    """An error with the word in its message, its cause and its path."""
    try:
        raise KeyError(MARK)
    except KeyError as cause:
        raise OSError(28, f"{MARK} invoice", f"/data/{MARK}.md") from cause


def stored(path) -> str:
    """Everything the project's store holds, as text."""
    return "\n".join(ops_core.context(path)["conn"].iterdump())


def clean(path, capsys, *said_back):
    printed = capsys.readouterr()
    assert "OSError ENOSPC at " in stored(path)      # a developer still has the type and the place
    for text in (stored(path), printed.out, printed.err, *(json.dumps(s, default=str, ensure_ascii=False) for s in said_back)):
        assert MARK not in text
    return printed.err


# --- a question about the sources, and the router's run -------------------------------------------------------------------------------------------


def test_a_question_that_breaks_keeps_the_type_and_place_and_the_reply_names_the_type(two, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(lab, "run_skill", breaks)
    out = ask(two)
    assert "internal error: OSError ENOSPC at ops_ask.py:" in clean(two["path"], capsys, out)
    assert out["refusal"] == "failed" and "OSError" in out["reply"] and ".py" not in out["reply"]


def by_call(world, monkeypatch):  # noqa: F811
    monkeypatch.setattr(lab, "run_skill", breaks)


def by_retry(world, monkeypatch):  # noqa: F811
    world["lab"].load(["not json"])
    monkeypatch.setattr(lab, "set_aside_refused", breaks)


def by_run(world, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ops_simple, "run", breaks)


def by_list(world, monkeypatch):  # noqa: F811
    monkeypatch.setattr(simple, "offered", breaks)


@pytest.mark.parametrize("where", [by_call, by_retry, by_run, by_list])
def test_a_router_run_that_breaks_keeps_the_type_and_place(world, monkeypatch, capsys, where):  # noqa: F811
    where(world, monkeypatch)
    out = ops.route(world["path"], asked(world))
    err = clean(world["path"], capsys, out)
    assert out["failure"]["kind"] == "internal" and row(world, out["run_id"])["error"] == out["failure"]["reason"]
    if where is by_run:      # the run's own except says it on stderr too
        assert "internal error: OSError ENOSPC at ops_requests.py:" in err


@pytest.mark.parametrize("made", [simple.ListError, flow_files.FlowError, plan.PlanError])
def test_a_list_the_router_refuses_says_why(world, monkeypatch, made):  # noqa: F811
    monkeypatch.setattr(simple, "offered", lambda *a: (_ for _ in ()).throw(made("the list is empty")))
    assert ops.route(world["path"], asked(world))["failure"]["reason"] == f"{simple.NO_LIST}: the list is empty"


# --- a refusal the platform words, at the same places -----------------------------------------------------------------------------------------

SAID = "the store is busy: try again"


@pytest.mark.parametrize("code", [1, 3])
def test_a_refusal_that_reaches_the_router_run_keeps_its_words(world, monkeypatch, code):  # noqa: F811
    """As a question says it: whole, a refusal of the configuration too."""
    def refuse(*_args, **_kwargs):
        raise ops_core.OpsError(SAID, code)
    monkeypatch.setattr(ops_simple, "run", refuse)
    out = ops.route(world["path"], asked(world))
    assert out["failure"]["reason"] == SAID and row(world, out["run_id"])["error"] == SAID


def begun(error, attempts):
    error.attempts = attempts
    return error


@pytest.mark.parametrize("target, made, recorded", [("run", lambda: OSError("x"), 2), ("run", lambda: ops_core.OpsError(SAID, 1), 2), ("call", lambda: OSError("x"), 4)])
def test_a_router_run_that_breaks_records_the_attempts_that_began(world, monkeypatch, target, made, recorded):  # noqa: F811
    """A run with 0 attempts proves that no model was reached: the count an error carries reaches the run's row (the two calls add theirs up)."""
    def refuse(*_args, **_kwargs):
        raise begun(made(), 2)
    monkeypatch.setattr(*((ops_simple, "run") if target == "run" else (lab, "run_skill")), refuse)
    assert row(world, ops.route(world["path"], asked(world))["run_id"])["attempts"] == recorded


# --- a plan that cannot be built from the route -------------------------------------------------------------------------------------------------

TWO = "For the studio:\n\n- the market\n- the customers"


@pytest.mark.parametrize("text", [None, TWO], ids=["one delivery", "several"])
@pytest.mark.parametrize("made, kept", [(lambda: ValueError(MARK), "ValueError at "), (lambda: plan.PlanRefusal(SAID), SAID), (lambda: plan.PlanError(SAID), SAID),
                                        (lambda: flow_files.FlowError(SAID), SAID)], ids=["plain", "refusal", "plan", "flow"])
def test_a_plan_that_cannot_be_built_says_why_only_in_the_platforms_words(world, monkeypatch, capsys, text, made, kept):  # noqa: F811
    """int() and a date raise a plain ValueError that quotes the value: it is said by its place."""
    def refuse(*_args, **_kwargs):
        raise made()
    world["lab"].load([route_reply("demo-writes")] * 2)
    monkeypatch.setattr(plan, "combine", refuse)
    out = ops.route(world["path"], asked(world, **({"text": text} if text else {})))
    printed = capsys.readouterr()
    everything = stored(world["path"]) + printed.out + printed.err + json.dumps(out, default=str)
    assert MARK not in everything and f"no plan can be built from the route{'s' if text else ''}: {kept}" in everything


@pytest.mark.parametrize("refused", [lambda: plan.agent_of("demo-asks", {}), lambda: plan.split("\n".join(["- x"] * (plan.MAX_DELIVERIES + 1))),
                                     lambda: plan.imported_owner({"skill": "demo-asks"}, {"a": ["demo-x"], "b": ["demo-y"]}),
                                     lambda: plan.imported_owner({"skill": "demo-asks"}, {"a": ["demo-x"]}, {"demo-asks": {"agent": "b"}}),
                                     lambda: plan.imported_owner({"skill": "demo-asks"}, {"a": ["other-x"]})],
                         ids=["agent_of", "split", "several agents", "chosen agent not enabled", "no planning agent"])
def test_the_refusals_the_plan_words_are_its_own_class(refused):
    with pytest.raises(plan.PlanRefusal):
        refused()


def test_a_clock_with_no_time_zone_is_refused_by_the_class_of_the_platforms_words():
    with pytest.raises(flow_files.ClockError):
        flow_files.dates(datetime.datetime(2026, 1, 1))


def test_a_lab_refusal_between_the_rounds_of_a_router_run_keeps_its_words(world, monkeypatch):  # noqa: F811
    def refuse(*_args, **_kwargs):
        raise lab.LabError("config", SAID)
    by_retry(world, monkeypatch)
    monkeypatch.setattr(lab, "set_aside_refused", refuse)
    assert ops.route(world["path"], asked(world))["failure"]["reason"] == f"config: {SAID}"


def test_a_refusal_that_reaches_a_question_keeps_its_words(two, monkeypatch):  # noqa: F811
    def refuse(*_args, **_kwargs):
        raise ops_core.OpsError(SAID, 1)
    monkeypatch.setattr(ops_sources, "record_copies", refuse)
    assert SAID in ask(two)["reply"]


# --- the lab ------------------------------------------------------------------------------------------------------------------------------------


@pytest.fixture
def built(tmp_path, monkeypatch):
    return st.build(tmp_path, monkeypatch, lab)


def refused(tmp_path, **hooks):
    with lab.session(), pytest.raises(lab.LabError) as error:
        lab.run_skill("demo-asks", "please\n", [], str(tmp_path / "data" / "run-1"), **hooks)
    return error.value


def raises(made):
    def broken(*_args, **_kwargs):
        raise made(MARK)
    return broken


@pytest.mark.parametrize("where, kind, begins", [("prepare", "copy", "the copy could not be prepared: "), ("finish", "copy", "what the run left could not be finished: "),
                                                 ("build", "container", "the run could not be prepared or started: ")])
def test_an_error_the_lab_wraps_is_its_type_and_place(built, tmp_path, monkeypatch, where, kind, begins):
    if where == "build":
        monkeypatch.setattr(lab, "_copy_in", breaks)
    error = refused(tmp_path, **({} if where == "build" else {where: breaks}))
    assert error.kind == kind and error.reason.startswith(begins + "OSError ENOSPC at ") and MARK not in error.reason and error.attempts == 1


@pytest.mark.parametrize("where, made", [("prepare", RuntimeError), ("prepare", ValueError), ("prepare", KeyError), ("finish", RuntimeError), ("finish", ValueError),
                                         ("finish", KeyError), ("build", RuntimeError)])      # a ValueError or a KeyError of the build is not wrapped: it leaves as it is
def test_an_error_of_any_other_class_the_lab_wraps_is_its_type_and_place(built, tmp_path, monkeypatch, where, made):
    if where == "build":
        monkeypatch.setattr(lab, "_copy_in", raises(made))
    error = refused(tmp_path, **({} if where == "build" else {where: raises(made)}))
    assert f": {made.__name__} at " in error.reason and MARK not in error.reason


def executor_error(text):
    return lab.load().load_executor().ExecutorError(text)


@pytest.mark.parametrize("where, made", [("prepare", lambda t: changeset.ChangesetError("missing", t)), ("prepare", lambda t: deps.DepsError("install", t)),
                                         ("prepare", lambda t: lab.LabError("copy", t)), ("build", executor_error)])
def test_a_reason_the_platform_words_stays_whole(built, tmp_path, monkeypatch, where, made):
    """The real classes, by the names lab.WORDED lists: one that is renamed fails here."""
    def refuse(*_args):
        raise made("start a new request for the work")
    if where == "build":
        monkeypatch.setattr(lab, "_copy_in", refuse)
    assert refused(tmp_path, **({} if where == "build" else {where: refuse})).reason.endswith(": start a new request for the work")


# --- the processes a scheduler starts ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("verb, function", [("poll", "poll"), ("work", "dispatch")])
def test_a_scheduled_job_that_breaks_prints_the_type_and_place(setup, verb, function):  # noqa: F811
    runtime = setup["bench"] / "runtime"
    (runtime / "ops.py").write_text(STANDIN_OPS + f"""
import sys
sys.path.insert(0, {str(st.RUNTIME)!r})
import ops_core as core      # the real module, under the name the real ops.py holds it by
def {function}(project, wait=False):
    raise OSError(28, "{MARK} invoice", "/data/{MARK}.md") from KeyError("{MARK}")
""", encoding="utf-8")
    done = start(setup, verb, "--project", str(setup["project"]), "--pin", str(setup["pin"]))
    assert done.returncode == 1 and done.stdout == "" and MARK not in done.stderr, done.stderr
    assert "error: internal error: OSError ENOSPC at dispatcher.py:" in done.stderr


def test_a_refusal_of_a_scheduled_job_keeps_its_text_and_code(setup):  # noqa: F811
    (setup["bench"] / "runtime" / "ops.py").write_text(STANDIN_OPS + """
def poll(project):
    raise OpsError("the store is busy: try again", 3)
""", encoding="utf-8")
    done = start(setup, "poll", "--project", str(setup["project"]), "--pin", str(setup["pin"]))
    assert done.returncode == 3 and done.stderr.strip() == "error: the store is busy: try again"
