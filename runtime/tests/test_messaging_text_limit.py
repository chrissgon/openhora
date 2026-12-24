"""Tests of the limit of a person's text on a messaging app (INBOUND-TEXT-CAP, #1070): the row `text-too-long` of runtime/turn_order.py. One character past the limit the message is
refused whole with one sentence, before any parser sees it; at the limit it goes on. Over the real bridge and the real operations layer, with a stand-in provider and model. Offline.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging_text_limit.py
"""
from __future__ import annotations

import pytest

import standin_tree as st
from test_calendar_write import world as calendar_world  # noqa: F401
from test_ask import accept
from test_commands_in_words import OWNER, docs, rig, world  # noqa: F401
from test_file_read import drives  # noqa: F401

inbound = st.load("messaging_inbound")
messaging_turn = st.load("messaging_turn")
natural = st.load("natural")
ops = st.load("ops")
person_text = st.load("person_text")
phrases = st.load("phrases")

LIMIT = person_text.DEFAULT
FILE = {"ref": "r1", "name": "notes.pdf", "size": 5, "type": "application/pdf"}


@pytest.fixture
def parsed(monkeypatch):
    """Every call of the parse of an update and of the reader of a line."""
    calls = []
    for module, name in ((inbound, "parse"), (inbound, "bare_command"), (natural, "understand")):
        real = getattr(module, name)
        monkeypatch.setattr(module, name, lambda *a, _real=real, _name=name, **k: calls.append(_name) or _real(*a, **k))
    return calls


def deliver(rig, text, who=OWNER, **more):  # noqa: F811
    rig.bridge.handle({"update_id": 1, "sender": who, "chat": who, "private": True, "text": text, "action": None, "action_ref": None, "reply_to": None, **more})
    for thread in list(rig.bridge.threads):      # the jobs the line started, so that a second message would be seen
        thread.join(10)


def sentence(rig, n, limit=LIMIT, why="long", way="files"):  # noqa: F811
    return person_text.sentence({"why": why, "n": n, "max": limit}, {"language": rig.language}, way)


def takes_files(rig, monkeypatch, yes=True):  # noqa: F811
    caps = {**rig.bridge.messenger.capabilities(), "attachments": yes}
    monkeypatch.setattr(rig.bridge.messenger, "capabilities", lambda: caps)


@pytest.mark.parametrize("files", [True, False])
@pytest.mark.parametrize("start", ["", "/remind 15:00 ", "/no-such-command ", "sim "])
def test_a_message_past_the_limit_is_told_once_and_read_by_nobody(rig, parsed, monkeypatch, start, files):  # noqa: F811
    takes_files(rig, monkeypatch, files)
    before = len(ops.conversation(rig.world["path"])["messages"])
    deliver(rig, start + "a" * (LIMIT + 1 - len(start)))
    assert rig.texts(OWNER) == [sentence(rig, LIMIT + 1, way="files" if files else "parts")]
    assert parsed == [] and rig.asked == [] and len(ops.conversation(rig.world["path"])["messages"]) == before


def test_a_message_at_the_limit_is_read(rig, parsed):  # noqa: F811
    deliver(rig, "/remind 15:00 " + "a" * (LIMIT - 14))
    assert "parse" in parsed and not any(phrases.text("TEXT_LIMIT_WAY_PARTS", {"language": rig.language}) in t for t in rig.texts(OWNER))


def test_plain_korean_at_the_limit_is_read_and_a_text_that_grows_is_not(rig, parsed):  # noqa: F811
    deliver(rig, "/remind 15:00 " + "각" * (LIMIT - 14))
    assert "parse" in parsed
    parsed.clear()
    deliver(rig, "\ufdfa" * LIMIT)
    assert parsed == [] and rig.texts(OWNER)[-1] == sentence(rig, 6 * LIMIT, why="folded", way="files" if rig.bridge.messenger.capabilities().get("attachments") else "parts")


def test_a_file_with_a_caption_past_the_limit_is_refused_with_it(rig, parsed, monkeypatch):  # noqa: F811
    takes_files(rig, monkeypatch)
    fetched = []
    monkeypatch.setattr(rig.bridge.messenger, "fetch_attachment", lambda *a, **k: fetched.append(a), raising=False)
    monkeypatch.setattr(rig.bridge.attach, "arrived", lambda *a, **k: fetched.append(a))
    deliver(rig, "a" * (LIMIT + 1), attachments=[FILE])
    assert rig.texts(OWNER) == [sentence(rig, LIMIT + 1) + " " + phrases.text("TEXT_LIMIT_FILE_LEFT", {"language": rig.language})]
    assert fetched == [] and parsed == []
    deliver(rig, "a" * LIMIT, attachments=[FILE])
    assert len(fetched) == 1, "at the limit the file goes on"


def test_a_text_that_did_not_come_is_told_by_its_length(rig, parsed):  # noqa: F811
    deliver(rig, None, text_length=25000)
    assert parsed == [] and len(rig.texts(OWNER)) == 1 and rig.texts(OWNER)[0].startswith(sentence(rig, 25000).split(".")[0])


def test_a_sender_who_is_not_listed_is_told_nothing(rig, parsed):  # noqa: F811
    deliver(rig, "a" * (LIMIT + 1), who="4040404040")
    assert rig.sent() == [] and parsed == []


def test_a_forward_and_a_tap_are_not_measured(rig):  # noqa: F811
    deliver(rig, "a" * (LIMIT + 1), forwarded=True)
    assert rig.texts(OWNER) == [phrases.text("FWD_NOT_A_REQUEST", {"language": rig.language})]
    turn = messaging_turn.Turn(update={"action": "1:yes", "text": "a" * (LIMIT + 1)}, sender=OWNER, chat=OWNER, listed=[rig.project])
    assert messaging_turn.text_too_long(rig.bridge, turn) is False


def test_the_projects_own_limit_is_the_one_that_counts(rig, parsed):  # noqa: F811
    accept(rig.world["path"], text_limit=1000)
    deliver(rig, "a" * 1001)
    assert parsed == [] and rig.texts(OWNER)[-1].startswith(sentence(rig, 1001, 1000).split(".")[0])
    accept(rig.world["path"], text_limit=9000)
    deliver(rig, "/no-such-command " + "a" * 8500)
    assert "parse" in parsed


def test_the_log_has_no_size_no_sender_and_no_text(rig):  # noqa: F811
    lines = []
    rig.bridge.log = lines.append
    deliver(rig, "secret words " * 1000)
    assert lines == ["a text over the limit was refused"]


def test_a_text_that_did_not_come_is_told_of_a_configuration_that_waits(rig):  # noqa: F811
    from test_ask import write_config
    write_config(rig.world["path"], text_limit=1000)      # not accepted: nothing is served
    rig.bridge.config_pending({"private": True, "text": None, "action": None, "text_length": 25000}, OWNER, OWNER)
    assert rig.texts(OWNER) == [phrases.text("CONFIG_PENDING", {"language": rig.language})]


def test_a_message_within_the_limit_is_not_refused_because_a_reminder_question_is_open(rig, monkeypatch):  # noqa: F811
    deliver(rig, "/remind call Ana tomorrow")
    assert OWNER in rig.bridge.remind.drafts
    lines = []
    monkeypatch.setattr(rig.bridge, "say", lambda project, chat, text: lines.append(text))
    long = "Write a summary of this text: " + "w " * 3978          # 7,985 characters as it is kept, over the limit with the line of the question
    deliver(rig, long)
    assert len(lines) == 1 and lines[0].strip() == long.strip() and OWNER not in rig.bridge.remind.drafts
