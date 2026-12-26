"""A reply to the card of a refused pull request answers its review (REFUSAL-REPLY; #1437), over the real messaging bridge, operations layer and store. Stand-in messenger and code provider; offline,
invented names.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_refusal_reply.py
"""
from __future__ import annotations

import json
import string
import types

import pytest

import standin_tree as st
from test_effects import gate_project, shown_gate, tree  # noqa: F401  (a fixture)
from test_refusal_note import HIDDEN, ops, phrases, refusal_note, speak
from test_refusal_note_phone import PLACE, SENDER, make_bridge

drafts, ops_natural = st.load("drafts"), st.load("ops_natural")
AGAIN = "Write that part again, shorter"
ALL = ("read", "talk", "answer", "release", "reject-cancel")


@pytest.fixture
def desk(tree, tmp_path, monkeypatch):  # noqa: F811
    """`desk(...)` is a project with a refused pull request whose card was sent: `.reply(text)` sends a reply to it, `.said` is what reached the conversation, `.texts()` what was sent since."""
    def make(language="en", groups=ALL):
        case = gate_project(tree, gate=shown_gate(tree, HIDDEN))
        speak(case["path"], language, policies={"mine": {"groups": list(groups)}}, channels={"messaging": "mine"},
              messaging={"senders": {"telegram": [SENDER]}, "notices": "text", "page_url": None})
        made, project, sent = make_bridge(case, tmp_path, monkeypatch)
        number = case["item"]["id"]
        assert made.send_card(project, made.settings(project), ops.pending(case["path"], number), SENDER) is True
        card = [c for c in made.ledger.data["cards"] if c["pending_id"] == number][-1]
        before, said, say = len(sent().splitlines()), [], made.say
        monkeypatch.setattr(made, "say", lambda project, chat, text: said.append(text))

        def send(text, reply_to=None, chat=SENDER, private=True):
            made.handle({"update_id": 1, "sender": SENDER, "chat": chat, "private": private, "text": text, "action": None, "action_ref": None, "reply_to": reply_to})
            for thread in list(made.threads):
                thread.join(30)
            return ops.pending(case["path"], number)
        return types.SimpleNamespace(bridge=made, project=project, path=case["path"], number=number, said=said, say=say, send=send,
                                     reply=lambda text, **more: send(text, reply_to=card["message_id"], **more),
                                     texts=lambda: [json.loads(row)["message"]["text"] for row in sent().splitlines()[before:]])
    drafts.clear()
    yield make
    drafts.clear()


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_a_reply_to_the_card_of_a_refused_pull_request_answers_it_once(desk, language):
    d = desk(language)
    item = d.reply(AGAIN)
    assert (item["status"], item["answer"], d.said, len(d.texts())) == ("resolved", AGAIN, [], 1)
    assert d.reply("Another text")["answer"] == AGAIN and d.said == [] and f"#{d.number}" in d.texts()[-1], "a second reply changes nothing and is told so"


def test_a_sender_who_may_not_answer_changes_nothing_and_is_told(desk):
    d = desk(groups=("read", "talk"))
    assert d.reply(AGAIN)["status"] == "open" and d.said == [] and len(d.texts()) == 1


def test_a_reply_in_a_group_does_nothing(desk):
    d = desk()
    assert d.reply(AGAIN, chat="-100777", private=False)["status"] == "open" and d.said == [] and d.texts() == []


def test_a_line_that_is_no_reply_and_a_reply_with_another_choice_answer_nothing(desk):
    d = desk()
    assert d.send(AGAIN)["status"] == "open" and d.said == [AGAIN]
    numbered, bare = ["cancel request 1", "cancela o pedido 1"], ["cancel", "cancela", "cancel\n\n-- \nAna", "cancel\n\nOn Monday, Ana wrote:\n> The pull request was not opened."]
    assert [d.reply(line)["status"] for line in numbered + bare] == ["open"] * 6 and d.said == [AGAIN, *numbered]
    assert [text.startswith("I understood: cancel request #") for text in d.texts()] == [True] * 4, "a bare cancel asks about the request of the card (CARD-CANCEL)"


@pytest.mark.parametrize("text", [f"{AGAIN}\n\n-- \nAna", "Never mind.\nKeep the old text, only shorten the title.", "Cancel.\n\nWrite it again with only the header.",
                                  "deixa os dois", "stop that one", "Can you skip it?"])
def test_an_instruction_with_a_cancel_word_is_stored_whole_as_the_answer(desk, text):
    d = desk()
    assert (d.reply(text)["answer"], d.said) == (text, [])


def open_question(d):
    drafts.put("messaging", f"telegram:{SENDER}", {"kind": "write", "op": "event-create", "family": "calendar", "project": ops_natural.project_key(d.path), "slots": {"start": "2026-10-22T10:00"},
                                                   "origins": {}, "need": "title", "slot": "title", "options": [], "multi": False, "said": ["x"], "retries": 0, "sentence_key": "NW_ASK_TITLE",
                                                   "fields": {"when": "x"}}, "write", ttl=600)
    assert d.bridge.write_open(d.project, SENDER)


def question_open():
    return drafts.get("messaging", f"telegram:{SENDER}", "write")


@pytest.mark.parametrize("line", ["cancel", "release"])
def test_another_choice_on_the_card_is_never_offered_to_the_open_question(desk, line):
    d = desk()
    open_question(d)
    assert (d.reply(line)["status"], d.said) == ("open", [] if line == "cancel" else [line]) and question_open(), "the question still waits (CARD-CANCEL)"


def test_only_a_review_whose_sentence_says_answer_here_asks_for_an_answer():
    review = lambda **effect: {"kind": "review", "payload": {"effect": {"opened": False, **effect}}}  # noqa: E731
    for key in refusal_note.PULL_REQUEST:
        fields = {name: "x" for _b, name, _s, _c in string.Formatter().parse(phrases.text(key, {"language": "en"})) if name}
        says = "answer here" in phrases.text(key, {"language": "en"}, **fields).lower()
        assert refusal_note.asks(review(said=[key, fields])) is says, key
    assert not refusal_note.asks(review(why="stored before the phrases"))
    said = ["REFUSED_PR_TEXT_FORM", {}]
    assert refusal_note.asks(review(said=said)) and not refusal_note.asks(review(said=said, opened=True))
    assert not any(refusal_note.asks(review(said=bad)) for bad in (None, [], ["X", {}], ["REFUSED_PR_TEXT_FORM", {"a": "b"}], ["HIDDEN_CHARACTERS", {}]))
    assert not any(refusal_note.asks({"kind": "review", "payload": {"notes": bad}}) for bad in (5, [5], [[]], [None], "REVIEW_NOT_READ"))


def test_a_reply_to_the_card_is_not_the_answer_to_the_open_question_of_a_write(desk):
    d = desk()
    open_question(d)
    assert d.reply("Shorter")["answer"] == "Shorter" and question_open(), "the question still waits"


def test_a_reply_to_a_question_card_is_not_the_answer_to_the_open_question_of_a_write(desk):
    d = desk()
    d.bridge.ledger.add({"project": d.project["id"], "pending_id": d.number, "kind": "question", "content_sha256": "", "chat": SENDER, "message_id": "asked", "actions": {}, "sent_at": 0,
                         "whole": True, "approvable": False})      # the record a question sent as a reply leaves
    open_question(d)
    assert d.send("cancel", reply_to="asked")["answer"] == "cancel" and question_open() and d.said == []


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_progress_on_a_phone_leaves_out_the_type_and_the_place_of_an_error(desk, monkeypatch, language):
    d = desk(language)
    context = st.load("ops_core").context(d.path)
    context["conn"].execute("update tasks set state = 'failed', note = ? where id = ?", (refusal_note.unexpected(PLACE), ops.pending(d.path, d.number)["task_id"]))
    context["conn"].commit()
    monkeypatch.setattr(d.bridge, "say", d.say)
    d.send("/progress")
    assert PLACE not in d.texts()[-1] and phrases.phone("RUN_UNEXPECTED_SHORT", {"language": language}) in d.texts()[-1]
    assert all(PLACE in ops.progress(d.path, channel=channel)["text"] for channel in (None, "page")), "the terminal and the page still show it"


def test_the_note_on_a_phone_is_in_the_language_of_the_person():
    row = {"state": "failed", "note": refusal_note.unexpected(PLACE)}
    said = refusal_note.task(row, {"language": "en"}, "pt-BR", phone=True)["note"]
    assert said == phrases.phone("RUN_UNEXPECTED_SHORT", {"language": "pt-BR"}) != phrases.phone("RUN_UNEXPECTED_SHORT", {"language": "en"})
