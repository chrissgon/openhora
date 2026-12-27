"""A reply to a card is about that card (CARD-CANCEL; #1495): no open question of another request takes it or is dropped by it, over the real messaging bridge, operations layer and store (the world of
runtime/tests/entry_kit.py). Stand-in messenger, code provider and models; offline, invented names.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_card_cancel.py
"""
from __future__ import annotations

import json
import time

import pytest

import standin_tree as st

ek = st.load("entry_kit")
operations, phrases, turn_order = st.load("operations"), st.load("phrases"), st.load("turn_order")
OPENS = ("router", "write", "reminder", "plan", "account")
FREE_LINE = "leave the blue colour"


@pytest.fixture
def world(tmp_path, monkeypatch):
    """`world(card, question)`: a chat with that card and, after it, that open question of another request. `.reply(text)` answers the card's message with the reply gesture; `.sent` is what was said since."""
    made = []

    def make(card, question=None, platform="buttons"):
        scenario = {"id": "card-cancel.x", "channel": "messaging", "platform": platform, "sender": "owner", "prestate": "none", "text": "x", "reply_to": "card", "forwarded": False, "kind": "text", "action": None}
        w = ek.open_world(scenario, tmp_path, monkeypatch)
        monkeypatch.setattr(ek.natural, "understand", ek.old_claim.understand)      # as the replay of the entry corpus does: the questions are opened by their own rows
        made.append(w)
        w.model.setup = True
        w.number = CARDS[card](w)
        if question:
            ASK[question](w)
        w.model.setup = False
        start = len(ek.sent_rows(w))

        def reply(text, reply_to="card"):
            ek.deliver(w, dict(scenario, text=text, reply_to=reply_to))
            ek.settle(w)
            return [row["message"]["text"] for row in ek.sent_rows(w)[start:] if row["chat"] == ek.OWNER]
        w.reply = reply
        return w
    yield make
    for w in made:
        w.close()
    time.tzset()


def decision(w, kind, payload=None):
    """An open decision of a request of its own, and its card in the chat."""
    ctx = ek.ops_core.context(w.path)
    conn = ctx["conn"]
    made = ctx["store"].request_add(conn, title="Fern poster", text="make the fern poster", flow="flow-demo", tasks=[{"key": "a", "skill": "demo-writes", "title": "write", "text": "x", "depends_on": [], "milestone": False}])
    task = made["request"] if kind == "acceptance" else made["tasks"][0]["id"]
    if kind != "acceptance":
        conn.execute("UPDATE tasks SET state='waiting' WHERE id=?", (task,))
    number = conn.execute("INSERT INTO pending_decisions (task_id, run_id, kind, title, body, payload, payload_sha256, created_at) VALUES (?,NULL,?,?,?,?,NULL,?)",
                          (task, kind, "Fern poster", "The body of it.", json.dumps(payload or {}), "2026-10-17T10:00:00Z")).lastrowid
    conn.commit()
    ek.send_cards(w)
    assert w.refs["card"]
    return number


def record(w, kind, **more):
    """A card of the ledger that this process did not send: a question that is closed, or one from before a restart."""
    w.b.bridge.ledger.add({"project": w.b.project["id"], "pending_id": None, "kind": kind, "content_sha256": "", "chat": ek.OWNER, "message_id": "777", "actions": {}, "sent_at": 0, "whole": True,
                           "approvable": False, "blocked": None, "effect_word": None, **more})
    w.refs["card"] = "777"


def card_plan(w):
    number = ek.say_ops(w, "Which market first?", "page")["pending_id"]
    ek.send_cards(w)
    return number


def card_effect(w):
    ek.prestate_card_last(w)
    return [c for c in w.b.bridge.ledger.data["cards"] if c.get("pending_id")][-1]["pending_id"]


def card_file(w):
    ek.prestate_attachment_held(w)
    w.refs["card"] = [c for c in w.b.bridge.ledger.data["cards"] if c["kind"] == "attachment"][-1]["message_id"]


CARDS = {"plan": card_plan, "effect": card_effect, "acceptance": lambda w: decision(w, "acceptance"), "review": lambda w: decision(w, "review"),
         "refused": lambda w: decision(w, "review", {"effect": {"opened": False, "said": ["REFUSED_PR_TEXT_FORM", {}]}}), "file": card_file,
         "older reminder question": lambda w: record(w, "reminder"),
         "older plan question": lambda w: record(w, "plan-confirm", plan_item="gone", plan_sha256="x", plan_op="status", delivered=1.0),
         "handover": lambda w: record(w, "handover", handover="h1", whole=False)}


def ask_account(w):
    options = [{"value": "inbox", "label": "Gmail", "words": ["gmail"]}, {"value": "work", "label": "Outlook", "words": ["outlook"]}, {"value": "*", "label": "All"}]
    w.monkeypatch.setattr(ek.ops_items, "account_choices", lambda ctx, args, channel=None, sender=None: options if args.get("kind") == "mail" and not args.get("source") else None)
    w.b.ask("mostra meus emails")


ASK = {"router": ek.prestate_router_question, "write": ek.prestate_write_draft_title, "reminder": ek.prestate_reminder_draft, "plan": lambda w: w.b.ask(ek.PLAN_LINE), "account": ask_account}


def waiting(w):
    """What is open for the person: the drafts, the plans and the router's question."""
    return ek.draft_rows(w), ek.plan_items(), ek.ops_say._open_question(ek.ops_core.context(w.path), "messaging", ek.OWNER_KEY)


def state(w, number):
    ctx = ek.ops_core.context(w.path)
    item = ctx["store"].pending_get(ctx["conn"], number)
    task = ctx["store"].task_get(ctx["conn"], item["task_id"])
    return item["status"], item.get("resolution"), ctx["store"].task_get(ctx["conn"], task["parent_id"] or task["id"])["state"]


@pytest.mark.parametrize("question", OPENS)
@pytest.mark.parametrize("card,word", [("plan", "cancel"), ("plan", "n\u00e3o"), ("effect", "cancela"), ("effect", "no"), ("acceptance", "cancel"), ("acceptance", "n\u00e3o")])
def test_a_cancel_or_a_no_turns_the_card_down_and_the_other_question_waits(world, card, word, question):
    w = world(card, question)
    before = waiting(w)
    assert before != ([], [], None)
    assert w.reply(word) == [phrases.text("REJECTED", {"language": "en"}, id=w.number)]
    assert state(w, w.number) == ("resolved", "rejected", "cancelled") and waiting(w) == before


@pytest.mark.parametrize("question", OPENS)
@pytest.mark.parametrize("card,word", [("review", "cancel"), ("review", "n\u00e3o"), ("refused", "cancela")])
def test_a_cancel_of_a_review_asks_before_it_cancels_the_request_of_that_card(world, card, word, question):
    w = world(card, question)
    drafts, _, router = waiting(w)
    said = w.reply(word)
    assert len(said) == 1 and said[0].startswith("I understood: cancel request #") and state(w, w.number)[0] == "open"
    assert (phrases.text("PLAN_ENDED", {"language": "en"}) in said[0]) is (question in ("plan", "account")), "one question of this kind waits for a person: the older one ends, and the person is told"
    assert (waiting(w)[0], waiting(w)[2]) == (drafts, router)
    w.refs["card"] = w.b.bridge.last_sent[ek.OWNER]      # the question just asked, answered by a reply to it
    w.reply("yes")
    assert state(w, w.number)[2] == "cancelled"


@pytest.mark.parametrize("question", OPENS)
@pytest.mark.parametrize("card,key", [("file", "CARD_NO_CANCEL"), ("older reminder question", "PLAN_GONE"), ("older plan question", "PLAN_GONE")])
def test_a_card_with_nothing_to_cancel_says_so_and_the_other_question_waits(world, card, key, question):
    w = world(card, question)
    before = waiting(w)
    assert w.reply("cancel") == [phrases.text(key, {"language": "en"})]
    assert waiting(w) == before


def test_a_yes_to_an_older_question_about_a_reminder_is_not_the_answer_of_the_newest(world):
    w = world("older reminder question", "reminder")
    before = waiting(w)
    assert w.reply("yes") == [phrases.text("PLAN_GONE", {"language": "en"})] and waiting(w) == before


@pytest.mark.parametrize("line", ("cancela", "n\u00e3o", "sim", FREE_LINE))
@pytest.mark.parametrize("question", ("write", "reminder"))
def test_a_reply_to_a_hand_over_card_reaches_it(world, question, line, monkeypatch):
    w, heard = world("handover", question), []
    monkeypatch.setattr(w.b.bridge.handovers, "replied", lambda project, chat, card, text: heard.append(text))
    before = waiting(w)
    w.reply(line)
    assert heard == [line] and waiting(w) == before


@pytest.mark.parametrize("card", ("plan", "effect"))
@pytest.mark.parametrize("question", ("write", "reminder", "plan", "account"))
def test_a_sentence_sent_as_a_reply_to_a_card_is_a_new_line_and_the_question_waits(world, question, card):
    w = world(card, question)
    before = waiting(w)
    w.reply(FREE_LINE)
    assert waiting(w) == before


@pytest.mark.parametrize("card,line", [("refused", "cancel"), ("review", "n\u00e3o"), ("plan", FREE_LINE)])
def test_a_reply_to_a_card_is_never_the_answer_to_the_question_of_the_router(world, monkeypatch, card, line):
    """The case of #1495, with a model that reads the line as the answer to the question it is shown."""
    monkeypatch.setitem(ek.OVERRIDES, ek.collapse(line), json.dumps({"v": 1, "kind": "answer", "answers_item": "i1"}))
    w = world(card, "router")
    asked = waiting(w)[2]
    said = w.reply(line)
    assert not any(phrases.text("ANSWER_TAKEN", {"language": "en"}, id=asked) in text for text in said) and state(w, asked)[0] == "open"


def test_a_line_that_is_no_reply_and_a_reply_to_a_message_that_is_no_card_are_read_as_before(world):
    w = world("effect", "write")
    assert w.reply("cancel", reply_to="nothing") == [phrases.text("NW_CANCELLED", {"language": "en"})] and waiting(w)[0] == [] and state(w, w.number)[0] == "open"


def test_a_person_who_may_not_cancel_is_refused_as_without_the_open_question(world, monkeypatch):
    w = world("review", "write")
    before, asked = waiting(w), operations.refusal
    monkeypatch.setattr(operations, "refusal", lambda name, *args, **more: "/cancel is not enabled for messaging" if name == "cancel" else asked(name, *args, **more))
    said = w.reply("cancel")
    assert len(said) == 1 and "Shall I go ahead" not in said[0] and state(w, w.number)[0] == "open" and waiting(w) == before


def test_a_card_that_was_decided_says_so_and_the_other_question_waits(world):
    w = world("review", "write")
    before, ctx = waiting(w), ek.ops_core.context(w.path)
    ctx["conn"].execute("UPDATE pending_decisions SET status='resolved', resolution='released' WHERE id=?", (w.number,))
    ctx["conn"].commit()
    assert w.reply("cancel") == [phrases.text("TAP_CLOSED", {"language": "en"})] and waiting(w) == before


@pytest.mark.parametrize("language,said", [("en", "There is nothing to cancel in that message, so nothing was changed."), ("pt-BR", "N\u00e3o h\u00e1 nada para cancelar nessa mensagem, ent\u00e3o nada mudou.")])
def test_the_sentence_of_a_card_with_nothing_to_cancel(language, said):
    assert phrases.text("CARD_NO_CANCEL", {"language": language}) == said


def test_a_correction_sent_as_a_reply_to_the_question_of_the_plan_that_waits_is_read_with_that_plan(world, monkeypatch):
    w, seen = world("plan", "plan"), []
    w.refs["card"] = w.b.bridge.last_sent[ek.OWNER]
    before = waiting(w)[1]
    real = ek.ops_say._turns().ops_interpret.turn
    monkeypatch.setattr(ek.ops_say._turns().ops_interpret, "turn", lambda project, ctx, said, sender, extras: seen.append(extras.get("plan_frame")) or real(project, ctx, said, sender, extras))
    w.reply("no, only the mail of Dana")
    assert before and seen and seen[0] is not None


def test_which_cards_a_pending_kind_reads_is_data():
    kinds = ("plan", "effect", "acceptance", "review", "question", "attachment", "handover", "reminder", "conversation-notice", "plan-confirm")
    deaf = {name: [card for card in kinds if not turn_order.reads_card(name, card)] for name in turn_order.kinds()}
    assert {name for name, cards in deaf.items() if len(cards) == len(kinds)} == {"reminder-draft", "reminder-expired", "write-draft"}
    assert deaf["research-run"] == [card for card in kinds if card != "plan-confirm"], "a stop word sent as a reply to the question of a search stops that search"


@pytest.mark.parametrize("card", ("plan", "effect"))
@pytest.mark.parametrize("word", ("rejeita", "reject"))
def test_a_word_of_the_cards_sent_to_the_question_of_the_plan_that_waits_is_not_told_that_it_is_closed(world, card, word):
    """A word that decides a card but is no plain no: the plan's own question is open, so it is never said to be closed; the line is read with that plan, as any line sent as a reply to it."""
    w = world(card, "plan")
    w.refs["card"] = w.b.bridge.last_sent[ek.OWNER]
    said = w.reply(word)
    assert phrases.text("PLAN_GONE", {"language": "en"}) not in said and waiting(w)[1] == []


@pytest.mark.parametrize("line", ("cancel?", "n\u00e3o?"))
def test_a_cancel_in_question_form_asks_for_no_cancel(world, line):
    w = world("review", "write")
    assert not any(text.startswith("I understood: cancel request #") for text in w.reply(line)) and state(w, w.number)[0] == "open"


def test_a_no_sent_as_a_reply_to_the_question_about_a_reminder_that_is_open_is_its_answer(world):
    w = world("effect", "reminder")
    record(w, "reminder")      # a question sent with its Yes button is a card of the ledger
    w.b.bridge.remind.drafts[ek.OWNER]["message_id"] = w.refs["card"]
    said = w.reply("no")
    assert len(said) == 1 and phrases.text("PLAN_GONE", {"language": "en"}) not in said and waiting(w)[0] == [] and state(w, w.number)[0] == "open"


# --- a bare yes or no with no reply answers the question that was asked last (review of CARD-CANCEL) -------------------------------------------------------


def drafts_of():
    return [(key, entry["owner"], entry["draft"].get("need") or entry["draft"].get("op")) for key, entry in ek.drafts._DRAFTS.items()]


def router_of(w):
    return ek.ops_say._open_question(ek.ops_core.context(w.path), "messaging", ek.OWNER_KEY)


def plans_of():
    return [item for item in ek.plan_items() if item["kind"] == "plan-confirm"]


def ask_router(w):
    """The router's question, asked by a line sent as a reply to the card, so that what was open before it stays."""
    (w.world["adapter"] / "router-reply.md").write_text(ek.ROUTER_TEMPLATE, encoding="utf-8")
    w.reply(ek.ROUTER_LINE)
    assert router_of(w) is not None


@pytest.mark.parametrize("word", ("yes", "sim", "\u0069sso"))
@pytest.mark.parametrize("older", ("reminder", "write"))
def test_a_yes_after_a_cancel_asked_answers_the_cancel_and_not_the_older_question(world, older, word):
    w = world("review", older)
    before = drafts_of()
    assert w.reply("cancel")[-1].startswith("I understood: cancel request #")
    w.reply(word, None)
    assert state(w, w.number)[2] == "cancelled" and drafts_of() == before and not plans_of()


@pytest.mark.parametrize("older", ("reminder", "write"))
def test_a_no_after_a_cancel_asked_refuses_the_cancel_and_not_the_older_question(world, older):
    w = world("review", older)
    before = drafts_of()
    w.reply("cancel")
    assert w.reply("no", None)[-1] == phrases.text("PLAN_DROPPED", {"language": "en"})
    assert drafts_of() == before and not plans_of() and state(w, w.number)[0] == "open"


def test_a_question_asked_last_is_still_the_answered_one_when_another_message_followed_it(world):
    w = world("review", "reminder")
    before = drafts_of()
    w.reply("cancel")
    w.b.bridge.reply(ek.OWNER, "A sentence after the question.")
    assert w.reply("yes", None)[-1] == phrases.text("PLAN_NOT_LAST", {"language": "en"})
    assert drafts_of() == before and plans_of() and state(w, w.number)[0] == "open"


@pytest.mark.parametrize("word", ("yes", "no"))
@pytest.mark.parametrize("newer", ("reminder", "write"))
def test_a_word_answers_the_question_about_a_reminder_or_a_write_asked_after_the_plan(world, newer, word):
    w = world("review", "plan")
    before = plans_of()
    ASK[newer](w)
    w.reply(word, None)
    assert plans_of() == before


@pytest.mark.parametrize("word", ("yes", "no"))
@pytest.mark.parametrize("older", ("reminder", "write", "plan"))
def test_a_word_answers_the_question_of_the_router_asked_after_the_other(world, older, word):
    w = world("review", older)
    before = drafts_of(), plans_of()
    ask_router(w)
    asked = router_of(w)
    w.reply(word, None)
    assert (drafts_of(), plans_of()) == before and router_of(w) != asked


@pytest.mark.parametrize("word", ("yes", "\u0069sso"))
@pytest.mark.parametrize("older", ("reminder", "write"))
def test_a_yes_after_a_card_was_changed_answers_neither_the_older_question_nor_the_new_card(world, older, word):
    w = world("effect", older)
    before = drafts_of()
    w.reply("muda para as 10h")
    changed = w.b.bridge.ledger.by_message(ek.OWNER, w.b.bridge.last_sent[ek.OWNER])
    assert changed["pending_id"] not in (None, w.number), "the change made a new card"
    was, start = outside(w), len(ek.sent_rows(w))
    w.reply(word, None)
    assert outside(w) == was and drafts_of() == before
    assert [r["message"]["text"] for r in ek.sent_rows(w)[start:]] == [phrases.text("IX_ASK_AGAIN", {"language": "en"})]


def test_a_yes_after_a_card_was_changed_with_nothing_else_open_answers_the_new_card(world):
    w = world("effect")
    w.reply("muda para as 10h")
    assert "not connected" in w.reply("yes", None)[-1], "a yes approves the new card (this world has no account to apply it with)"


def ask_create(w):
    w.b.bridge.remind.natural(w.b.project, ek.OWNER, {"kind": "natural", "op": "remind", "how": "trigger", "text": "me lembra de ligar para o dentista"})
    ek.settle(w)
    w.reply("friday 3 pm", None)      # the question is now "Confirm? (yes / another time)"


def ask_forget(w):
    remind = w.b.bridge.remind
    remind.created(w.b.project, ek.OWNER, {"when": "2026-10-19 15:00", "text": "ligar para a Ana"})
    ek.settle(w)
    remind.question(w.b.project, ek.OWNER, "Cancel this reminder?", {"need": "forget", "how": "trigger", "ids": [1], "line": "cancela o lembrete 1", "text": "", "readings": [], "day": None, "doubt": False})
    ek.settle(w)


DRAFTS = {"reminder create": ask_create, "reminder cancel": ask_forget, "write": ek.prestate_write_draft_title}
SENT_BY_THE_MACHINE = {"effect": card_effect, "review": CARDS["review"], "delivery": CARDS["acceptance"], "document": lambda w: decision(w, "your_document")}
CARDS["nocard"] = lambda w: w.refs.__setitem__("card", "999")


def outside(w):
    """What a yes or a no can change: the decisions, the requests and the reminders."""
    ctx = ek.ops_core.context(w.path)
    pending = sorted((p["id"], p["status"], p.get("resolution")) for status in ("open", "resolved", "cancelled") for p in ctx["store"].pending_list(ctx["conn"], status))
    reminders = ctx["conn"].execute("SELECT name FROM sqlite_master WHERE name='reminders'").fetchone()
    return (pending, [tuple(r) for r in ctx["conn"].execute("SELECT id, state FROM tasks ORDER BY id")],
            [tuple(r) for r in ctx["conn"].execute("SELECT * FROM reminders")] if reminders else [])


def card_after(world, older, card, platform="buttons"):
    """A question about a reminder or a write, and then a card that the machine sent: (world, the question's message, the card's message)."""
    w = world("nocard", platform=platform)
    DRAFTS[older](w)
    asked = w.b.bridge.last_sent[ek.OWNER]
    w.number = SENT_BY_THE_MACHINE[card](w) or w.number
    return w, asked, [c["message_id"] for c in w.b.bridge.ledger.data["cards"] if c.get("pending_id") == w.number][0]


@pytest.mark.parametrize("word", ("yes", "no", "sim", "n\u00e3o", "ok"))
@pytest.mark.parametrize("card", SENT_BY_THE_MACHINE)
@pytest.mark.parametrize("older", DRAFTS)
def test_a_card_that_the_machine_sent_after_a_question_takes_no_bare_word(world, older, card, word):
    w, _, _ = card_after(world, older, card)
    was, before, start = outside(w), drafts_of(), len(ek.sent_rows(w))
    assert before
    w.reply(word, None)
    assert outside(w) == was and drafts_of() == before
    assert [r["message"]["text"] for r in ek.sent_rows(w)[start:]] == [phrases.text("IX_ASK_AGAIN", {"language": "en"})]


@pytest.mark.parametrize("card", SENT_BY_THE_MACHINE)
@pytest.mark.parametrize("older", DRAFTS)
def test_after_the_two_a_reply_to_each_acts_on_it(world, older, card):
    w, asked, sent = card_after(world, older, card)
    w.reply("yes", None)
    was, before, start = outside(w), drafts_of(), len(ek.sent_rows(w))
    w.refs.update(card=sent, asked=asked)
    w.reply("reject")
    said = [r["message"]["text"] for r in ek.sent_rows(w)[start:]]
    assert drafts_of() == before, said
    if card in ("effect", "delivery"):
        assert outside(w)[0] != was[0], said
    else:      # a review and a document take no word: the reply asks before it cancels their request (CARD-CANCEL)
        assert said[-1].startswith("I understood: cancel request #"), said
    was = outside(w)
    w.reply("no" if older != "write" else "1", "asked")
    assert drafts_of() != before and outside(w)[0][:len(was[0])] == was[0], "the question's reply decided no card"


def test_on_email_a_bare_word_is_the_questions_since_a_card_takes_no_bare_word_there(world):
    w, _, _ = card_after(world, "reminder cancel", "effect", platform="email")
    w.reply("no", None)
    assert not drafts_of()


def test_a_question_asked_after_a_card_is_the_one_a_word_answers(world):
    w = world("effect", "reminder")
    w.reply("yes", None)
    assert state(w, w.number)[0] == "open", "the word was the question's about the reminder"


NEGATED = ("n\u00e3o cancela", "nao cancele \u0069sso", "don't cancel", "do not cancel", "no canceles", "cancela n\u00e3o", "never cancel")


@pytest.mark.parametrize("line", NEGATED)
@pytest.mark.parametrize("card", ("review", "plan", "acceptance"))
def test_a_cancel_word_after_a_negation_cancels_nothing(world, monkeypatch, card, line):
    w, heard = world(card, "reminder"), []
    monkeypatch.setattr(w.b.bridge, "say", lambda project, chat, text: heard.append(text))
    before = waiting(w)
    w.reply(line)
    assert heard == [line] and waiting(w) == before and state(w, w.number)[0] == "open"


@pytest.mark.parametrize("question", (None, "reminder", "write"))
def test_a_change_sent_as_a_reply_to_an_event_card_reaches_it_beside_an_open_question(world, monkeypatch, question):
    w, read = world("effect", question), []
    monkeypatch.setattr(w.b.bridge, "revise_now", lambda project, chat, card, text, kind, moment: read.append((card["pending_id"], text)))
    before = drafts_of()
    w.reply("\u00e0s 10h")
    assert read == [(w.number, "\u00e0s 10h")] and drafts_of() == before


# --- the lines the tests did not hold ----------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("line", ("reject 2", "reject all"))
def test_a_reject_of_a_number_or_of_all_sent_as_a_reply_is_not_the_end_of_that_card(world, monkeypatch, line):
    w, heard = world("review"), []
    monkeypatch.setattr(w.b.bridge, "say", lambda project, chat, text: heard.append(text))
    w.reply(line)
    assert heard == [line] and state(w, w.number)[0] == "open" and not plans_of()


def test_a_yes_sent_as_a_reply_to_a_review_cancels_nothing(world):
    w = world("review")
    w.reply("yes")
    assert state(w, w.number)[0] == "open" and not plans_of()


@pytest.mark.parametrize("line", ("cancel", "n\u00e3o"))
def test_a_card_of_a_project_that_does_not_list_the_sender_makes_nothing_elsewhere(world, monkeypatch, line):
    w, heard = world("review"), []
    next(c for c in w.b.bridge.ledger.data["cards"] if c.get("pending_id") == w.number)["project"] = "another-project"
    monkeypatch.setattr(w.b.bridge, "say", lambda project, chat, text: heard.append(text))
    assert w.reply(line) == [] and not heard and not plans_of() and state(w, w.number)[0] == "open"


def test_the_mark_of_a_reply_to_a_card_does_not_stay_on_the_thread(world, monkeypatch):
    w = world("review", "reminder")

    def broken(*args):
        raise RuntimeError("the line could not be read")
    with monkeypatch.context() as patched:
        patched.setattr(w.b.bridge, "say", broken)
        with pytest.raises(RuntimeError):
            with w.b.bridge.about_card({}):
                w.b.bridge.say(w.b.project, ek.OWNER, FREE_LINE)
    assert getattr(w.b.bridge.scope, "of_card", None) is None
    w.reply("cancel")
    assert getattr(w.b.bridge.scope, "of_card", None) is None


def test_an_error_in_the_cancel_of_a_card_is_not_read_as_a_new_line(world, monkeypatch):
    w, heard = world("review"), []

    def broken(*args, **more):
        raise w.b.bridge.ops.OpsError("the store is locked")
    monkeypatch.setattr(w.b.bridge.ops, "card_cancel", broken)
    monkeypatch.setattr(w.b.bridge, "say", lambda project, chat, text: heard.append(text))
    w.reply("cancel")
    assert not heard and not plans_of() and state(w, w.number)[0] == "open"


def test_a_cancel_replied_to_a_review_that_went_back_says_the_card_is_closed(world):
    w = world("review")
    ctx = ek.ops_core.context(w.path)
    ctx["conn"].execute("UPDATE pending_decisions SET status='resolved', resolution='sent_back' WHERE id=?", (w.number,))
    ctx["conn"].commit()
    assert w.reply("cancel") == [phrases.text("TAP_CLOSED", {"language": "en"})] and not plans_of() and state(w, w.number)[2] != "cancelled"
