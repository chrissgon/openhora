"""The notice to each sender and the line it holds (package 1c, issue #1071; limit L63): nothing written in words leaves before the person was told, and a "yes" to the notice approves no card.

The worlds are those of the entry replay (entry_kit.open_world): the real operations layer and bridge, a stand-in model that counts its calls, fictional names. The real `conversation.told`, which
conftest.py and the worlds replace, is put back here.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_conversation_notice.py
"""
from __future__ import annotations

import json
import shutil
import sys
import threading
import time
from collections import deque
from pathlib import Path
from types import SimpleNamespace

import pytest

import standin_tree as st

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import conversation  # noqa: E402
import entry_kit as ek
import interpreter_route
import line_received
import messaging_notice
import messaging_provider
import messaging_stop
import messaging_turn
import ops
import ops_core
import ops_interpret
import ops_natural
import phrases
import turn_gate
import test_conversation_reasons as reasons
import test_event_list_pick as tel
import test_mail_compose_flow as tmc
import test_ops_interpret_dispatch as tid
from closed_heads import closed_heads  # noqa: F401
from test_calendar_write import world as calendar_world  # noqa: F401
from test_file_read import drives  # noqa: F401
from test_ops_natural import world as line_world  # noqa: F401
from test_send_own_account import world as mail_world  # noqa: F401
from test_turn_gate_admit import Env, wall  # noqa: F401

shell_kit = st.load("shell_kit")
REAL_TOLD = conversation.told      # read at import, before any fixture replaces it
LINE = "me conta como foi a semana zanzibar"      # validate: allow english-only -- a fictional free line in Portuguese
YES, NO = "sim", "não"      # validate: allow english-only -- the two words under test


def scenario(sender="owner", platform="buttons"):
    return {"id": "conv.1", "channel": "messaging", "platform": platform, "sender": sender, "prestate": "none", "text": "x", "reply_to": None, "forwarded": False, "kind": "text", "action": None}


@pytest.fixture(autouse=True)
def fresh():
    turn_gate.forget_all()
    yield
    turn_gate.forget_all()


@pytest.fixture
def world(tmp_path, monkeypatch):
    made = []

    def build(sender="owner", platform="buttons", prestate=None):
        w = ek.open_world(scenario(sender, platform), tmp_path, monkeypatch)
        made.append(w)
        if prestate:      # built while every sender is told, as the pre-states say lines
            w.model.setup = True
            ek.PRESTATE_FUNCTIONS[prestate](w)
            ek.settle(w)
            w.model.setup = False
        monkeypatch.setattr(conversation, "told", REAL_TOLD)
        return w
    yield build
    for w in made:
        w.close()


def update(text=None, **more):
    return {"update_id": 5, "sender": ek.OWNER, "chat": ek.OWNER, "private": True, "text": text, "action": None, "action_ref": None, "reply_to": None, **more}


def later():
    """A moment after every delivery of this test."""
    return time.time() + 5


def say(w, text=None, **more):
    """One update; returns the texts sent to the chat for it. With no `received` the line has no moment, so it is not told."""
    before = len(w.b.sent())
    w.b.bridge.handle(update(text, **more))
    ek.settle(w)
    return [m["message"]["text"] for m in w.b.sent()[before:]]


def sentence(w, key, **fields):
    return phrases.text(key, ops_core.context(w.path)["cfg"], **fields)


def held(w):
    found = w.b.bridge.notice.held.get(ek.OWNER)
    return None if found is None else found["text"]


def notices(w):
    return [c for c in w.b.bridge.ledger.data["cards"] if c.get("kind") == messaging_notice.KIND]


def tap(w, word, record=None):
    """The person taps "continue" or "off" on a notice (the newest)."""
    action = {v: k for k, v in (record or notices(w)[-1])["actions"].items()}[word]
    return say(w, None, action=action, action_ref="ref-1", received=later())


def open_cards(w):
    return [item["id"] for item in ops.pending(w.path)["pending"]]


def decisions_made(w, monkeypatch):
    """Records every approval and rejection the bridge asks the operations layer for."""
    made = []
    for name in ("approve", "reject"):
        real = getattr(w.b.bridge.ops, name)
        monkeypatch.setattr(w.b.bridge.ops, name, lambda *a, _name=name, _real=real, **k: made.append(_name) or _real(*a, **k))
    return made


def line_sent(w):
    """Whether the held line reached the model."""
    return any("zanzibar" in line for line in w.model.lines)


def is_notice(w, text):
    return text.startswith(sentence(w, "CONV_NOTICE", company="x")[:25])


def off(w, path=None):
    ctx = ops_core.context(path or w.path)
    return conversation.choice_off(ctx, ek.OWNER_KEY)


# --- the notice comes first, and its answers approve nothing ------------------------------------------------------------------------------------------


def test_a_free_line_of_a_sender_who_was_not_told_waits_behind_the_notice(world):
    w = world()
    sent = say(w, LINE)
    assert len(sent) == 1 and is_notice(w, sent[0]) and w.model.calls == 0 and held(w) == LINE
    assert [c["approvable"] for c in notices(w)] == [False]


@pytest.mark.parametrize("way", ["word", "reply", "tap"])
@pytest.mark.parametrize("word", [YES, NO])
def test_a_yes_or_a_no_to_the_notice_approves_and_rejects_nothing(world, monkeypatch, word, way):
    w = world(prestate="card_last")
    before, made = open_cards(w), decisions_made(w, monkeypatch)
    assert before and is_notice(w, say(w, LINE)[-1])
    if way == "tap":
        tap(w, "continue" if word == YES else "off")
    else:
        say(w, word, received=later(), **({"reply_to": notices(w)[-1]["message_id"]} if way == "reply" else {}))
    assert made == [] and set(before) <= set(open_cards(w))
    assert held(w) is None
    assert off(w) is (word == NO)
    assert line_sent(w) is (word == YES)
    if word == NO:
        assert w.model.calls == 0


def test_vacuity_without_the_answer_kind_a_yes_after_the_notice_would_approve_the_card(world, monkeypatch):
    """The planted break of the test above: with `conversation-answer` taking nothing and the notice not the last message, the bare yes reaches the card."""
    w = world(prestate="card_last")
    made = decisions_made(w, monkeypatch)
    say(w, LINE)
    w.b.bridge.last_message.pop(ek.OWNER, None)      # planted: the notice is not the last message and has no record, so nothing reads the yes as its answer
    w.b.bridge.last_sent[ek.OWNER] = w.refs["card"]
    w.b.bridge.ledger.data["cards"] = [c for c in w.b.bridge.ledger.data["cards"] if c.get("kind") != messaging_notice.KIND]
    say(w, YES, received=later())
    assert made == ["approve"]


@pytest.mark.parametrize("more", [{"text": YES + "?"}, {"text": YES, "forwarded": True}, {"text": YES, "reply_to": "CARD"}])
def test_a_line_that_is_no_answer_to_the_notice_sends_nothing_of_it(world, more):
    w = world(prestate="card_last")
    say(w, LINE)
    more = dict(more, **({"reply_to": w.refs["card"]} if more.get("reply_to") else {}))
    say(w, more.pop("text"), received=later(), **more)
    assert not line_sent(w) and not off(w)


# --- continue, turn it off, and what is no longer there -----------------------------------------------------------------------------------------------


def test_continue_sends_the_held_line_once(world):
    w = world()
    say(w, LINE)
    record = notices(w)[-1]
    tap(w, "continue", record)
    assert w.model.calls == 1 and held(w) is None
    assert sentence(w, "CONV_NOTSENT") in tap(w, "continue", record)
    assert w.model.calls == 1


@pytest.mark.parametrize("way", ["tap", "word"])
def test_turn_it_off_and_a_bare_no_never_send_the_line_and_the_card_comes_back(world, way):
    w = world(prestate="card_last")
    card = w.b.sent()[-1]["message"]["text"]
    say(w, LINE)
    sent = tap(w, "off") if way == "tap" else say(w, NO, received=later())
    assert w.model.calls == 0 and off(w) and sentence(w, "CONV_NOTSENT") in sent
    assert sent[-1][:200] == card[:200], "the card is the last message again"


@pytest.mark.parametrize("gone", ["ten-minutes", "restart", "second-line"])
def test_a_line_that_is_no_longer_held_is_said_not_sent(world, gone):
    w = world()
    say(w, LINE)
    record = notices(w)[-1]
    if gone == "ten-minutes":
        w.b.bridge.monotonic = lambda base=time.monotonic() + messaging_notice.HELD_SECONDS + 1: base
    elif gone == "restart":
        w.b.bridge.notice = messaging_notice.Notices(w.b.bridge)
    else:
        sent = say(w, "outra linha qualquer")      # validate: allow english-only -- a fictional free line in Portuguese
        assert sent[0] == sentence(w, "CONV_NOTSENT") and is_notice(w, sent[1]) and held(w) != LINE
        assert w.model.calls == 0
        return
    assert tap(w, "continue", record) == [sentence(w, "CONV_NOTSENT")] and w.model.calls == 0


@pytest.mark.parametrize("what", ["closed", "changed"])
def test_a_line_held_for_a_card_that_was_closed_or_changed_is_not_sent(world, monkeypatch, what):
    w = world(prestate="card_last")
    say(w, "muda para as 15h")      # validate: allow english-only -- the Portuguese line under test
    found = w.b.bridge.notice.held.get(ek.OWNER)
    assert found and found["card"], "the line was held for its card"
    if what == "closed":
        real = w.b.bridge.ops.pending
        monkeypatch.setattr(w.b.bridge.ops, "pending", lambda *a, **k: dict(real(*a, **k), status="closed"))
    else:
        monkeypatch.setattr(w.b.bridge, "card_hash", lambda item: "another")
    calls = w.model.calls
    assert sentence(w, "CONV_NOTSENT") in tap(w, "continue") and w.model.calls == calls


def test_a_held_number_is_not_read_against_a_list_that_came_after_it(world):
    w = world()
    say(w, "2")
    record, kept = notices(w)[-1], dict(w.b.bridge.notice.held)
    conversation.told = lambda ctx, sender, row, received: True      # the list comes while the line waits (the fixture puts the real function back at the end)
    try:
        w.model.setup = True
        ek.PRESTATE_FUNCTIONS["file_list_shown"](w)
        ek.settle(w)
        w.model.setup = False
    finally:
        conversation.told = REAL_TOLD
    w.b.bridge.notice.held.update(kept)
    calls, before = w.model.calls, len(w.b.sent())
    sent = tap(w, "continue", record)
    assert sent == [sentence(w, "CONV_NOTSENT")] and w.model.calls == calls and len(w.b.sent()) == before + 1


# --- one poll, the inbox, the queue -------------------------------------------------------------------------------------------------------------------


def poll(w, monkeypatch, *updates):
    monkeypatch.setattr(w.b.bridge.messenger, "receive", lambda offset, timeout: {"updates": [dict(u) for u in updates], "next_offset": offset + len(updates)})
    before = len(w.b.sent())
    w.b.bridge.poll_once(0)
    ek.settle(w)
    return [m["message"]["text"] for m in w.b.sent()[before:]]


@pytest.mark.parametrize("second", ["outra linha qualquer", YES, NO])      # validate: allow english-only -- fictional lines in Portuguese
def test_two_lines_of_one_poll_reach_no_model(world, monkeypatch, second):
    w = world()
    sent = poll(w, monkeypatch, update(LINE), update(second))
    assert w.model.calls == 0 and not off(w) and sum(is_notice(w, text) for text in sent) == 2
    assert held(w) == (second if second not in (YES, NO) else LINE)


def test_two_lines_in_a_sessions_inbox_are_both_stamped_before_the_notice(world):
    w = world()
    session = messaging_provider.ListenSession.__new__(messaging_provider.ListenSession)
    session.inbox, session.inbox_cv, session.queue_size, session.full_noted, session.log = deque(), threading.Condition(), 10, False, lambda line: None
    run = SimpleNamespace(stale=False)
    for text in (LINE, "outra linha qualquer"):      # validate: allow english-only -- a fictional free line in Portuguese
        session.take(run, json.dumps({"event": "update", "update": update(text)}).encode("utf-8"))
    assert [type(u["received"]) for u in session.inbox] == [float, float]
    for found in list(session.inbox):
        w.b.bridge.handle(found)
        ek.settle(w)
    assert w.model.calls == 0 and held(w) == "outra linha qualquer" and len(notices(w)) == 2      # validate: allow english-only -- a fictional free line in Portuguese


def test_a_queue_entry_with_no_stamp_is_held(world):
    w = world()
    assert w.b.bridge.keep(w.b.project, ek.OWNER, LINE)
    w.b.bridge.drain()
    ek.settle(w)
    assert w.model.calls == 0 and held(w) == LINE and notices(w)


def test_a_message_missed_while_the_platform_was_away_is_no_received_line(world, monkeypatch):
    """DISCORD-GAP: an update marked `missed` says only that a chat wrote. It takes no held line's place, answers no notice and reaches no gate."""
    w = world()
    say(w, LINE)
    told = []
    w.b.bridge.__class__ = messaging_stop.StopBridge
    monkeypatch.setattr(w.b.bridge, "missed", told.append, raising=False)
    kept = dict(w.b.bridge.notice.held[ek.OWNER])
    assert say(w, None, missed=True, received=later()) == []
    assert told == [ek.OWNER] and w.b.bridge.notice.held[ek.OWNER] == kept and len(notices(w)) == 1 and w.model.calls == 0


# --- the places that hold or keep a line of a sender who was not told ---------------------------------------------------------------------------------


def test_a_line_about_a_waiting_card_is_held_at_once_and_continue_sends_it_to_that_card(world, monkeypatch):
    w = world(prestate="card_last")
    asked, started = [], []
    monkeypatch.setattr(w.b.bridge.ops, "card_revise", lambda project, number, sha, text, **more: asked.append((number, text)) or {"say": "ok", "resend": None})
    real = w.b.bridge.start
    monkeypatch.setattr(w.b.bridge, "start", lambda *a, **k: started.append(a) or real(*a, **k))
    line = "muda para as 15h"      # validate: allow english-only -- the Portuguese line under test
    say(w, line)
    assert not started, "the line waits before any job is started"
    card = w.b.bridge.notice.held[ek.OWNER]["card"]
    record = notices(w)[-1]
    tap(w, "continue", record)
    tap(w, "continue", record)
    assert asked == [(card["pending_id"], line)]


def test_a_line_queued_before_the_notice_is_held_when_drained_after_it(world):
    w = world()
    with line_received.hold(time.time()):
        assert w.b.bridge.keep(w.b.project, ek.OWNER, "outra linha qualquer")      # validate: allow english-only -- a fictional free line in Portuguese
    say(w, LINE)
    w.b.bridge.notice.held.clear()
    w.b.bridge.drain()
    ek.settle(w)
    assert w.model.calls == 0 and held(w) == "outra linha qualquer"      # validate: allow english-only -- a fictional free line in Portuguese


def test_say_called_directly_keeps_no_word_of_a_line_of_a_sender_who_was_not_told(world):
    w = world()
    assert ops.say(w.path, LINE, channel="messaging", sender=ek.OWNER_KEY).get("notice")
    found = [str(p) for p in Path(w.tmp_path).rglob("*") if p.is_file() and b"zanzibar" in p.read_bytes()]
    assert found == [] and w.model.calls == 0


def test_an_open_question_stays_when_the_line_that_does_not_answer_it_waits(world):
    w = world(prestate="write_draft_title")
    slot = ops_natural._slot("messaging", ek.OWNER_KEY)
    assert ops_natural._live(slot) is not None
    ops.say(w.path, LINE, channel="messaging", sender=ek.OWNER_KEY)
    assert ops_natural._live(slot) is not None and w.model.calls == 0


# --- two projects -------------------------------------------------------------------------------------------------------------------------------------


def add_second_project(w):
    """A copy of the first project with its own store and data, its conversation on."""
    folder = Path(w.tmp_path) / "second-shop"
    shutil.copytree(w.path, folder)
    config = Path(str(ops.config(str(folder))["path"]))
    own = Path(w.tmp_path) / "second"
    own.mkdir()
    changed = dict(json.loads(config.read_text(encoding="utf-8")), data_dir=str(own / "data"), store_db=str(own / "store.db"), sources_dir=str(own / "sources"))
    config.write_text(json.dumps(changed), encoding="utf-8")
    shown = ops.config(str(folder))
    ops.accept_config(str(folder), shown["sha256"], widen=shown.get("widening_sha256"))
    project = {"id": shell_kit.project_id(str(folder)), "name": "second-shop", "path": str(folder), "data_dir": str(own / "data")}
    w.b.bridge.everyone.append(project)
    w.b.bridge.projects.append(project)
    return project


SWITCH = "muda para o projeto second-shop"      # validate: allow english-only -- the Portuguese line under test


def test_turn_it_off_acts_on_the_project_of_its_notice(world):
    w = world()
    second = add_second_project(w)
    say(w, LINE)
    first = notices(w)[-1]
    say(w, SWITCH)
    tap(w, "off", first)
    assert off(w) and not off(w, second["path"])


def test_continue_on_an_older_notice_never_sends_the_line_of_another_project(world):
    w = world()
    second = add_second_project(w)
    say(w, LINE)
    first = notices(w)[-1]
    say(w, SWITCH)
    say(w, "outra linha qualquer")      # validate: allow english-only -- a fictional free line in Portuguese
    record = notices(w)[-1]
    assert record["project"] == second["id"]
    assert sentence(w, "CONV_NOTSENT") in tap(w, "continue", first) and w.model.calls == 0 and held(w)
    tap(w, "continue", record)
    assert w.model.calls == 1 and held(w) is None


# --- delivery, platforms, terms, privacy --------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["deferred", "failed", "timeout"])
def test_nothing_leaves_before_a_confirmed_delivery(world, monkeypatch, kind):
    w = world()
    real = w.b.bridge.deliver

    def broken(chat, message, *more):
        raise messaging_provider.MessengerError(kind, "planted")
    monkeypatch.setattr(w.b.bridge, "deliver", broken)
    say(w, LINE)
    assert w.model.calls == 0 and held(w) == LINE and not notices(w)
    say(w, "outra linha qualquer", received=later())      # validate: allow english-only -- a fictional free line in Portuguese
    assert w.model.calls == 0 and not notices(w), "the person was told nothing, so a line received later is held too"
    monkeypatch.setattr(w.b.bridge, "deliver", real)
    sent = say(w, LINE)
    assert is_notice(w, sent[-1]) and w.model.calls == 0


def test_a_platform_with_no_buttons_gets_the_words_and_a_yes_continues(world):
    w = world()
    w.b.caps(buttons=False, attachments=True)
    sent = say(w, LINE)
    assert sentence(w, "CONV_NOTICE_WORDS") in sent[-1] and notices(w)[-1]["actions"] == {}
    say(w, YES, received=later())
    assert w.model.calls == 1


def test_on_email_a_yes_that_is_not_a_reply_sends_nothing(world):
    w = world(platform="email")
    say(w, LINE)
    sent = say(w, YES, received=later())      # a free line like any other: it is read, and the held one is dropped, not sent
    assert sentence(w, "CONV_NOTSENT") in sent and held(w) is None and not off(w)


def test_the_notice_comes_once_and_again_only_when_the_terms_change(world):
    w = world()
    say(w, LINE)
    say(w, "/conversation off", received=later())
    say(w, "/conversation on", received=later())
    say(w, LINE, received=later())
    assert len(notices(w)) == 1 and w.model.calls == 1
    ctx = ops_core.context(w.path)
    row = turn_gate.readable(ctx["cfg"])["route"]
    assert REAL_TOLD(ctx, ek.OWNER_KEY, row, later())
    assert REAL_TOLD(ctx, ek.OWNER_KEY, dict(row, cache_breakpoint=9), later()), "a technical change asks nobody again"
    assert not REAL_TOLD(ctx, ek.OWNER_KEY, dict(row, retention="other terms"), later())


def test_the_held_line_is_in_no_log_store_queue_or_file(world):
    w = world()
    say(w, LINE)
    assert held(w) == LINE and not w.b.bridge.waiting
    assert not any("zanzibar" in line for line in w.b.log)
    found = [str(p) for p in Path(w.tmp_path).rglob("*") if p.is_file() and b"zanzibar" in p.read_bytes()]
    assert found == []


@pytest.mark.parametrize("sender", ["owner", "reader_interpret"])
def test_each_covered_sender_gets_the_notice(world, sender):
    w = world(sender=sender)
    who = ek.SENDER_ID[sender]
    before = len(w.b.sent())
    w.b.bridge.handle(update(LINE, sender=who, chat=who))
    ek.settle(w)
    assert is_notice(w, w.b.sent()[before]["message"]["text"]) and w.model.calls == 0


def test_a_sender_who_talks_without_interpret_gets_the_notice(world, monkeypatch):
    monkeypatch.setattr(ek, "PROFILES", {**ek.PROFILES, "owner": [g for g in ek.PROFILES["owner"] if g != "interpret"]})
    w = world()
    assert is_notice(w, say(w, LINE)[-1]) and w.model.calls == 0 and held(w) == LINE


def test_a_sender_with_neither_group_gets_the_refusal_and_never_the_notice(world):
    w = world(sender="reader")
    w.b.bridge.handle(update(LINE, sender=ek.SENDER_ID["reader"], chat=ek.SENDER_ID["reader"]))
    ek.settle(w)
    assert not notices(w) and w.model.calls == 0


# --- the four callers, and what code answers ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["interpreter", "composer", "mail-reviser", "event-reviser"])
def test_each_caller_makes_no_request_for_a_sender_who_was_not_told(request, monkeypatch, kind):
    env = Env(kind, request, monkeypatch)
    made = env.made()
    monkeypatch.setattr(conversation, "told", lambda ctx, sender, row, received: False)
    got = env.attempt()
    assert env.made() == made, (kind, got)
    if kind == "composer":
        assert got["composed"] is False and got["body"] == tmc.SPAN, "a mail draft opens with the person's own words"
    elif kind != "interpreter":
        assert got == {"notice": True}
    monkeypatch.setattr(conversation, "told", lambda ctx, sender, row, received: True)
    env.attempt()
    assert env.made() > made, "the control: a told sender's line is sent"


def test_a_number_after_a_list_is_answered_by_code_for_a_sender_who_was_not_told(calendar_world, monkeypatch):
    tel.meetings_listed(calendar_world, monkeypatch)
    model = tel.Model(monkeypatch)
    monkeypatch.setattr(conversation, "told", lambda ctx, sender, row, received: False)
    assert tel.says(tel.say(calendar_world, "o 3"), tel.CARD_1) and model.calls == 0      # validate: allow english-only -- the Portuguese line under test
