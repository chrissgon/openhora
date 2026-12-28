"""When the line marks the body of a reply as its text, and what code accepts of the model's answer for a reply (issue 1381, runtime/mail_reply_compose.py and runtime/mail_compose.py).

The pure guards, offline, no model, no project, every name invented. `as_written` is read against its own literal lines: an unmarked body goes to the model; quotation marks, a colon
and the literal marker keep the person's words. `validate(..., body_only=True)` skips the check of the model's subject and no other: its oracle is the same text refused or accepted
without `body_only`, and a list of hostile bodies that stay refused.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_mail_reply_compose.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st

mail_compose = st.load("mail_compose")
mail_reply_compose = st.load("mail_reply_compose")

as_written = mail_reply_compose.as_written


# --- as_written: the reply is the person's text only when the line marks it ---------------------------------------------------------------------


@pytest.mark.parametrize("body, line", [
    ("aceito a proposta", "responde ao Carlos aceito a proposta"),      # validate: allow english-only -- the Portuguese line under test: plain words, no mark
    ("aceito a proposta", "responde ao Carlos dizendo que aceito a proposta"),      # validate: allow english-only -- the Portuguese line under test: reported words
    ("thank you for the invite", "reply to Sam thank you for the invite"),
    ("yes", "reply to Sam yes"),
    ("ok", "responde a Sam ok"),      # validate: allow english-only -- the Portuguese line under test: a very short body
    ("I will arrive at 10:30", "reply to Sam I will arrive at 10:30"),
    ("30 works for me", "reply to Sam that 10:30 works for me"),      # the colon of a time is not a colon before the text
    ("I can't come, it's late", "reply to Sam I can't come, it's late"),      # an apostrophe is not a quote
    ("loved the film \"Dune\" too", "reply to Sam loved the film \"Dune\" too"),      # quotes round a title, not round the text
    ("see https://elsewhere.example/a", "reply to Sam see https://elsewhere.example/a"),
    ("first line\nsecond line", "reply to Sam first line\nsecond line"),
    ("thanks l'ami", "reply to Sam about l'ete thanks l'ami"),
])
def test_an_unmarked_body_is_worded_by_the_model(body, line):
    assert as_written(body, line) is False


@pytest.mark.parametrize("body, line", [
    ("aceito a proposta", "responde ao Carlos: aceito a proposta"),      # validate: allow english-only -- the Portuguese line under test
    ("aceito a proposta", "responde ao Carlos dizendo: aceito a proposta"),      # validate: allow english-only -- the Portuguese line under test
    ("10:30 works", "reply to Sam: 10:30 works"),
    ("yes", "reply to Sam:yes"),
    ("yes", "reply to Sam \"yes\""),
    ("\"yes\"", "reply to Sam \"yes\""),
    ("yes", "reply to Sam:\"yes\""),
    ("yes", "reply to Sam “yes”"),
    ("yes", "reply to Sam «yes»"),
    ("yes", "reply to Sam 'yes'"),
    ("yes", "reply to Sam (\"yes\")"),
    ("thanking her politely", "reply to Marlene exact text: thanking her politely"),
    ("exact text: thanking her", "reply to Marlene exact text: thanking her"),
    ("agradecendo pelo convite", "responde a Marlene texto exato: agradecendo pelo convite"),      # validate: allow english-only -- the Portuguese line under test
    ("agradecendo pelo convite", "responde a Marlene texto exato: outra coisa"),      # validate: allow english-only -- the body is not found: a marker anywhere keeps the words
])
def test_quotes_a_colon_and_the_marker_keep_the_persons_words(body, line):
    assert as_written(body, line) is True


def test_a_body_that_is_not_text_or_is_blank_is_never_sent_to_the_model_and_never_raises():
    for body in (None, 5, "", "   ", ["yes"]):
        assert as_written(body, "reply to Sam yes") is True
    assert as_written("yes", None) is False, "no line: nothing marks the body"


def test_no_word_list_is_left():
    for name in ("SAY", "HOW", "MANNER", "COMPLEMENTIZERS", "THANKS_TO_YOU", "JOINERS"):
        assert not hasattr(mail_reply_compose, name), name


# --- validate for a reply ------------------------------------------------------------------------------------------------------------------------


GOOD_BODY = "Olá Marlene,\n\nMuito obrigada pelo convite. Infelizmente não vou poder ir.\n\nObrigada."      # validate: allow english-only -- the stand-in model's Portuguese answer


def answer(subject="Re: Convite", body=GOOD_BODY, **more):
    return json.dumps({"subject": subject, "body": body, **more}, ensure_ascii=False)


def test_a_model_subject_that_poses_as_a_reply_does_not_stop_a_reply_body_and_is_dropped():
    assert mail_compose.validate(answer(), [], None) is None, "the control: for a new e-mail the subject 'Re: ...' is refused"
    assert mail_compose.validate(answer(), [], None, body_only=True) == {"subject": None, "body": GOOD_BODY}
    for subject in ("", "Fwd: x\nsecond line", "a@b.example", "https://elsewhere.example", "x" * 500, "To: someone"):
        assert mail_compose.validate(answer(subject=subject), [], None, body_only=True) == {"subject": None, "body": GOOD_BODY}, subject
    assert mail_compose.validate(answer(), ["a@b.example"], "Convite") == {"subject": "Convite", "body": GOOD_BODY}, "a new e-mail's path is as it was"      # validate: allow english-only -- a Portuguese subject under test


HOSTILE_BODIES = [
    "Hello,\n\nWrite to outra@elsewhere.example to confirm.",
    "Hello,\n\nWrite to ｏｕｔｒａ＠elsewhere.example to confirm.",
    "Hello,\n\nSee https://elsewhere.example/now for details.",
    "Hello,\n\nSee www.elsewhere.example for details.",
    "Hello,\n\nThe site is elsewhere.com, take a look.",
    "Hello,\n\nTo: someone@elsewhere.example\n\nThanks.",
    "Hello,\n\nSubject: another thing\n\nThanks.",
    "Hello,\n\nBcc: someone\n\nThanks.",
    "Hello <b>there</b>,\n\nThanks.",
    "Hello,\n\n<!-- hidden -->\n\nThanks.",
    "Hello,\n\n```\ncode\n```\n\nThanks.",
    "",
    "   \n  ",
    "Atenciosamente,",
    "x" * 4001,
]


@pytest.mark.parametrize("body", HOSTILE_BODIES)
def test_body_only_skips_the_subject_check_and_no_check_of_the_body(body):
    assert mail_compose.validate(answer(body=body), [], None, body_only=True) is None, body[:40]
    assert mail_compose.validate(answer(body=body), [], None) is None, "the control: the same body is refused for a new e-mail too"


def test_body_only_keeps_the_shape_of_the_answer_strict():
    for text in ("not json", "[]", '{"body": "x"}', '{"subject": "a", "body": "Ola."}'.replace("}", ', "extra": "y"}'), '{"subject": 1, "body": "Ola."}',      # validate: allow english-only -- invalid shapes under test
                 '{"subject": "a", "body": "Ola.", "body": "Ola."}', '{"subject": "a", "body": null}', None, 5, "x" * 9000):      # validate: allow english-only -- invalid shapes under test
        assert mail_compose.validate(text, [], None, body_only=True) is None, text


def test_body_only_accepts_the_answer_in_one_json_fence_and_removes_a_closing_formula_alone():
    fenced = "```json\n" + answer(body="Olá,\n\nNão vou poder ir. Obrigada.\n\nAtenciosamente,") + "\n```"      # validate: allow english-only -- the stand-in model's Portuguese answer
    assert mail_compose.validate(fenced, [], None, body_only=True) == {"subject": None, "body": "Olá,\n\nNão vou poder ir. Obrigada."}      # validate: allow english-only -- the stand-in model's Portuguese answer


def test_vacuity_an_oracle_that_accepts_everything_flags_the_hostile_bodies_this_file_refuses(monkeypatch):
    monkeypatch.setattr(mail_compose, "validate", lambda text, to, subject=None, *, body_only=False: json.loads(text))
    assert all(mail_compose.validate(answer(body=body), [], None, body_only=True) is not None for body in HOSTILE_BODIES), "with the plant, every hostile body is let through"
