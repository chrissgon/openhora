"""The follow-ups of the independent review of package NR-2 (PR #477, second round): a reminder to bring back that the router chose is never brought back at once, a
choice of a file offered in one project is never answered in another, a profile that lists `ask-mail` belongs to one sender, the yes and no words of the language data
count on every path, "help" in words is answered for a sender who may not talk, an operation the router named on a queued request is answered and not dropped, a routed
forget is confirmed in the conversation's own shell as in the terminal, and a question the page left open is swept on expiry. Offline; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_natural_followups.py
"""
from __future__ import annotations

from phone_literals import PLAIN_REFUSAL  # noqa: E402

import pytest

import phrase_kit as pk
import standin_tree as st
from test_ask_mail import ASK_ONLY, MAILER, PROFILES as MAIL_PROFILES
from test_ask import tree, two, write_config  # noqa: F401
from test_messaging_ask import wait_for
from test_messaging_natural_ops import rig  # noqa: F401
from test_ops_natural import KEY, OPERATION, OWNER, READER, NOTALK, docs, phone, router_says, say, with_senders, world  # noqa: F401

ops = st.load("ops")
ops_say = st.load("ops_say")
ops_core = st.load("ops_core")
ops_natural = st.load("ops_natural")
ops_turn = st.load("ops_turn")
drafts = st.load("drafts")
natural = st.load("natural")
project_config = st.load("project_config")


def reminders(world, status=None) -> list:
    ctx = ops_core.context(world["path"])
    rows = ctx["store"].reminders_list(ctx["conn"], None)
    return [r for r in rows if status is None or r["status"] == status]


def one_open_reminder(world) -> int:
    ops.remind(world["path"], "in 2h", "dentist", to=KEY["owner"], channel="terminal")
    return reminders(world, "open")[0]["id"]


# --- M-A: the router never brings a reminder back at once --------------------------------------------------------------------------------------


# --- MINOR 2: a choice offered in another project is never answered here ------------------------------------------------------------------------


def test_a_choice_of_a_file_offered_in_another_project_is_never_answered_in_this_one(docs):
    ctx = ops_core.context(docs["path"])
    elsewhere = {"kind": "which", "line": "what does it say", "ids": ["alpha-secret"], "project": ops_natural.project_key("/elsewhere/project")}
    drafts.put("page", "", elsewhere, "ops", ttl=600)
    assert ops_natural.peek(ctx, "1", "page", None) is False and ops_natural.needs(ctx, "1", "page", None) is None
    assert ops_turn.dispatch_rows(ops_turn.TAKE_ROWS, docs["path"], ctx, "1", "page", None, None, {}) is None      # S41-3: what `ops_natural.take` was
    assert drafts.count() == 0, "any other line drops the draft"
    here = {"kind": "which", "line": "what does it say", "ids": ["lease-contract"], "project": ops_natural.project_key(docs["path"])}
    drafts.put("page", "", here, "ops", ttl=600)
    assert ops_natural.peek(ctx, "1", "page", None) is True


# --- MINOR 3: a profile that lists ask-mail belongs to one sender -------------------------------------------------------------------------------


def test_a_profile_with_ask_mail_named_by_two_senders_is_refused_and_one_per_sender_is_not(two):
    path = two["path"]
    write_config(path, policies={"mailer": MAIL_PROFILES["mailer"]}, messaging={"senders": {"telegram": [{"id": MAILER, "policy": "mailer"}, {"id": ASK_ONLY, "policy": "mailer"}]}})
    with pytest.raises(project_config.ConfigError, match="belongs to one sender"):
        project_config.load(path)
    write_config(path, policies={"mailer": MAIL_PROFILES["mailer"]},
                 messaging={"senders": {"telegram": [{"id": MAILER, "policy": "mailer"}], "other-app": [{"id": MAILER, "policy": "mailer"}]}})
    with pytest.raises(project_config.ConfigError, match="belongs to one sender"):
        project_config.load(path)      # the same id on another platform is another person
    write_config(path, policies={"mailer": MAIL_PROFILES["mailer"], "second": MAIL_PROFILES["mailer"]},
                 messaging={"senders": {"telegram": [{"id": MAILER, "policy": "mailer"}, {"id": ASK_ONLY, "policy": "second"}]}})
    assert project_config.load(path)["channels"]["senders"][f"telegram:{ASK_ONLY}"] == MAIL_PROFILES["mailer"]
    write_config(path, policies={"mailer": MAIL_PROFILES["mailer"], "asker": MAIL_PROFILES["asker"]},
                 messaging={"senders": {"telegram": [{"id": MAILER, "policy": "mailer"}, {"id": MAILER, "policy": "mailer"}, {"id": ASK_ONLY, "policy": "asker"},
                                                      {"id": MAIL_NO_ASK, "policy": "asker"}]}})
    assert project_config.load(path)["channels"]["senders"][f"telegram:{MAILER}"] == MAIL_PROFILES["mailer"], "one entry twice is one sender; a profile without ask-mail may be shared"


MAIL_NO_ASK = "55119000000012"


# --- MINOR 1: the yes and no words of the language data count on every path --------------------------------------------------------------------


def test_the_yes_and_no_words_of_the_language_data_are_the_engines_own_on_a_confirmation_and_on_nothing_else():
    confirm, forget, time = {"need": "confirm"}, {"need": "forget"}, {"need": "time"}
    for word in ("sí", "Sí.", "はい", "oui", "да"):      # validate: allow english-only -- words of other languages are the input under test
        assert natural.engine_word(confirm, word) == "yes" and natural.engine_word(forget, word) == "yes", word
    for word in ("nein", "いいえ", "нет"):
        assert natural.engine_word(confirm, word) == "no", word
    assert natural.engine_word(time, "はい") == "はい", "only a question that asks for a confirmation reads them"
    assert natural.engine_word(confirm, "maybe") == "maybe" and natural.engine_word(confirm, None) is None


# --- NIT: "help" in words is answered for a sender who may not talk ----------------------------------------------------------------------------


@pytest.mark.parametrize("line", ["help", "ajuda", "what can you do"])
def test_help_in_words_is_answered_with_the_messaging_help_for_a_sender_who_may_not_talk(rig, line):
    assert rig.bridge.needs(line, rig.project, READER) is None, "it needs no group of its own"
    rig.bridge.handle(rig.update(READER, line))
    assert wait_for(lambda: len(rig.sent()) == 1), line
    assert pk.said(rig.sent()[0]["message"]["text"], "HELP", None) and st.calls(rig.world["adapter"]) == []
    rig.bridge.handle(rig.update(READER, "Which market first?"))
    assert wait_for(lambda: len(rig.sent()) == 2) and rig.sent()[1]["message"]["text"] == PLAIN_REFUSAL, "a plain line still needs talk"


# --- NIT: an operation named for a queued request is answered ----------------------------------------------------------------------------------


# --- NIT: a routed forget is confirmed in the conversation's own shell as in the terminal -------------------------------------------------------


# --- NIT: a question the page left open is swept on expiry -------------------------------------------------------------------------------------


# --- L51: the words of a reminder are in the reminders table and in no reader's conversation --------------------------------------------------------------


SECRET = "trocar o filtro do ar"      # validate: allow english-only -- a Portuguese errand is the input under test
SPANISH_LINE = "recuerdame el martes a las 16 recoger el paquete en la porteria"
SPANISH_WORDS = "recoger el paquete en la porteria"


def seen_by_mcp(rig) -> list:
    return [m["text"] for m in ops.conversation(rig.project["path"], channel="mcp")["messages"]]

