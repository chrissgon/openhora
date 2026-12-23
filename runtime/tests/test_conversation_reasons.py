"""The reasons a line in words is not read (the conversation, package 1a, issue #1071): each state has its own sentence, the key and the time zone are checked before a call is admitted, a
failed call is answered with a sentence and reaches no planning agent, and what code answers by itself stays code's in every one of those states.

Held here:
  * each reason gives its own sentence on a phone (the minute's limit and the day's told apart), and reaches no model and no planning agent;
  * no key, a key with a wrong prefix and no time zone make zero requests and leave the breaker closed for another project;
  * `turn_gate.conversation_state` changes nothing (called twenty times it takes no slot), and gives the long states only for a line it is given;
  * a card change that is refused says the sentence of the state and sends the card again;
  * the text of an e-mail opens the card with the person's own words for every reason, and a dictated text makes no call;
  * an exact answer (a number after an event list and after a file list, a yes to a plan that is not the last message) is answered by code in every state that exists (with the controls: the
    code row removed, the same scenario fails).

Offline: the model is a stand-in that counts its calls, the clocks are stand-ins, every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_conversation_reasons.py
"""
from __future__ import annotations

import pytest

import phrase_kit as pk
import standin_tree as st
import test_event_list_pick as tel
import test_file_list_pick as tfl
import test_event_revise_flow as ter
import test_mail_compose_flow as tmc
import test_ops_interpret_dispatch as tid
from closed_heads import closed_heads  # noqa: F401  (the claim of the write families, as a fixture: the event reviser's world opens its card from a plain line)
from plan_confirm_kit import OWNER as PLAN_OWNER, op, rig, say as plan_say, text  # noqa: F401
from test_calendar_write import world as calendar_world  # noqa: F401  (the calendar world of the event reviser and of the event list)
from test_file_read import READER_KEY, drives  # noqa: F401  (the file world)
from test_ops_natural import world  # noqa: F401  (the real-operations world of the interpreter)
from test_send_own_account import world as mail_world  # noqa: F401  (the own-account mail world of the composer and the e-mail reviser)
from test_turn_gate_admit import Env, NONE, PLAIN_LINE, wall  # noqa: F401

turn_gate = st.load("turn_gate")
interpreter_route = st.load("interpreter_route")
ops_interpret = st.load("ops_interpret")
ops_core = st.load("ops_core")
ops_natural = st.load("ops_natural")
event_lookup = st.load("event_lookup")
ops_file_read = st.load("ops_file_read")
plan_confirm = st.load("plan_confirm")
phrases = st.load("phrases")

REAL_HAS_KEY = interpreter_route.has_key      # taken at import: conftest.py replaces it for every test
STATES = [turn_gate.NOT_READABLE, turn_gate.NO_KEY, turn_gate.LIMIT, turn_gate.DAY, turn_gate.DOWN, turn_gate.OPEN]
REFUSED = [turn_gate.NO_KEY, turn_gate.LIMIT, turn_gate.DAY, turn_gate.DOWN]


@pytest.fixture(autouse=True)
def fresh():
    turn_gate.forget_all()
    event_lookup.forget_lists()
    yield
    turn_gate.forget_all()
    event_lookup.forget_lists()


def put(state, monkeypatch, project, sender):
    """Put the gate in `state` for this sender of this project, by the facts the gate reads."""
    ctx = ops_core.context(project)
    if state == turn_gate.NOT_READABLE:
        monkeypatch.setattr(ops_interpret, "_zone", lambda now: (_ for _ in ()).throw(ValueError("no zone")))
    elif state == turn_gate.NO_KEY:
        monkeypatch.setattr(interpreter_route, "has_key", lambda route_id, root=None: False)
    elif state == turn_gate.LIMIT:
        turn_gate._calls[sender] = turn_gate.collections.deque([turn_gate.clock()] * turn_gate.RATE_MAX)
    elif state == turn_gate.DAY:
        turn_gate._days[turn_gate._day(ctx)] = turn_gate.DAY_MAX
    elif state == turn_gate.DOWN:
        turn_gate._breaker.update(fails=turn_gate.BREAKER_FAILS, until=turn_gate.clock() + turn_gate.BREAKER_OPEN)


def counts():
    return ({k: list(v) for k, v in turn_gate._calls.items()}, dict(turn_gate._days), dict(turn_gate._breaker))


# --- the sentence of each reason -----------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("state", REFUSED)
def test_each_reason_has_its_own_sentence_and_the_line_reaches_no_model_and_no_planning_agent(world, monkeypatch, state):
    calls = []
    tid.prepare(world, monkeypatch, calls, {"text": NONE})
    put(state, monkeypatch, world["path"], tid.KEY["owner"])
    before = counts()
    pk.assert_said(tid.phone(world, PLAIN_LINE)["reply"], turn_gate.SENTENCES[state], None)
    assert calls == [] and counts() == before, "no request, no planning agent, and a refused line takes no slot"


def test_the_sentences_of_the_states_are_all_different():
    said = [phrases.text(key, {"language": language}) for language in ("en", "pt-BR") for key in turn_gate.SENTENCES.values()]
    assert len(set(said)) == len(said) == 14


@pytest.mark.parametrize("cause", ["no-key", "wrong-prefix", "no-zone"])
def test_no_key_a_key_with_a_wrong_prefix_and_no_zone_make_no_request_and_count_nothing(world, monkeypatch, tmp_path, cause):
    calls = []
    tid.prepare(world, monkeypatch, calls, {"text": NONE})
    if cause == "no-zone":
        monkeypatch.setattr(ops_interpret, "_zone", lambda now: (_ for _ in ()).throw(ValueError("no zone")))
    else:
        monkeypatch.setattr(interpreter_route, "has_key", REAL_HAS_KEY)
        monkeypatch.setattr(interpreter_route, "_key", lambda name, root: None if cause == "no-key" else "wrong-prefix-value")
    for _ in range(turn_gate.BREAKER_FAILS + 1):
        reply = tid.phone(world, PLAIN_LINE)["reply"]
        if cause == "no-zone":
            assert reply == "ROUTED", "a project with no time zone keeps the planning agent"
        else:
            pk.assert_said(reply, "IX_NO_KEY", None)
    assert all("user" not in c for c in calls), "zero requests"
    assert counts() == ({}, {}, {"fails": 0, "until": 0.0}), "nothing is counted on the breaker, which every project shares"
    monkeypatch.setattr(interpreter_route, "has_key", lambda route_id, root=None: True)
    monkeypatch.setattr(ops_interpret, "_zone", lambda now: "America/Sao_Paulo")
    other = tmp_path / "another-project"
    other.mkdir()
    assert isinstance(turn_gate.admit({"cfg": {"project": str(other)}}, "telegram:2"), turn_gate.Admission), "another project is admitted"


def test_has_key_needs_a_value_with_the_routes_prefix_and_gives_no_value_away(monkeypatch):
    route = interpreter_route.find("or-deepseek-v4.1-flash")
    for value, has in ((None, False), ("", False), ("wrong", False), (route["key_prefix"] + "x", True)):
        monkeypatch.setattr(interpreter_route, "_key", lambda name, root, value=value: value)
        got = REAL_HAS_KEY(route["id"])
        assert got is has, value
    assert REAL_HAS_KEY("no-such-route") is False


# --- the read changes nothing ----------------------------------------------------------------------------------------------------------------------------


def test_conversation_state_called_twenty_times_takes_no_slot(tmp_path):
    ctx = {"cfg": {"project": str(tmp_path)}}
    before = counts()
    assert [turn_gate.conversation_state(ctx, "telegram:1", None, 0.0) for _ in range(20)] == [turn_gate.OPEN] * 20
    assert counts() == before
    assert all(isinstance(turn_gate.admit(ctx, "telegram:1"), turn_gate.Admission) for _ in range(turn_gate.RATE_MAX)), "every slot of the minute is still free"
    assert turn_gate.conversation_state(ctx, "telegram:1", None, 0.0) == turn_gate.LIMIT


def test_the_long_states_are_given_only_for_a_line_and_the_day_goes_before_the_minute(tmp_path, monkeypatch):
    ctx = {"cfg": {"project": str(tmp_path)}}
    long = "unicorn " * 200
    assert turn_gate.conversation_state(ctx, "telegram:1", long, 0.0) == turn_gate.LONG
    assert turn_gate.conversation_state(ctx, "telegram:1", "remind me tomorrow at 2pm " + long, 0.0) == turn_gate.LONG_PRIVATE
    assert turn_gate.conversation_state(ctx, "telegram:1", None, 0.0) == turn_gate.OPEN
    turn_gate._days[turn_gate._day(ctx)] = turn_gate.DAY_MAX
    turn_gate._calls["telegram:1"] = turn_gate.collections.deque([turn_gate.clock()] * turn_gate.RATE_MAX)
    assert turn_gate.conversation_state(ctx, "telegram:1", None, 0.0) == turn_gate.DAY == turn_gate.admit(ctx, "telegram:1").state


# --- the two card changes and the text of an e-mail --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("state", REFUSED)
@pytest.mark.parametrize("kind", ["mail-reviser", "event-reviser"])
def test_a_refused_card_change_says_the_sentence_of_the_state_and_sends_the_card_again(request, monkeypatch, kind, state):
    env = Env(kind, request, monkeypatch)
    made = env.made()
    put(state, monkeypatch, env.world["path"], tmc.SENDER if kind == "mail-reviser" else ter.OWNER)
    got = env.attempt()
    assert env.fell_back(got, turn_gate.SENTENCES[state]), (kind, state, got)
    assert env.made() == made, "no call"


@pytest.mark.parametrize("state", REFUSED + [turn_gate.NOT_READABLE])
def test_the_text_of_an_email_opens_the_card_with_the_persons_words_for_every_reason(mail_world, wall, monkeypatch, state):
    model = tmc.setup(mail_world, monkeypatch)
    put(state, monkeypatch, mail_world["path"], tmc.SENDER)
    ctx = ops_core.context(mail_world["path"])
    got = turn_gate.SENTENCES.get(state)
    out = st.load("mail_compose").write(ctx, "messaging", tmc.SENDER, [tmc.ADDRESS], "Assunto", tmc.SPAN)      # validate: allow english-only -- a Portuguese subject under test
    assert out["composed"] is False and out["body"] == tmc.SPAN and model.of("compose") == [], (state, got)


def test_a_dictated_text_makes_no_call(mail_world, wall, monkeypatch):
    model = tmc.setup(mail_world, monkeypatch)
    ctx = ops_core.context(mail_world["path"])
    out = st.load("mail_compose").write(ctx, "messaging", tmc.SENDER, [tmc.ADDRESS], "Assunto", "exact text: see you on Friday")      # validate: allow english-only -- a Portuguese subject under test
    assert out["composed"] is False and out["body"] == "see you on Friday" and model.calls == [] and counts() == ({}, {}, {"fails": 0, "until": 0.0})


# --- an exact answer stays code's in every state -------------------------------------------------------------------------------------------------------------


def event_list_scenario(world, monkeypatch, state):
    """A list of two meetings, then "3": the card of the third row, with no model."""
    tel.meetings_listed(world, monkeypatch)
    model = tel.Model(monkeypatch)
    put(state, monkeypatch, world["path"], tel.OWNER)
    assert tel.says(tel.say(world, "o 3"), tel.CARD_1) and model.calls == 0, state      # validate: allow english-only -- the Portuguese line under test


@pytest.mark.parametrize("state", STATES)
def test_a_number_after_an_event_list_is_answered_by_code_in_every_state(calendar_world, monkeypatch, state):
    event_list_scenario(calendar_world, monkeypatch, state)


def test_vacuity_without_the_list_pick_the_number_reaches_the_gate(calendar_world, monkeypatch):
    monkeypatch.setattr(event_lookup, "take", lambda *a, **k: None)
    with pytest.raises(AssertionError):
        event_list_scenario(calendar_world, monkeypatch, turn_gate.DOWN)


def file_list_scenario(drives, monkeypatch, state):
    """A list of two files, then "2": the second file is read, with no model."""
    tfl.two(drives)
    asked = []
    monkeypatch.setattr(interpreter_route, "complete", lambda *a, **k: asked.append(1) or {"ok": False})
    put(state, monkeypatch, drives["path"], READER_KEY)
    tfl.phone(drives, "2")
    assert asked == [] and drives["drives"].reads() == [tfl.SECOND], state


@pytest.mark.parametrize("state", STATES)
def test_a_number_after_a_file_list_is_answered_by_code_in_every_state(drives, monkeypatch, state):
    file_list_scenario(drives, monkeypatch, state)


def test_vacuity_without_the_file_pick_the_number_does_not_read_the_file(drives, monkeypatch):
    monkeypatch.setattr(ops_file_read, "take", lambda *a, **k: None)
    with pytest.raises(AssertionError):
        file_list_scenario(drives, monkeypatch, turn_gate.DOWN)


def plan_scenario(rig, monkeypatch, state):
    """A plan is live and a bare yes comes that is not the last message: the sentence of the plan, no model, the plan kept."""
    rig.says["text"] = op("research", {"question": "weather in Lisbon tomorrow"})
    first = plan_say(rig, PLAN_OWNER, "will it rain in Lisbon, weather in Lisbon tomorrow")
    assert "plan_confirm" in first
    rig.says["text"] = text("none")
    asked = len(rig.calls)
    put(state, monkeypatch, rig.world["path"], PLAN_OWNER)
    out = plan_say(rig, PLAN_OWNER, "yes")
    assert out["reply"] == phrases.text("PLAN_NOT_LAST", rig.cfg) and len(rig.calls) == asked, state


@pytest.mark.parametrize("state", STATES)
def test_a_yes_to_a_plan_that_is_not_the_last_message_is_answered_by_code_in_every_state(rig, monkeypatch, state):
    plan_scenario(rig, monkeypatch, state)


def test_vacuity_without_the_plan_row_the_yes_reaches_the_gate(rig, monkeypatch):
    monkeypatch.setattr(plan_confirm, "live", lambda project, sender: None)
    with pytest.raises(AssertionError):
        plan_scenario(rig, monkeypatch, turn_gate.DOWN)


# --- a line code owns, sent after the card of an event -------------------------------------------------------------------------------------------------


CODE_LINE = "tomar remedio as 22h"      # validate: allow english-only -- a Portuguese reminder said in words, which code owns
PASS_AND_DECIDE = {"pass": True, "decide": True}


def owned(world, monkeypatch, state=None, fail=0, answer='{"v": 1, "kind": "route"}'):
    """The card of an event waits and a reminder in words comes: `fail` of the first calls fail, the next ones answer `answer`; `state` is put on the gate first. Returns (card, model, sha)."""
    model = ter.build(world, monkeypatch, answer)
    number, sha = ter.create(world)
    real, seen = model.complete, []

    def complete(route_id, system, user, **kw):
        seen.append(user)
        return {"ok": False, "code": "E_TIMEOUT"} if len(seen) <= fail else real(route_id, system, user, **kw)

    monkeypatch.setattr(interpreter_route, "complete", complete)
    if state is not None:
        put(state, monkeypatch, world["path"], ter.OWNER)
    return number, seen, sha


def legs(world, number, sha):
    """The card path, then the first leg of a plain line, as the bridge walks them: (what the card path answered, what the first leg answered)."""
    first = ter.revise(world, number, sha, CODE_LINE)
    assert first == PASS_AND_DECIDE, first
    return ter.ops.say(world["path"], CODE_LINE, channel="messaging", sender=ter.OWNER, decide=True)


@pytest.mark.parametrize("state", REFUSED)
def test_a_refused_line_code_owns_goes_on_and_gets_one_sentence_with_no_request_and_the_card_stays(calendar_world, monkeypatch, state):
    number, seen, sha = owned(calendar_world, monkeypatch, state)
    out = legs(calendar_world, number, sha)
    pk.assert_said(out["reply"], turn_gate.SENTENCES[state], ter.PT)
    assert seen == [] and "to_agent" not in out and ter.open_cards(calendar_world) == [number]


def test_a_failed_card_call_on_a_line_code_owns_is_followed_by_one_plain_call_and_never_a_third(calendar_world, monkeypatch):
    number, seen, sha = owned(calendar_world, monkeypatch, fail=2)
    out = legs(calendar_world, number, sha)
    pk.assert_said(out["reply"], "IX_DOWN", ter.PT)
    assert len(seen) == 2 and "to_agent" not in out and ter.open_cards(calendar_world) == [number]
    assert turn_gate._breaker["fails"] == 1, "the card call of a line code owns is not counted; the plain call is"


def test_a_failed_card_call_on_a_line_code_owns_whose_plain_call_works_is_done_as_usual(calendar_world, monkeypatch):
    reminder = ter.op_text("remind", {"text": "tomar remedio", "when": "as 22h"}, time_iso="2026-10-21T22:00", weekday="wed")      # validate: allow english-only -- the spans of the Portuguese line
    number, seen, sha = owned(calendar_world, monkeypatch, fail=1, answer=reminder)
    out = legs(calendar_world, number, sha)
    assert len(seen) == 2 and "to_agent" not in out and not pk.said(out["reply"], "IX_DOWN", ter.PT) and ter.open_cards(calendar_world) == [number], out["reply"]


def test_a_line_that_is_not_code_owned_with_a_failed_call_gets_the_sentence_and_the_card_and_no_second_call(calendar_world, monkeypatch):
    number, seen, sha = owned(calendar_world, monkeypatch, fail=9)
    got = ter.revise(calendar_world, number, sha, ter.LIVE)
    assert got["resend"] == number and pk.said(got["say"], "IX_DOWN", ter.PT) and "pass" not in got and len(seen) == 1 and turn_gate._breaker["fails"] == 1
