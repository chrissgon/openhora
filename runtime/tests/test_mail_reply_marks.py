"""What marks a reply's text as the person's own, wherever the interpreter's span was cut, and what the model may not drop in silence (issue 1381, package 8; runtime/mail_reply_compose.py).

Over the real operations layer and the stand-in route of test_mail_reply_compose_flow.py. No model, no network; every name and address is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_mail_reply_marks.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

import standin_tree as st
from test_mail_reply_compose_flow import SENDER

from test_mail_reply_compose_flow import card_lines, clock, forget, mail_compose, mail_reply_compose, op, phone, prepare, text_of, world  # noqa: F401

ops_core = st.load("ops_core")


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
    ("o formulario esta em www.casa.example/f e fecha sexta", "O formul\u00e1rio fecha na sexta. Obrigado.", 1),      # the answer lost the mark of the link
    ("me escreve em bia@casa.example", "Pode me escrever. Obrigada.", 1),
])
def test_a_number_a_link_or_an_address_the_model_drops_keeps_the_persons_words(monkeypatch, body, answer, calls):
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


# --- a link or an address goes to the model as a mark and comes back as the person wrote it -------------------------------------------------------


def stand_in(monkeypatch, answer):
    """`write` replaced by one that answers `answer`; returns the list of (the text asked, the keyword arguments) of each call."""
    asked = []
    monkeypatch.setattr(mail_compose, "available", lambda *a: True)
    monkeypatch.setattr(mail_compose, "write", lambda *a, **k: asked.append((a[5], k)) or {"composed": True, "body": answer, "subject": None})
    return asked


def reply(body, language="pt-BR"):
    return mail_reply_compose.worded({"cfg": {"language": language}}, "messaging", "s", body)


@pytest.mark.parametrize("body,sent,answer,back", [
    ("o formulario esta em www.casa.example/f, fecha sexta", "o formulario esta em \u27e61\u27e7, fecha sexta",      # validate: allow english-only -- a Portuguese line under test
     "O formul\u00e1rio est\u00e1 em \u27e61\u27e7 e fecha na sexta.", "O formul\u00e1rio est\u00e1 em www.casa.example/f e fecha na sexta."),
    ("manda pra bia@casa.example e pro Leo.Reis+x@casa.example.", "manda pra \u27e61\u27e7 e pro \u27e62\u27e7.",      # validate: allow english-only -- a Portuguese line under test
     "Envie para \u27e62\u27e7 e \u27e61\u27e7.", "Envie para Leo.Reis+x@casa.example e bia@casa.example."),
    ("veja (https://casa.example/n/4821?dia=12&p=3) ate dia 9", "veja (\u27e61\u27e7) ate dia 9",      # validate: allow english-only -- a Portuguese line under test
     "Veja \u27e61\u27e7 at\u00e9 o dia 9.", "Veja https://casa.example/n/4821?dia=12&p=3 at\u00e9 o dia 9."),
    ("o site e casa.example/Loja", "o site e \u27e61\u27e7", "O site \u00e9 \u27e61\u27e7.", "O site \u00e9 casa.example/Loja."),      # validate: allow english-only -- a Portuguese line under test
])
def test_a_link_or_an_address_is_sent_as_a_mark_and_put_back_as_typed(monkeypatch, body, sent, answer, back):
    asked = stand_in(monkeypatch, answer)
    assert reply(body) == (back, True)
    assert asked == [(sent, {"reply": True, "marks": True})]


@pytest.mark.parametrize("answer", [
    "Segue o link. Obrigada.",      # lost
    "Veja \u27e61\u27e7 ou \u27e61\u27e7.",      # doubled
    "Veja \u27e61\u27e7 e \u27e62\u27e7.",      # invented
    "Veja \u27e6 1 \u27e7.",      # changed
    "Veja \u27e61\u27e7.\u27e7",      # a piece of one
])
def test_an_answer_without_each_mark_exactly_once_is_not_taken(monkeypatch, answer):
    body = "veja https://casa.example/a"
    stand_in(monkeypatch, answer)
    assert reply(body) == (body, False)


def test_a_text_that_already_holds_the_marks_form_is_not_asked_when_it_has_a_link(monkeypatch):
    asked = stand_in(monkeypatch, "x \u27e61\u27e7")
    body = "o item \u27e61\u27e7 esta em www.casa.example"
    assert reply(body) == (body, False) and asked == []


def test_the_marks_own_numbers_are_never_the_persons(monkeypatch):
    body = "sao 1 e a lista esta em www.casa.example"
    stand_in(monkeypatch, "A lista est\u00e1 em \u27e61\u27e7.")      # the person's "1" is gone: the "1" of the mark does not stand for it
    assert reply(body) == (body, False)


@pytest.mark.parametrize("line,body", [
    ("responde a Marlene texto exato: veja www.casa.example", "veja www.casa.example"),
    ("responde a Marlene: veja www.casa.example", "veja www.casa.example"),
])
def test_a_dictated_text_with_a_link_is_untouched(world, clock, monkeypatch, line, body):
    model = prepare(world, monkeypatch, interpret=op("mail-reply", {"target": "Marlene", "body": body}))
    out = phone(world, line)
    assert text_of(card_lines(world, out)) == [body] and model.of("compose") == []


def test_the_model_never_sees_the_link_and_a_reply_alone_gets_the_two_sentences(world, clock, monkeypatch):
    answer = json.dumps({"subject": "x", "body": "Veja \u27e61\u27e7."}, ensure_ascii=False)
    body = "veja https://casa.example/a"
    model = prepare(world, monkeypatch, interpret=op("mail-reply", {"target": "Marlene", "body": body}), compose=answer)
    out = phone(world, "responde a Marlene " + body)
    assert text_of(card_lines(world, out)) == ["Veja https://casa.example/a."]
    call = model.of("compose")[0]
    assert "casa.example" not in call["system"] + call["user"]
    assert call["system"] == mail_compose.prompt_template() + "\n" + mail_compose.REPLY_RULE + "\n" + mail_compose.MARK_RULE


def test_a_new_email_gets_the_pinned_prompt_byte_for_byte(world, clock, monkeypatch):
    model = prepare(world, monkeypatch, interpret="{}")
    ctx = ops_core.context(world["path"])
    mail_compose.write(ctx, "messaging", SENDER, ["ana@casa.example"], None, "diga oi e mande www.casa.example", True)
    assert model.of("compose")[0]["system"].encode("utf-8") == Path(mail_compose.PROMPT_FILE).read_bytes()


def test_a_reply_with_no_link_gets_the_reply_sentence_and_not_the_mark_sentence(world, clock, monkeypatch):
    model = prepare(world, monkeypatch, interpret=op("mail-reply", {"target": "Marlene", "body": "aceito"}))      # validate: allow english-only -- the Portuguese span under test
    phone(world, "responde a Marlene aceito")      # validate: allow english-only -- the Portuguese line under test
    assert model.of("compose")[0]["system"] == mail_compose.prompt_template() + "\n" + mail_compose.REPLY_RULE


def test_the_two_sentences_of_a_reply_are_the_measured_ones():
    """The enabling entry pins the prompt file; these words stand outside it, so they are pinned here: another word needs a new measurement and the maintainer's decision."""
    PINNED_HASHES = json.loads((Path(__file__).resolve().parents[2] / "scripts" / "tests" / "pinned_hashes.json").read_text(encoding="utf-8"))["pins"]
    assert hashlib.sha256((mail_compose.REPLY_RULE + "\n" + mail_compose.MARK_RULE).encode("utf-8")).hexdigest() == PINNED_HASHES["compose_reply_rules"]


@pytest.mark.parametrize("body,marked,held", [
    ("*https://casa.example/f*", "*\u27e61\u27e7*", ["https://casa.example/f"]),      # the signs of bold are not the link's
    ("https://casa.example/f\u2026 depois", "\u27e61\u27e7\u2026 depois", ["https://casa.example/f"]),
    ("segue @loja_da_bia no insta", "segue \u27e61\u27e7 no insta", ["@loja_da_bia"]),
    ("chego amanh\u00e3.Avisa o Jo\u00e3o", "chego amanh\u00e3. Avisa o Jo\u00e3o", []),      # a full stop with no space hides no words
    ("fala com o Dr.Silva", "fala com o Dr. Silva", []),
    ("segue o contrato.pdf", "segue o \u27e61\u27e7", ["contrato.pdf"]),
])
def test_what_stands_behind_a_mark(body, marked, held):
    assert mail_reply_compose._held(body) == (marked, held)
