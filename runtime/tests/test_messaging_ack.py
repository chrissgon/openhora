"""One short acknowledgement when a reply takes time (slice S19; runtime/messaging_ack.py, runtime/line_stage.py, `Bridge.line`, `Bridge.write_now`, `Bridge.acknowledge`), over the
stand-in operations object and the stand-in messenger of test_messaging.py (its verb `send` records each message in sent.jsonl). Offline, no model, no network; every name is
invented, every expected sentence is a key of the phrase table named by this file (runtime/tests/phrase_kit.py): its wording is pinned once, by the phrase snapshot (T8).

THE ORACLE counts and orders the messages of sent.jsonl, which the stand-in writes (the test's own count, never the bridge's). The vacuity cases plant what the rest reads: a slow
line over a short delay does get one acknowledgement before its reply (so a count of zero elsewhere means something), the order oracle flags a planted list that has the
acknowledgement after the reply, and a handle that is not stopped does send.

No expectation rests on the machine being fast (issue #1341): the timer of a handle is held, after its real delay has run, until what the test waits for has happened (`hold`): the
job has published its stage, or the reply is out where none is expected; and the stand-in job works on until the acknowledgement it expects is out.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging_ack.py
"""
from __future__ import annotations

import threading
import time

import pytest

import phrase_kit as pk
import standin_tree as st
from test_messaging import SENDER, wait_for, world  # noqa: F401  (the bridge world of test_messaging.py)

ack = st.load("messaging_ack")
line_stage = st.load("line_stage")
providers = st.load("messaging_provider")

REPLY = "Noted."
# the stage -> the key of its acknowledgement (the test's own list; the sentences are the table's, pinned by the phrase snapshot)
ACK = {"think": "ACK_THINK", "mail": "ACK_MAIL", "calendar": "ACK_CALENDAR", "file": "ACK_FILE", "compose": "ACK_COMPOSE", "card": "ACK_CARD",
       "research": "ACK_RESEARCH", "plan": "ACK_PLAN", None: "ACK_GENERIC"}
PT = {"language": "pt-BR"}
START = ack._Handle.start      # the real one: `hold` may be called twice in a test


class Held(threading.Event):
    """A handle's `done` that runs out only when `until` holds: the real wait first, so that a product that reads the stage before the time runs out still reads too early, then (only for a wait of `delay`, so that a product that waits another time is left as it is) a bounded wait for `until`, ended at once by `set`."""

    def __init__(self, delay, until):
        super().__init__()
        self.delay, self.until = delay, until
        self.asked, self.waits, self.thread = threading.Event(), [], None

    def wait(self, timeout=None):
        self.waits.append(timeout)
        self.thread = threading.current_thread()
        self.asked.set()
        if super().wait(timeout):
            return True
        if timeout == self.delay:
            wait_for(lambda: self.is_set() or self.until(), 10)
        return self.is_set()


HELD = []      # every `Held` of the test that is running


def ended():
    """True when every thread of an acknowledgement has ended (each is waited for, bounded): what it would send is sent."""
    assert all(h.asked.wait(10) and h.waits[0] == h.delay for h in HELD), [(h.delay, h.waits) for h in HELD]      # a handle that waits some other way, or some other time, is not what these tests hold
    threads = [h.thread for h in HELD] + [t for t in threading.enumerate() if t.name == "ack"]
    for thread in threads:
        thread.join(30)
    return not any(t.is_alive() for t in threads)


@pytest.fixture
def hold(monkeypatch):
    """`hold(delay, until)` puts a `Held` in every handle started from then on. At teardown each of them, and each event added to `hold.events`, is set: no thread outlives its test."""
    def install(delay, until):
        def start(handle):
            handle.done = Held(delay, until)
            HELD.append(handle.done)
            START(handle)
        monkeypatch.setattr(ack._Handle, "start", start)
    install.events = []      # what a test blocks a send with
    HELD.clear()
    yield install
    for event in HELD + install.events:
        event.set()
    assert ended(), "a thread of an acknowledgement outlived its test"


def is_ack(text):
    """True when `text` is the sentence of any key of ACK, in either language."""
    found = pk.which(text)
    return found is not None and found[0] in set(ACK.values())


def acked(texts, stage, cfg=None, *after, before=()):
    """True when `texts` is `before`, then the acknowledgement of `stage` in the language of `cfg`, then `after`, and nothing else."""
    before = list(before)
    n = len(before)
    return len(texts) == n + 1 + len(after) and list(texts[:n]) == before and pk.said(texts[n], ACK[stage], cfg) and list(texts[n + 1:]) == list(after)


def quick(monkeypatch, delay=0.3):
    monkeypatch.setattr(ack, "ACK_DELAY", delay)


def slow_say(world, seconds, stage=None, published=None, out=None):
    """A job that publishes `stage` as the operations layer would (and sets `published`), works until `out` holds (bounded), then for `seconds` more, and answers."""
    def answer(project, **fields):
        time.sleep(0.05)      # a stage read when the timer starts is read before there is one
        if stage is not None:
            line_stage.publish(stage)
        if published is not None:
            published.set()
        if out is not None:
            wait_for(out, 10)
        time.sleep(seconds)
        return {"reply": REPLY, "request_id": 1, "pending_id": None, "ran": True, "queued": False}
    world.fake.answers["say"] = answer


def held_say(world, hold, delay, seconds, stage=None, out=None):
    """`slow_say` for a line that is to be acknowledged: the time of the handle runs out only once the job has published, and the job works until the acknowledgement is out (`out`: what says so; by default one message more, since a job that has not answered says nothing else)."""
    published = threading.Event()
    hold(delay, published.is_set)
    seen = len(world.texts())
    slow_say(world, seconds, stage, published, out or (lambda: len(world.texts()) > seen))


def replied(world, hold, delay, reply=REPLY):
    """For a line that is to get none because its reply is quick: the time of the handle runs out only once the reply is out, so only a handle that was not stopped sends, however slow the machine."""
    hold(delay, lambda: reply in world.texts())
    real = world.bridge.messenger.send

    def send(chat, message):      # the send of the reply returns only when every timer has run out: a stop that comes after the reply is always too late
        out = real(chat, message)
        if not is_ack(message.get("text")):
            for held in HELD:
                assert held.asked.wait(10)
                held.thread.join(30)
        return out
    world.bridge.messenger.send = send


def acks_in(texts):
    return [t for t in texts if is_ack(t)]


def ack_after_reply(texts):
    """The order oracle: True when an acknowledgement is listed after the reply."""
    return REPLY in texts and any(is_ack(t) for t in texts[texts.index(REPLY):])


# --- the bridge: a slow line -----------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("stage", ["think", "mail", "calendar", "file", "compose", "card", "research", "plan", None])
def test_a_slow_line_gets_exactly_one_acknowledgement_of_its_stage_before_the_reply_in_portuguese(world, monkeypatch, hold, stage):      # also the vacuity case
    quick(monkeypatch)
    world.config["language"] = "pt-BR"
    held_say(world, hold, 0.3, 1.0, stage)
    world.say("tell me about the shop")
    assert wait_for(lambda: REPLY in world.texts(), 60)
    assert acked(world.texts(), stage, PT, REPLY), world.texts()
    time.sleep(0.4)
    assert acked(world.texts(), stage, PT, REPLY), world.texts()      # nothing else follows


def test_the_same_stages_are_said_in_english_when_the_project_speaks_english(world, monkeypatch, hold):
    quick(monkeypatch)
    held_say(world, hold, 0.3, 0.9, "mail")
    world.say("tell me about the shop")
    assert wait_for(lambda: REPLY in world.texts(), 60)
    assert acked(world.texts(), "mail", None, REPLY), world.texts()


def test_every_stage_of_the_closed_list_has_a_sentence_in_both_languages_and_the_list_is_the_one_the_test_knows(world):
    assert set(line_stage.STAGES) == {s for s in ACK if s is not None}      # a stage added without a key here fails
    phrases = st.load("phrases")
    for stage in line_stage.STAGES:
        assert ack.key(stage) == ACK[stage]
        pk.assert_said(phrases.text(ack.key(stage), PT), ack.key(stage), PT)
        pk.assert_said(phrases.text(ack.key(stage), {}), ack.key(stage), {})
        assert phrases.text(ack.key(stage), PT) != phrases.text(ack.key(stage), {}), "the two languages say it differently"
    assert ack.key(None) == "ACK_GENERIC" and ack.key("unknown") == "ACK_GENERIC" and ack.key("mail") == "ACK_MAIL"
    pk.assert_said(phrases.text("ACK_GENERIC", PT), "ACK_GENERIC", PT)
    pk.assert_said(phrases.text("ACK_GENERIC", {}), "ACK_GENERIC", {})
    pk.assert_said(phrases.text("ACK_GENERIC", {"language": "de"}), "ACK_GENERIC", {})      # a language with no table falls back to English as every phrase does


def test_the_stage_current_when_the_time_runs_out_is_the_one_said_and_a_later_stage_adds_nothing(world, monkeypatch, hold):
    quick(monkeypatch)
    world.config["language"] = "pt-BR"
    published = threading.Event()
    hold(0.3, published.is_set)

    def answer(project, **fields):
        line_stage.publish("think")
        time.sleep(0.1)
        line_stage.publish("mail")      # replaces the first before the time runs out
        published.set()
        wait_for(world.texts, 10)
        line_stage.publish("file")      # after the acknowledgement went out: it changes nothing
        time.sleep(1.0)
        return {"reply": REPLY, "request_id": 1, "pending_id": None, "ran": True, "queued": False}
    world.fake.answers["say"] = answer
    world.say("tell me about the shop")
    assert wait_for(lambda: REPLY in world.texts(), 60)
    assert acked(world.texts(), "mail", PT, REPLY), world.texts()


def test_a_very_slow_line_still_gets_one_acknowledgement_only(world, monkeypatch, hold):
    quick(monkeypatch, 0.2)
    held_say(world, hold, 0.2, 1.6, "plan")
    world.say("tell me about the shop")
    assert wait_for(lambda: REPLY in world.texts(), 60)
    assert acked(world.texts(), "plan", None, REPLY), world.texts()


# --- the bridge: what gets none --------------------------------------------------------------------------------------------------------------------------


def test_a_line_answered_within_the_delay_gets_none(world, monkeypatch, hold):
    quick(monkeypatch, 0.5)
    replied(world, hold, 0.5)
    slow_say(world, 0.1, "mail")
    world.say("tell me about the shop")
    assert wait_for(lambda: REPLY in world.texts(), 60)
    assert ended() and world.texts() == [REPLY], world.texts()


@pytest.mark.parametrize("line", ["/new tell me about the shop", "  /status", "aprovo", "Sim", "Aprovo o 2", "no"])
def test_a_slash_command_and_an_approval_word_get_none_whatever_the_stage(world, monkeypatch, line):
    quick(monkeypatch)
    slow_say(world, 1.0, "mail")
    world.say(line)
    assert wait_for(lambda: len(world.texts()) >= 1, 10)
    time.sleep(1.3)
    assert acks_in(world.texts()) == []      # whatever else the bridge said to this line, no acknowledgement


def test_the_acknowledgement_never_comes_after_the_reply(world, monkeypatch, hold):
    quick(monkeypatch, 0.5)
    replied(world, hold, 0.5)
    slow_say(world, 0.8, "mail")      # the delay is over while it works, and the held time runs out only after the reply: a handle stopped too late sends
    world.say("tell me about the shop")
    assert wait_for(lambda: REPLY in world.texts(), 60)
    assert ended() and world.texts() == [REPLY], world.texts()
    for thread in list(world.bridge.threads):
        thread.join(10)      # the first line's job is over: the next line is not kept behind it
    quick(monkeypatch, 0.2)
    held_say(world, hold, 0.2, 0.9, "mail")      # and when it is sent, it is the first message
    world.say("tell me about the shop again")
    assert wait_for(lambda: world.texts().count(REPLY) == 2, 60)
    time.sleep(0.5)
    texts = world.texts()
    assert acked(texts, "mail", None, REPLY, before=[REPLY]) and not ack_after_reply(texts[1:]), texts


def test_the_order_oracle_flags_an_acknowledgement_after_the_reply():      # vacuity
    said = st.load("phrases").text("ACK_MAIL", {})      # a planted list holds the sentence the table says
    assert ack_after_reply([REPLY, said]) is True
    assert ack_after_reply([said, REPLY]) is False
    assert ack_after_reply([REPLY]) is False


def test_a_failing_acknowledgement_send_changes_nothing_of_the_reply(world, monkeypatch, hold):
    quick(monkeypatch)
    real = world.bridge.messenger.send
    tried = []
    held_say(world, hold, 0.3, 0.9, "mail", out=lambda: tried)

    def send(chat, message):
        if is_ack(message.get("text")):
            tried.append(message["text"])
            raise providers.MessengerError("refused", "the platform said no")
        return real(chat, message)
    monkeypatch.setattr(world.bridge.messenger, "send", send)
    world.say("tell me about the shop")
    assert wait_for(lambda: REPLY in world.texts(), 60)
    assert len(tried) == 1 and pk.said(tried[0], "ACK_MAIL") and world.texts() == [REPLY] and world.log == []      # it was tried, the reply went out, nothing was logged


def test_the_reply_does_not_wait_for_an_acknowledgement_send_that_is_in_flight(world, monkeypatch, hold):
    quick(monkeypatch, 0.2)
    real = world.bridge.messenger.send
    release, started = threading.Event(), threading.Event()
    held_say(world, hold, 0.2, 0.6, "mail", out=started.is_set)
    hold.events.append(release)

    def send(chat, message):
        if is_ack(message.get("text")):
            started.set()
            release.wait(90)      # longer than every wait below: a reply that waited for this send is never in time
        return real(chat, message)
    monkeypatch.setattr(world.bridge.messenger, "send", send)
    world.say("tell me about the shop")
    assert started.wait(10)
    assert wait_for(lambda: REPLY in world.texts(), 60)      # the reply went out while the acknowledgement was still being sent
    assert world.texts() == [REPLY], world.texts()
    release.set()
    assert wait_for(lambda: len(world.texts()) == 2, 10)


# --- a write: the card of a write may wait for a read or for the model --------------------------------------------------------------------------------------


def test_a_slow_write_gets_one_acknowledgement_of_its_stage_before_its_card_sentence(world, monkeypatch, hold):
    quick(monkeypatch)
    world.config["language"] = "pt-BR"
    published = threading.Event()
    hold(0.3, published.is_set)

    def natural_write(project, text, **fields):
        line_stage.publish("card")
        time.sleep(0.1)
        line_stage.publish("compose")      # the later stage is the one current when the time runs out
        published.set()
        wait_for(world.texts, 10)
        time.sleep(0.7)
        return {"reply": "Card ready.", "resend": None}
    world.fake.natural_write = natural_write
    world.bridge.write_now(world.projects[0], SENDER, "write to the clinic")      # the stand-in has no card to send: the sentence only
    assert acked(world.texts(), "compose", PT, "Card ready."), world.texts()


def test_a_write_that_turns_out_to_be_a_plain_line_is_acknowledged_once(world, monkeypatch, hold):
    quick(monkeypatch)
    working = threading.Event()
    hold(0.3, working.is_set)

    def natural_write(project, text, **fields):
        working.set()
        wait_for(world.texts, 10)      # the write part is the one that is acknowledged
        time.sleep(0.6)
        return {"reply": None}
    world.fake.natural_write = natural_write
    slow_say(world, 0.8, "plan")      # the same line then goes to the job of a plain line, which is slow too
    world.bridge.write_now(world.projects[0], SENDER, "tell me about the shop")
    assert wait_for(lambda: REPLY in world.texts(), 60)
    time.sleep(0.4)
    assert acked(world.texts(), None, None, REPLY), world.texts()
    assert len(HELD) == 1, "the plain line starts no second timer"


def test_a_write_answered_within_the_delay_gets_none(world, monkeypatch, hold):
    quick(monkeypatch, 0.5)
    replied(world, hold, 0.5, "Card ready.")

    def natural_write(project, text, **fields):
        time.sleep(0.8)      # the delay is over while it works, and the held time runs out only after the reply: a handle stopped too late, or a timer that ignores the delay, sends
        return {"reply": "Card ready.", "resend": None}
    world.fake.natural_write = natural_write
    world.bridge.write_now(world.projects[0], SENDER, "write to the clinic")
    assert ended() and world.texts() == ["Card ready."], world.texts()


# --- the helper over a fake send (no subprocess) -----------------------------------------------------------------------------------------------------------


class Sink:
    def __init__(self, fail=False, block=None):
        self.calls, self.fail, self.block = [], fail, block
        self.ended = threading.Event()      # the blocked send is over

    def __call__(self, chat, stage):
        self.calls.append((chat, stage))
        if self.block is not None:
            self.block.wait(10)
            self.ended.set()
        if self.fail:
            raise RuntimeError("boom")


def test_an_unstopped_handle_sends_once_with_the_stage_it_reached_and_a_stopped_one_never_does(hold):      # also a vacuity case
    sink = Sink()
    published, stops = threading.Event(), threading.Event()
    hold(0.1, published.is_set)
    handle = ack.Ack(sink, delay=0.1).begin("1", "hello")
    line_stage.publish("file")
    published.set()
    assert wait_for(lambda: len(sink.calls) == 1, 5)
    time.sleep(0.4)
    assert sink.calls == [("1", "file")]      # once, with the stage published from the thread that began it
    handle.stop()
    stopped = Sink()
    hold(0.3, stops.is_set)      # its time runs out only after the stops below: a stop that works is what keeps it from sending
    early = ack.Ack(stopped, delay=0.3).begin("1", "hello")
    time.sleep(0.05)      # a timer that ignores the delay sends here
    early.stop()
    early.stop()      # idempotent
    stops.set()
    assert ended() and stopped.calls == []


def test_a_line_that_publishes_nothing_is_acknowledged_with_no_stage():
    sink = Sink()
    handle = ack.Ack(sink, delay=0.05).begin("1", "hello")
    assert wait_for(lambda: sink.calls == [("1", None)], 5)
    handle.stop()


def test_stop_does_not_wait_for_a_send_in_flight_and_nothing_starts_after_it(hold):
    release = threading.Event()
    hold.events.append(release)
    sink = Sink(block=release)
    handle = ack.Ack(sink, delay=0.05).begin("1", "hello")
    assert wait_for(lambda: len(sink.calls) == 1, 5)
    handle.stop()
    assert not sink.ended.is_set()      # it did not join the send that is still running
    took = []
    for _ in range(5):      # nor for a bounded time: the quickest of five, so that one pause of the machine says nothing
        blocked = Sink(block=release)
        other = ack.Ack(blocked, delay=0.01).begin("1", "hello")
        assert wait_for(lambda: len(blocked.calls) == 1, 5)
        began = time.monotonic()
        other.stop()
        took.append(time.monotonic() - began)
    assert min(took) < 0.5, took
    release.set()
    assert ended()
    time.sleep(0.3)      # what a stop might have started later
    assert len(sink.calls) == 1


def test_a_failing_send_is_ignored():
    sink = Sink(fail=True)
    handle = ack.Ack(sink, delay=0.05).begin("1", "hello")
    assert wait_for(lambda: len(sink.calls) == 1, 5)
    handle.stop()


def test_wanted_reads_the_line_alone():
    asker = ack.Ack(Sink())
    for line in ("hello", "tell me about the shop", "pesquise a previsao para amanha"):
        assert asker.wanted(line) is True
    for line in ("/ask hello", "  /status", "", "   ", None, "aprovo", "Sim", "yes", "no", "rejeito", "aprovo o 2"):
        assert asker.wanted(line) is False
    threads = threading.active_count()
    ack.Ack(Sink()).begin("1", "/ask x").stop()
    ack.Ack(Sink()).begin("1", "aprovo").stop()
    assert threading.active_count() == threads      # a command and a word start no thread
