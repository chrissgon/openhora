"""What Discord's provider does with a message sent while nobody listened (DISCORD-GAP, issue 1362): the place kept per chat, the look after a fresh
connection, and the `missed` update. Offline: the stand-ins of test_discord.py, no network, no real token, invented ids.

Run: uv run --with pytest==9.1.1 pytest providers/messenger/tests/test_discord_gap.py
"""
from __future__ import annotations

import email.utils
import json
import os
import stat
import sys
import threading
import urllib.parse
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_discord as kit  # noqa: E402

discord, USER, OTHER = kit.discord, kit.USER, "5353535353535353"
NOW = 1_800_000_000      # Discord's clock, in seconds
DAY = 86400
EPOCH = 1_420_070_400_000      # Discord's, in milliseconds (docs.discord.com/developers/reference, Snowflakes)


def at(seconds, n=0):
    """The id Discord gives to what is made `seconds` after NOW."""
    return str((((NOW + seconds) * 1000 - EPOCH) << 22) + n)


def message(seconds, author=USER, content="private words", **more):
    return {"id": at(seconds), "type": 0, "channel_id": "7001", "author": {"id": author}, "content": content, **more}


def bot(seconds):
    return {**message(seconds, author="900", content="a card"), "author": {"id": "900", "bot": True}}


class Dated(kit.Router):
    """The router of test_discord.py, with the header `Date` Discord's front puts on every answer; `history` is what the DM channels hold."""

    def __init__(self, *history, date=NOW):
        super().__init__()
        self.date, self.history = date, list(history)
        self.on("GET", r"^/gateway/bot$", kit.gateway_info())
        self.on("POST", r"^/users/@me/channels$", {"id": "7001"})
        self.on("POST", r"^/channels/7001/messages$", lambda *_: {"id": at(1)})
        self.on("POST", r"/callback$", None)
        self.on("GET", r"^/channels/7001/messages\?", self.page)

    def page(self, request, _):
        asked = dict(urllib.parse.parse_qsl(request.full_url.split("?", 1)[1]))
        assert set(asked) == {"before", "limit"} and 1 <= int(asked["limit"]) <= 100
        found = [m for m in self.history if int(m["id"]) < int(asked["before"])]
        return sorted(found, key=lambda m: -int(m["id"]))[:int(asked["limit"])]

    def open(self, request, timeout=None):
        reply = super().open(request, timeout)
        reply.headers = {} if self.date is None else {"Date": email.utils.formatdate(self.date, usegmt=True)}
        return reply

    @property
    def looks(self):
        return self.calls("GET", r"/messages\?")


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENHORA_STATE_DIR", str(tmp_path / "state"))
    return tmp_path / "state" / "discord" / "places.json"


def keep(state, places):
    state.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    state.parent.parent.chmod(0o700)
    state.write_text(json.dumps(places))


def start(monkeypatch, opener, *frames, more=()):
    """A listener that has connected afresh, with these frames after READY; `more` are the connections after the first."""
    conn = kit.Conn(kit.hello(), kit.ready(), *frames)
    rig = kit.Rig(monkeypatch, kit.Transport(conn, *more), opener)
    kit.wait_for(lambda: rig.sink.events("ready"))
    return rig, conn


def settle(rig):
    """Wait until the look of the last connection is over."""
    kit.wait_for(lambda: rig.listener.looks.unfinished_tasks == 0)


def missed(rig):
    return [e["update"] for e in rig.sink.events("update") if "missed" in e["update"]]


def run(monkeypatch, opener, *frames):
    rig, _ = start(monkeypatch, opener, *frames)
    settle(rig)
    assert rig.end() == 0
    return rig


def test_a_message_sent_while_the_provider_was_off_is_told_of_once_and_never_given(monkeypatch, state):
    keep(state, {USER: ["7001", at(-900)]})
    opener = Dated(message(-900, content="served before"), bot(-800), message(-600), message(-500))
    rig = run(monkeypatch, opener)
    assert missed(rig) == [{"sender": USER, "chat": USER, "private": True, "missed": True}]
    assert "private words" not in "".join(map(json.dumps, rig.sink.lines)) + "".join(rig.logs) + state.read_text()
    assert missed(run(monkeypatch, opener)) == []      # a second start


def test_a_session_that_cannot_be_resumed_is_looked_at_and_one_that_is_resumed_is_not(monkeypatch, state):
    keep(state, {USER: ["7001", at(-900)]})
    opener = Dated()
    resumed = kit.Conn(kit.hello(), {"op": 0, "t": "RESUMED", "s": 3, "d": {}})
    again = kit.Conn(kit.hello(), kit.ready(session="sess-2"))
    rig, conn = start(monkeypatch, opener, more=(resumed, again))
    settle(rig)
    opener.date = NOW + 900
    opener.history.append(message(600))
    conn.push(discord.Closed(None))
    kit.wait_for(lambda: resumed.sent)
    kit.wait_for(lambda: resumed.frames.empty())
    settle(rig)
    assert len(opener.looks) == 1 and missed(rig) == []
    resumed.push({"op": 9, "d": False})
    kit.wait_for(lambda: len(rig.sink.events("ready")) == 2)
    settle(rig)
    assert len(missed(rig)) == 1 and rig.end() == 0


def test_a_first_start_asks_nothing_and_tells_nobody(monkeypatch, state):
    opener = Dated(message(-600))
    assert missed(run(monkeypatch, opener)) == [] and opener.looks == [] and not state.exists()


def test_a_place_is_made_by_a_send_and_moved_by_a_live_message_before_it_is_given(monkeypatch, state):
    rig, conn = start(monkeypatch, Dated())
    conn.push(kit.dm(author=OTHER, mid=at(2)))      # a stranger the bridge never answers is not written down
    kit.wait_for(lambda: len(rig.sink.events("update")) == 1)
    assert not state.exists()
    rig.request(1)
    assert rig.answer(1)["ok"] and json.loads(state.read_text()) == {USER: ["7001", at(1)]}
    assert stat.S_IMODE(state.stat().st_mode) == 0o600 and stat.S_IMODE(state.parent.stat().st_mode) == 0o700
    found, write = [], rig.listener.out.write

    def spy(line):
        other = threading.Thread(target=lambda: found.append((json.loads(state.read_text()), rig.listener.places.lock.acquire(blocking=False))))
        other.start()
        other.join()
        return write(line)
    rig.listener.out.write = spy
    conn.push(kit.dm(mid=at(5)))
    kit.wait_for(lambda: len(rig.sink.events("update")) == 2)
    assert found == [({USER: ["7001", at(5)]}, False)]      # one step for the look: the place and the message
    conn.push(kit.dm(mid=at(4)))      # an older one, given again: the place does not go back
    conn.push(kit.tap())
    kit.wait_for(lambda: len(rig.sink.events("update")) == 4)
    rig.request(2)      # a send does not move a place that exists: it could step over a message nobody saw
    assert rig.answer(2)["ok"] and json.loads(state.read_text()) == {USER: ["7001", at(5)]}
    assert rig.end() == 0


def test_a_live_message_that_came_before_the_first_send_ended_counts_for_the_place(monkeypatch, state):
    rig, conn = start(monkeypatch, Dated())
    conn.push(kit.dm(mid=at(9)))
    kit.wait_for(lambda: rig.sink.events("update"))
    rig.request(1)
    assert rig.answer(1)["ok"] and json.loads(state.read_text()) == {USER: ["7001", at(9)]} and rig.end() == 0


def test_a_person_who_writes_before_the_look_ends_is_not_told(monkeypatch, state):
    keep(state, {USER: ["7001", at(-900)]})
    opener, box = Dated(message(-600)), {}

    def page(request, body):
        kit.wait_for(lambda: "conn" in box)
        box["conn"].push(kit.dm(mid=at(3)))
        kit.wait_for(lambda: box["rig"].sink.events("update"))
        return Dated.page(opener, request, body)
    opener.routes[-1] = (*opener.routes[-1][:2], [page])
    box["rig"], box["conn"] = start(monkeypatch, opener)
    settle(box["rig"])
    assert missed(box["rig"]) == [] and box["rig"].end() == 0


@pytest.mark.parametrize("one", [message(0), message(-600, author="900"), message(-600, type=7), message(-600, content=""), message(-8 * DAY),
                                 message(-600, author=USER, webhook_id="5")])
def test_what_is_not_a_message_of_the_person_in_the_gap_tells_nobody(monkeypatch, state, one):
    """In order: sent while the connection opened (it may be on its way), the bot's own, not a plain message, empty, over seven days old, a webhook's."""
    keep(state, {USER: ["7001", at(-9 * DAY)]})
    assert missed(run(monkeypatch, Dated(one))) == []


def test_a_message_sent_while_the_connection_opened_is_told_of_at_the_next_look(monkeypatch, state):
    keep(state, {USER: ["7001", at(-900)]})
    opener = Dated(message(-600), message(0))
    assert len(missed(run(monkeypatch, opener))) == 1
    opener.date = NOW + 60
    assert len(missed(run(monkeypatch, opener))) == 1


def test_without_the_clock_of_discord_nobody_is_asked_about(monkeypatch, state):
    keep(state, {USER: ["7001", at(-900)]})
    for date in (None, "soon"):
        opener = Dated(message(-600))
        opener.date = None
        if date:
            monkeypatch.setattr(email.utils, "formatdate", lambda *_, **__: date)
            opener.date = NOW
        assert missed(run(monkeypatch, opener)) == [] and opener.looks == []


@pytest.mark.parametrize("status, kept", [(403, False), (404, False), (401, True), (500, True)])
def test_a_refusal_tells_nobody_and_the_channel_of_another_bot_is_dropped_at_the_first_look(monkeypatch, state, status, kept):
    keep(state, {USER: ["7001", at(-900)]})
    opener = Dated(message(-600))
    opener.routes[-1] = (*opener.routes[-1][:2], [lambda *_: kit.http_error(status, {"message": "no", "code": 50001})])
    rig = run(monkeypatch, opener)
    assert missed(rig) == [] and len(opener.looks) == 1
    assert (USER in json.loads(state.read_text())) if kept else not state.exists()


def test_a_send_through_another_channel_starts_the_place_again(monkeypatch, state):
    keep(state, {USER: ["6666", at(-900)]})
    opener = Dated()
    opener.on("GET", r"^/channels/6666/messages", lambda *_: kit.http_error(500))
    rig, _ = start(monkeypatch, opener)
    settle(rig)
    rig.request(1)
    assert rig.answer(1)["ok"] and json.loads(state.read_text()) == {USER: ["7001", at(1)]} and rig.end() == 0


def test_a_rate_limit_is_waited_for_within_one_budget_then_the_look_ends(monkeypatch, state):
    places = {str(n): ["7001", at(-900)] for n in range(5000, 5010)}
    keep(state, places)
    opener = Dated()
    opener.routes[-1] = (*opener.routes[-1][:2], [lambda *_: kit.http_error(429, {"retry_after": 20})])
    rig = run(monkeypatch, opener)
    assert len(opener.looks) == 2 and rig.pauses.count(20) == 1 and missed(rig) == [] and json.loads(state.read_text()) == places


def test_a_look_that_hangs_holds_neither_the_start_nor_a_send(monkeypatch, state):
    keep(state, {USER: ["7001", at(-900)]})
    opener, answered = Dated(message(-600)), []

    def page(request, body):
        kit.wait_for(lambda: answered)
        return Dated.page(opener, request, body)
    opener.routes[-1] = (*opener.routes[-1][:2], [page])
    rig, _ = start(monkeypatch, opener)
    rig.request(1)
    answered.append(rig.answer(1))
    settle(rig)
    assert answered[0]["ok"] and len(missed(rig)) == 1 and rig.end() == 0


def test_a_start_asks_once_per_chat_and_at_most_fifty_chats_are_kept(monkeypatch, state):
    keep(state, {str(5000 + n): ["7001", at(-900, n)] for n in range(70)})
    opener = Dated()
    rig, _ = start(monkeypatch, opener)
    settle(rig)
    assert len(opener.looks) == discord.PLACES_MAX == 50
    rig.request(1)
    assert rig.answer(1)["ok"] and rig.end() == 0
    left = json.loads(state.read_text())
    assert len(left) == 50 and USER in left and "5069" in left and "5019" not in left


def test_a_place_over_ninety_days_old_leaves_after_the_look_that_reads_it(monkeypatch, state):
    keep(state, {USER: ["7001", at(-91 * DAY)], OTHER: ["7001", at(-91 * DAY)], "6000": ["7001", at(-89 * DAY)]})
    rig = run(monkeypatch, Dated(message(-600)))      # USER wrote in the gap; OTHER did not
    assert [u["chat"] for u in missed(rig)] == [USER] and set(json.loads(state.read_text())) == {USER, "6000"}


def test_the_seven_days_are_those_of_the_bridge():
    """A provider does not import runtime/, so the number is held equal here."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "runtime"))
    import messaging_stop
    assert discord.GAP_AGE == messaging_stop.MAX_AGE


def test_a_place_that_cannot_be_saved_is_removed_and_the_live_message_still_comes(monkeypatch, state):
    keep(state, {USER: ["7001", at(-900)]})
    rig, conn = start(monkeypatch, Dated())
    settle(rig)

    def refuse(*_):
        raise OSError(28, "no")
    monkeypatch.setattr(discord.os, "replace", refuse)
    conn.push(kit.dm(mid=at(5)))
    kit.wait_for(lambda: rig.sink.events("update"))
    assert list(state.parent.iterdir()) == [] and rig.end() == 0      # the next start is a first start: nobody is told wrongly
    assert not any(USER in line for line in rig.logs)


@pytest.mark.parametrize("text", ["{", "[]", "null", '{"%s": 5}' % USER, '{"%s": ["7001"]}' % USER, '{"%s": ["../x", "5"]}' % USER, '{"../x": ["7001", "5"]}',
                                  '{"%s": ["7001", 5]}' % USER, "[" * 100000])
def test_a_file_that_is_not_sound_is_a_first_start(monkeypatch, state, text):
    keep(state, {})
    state.write_text(text)
    opener = Dated(message(-600))
    assert missed(run(monkeypatch, opener)) == [] and opener.looks == []


@pytest.mark.parametrize("how", ["open to others", "a link", "the file is a link"])
def test_a_folder_that_is_not_private_is_not_used_and_stops_nothing(monkeypatch, state, tmp_path, how):
    keep(state, {USER: ["7001", at(-900)]})
    if how == "open to others":
        state.parent.chmod(0o755)
    elif how == "a link":
        state.parent.rename(tmp_path / "elsewhere")
        state.parent.symlink_to(tmp_path / "elsewhere")
    else:
        state.rename(tmp_path / "elsewhere.json")
        state.symlink_to(tmp_path / "elsewhere.json")
    opener = Dated(message(-600))
    rig = run(monkeypatch, opener)
    assert missed(rig) == [] and opener.looks == [] and any("places" in line for line in rig.logs)


def test_a_place_older_than_an_answer_of_the_bot_is_not_trusted_by_a_new_process(monkeypatch, state):
    """The bot served the chat elsewhere (another machine, an older checkout, a backup brought back): only what came after its last message was missed."""
    keep(state, {USER: ["7001", at(-3 * DAY)]})
    opener = Dated(message(-2 * DAY), bot(-DAY))
    assert missed(run(monkeypatch, opener)) == []
    opener.history.append(message(-600))
    assert len(missed(run(monkeypatch, opener))) == 1


def test_a_card_that_goes_out_at_the_start_does_not_hide_the_message(monkeypatch, state):
    """Only the bot's messages before the end of the gap say that somebody served the chat."""
    keep(state, {USER: ["7001", at(-900)]})
    opener = Dated(message(-600))

    def page(request, body):      # the card is in the chat before the look is answered, whatever Discord makes of `before`
        opener.history.append(bot(1))
        return [bot(1)] + Dated.page(opener, request, body)
    opener.routes[-1] = (*opener.routes[-1][:2], [page])
    assert len(missed(run(monkeypatch, opener))) == 1


def test_a_process_trusts_its_own_place_when_the_bot_wrote_in_the_gap(monkeypatch, state):
    keep(state, {USER: ["7001", at(-900)]})
    opener = Dated()
    rig, conn = start(monkeypatch, opener, more=(kit.Conn(kit.hello(), kit.ready(session="sess-2")),))
    settle(rig)
    opener.date = NOW + 900
    opener.history += [message(600), bot(700)]      # a job of the bridge ended while only the Gateway was away
    conn.push({"op": 9, "d": False})
    kit.wait_for(lambda: len(rig.sink.events("ready")) == 2)
    settle(rig)
    assert len(missed(rig)) == 1 and rig.end() == 0


def test_an_old_place_is_not_trusted_by_the_second_look_either(monkeypatch, state):
    keep(state, {USER: ["7001", at(-3 * DAY)]})
    opener = Dated(message(-2 * DAY), bot(-DAY))
    rig, conn = start(monkeypatch, opener, more=(kit.Conn(kit.hello(), kit.ready(session="sess-2")),))
    settle(rig)
    opener.date = NOW + 900
    conn.push({"op": 9, "d": False})
    kit.wait_for(lambda: len(rig.sink.events("ready")) == 2)
    settle(rig)
    assert missed(rig) == [] and rig.end() == 0


def test_a_place_made_by_the_first_send_is_trusted_when_the_bot_wrote_in_the_gap(monkeypatch, state):
    opener = Dated()
    rig, conn = start(monkeypatch, opener, more=(kit.Conn(kit.hello(), kit.ready(session="sess-2")),))
    rig.request(1)
    assert rig.answer(1)["ok"]
    opener.date = NOW + 900
    opener.history += [message(600), bot(700)]
    conn.push({"op": 9, "d": False})
    kit.wait_for(lambda: len(rig.sink.events("ready")) == 2)
    settle(rig)
    assert len(missed(rig)) == 1 and rig.end() == 0


def test_a_chat_that_fails_does_not_hide_the_others_and_the_third_failure_ends_the_look(monkeypatch, state):
    keep(state, {str(n): ["6666", at(-n)] for n in range(100, 106)} | {USER: ["7001", at(-900)]})
    opener = Dated(message(-600))
    refused = [kit.http_error(500), kit.http_error(500), []]
    opener.on("GET", r"^/channels/6666/messages", *refused)
    assert len(missed(run(monkeypatch, opener))) == 1
    keep(state, {str(n): ["6666", at(-n)] for n in range(100, 106)} | {USER: ["7001", at(-900)]})
    opener = Dated(message(-600))
    opener.on("GET", r"^/channels/6666/messages", lambda *_: kit.http_error(500))
    assert missed(run(monkeypatch, opener)) == []      # the oldest place is asked about last
    assert len(opener.looks) == 3 and len(json.loads(state.read_text())) == 7
    opener = Dated(message(-600))
    opener.on("GET", r"^/channels/6666/messages", [])
    assert len(missed(run(monkeypatch, opener))) == 1 and len(opener.looks) == 7      # what was not asked about is, on the next fresh connection


@pytest.mark.parametrize("body", [{}, {"message": "blocked"}])
def test_a_refusal_that_is_not_an_answer_of_discord_keeps_the_place(monkeypatch, state, body):
    keep(state, {USER: ["7001", at(-900)]})
    opener = Dated()
    opener.routes[-1] = (*opener.routes[-1][:2], [lambda *_: kit.http_error(403, body)])
    run(monkeypatch, opener)
    assert USER in json.loads(state.read_text())


def test_a_mark_that_did_not_reach_the_bridge_leaves_the_place(monkeypatch, state):
    keep(state, {USER: ["7001", at(-900)]})
    write = kit.Sink.write

    def broken(self, data):
        if b"missed" in data:
            raise BrokenPipeError()
        write(self, data)
    monkeypatch.setattr(kit.Sink, "write", broken)
    opener = Dated(message(-600))
    run(monkeypatch, opener)
    monkeypatch.setattr(kit.Sink, "write", write)
    assert len(missed(run(monkeypatch, opener))) == 1


def test_a_look_a_newer_connection_replaced_is_left_out_and_the_mark_comes_after_ready(monkeypatch, state):
    keep(state, {USER: ["7001", at(-900)]})
    rig, _ = start(monkeypatch, Dated(message(-600)))
    settle(rig)
    assert [e["event"] for e in rig.sink.lines] == ["ready", "update"]
    asked = []
    rig.listener.look = asked.append
    with rig.listener.looks.mutex:      # three connections at once, as when a network comes and goes
        rig.listener.looks.queue.extend([1, 2, 3])
        rig.listener.looks.unfinished_tasks += 3
        rig.listener.looks.not_empty.notify()
    settle(rig)
    assert asked == [3] and rig.end() == 0
