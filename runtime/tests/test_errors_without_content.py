"""Tests of what an error nobody expected leaves of a person's content (RUN-OUT-2, #1416): its type and place, never its message, in the store, on the
output of the process and in the reply; and that a reason the platform words itself stays. Every unexpected error here holds a made-up word in its message, in the
message of the error it came from and, when it is one of the system, in its path. No model, no container, no network.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_errors_without_content.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
from test_ask import ask, tree, two  # noqa: F401  (the fixtures)
from test_chat import tree as chat_tree  # noqa: F401
from test_dispatcher_entry import STANDIN_OPS, setup, start  # noqa: F401
from test_simple_route_runs import row, world  # noqa: F401
from test_simple_route_runs import request as asked

MARK = "Zanzibar"
lab, ops, ops_core, ops_simple, simple, changeset, deps = (
    st.load(name) for name in ("lab", "ops", "ops_core", "ops_simple_route", "simple_router", "changeset", "deps"))
ops_sources = st.load("ops_sources")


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
    clean(world["path"], capsys, out)
    assert out["failure"]["kind"] == "internal" and row(world, out["run_id"])["error"] == out["failure"]["reason"]


def test_a_list_the_router_refuses_says_why(world, monkeypatch):  # noqa: F811
    monkeypatch.setattr(simple, "offered", lambda *a: (_ for _ in ()).throw(simple.ListError("the list is empty")))
    assert ops.route(world["path"], asked(world))["failure"]["reason"] == f"{simple.NO_LIST}: the list is empty"


# --- a refusal the platform words, at the same places -----------------------------------------------------------------------------------------

SAID = "the project's store is busy: try again"


@pytest.mark.parametrize("code, kept", [(1, SAID), (3, ops_core.NOT_CONFIGURED)])
def test_a_refusal_that_reaches_the_router_run_keeps_its_words(world, monkeypatch, code, kept):  # noqa: F811
    """A refused configuration can quote its values: its closed sentence (ops_core.for_file)."""
    def refuse(*_args, **_kwargs):
        raise ops_core.OpsError(SAID, code)
    monkeypatch.setattr(ops_simple, "run", refuse)
    out = ops.route(world["path"], asked(world))
    assert out["failure"]["reason"] == kept and row(world, out["run_id"])["error"] == kept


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


@pytest.mark.parametrize("where, kind, begins", [("prepare", "copy", "the copy could not be prepared: "), ("finish", "copy", "what the run left could not be finished: "),
                                                 ("build", "container", "the run could not be prepared or started: ")])
def test_an_error_the_lab_wraps_is_its_type_and_place(built, tmp_path, monkeypatch, where, kind, begins):
    if where == "build":
        monkeypatch.setattr(lab, "_copy_in", breaks)
    error = refused(tmp_path, **({} if where == "build" else {where: breaks}))
    assert error.kind == kind and error.reason.startswith(begins + "OSError ENOSPC at ") and MARK not in error.reason and error.attempts == 1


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
