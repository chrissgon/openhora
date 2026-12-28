"""A name of the person's own list brings a numbered question with each name and its full address, and the person's number chooses (issue 913, part 2; limits L60 and L63).

The phone path over the REAL operations layer with test_mail_compose_flow.py's stand-ins: a stand-in model, stand-in mailers on loopback, a stand-in clock. Nothing is
sent and no model is called. Every name and address is invented (`.example`).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_mail_contacts_flow.py
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import pytest

from test_mail_compose_flow import BARE, COMPOSED, SENDER, Model, card_lines, forget, has, nothing_sent, ops, ops_core, ops_natural_writes, op, phone, phrases, setup, drafts  # noqa: F401
from test_mail_compose_flow import clock  # noqa: F401
from test_send_own_account import world  # noqa: F401
from closed_heads import closed_heads, tier1_forms  # noqa: F401

pytestmark = pytest.mark.usefixtures("tier1_forms")

ANA = ("Ana", "ana@clinic.example")
PAULA = ("Ana Paula", "ana.paula@clinic.example")
BRUNO = ("Bruno", "bruno@clinic.example")
OWNER = ("read", "talk", "interpret", "mail-send", "ask-mail")
BODY = "the meeting moved to friday"
LINE = "Send an e-mail to Ana Paula saying " + BODY


def cfg(world):
    return ops_core.context(world["path"])["cfg"]


def keep(world, *pairs, text=None):
    """Writes the person's list in data_dir."""
    path = Path(cfg(world)["data_dir"]) / "contacts.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text if text is not None else json.dumps({"contacts": dict(pairs)}), encoding="utf-8")
    path.chmod(0o600)
    return path


def start(world, monkeypatch, *pairs, to="Ana", body=BODY, line=LINE, name="mail-send", groups=OWNER, compose=COMPOSED, sender=SENDER):
    slots = {key: value for key, value in (("to", to), ("body", body)) if value}
    model = setup(world, monkeypatch, interpret=op(name, slots), compose=compose, groups=groups)
    if pairs:
        keep(world, *pairs)
    return model, phone(world, line, sender)


def question(world, *pairs):
    return "\n".join([phrases.text("NW_MAIL_ASK_CONTACT", cfg(world))] + [f"{n}. {name} ({address})" for n, (name, address) in enumerate(pairs, 1)])


def today(world, to="Ana"):
    return phrases.text("NW_MAIL_ASK_TO", cfg(world), name=to) if to else phrases.text("NW_MAIL_ASK_TO_UNNAMED", cfg(world))


def no_card(world, out):
    assert not out.get("resend"), out["reply"]
    ctx = ops_core.context(world["path"])
    assert ctx["store"].pending_list(ctx["conn"], "open") == []
    nothing_sent(world)


def sent_to(world, out, address):
    assert out["resend"], out["reply"]
    assert has(card_lines(world, out), "CARD_MAIL_TO", cfg(world), addresses=address)
    nothing_sent(world)


def test_one_contact_that_fits_is_asked_with_its_full_address_and_1_opens_the_card(world, clock, monkeypatch):
    model, out = start(world, monkeypatch, PAULA, BRUNO)
    assert out["reply"] == question(world, PAULA)
    no_card(world, out)
    assert model.of("compose") == []
    sent_to(world, phone(world, "1"), PAULA[1])


def test_the_whole_name_picks_it_too(world, clock, monkeypatch):
    start(world, monkeypatch, ANA, PAULA)
    sent_to(world, phone(world, "ana paula"), PAULA[1])


def test_two_names_with_the_word_are_both_listed(world, clock, monkeypatch):
    _, out = start(world, monkeypatch, ANA, PAULA)
    assert out["reply"] == question(world, ANA, PAULA)
    no_card(world, out)


def test_only_ana_in_the_list_and_ana_paula_in_the_line_is_a_question_never_a_card(world, clock, monkeypatch):
    _, out = start(world, monkeypatch, ANA)
    no_card(world, out)
    assert out["reply"] == question(world, ANA)


def test_two_names_one_letter_apart_are_both_listed(world, clock, monkeypatch):
    mariana, mariane = ("Mariana", "mariana@clinic.example"), ("Mariane", "mariane@clinic.example")
    _, out = start(world, monkeypatch, mariana, mariane, to="Mariana", line="Send an e-mail to Mariana saying " + BODY)
    assert out["reply"] == question(world, mariana, mariane)


def test_a_name_that_stands_only_in_the_body_offers_no_contact(world, clock, monkeypatch):
    body = "Joana arrived"
    _, out = start(world, monkeypatch, ("Joana", "joana@clinic.example"), to="Joana", body=body, line="Send an e-mail saying " + body)
    assert out["reply"] == today(world, "Joana")
    no_card(world, out)


def test_the_other_name_of_the_line_is_listed_too(world, clock, monkeypatch):
    _, out = start(world, monkeypatch, ANA, BRUNO, line="Send an e-mail to Ana and Bruno saying " + BODY)
    assert out["reply"] == question(world, ANA, BRUNO)


def test_with_no_recipient_read_the_whole_name_of_the_line_is_listed(world, clock, monkeypatch):
    _, out = start(world, monkeypatch, PAULA, to=None)
    assert out["reply"] == question(world, PAULA)


@pytest.mark.parametrize("pairs", [(BRUNO,), tuple((f"Ana {w}", f"a{n}@clinic.example") for n, w in enumerate("bcdefg"))], ids=["nobody", "six"])
def test_nobody_or_too_many_is_the_question_of_today(world, clock, monkeypatch, pairs):
    _, out = start(world, monkeypatch, *pairs)
    assert out["reply"] == today(world)
    no_card(world, out)


def test_a_project_with_no_list_is_asked_as_today_and_a_typed_address_opens_the_card(world, clock, monkeypatch):
    _, out = start(world, monkeypatch)
    assert out["reply"] == today(world)
    sent_to(world, phone(world, "other@clinic.example"), "other@clinic.example")


def test_a_typed_address_wins_over_the_list(world, clock, monkeypatch):
    model, _ = start(world, monkeypatch, PAULA)
    sent_to(world, phone(world, "other@clinic.example"), "other@clinic.example")
    assert model.of("compose")[0]["user"].splitlines()[2] == "to: other@clinic.example", "a typed address goes to the composer as today"


def test_yes_picks_nothing_and_the_question_is_given_up(world, clock, monkeypatch):
    start(world, monkeypatch, PAULA)
    assert phone(world, "yes")["reply"] == question(world, PAULA)
    no_card(world, phone(world, "yes"))
    assert drafts.get(*ops_natural_writes._slot("messaging", SENDER), "write") is None


def test_an_address_changed_after_the_question_opens_no_card_and_is_asked_again(world, clock, monkeypatch):
    start(world, monkeypatch, PAULA)
    keep(world, ("Ana Paula", "new@clinic.example"))
    out = phone(world, "1")
    no_card(world, out)
    assert out["reply"] == question(world, ("Ana Paula", "new@clinic.example"))
    sent_to(world, phone(world, "1"), "new@clinic.example")


def test_an_address_changed_while_the_body_is_asked_is_asked_again(world, clock, monkeypatch):
    start(world, monkeypatch, PAULA, body=None, line="Send an e-mail to Ana Paula")
    body = phone(world, "1")      # the subject is the model's, so the body is asked
    assert body["reply"] == phrases.text("MC_ASK_BODY", cfg(world), to=PAULA[1])
    keep(world, ("Ana Paula", "new@clinic.example"))
    out = phone(world, BODY)
    no_card(world, out)
    assert out["reply"] == question(world, ("Ana Paula", "new@clinic.example"))
    sent_to(world, phone(world, "1"), "new@clinic.example")


def test_a_contact_taken_off_the_list_after_the_question_is_the_question_of_today(world, clock, monkeypatch):
    start(world, monkeypatch, PAULA)
    keep(world, BRUNO)
    out = phone(world, "1")
    no_card(world, out)
    assert out["reply"] == today(world)


def test_a_list_broken_after_the_question_is_said_and_no_card_opens(world, clock, monkeypatch):
    start(world, monkeypatch, PAULA)
    keep(world, text="not json")
    out = phone(world, "1")
    no_card(world, out)
    assert out["reply"] == phrases.text("NW_MAIL_CONTACTS_FAULT", cfg(world))


@pytest.mark.parametrize("fault", ["json", "shape", "repeated-key", "same-name", "address", "name", "too-big", "too-many", "link", "writable"])
def test_each_fault_uses_no_contact_and_says_so(world, clock, monkeypatch, capsys, fault):
    model = setup(world, monkeypatch, interpret=op("mail-send", {"to": "Ana", "body": BODY}), groups=OWNER)
    texts = {"json": "{", "shape": "[]", "repeated-key": '{"contacts": {"Ana": "ana@clinic.example", "Ana": "ana@clinic.example"}}',
             "same-name": '{"contacts": {"Ana": "ana@clinic.example", "ana": "b@clinic.example"}}', "address": '{"contacts": {"Ana": "no"}}',
             "name": '{"contacts": {"123": "ana@clinic.example"}}', "too-big": json.dumps({"contacts": dict([ANA])}) + " " * 66000,
             "too-many": json.dumps({"contacts": {f"p {n}": f"p{n}@clinic.example" for n in range(201)}})}
    path = keep(world, text=texts.get(fault, json.dumps({"contacts": dict([ANA])})))
    if fault == "writable":
        path.chmod(0o622)
    if fault == "link":
        target = path.with_name("elsewhere.json")
        os.replace(path, target)
        path.symlink_to(target)
    capsys.readouterr()
    out = phone(world, LINE)
    assert out["reply"] == phrases.text("NW_MAIL_CONTACTS_FAULT", cfg(world))
    no_card(world, out)
    assert model.of("compose") == []
    seen = capsys.readouterr()
    assert "clinic.example" not in seen.out + seen.err and "Ana" not in seen.err
    sent_to(world, phone(world, "other@clinic.example"), "other@clinic.example")


def test_a_sender_without_ask_mail_is_asked_as_today_and_sees_no_address(world, clock, monkeypatch):
    _, out = start(world, monkeypatch, ANA, PAULA, groups=("read", "talk", "interpret", "mail-send"))
    assert out["reply"] == today(world) and "clinic.example" not in out["reply"]
    no_card(world, out)


def test_no_call_of_the_model_holds_a_contact(world, clock, monkeypatch):
    model, _ = start(world, monkeypatch, ANA, PAULA, BRUNO)
    sent_to(world, phone(world, "2"), PAULA[1])
    assert [c["kind"] for c in model.calls] == ["interpret", "compose"]
    for call in model.calls:
        sent = call["system"] + call["user"]
        assert "clinic.example" not in sent and "Bruno" not in sent
    assert model.of("compose")[0]["user"].splitlines()[2] == "to: "


def test_the_conversation_the_logs_and_the_project_hold_no_contact(world, clock, monkeypatch, caplog, capsys):
    with caplog.at_level(logging.DEBUG):
        _, out = start(world, monkeypatch, ANA, PAULA)
    assert out["reply"] == question(world, ANA, PAULA)
    ctx = ops_core.context(world["path"])
    stored = json.dumps(ctx["store"].messages_list(ctx["conn"], ops.CONVERSATION, limit=500), ensure_ascii=False)
    seen = capsys.readouterr()
    assert "clinic.example" not in stored + seen.out + seen.err + caplog.text
    holders = [str(p) for folder in (world["path"], cfg(world)["data_dir"], os.path.dirname(cfg(world)["store_db"])) for p in Path(folder).rglob("*")
               if p.is_file() and p.name != "contacts.json" and b"clinic.example" in p.read_bytes()]
    assert holders == []


def test_a_mail_draft_takes_the_same_path(world, clock, monkeypatch):
    model, out = start(world, monkeypatch, PAULA, name="mail-draft", line="Draft an e-mail to Ana Paula saying " + BODY, groups=OWNER + ("mail-organize",))
    assert out["reply"] == question(world, PAULA), out["reply"]
    sent_to(world, phone(world, "1"), PAULA[1])


@pytest.mark.parametrize("reply", ["Ana Paula: new@other.example", "Ana Paula, new@other.example", "Ana Paula <new@other.example>", "new@other.example Ana Paula", "Ana new@other.example",
                                   "Ana, Paula", "Ana Paula#3", "\u1369", "1" * 5000])
def test_an_answer_that_holds_more_than_a_name_or_a_number_picks_nobody(world, clock, monkeypatch, reply):
    start(world, monkeypatch, ANA, ("Paula", "paula@clinic.example"), PAULA)
    no_card(world, phone(world, reply))


def test_a_draft_to_a_name_of_two_words_that_the_closed_forms_read_is_listed(world, clock, monkeypatch):
    _, out = start(world, monkeypatch, PAULA, to=None, name="mail-draft", line="Draft an e-mail to Ana Paula saying " + BODY, groups=OWNER + ("mail-organize",))
    assert out["reply"] == question(world, PAULA), out["reply"]


def test_a_name_of_the_text_is_not_offered_when_the_text_differs_from_the_line_by_blanks(world, clock, monkeypatch):
    _, out = start(world, monkeypatch, ("Joana", "joana@clinic.example"), to=None, body="Joana arrived", line="Send an e-mail saying Joana  arrived")
    assert out["reply"] == today(world, None), out["reply"]


def test_the_right_to_read_taken_away_after_the_question_shows_no_address(world, clock, monkeypatch):
    start(world, monkeypatch, PAULA, body=None, line="Send an e-mail to Ana Paula")
    setup(world, monkeypatch, interpret=op("mail-send", {"to": "Ana"}), groups=("read", "talk", "interpret", "mail-send"))
    out = phone(world, "1")
    no_card(world, out)
    assert "clinic.example" not in out["reply"], out["reply"]


@pytest.mark.parametrize("reply", ["1.", "#1", "(1)", "the first one", "o primeiro", "Ana Paula."])
def test_the_answers_of_every_numbered_question_pick_the_contact(world, clock, monkeypatch, reply):
    start(world, monkeypatch, PAULA)
    sent_to(world, phone(world, reply), PAULA[1])


@pytest.mark.parametrize("reply", ["the first one, new@other.example", "1 new@other.example", "#1, 2", "1 2"])
def test_an_answer_with_more_than_words_and_one_number_picks_nobody(world, clock, monkeypatch, reply):
    start(world, monkeypatch, ANA, PAULA)
    no_card(world, phone(world, reply))


def test_the_second_name_of_one_address_picks_its_row(world, clock, monkeypatch):
    _, out = start(world, monkeypatch, ANA, ("Ana Paula", ANA[1]))
    assert out["reply"] == question(world, ANA)
    sent_to(world, phone(world, "Ana Paula"), ANA[1])


def test_several_typed_addresses_answer_the_question_that_says_so(world, clock, monkeypatch):
    _, out = start(world, monkeypatch, PAULA)
    assert "For more than one person, write the addresses." in out["reply"]
    both = "a@clinic.example, b@clinic.example"
    sent_to(world, phone(world, both), both)


@pytest.mark.parametrize("reply", ["Ana & Paula", "Ana / Paula", "Ana/Paula", "Ana + Paula", "Ana | Paula", "Ana\nPaula", "Ana\u2028Paula", "Ana Paula?", "Ana, Paula", "Ana; Paula", "Ana e Paula", "Ana and Paula", "1?", "1\n2"])
def test_two_people_joined_by_a_sign_are_never_read_as_a_third(world, clock, monkeypatch, reply):
    start(world, monkeypatch, ANA, ("Paula", "paula@clinic.example"), PAULA)
    no_card(world, phone(world, reply))


@pytest.mark.parametrize("reply", ["\u00c1NA PAULA", "Ana Paula!", "ana  paula"])
def test_the_name_is_still_taken_however_it_is_written(world, clock, monkeypatch, reply):
    start(world, monkeypatch, PAULA)
    sent_to(world, phone(world, reply), PAULA[1])


def test_a_name_with_a_sign_is_taken_as_written(world, clock, monkeypatch):
    start(world, monkeypatch, ("Ana (RH)", "rh@clinic.example"))
    sent_to(world, phone(world, "ana (rh)"), "rh@clinic.example")
