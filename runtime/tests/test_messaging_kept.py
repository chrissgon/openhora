"""A stop of the messaging bridge loses no message and runs none twice (LISTEN-STOP; runtime/messaging_kept.py). Two layers: whole processes (the bridge of
runtime/tests/fixtures/messaging_kept_driver.py over the mailbox stand-in, stopped and killed), and the store and the bridge in this process. Offline, no model,
invented ids. Every wait is on a condition with a bound; every process a test starts is gone at its end.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging_kept.py
"""
from __future__ import annotations

import datetime
import errno
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import threading

import pytest

import standin_tree as st
from test_messaging import decision, wait_for
from test_messaging_listen import alive

sys.path.insert(0, str(st.RUNTIME / "tests" / "fixtures"))
import messaging_kept_driver as driver  # noqa: E402

bridge = st.load("messaging_bridge")
ledgers = st.load("messaging_ledger")
providers = st.load("messaging_provider")
kept_module = st.load("messaging_kept")
phrases = st.load("phrases")
shell_kit = st.load("shell_kit")

SENDER = driver.SENDER
STRANGER = "999888777666"
UNSURE, DEAD = phrases.en("KEPT_UNSURE"), phrases.en("QUEUE_DEAD_LINE")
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
        self.kept = base / "state" / "messaging-chirp-kept"

    def wait(self, condition, what):
        assert wait_for(condition, WAIT), f"{what}\n{self.errors()}"

    def errors(self):
        return (self.base / "err").read_text() if (self.base / "err").is_file() else ""

    def start(self):
        (self.base / "standin" / "pid").unlink(missing_ok=True)
        with open(self.base / "err", "a") as err:
            self.proc = subprocess.Popen([sys.executable, str(st.RUNTIME / "tests" / "fixtures" / "messaging_kept_driver.py"), str(self.base)],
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

    def files(self, suffix):
        return len(list(self.kept.glob("*." + suffix)))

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


def test_a_message_given_during_the_stop_is_answered_at_the_next_start_and_a_running_one_is_not_run_again(procs):
    procs.start()
    procs.drop("slow work")
    procs.wait(lambda: "slow work" in procs.said(), "the first line did not start")
    procs.terminate()
    procs.drop("sent while stopping")
    procs.wait(lambda: procs.files("new") == 1, "the update given during the stop was not kept")
    procs.flag("release")
    procs.exit()
    procs.start()
    procs.drop("after restart")
    procs.wait(lambda: "after restart" in procs.said("end") and "sent while stopping" in procs.said("end") and not any(procs.kept.glob("*.[nb]*")), "not served")
    procs.stop()
    assert sorted(procs.said()) == ["after restart", "sent while stopping", "slow work"]
    assert UNSURE not in procs.texts() and DEAD not in procs.texts()


def test_a_line_waiting_at_the_stop_is_told_once_and_two_stops_in_a_row_tell_nothing_more(procs):
    procs.start()
    procs.drop("slow work")
    procs.wait(lambda: "slow work" in procs.said(), "the first line did not start")
    procs.drop("second")
    procs.wait(lambda: phrases.en("QUEUED") in procs.texts(), "the second line was not queued")
    procs.terminate()
    procs.wait(lambda: phrases.en("QUEUE_STOPPED") in procs.texts(), "the waiting chat was not told")
    procs.flag("release")
    procs.exit()
    for _ in range(2):
        procs.start()
        procs.stop()
    procs.start()
    procs.drop("third")
    procs.wait(lambda: "third" in procs.said("end"), "the bridge does not serve")
    procs.stop()
    assert sorted(procs.said()) == ["slow work", "third"]
    assert procs.texts().count(phrases.en("QUEUE_STOPPED")) == 1 and UNSURE not in procs.texts() and not list(procs.kept.glob("*.[nb]*"))


def test_a_kill_tells_once_of_what_was_begun_and_serves_what_was_not(procs):
    procs.start()
    procs.drop("slow work")
    procs.wait(lambda: "slow work" in procs.said(), "the first line did not start")
    procs.drop("second")
    procs.wait(lambda: phrases.en("QUEUED") in procs.texts(), "the second line was not queued")
    procs.flag("block")
    procs.drop("/pending")
    procs.wait(lambda: (procs.base / "blocked.jsonl").is_file(), "the main thread is not held")
    procs.drop("fourth")
    procs.wait(lambda: procs.files("new") == 1 and procs.files("begun") == 3, "three begun and one kept expected")
    procs.kill()
    procs.flag("block", False)
    procs.flag("release")
    for _ in range(2):
        procs.start()
        procs.wait(lambda: "fourth" in procs.said("end") and not any(procs.kept.glob("*.[nb]*")), "not served")
        procs.stop()
    assert sorted(procs.said()) == ["fourth", "slow work"]
    assert procs.texts().count(UNSURE) == 1 and DEAD not in procs.texts()


def test_a_kill_and_a_stop_during_the_replay_keep_the_rest_and_an_update_given_again_is_not_run_again(procs):
    store = kept_module.Kept(str(procs.base / "state"), "chirp", print)
    for n, text in enumerate(("/pending", "slow work", "last")):
        store.add(update(text), f"k{n}")
    procs.flag("block")
    procs.start()
    procs.wait(lambda: (procs.base / "blocked.jsonl").is_file(), "the replay did not reach /pending")
    procs.kill()
    procs.flag("block", False)
    procs.start()      # "/pending" was begun: told; "slow work" starts its job, "last" waits for the project
    procs.wait(lambda: "slow work" in procs.said() and phrases.en("QUEUED") in procs.texts(), "the replay did not go on")
    procs.terminate()
    procs.flag("release")
    procs.exit()
    procs.drop("given twice")
    (procs.base / "standin" / "script.json").write_text(json.dumps({"again": ["001.json"]}))
    for _ in range(2):
        procs.start()
        procs.wait(lambda: "given twice" in procs.said("end") and not any(procs.kept.glob("*.[nb]*")), "not served")
        procs.stop()
    assert sorted(procs.said()) == ["given twice", "slow work"]
    assert procs.texts().count(UNSURE) == 1


# --- in this process ------------------------------------------------------------------------------------------------------


class Chat:
    """A messenger in memory: what was sent, a switch that makes sends fail, and the batch a `receive` returns."""
    session = None

    def __init__(self):
        self.sent, self.fail, self.batch, self.acked = [], False, {"updates": [], "next_offset": 0}, []

    def capabilities(self):
        return {"max_text": 4096, "buttons": True, "max_buttons": 6, "max_button_label": 40, "lists": False, "max_list_rows": 0, "url_buttons": True,
                "reply_context": True, "documents": False, **{k: kind() for k, kind in providers.OPTIONAL_KEYS.items()}}

    def send(self, chat, message):
        if self.fail:
            raise providers.MessengerError("failed", "no")
        self.sent.append((chat, message))
        return providers.Sent(f"m{len(self.sent)}")

    def ack(self, ref):
        self.acked.append(ref)

    def receive(self, offset, timeout):
        return self.batch

    def texts(self):
        return [m["text"] for _, m in self.sent]


class World:
    def __init__(self, tmp_path):
        self.base, self.now, self.log, self.made = tmp_path, NOW, [], []
        self.ops, self.chat = driver.Ops(platform="telegram", data=str(tmp_path / "data")), Chat()
        project = tmp_path / "northwind-shop"
        project.mkdir()
        (tmp_path / "state").mkdir(mode=0o700)
        self.projects = [{"id": shell_kit.project_id(str(project)), "name": "northwind-shop", "path": str(project), "data_dir": str(tmp_path / "data")}]
        self.folder = tmp_path / "state" / "messaging-telegram-kept"

    def store(self):
        return kept_module.Kept(str(self.base / "state"), "telegram", self.log.append, clock=lambda: self.now)

    def start(self):
        """A new bridge over the state on disk, as a start of the process has it."""
        kept = self.store()
        made = kept_module.KeptBridge(self.ops, self.projects, self.chat, ledgers.Ledger(str(self.base / "data"), "telegram"), "telegram", self.log.append,
                                      kept=kept, clock=lambda: datetime.datetime.fromtimestamp(self.now, datetime.timezone.utc).isoformat())
        self.made.append(made)
        return made

    def files(self):
        return sorted(p.name.split(".")[1] for p in self.folder.glob("[0-9]*"))

    def give(self, target, text="hello there", uid="u1", **more):
        """One live update: kept, then handled."""
        entry = target.kept.add(update(text, **more), uid)
        target.handle_safely(providers.Update(update(text, **more), entry))

    def jobs(self, target):
        for thread in list(target.threads):
            thread.join(WAIT)
            assert not thread.is_alive()


@pytest.fixture
def world(tmp_path):
    found = World(tmp_path)
    yield found
    for made in found.made:
        made.stopping.set()
        found.jobs(made)


def test_the_states_of_a_kept_update_and_the_modes_of_its_files(world):
    store = world.store()
    entry = store.add(update(), "u1")
    assert world.files() == ["new"]
    assert stat.S_IMODE(world.folder.stat().st_mode) == 0o700 and all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in world.folder.iterdir())
    assert store.begin(entry) and world.files() == ["begun"]
    again = world.store()
    assert [e.begun for e in again.left] == [True]
    again.done(again.left[0])
    assert world.files() == [] and json.loads((world.folder / "served.json").read_text()) == [entry.digest]
    assert world.store().add(update(), "u1") == providers.DUPLICATE


def test_a_disk_that_refuses_the_write_leaves_no_file_and_the_update_is_handled_from_memory(world, monkeypatch):
    target = world.start()

    def full(*_a):
        raise OSError(errno.ENOSPC, "no space")
    for name in ("rename", "fsync"):
        with monkeypatch.context() as patched:
            patched.setattr(kept_module.os, name, full)
            assert target.kept.add(update(), "u1") == providers.FAILED and target.kept.add(update(), "u2") == providers.FAILED
        assert [p.name for p in world.folder.iterdir()] == ["chosen.json"]
    assert sum("could not be kept" in line for line in world.log) == 1, "one line for a burst"
    target.handle_safely(providers.Update(update("plain"), None))
    world.jobs(target)
    assert world.ops.calls == [("say", "plain")]


def test_a_dir_fsync_that_fails_after_the_rename_leaves_no_new_file_behind(world, monkeypatch):
    store = world.store()
    real = os.fsync
    with monkeypatch.context() as patched:
        patched.setattr(kept_module.os, "fsync", lambda fd: (_ for _ in ()).throw(OSError(errno.EIO, "x")) if stat.S_ISDIR(os.fstat(fd).st_mode) else real(fd))
        assert store.add(update(), "u1") == providers.FAILED
    assert world.files() == []


def test_begin_that_cannot_rename_removes_the_file_and_when_it_cannot_either_the_update_is_not_handled(world, monkeypatch):
    target = world.start()

    def refuse(*_a):
        raise OSError(errno.EPERM, "no")
    entry = target.kept.add(update("one"), "u1")
    with monkeypatch.context() as patched:
        patched.setattr(kept_module.os, "rename", refuse)
        assert target.kept.begin(entry)
    assert world.files() == []
    entry = target.kept.add(update("two"), "u2")
    with monkeypatch.context() as patched:
        patched.setattr(kept_module.os, "rename", refuse)
        patched.setattr(kept_module.os, "unlink", refuse)
        target.handle_safely(providers.Update(update("two"), entry))
    world.jobs(target)
    assert world.ops.calls == [] and world.files() == ["new"]


def test_done_without_served_json_still_removes_the_entry_and_refuses_it_again(world, monkeypatch):
    store = world.store()
    entry = store.add(update(), "u1")
    store.begin(entry)
    rename = os.rename

    def refuse(source, target):
        if str(target).endswith("served.json"):
            raise OSError(errno.ENOSPC, "no")
        rename(source, target)
    with monkeypatch.context() as patched:
        patched.setattr(kept_module.os, "rename", refuse)
        store.done(entry)
    assert list(world.folder.iterdir()) == [] and store.add(update(), "u1") == providers.DUPLICATE


def test_a_begun_entry_that_was_served_is_removed_at_the_load_and_told_nothing(world):
    store = world.store()
    entry = store.add(update(), "u1")
    store.begin(entry)
    (world.folder / "served.json").write_text(json.dumps([entry.digest]))
    assert world.store().left == [] and world.files() == []


def test_the_load_removes_what_is_not_a_sound_entry_and_leaves_what_is_not_its_own(world, tmp_path):
    store = world.store()
    store.add(update("kept one"), "u1")
    good = next(world.folder.glob("*.new")).read_bytes()
    (tmp_path / "outside").write_bytes(good)
    for name, content in (("000000000002.new", b"not json"), ("000000000003.begun", good.replace(b'"private": true', b'"private": false')),
                          ("000000000004.new", good + b" " * kept_module.MAX_ONE), ("0" * 32 + ".tmp", b"half"), ("notes.txt", b"mine")):
        (world.folder / name).write_bytes(content)
    os.symlink(tmp_path / "outside", world.folder / "000000000005.new")
    (world.folder / "000000000007.new").mkdir()
    (world.folder / "served.json").write_text("{broken")
    again = world.store()
    assert [e.update["text"] for e in again.left] == ["kept one"]
    assert sorted(p.name for p in world.folder.iterdir()) == ["000000000001.new", "000000000007.new", "notes.txt", "served.json"]
    assert (tmp_path / "outside").read_bytes() == good
    assert [line for line in world.log if "removed" in line] == ["4 kept file(s) that could not be read were removed"]
    assert again.add(update("next"), "u9").seq == 8


@pytest.mark.parametrize("spoil", ["mode", "link", "owner"])
def test_a_folder_that_is_not_safe_turns_keeping_off_and_the_bridge_works_as_before(world, tmp_path, monkeypatch, spoil):
    if spoil == "mode":
        world.folder.mkdir()
        world.folder.chmod(0o750)
    elif spoil == "link":
        (tmp_path / "real").mkdir(mode=0o700)
        os.symlink(tmp_path / "real", world.folder)
    else:
        monkeypatch.setattr(kept_module.os, "getuid", lambda uid=os.getuid(): uid + 1)
    target = world.start()
    assert target.kept.add(update(), "u1") == providers.OFF and target.kept.left == []
    assert [line for line in world.log if str(world.folder) in line]
    target.handle_safely(providers.Update(update("plain"), None))
    world.jobs(target)
    assert world.ops.calls == [("say", "plain")]


def test_the_limits_keep_the_sender_without_the_words_and_then_nothing(world, monkeypatch):
    monkeypatch.setattr(kept_module.os, "fsync", lambda fd: None)
    store = world.store()
    big = store.add(update("x" * kept_module.MAX_ONE), "big")
    assert big.update is None and json.loads(next(world.folder.glob("*.new")).read_text())["update"] is None
    entries = [store.add(update(f"line {n}"), f"u{n}") for n in range(kept_module.MAX_WHOLE + 1)]
    assert entries[-2].update is not None and entries[-1].update is None
    assert store.add(update("x" * kept_module.MAX_ONE), "big") == providers.DUPLICATE, "an entry with no update is still present"
    monkeypatch.setattr(kept_module, "MAX_ENTRIES", len(entries) + 1)
    assert store.add(update("over"), "o1") == providers.FAILED and store.add(update("over"), "o2") == providers.FAILED
    assert sum("could not be kept" in line for line in world.log) == 1
    monkeypatch.undo()


def test_all_the_bytes_of_whole_updates_are_bounded(world, monkeypatch):
    store = world.store()
    monkeypatch.setattr(kept_module, "MAX_BYTES", 600)
    assert store.add(update("a" * 100), "u1").update is not None and store.add(update("b" * 100), "u2").update is None


def test_a_duplicate_is_an_id_that_is_present_or_was_served_and_only_a_real_id_counts(world):
    store = world.store()
    entry = store.add(update(), 7)
    assert store.add(update(), 7) == providers.DUPLICATE and store.add(update("other"), 7).seq == 2
    store.begin(entry)
    assert store.add(update(), 7) == providers.DUPLICATE
    store.done(entry)
    assert store.add(update(), 7) == providers.DUPLICATE
    for uid in (None, "", True, False):
        assert store.add(update(), uid).digest is None and store.add(update(), uid).digest is None


def test_a_stranger_is_not_written_and_an_unreadable_configuration_keeps_the_senders(world):
    target = world.start()
    assert target.kept.add(update(sender=STRANGER), "s1") == providers.NOT_KEPT and world.files() == []
    world.ops.broken = True
    target.refresh_senders()
    assert target.kept.add(update(), "u1").seq == 1
    world.ops.broken, world.ops.accepted = False, False
    target.refresh_senders()
    assert target.kept.add(update("two"), "u2").seq == 2, "listed in a configuration that is not accepted: kept"


@pytest.mark.parametrize("error", [KeyboardInterrupt, bridge.Fatal])
def test_a_stop_in_the_handling_leaves_the_entry_begun(world, monkeypatch, error):
    target = world.start()

    def stop(_update):
        raise error("stop")
    monkeypatch.setattr(target, "handle", stop)
    with pytest.raises(error):
        world.give(target)
    assert world.files() == ["begun"]


def test_the_entry_stays_until_the_job_of_the_line_ends(world):
    target = world.start()
    gate = threading.Event()
    world.ops.on_say = lambda text: gate.wait(WAIT)
    world.give(target)
    assert world.files() == ["begun"]
    gate.set()
    world.jobs(target)
    assert world.files() == []


def test_a_job_refused_by_a_stop_leaves_the_entry_begun(world):
    target = world.start()
    target.stopping.set()
    world.give(target)
    assert world.files() == ["begun"] and world.ops.calls == []


# --- lines that wait in the bridge ----------------------------------------------------------------------------------------


def waiting_line(world, gate):
    """A bridge with a job that holds the project's slot until `gate`, and a second line waiting behind it."""
    target = world.start()
    world.ops.on_say = lambda text: gate.wait(WAIT) if text == "first" else None
    world.give(target, "first", "u1")
    assert wait_for(lambda: ("say", "first") in world.ops.calls)
    world.give(target, "second", "u2")
    assert [e["text"] for e in target.waiting] == ["second"] and world.files() == ["begun", "begun"]
    return target


def test_a_waiting_line_is_done_when_it_has_run(world):
    gate = threading.Event()
    target = waiting_line(world, gate)
    gate.set()
    assert wait_for(lambda: world.files() == [])
    assert world.ops.calls == [("say", "first"), ("say", "second")]


@pytest.mark.parametrize("fail", [False, True])
def test_a_line_that_expires_is_done_only_when_its_chat_was_told(world, fail):
    gate = threading.Event()
    target = waiting_line(world, gate)
    world.chat.fail = fail
    target.monotonic = lambda: 10 ** 9
    target.drain()
    assert target.waiting == [] and world.files() == (["begun", "begun"] if fail else ["begun"])
    world.chat.fail = False
    gate.set()


@pytest.mark.parametrize("fail", [False, True])
def test_a_line_waiting_at_the_stop_is_done_only_when_its_chat_was_told(world, fail):
    gate = threading.Event()
    target = waiting_line(world, gate)
    target.stopping.set()
    world.chat.fail = fail
    target.close_queue()
    assert world.files() == (["begun", "begun"] if fail else ["begun"])
    world.chat.fail = False
    gate.set()


def test_a_settle_from_another_thread_between_the_record_and_the_queue_releases_nothing(world, monkeypatch):
    target = world.start()
    real, others = bridge.Bridge.keep, []

    def keep(self, *args, **more):
        others.append(threading.Thread(target=lambda: self.settle({(SENDER, self.projects[0]["id"])})))      # "told", so a wrong settle removes the entry
        others[-1].start()
        others[-1].join(0.3)      # with the lock it is still waiting here; without it, it has already settled
        return real(self, *args, **more)
    monkeypatch.setattr(bridge.Bridge, "keep", keep)
    gate = threading.Event()
    world.ops.on_say = lambda text: gate.wait(WAIT)
    world.give(target, "first", "u1")
    world.give(target, "second", "u2")
    for thread in others:
        thread.join(WAIT)
    assert world.files() == ["begun", "begun"] and len(target.waiting) == 1 and len(target.lines) == 1
    gate.set()
    assert wait_for(lambda: world.files() == [])


def busy_twice(world, stop):
    """A line that runs from the queue, meets RunBusy and is kept again."""
    class RunBusy(world.ops.OpsError):
        pass
    target = world.start()
    gate, again = threading.Event(), threading.Event()

    def say(text):
        if text == "first":
            gate.wait(WAIT)
        elif not again.is_set():
            again.set()
            raise RunBusy("busy")
    world.ops.on_say = say
    world.give(target, "first", "u1")
    world.give(target, "second", "u2")
    if stop:
        target.session_ready = lambda: True
    gate.set()
    assert again.wait(WAIT) and wait_for(lambda: target.waiting and not target.waiting[0]["starting"] and world.files() == ["begun"])
    return target


def test_a_line_kept_again_after_a_busy_router_is_done_when_it_expires(world):
    target = busy_twice(world, False)
    target.monotonic = lambda: 10 ** 9
    target.drain()
    assert world.files() == []


def test_a_line_kept_again_after_a_busy_router_and_told_of_the_stop_brings_no_notice_at_the_next_start(world):
    target = busy_twice(world, True)
    target.stopping.set()
    target.close_queue()
    assert world.files() == []
    world.start().replay()
    assert UNSURE not in world.chat.texts()


# --- the replay -------------------------------------------------------------------------------------------------------------


def left(world, *entries):
    """Entries left by an earlier run: (text, begun, age in seconds)."""
    store = world.store()
    store.project_of = lambda sender: world.projects[0]["id"]      # as the bridge records it
    for n, (text, begun, age) in enumerate(entries):
        world.now = NOW - age
        entry = store.add(update(text), f"k{n}")
        if begun:
            store.begin(entry)
    world.now = NOW


def test_the_replay_serves_the_fresh_and_tells_once_of_each_kind(world):
    left(world, ("fresh", False, 1799), ("begun one", True, 5), ("begun two", True, 5), ("stale", False, 1801), ("also stale", False, 4000), ("future", False, -301))
    target = world.start()
    target.replay()
    world.jobs(target)
    assert world.ops.calls == [("say", "fresh")]
    assert [t for t in world.chat.texts() if t != "Noted: fresh"] == [UNSURE, DEAD] and world.files() == []


def test_a_sentence_that_cannot_be_said_is_owed_for_seven_days(world):
    left(world, ("begun", True, 5))
    target = world.start()
    world.chat.fail = True
    target.replay()
    assert world.files() == ["begun"]
    world.chat.fail = False
    world.ops.accepted = False      # not accepted: no project serves the chat, nothing is said
    target.replay()
    assert world.chat.texts() == [] and world.files() == ["begun"]
    world.now += 7 * 86400
    target.replay()
    assert world.chat.texts() == [] and world.files() == []


def test_a_sender_removed_since_is_told_nothing_and_nothing_of_theirs_runs(world):
    left(world, ("begun", True, 5), ("fresh", False, 5))
    world.ops.senders = []
    target = world.start()
    target.replay()
    assert world.chat.texts() == [] and world.ops.calls == [] and world.files() == []


def test_the_replay_waits_for_a_provider_that_listens_to_be_ready_and_one_bad_item_does_not_stop_it(world, monkeypatch):
    left(world, ("begun", True, 5), ("fresh", False, 5))
    target = world.start()
    world.chat.session = type("Session", (), {"is_ready": lambda self: False})()
    target.replay()
    assert world.chat.texts() == [] and world.files() == ["begun", "new"]
    world.chat.session = None

    def broken(*_a, **_k):
        raise ValueError("x")
    monkeypatch.setattr(target, "owe", broken)
    target.replay()
    world.jobs(target)
    assert world.ops.calls == [("say", "fresh")]


def test_a_tap_is_served_at_the_next_start(world):
    target = world.start()
    world.ops.items[1] = decision("plan", 1)
    target.notify_project(target.projects[0])
    action = world.chat.sent[0][1]["actions"][0]["id"]
    target.kept.add(update(None, action=action), "t1")
    again = world.start()
    again.replay()
    world.jobs(again)
    assert world.ops.calls == [("approve", 1)] and world.files() == []


def replayed(world, text, card_age, kind="review", before=None, **more):
    """An update kept at NOW, a card of decision 1 sent `card_age` seconds before now (negative: after the update), and the replay."""
    store = world.store()
    store.add(update(text, **more), "k1")
    target = world.start()
    world.ops.items[1] = decision(kind, 1)
    world.now = NOW - card_age
    target.notify_project(target.projects[0])
    world.now = NOW + 60
    world.chat.sent.clear()
    if before:
        before(target)
    target.replay()
    if not before:
        world.jobs(target)
    return target


@pytest.mark.parametrize("text,kind,op", [("release 1", "review", "release"), ("reject 1", "plan", "reject"), ("/reject 1", "plan", "reject"), ("/approve 1", "plan", "approve")])
def test_a_typed_decision_is_not_taken_from_a_card_newer_than_the_message_and_is_from_the_card_it_saw(world, tmp_path, text, kind, op):
    replayed(world, text, -30, kind)
    assert [c for c in world.ops.calls if c[0] == op] == [] and phrases.en("WORD_CARD_AGAIN") in world.chat.texts()
    assert any(m["actions"] for _, m in world.chat.sent), "the card was sent again"
    other = World(tmp_path / "other") if (tmp_path / "other").mkdir() is None else None
    replayed(other, text, 30, kind)
    assert [c for c in other.ops.calls if c[0] == op] == [(op, 1)]


def test_a_queued_line_that_was_replayed_does_not_decide_a_newer_card(world):
    gate = threading.Event()

    def busy(target):
        world.ops.typed["please let it go"] = "/release 1"
        target.start_job(target.projects[0]["id"], "say", lambda: gate.wait(WAIT))
    target = replayed(world, "please let it go", 30, before=busy)
    assert [e["text"] for e in target.waiting] == ["please let it go"]
    world.now = NOW + 90
    target.send_card(target.projects[0], target.settings(target.projects[0]), {**world.ops.items[1], "body": "changed since"}, SENDER)
    gate.set()
    assert wait_for(lambda: world.files() == [])
    assert [c for c in world.ops.calls if c[0] == "release"] == []


def test_a_bare_word_typed_before_the_restart_decides_no_card_sent_after_it(world):
    replayed(world, "approve", -30, "plan")
    assert [c for c in world.ops.calls if c[0] == "approve"] == [] and world.files() == []


def test_the_last_message_is_known_to_a_replayed_update_only_when_it_sent_it(world):
    target = world.start()
    store = target.kept
    one, two = (kept_module.Tracker(store, store.add(update(), None), replay=NOW) for _ in range(2))
    target.last_sent[SENDER] = "m1"
    assert target.last_sent.get(SENDER) == "m1"
    target.scope.kept = one
    assert target.last_sent.get(SENDER) is None
    target.last_sent[SENDER] = "m2"
    assert target.last_sent.get(SENDER) == "m2"
    target.scope.kept = two
    assert target.last_sent.get(SENDER) is None
    target.scope.kept = None


def test_nothing_of_a_person_reaches_the_log(world):
    left(world, ("SECRET words", True, 5), ("SECRET more", False, 5))
    (world.folder / "000000000009.new").write_text("SECRET " + SENDER)
    target = world.start()
    target.replay()
    world.jobs(target)
    assert world.log and not any("SECRET" in line or SENDER in line or "k0" in line for line in world.log)


# --- the providers -----------------------------------------------------------------------------------------------------------


def polled(world, *texts, sender=SENDER):
    world.chat.batch = {"updates": [update(t, sender=sender, update_id=n, action_ref=f"ref-{n}") for n, t in enumerate(texts, 1)], "next_offset": 10}


def test_a_polled_batch_moves_the_offset_first_and_a_stop_in_its_middle_serves_the_rest_once(world, monkeypatch):
    target = world.start()
    polled(world, "one", "two", "three")
    offsets, real = [], target.handle

    def handle(found):
        offsets.append(target.ledger.offset)
        if found["text"] == "two":
            raise KeyboardInterrupt
        real(found)
    monkeypatch.setattr(target, "handle", handle)
    with pytest.raises(KeyboardInterrupt):
        target.poll_once(1)
    world.jobs(target)
    assert offsets == [10, 10] and world.files() == ["begun", "new"]
    again = world.start()
    again.replay()
    world.jobs(again)
    assert [c[1] for c in world.ops.calls] == ["one", "three"] and UNSURE in world.chat.texts()
    again.poll_once(1)      # given again: dropped
    world.jobs(again)
    assert len(world.ops.calls) == 2


@pytest.mark.parametrize("why,sender,first", [("off", SENDER, False), ("failed", SENDER, False), ("kept", STRANGER, False), ("kept", SENDER, True)])
def test_the_offset_waits_for_the_handling_when_a_listed_sender_is_not_kept(world, monkeypatch, why, sender, first):
    target = world.start()
    if why != "kept":
        monkeypatch.setattr(target.kept, "add", lambda *_a: providers.OFF if why == "off" else providers.FAILED)
    polled(world, "one", sender=sender)
    seen = []
    monkeypatch.setattr(target, "handle", lambda found: seen.append((target.ledger.offset, found["action_ref"])))
    target.poll_once(1)
    assert seen == [(10 if first else 0, "ref-1")] and target.ledger.offset == 10


def session(world, **options):
    return providers.ListenSession(None, "chirp", None, None, log=world.log.append, **options)


def run_line(target, value):
    target.take(type("Run", (), {"stale": False})(), json.dumps({"event": "update", "update": value}).encode())


def test_the_listen_session_keeps_before_it_queues_and_drops_a_repeat(world):
    target = session(world, kept=world.store())
    for _ in range(2):
        run_line(target, update(update_id="u1"))
    found = target.next_update(0)
    assert found.kept.digest and world.files() == ["new"] and target.next_update(0) is None
    run_line(target, update("no id"))
    assert target.next_update(0).kept.digest is None
    plain = session(world)
    run_line(plain, update(update_id="u1"))
    found = plain.next_update(0)
    assert type(found) is dict and found["text"] == "hello there"


def test_a_stop_waits_for_the_reader_so_that_what_the_provider_wrote_last_is_kept(world):
    store = world.store()
    target = session(world, kept=store)
    run = providers.Run(None)
    run.code = 0
    add, reading = store.add, threading.Event()

    def slow(*args):
        reading.set()
        assert target.closing.wait(WAIT)
        threading.Event().wait(0.3)      # a slow disk: a close that does not join returns before the file is there
        return add(*args)
    store.add = slow
    thread = threading.Thread(target=run_line, args=(target, update(update_id="u1")), name="listen-read_loop")
    run.threads, target.run = [thread], run
    thread.start()
    assert reading.wait(WAIT)
    target.close()
    assert world.files() == ["new"]
    thread.join(WAIT)


def test_the_bridge_without_a_store_is_as_it_was(world):
    target = bridge.Bridge(world.ops, world.projects, world.chat, ledgers.Ledger(str(world.base / "data"), "telegram"), "telegram", world.log.append)
    target.handle_safely(update("plain"))
    for thread in list(target.threads):
        thread.join(WAIT)
    assert world.ops.calls == [("say", "plain")] and not world.folder.exists()


# --- the project a replayed message goes to ------------------------------------------------------------------------------


def two_projects(world):
    other = world.base / "second-shop"
    other.mkdir()
    world.projects.append({"id": shell_kit.project_id(str(other)), "name": "second-shop", "path": str(other), "data_dir": str(world.base / "data")})


def kept_by_a_bridge(world, *texts):
    """A bridge over two projects takes the updates into its store and stops before it handles them."""
    two_projects(world)
    target = world.start()
    for n, text in enumerate(texts):
        target.kept.add(update(text), f"k{n}")
    return target


def replayed_again(world):
    target = world.start()
    target.replay()
    world.jobs(target)
    return target


def test_a_replay_goes_to_the_project_the_person_chose_before_the_restart(world):
    two_projects(world)
    first = world.start()
    world.give(first, "/project second-shop", "c0")
    first.kept.add(update("do it"), "k1")
    again = replayed_again(world)
    assert world.ops.where == ["second-shop"] and again.chosen == {SENDER: world.projects[1]["id"]}
    chosen = world.folder / "chosen.json"
    assert stat.S_IMODE(chosen.stat().st_mode) == 0o600 and json.loads(chosen.read_text()) == again.chosen


def test_a_replayed_choice_of_project_leads_the_line_after_it(world):
    kept_by_a_bridge(world, "/project second-shop", "do it")
    replayed_again(world)
    assert world.ops.where == ["second-shop"]


def test_a_replay_waits_for_its_project_while_it_is_paused(world):
    kept_by_a_bridge(world, "do it")
    world.ops.paused = {"northwind-shop"}
    target = replayed_again(world)
    assert world.ops.calls == [] and world.chat.texts() == [] and world.files() == ["new"]
    world.ops.paused = set()
    target.recheck()
    target.replay()
    world.jobs(target)
    assert world.ops.where == ["northwind-shop"] and world.files() == []


def test_a_project_that_no_longer_lists_the_sender_gets_nothing(world):
    kept_by_a_bridge(world, "do it")
    world.ops.lists = {"northwind-shop": []}
    replayed_again(world)
    assert world.ops.calls == [] and world.chat.texts() == [DEAD] and world.files() == []


def test_a_choice_that_cannot_be_known_serves_nothing_of_a_sender_of_two_projects_at_any_later_start(world, monkeypatch):
    kept_by_a_bridge(world, "do it")
    (world.folder / "chosen.json").unlink()
    world.chat.fail = True
    replayed_again(world)
    world.chat.fail = False
    replayed_again(world)      # the choice stays unknown while the entry is there
    assert world.ops.calls == [] and world.chat.texts() == [DEAD] and world.files() == []


def test_a_choice_that_cannot_be_written_leaves_no_older_one_behind(world, monkeypatch):
    two_projects(world)
    target = world.start()
    rename = os.rename

    def refuse(source, goal):
        if str(goal).endswith("chosen.json"):
            raise OSError(errno.ENOSPC, "no")
        rename(source, goal)
    with monkeypatch.context() as patched:
        patched.setattr(kept_module.os, "rename", refuse)
        world.give(target, "/project second-shop", "c0")
    assert not (world.folder / "chosen.json").exists()


def switch_cut(world, monkeypatch, *later):
    """`/project second-shop` is cut by a stop while its answer goes out; `later` had come by then."""
    two_projects(world)
    target = world.start()
    entry = target.kept.add(update("/project second-shop"), "c0")
    for n, text in enumerate(later):
        target.kept.add(update(text), f"k{n}")
    send = world.chat.send

    def stopped(chat, message):
        send(chat, message)
        raise KeyboardInterrupt
    with monkeypatch.context() as patched:
        patched.setattr(world.chat, "send", stopped)
        with pytest.raises(KeyboardInterrupt):
            target.handle_safely(providers.Update(update("/project second-shop"), entry))
    world.chat.sent.clear()
    return target


def test_the_choice_is_on_disk_before_the_person_is_told_of_it(world, monkeypatch):
    switch_cut(world, monkeypatch)
    assert json.loads((world.folder / "chosen.json").read_text()) == {SENDER: world.projects[1]["id"]}


@pytest.mark.parametrize("text", ["do it", "/approve 1"])
def test_what_came_after_a_change_of_project_that_was_cut_is_told_and_runs_nowhere(world, monkeypatch, text):
    switch_cut(world, monkeypatch, text)
    world.ops.items[1] = decision("plan", 1)
    replayed_again(world)
    assert world.ops.calls == [] and world.chat.texts() == [UNSURE, DEAD] and world.files() == []


def test_a_cut_change_of_project_is_not_forgotten_by_a_start_that_could_tell_nobody(world, monkeypatch):
    switch_cut(world, monkeypatch, "do it")
    world.chat.fail = True
    replayed_again(world)
    assert world.files() == ["begun", "new"] and not any("do it" in p.read_text() for p in world.folder.glob("0*"))
    world.chat.fail = False
    replayed_again(world)
    assert world.ops.calls == [] and world.chat.texts() == [UNSURE, DEAD]


def test_a_change_of_project_too_old_to_be_served_takes_the_younger_lines_with_it(world):
    two_projects(world)
    target = world.start()
    target.kept.add(update("/project second-shop"), "c0")
    world.now += 600
    target.kept.add(update("do it"), "k1")
    world.now += 1300
    replayed_again(world)
    assert world.ops.calls == [] and world.chat.texts() == [DEAD] and world.files() == []


def test_a_sender_of_one_project_loses_no_line_to_a_cut_change_of_project(world):
    target = world.start()
    target.kept.begin(target.kept.add(update("/project northwind-shop"), "c0"))
    target.kept.add(update("do it"), "k1")
    replayed_again(world)
    assert world.ops.calls == [("say", "do it")] and UNSURE in world.chat.texts() and DEAD not in world.chat.texts()


@pytest.mark.parametrize("restart", [False, True])
def test_a_line_that_waits_for_its_project_does_not_follow_a_later_choice(world, restart):
    two_projects(world)
    target = world.start()
    world.give(target, "/project second-shop", "c0")
    target.kept.add(update("do it"), "k1")
    world.ops.paused = {"second-shop"}
    target = replayed_again(world)
    assert world.ops.calls == [] and world.files() == ["new"]
    world.give(target, "/project northwind-shop", "c1")
    world.chat.sent.clear()
    if restart:
        replayed_again(world)
    else:
        target.replay()
    assert world.ops.calls == [] and world.chat.texts() == [DEAD] and world.files() == []


@pytest.mark.parametrize("text", ["do it", "/approve 1"])
def test_what_came_after_a_change_of_project_that_is_refused_runs_nowhere(world, text):
    two_projects(world)
    world.ops.items[1] = decision("plan", 1)
    target = world.start()
    target.tick()      # each project's card is out before the messages come
    world.now += 5
    target.kept.add(update("/project second-shop"), "c0")
    target.kept.add(update(text), "k1")
    world.chat.sent.clear()
    world.ops.paused = {"second-shop"}
    replayed_again(world)
    assert world.ops.calls == [] and len(world.chat.texts()) == 2 and world.chat.texts()[1] == DEAD and world.files() == []


@pytest.mark.parametrize("cut", [False, True])
@pytest.mark.parametrize("gone", ["project", "sender"])
def test_a_sender_who_was_in_several_projects_is_still_told_when_only_one_is_left(world, cut, gone):
    two_projects(world)
    target = world.start()
    entry = target.kept.add(update("/project second-shop"), "c0")
    target.kept.add(update("do it"), "k1")
    if cut:
        target.kept.begin(entry)
    if gone == "project":
        world.projects.pop()
    else:
        world.ops.lists = {"second-shop": []}
    replayed_again(world)
    assert world.ops.calls == [] and world.chat.texts()[-1] == DEAD and world.files() == []


def test_a_live_line_waits_behind_a_change_of_project_that_waits(world):
    two_projects(world)
    target = world.start()
    target.kept.add(update("/project second-shop"), "c0")
    target = world.start()
    world.give(target, "do it", "k1")      # before the replay: the provider was not ready
    assert world.ops.calls == [] and world.files() == ["new", "new"]
    target.replay()
    world.jobs(target)
    assert world.ops.where == ["second-shop"] and world.files() == []


def test_a_live_line_after_a_change_of_project_that_could_not_be_marked_runs_nowhere(world, monkeypatch):
    two_projects(world)
    target = world.start()
    with monkeypatch.context() as patched:
        entry = target.kept.add(update("/project second-shop"), "c0")
        patched.setattr(target.kept, "_sync", lambda: (_ for _ in ()).throw(OSError(errno.EIO, "no")))
        target.handle_safely(providers.Update(update("/project second-shop"), entry))
    world.give(target, "do it", "k1")
    target.replay()
    assert world.ops.calls == [] and world.chat.texts() == [UNSURE, DEAD] and world.files() == []


def test_a_project_that_goes_between_the_check_and_the_handling_sends_the_message_nowhere_else(world, monkeypatch):
    kept_by_a_bridge(world, "do it")
    target = world.start()
    begin = target.kept.begin

    def pause(entry):
        world.ops.paused = {"northwind-shop"}
        return begin(entry)
    monkeypatch.setattr(target.kept, "begin", pause)
    target.replay()
    assert world.ops.calls == [] and world.chat.texts() == [DEAD] and world.files() == []


def test_no_message_of_a_sender_overtakes_one_that_waits(world):
    two_projects(world)
    target = world.start()
    target.kept.add(update("first"), "k0")
    world.ops.paused = {"northwind-shop"}
    target.recheck()
    target.kept.add(update("/project second-shop"), "c0")      # its default project is the served one
    target.kept.add(update("last"), "k1")
    target = replayed_again(world)
    assert world.ops.calls == [] and world.files() == ["new"] * 3
    world.ops.paused = set()
    target.recheck()
    target.replay()
    world.jobs(target)
    assert sorted(world.ops.where) == ["northwind-shop", "second-shop"]      # two projects: their jobs run at once


@pytest.mark.parametrize("accepted", [False, True])
def test_the_default_project_is_the_served_one_the_live_lines_went_to(world, accepted):
    two_projects(world)
    world.ops.paused = {"northwind-shop"}
    target = world.start()
    world.give(target, "live", "l0")
    world.jobs(target)
    target.kept.add(update("do it"), "k1")
    if accepted:
        world.ops.paused = set()
    replayed_again(world)
    assert world.ops.where == ["second-shop", "second-shop"] and world.files() == []


def test_a_replay_makes_no_choice_for_the_person(world):
    kept_by_a_bridge(world, "do it")
    world.projects.reverse()
    target = replayed_again(world)
    world.give(target, "live", "l1")
    world.jobs(target)
    assert world.ops.where == ["northwind-shop", "second-shop"] and target.chosen == {}


def test_messages_that_expire_at_different_ticks_are_each_told(world):
    two_projects(world)
    target = world.start()
    target.kept.add(update("one"), "k1")
    world.now += 600
    target.kept.add(update("two"), "k2")
    world.ops.paused = {"northwind-shop"}
    target = replayed_again(world)
    for later in (1801, 2500):
        world.now = NOW + later
        target.replay()
    assert world.chat.texts() == [DEAD, DEAD] and world.files() == []


def test_the_words_leave_the_disk_when_the_message_can_only_be_told_of(world):
    left(world, ("private one", True, 5), ("private two", False, 1801))
    world.chat.fail = True
    replayed_again(world)
    assert world.files() == ["begun", "new"] and not any("private" in p.read_text() for p in world.folder.glob("0*"))
    world.chat.fail = False
    replayed_again(world)
    assert world.chat.texts() == [UNSURE, DEAD] and world.files() == []


def test_a_message_whose_words_cannot_be_removed_leaves_the_disk_and_is_told(world, monkeypatch):
    left(world, ("private", True, 5))
    target = world.start()
    monkeypatch.setattr(target.kept, "_write", lambda *a: (_ for _ in ()).throw(OSError(errno.ENOSPC, "no")))
    target.replay()
    assert world.chat.texts() == [UNSURE] and world.files() == []


def test_a_stop_while_an_answered_message_leaves_the_store_does_not_call_it_unsure(world, monkeypatch):
    target = world.start()
    entry = target.kept.add(update("/help"), "k1")
    write, stops = target.kept._write, [KeyboardInterrupt()]

    def once(*args):
        if stops:
            raise stops.pop()
        write(*args)
    monkeypatch.setattr(target.kept, "_write", once)
    with pytest.raises(KeyboardInterrupt):
        target.handle_safely(providers.Update(update("/help"), entry))
    assert world.files() == [] and world.start().kept.add(update("/help"), "k1") == providers.DUPLICATE


@pytest.mark.parametrize("text, found", [("/project second-shop", True), ("/Project@bot x", True), ('"/project second-shop"', True), ("/project\nx", True),
                                         ('"/project second-shop"\n-- \nAna', True), ("/project second-shop\n-- \nAna", True),
                                         ("muda para o projeto northwind", True), ("/project", False), ("which project am I using", False), ("do it", False)])
def test_a_change_of_project_is_known_from_its_words(text, found):
    assert kept_module.is_switch(update(text)) is found


# --- a stop right after the work was handed on ---------------------------------------------------------------------------


def stop_after_handling(target, monkeypatch):
    real = target.handle

    def handle(found):
        real(found)
        raise KeyboardInterrupt
    monkeypatch.setattr(target, "handle", handle)


@pytest.mark.parametrize("inside_start", [False, True])
def test_a_stop_right_after_the_job_started_is_no_reason_to_call_it_unsure(world, monkeypatch, inside_start):
    target = world.start()
    gate, running = threading.Event(), threading.Event()
    world.ops.on_say = lambda text: (running.set(), gate.wait(WAIT))
    if inside_start:      # the signal lands in thread.start(), with the thread already at work
        real = bridge.Bridge.start_job

        def start_job(*args, **more):
            real(*args, **more)
            assert running.wait(WAIT)
            raise KeyboardInterrupt
        monkeypatch.setattr(bridge.Bridge, "start_job", start_job)
    else:
        stop_after_handling(target, monkeypatch)
    with pytest.raises(KeyboardInterrupt):
        world.give(target)
    assert running.wait(WAIT) and world.files() == ["begun"], "kept while the job runs"
    gate.set()
    assert wait_for(lambda: world.files() == [])


def test_a_stop_right_after_the_line_was_queued_leaves_it_to_the_end_of_the_queue(world, monkeypatch):
    gate = threading.Event()
    target = world.start()
    world.ops.on_say = lambda text: gate.wait(WAIT)
    world.give(target, "first", "u1")
    stop_after_handling(target, monkeypatch)
    with pytest.raises(KeyboardInterrupt):
        world.give(target, "second", "u2")
    target.stopping.set()
    target.close_queue()
    assert world.files() == ["begun"]
    gate.set()


# --- the stop with a send that hangs, two drains -------------------------------------------------------------------------


def hang_on(world, key):
    hang, sending, real = threading.Event(), threading.Event(), world.chat.send

    def send(chat, message):
        if message["text"] == phrases.en(key):
            sending.set()
            assert hang.wait(WAIT)
        return real(chat, message)
    world.chat.send = send
    return hang, sending


def draining(world):
    """A drain that expired the waiting line and hangs in the sentence about it."""
    gate = threading.Event()
    target = waiting_line(world, gate)
    hang, sending = hang_on(world, "QUEUE_EXPIRED")
    target.monotonic = lambda: 10 ** 9
    thread = threading.Thread(target=target.drain_safely)
    thread.start()
    assert sending.wait(WAIT)
    return target, gate, hang, thread


def test_the_stop_does_not_wait_for_a_drain_that_hangs_in_a_send(world):
    target, gate, hang, thread = draining(world)
    target.stopping.set()
    closing = threading.Thread(target=target.close_queue)
    closing.start()
    closing.join(5)
    stuck = closing.is_alive()
    hang.set()
    closing.join(WAIT)
    thread.join(WAIT)
    gate.set()
    assert not stuck


def test_a_second_drain_settles_nothing_that_the_first_is_about_to_tell(world):
    target, gate, hang, thread = draining(world)
    second = threading.Thread(target=target.drain_safely)
    second.start()
    second.join(0.3)      # with the lock it is still waiting; without it, it has settled the line as not told
    hang.set()
    thread.join(WAIT)
    second.join(WAIT)
    assert world.files() == ["begun"]
    gate.set()


def test_a_reply_that_fails_while_stopping_leaves_the_entry_begun(world):
    target = world.start()
    target.stopping.set()
    world.chat.fail = True
    world.give(target, "/help")
    assert world.files() == ["begun"]


# --- the small ones ------------------------------------------------------------------------------------------------------


def test_the_reader_keeps_updates_though_the_inbox_lock_was_never_given_back(world):
    target = session(world, kept=world.store())
    held, end = threading.Event(), threading.Event()
    holder = threading.Thread(target=lambda: (target.inbox_cv.acquire(), held.set(), end.wait(WAIT)), daemon=True)
    holder.start()      # it never releases it; it stays alive so that no later thread can have its ident, which an RLock would let in
    assert held.wait(WAIT)

    def give():
        for n in (1, 2):
            run_line(target, update(update_id=f"u{n}"))
        target.wake()
    thread = threading.Thread(target=give, daemon=True)
    thread.start()
    thread.join(10)
    stuck = thread.is_alive()
    end.set()
    assert not stuck and world.files() == ["new", "new"] and len(target.inbox) == 2


def test_an_entry_that_is_gone_from_the_disk_can_be_handled(world):
    target = world.start()
    entry = target.kept.add(update("hi"), "u1")
    next(world.folder.glob("*.new")).unlink()
    target.handle_safely(providers.Update(update("hi"), entry))
    world.jobs(target)
    assert world.ops.calls == [("say", "hi")]


def test_an_entry_that_could_not_be_marked_is_tried_again_at_the_next_tick(world, monkeypatch):
    target = world.start()
    entry = target.kept.add(update("hi"), "u1")
    with monkeypatch.context() as patched:
        for name in ("rename", "unlink"):
            patched.setattr(kept_module.os, name, lambda *a: (_ for _ in ()).throw(OSError(errno.EPERM, "no")))
        target.handle_safely(providers.Update(update("hi"), entry))
    assert world.ops.calls == [] and target.kept.left == [entry] and entry.loaded
    target.replay()
    world.jobs(target)
    assert world.ops.calls == [("say", "hi")] and world.files() == []


def test_a_time_too_large_for_a_float_is_a_bad_file(world):
    world.store().add(update(), "u1")
    path = next(world.folder.glob("*.new"))
    record = json.loads(path.read_text())
    record["at"] = 10 ** 400
    path.write_text(json.dumps(record))
    assert world.store().left == [] and world.files() == []


def test_the_senders_are_read_again_at_each_tick_and_before_a_polled_batch_with_a_new_one(world):
    world.ops.senders = []
    target = world.start()
    world.ops.senders = [SENDER]
    target.tick()
    assert target.kept.add(update(), "u1").seq == 1
    world.ops.senders = []
    target.refresh_senders()
    world.ops.senders = [SENDER]
    polled(world, "one")
    target.poll_once(1)
    world.jobs(target)
    assert world.ops.calls == [("say", "one")] and "u" not in world.files()
    assert 1 in [e.seq for e in target.kept.entries.values()] and target.kept.seq == 2


def test_a_sentence_that_failed_is_not_tried_again_in_the_same_tick(world):
    left(world, ("one", True, 5), ("two", True, 5))
    target = world.start()
    tries = []

    def send(chat, message):
        tries.append(1)
        raise providers.MessengerError("failed", "no")
    world.chat.send = send
    target.replay()
    assert len(tries) == 1
    target.replay()
    assert len(tries) == 2


def test_a_stopping_bridge_replays_nothing(world):
    left(world, ("begun", True, 5), ("fresh", False, 5))
    target = world.start()
    target.stopping.set()
    target.replay()
    assert world.chat.texts() == [] and world.files() == ["begun", "new"]


def test_an_entry_of_another_chat_than_its_senders_is_told_to_nobody(world):
    other = "111222333444"
    world.ops.senders = [SENDER, other]
    store = world.store()
    store.begin(store.add(update("x", chat=other), "u1"))
    target = world.start()
    target.replay()
    assert world.chat.texts() == [] and world.files() == ["begun"]


def test_two_files_with_one_constant_id_differ_by_name_type_or_size_and_never_by_ref(world):
    store = world.store()
    one = {"ref": "r1", "name": "a.pdf", "type": "application/pdf", "size": 1}

    def add(**changed):
        return store.add(update(None, attachments=[{**one, **changed}]), 7)
    assert add().seq == 1 and add(ref="r2") == providers.DUPLICATE
    assert [add(name="b.pdf").seq, add(type="image/png").seq, add(size=2).seq] == [2, 3, 4]


def test_a_project_accepted_since_the_last_tick_is_served_at_this_one(world):
    kept_by_a_bridge(world, "do it")
    world.ops.paused = {"northwind-shop"}
    target = world.start()
    target.tick()
    world.ops.paused = set()
    target.tick()
    world.jobs(target)
    assert world.ops.where == ["northwind-shop"]
