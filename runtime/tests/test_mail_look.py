"""The second look at a change of a waiting e-mail card (issue 1381; runtime/mail_look.py, `ops_card_revise._mail`, limit L63).

Asked only when the revise call returned a changed text. Only a clear "other" keeps the card as it was and lets the line go on. No model, no network; every name and address is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_mail_look.py
"""
from __future__ import annotations

import importlib.util
import json
import sys

import pytest

import standin_tree as st
from test_mail_card_any_line import PLAIN, SHORTER, exact_card, plain_card, same
from test_mail_compose_flow import ADDRESS, clock, forget  # noqa: F401
from test_mail_revise_flow import SUBJECT, hostile, open_cards, revise, says, status  # noqa: F401
from test_send_own_account import world  # noqa: F401  (the own-account mail world)

mail_look = st.load("mail_look")
mail_revise = st.load("mail_revise")
interpreter_enable = st.load("interpreter_enable")
interpreter_route = st.load("interpreter_route")
turn_gate = st.load("turn_gate")

LINE = "make it shorter"


def answer(word):
    return json.dumps({"v": 1, "look": word})


def pinned(monkeypatch, model, look, on=True):
    """Put the look in force (the newest entry pins no such prompt yet) and answer it with `look`; every look call is kept in the returned list."""
    calls, inner = [], model.complete
    entry = interpreter_enable.revise_active("pt-BR")
    monkeypatch.setattr(interpreter_enable, "mail_look_active", lambda language, path=None: entry if on else None)

    def complete(route_id, system, user, **kw):
        if system != mail_look.prompt_template():
            return inner(route_id, system, user, **kw)
        calls.append({"user": user, "kw": kw})
        if isinstance(look, Exception):
            raise look
        return {"ok": False, "code": "E_TIMEOUT"} if look is None else {"ok": True, "text": look, "finish": "stop", "usage": {}, "latency_ms": 5, "upstream": "deepinfra"}
    monkeypatch.setattr(interpreter_route, "complete", complete)
    return calls


def card(world, monkeypatch, look, **kw):
    model, old, sha = plain_card(world, monkeypatch, revise=hostile(SHORTER, SUBJECT))
    return model, old, sha, pinned(monkeypatch, model, look, **kw)


def test_other_keeps_the_card_and_the_line_goes_on(world, clock, monkeypatch):
    _, old, sha, calls = card(world, monkeypatch, answer("other"))
    assert revise(world, old, sha, LINE) == {"pass": True}
    assert len(calls) == 1 and open_cards(world) == [old] and status(world, old) == "open"


@pytest.mark.parametrize("look", [answer("email"), answer("unsure"), None, RuntimeError("boom"), "other", '{"v":1,"look":"no"}', '{"v":1,"look":"other","why":"x"}', '{"v":true,"look":"other"}',
                                  '{"v":1,"look":"other","look":"other"}', "```json\n" + answer("other") + "\n```"],
                         ids=["email", "unsure", "failed", "exception", "bare-word", "unknown-word", "extra-key", "bool-version", "repeated-key", "fence"])
def test_anything_but_a_clear_other_shows_the_changed_card(world, clock, monkeypatch, look):
    _, old, sha, calls = card(world, monkeypatch, look)
    got = revise(world, old, sha, LINE)
    assert says(got["say"], "RV_DONE_MAIL") and got["resend"] != old and len(calls) == 1


def test_a_refused_admission_of_the_look_shows_the_changed_card(world, clock, monkeypatch):
    _, old, sha, calls = card(world, monkeypatch, answer("other"))
    real, seen = turn_gate.admit, []
    monkeypatch.setattr(turn_gate, "admit", lambda *a, **k: seen.append(1) or (turn_gate.Refusal(turn_gate.DAY) if len(seen) == 2 else real(*a, **k)))
    assert says(revise(world, old, sha, LINE)["say"], "RV_DONE_MAIL") and calls == []


def test_with_no_pin_in_force_there_is_no_look(world, clock, monkeypatch):
    _, old, sha, calls = card(world, monkeypatch, answer("other"), on=False)
    assert says(revise(world, old, sha, LINE)["say"], "RV_DONE_MAIL") and calls == []


def test_the_committed_entry_pins_this_look():
    assert interpreter_enable.mail_look_active("pt-BR") is not None


@pytest.mark.parametrize("reply", [same(), "not json", None, json.dumps({"recipient": ""}), json.dumps({"recipient": "ana@client.example"})],
                         ids=["same", "refused", "failed", "empty-recipient", "recipient"])
def test_an_answer_that_is_no_changed_text_costs_no_look(world, clock, monkeypatch, reply):
    model, old, sha = plain_card(world, monkeypatch, revise=reply)
    calls = pinned(monkeypatch, model, answer("other"))
    revise(world, old, sha, "troque o destinatário para ana@client.example")      # validate: allow english-only -- a change of the recipient
    assert calls == []


def test_the_look_is_shown_the_line_and_the_text_that_waits_and_never_the_recipients(world, clock, monkeypatch):
    _, old, sha, calls = card(world, monkeypatch, answer("email"))
    revise(world, old, sha, LINE)
    assert json.loads(calls[0]["user"]) == {"line": LINE, "subject": SUBJECT, "body": PLAIN}
    assert ADDRESS not in calls[0]["user"] and "pat@example.com" not in calls[0]["user"]
    assert calls[0]["kw"]["deadline_ms"] == mail_look.DEADLINE_MS


def test_an_exact_text_card_gets_the_look_too(world, clock, monkeypatch):
    model, old, sha = exact_card(world, monkeypatch, revise=hostile(PLAIN + "\nRenato", SUBJECT))
    calls = pinned(monkeypatch, model, answer("other"))
    assert revise(world, old, sha, 'coloque "Renato" no fim') == {"pass": True}      # validate: allow english-only -- a change of the text
    assert len(calls) == 1 and open_cards(world) == [old]


def test_only_the_closed_word_is_written_to_the_log(world, clock, monkeypatch, capsys):
    _, old, sha, _ = card(world, monkeypatch, answer("other"))
    revise(world, old, sha, "make it ZEBRA-5521")
    err = capsys.readouterr().err
    assert "interpreter: second look (mail: other)" in err and "ZEBRA" not in err


def test_the_status_script_allows_the_same_optional_pins():
    spec = importlib.util.spec_from_file_location("interpreter_status_for_mail_look", st.REPO / "evals" / "interpreter_status.py")
    status = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = status
    spec.loader.exec_module(status)
    assert status.ENABLE_OPTIONAL == interpreter_enable.OPTIONAL_KEYS


def test_the_newest_entry_turns_on_the_reply_text_the_revise_call_and_both_looks_together():
    """The text of an e-mail and of a reply (the compose prompt), the revise call and the looks are all in force with the last entry: turning one on turns no other off."""
    for language in ("pt-BR", "en", "es", "fr", "de", "it"):
        for active in (interpreter_enable.compose_active, interpreter_enable.revise_active, interpreter_enable.card_active, interpreter_enable.act_look_active, interpreter_enable.mail_look_active):
            assert active(language) is not None, (active.__name__, language)
