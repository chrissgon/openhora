"""A command sent inside quotes is the command (issue #1071; runtime/messaging_inbound.py `bare_command`, runtime/messaging_turn.py `_read`), over the stand-in operations object and the stand-in messenger of
test_messaging.py. The sentences put in quotes what the person must send, so a person may send the quotes too. Before this, the card words read a quoted "/approve 2" as "approve, position 2": the second card of
the list and not decision number 2. A yes that approves keeps every limit it has. Offline; no model, no network; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging_command_in_quotes.py
"""
from __future__ import annotations

import re

import pytest

import phrase_kit as pk
import standin_tree as st
from test_messaging import SENDER, world  # noqa: F401  (the bridge world of test_messaging.py)
from test_messaging_card_words import approvals, decided, message_ids, nothing_decided, plan, went_to_say

messaging_turn = st.load("messaging_turn")
inbound = st.load("messaging_inbound")
phrases = st.load("phrases")

PAIRS = [('"', '"'), ("\u201c", "\u201d"), ("\u00ab", "\u00bb"), ("'", "'"), ("\u2018", "\u2019")]
ARGUMENTS = {"/conversation": " off", "/approve": " 2", "/reject": " 2 not now", "/release": " 2", "/answer": " 2 yes do it", "/ask": " when is it", "/add": " 3", "/discard": " 3",
             "/remind": " 15:00 call Ana", "/reminders": "", "/forget": " 3", "/pending": "", "/project": " northwind-shop", "/help": "",
             "/cancel": " 12", "/stop-task": " 12", "/retry": " 12"}
COMMANDS = sorted(set(re.findall(r"^(/[a-z-]+)", phrases.en("HELP"), re.M)))
SIGNATURE = "\n-- \nAna Souza"


def quoted(line, pair):
    return f"{pair[0]}{line}{pair[1]}"


def read(world, text, **fields):
    """What the envelope reads of one update: (the parse, the text every later row reads of the update itself)."""
    update = {"update_id": 1, "sender": SENDER, "chat": SENDER, "private": True, "text": text, "action": None, "reply_to": None, **fields}
    turn = messaging_turn.Turn(update=update, sender=SENDER, chat=SENDER, listed=world.projects)
    messaging_turn._read(world.bridge, turn)
    return turn.intent, turn.raw


def test_a_quoted_approve_with_the_list_of_cards_on_the_screen_approves_that_decision_number_and_never_that_position(world):
    world.items[2] = plan(2)
    world.items[5] = plan(5)
    world.bridge.tick()
    world.say("sim")          # two cards a word could decide: the numbered list, where position 2 is decision 5
    assert nothing_decided(world)
    world.say('"/approve 2"')
    assert approvals(world) == [(2, "b" * 64)]
    assert world.calls("say") == []


def test_the_commands_of_help_are_all_covered():
    assert set(COMMANDS) == set(ARGUMENTS)


@pytest.mark.parametrize("pair", PAIRS)
@pytest.mark.parametrize("command", sorted(ARGUMENTS))
def test_each_command_in_each_pair_of_quotes_is_read_as_with_none(world, command, pair):
    line = command + ARGUMENTS[command]
    assert read(world, quoted(line, pair)) == read(world, line)
    assert read(world, "  " + quoted(line, pair) + "\n")[1] == line


@pytest.mark.parametrize("pair", PAIRS)
def test_on_email_the_quoted_command_is_read_over_a_signature(world, pair):
    world.caps(actions_need_reply=True)
    assert read(world, quoted("/help", pair) + SIGNATURE) == ({"kind": "help"}, "/help")


def test_on_a_messaging_app_a_second_line_leaves_the_text_as_it_is(world):
    assert read(world, '"/help"' + SIGNATURE)[1] == '"/help"' + SIGNATURE


def test_a_command_with_the_bot_name_is_a_command(world):
    assert read(world, '"/help@example_bot"')[0] == {"kind": "help"}


@pytest.mark.parametrize("text", [
    'send "/approve 2"',                  # words outside the quotes
    '"/approve 2" please',
    '"/help".',
    '"/approve 2" "/approve 5"',          # two quoted parts
    '"sim" e "não"',  # validate: allow english-only -- the Portuguese line under test
    '"/approve 2',                        # a quote on one side only
    '/approve 2"',
    '"/approve 2\u201d',                  # two families
    '"/home/ana/x"',                      # a path, not a command word
    '"/approve 2\n/approve 5"',           # two lines
    "\u2018/answer 2 it\u2019s fine\u2019",          # a mark of the same family inside
    '"Chego \u00e0s 2, obrigado"',        # an e-mail's text dictated in quotes
    '""',
])
def test_a_line_that_is_not_one_quoted_command_is_not_touched(world, text):
    assert read(world, text)[1] == text and inbound.bare_command(text) is None


def test_a_caption_and_a_forward_are_not_touched(world):
    attachments = [{"file_id": "f1", "name": "a.txt", "mime": "text/plain", "size": 3}]
    intent, raw = read(world, '"/help"', attachments=attachments)
    assert raw == '"/help"' and intent["kind"] == "attachment" and intent["text"] == '"/help"'
    assert read(world, '"/help"', forwarded=True) == ({"kind": "forwarded"}, '"/help"')


def test_a_forwarded_quoted_approve_approves_nothing(world):
    world.items[2] = plan(2)
    world.bridge.tick()
    world.say('"/approve 2"', forwarded=True)
    assert nothing_decided(world) and pk.said(world.texts()[-1], "FWD_NOT_A_REQUEST")


def test_a_quoted_approve_keeps_the_grant_it_needs(world):
    world.config["channels"] = {"messaging": ["read", "talk"]}
    world.items[2] = plan(2)
    world.bridge.tick()
    world.say('"/approve 2"')
    assert nothing_decided(world) and world.calls("say") == []


@pytest.mark.parametrize("line", ["/help", "/pending", "/approve 2", "/reject 2"])
def test_a_quoted_command_with_a_question_about_a_write_open_is_the_command_and_answers_nothing(world, monkeypatch, line):
    answered = []
    monkeypatch.setattr(world.bridge, "write_open", lambda project, chat: True)
    monkeypatch.setattr(world.bridge, "write_answers", lambda project, chat, text: answered.append(text) or True)
    world.items[2] = plan(2)
    world.bridge.tick()
    before = len(world.sent())
    world.say(quoted(line, ("\u201c", "\u201d")))
    assert answered == [] and world.calls("say") == [] and len(world.sent()) == before + 1


def test_vacuity_without_the_quotes_taken_off_the_question_about_a_write_reads_the_line(world, monkeypatch):
    answered = []
    monkeypatch.setattr(inbound, "bare_command", lambda text: None)
    monkeypatch.setattr(world.bridge, "write_open", lambda project, chat: True)
    monkeypatch.setattr(world.bridge, "write_answers", lambda project, chat, text: answered.append(text) or False)
    world.say('"/help"')
    assert answered == ['"/help"']


# --- a yes or a no in quotes does what the bare word does, under the same limits (it did before this change too) ----------------------------------------------


@pytest.mark.parametrize("pair", PAIRS)
@pytest.mark.parametrize("word,outcome", [("sim", ([(2, "b" * 64)], [])), ("n\u00e3o", ([], [2]))])
def test_a_yes_or_a_no_in_quotes_does_what_the_bare_word_does(world, word, outcome, pair):
    world.items[2] = plan(2)
    world.bridge.tick()
    world.say(quoted(word, pair))
    assert decided(world) == outcome


@pytest.mark.parametrize("text,fields", [('"sim?"', {}), ('"sim"?', {}), ('"sim"', {"forwarded": True})])
def test_a_quoted_question_or_forward_approves_nothing(world, text, fields):
    world.items[2] = plan(2)
    world.bridge.tick()
    world.say(text, **fields)
    assert nothing_decided(world)


def test_on_email_a_quoted_command_is_not_a_reply_gesture_for_a_word(world):
    world.caps(buttons=False, actions_need_reply=True)
    world.items[2] = plan(2)
    world.bridge.tick()
    world.say("sim")
    assert nothing_decided(world) and went_to_say(world)
    world.say('"sim"', reply_to=message_ids(world)[0])
    assert approvals(world) == [(2, "b" * 64)]


# --- a command that is not read as one is no card word: its number is never a position of the list --------------------------------------------------------------

NEAR_APPROVE = ['"/approve 2".', '"/approve 2"!', '\u201c/approve 2"', '"/approve 2\u201d', '"/approve 2', '\u201e/approve 2\u201c', '\u201d/approve 2\u201d', "</approve 2>", "`/approve 2`",
                "*/approve 2*", "_/approve 2_", "(/approve 2)", '""/approve 2""', "\"'/approve 2'\"", '" /approve 2"', "\u200b/approve 2"]
NEAR_REJECT = ['"/reject 2".', '\u201c/reject 2"']


@pytest.mark.parametrize("line", NEAR_APPROVE + NEAR_REJECT)
def test_a_command_near_a_pair_of_quotes_never_decides_by_position(world, line):
    world.items[2] = plan(2)
    world.items[5] = plan(5)
    world.bridge.tick()
    world.say("sim")          # the numbered list: position 2 is decision 5
    world.say(line)
    assert nothing_decided(world)
    assert went_to_say(world) and world.calls("say")[0][2]["text"] == line.strip()          # it goes on as a plain line


@pytest.mark.parametrize("line", NEAR_APPROVE + NEAR_REJECT)
def test_a_command_near_a_pair_of_quotes_decides_no_single_card_either(world, line):
    world.items[5] = plan(5)
    world.bridge.tick()
    world.say(line)
    assert nothing_decided(world) and went_to_say(world)


@pytest.mark.parametrize("line", NEAR_APPROVE + NEAR_REJECT)
def test_where_such_a_line_goes_the_number_written_is_the_decisions_number(line):
    found = st.load("natural").decision(line.strip())
    assert found is None or found["args"] == {"pending_id": 2}


def test_a_slash_inside_a_word_is_no_command_mark():
    words = st.load("card_words")
    assert words.COMMAND_MARK.search("sim/ok") is None and words.COMMAND_MARK.search("e/ou") is None
    assert words.card_word("approve 2") == {"op": "approve", "n": 2, "all": False}
    assert words.card_shape('"/approve 2".') is not None          # still card-shaped for the readers that keep such a line away from free words
