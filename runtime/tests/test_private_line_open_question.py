"""A reminder or a write said in words while the planning agent's question is open, on a messaging app, is read by the model with the question in view, and code stops an `answer` it gives for a
private line (conversation package 3, #1071, #1379; runtime/ops_natural.py `recognises`, runtime/interpreter.py `_check_answer`).

The page and the terminal keep code's list. The real operations world, a stand-in model that counts its calls, fictional names, offline.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_private_line_open_question.py
"""
from __future__ import annotations

import pytest

import standin_tree as st
import test_interpret_router_frame as frame
from plan_confirm_kit import OWNER, ops, ops_core, ops_say, phrases, rig, say, text, world  # noqa: F401
from test_ops_natural import router_says

turn_gate = st.load("turn_gate")

PRIVATE = "remind me to call the supplier tomorrow at 9"


def routes(r):
    frame.spy_routes(r)
    return r.spy


def open_question(r):
    """The owner types a line, the model says `route`, the stand-in router asks one question; (its decision id)."""
    router_says(r.world, frame.QUESTION)
    r.says["text"] = text("route")
    out = say(r, OWNER, frame.FIRST)
    assert out["pending_id"] is not None and frame.TOKEN in out["reply"], out
    r.calls.clear()
    return out["pending_id"]


def bound(r):
    return ops_say._bound_question(ops_core.context(r.world["path"]), OWNER)


@pytest.fixture
def r(rig):
    rig.spy = []
    return rig


# --- the planning agent's question is open --------------------------------------------------------------------------------------------------


def test_a_decision_said_in_words_with_the_question_open_is_done_by_code_with_no_model_call(r):
    pending_id = open_question(r)
    spy = routes(r)
    out = say(r, OWNER, "approve 12")
    assert r.calls == [] and spy == [] and bound(r) == pending_id, out


@pytest.mark.parametrize("line", [PRIVATE, "the launch on friday at 3pm"])
def test_a_private_line_the_model_takes_as_the_answer_is_stopped_and_the_question_stays_open(r, line):
    assert turn_gate.private_line(line)
    pending_id = open_question(r)
    spy = routes(r)
    r.says["text"] = text("answer", answers_item="i1")
    out = say(r, OWNER, line)
    assert len(r.calls) == 1 and frame.FRAME[:20] in r.calls[0]["user"], "the model read the line with the question in view"
    assert out["reply"].startswith(phrases.text("IX_ASK_AGAIN", r.cfg)) and spy == [] and bound(r) == pending_id, out


def test_a_plain_line_the_model_takes_as_the_answer_still_reaches_the_planning_agent(r):
    pending_id = open_question(r)
    spy = routes(r)
    r.says["text"] = text("answer", answers_item="i1")
    say(r, OWNER, "friday at 3pm")
    assert [s["answer_to"] for s in spy] == [pending_id]


# --- the page and the terminal are as they were ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("channel", ["page", "terminal"])
def test_the_other_shells_take_a_private_line_as_new_with_the_question_open(r, channel):
    router_says(r.world, frame.QUESTION)
    first = say(r, OWNER, frame.FIRST, channel=channel)
    assert first["pending_id"] is not None
    spy = routes(r)
    say(r, OWNER, PRIVATE, channel=channel)
    assert [s["answer_to"] for s in spy] == [None]
