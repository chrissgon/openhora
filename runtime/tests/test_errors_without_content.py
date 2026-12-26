"""Tests of what an error nobody expected leaves of a person's content (RUN-OUT-2, #1416): its type and place, never its message, in the store, on the
output of the process and in the reply; and that a reason the platform words itself stays. Every unexpected error here holds a made-up word in its message, in the
message of the error it came from and, when it is one of the system, in its path. No model, no container, no network.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_errors_without_content.py
"""
from __future__ import annotations


import pytest

import standin_tree as st

MARK = "Zanzibar"
lab, changeset, deps = (st.load(name) for name in ("lab", "changeset", "deps"))


def breaks(*_args, **_kwargs):
    """An error with the word in its message, its cause and its path."""
    try:
        raise KeyError(MARK)
    except KeyError as cause:
        raise OSError(28, f"{MARK} invoice", f"/data/{MARK}.md") from cause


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
