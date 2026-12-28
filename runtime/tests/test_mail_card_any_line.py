"""Any line after the card of an e-mail reaches the model with the card (issue 1381; runtime/ops_card_revise.py, runtime/messaging_turn.py the kind `decision-card-revise`, limit L63).

No list of words decides it. The model reads a line that code does not own; when the e-mail stays as it was, and no quoted text was asked, the line goes on as a normal line. A card
whose text the person marked as exact keeps the old gate, and the pending decision keeps that mark. Over the real operations layer with test_mail_revise_flow.py's stand-ins, and
through the real bridge with a stand-in messenger. No model, no network; every name and address is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_mail_card_any_line.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
from test_mail_compose_flow import ADDRESS, card_lines, clock, forget, op, phone, text_of  # noqa: F401
from test_mail_revise_flow import CLOSED, FAILED_KEY, GROUPS, SUBJECT, Model, check, hostile, live_card, nothing_sent, open_cards, opened, reply_is, revise, says, setup, status  # noqa: F401
from test_mail_revise_gate import exact_decision, exact_line
from test_send_own_account import ACCOUNTS, world  # noqa: F401  (the own-account mail world)

ops = st.load("ops")
ops_core = st.load("ops_core")
mail_revise = st.load("mail_revise")
turn_gate = st.load("turn_gate")
phrases = st.load("phrases")

PLAIN = "Olá,\n\nGostaria de marcar uma reunião amanhã às 16h. Você teria disponibilidade?"      # validate: allow english-only -- a Portuguese card text
SHORTER = "Olá,\n\nPodemos nos reunir amanhã às 16h?"      # validate: allow english-only -- a Portuguese card text


def plain_card(world, monkeypatch, **answers):
    """A card of an e-mail the model worded (no mark of exact text)."""
    model = setup(world, monkeypatch, interpret=op("mail-send", {"to": ADDRESS, "subject": SUBJECT, "body": PLAIN}),
                  compose=json.dumps({"subject": SUBJECT, "body": PLAIN}, ensure_ascii=False), **answers)
    number, sha = opened(world, phone(world, f"Envie um email para {ADDRESS} assunto {SUBJECT}. {PLAIN}"))      # validate: allow english-only -- the Portuguese line under test
    return model, number, sha


def same():
    return json.dumps({"subject": SUBJECT, "body": PLAIN}, ensure_ascii=False)


@pytest.mark.parametrize("line", ["deixa mais curto", "muito formal", "make it warmer"])      # validate: allow english-only -- the lines of the issue
def test_a_change_said_with_no_word_of_the_old_lists_replaces_the_card(world, clock, monkeypatch, line):
    model, old, sha = plain_card(world, monkeypatch, revise=hostile(SHORTER, SUBJECT))
    got = revise(world, old, sha, line)
    assert says(got["say"], "RV_DONE_MAIL") and got["resend"] != old and len(model.of("revise")) == 1
    assert text_of(card_lines(world, got))[-1] == "Podemos nos reunir amanhã às 16h?"      # validate: allow english-only -- the new card's text


@pytest.mark.parametrize("line", ["adiciona leite na lista de compras", "obrigado", "qual o clima amanhã?", "o email 2 é sobre o quê?"])      # validate: allow english-only -- ordinary lines
def test_a_line_that_leaves_the_e_mail_as_it_was_goes_on_and_nothing_is_said(world, clock, monkeypatch, line):
    model, old, sha = plain_card(world, monkeypatch, revise=same())
    assert revise(world, old, sha, line) == {"pass": True}
    assert len(model.of("revise")) == 1 and open_cards(world) == [old] and status(world, old) == "open"
    assert ADDRESS not in model.of("revise")[0]["user"] and "pat@example.com" not in model.of("revise")[0]["user"], "the recipients never go to the model"
    nothing_sent(world)


@pytest.mark.parametrize("answer,key", [(None, "IX_DOWN"), (RuntimeError("boom"), "IX_DOWN"), ("not json", FAILED_KEY), (hostile(PLAIN + "\nhttps://elsewhere.example"), FAILED_KEY), (json.dumps({"recipient": ""}), "RV_RECIPIENTS")],
                         ids=["slow", "exception", "not-json", "link", "no-recipient"])
def test_a_line_that_may_have_been_a_change_is_told_so_and_never_goes_on_as_something_else(world, clock, monkeypatch, answer, key):
    """The next reader does not see that a card can be changed: "deixa mais curto" would become a new request there."""
    model, old, sha = plain_card(world, monkeypatch, revise=answer)
    assert reply_is(revise(world, old, sha, "deixa mais curto"), key, old, unread=key == "IX_DOWN")      # validate: allow english-only -- a change with no word of the old lists
    assert open_cards(world) == [old] and status(world, old) == "open"


def test_a_line_with_a_quoted_text_keeps_the_sentence_when_the_e_mail_stays_as_it_was(world, clock, monkeypatch):
    model, old, sha = plain_card(world, monkeypatch, revise=same())
    assert reply_is(revise(world, old, sha, 'coloque "Renato Bragança" no fim'), FAILED_KEY, old)      # validate: allow english-only -- a line with a quoted text


def test_a_refused_admission_lets_a_line_go_on(world, clock, monkeypatch):
    model, old, sha = plain_card(world, monkeypatch, revise=same())
    monkeypatch.setattr(turn_gate, "admit", lambda *a, **k: turn_gate.Refusal(turn_gate.DAY))
    assert revise(world, old, sha, "obrigado") == {"pass": True} and model.of("revise") == []


def test_a_card_decided_while_the_model_answered_lets_an_ordinary_line_go_on(world, clock, monkeypatch):
    model, old, sha = plain_card(world, monkeypatch, revise=same())
    real = model.complete

    def rejecting(route_id, system, user, **kw):
        if system == mail_revise.prompt_template():
            ops.reject(world["path"], old, channel="terminal")
        return real(route_id, system, user, **kw)
    monkeypatch.setattr(st.load("interpreter_route"), "complete", rejecting)
    assert revise(world, old, sha, "obrigado") == {"pass": True} and open_cards(world) == []


@pytest.mark.parametrize("line", ["sim", "não", "cancela", "2", "3.", "#2"])      # validate: allow english-only -- the words and numbers code owns
def test_a_decision_word_and_a_number_are_not_shown_to_the_model(world, clock, monkeypatch, line):
    model, old, sha = plain_card(world, monkeypatch, revise=same())
    assert check(world, old, sha, line) is None and model.of("revise") == []


# --- the exact text ----------------------------------------------------------------------------------------------------------------------------------


def exact_card(world, monkeypatch, **answers):
    model = setup(world, monkeypatch, interpret=exact_decision(PLAIN), **answers)
    number, sha = opened(world, phone(world, exact_line(PLAIN)))
    return model, number, sha


def marked(world, number):
    ctx = ops_core.context(world["path"])
    return ctx["store"].pending_get(ctx["conn"], number)["payload"].get(mail_revise.EXACT) is True


def test_the_pending_decision_keeps_the_mark_of_an_exact_text_and_only_of_one(world, clock, monkeypatch):
    _, number, _ = exact_card(world, monkeypatch, revise=same())
    assert marked(world, number)


def test_vacuity_a_card_the_model_worded_has_no_mark(world, clock, monkeypatch):
    _, number, _ = plain_card(world, monkeypatch)
    assert not marked(world, number)


@pytest.mark.parametrize("line", ["deixa mais curto", "obrigado"])      # validate: allow english-only -- lines with no word of the lists
def test_an_exact_text_card_keeps_the_old_gate(world, clock, monkeypatch, line):
    model, old, sha = exact_card(world, monkeypatch, revise=same())
    assert check(world, old, sha, line) is None and model.of("revise") == []


def test_a_change_of_an_exact_text_card_keeps_the_mark_on_the_new_card(world, clock, monkeypatch):
    model, old, sha = exact_card(world, monkeypatch, revise=hostile(PLAIN + "\nRenato", SUBJECT))
    got = revise(world, old, sha, 'coloque "Renato" no fim')      # validate: allow english-only -- a change of the text
    assert says(got["say"], "RV_DONE_MAIL") and marked(world, got["resend"])


def test_a_new_recipient_of_an_exact_text_card_keeps_the_mark(world, clock, monkeypatch):
    model, old, sha = exact_card(world, monkeypatch, revise=json.dumps({"recipient": "ana@client.example"}))
    got = revise(world, old, sha, "troque o destinatário para ana@client.example")      # validate: allow english-only -- a change of the recipient
    assert says(got["say"], "RV_DONE_RECIPIENT") and marked(world, got["resend"])


# --- a line that is mostly a time (the condition of S41-11, as on an event card) ------------------------------------------------------------------------------


def test_a_line_that_is_mostly_a_time_changes_the_e_mail(world, clock, monkeypatch):
    model, old, sha = plain_card(world, monkeypatch, revise=hostile(PLAIN.replace("16h", "15h"), SUBJECT))
    got = revise(world, old, sha, "a reunião é as 15h, não as 16h")      # validate: allow english-only -- the line under test
    assert says(got["say"], "RV_DONE_MAIL") and got["resend"] != old and len(model.of("revise")) == 1


@pytest.mark.parametrize("line", ["me lembra as 16h", "me lembra de tomar o remédio as 22h"])      # validate: allow english-only -- reminders
def test_a_reminder_stays_codes_and_is_not_shown_to_the_model(world, clock, monkeypatch, line):
    model, old, sha = plain_card(world, monkeypatch, revise=same())
    assert check(world, old, sha, line) is None and revise(world, old, sha, line) == {"pass": True}
    assert model.of("revise") == [] and open_cards(world) == [old]


@pytest.mark.parametrize("line", ["troca 15h por 16h", "troca o horário para 16h", "16h"])      # validate: allow english-only -- lines that are mostly a time
def test_a_line_that_is_mostly_a_time_goes_on_when_the_model_returns_the_card(world, clock, monkeypatch, line):
    model, old, sha = plain_card(world, monkeypatch, revise=same())
    assert check(world, old, sha, line) == "mail" and revise(world, old, sha, line) == {"pass": True}
    assert len(model.of("revise")) == 1 and open_cards(world) == [old]


def test_an_exact_text_card_does_not_read_a_reminder(world, clock, monkeypatch):
    model, old, sha = exact_card(world, monkeypatch, revise=same())
    assert check(world, old, sha, "me lembra as 16h") is None and model.of("revise") == []      # validate: allow english-only -- a reminder


def test_a_bare_time_that_answers_an_open_question_is_still_the_questions(world, clock, monkeypatch):
    model, old, sha = plain_card(world, monkeypatch, revise=same())
    assert check(world, old, sha, "16h") == "mail", "vacuity: with no question open the line reaches the model"
    ops_natural = st.load("ops_natural")
    monkeypatch.setattr(ops_natural, "peek", lambda ctx, said, channel, sender, claim=True: said == "16h")      # the sender's open question takes the line
    assert check(world, old, sha, "16h") is None and model.of("revise") == []
