"""What marks a reply's text as the person's own, wherever the interpreter's span was cut, and what the model may not drop in silence (issue 1381, package 8; runtime/mail_reply_compose.py).

Over the real operations layer and the stand-in route of test_mail_reply_compose_flow.py. No model, no network; every name and address is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_mail_reply_marks.py
"""
from __future__ import annotations

import pytest

from test_mail_reply_compose_flow import card_lines, clock, forget, mail_compose, mail_reply_compose, op, phone, prepare, text_of, world  # noqa: F401


@pytest.mark.parametrize("body,line", [
    ("sim", "responde assim: sim"),      # validate: allow english-only -- Portuguese lines under test: the words stand twice, and only the second place is marked
    ("ok", "responde o ebook: ok"),
    ("Oi Ana, aceito.", "responde a Ana:\n\nOi Ana,\naceito."),      # the span has the line's breaks collapsed
    ("oi tudo bem", "responde a Ana: oi  tudo bem"),
    ("aceito", "responde a Ana: *aceito*"),
    ("aceito", "responde a Ana \u201daceito\u201d"),
    ("aceito", "antworte \u00bbaceito\u00ab"),
    ("saying: yes, friday works", "reply to Ana saying: yes, friday works"),      # the span took the word before the mark
    ("e dizendo: sim, vou", "responde agradecendo e dizendo: sim, vou"),
    ('dizendo "aceito"', 'responde a Ana dizendo "aceito"'),
])
def test_a_marked_text_is_as_written_wherever_the_span_was_cut(body, line):
    assert mail_reply_compose.as_written(body, line) is True


@pytest.mark.parametrize("body,line", [
    ("chego \u00e0s 10:30", "responde dizendo que chego \u00e0s 10:30"),
    ("30 pessoas", "responde o 2:30 pessoas"),
    ("we can't refund the deposit", "tell her we can't refund the deposit"),
    ("l'offre est refus\u00e9e", "r\u00e9ponds que l'offre est refus\u00e9e"),
    ('o filme "Duna" foi bom', 'fala que o filme "Duna" foi bom'),
    ("preciso de duas coisas: contrato e nota", "diz que preciso de duas coisas: contrato e nota"),
])
def test_an_hour_an_apostrophe_a_title_and_a_later_colon_are_no_mark(body, line):
    assert mail_reply_compose.as_written(body, line) is False


@pytest.mark.parametrize("body,answer,calls", [
    ("meu novo numero \u00e9 555-0142", "Ol\u00e1, mudei de n\u00famero. Obrigada.", 1),
    ("o formulario esta em www.casa.example/f e fecha sexta", "O formul\u00e1rio fecha na sexta. Obrigado.", 0),
    ("me escreve em bia@casa.example", "Pode me escrever. Obrigada.", 0),
])
def test_a_number_a_link_or_an_address_the_model_would_drop_keeps_the_persons_words(monkeypatch, body, answer, calls):
    asked = []
    monkeypatch.setattr(mail_compose, "available", lambda *a: True)
    monkeypatch.setattr(mail_compose, "write", lambda *a, **k: asked.append(1) or {"composed": True, "body": answer, "subject": None})
    assert mail_reply_compose.worded({"cfg": {}}, "messaging", "s", body) == (body, False) and len(asked) == calls


def test_a_number_written_another_way_is_not_lost(monkeypatch):
    monkeypatch.setattr(mail_compose, "available", lambda *a: True)
    monkeypatch.setattr(mail_compose, "write", lambda *a, **k: {"composed": True, "body": "It is 1,800 at 15:00.", "subject": None})
    assert mail_reply_compose.worded({"cfg": {}}, "messaging", "s", "s\u00e3o 1.800 \u00e0s 15h")[1] is True


@pytest.mark.parametrize("language,body,answer,kept", [
    ("en", "thank them for 6 years, the price stays at $240", "Thank you for six years with us. The price stays at $240.", True),      # the development line ra-015
    ("pt-BR", "somos 2 e chegamos dia 12", "Somos duas e chegamos no dia doze.", True),
    ("es", "somos 3", "Seremos tres.", True), ("fr", "on sera 5", "Nous serons cinq.", True), ("de", "wir sind 5", "Wir sind f\u00fcnf.", True), ("it", "siamo in 8", "Saremo in otto.", True),
    ("en", "thank them for 6 years, the price stays at $240", "Thank you for six years with us. The price stays the same.", False),      # an amount
    ("en", "see you at 7", "See you soon.", False),      # an hour
    ("pt-BR", "a nota 3371 venceu dia 5", "A nota 3371 venceu.", False),      # a day
    ("pt-BR", "a nota 3371 venceu dia 5", "A nota venceu no dia 5.", False),      # a document
    ("en", "we are 2", "We are twenty-two.", False),
    ("en", "invoice 2 is late", "The invoice is due.", False),      # "due" is two in Italian only
    ("it", "siamo in 6", "Sei gentile, ci saremo.", False),      # "sei" is also "you are"
    ("pt-BR", "quero 1 vaga", "Quero um lugar.", False),
])
def test_a_small_number_the_model_writes_as_a_word_is_not_lost_and_any_other_is(monkeypatch, language, body, answer, kept):
    monkeypatch.setattr(mail_compose, "available", lambda *a: True)
    monkeypatch.setattr(mail_compose, "write", lambda *a, **k: {"composed": True, "body": answer, "subject": None})
    assert mail_reply_compose.worded({"cfg": {"language": language}}, "messaging", "s", body) == ((answer, True) if kept else (body, False))


@pytest.mark.parametrize("line,calls", [
    ("responde o email 1 dizendo que aceito a proposta", 1),
    ("responde o email 1 dizendo: aceito a proposta", 0),
    ('responde o email 1 dizendo "aceito a proposta"', 0),
])
def test_a_reply_to_a_message_named_by_its_number_is_worded_unless_it_is_marked(world, clock, monkeypatch, line, calls):
    model = prepare(world, monkeypatch, interpret=op("mail-reply", {"message": "1"}))
    out = phone(world, line)
    assert out["resend"] and len(model.of("compose")) == calls
    assert (text_of(card_lines(world, out)) == ["aceito a proposta"]) is (calls == 0)


@pytest.mark.parametrize("answer,calls", [("agradece o convite e diz que eu vou", 1), ("texto exato: aceito a proposta", 0), ('"aceito a proposta"', 0)])
def test_the_answer_to_what_should_the_reply_say_is_worded_unless_it_is_marked(world, clock, monkeypatch, answer, calls):
    model = prepare(world, monkeypatch, interpret=op("mail-reply", {"target": "Marlene"}))
    asked = phone(world, "olha, responde a Marlene")
    assert asked["reply"].endswith("?") and not asked.get("resend")
    out = phone(world, answer)
    assert out["resend"] and len(model.of("compose")) == calls
