"""A line answers the question of a write only when that question waited when the line came (DRAFT-ONCE, issue 1430), over the REAL messaging bridge and operations layer with a stand-in messenger;
offline, invented names. Order is made by events, never by a pause.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_draft_once.py
"""
from __future__ import annotations

import json
import threading
import time
from types import SimpleNamespace

import pytest

import standin_tree as st
from closed_heads import REAL_HANDLE, closed_heads, tier1_forms, words_interpreted  # noqa: F401
from test_messaging_natural_writes import OWNER, READER, conversation, day, drafts, forget, ops, providers  # noqa: F401
from test_ops_natural_writes import world  # noqa: F401

pytestmark = pytest.mark.usefixtures("tier1_forms", "words_interpreted")

phrases = st.load("phrases")
line_received, ops_core, ops_natural, plan_confirm = st.load("line_received"), st.load("ops_core"), st.load("ops_natural"), st.load("plan_confirm")
ASK, TITLE, MICROSOFT = "marca quinta às 10h", "What is the title of the event on", "Account: microsoft"


@pytest.fixture
def desk(day):  # noqa: F811
    """`day` with no default account, so that a new event asks which one; `day.together(lines)` hands lines over before any of their jobs runs, `day.batch(lines, at)` as one poll does."""
    def config(**keys):
        file = day.path + "/docs/workbench/runtime.json"
        raw = json.loads(open(file).read())
        raw["accounts"].pop("default", None)
        raw.update(keys)
        open(file, "w").write(json.dumps(raw))
        shown = ops.config(day.path)
        ops.accept_config(day.path, shown["sha256"], widen=shown["widening_sha256"])
    config()

    def update(sender, text, wait=True, **fields):
        handle = day.bridge.handle if wait else lambda sent: REAL_HANDLE[-1](day.bridge, sent)      # not waited for: the next line comes before this one's job ran
        handle({"update_id": 1, "sender": sender, "chat": sender, "private": True, "text": text, "action": None, "action_ref": None, "reply_to": None, **fields})

    def together(*lines):
        real, go = ops.natural_write, threading.Event()

        def held(*a, **k):
            assert go.wait(30)
            return real(*a, **k)
        ops.natural_write = held
        try:
            for sender, text in lines:
                update(sender, text, wait=False)
            go.set()
            day.settle()
        finally:
            ops.natural_write = real
    day.config, day.together, day.update = config, together, update
    day.new = lambda n, chat=OWNER: [t for t in day.texts(chat)[n:] if t not in phrases.every("ACK_GENERIC")]
    day.asked = lambda chat=OWNER: day.say(chat, ASK) or len(day.texts(chat))
    day.live = lambda chat=OWNER: drafts.get("messaging", f"telegram:{chat}", "write")
    yield day


def gone(text):
    return text in phrases.every("PLAN_GONE")


def cards(texts):
    return [t for t in texts if "Calendar: new event" in t]


def test_an_answer_delivered_twice_answers_one_question(desk):
    n = desk.asked()
    desk.together((OWNER, "2"), (OWNER, "2"))
    said = desk.new(n)
    assert len(said) == 2 and all(t.startswith(TITLE) for t in said) and desk.live()["need"] == "title"
    desk.say(OWNER, "Dentista")
    [card] = cards(desk.new(n))
    assert "Title: Dentista" in card and MICROSOFT in card


@pytest.mark.parametrize("shown", [True, False])
def test_the_second_delivery_of_one_poll_answers_no_question_asked_since(desk, shown):
    n = desk.asked()
    at = desk.bridge.wall()
    desk.update(OWNER, "2", received=at)
    desk.settle()
    if not shown:
        desk.live()["shown"] = None      # the question is on its way out
    desk.update(OWNER, "2", received=at)
    desk.settle()
    assert cards(desk.new(n)) == [] and desk.live()["need"] == "title" and desk.new(n)[-1].startswith(TITLE)
    desk.update(OWNER, "Dentista", received=desk.bridge.wall())
    desk.settle()
    assert "Title: Dentista" in cards(desk.new(n))[0]


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_the_last_answer_delivered_twice_opens_one_card_and_is_told_once(desk, language):
    desk.config(language=language)
    desk.asked()
    desk.say(OWNER, "2")
    n = len(desk.texts(OWNER))
    desk.together((OWNER, "Dentista"), (OWNER, "Dentista"))
    said = desk.new(n)
    assert len(said) == 2 and len([t for t in said if "Dentista" in t]) == 1, said
    assert [t for t in said if t == phrases.text("PLAN_GONE", {"language": language})] and desk.live() is None
    last = desk.bridge.ledger.by_message(OWNER, desk.bridge.last_sent[OWNER])
    assert last and last["kind"] == "effect", "the card is still the last message, so a word still decides it"


def test_an_answer_with_no_question_left_is_not_read_as_a_new_request(desk, monkeypatch):
    desk.asked()
    desk.say(OWNER, "2")
    n, reads, real = len(desk.texts(OWNER)), [], ops.natural_write
    monkeypatch.setattr(ops, "natural_write", lambda *a, **k: reads.append(a[1]) or real(*a, **k))
    desk.together((OWNER, "Dentista"), (OWNER, "Dentista"))
    assert reads == ["Dentista"] and len(cards(desk.new(n))) == 1


def test_a_no_delivered_twice_cancels_once_and_goes_to_no_model(desk, monkeypatch):
    n = desk.asked()
    monkeypatch.setattr(desk.bridge, "line", lambda *a, **k: pytest.fail("the answer is no new line"))
    desk.together((OWNER, "no"), (OWNER, "no"))
    said = desk.new(n)
    assert len(said) == 2 and sum(map(gone, said)) == 1 and desk.live() is None


def test_an_answer_whose_first_delivery_failed_is_answered_by_the_second(desk, monkeypatch):
    n = desk.asked()
    writes, real, times = st.load("ops_natural_writes"), st.load("ops_natural_writes").answer, []

    def once_broken(*a, **k):
        times.append(1)
        if len(times) == 1:
            raise st.load("ops_core").OpsError("invented fault", 1)
        return real(*a, **k)
    monkeypatch.setattr(writes, "answer", once_broken)
    desk.together((OWNER, "2"), (OWNER, "2"))
    assert len(times) == 2 and desk.live()["need"] == "title" and any(t.startswith(TITLE) for t in desk.new(n))


def test_a_request_that_came_before_the_question_leaves_it_waiting(desk, monkeypatch):
    at, lines = desk.bridge.wall(), []
    desk.update(OWNER, ASK, received=at)
    desk.settle()
    monkeypatch.setattr(desk.bridge, "say", lambda project, chat, text: lines.append(text))
    desk.update(OWNER, "me conta o que a equipe fez ontem no projeto da loja", received=at)
    desk.settle()
    assert len(lines) == 1 and desk.live()["need"] == "account"


def test_an_older_request_goes_on_by_the_real_path_and_leaves_the_question_and_its_words(desk):
    at, other = desk.bridge.wall(), "tell me what the team did yesterday in the shop project"
    desk.update(OWNER, ASK, received=at)
    desk.settle()
    desk.update(OWNER, other, received=at)
    desk.settle()
    assert desk.live()["need"] == "account" and OWNER not in desk.bridge.remind.discarded
    assert other in [m["text"] for m in conversation(desk) if m["role"] == "user"], "no answer to the question, so it is stored as written"


def test_two_senders_answer_their_own_questions(desk):
    n, m = desk.asked(), desk.asked(READER)
    desk.together((OWNER, "2"), (READER, "1"), (OWNER, "2"))
    assert desk.live()["slots"]["account"] == "microsoft" and desk.live(READER)["slots"]["account"] == "google"
    assert len(desk.new(m, READER)) == 1 and desk.new(m, READER)[0].startswith(TITLE) and len(desk.new(n)) == 2


def test_an_answer_that_waited_until_the_question_expired_is_told_so(desk, monkeypatch):
    n = desk.asked()
    real, at = drafts.clock, [0.0]
    monkeypatch.setattr(drafts, "clock", lambda: real() + at[0])
    before = ops.natural_write

    def late(*a, **k):
        at[0] = 10000.0
        return before(*a, **k)
    monkeypatch.setattr(ops, "natural_write", late)
    desk.say(OWNER, "2")
    assert gone(desk.new(n)[-1]) and cards(desk.new(n)) == []


def test_an_older_repetition_of_an_unclear_answer_does_not_use_up_the_second_try(desk):
    n = desk.asked()
    desk.together((OWNER, "7"), (OWNER, "7"), (OWNER, "7"))
    assert desk.live()["retries"] == 1 and len([t for t in desk.new(n) if t.startswith("Which account?")]) == 3, desk.new(n)
    desk.say(OWNER, "2")
    assert desk.live()["need"] == "title"


def test_the_same_request_delivered_twice_in_one_poll_asks_it_again_and_keeps_one_question(desk):
    at = desk.bridge.wall()
    desk.update(OWNER, ASK, received=at)
    desk.settle()
    first, n = desk.live(), len(desk.texts(OWNER))
    desk.update(OWNER, ASK, received=at)
    desk.settle()
    assert desk.live() is first and len(desk.new(n)) == 1 and desk.new(n)[0].startswith("Which account?"), desk.new(n)


def test_an_answer_that_waits_holds_back_its_own_sender_only(desk, monkeypatch):
    desk.asked()
    desk.asked(READER)
    real, go, inside = ops.natural_write, threading.Event(), []

    def held(*a, **k):
        inside.append(k["sender"])
        if k["sender"] == f"telegram:{OWNER}":
            assert go.wait(30)
        return real(*a, **k)
    monkeypatch.setattr(ops, "natural_write", held)
    desk.update(OWNER, "2", wait=False)
    n = len(desk.texts(READER))
    desk.update(READER, "1", wait=False)
    for thread in list(desk.bridge.threads)[-1:]:
        thread.join(10)
    answered, waiting = desk.new(n, READER), list(inside)
    go.set()
    desk.settle()
    assert answered and answered[0].startswith(TITLE) and len(waiting) == 2, (answered, waiting)


def test_the_locks_of_the_senders_are_not_kept():
    for n in range(200):
        with drafts.turn("messaging", f"telegram:{n}"), drafts.turn("messaging", f"telegram:{n}"):
            pass
    with drafts.turn("messaging", "1"), drafts.turn("page", "1"):
        assert len(drafts._TURNS) == 2, "a lock per channel and sender"
    assert drafts._TURNS == {}


def test_two_requests_of_one_poll_the_newer_question_replaces_the_older(desk, monkeypatch):
    at = desk.bridge.wall()
    desk.update(OWNER, ASK, received=at)
    desk.settle()
    desk.update(OWNER, "marca sexta às 11h", received=at)
    desk.settle()
    assert desk.live()["need"] == "account" and desk.live()["slots"]["start"] == "2026-10-23T11:00", "as before: one open question, the newer request's"
    assert desk.texts(OWNER)[-1].count("Which account?") == 1


def late(desk, monkeypatch, starts):
    """The platform delivers a message that starts with `starts`, and its answer to the bridge is late: (the event "delivered", the event that ends the send)."""
    real, out, go = desk.bridge.messenger.send, threading.Event(), threading.Event()

    def send(chat, message):
        got = real(chat, message)
        if message["text"].startswith(starts) and not out.is_set():
            out.set()
            assert go.wait(30)
        return got
    monkeypatch.setattr(desk.bridge.messenger, "send", send)
    return out, go


@pytest.mark.parametrize("second,taken", [("Dentista", True), ("2", False)])
def test_a_line_sent_while_the_platform_still_confirms_the_question_answers_it_unless_it_repeats_one(desk, monkeypatch, second, taken):
    n = desk.asked()
    out, go = late(desk, monkeypatch, TITLE)
    desk.update(OWNER, "2", wait=False, received=desk.bridge.wall())
    assert out.wait(10)
    desk.update(OWNER, second, wait=False, received=desk.bridge.wall())
    go.set()
    desk.settle()
    if taken:
        [card] = cards(desk.new(n))
        assert f"Title: {second}" in card
    else:
        assert cards(desk.new(n)) == [] and desk.live()["need"] == "title" and desk.new(n)[-1].startswith(TITLE)


def failing(desk, monkeypatch, how):
    """The send of the title question fails as `how` says; the function that mends it."""
    real = desk.bridge.messenger.send

    def send(chat, message):
        if message["text"].startswith(TITLE):
            raise RuntimeError("odd") if how == "raises" else providers.MessengerError(how, "invented")
        return real(chat, message)
    monkeypatch.setattr(desk.bridge.messenger, "send", send)
    return lambda: monkeypatch.setattr(desk.bridge.messenger, "send", real)


@pytest.mark.parametrize("how", ["failed", "deferred", "raises"])
@pytest.mark.parametrize("line", ["2", "anyone there?"])
def test_a_question_whose_send_failed_takes_no_line_and_is_asked_again(desk, monkeypatch, how, line):
    n = desk.asked()
    mend = failing(desk, monkeypatch, how)
    desk.say(OWNER, "2", received=desk.bridge.wall())
    assert not [t for t in desk.new(n) if t.startswith(TITLE)] and desk.live()["need"] == "title"
    mend()
    desk.say(OWNER, line, received=desk.bridge.wall())
    assert cards(desk.new(n)) == [] and desk.live()["need"] == "title" and desk.new(n)[-1].startswith(TITLE), desk.new(n)
    desk.say(OWNER, "Dentista", received=desk.bridge.wall())
    assert "Title: Dentista" in cards(desk.new(n))[0]


@pytest.mark.parametrize("word", ["cancela", "no"])
def test_a_stop_word_typed_while_the_next_question_is_prepared_cancels_the_request(desk, word):
    n = desk.asked()
    desk.together((OWNER, "2"), (OWNER, word))
    assert desk.live() is None and desk.new(n)[-1] == phrases.text("NW_CANCELLED", {"language": "en"}), desk.new(n)


def test_a_stop_word_that_came_before_the_first_question_cancels_nothing(desk):
    at = desk.bridge.wall()
    desk.update(OWNER, ASK, received=at)
    desk.settle()
    desk.update(OWNER, "no", received=at)
    desk.settle()
    assert desk.live()["need"] == "account" and desk.texts(OWNER)[-1].startswith("Which account?")


def test_the_one_rule():
    now = time.time()
    draft = {"n": 0, "kept": now - 10, "shown": now - 5, "said": ["ask", "2"]}

    def newer(received, said="x", **change):
        with line_received.hold(received):
            return line_received.newer(dict(draft, **change), said)
    assert newer(now - 11) and newer(now - 10), "at or before the question was made"
    assert not newer(now - 7) and newer(now - 7, " 2 ") and not newer(now - 5) and newer(now - 5, "2"), "while it was being sent: only a repetition is refused"
    assert not newer(now - 1, "2"), "after it went out"
    assert newer(now - 1, "2", shown=None) and not newer(now - 1, shown=None)
    assert newer(now - 1, failed=True) and not newer(None, failed=False)
    ahead = now + 3600
    assert not newer(now, kept=ahead, shown=ahead) and newer(now, "2", shown=ahead) and not newer(now - 1, kept=ahead, shown=None), "a clock set back"
    with line_received.line(0, ["ask"]):
        assert not newer(now - 11) and not newer(now - 11, failed=True), "a stop word for the request the draft continues"
    assert newer(now - 11), "the stop word's lines are held for its block only"
    for other in (["another"], ["ask", "3"], ["ask", "2", "more"]):
        with line_received.line(0, other):
            assert newer(now - 11), other
    with line_received.line(-1):
        assert newer(now - 1), "made after the line came, by the count"


def test_only_the_first_good_send_of_a_question_counts():
    who = ("messaging", "telegram:1")
    drafts.put(*who, {"question": "Which?"}, "write")
    try:
        draft = drafts.get(*who, "write")
        drafts.sent(*who, "something else", True, 1.0)
        assert "shown" not in draft and not draft.get("failed")
        drafts.sent(*who, "Which?", False, 2.0)
        assert draft["failed"] and "shown" not in draft
        drafts.sent(*who, "Note. Which?", True, 3.0)
        drafts.sent(*who, "Which?", True, 4.0)
        drafts.sent(*who, "Which?", False, 5.0)
        assert draft["shown"] == 3.0 and not draft["failed"]
    finally:
        drafts.drop(*who)


def test_a_clock_set_back_refuses_no_answer(desk):
    n = desk.asked()
    for stamp in ("kept", "shown"):
        desk.live()[stamp] += 3600
    desk.say(OWNER, "2", received=desk.bridge.wall())
    assert desk.live()["need"] == "title" and desk.new(n)[-1].startswith(TITLE) and len(desk.new(n)) == 1


def test_a_line_that_cannot_be_the_answer_is_stored_as_written_and_any_other_is_not(desk):
    desk.asked()
    draft, ctx = desk.live(), ops_core.context(desk.path)
    draft["shown"] = None
    stored = {}
    for name, received in (("before", draft["kept"] - 1), ("while sending", draft["kept"] + 0.001)):
        with line_received.hold(received):
            stored[name] = ops_natural.stored_line(ctx, "see you", "messaging", f"telegram:{OWNER}")
    assert stored["before"] == "see you" and stored["while sending"] == phrases.text("NW_PRIVATE_LINE", ctx["cfg"])


def test_the_operation_leaves_a_question_asked_after_the_line_came(desk):
    desk.asked()
    with line_received.hold(desk.live()["kept"] - 1):
        got = ops.natural_write(desk.path, "2", channel="messaging", sender=f"telegram:{OWNER}")
    assert got["reply"] is None and desk.live()["need"] == "account"


def test_a_plan_that_waits_stays_when_a_second_delivery_is_passed_over(desk):
    desk.asked()
    desk.say(OWNER, "2")
    key, extras = f"telegram:{OWNER}", {}
    plan_confirm.ask(desk.path, ops_core.context(desk.path), "stop-task", {"task_id": 1}, "stop task 1", key, extras)
    desk.together((OWNER, "Dentista"), (OWNER, "Dentista"))
    assert plan_confirm.live(desk.path, key) is not None


def test_the_question_asked_again_is_the_last_message_a_list_mark_follows(desk, monkeypatch):
    n = desk.asked()
    monkeypatch.setattr(desk.bridge, "list_waits", lambda listed, chat: True)
    desk.together((OWNER, "2"), (OWNER, "2"))
    assert len(desk.new(n)) == 2 and desk.bridge.list_message[OWNER] == desk.bridge.last_sent[OWNER]


def refused(desk, monkeypatch, which, how="failed"):
    """The send of one question of a new event fails ("account": the first; "title": the next): the number of messages so far, and the function that mends the send."""
    n = len(desk.texts(OWNER))
    real = desk.bridge.messenger.send

    def send(chat, message):
        if message["text"].startswith("Which account?" if which == "account" else TITLE):
            raise providers.MessengerError(how, "invented")
        return real(chat, message)
    if which == "title":
        n = desk.asked()
    monkeypatch.setattr(desk.bridge.messenger, "send", send)
    desk.say(OWNER, ASK if which == "account" else "2", received=desk.bridge.wall())
    assert desk.live()["failed"]
    return n, lambda: monkeypatch.setattr(desk.bridge.messenger, "send", real)


@pytest.mark.parametrize("which", ["account", "title"])
@pytest.mark.parametrize("word", ["cancela", "no"])
@pytest.mark.parametrize("mended", [True, False])
def test_a_stop_word_after_a_failed_send_cancels_at_once(desk, monkeypatch, which, word, mended):
    n, mend = refused(desk, monkeypatch, which)
    if mended:
        mend()
    desk.say(OWNER, word, received=desk.bridge.wall())
    assert desk.live() is None and desk.new(n)[-1] == phrases.text("NW_CANCELLED", {"language": "en"}), desk.new(n)


def test_a_line_that_is_refused_takes_no_question_that_never_went_out(desk, monkeypatch):
    n, mend = refused(desk, monkeypatch, "title")
    mend()
    monkeypatch.setattr(desk.bridge, "holds_line", lambda project, chat, text: True)
    desk.say(OWNER, "what did the team do yesterday?", received=desk.bridge.wall())      # no answer to it: only the never-sent rule could take the line
    assert desk.live()["need"] == "title" and desk.live()["failed"], "neither asked again nor answered"
    assert cards(desk.new(n)) == [] and not [t for t in desk.new(n) if t.startswith(TITLE)]


def test_a_reply_to_a_card_that_asks_is_not_taken_by_a_question_that_never_went_out(monkeypatch):
    turns, wrote = st.load("messaging_turn"), []
    monkeypatch.setattr(turns, "_asks_answer", lambda bridge, card: True)
    stand = SimpleNamespace(write_unsent=lambda chat: True, holds_line=lambda *a: False, write=lambda *a, **k: wrote.append(a), write_forget=lambda *a: False)
    turn = SimpleNamespace(kind="reply", intent={"reply_to": "1"}, record=lambda ref: {}, project={}, chat="1", raw="yes please")
    assert turns.write_draft_take(stand, turn, True) is False and wrote == []


def test_the_next_question_has_its_own_moment(desk):
    n = desk.asked()
    at = desk.bridge.wall()
    desk.update(OWNER, "2", received=at)
    desk.settle()
    desk.update(OWNER, "Dentista", received=at)
    desk.settle()
    assert cards(desk.new(n)) == [] and desk.live()["need"] == "title", "received before the title question was made"


def test_a_question_kept_again_has_not_failed(desk):
    desk.asked()
    st.load("ops_natural_writes")._keep("messaging", f"telegram:{OWNER}", dict(desk.live(), failed=True, shown=1.0))
    assert not desk.live()["failed"] and desk.live()["shown"] is None


@pytest.mark.parametrize("change,line", [({}, "Dentista Lee"), ({"failed": True}, "Consultation Lee")])
def test_a_line_that_was_or_may_have_been_an_answer_is_not_stored(desk, change, line):
    desk.asked()
    draft, ctx = desk.live(), ops_core.context(desk.path)
    draft["said"].append("Dentista Lee")
    draft.update(change)
    received = draft["kept"] - 1 if not change else draft["kept"] + 1
    with line_received.hold(received):
        assert ops_natural.stored_line(ctx, line, "messaging", f"telegram:{OWNER}") == phrases.text("NW_PRIVATE_LINE", ctx["cfg"])


def test_a_question_that_never_went_out_takes_no_line_on_the_way_to_the_conversation(desk, monkeypatch):
    refused(desk, monkeypatch, "title")[1]()
    sender = f"telegram:{OWNER}"
    state = SimpleNamespace(asked=None, natural_channel="messaging")
    moment = ops.line_arrived(desk.path, sender, "Dentista")
    assert moment["draft"] is not None, "the moment holds it, for a stop word"
    reply = st.load("ops_turn").draft_answer(desk.path, ops_core.context(desk.path), "Dentista", "messaging", sender, {"moment": moment}, state)
    assert reply is None and desk.live()["need"] == "title" and desk.live()["failed"]


@pytest.mark.parametrize("which", ["account", "title"])
@pytest.mark.parametrize("how", ["poll", "overlap"])
def test_a_line_waiting_behind_a_question_that_is_asked_again_does_not_answer_it(desk, monkeypatch, which, how):
    n, mend = refused(desk, monkeypatch, which)
    mend()
    at = desk.bridge.wall()
    for line in ("anyone there?", "2" if which == "account" else "hello again"):      # both received before the question goes out
        desk.update(OWNER, line, wait=how == "poll", received=at)
        if how == "poll":
            desk.settle()
    desk.settle()
    assert cards(desk.new(n)) == [] and desk.live()["need"] == which, desk.new(n)
    if which == "account":
        desk.say(OWNER, "2", received=desk.bridge.wall())
    desk.say(OWNER, "Dentista", received=desk.bridge.wall())
    card = cards(desk.new(n))
    assert len(card) == 1 and "Title: Dentista" in card[0] and "Account: microsoft" in card[0], desk.new(n)


def test_a_question_that_went_out_and_is_only_repeated_keeps_its_moment(desk):
    before = desk.bridge.wall()
    n = desk.asked()
    desk.say(OWNER, "2", received=desk.bridge.wall())
    seen = desk.bridge.wall()      # the title question is on the screen
    desk.say(OWNER, "2", received=before)      # a second delivery: the question is said again
    desk.say(OWNER, "Dentista", received=seen)
    assert "Title: Dentista" in cards(desk.new(n))[0], desk.new(n)
