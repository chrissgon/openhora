"""A message that comes while the messaging bridge stops is told of, never served (LISTEN-STOP; runtime/messaging_stop.py). Two layers: whole processes (the bridge of
runtime/tests/fixtures/messaging_stop_driver.py over the mailbox stand-in, stopped by a signal), and the bridge in this process. Offline, no model, invented ids.
Every wait is on a condition with a bound; every process a test starts is gone at its end.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging_stop.py
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import threading
import types
from collections import deque

import pytest

import standin_tree as st
from test_messaging import decision, wait_for
from test_messaging_listen import alive

sys.path.insert(0, str(st.RUNTIME / "tests" / "fixtures"))
import messaging_stop_driver as driver  # noqa: E402

ledgers = st.load("messaging_ledger")
providers = st.load("messaging_provider")
stop_module = st.load("messaging_stop")
phrases = st.load("phrases")
shell_kit = st.load("shell_kit")

SENDER = driver.SENDER
OTHER, GROUPED, STRANGER = "720461975288", "610461975299", "999888777666"
STOPPED = phrases.en("QUEUE_STOPPED")
WAIT = 30
NOW = 1_800_000_000.0


def update(text="hello there", sender=SENDER, **more):
    return {"sender": sender, "chat": sender, "private": True, "text": text, "action": None, "action_ref": None, "reply_to": None, "forwarded": False, **more}


# --- whole processes ----------------------------------------------------------------------------------------------------


def lines(path):
    return [json.loads(x) for x in path.read_text().splitlines()] if path.is_file() else []


class Processes:
    def __init__(self, base):
        for folder in ("bench/providers/messenger", "shop", "data", "standin/box"):
            (base / folder).mkdir(parents=True)
        (base / "state").mkdir(mode=0o700)
        shutil.copy(st.REPO / "providers" / "resolve.py", base / "bench" / "providers" / "resolve.py")
        shutil.copy(st.RUNTIME / "tests" / "fixtures" / "messenger_mailbox_standin.py", base / "bench" / "providers" / "messenger" / "standin.py")
        self.base, self.number, self.proc, self.pids = base, 0, None, set()
        self.env = dict(os.environ, STANDIN_DIR=str(base / "standin"), OPENHORA_STATE_DIR=str(base / "state"))
        self.untold = base / "state" / "messaging-chirp-untold.json"

    def wait(self, condition, what):
        assert wait_for(condition, WAIT), f"{what}\n{self.errors()}"

    def errors(self):
        return (self.base / "err").read_text() if (self.base / "err").is_file() else ""

    def start(self):
        (self.base / "standin" / "pid").unlink(missing_ok=True)
        (self.base / "standin" / "ended").unlink(missing_ok=True)
        with open(self.base / "err", "a") as err:
            self.proc = subprocess.Popen([sys.executable, str(st.RUNTIME / "tests" / "fixtures" / "messaging_stop_driver.py"), str(self.base)],
                                         env=self.env, stderr=err, stdout=subprocess.DEVNULL)
        self.wait(lambda: (self.base / "standin" / "pid").is_file(), "the provider did not start")
        self.pids.add(int((self.base / "standin" / "pid").read_text()))

    def drop(self, text):
        self.number += 1
        name = self.base / "standin" / "box" / f"{self.number:03d}.json"
        name.with_suffix(".part").write_text(json.dumps(update(text, update_id=f"u{self.number}")))
        os.replace(name.with_suffix(".part"), name)

    def said(self, key="start"):
        return [x[key] for x in lines(self.base / "said.jsonl") if key in x]

    def texts(self):
        return [x["message"]["text"] for x in lines(self.base / "standin" / "sent.jsonl")]

    def place(self):
        found = self.base / "standin" / "place"
        return json.loads(found.read_text()) if found.is_file() else ""

    def flag(self, name, on=True):
        if on:
            (self.base / name).write_text("")
        else:
            (self.base / name).unlink(missing_ok=True)

    def terminate(self):
        self.proc.send_signal(signal.SIGTERM)
        self.wait(lambda: lines(self.base / "stops.jsonl"), "the runs were not stopped")

    def exit(self):
        assert self.proc.wait(WAIT) == 0, self.errors()
        (self.base / "stops.jsonl").unlink(missing_ok=True)

    def stop(self):
        self.terminate()
        self.exit()

    def kill(self):
        self.proc.kill()
        self.proc.wait(WAIT)

    def finish(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(WAIT)
        for pid in self.pids:      # the provider ends when the bridge's pipe closes
            if not wait_for(lambda pid=pid: not alive(pid), 10):
                os.kill(pid, signal.SIGKILL)
                raise AssertionError(f"process {pid} is still alive")


@pytest.fixture
def procs(tmp_path):
    found = Processes(tmp_path)
    yield found
    found.finish()


def test_messages_given_during_the_stop_are_told_of_once_at_the_next_start_and_never_served(procs):
    procs.start()
    procs.drop("slow work")
    procs.wait(lambda: "slow work" in procs.said(), "the first line did not start")
    procs.terminate()
    procs.drop("one")
    procs.drop("two")
    procs.wait(lambda: procs.place() == "003.json", "the provider did not hand them over")
    procs.flag("release")
    procs.exit()
    assert stat.S_IMODE(procs.untold.stat().st_mode) == 0o600 and list(json.loads(procs.untold.read_text())) == [SENDER]
    procs.start()
    procs.wait(lambda: STOPPED in procs.texts() and not procs.untold.exists(), "the sender was not told")
    procs.stop()
    procs.start()
    procs.drop("after restart")
    procs.wait(lambda: "after restart" in procs.said("end"), "the bridge does not serve")
    procs.stop()
    assert procs.said() == ["slow work", "after restart"] and procs.texts().count(STOPPED) == 1


def test_what_the_provider_writes_while_it_closes_is_told_at_the_next_start(procs):
    (procs.base / "standin" / "script.json").write_text(json.dumps({"linger": 1.5}))
    procs.start()
    procs.drop("slow work")
    procs.wait(lambda: "slow work" in procs.said(), "the first line did not start")
    procs.terminate()
    procs.flag("release")
    procs.wait(lambda: "slow work" in procs.said("end") and (procs.base / "standin" / "ended").exists(), "the provider was not closed")
    procs.drop("at the very end")
    procs.exit()
    assert list(json.loads(procs.untold.read_text())) == [SENDER]
    procs.start()
    procs.wait(lambda: STOPPED in procs.texts() and not procs.untold.exists(), "the sender was not told")
    procs.stop()
    assert procs.said() == ["slow work"]


# --- the bridge in this process -------------------------------------------------------------------------------------------


class Session:
    def __init__(self):
        self.inbox, self.inbox_cv, self.generation = deque(), threading.Condition(), 1


class Chat:
    """A messenger in memory: what was sent, and a switch that makes sends fail."""

    def __init__(self, listen=True):
        self.session, self.sent, self.fail = Session() if listen else None, [], False

    def capabilities(self):
        return {"max_text": 4096, "buttons": True, "max_buttons": 6, "max_button_label": 40, "lists": False, "max_list_rows": 0, "url_buttons": True,
                "reply_context": True, "documents": False, **{k: kind() for k, kind in providers.OPTIONAL_KEYS.items()}}

    def send(self, chat, message):
        if self.fail:
            raise providers.MessengerError("failed", "no")
        self.sent.append((chat, message["text"]))
        return providers.Sent(f"m{len(self.sent)}")

    def ack(self, ref):
        pass


class World:
    def __init__(self, tmp_path):
        self.base, self.now, self.log = tmp_path, NOW, []
        self.ops, self.chat = driver.Ops(platform="chirp", data=str(tmp_path / "data")), Chat()
        (tmp_path / "shop").mkdir()
        (tmp_path / "state").mkdir(mode=0o700)
        self.projects = [{"id": shell_kit.project_id(str(tmp_path / "shop")), "name": "shop", "path": str(tmp_path / "shop"), "data_dir": str(tmp_path / "data")}]
        self.file = tmp_path / "state" / "messaging-chirp-untold.json"

    def start(self):
        return stop_module.StopBridge(self.ops, self.projects, self.chat, ledgers.Ledger(str(self.base / "data"), "chirp"), "chirp", self.log.append,
                                      state_dir=str(self.base / "state"), wall=lambda: self.now)

    def stop_with(self, *updates):
        """A whole stop with these messages in the inbox; its bridge."""
        made = self.start()
        made.stopping.set()
        made.close_queue()
        self.chat.session.inbox.extend(updates)
        made.finish()
        self.chat.session.inbox.clear()
        return made

    def left(self):
        return json.loads(self.file.read_text()) if self.file.exists() else {}


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


@pytest.mark.parametrize("one", [{"text": "/approve 1"}, {"text": "yes"}, {"text": "/project shop"}, {"text": None, "action": "1:approve"}, {"text": "do it"}])
def test_nothing_that_comes_during_a_stop_is_handled(world, one):
    world.ops.items[1] = decision("plan", 1)
    world.stop_with(update(**one))
    later = world.start()
    later.tick()
    assert world.ops.calls == [] and later.chosen == {} and [t for _, t in world.chat.sent].count(STOPPED) == 1


def test_one_sentence_covers_all_that_was_left_and_goes_only_to_listed_senders_in_their_own_chat(world):
    world.ops.senders = [SENDER, OTHER, GROUPED]
    world.stop_with(update("private words"), update("b"), update("c", OTHER), update("d", STRANGER), update("e", GROUPED, chat="group-1"))
    assert world.left() == {SENDER: NOW, OTHER: NOW} and stat.S_IMODE(world.file.stat().st_mode) == 0o600
    target = world.start()
    target.tick()
    target.tick()
    assert sorted(world.chat.sent) == sorted([(SENDER, STOPPED), (OTHER, STOPPED)]) and not world.file.exists()
    assert not any(word in line for line in world.log for word in ("words", SENDER, OTHER, STRANGER))


def test_a_chat_that_cannot_be_told_is_tried_again(world):
    world.stop_with(update())
    target, world.chat.fail = world.start(), True
    target.tick()
    assert world.left() == {SENDER: NOW}
    world.chat.fail = False
    target.tick()
    assert world.chat.sent == []      # an hour apart: a send that counts as failed may have gone out
    world.now += stop_module.RETRY
    target.tick()
    assert world.chat.sent == [(SENDER, STOPPED)] and not world.file.exists()


@pytest.mark.parametrize("fails", [False, True])
def test_a_person_who_writes_first_is_told_before_the_new_message_is_handled_or_not_at_all(world, fails):
    world.stop_with(update("old"))
    target, world.chat.fail = world.start(), fails
    target.handle(update("/help"))
    world.chat.fail = False
    target.tick()
    texts = [t for _, t in world.chat.sent]
    assert (texts == [] if fails else texts[0] == STOPPED and texts.count(STOPPED) == 1 and len(texts) == 2) and not world.file.exists()


def test_a_waiting_line_whose_chat_could_not_be_told_of_the_stop_is_told_at_the_next_start(world):
    for fail, left in ((True, {SENDER: NOW}), (False, {})):
        world.chat.fail = fail
        target = world.start()
        assert target.keep(world.projects[0], SENDER, "a private line")
        target.stopping.set()
        target.close_queue()
        target.finish()
        assert world.left() == left
        world.chat.fail = False
    assert world.chat.sent == [(SENDER, STOPPED)]


@pytest.mark.parametrize("fail", [True, False])
@pytest.mark.parametrize("place", ["read by the interpreter", "kept, and it is being started"])
def test_a_line_the_stop_meets_on_its_way_is_told_of_now_or_at_the_next_start(world, monkeypatch, place, fail):
    target, project = world.start(), world.projects[0]

    def say(folder, text=None, **more):      # the stop begins while the operation reads the line
        world.ops.calls.append(("say", text))
        target.stopping.set()
        return {"to_agent": {"pass": 1}}
    monkeypatch.setattr(world.ops, "say", say)
    monkeypatch.setattr(world.ops, "reads_words", lambda *_: True, raising=False)
    world.chat.fail = fail
    if place == "read by the interpreter":
        target.say(project, SENDER, "a private line")
    else:
        assert target.keep(project, SENDER, "a private line")
        target.stopping.set()
        target.drain()
    assert target.end_runs(wait=WAIT) == 0
    target.finish()
    assert len(world.ops.calls) == (1 if place == "read by the interpreter" else 0) and not target.waiting
    assert world.left() == ({SENDER: NOW} if fail else {}) and world.chat.sent == ([] if fail else [(SENDER, STOPPED)])
    world.chat.fail = False
    world.start().tick()
    assert world.chat.sent == [(SENDER, STOPPED)] and not world.file.exists()


def test_neither_a_failed_read_nor_a_log_that_is_gone_ends_the_stop(world, monkeypatch):
    def gone(_):
        raise BrokenPipeError()
    world.log = type("Gone", (), {"append": staticmethod(gone)})
    world.stop_with(update())
    assert world.left() == {SENDER: NOW}
    monkeypatch.setattr(stop_module.StopBridge, "settings", lambda *_: 1 / 0)
    world.file.unlink()
    world.stop_with(update())
    assert world.left() == {}


def test_the_configuration_is_read_once_however_many_strangers_wrote(world, monkeypatch):
    reads, settings = [], stop_module.StopBridge.settings
    monkeypatch.setattr(stop_module.StopBridge, "settings", lambda self, project: reads.append(1) or settings(self, project))
    world.stop_with(update(), *(update("x", str(n)) for n in range(1000)))
    assert len(reads) == 1 and world.left() == {SENDER: NOW}


def test_a_project_accepted_after_the_start_is_told_before_its_first_card(world, monkeypatch):
    world.file.write_text(json.dumps({SENDER: NOW}))
    world.ops.items[1], config = decision("plan", 1), world.ops.config
    target = world.start()
    monkeypatch.setattr(world.ops, "config", lambda project: dict(config(project), accepted=False))
    target.tick()
    assert world.chat.sent == [] and world.left() == {SENDER: NOW}
    monkeypatch.setattr(world.ops, "config", config)
    target.tick()
    assert len(world.chat.sent) == 2 and world.chat.sent[0] == (SENDER, STOPPED)


def test_the_stop_of_the_session_waits_for_what_the_reader_still_reads():
    session = providers.ListenSession(None, "chirp", None, None)

    def read():      # the last line is still on its way when the provider has exited
        session.closing.wait(WAIT)
        threading.Event().wait(0.3)
        session.inbox.append(update())
    reader = threading.Thread(target=read, name="listen-read_loop", daemon=True)
    reader.start()
    session.run = types.SimpleNamespace(exited=True, threads=[reader])
    session.close()
    assert len(session.inbox) == 1


def test_the_sentence_goes_out_before_the_first_card(world):
    world.file.write_text(json.dumps({SENDER: NOW}))
    world.ops.items[1] = decision("plan", 1)
    world.start().tick()
    assert len(world.chat.sent) == 2 and world.chat.sent[0] == (SENDER, STOPPED)


def test_a_chat_no_project_lists_is_not_told_and_leaves_the_file_after_seven_days(world):
    world.file.write_text(json.dumps({STRANGER: NOW}))
    target = world.start()
    target.tick()
    assert world.left() == {STRANGER: NOW}
    world.now += stop_module.MAX_AGE + 1
    target.tick()
    assert world.chat.sent == [] and not world.file.exists()


@pytest.mark.parametrize("text", ["{", "[]", "null", '{"%s": "x"}' % SENDER, '{"%s": 1e999}' % SENDER, '{"%s": 5}' % SENDER, '{"%s": NaN}' % SENDER, "[" * 100000])
def test_a_file_that_is_not_sound_tells_nobody_and_stops_nothing(world, text):
    world.file.write_text(text)
    world.start().tick()
    assert world.chat.sent == []


def test_a_link_in_place_of_the_file_is_not_followed(world):
    (world.base / "elsewhere").write_text(json.dumps({SENDER: NOW}))
    world.file.symlink_to(world.base / "elsewhere")
    target = world.start()
    assert target.untold == {}
    target.untold[SENDER] = NOW
    target.save_untold()
    assert not world.file.is_symlink() and (world.base / "elsewhere").exists()


def test_the_file_is_bounded_and_keeps_the_newest(world, monkeypatch):
    monkeypatch.setattr(stop_module, "MAX_CHATS", 2)
    target = world.start()
    target.untold = {"a": 1.0, "b": 3.0, "c": 2.0}
    target.save_untold()
    assert world.left() == {"b": 3.0, "c": 2.0}


def test_a_disk_that_refuses_the_file_ends_the_stop_as_ever(world, monkeypatch):
    def refuse(*_):
        raise OSError(28, "no")
    monkeypatch.setattr(stop_module.os, "replace", refuse)
    world.stop_with(update())
    assert list((world.base / "state").iterdir()) == [] and any("could not be written" in line for line in world.log)


@pytest.mark.parametrize("end", ["a crash", "a stop, the disk still full"])
def test_a_list_that_cannot_be_written_again_does_not_tell_a_person_who_was_served(world, monkeypatch, end):
    world.ops.senders, served = [SENDER, OTHER], []
    world.stop_with(update("old"), update("b", OTHER))
    target = world.start()
    monkeypatch.setattr(stop_module.bridge.Bridge, "handle", lambda _, given: served.append(given["text"]))
    with monkeypatch.context() as full:
        full.setattr(stop_module.os, "replace", lambda *_: (_ for _ in ()).throw(OSError(28, "no")))
        target.handle(update("old, sent again"))
        if end != "a crash":
            target.finish()
    world.start().tick()
    assert served == ["old, sent again"] and world.chat.sent.count((SENDER, STOPPED)) == 1


def test_a_provider_that_is_polled_is_left_alone(world):
    world.chat = Chat(listen=False)
    target = world.start()
    target.close_queue()
    target.finish()
    assert world.chat.sent == [] and not world.file.exists()


# --- a message sent while nobody listened (DISCORD-GAP): the provider marks it, with no word of it ----------------------------------------------


def gap(sender=SENDER, **more):
    return providers.valid_update({**update(None, sender), "missed": True, **more})


def test_a_missed_message_is_told_of_once_and_nothing_is_served(world):
    target = world.start()
    target.handle(gap())
    target.tick()
    assert world.chat.sent == [(SENDER, STOPPED)] and world.ops.calls == [] and not world.file.exists()


@pytest.mark.parametrize("first", ["the tick", "the missed message"])
def test_a_chat_left_by_the_stop_that_also_wrote_in_the_gap_is_told_once(world, first):
    world.stop_with(update("old"))
    target = world.start()
    for step in (target.tick, lambda: target.handle(gap()))[::1 if first == "the tick" else -1]:
        step()
    assert world.chat.sent == [(SENDER, STOPPED)] and not world.file.exists()


def test_a_first_tick_however_long_does_not_make_the_sentence_come_twice(world):
    world.stop_with(update("old"))
    target = world.start()
    target.tick()
    world.now += 600
    target.handle(gap())
    assert world.chat.sent == [(SENDER, STOPPED)]
    world.chat.session.generation += 1      # another gap of the same process is told of
    target.handle(gap())
    assert world.chat.sent == [(SENDER, STOPPED)] * 2


@pytest.mark.parametrize("behind, told", [(update("again"), 0), (update(None, action="1:approve"), 1), (update("x", OTHER), 1), (gap(), 1)])
def test_a_missed_message_with_a_newer_line_of_the_person_behind_it_is_not_told(world, behind, told):
    target = world.start()
    world.chat.session.inbox.append(behind)
    target.handle(gap())
    assert world.chat.sent == [(SENDER, STOPPED)] * told


def test_a_chat_that_could_not_be_told_just_now_waits_its_hour_with_a_missed_message_too(world):
    world.stop_with(update("old"))
    target, world.chat.fail = world.start(), True
    target.tick()
    world.chat.fail = False
    target.handle(gap())
    assert world.chat.sent == [] and world.left() == {SENDER: NOW}
    world.now += stop_module.RETRY
    target.tick()
    assert world.chat.sent == [(SENDER, STOPPED)]


def test_a_missed_message_that_cannot_be_told_is_kept_and_tried_an_hour_later(world):
    target, world.chat.fail = world.start(), True
    target.handle(gap())
    assert world.left() == {SENDER: NOW}
    world.chat.fail = False
    target.tick()
    assert world.chat.sent == []
    world.now += stop_module.RETRY
    target.tick()
    assert world.chat.sent == [(SENDER, STOPPED)] and not world.file.exists()


def test_a_missed_message_of_a_stranger_or_of_a_group_tells_nobody(world):
    target = world.start()
    target.handle(gap(STRANGER))
    target.handle(gap(chat="group-1"))
    target.handle(gap(STRANGER, chat=SENDER))
    assert world.chat.sent == [] and target.untold == {} and not world.file.exists()


def test_a_missed_message_left_when_the_bridge_stops_is_told_at_the_next_start(world):
    world.stop_with(gap())
    assert world.left() == {SENDER: NOW}


def test_a_missed_message_left_at_a_stop_is_not_told_again_when_the_sentence_was_said_on_that_connection(world):
    world.stop_with(update("old"))
    target = world.start()
    target.tick()
    world.chat.session.inbox.append(gap())
    target.finish()
    assert world.chat.sent == [(SENDER, STOPPED)] and world.left() == {}


@pytest.mark.parametrize("more", [{"text": "yes"}, {"text": ""}, {"action": "1:approve"}, {"attachments": [{"ref": "a"}]}])
def test_an_update_that_is_marked_missed_and_carries_something_is_dropped(more):
    assert gap(**more) is None


@pytest.mark.parametrize("mark", [False, None, 1, "true", [True]])
def test_only_true_marks_a_missed_message(mark):
    found = providers.valid_update({**update("hello"), "missed": mark})
    assert "missed" not in found and found["text"] == "hello"


def test_a_bridge_that_does_not_know_the_mark_does_nothing_with_it(world):
    plain = st.load("messaging_bridge").Bridge(world.ops, world.projects, world.chat, ledgers.Ledger(str(world.base / "data"), "chirp"), "chirp", world.log.append)
    plain.handle(gap())
    plain.handle(gap(STRANGER))
    assert world.chat.sent == [] and world.ops.calls == []
