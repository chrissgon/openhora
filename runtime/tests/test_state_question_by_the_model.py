"""A question about the project's state said in words on a messaging app is read by the model, and so is a reminder or a write in words while the planning agent's question is open
(conversation package 3, #1071, #1379; runtime/ops_turn.py row `state-question`, runtime/ops_natural.py `recognises`, runtime/interpreter.py `_check_answer`).

The page, the terminal and the conversation's own shell keep code's lists. The real operations world, a stand-in model that counts its calls, fictional names, offline.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_state_question_by_the_model.py
"""
from __future__ import annotations

import pytest

import entry_kit as ek
import standin_tree as st
import test_conversation_reasons as reasons
import test_interpret_router_frame as frame
from plan_confirm_kit import ASKER, OWNER, PROF, SENDER_LIST, accept, op, ops, ops_core, ops_say, phrases, question, rig, say, text, world  # noqa: F401
from test_conversation_notice import say as bridge_say, sentence, world as bridge_world, held as held_line  # noqa: F401
from test_conversation_setting import forget_acceptance, world as setting_world  # noqa: F401
from test_ops_natural import router_says

turn_gate = st.load("turn_gate")

STATE_LINE = "como estamos?"      # validate: allow english-only -- the line under test, a form of the list the page keeps
PRIVATE = "remind me to call the supplier tomorrow at 9"


@pytest.fixture(autouse=True)
def fresh():
    turn_gate.forget_all()
    yield
    turn_gate.forget_all()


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


# --- 1 and 2: the planning agent's question is open --------------------------------------------------------------------------------------------------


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


# --- 3: a state line in each state --------------------------------------------------------------------------------------------------------------------


def test_open_the_model_names_status_and_the_plan_question_is_asked_then_answered(r):
    r.says["text"] = op("status")
    out = say(r, OWNER, STATE_LINE)
    assert len(r.calls) == 1 and out["reply"] == question(r, "UNDERSTOOD_STATUS") and out["plan_confirm"]["op"] == "status"
    done = say(r, OWNER, "sim", plan_ok={"item": out["plan_confirm"]["item"], "sha256": out["plan_confirm"]["sha256"]})
    assert done["reply"] == ops_say.state_reply(r.world["path"], cfg=r.cfg)


def test_a_line_about_the_business_that_looks_like_a_state_question_goes_to_the_planning_agent(r):
    spy = routes(r)
    say(r, OWNER, "como estamos com os novos clientes?")      # validate: allow english-only -- the line under test
    assert len(r.calls) == 1 and len(spy) == 1


def test_a_sender_with_no_right_to_read_is_refused_after_the_model(r):
    accept(r.world["path"], policies=dict(PROF, asker=["talk", "interpret"]), messaging={"senders": SENDER_LIST})
    r.says["text"] = op("status")
    out = say(r, ASKER, STATE_LINE)
    assert len(r.calls) == 1 and "plan_confirm" not in out and out["reply"] != ops_say.state_reply(r.world["path"], cfg=r.cfg), out
    assert "status" in out["reply"] or "permission" in out["reply"] or "enabled" in out["reply"], out


@pytest.mark.parametrize("state", reasons.REFUSED)
def test_a_refused_state_gets_its_own_sentence_and_no_call(r, monkeypatch, state):
    reasons.put(state, monkeypatch, r.world["path"], OWNER)
    out = say(r, OWNER, STATE_LINE)
    assert out["reply"] == phrases.text(turn_gate.SENTENCES[state], r.cfg) and r.calls == []


def test_a_project_that_is_not_readable_sends_it_to_the_planning_agent(r, monkeypatch):
    spy = routes(r)
    reasons.put(turn_gate.NOT_READABLE, monkeypatch, r.world["path"], OWNER)
    say(r, OWNER, STATE_LINE)
    assert len(spy) == 1 and r.calls == []


@pytest.mark.parametrize("closed, key", [("wait", "CONV_WAIT"), ("off", "CONV_OFF_PERSON")])
def test_a_closed_conversation_says_its_sentence_to_a_state_line(setting_world, closed, key):
    w = setting_world()
    if closed == "wait":
        forget_acceptance(w)
    else:
        bridge_say(w, "/conversation off")
    assert bridge_say(w, STATE_LINE) == [sentence(w, key)] and w.model.calls == 0


# --- 4: a sender not told yet -------------------------------------------------------------------------------------------------------------------------


def test_a_state_line_of_a_sender_who_was_not_told_waits_behind_the_notice(bridge_world):
    w = bridge_world()
    assert w.b.bridge.notice_state(w.b.project, ek.OWNER, STATE_LINE) == "due", "the line would go to a model, so the notice comes first"      # the gate would hold it too, later, so the calls alone do not see this
    sent = bridge_say(w, STATE_LINE)
    assert len(sent) == 1 and w.model.calls == 0 and held_line(w) == STATE_LINE


# --- 5: a busy router ---------------------------------------------------------------------------------------------------------------------------------


def test_a_state_line_of_a_project_that_is_not_readable_waits_for_the_running_request(r, monkeypatch):
    spy = routes(r)
    reasons.put(turn_gate.NOT_READABLE, monkeypatch, r.world["path"], OWNER)
    monkeypatch.setattr(ops_say, "route_busy", lambda ctx: True)
    with pytest.raises(ops_core.RunBusy):
        say(r, OWNER, STATE_LINE)
    assert spy == []


# --- 6: the page and the terminal are as they were ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("channel", ["page", "terminal", "chat"])
def test_the_other_shells_answer_a_state_line_by_code_with_no_model(r, channel):
    out = say(r, OWNER, STATE_LINE, channel=channel)
    assert out["reply"] == ops_say.state_reply(r.world["path"], cfg=r.cfg, channel=channel) and r.calls == []


@pytest.mark.parametrize("channel", ["page", "terminal"])
def test_the_other_shells_take_a_private_line_as_new_with_the_question_open(r, channel):
    router_says(r.world, frame.QUESTION)
    first = say(r, OWNER, frame.FIRST, channel=channel)
    assert first["pending_id"] is not None
    spy = routes(r)
    say(r, OWNER, PRIVATE, channel=channel)
    assert [s["answer_to"] for s in spy] == [None]
