"""A plain line answers only a question the conversation showed before the line was written (issue #1470), on the page and the
terminal: a line queued before the question, a question that was noted and never told, and "did not say how to do request N" take
no line. The stand-in project of test_chat.py with a stand-in router; offline, invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_question_shown_first.py
"""
from __future__ import annotations

import pytest

import standin_tree as st
from test_chat import ASKING, FLOW, reply, say, tree  # noqa: F401  (the conversation's stand-in project)
from test_say_queue import PROSE, locked, page_say

ops = st.load("ops")
ops_core = st.load("ops_core")
ops_say = st.load("ops_say")
ops_turn = st.load("ops_turn")

FIRST = "Which market should the invented studio go after first?"
SECOND = "Write the profile of the invented studio."
THIRD = "Name the first customer of the invented studio."
NOT_A_QUESTION = {"none": PROSE, "ask": ASKING}
SHELLS = {"page": page_say, "terminal": say}


def requests(tree) -> list:
    return [r["id"] for r in ops.status(str(tree["project"]))["requests"]]


def open_and_unanswered(tree, request_id: int) -> bool:
    found = [p for p in ops.pending(str(tree["project"]))["pending"] if p["task_id"] == request_id and p["kind"] == "question"]
    if len(found) != 1:
        return False
    item = ops.pending(str(tree["project"]), found[0]["id"])
    return item["status"] == "open" and not item["answer"]


def drain(tree) -> dict:
    return ops.route_queued(str(tree["project"]))


@pytest.mark.parametrize("first", list(NOT_A_QUESTION))
def test_a_line_queued_before_the_question_is_a_request_of_its_own(tree, first):
    reply(tree, NOT_A_QUESTION[first])
    with locked(tree):
        page_say(tree, FIRST)
        page_say(tree, SECOND)
    one = drain(tree)["request_id"]
    reply(tree, FLOW)
    reply(tree, FLOW, "router-reply-2.md")
    two = drain(tree)["request_id"]
    assert one != two and len(requests(tree)) == 2
    assert open_and_unanswered(tree, one)


def test_a_new_line_after_a_queued_request_was_not_understood_is_new(tree):
    reply(tree, PROSE)
    with locked(tree):
        page_say(tree, FIRST)
        page_say(tree, SECOND)
    one = drain(tree)["request_id"]
    reply(tree, FLOW)
    reply(tree, FLOW, "router-reply-2.md")
    assert page_say(tree, THIRD)["queued"] is True
    drain(tree)
    drain(tree)
    assert len(requests(tree)) == 3
    assert open_and_unanswered(tree, one)


@pytest.mark.parametrize("first", list(NOT_A_QUESTION))
def test_a_question_the_conversation_never_showed_takes_no_line(tree, monkeypatch, first):
    reply(tree, NOT_A_QUESTION[first])
    with locked(tree), monkeypatch.context() as patch:      # the router is taken between the look and the line's own lock: the line is noted as a request
        patch.setattr(ops_say, "route_busy", lambda ctx: False)
        noted = page_say(tree, FIRST)
    assert noted["queued"] is False and noted["request_id"]
    drain(tree)
    assert open_and_unanswered(tree, noted["request_id"])
    reply(tree, FLOW)
    reply(tree, FLOW, "router-reply-2.md")
    out = page_say(tree, SECOND)
    assert out["request_id"] != noted["request_id"]
    assert open_and_unanswered(tree, noted["request_id"])


@pytest.mark.parametrize("shell", list(SHELLS))
def test_not_understood_takes_no_plain_line(tree, shell):
    reply(tree, PROSE)
    one = SHELLS[shell](tree, FIRST)["request_id"]
    reply(tree, FLOW)
    reply(tree, FLOW, "router-reply-2.md")
    assert SHELLS[shell](tree, SECOND)["request_id"] != one
    assert open_and_unanswered(tree, one)


@pytest.mark.parametrize("shell", list(SHELLS))
def test_a_question_that_was_shown_takes_the_next_line(tree, shell):
    reply(tree, ASKING)
    reply(tree, FLOW, "router-reply-2.md")
    asked = SHELLS[shell](tree, FIRST)
    answered = SHELLS[shell](tree, "The clinic project.")
    assert answered["request_id"] == asked["request_id"]
    assert ops.pending(str(tree["project"]), asked["pending_id"])["answer"] == "The clinic project."


def test_an_answer_queued_after_the_question_was_shown_is_still_its_answer(tree):
    reply(tree, ASKING)
    reply(tree, FLOW, "router-reply-2.md")
    asked = page_say(tree, FIRST)
    with locked(tree):
        assert page_say(tree, "The clinic project.")["queued"] is True
    assert drain(tree)["request_id"] == asked["request_id"]
    assert ops.pending(str(tree["project"]), asked["pending_id"])["answer"] == "The clinic project."


def test_a_line_written_before_its_question_was_shown_is_new_on_a_page_that_queued_nothing(tree, monkeypatch):
    path = str(tree["project"])
    reply(tree, ASKING)
    with locked(tree), monkeypatch.context() as patch:      # a question the conversation has not told yet (the noted request)
        patch.setattr(ops_say, "route_busy", lambda ctx: False)
        noted = page_say(tree, FIRST)["request_id"]
    drain(tree)
    [asked] = [p for p in ops.pending(path)["pending"] if p["task_id"] == noted and p["kind"] == "question"]
    real = ops_turn.dispatch

    def told_after_the_line(*args, **kwargs):      # another shell tells the question after the line was stored, before it is read
        ctx = ops_core.context(path)
        ctx["store"].message_add(ctx["conn"], conversation=ops_say.CONVERSATION, role="assistant", text="Which project?", task_id=noted,
                                 run_id=ctx["store"].pending_get(ctx["conn"], asked["id"])["run_id"])
        monkeypatch.setattr(ops_turn, "dispatch", real)
        return real(*args, **kwargs)

    monkeypatch.setattr(ops_turn, "dispatch", told_after_the_line)
    reply(tree, FLOW)
    reply(tree, FLOW, "router-reply-2.md")
    assert page_say(tree, SECOND)["request_id"] != noted
    assert open_and_unanswered(tree, noted)


def test_the_card_still_answers_the_older_question(tree):
    reply(tree, ASKING)
    asked = page_say(tree, FIRST)
    reply(tree, FLOW)
    assert page_say(tree, "/new " + SECOND)["request_id"] != asked["request_id"]
    ops.answer(str(tree["project"]), asked["pending_id"], "The clinic project.")
    item = ops.pending(str(tree["project"]), asked["pending_id"])
    assert item["status"] == "resolved" and item["answer"] == "The clinic project."
