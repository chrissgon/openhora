# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""A stop of the messaging bridge loses no update of a listed sender and runs none twice (LISTEN-STOP).

`Kept` is the store, `<state folder>/messaging-<platform>-kept/` (0700; files 0600): an update is written there as `<seq>.new` before it is queued, renamed to
`<seq>.begun` BEFORE the first line of its handling, and removed when the handling returned, every job it started ended and no line of it waits in the bridge's
queue. `served.json` holds the digests of the last SERVED that left, so that an update a provider gives again is dropped.

`KeptBridge` is the bridge with the store. At a start a `.new` entry is served through `handle_safely`, so every check runs again, when it came at most
QUEUE_WAIT seconds ago (older: its sender is told); a `.begun` one is never served again: its sender is told once. A replayed update never decides from a card
sent after it came.

A folder that is not safe turns keeping off, with one log line, and the bridge works as without it. No log line holds a sender, an id or a text.
Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import contextlib
import datetime
import hashlib
import json
import math
import os
import re
import stat
import threading
import time
import traceback
import uuid

import card_words
import command_words
import messaging_bridge as bridge
import messaging_provider as providers
import natural_writes
import shell_kit
from messaging_provider import DUPLICATE, FAILED, NOT_KEPT, OFF

VERSION = 1
NAME = re.compile(r"([0-9]{12,})\.(new|begun)")
TMP = re.compile(r"[0-9a-f]{32}\.tmp")
SERVED = 200                  # digests remembered of the updates that left the store
MAX_WHOLE = 200               # entries that hold their update
MAX_BYTES = 8 << 20           # their files in all
MAX_ONE = 256 << 10           # one file; over any of these three the entry holds no update, only who sent it
MAX_ENTRIES = 1000
FUTURE = 300.0                # an entry from further in the future than this (the clock moved) is not served
OWED = 7 * 86400.0            # a sentence that cannot be said is tried this long


class Entry:
    """One kept update. `update` is None when it was over a limit; `loaded` is true for one an earlier run left."""

    def __init__(self, seq, at, digest, update, sender, chat, size, project=None, begun=False, loaded=False, switch=False, several=False):
        self.project = project      # the project the sender's lines went to by default when the update came
        self.switch = switch        # it may change the sender's project
        self.several = several      # more than one project may have listed the sender when it came
        self.seq, self.at, self.digest, self.update, self.sender, self.chat = seq, at, digest, update, sender, chat
        self.size, self.begun, self.loaded = size, begun, loaded

    @property
    def name(self) -> str:
        return f"{self.seq:012d}.{'begun' if self.begun else 'new'}"


def digest_of(update: dict, update_id):
    """The identity of an update for the duplicate check, or None when the provider gave no usable id. It holds more than the id, so that a
    provider with a constant id still works."""
    if not (type(update_id) is int or (isinstance(update_id, str) and update_id)):
        return None
    found = [update_id] + [update.get(key) for key in ("sender", "chat", "text", "action", "reply_to")]
    found += [[item.get(key) for key in ("name", "type", "size")] for item in update.get("attachments") or []]      # never `ref`: some providers make it anew
    return hashlib.sha256(json.dumps(found, ensure_ascii=True).encode("ascii")).hexdigest()


def is_switch(update: dict) -> bool:
    """Whether the words may be a change of project, typed as a command or said. Taking too many for one is safe: see `KeptBridge.lose`."""
    text = (update.get("text") or "").strip()
    first = card_words.reply_line(text)      # an e-mail's line above its signature
    for line in (text, first, natural_writes.unquoted(text) or "", natural_writes.unquoted(first) or ""):
        word = line.split(None, 1)
        if len(word) == 2 and word[0].split("@", 1)[0].lower() == "/project" or (command_words.project(line) or {}).get("name"):
            return True
    return False


def read_own(path: str, limit: int) -> bytes:
    """The bytes of a regular file of this user of at most `limit` bytes, never through a link; else ValueError or OSError."""
    found = os.lstat(path)
    if not stat.S_ISREG(found.st_mode) or found.st_uid != os.getuid() or found.st_size > limit:
        raise ValueError("not a file of the store")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
        return f.read(limit)


def unlink(path: str) -> bool:
    try:
        os.unlink(path)
    except OSError:
        return False
    return True


class Kept:
    """The store. Its lock is a leaf: nothing is logged, sent or read from the operations layer while it is held."""

    def __init__(self, folder: str, platform: str, log, clock=time.time):
        self.folder = os.path.join(folder, f"messaging-{platform}-kept")
        self.log, self.clock = log, clock
        self.admit = lambda sender: True      # the bridge sets it: a stranger's words are not kept
        self.project_of = lambda sender: None      # the bridge sets it
        self.several = lambda sender: False      # the bridge sets it
        self.lock = threading.Lock()
        self.entries, self.served, self.left = {}, [], []      # `left`: what earlier runs left, oldest first
        self.seq, self.failing = 0, False
        try:
            try:
                os.mkdir(self.folder, 0o700)
            except FileExistsError:
                pass
            found = os.lstat(self.folder)
            self.on = stat.S_ISDIR(found.st_mode) and found.st_uid == os.getuid() and not found.st_mode & 0o077
            if self.on:
                self._load()
        except OSError:
            self.on = False
        if not self.on:
            self.log(f"messages are not kept across a stop: {self.folder} is not a private folder of this user that can be read")

    def _load(self) -> None:
        try:
            served = json.loads(read_own(os.path.join(self.folder, "served.json"), MAX_ONE))
            if isinstance(served, list) and all(isinstance(x, str) for x in served):
                self.served = served[-SERVED:]
        except (OSError, ValueError, RecursionError):
            pass
        bad = 0
        for name in sorted(os.listdir(self.folder)):
            path = os.path.join(self.folder, name)
            if TMP.fullmatch(name):
                unlink(path)
            found = NAME.fullmatch(name)
            if not found:
                continue
            seq = int(found[1])
            self.seq = max(self.seq, seq)
            try:
                if stat.S_ISDIR(os.lstat(path).st_mode):
                    continue
                entry = self._entry(seq, read_own(path, MAX_ONE), found[2] == "begun")
            except (OSError, ValueError, ArithmeticError, TypeError, KeyError, RecursionError):
                unlink(path)
                bad += 1
                continue
            if entry.digest in self.served:
                unlink(path)
            else:
                self.entries[seq] = entry
        self.left = [self.entries[seq] for seq in sorted(self.entries)]
        if bad:
            self.log(f"{bad} kept file(s) that could not be read were removed")

    def _entry(self, seq: int, data: bytes, begun: bool) -> Entry:
        found = json.loads(data)
        at, digest, update, sender, chat = (found[key] for key in ("at", "digest", "update", "sender", "chat"))
        project = found.get("project")
        if update is not None:
            update = providers.valid_update(update)
            if update is None:
                raise ValueError("not an update")
        if (found["version"] != VERSION or type(at) not in (int, float) or not math.isfinite(at) or not isinstance(digest, (str, type(None)))
                or not isinstance(sender, str) or not isinstance(chat, str) or not isinstance(project, (str, type(None)))):
            raise ValueError("not an entry")
        return Entry(seq, at, digest, update, sender, chat, len(data), project, begun, loaded=True, switch=found.get("switch") is True, several=found.get("several") is True)

    def load_chosen(self):
        """{sender: project id} as the last run left it (`chosen.json`), or None when it is not there or cannot be read."""
        try:
            found = json.loads(read_own(os.path.join(self.folder, "chosen.json"), MAX_ONE))
        except (OSError, ValueError, RecursionError):
            return None
        return found if isinstance(found, dict) and all(isinstance(value, str) for value in found.values()) else None

    def save_chosen(self, chosen: dict) -> None:
        """Write the choices; when they cannot be written the file goes, so that an older choice is never read as the current one."""
        if not self.on:
            return
        with self.lock:
            try:
                self._write("chosen.json", json.dumps(chosen).encode("ascii"))
            except OSError:
                unlink(os.path.join(self.folder, "chosen.json"))

    def _sync(self) -> None:
        fd = os.open(self.folder, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _write(self, name: str, data: bytes) -> None:
        """Atomic and durable: a temporary file of mode 0600, fsync, rename, fsync of the folder."""
        temporary = os.path.join(self.folder, uuid.uuid4().hex + ".tmp")
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.rename(temporary, os.path.join(self.folder, name))
        except BaseException:
            unlink(temporary)
            raise
        self._sync()

    def add(self, update: dict, update_id):
        """Write a valid update before it is queued: its Entry, else DUPLICATE (present or served before), NOT_KEPT (a sender `admit` refuses),
        FAILED (the disk, or the store is full) or OFF. Never raises."""
        if not self.on:
            return OFF
        try:
            if not self.admit(update["sender"]):
                return NOT_KEPT
            digest = digest_of(update, update_id)
            with self.lock:
                if digest is not None and (digest in self.served or any(e.digest == digest for e in self.entries.values())):
                    return DUPLICATE
                entry = self._store(update, digest)
        except Exception:      # noqa: BLE001 - nothing of the update goes into a log
            entry = None
        if entry is None:
            if not self.failing:
                self.log("a message could not be kept for a stop (the disk, or too many are kept)")
            self.failing = True
            return FAILED
        self.failing = False
        return entry

    def _store(self, update: dict, digest):
        """The entry written under the lock, or None when the store is full. OSError from the disk, with no file left behind."""
        if len(self.entries) >= MAX_ENTRIES:
            return None
        record = {"version": VERSION, "at": self.clock(), "digest": digest, "update": dict(update), "sender": update["sender"], "chat": update["chat"],
                  "project": self.project_of(update["sender"]), "switch": is_switch(update),
                  "several": self.several(update["sender"])}
        data = json.dumps(record).encode("ascii")
        whole = [e.size for e in self.entries.values() if e.update is not None]
        if len(data) > MAX_ONE or len(whole) >= MAX_WHOLE or sum(whole) + len(data) > MAX_BYTES:
            record["update"] = None
            data = json.dumps(record).encode("ascii")
            if len(data) > MAX_ONE:
                return None
        self.seq += 1
        entry = Entry(self.seq, record["at"], digest, record["update"], update["sender"], update["chat"], len(data), record["project"], switch=record["switch"], several=record["several"])
        try:
            self._write(entry.name, data)
        except OSError:
            unlink(os.path.join(self.folder, entry.name))      # a file left by a failed fsync of the folder would be served again
            raise
        self.entries[entry.seq] = entry
        return entry

    def forget(self, entry: Entry) -> None:
        """Remove the words of an entry that can only be told of: it is never served again, at this start or a later one."""
        with self.lock:
            entry.update, entry.switch = None, False
            record = {"version": VERSION, "at": entry.at, "digest": entry.digest, "update": None, "sender": entry.sender, "chat": entry.chat,
                      "project": entry.project, "switch": False, "several": entry.several}
            data = json.dumps(record).encode("ascii")
            try:
                self._write(entry.name, data)
                entry.size = len(data)
            except OSError:
                unlink(os.path.join(self.folder, entry.name))      # this run still tells its sender

    def begin(self, entry: Entry) -> bool:
        """Mark the handling as begun, before it begins. True when no later start can serve the update again."""
        with self.lock:
            path = os.path.join(self.folder, entry.name)
            try:
                os.rename(path, os.path.join(self.folder, f"{entry.seq:012d}.begun"))
            except FileNotFoundError:
                return True      # it is not on disk: no later start can serve it
            except OSError:
                return unlink(path)
            entry.begun = True
            try:
                self._sync()
            except OSError:
                return False      # not durable: not handled now, and told at the next start
            return True

    def done(self, entry: Entry) -> None:
        """The one way out of the store: the digest is remembered, the file removed."""
        stopped = None
        with self.lock:
            if entry.digest is not None:
                self.served = [x for x in self.served if x != entry.digest][-SERVED + 1:] + [entry.digest]
                for _ in range(2):
                    try:
                        self._write("served.json", json.dumps(self.served).encode("ascii"))
                    except OSError:
                        pass      # it stays in memory
                    except BaseException as e:      # a stop: the message was handled, so the removal is finished before the stop goes on
                        if stopped is not None:
                            raise
                        stopped = e
                        continue
                    break
            unlink(os.path.join(self.folder, entry.name))
            self.entries.pop(entry.seq, None)
        if stopped is not None:
            raise stopped


class Tracker:
    """The holds of one update's handling: the handling itself, each job it started, each line of it that waits. When the last is released the
    entry is done, unless `cut`: then it stays begun and the next start tells its sender. `replay` is the time the update came when an earlier run
    left it, else None."""

    def __init__(self, kept: Kept, entry: Entry, replay=None):
        self.kept, self.entry, self.replay = kept, entry, replay
        self.lock, self.holds, self.cut = threading.Lock(), 0, False
        self.chose = self.strayed = False      # a replay made its change of project; a replay found its project gone
        self.handed = False      # a job or a waiting line took the work over: a stop after that is not one in the middle of the handling

    def hold(self) -> "Hold":
        with self.lock:
            self.holds += 1
        return Hold(self)


class Hold:
    def __init__(self, tracker: Tracker):
        self.tracker, self.released = tracker, False

    def release(self) -> None:
        tracker = self.tracker
        with tracker.lock:
            if self.released:
                return
            self.released = True
            tracker.holds -= 1
            last = tracker.holds == 0 and not tracker.cut
        if last:
            tracker.kept.done(tracker.entry)


class Line(str):
    """The text of a line that waits, with the hold it has on its update."""


class LastSent(dict):
    """`Bridge.last_sent` for a bridge that replays: a replayed update learns the last message of a chat only when its own handling sent it, so
    that a "yes" typed before the restart decides nothing that was sent after it."""

    def __init__(self, scope):
        super().__init__()
        self.scope, self.setter = scope, {}

    def __setitem__(self, chat, message) -> None:
        self.setter[chat] = getattr(self.scope, "kept", None)
        super().__setitem__(chat, message)

    def get(self, chat, default=None):
        tracker = getattr(self.scope, "kept", None)
        if tracker is not None and tracker.replay is not None and self.setter.get(chat) is not tracker:
            return default
        return super().get(chat, default)


class Chosen(dict):
    """`Bridge.chosen` that calls `changed(sender)` when a choice is made, which is before the person is told of it."""

    def __init__(self, found, changed):
        super().__init__(found)
        self.changed = changed

    def __setitem__(self, sender, project) -> None:
        super().__setitem__(sender, project)
        self.changed(sender)


class KeptBridge(bridge.Bridge):
    """The bridge with the store. `scope.kept` is the Tracker of the update this thread is working on."""

    def __init__(self, *args, kept: Kept, **more):
        super().__init__(*args, **more)
        self.kept = kept
        self.last_sent = LastSent(self.scope)
        self.lines = {}                       # id(line) -> Line that waits in `waiting`
        self.lines_lock = threading.Lock()    # taken before `queue_lock`; nothing is released, logged or sent under it
        self.settle_lock = threading.RLock()  # one `_drain` at a time with its `settle`: none settles a line another is about to tell (`close_queue` takes no lock)
        self.owed, self.unsaid = set(), set()      # (chat, sentence) said, and failed, in this tick
        self.stop_told = set()                # (chat, project id) told of the stop
        self.listed_by = {}                   # project id -> the senders its file lists, accepted or not
        self.senders = frozenset()
        self.refresh_senders()
        kept.admit = lambda sender: sender in self.senders      # admit and project_of are read by the provider's reader thread: from memory only
        kept.project_of, kept.several = self.default_project, self.several
        self.recheck()      # which projects are served, before the first message comes
        chosen = kept.load_chosen()      # a restart keeps the choice of project
        self.chosen = Chosen(chosen or {}, self.choice_made)
        if chosen is None:      # which project the messages left were for cannot be told
            for entry in kept.left:
                if not entry.begun and (entry.several or self.several(entry.sender)):
                    kept.forget(entry)
        kept.save_chosen(self.chosen)

    def refresh_senders(self) -> None:
        for project in self.everyone:
            try:
                found = self.ops.config(project["path"])
                self.listed_by[project["id"]] = list(((found.get("messaging") or {}).get("senders") or {}).get(self.platform) or [])
            except Exception:      # noqa: BLE001 - a file that cannot be read now keeps what it listed before
                pass
        self.senders = frozenset(x for found in self.listed_by.values() for x in found)

    def default_project(self, sender: str):
        """The id of the project a line of the sender goes to when they chose none: the first served one that lists them, else the first that does."""
        return next((p["id"] for found in (self.projects, self.everyone) for p in found if sender in self.listed_by.get(p["id"], ())), None)

    def several(self, sender: str) -> bool:
        """Whether more than one project may list the sender; a project whose file was never read may."""
        return sum(1 for p in self.everyone if sender in self.listed_by.get(p["id"], [sender])) > 1

    def project_of(self, sender: str, listed: list) -> dict:
        """In a replay, the project the message was meant for, on any thread that works on it; `chosen` stays the person's own."""
        tracker = self.tracker()
        if tracker is not None and tracker.replay is not None and sender == tracker.entry.sender:
            found = next((p for p in listed if p["id"] == tracker.entry.project), None)
            if found is not None:
                return found
        return super().project_of(sender, listed)

    def choice_made(self, sender: str) -> None:
        tracker = self.tracker()
        if tracker is not None and tracker.replay is not None:
            tracker.chose, tracker.entry.project = True, self.chosen[sender]      # the messages after it in the replay follow the choice
        else:
            self.lose(sender)      # what still waits was typed before this choice, for another project perhaps
        self.kept.save_chosen(self.chosen)

    def lose(self, sender: str, after: int = 0) -> None:
        """The messages of a sender of several projects (now, or when they came) that came after entry `after` and were not begun are told of and
        never served: the project they were meant for is not known any more. It is written on disk first, so that no later start serves them either."""
        for entry in self.kept.left:
            if (entry.sender == sender and entry.seq > after and not entry.begun and entry.update is not None
                    and (entry.several or self.several(sender))):
                self.kept.forget(entry)

    def wait(self, entry: Entry) -> None:
        """Leave the entry to the replay of the next notice period, in the order the messages came."""
        entry.loaded = True
        if entry not in self.kept.left:
            self.kept.left.append(entry)
            self.kept.left.sort(key=lambda e: e.seq)

    def tracker(self):
        return getattr(self.scope, "kept", None)

    @contextlib.contextmanager
    def working_on(self, tracker):
        before = self.tracker()
        self.scope.kept = tracker
        try:
            yield
        finally:
            self.scope.kept = before

    # --- the handling of one update --------------------------------------------------------------------------------

    def handle_safely(self, update: dict) -> None:
        entry = getattr(update, "kept", None)
        if entry is None:
            return super().handle_safely(update)
        if (not entry.loaded and not entry.switch and not update.get("action")
                and any(e.switch and e.sender == entry.sender and e.seq < entry.seq for e in self.kept.left)):
            return self.wait(entry)      # a change of project that came before it still waits
        if not self.kept.begin(entry):
            self.log("a message could not be marked as begun; it is tried again at the next notice period")
            return self.wait(entry)
        tracker = Tracker(self.kept, entry, entry.at if entry.loaded else None)
        hold = tracker.hold()
        try:
            with self.working_on(tracker):
                super().handle_safely(update)
            if tracker.replay is not None and entry.switch and not tracker.chose:      # refused, or an error: still begun if a stop comes here
                self.lose(entry.sender, entry.seq)
            if tracker.strayed:
                tracker.cut = True
                self.wait(entry)
                self.owe(entry, "QUEUE_DEAD_LINE")
        except BaseException:      # a stop, or an error that ends the bridge: the handling did not return
            tracker.cut = tracker.cut or not tracker.handed
            raise
        finally:
            hold.release()

    def _handle(self, update: dict) -> None:
        """Inside `read_once`: the configuration this check reads is the one the handling reads."""
        tracker = self.tracker()
        if tracker is not None and tracker.replay is not None and tracker.entry.project is not None:
            if tracker.entry.project not in (p["id"] for p in self.projects_for(tracker.entry.sender)):
                tracker.strayed = True      # it changed since `serve` looked: nothing runs elsewhere, the sender is told
                return
        super()._handle(update)

    def start_job(self, project, op, call, queues=False, slot=None):
        tracker = self.tracker()
        if tracker is None:
            return super().start_job(project, op, call, queues, slot)
        hold, running = tracker.hold(), threading.Event()

        def held():
            running.set()
            tracker.handed = True
            try:
                with self.working_on(tracker):
                    return call()
            finally:
                hold.release()
        try:
            started = super().start_job(project, op, held, queues, slot)
        except BaseException as e:
            if isinstance(e, shell_kit.Stopping):      # the bridge swallows it: the line would vanish
                tracker.cut = True
            if not running.is_set():      # a signal inside Thread.start can leave the job at work: it releases its own hold
                hold.release()
            raise
        tracker.handed = True
        return started

    def reply(self, chat: str, text: str, project=None, guard=False, attachment=None):
        sent = super().reply(chat, text, project, guard, attachment)
        if sent is not True and self.stopping.is_set() and self.tracker() is not None:
            self.tracker().cut = True
        told = getattr(self.scope, "told", None)
        if sent is True and told is not None:
            told.add((chat, project and project["id"]))
        return sent

    def poll_once(self, timeout: int) -> int:
        """A provider that is polled (Telegram): keep the batch, then move the offset and handle. When an update cannot be kept (or its sender is
        not listed), handle first and move the offset after, as the bridge without a store does."""
        found = self.messenger.receive(self.ledger.offset, timeout)
        batch, safe = [], True
        for raw in found["updates"]:
            valid = providers.valid_update(raw)
            if valid is not None and valid["sender"] not in self.senders:
                self.refresh_senders()      # a sender the person added since the last tick
            entry = None if valid is None else self.kept.add(valid, raw.get("update_id"))
            if entry == DUPLICATE:
                self.log("a repeated update was dropped")
                continue
            if valid is not None and not isinstance(entry, Entry):
                safe = False
            batch.append(providers.Update(raw, entry) if isinstance(entry, Entry) else raw)
        if not safe:
            for update in batch:
                self.handle_safely(update)
        try:
            self.ledger.set_offset(found["next_offset"])
        except OSError as e:
            self.log(f"the ledger could not be written ({e.__class__.__name__})")
        if safe:
            for update in batch:
                self.handle_safely(update)
        return len(found["updates"])

    # --- lines that wait in the bridge -----------------------------------------------------------------------------

    def keep(self, project: dict, chat: str, text: str, entry=None, retry: bool = False, route_pass=None) -> bool:
        line = None
        if entry is not None:      # a line that was started and met a busy router
            line = entry["text"] if isinstance(entry["text"], Line) else None
        elif self.tracker() is not None:
            line = text = Line(text)
            line.tracker, line.key = self.tracker(), (chat, project["id"])
        if line is None:
            return super().keep(project, chat, text, entry, retry, route_pass)
        with self.lines_lock:
            line.hold, line.started = line.tracker.hold(), False
            self.lines[id(line)] = line
            kept = super().keep(project, chat, text, entry, retry, route_pass)
            if kept:
                line.tracker.handed = True
            else:
                del self.lines[id(line)]
        if not kept:
            line.hold.release()
        return kept

    def line(self, project: dict, chat: str, text: str, entry, *args, **more):
        waited = entry["text"] if entry is not None and isinstance(entry["text"], Line) else None
        if waited is None:
            return super().line(project, chat, text, entry, *args, **more)
        run = super().line(project, chat, str(text), entry, *args, **more)

        def call():
            with self.lines_lock:
                waited.started, hold = True, waited.hold
                self.lines.pop(id(waited), None)
            try:
                with self.working_on(waited.tracker):
                    run()
            finally:
                hold.release()
        return call

    def settle(self, told: set, only_told: bool = False) -> None:
        """Release the lines that left the queue without running (they expired, or the bridge stops); one whose chat was not told stays begun.
        With `only_told` the others are left for a later `settle`."""
        with self.lines_lock:
            with self.queue_lock:
                waiting = {id(e["text"]) for e in self.waiting}
            gone = [line for key, line in self.lines.items() if not line.started and key not in waiting and (line.key in told or not only_told)]
            for line in gone:
                del self.lines[id(line)]
        for line in gone:
            if line.key not in told:
                line.tracker.cut = True
            line.hold.release()

    def _drain(self) -> None:
        if not (self.waiting or self.lines):
            return
        with self.settle_lock, self.working_on(None):      # a line started here is not the current update's
            self.scope.told = told = set()
            try:
                super()._drain()
            finally:
                self.scope.told = None
                self.settle(told, only_told=self.stopping.is_set())      # at a stop, what this drain did not tell is close_queue's

    def tell_stopped(self, chat: str, project=None) -> None:
        try:
            with self.sentences_for(chat, project):
                if self.reply(chat, self.t("QUEUE_STOPPED", project=project, chat=chat), project) is True:
                    self.stop_told.add((chat, project and project["id"]))
        except Exception:  # best effort: the stop goes on, and the class says what failed, never the content
            self.log("a waiting line's chat could not be told of the stop: " + traceback.format_exc().strip().splitlines()[-1].split(":")[0])

    def close_queue(self) -> None:      # takes no lock that is held across a send: a drain that hangs never delays the stop
        try:
            super().close_queue()
        finally:
            self.settle(set(self.stop_told))      # a message that is not out by now counts as not told

    # --- the replay --------------------------------------------------------------------------------------------------

    def tick(self) -> None:
        self.refresh_senders()
        self.recheck()      # which projects are served now, for the replay
        self.replay()      # before the first cards of this start go out
        super().tick()

    def replay(self) -> None:
        session = getattr(self.messenger, "session", None)
        self.owed.clear()
        self.unsaid.clear()
        held = set()      # the senders of whom a message waits: none of theirs that came later overtakes it
        for entry in list(self.kept.left):
            if self.stopping.is_set() or (session is not None and not session.is_ready()):
                return
            try:
                if entry.sender not in self.senders and all(p["id"] in self.listed_by for p in self.everyone):
                    self.kept.left.remove(entry)      # no project lists the sender any more: nothing runs, nobody is told, nothing stays
                    self.kept.done(entry)
                elif entry.begun:
                    self.owe(entry, "KEPT_UNSURE")
                elif entry.update is None or not -FUTURE <= self.kept.clock() - entry.at <= bridge.QUEUE_WAIT:
                    self.owe(entry, "QUEUE_DEAD_LINE")
                elif entry.sender not in held:
                    self.serve(entry)
                    if entry in self.kept.left:
                        held.add(entry.sender)
            except bridge.Fatal:
                raise
            except Exception:      # noqa: BLE001 - one item never stops the others or the tick
                self.log("a kept message could not be looked at: " + traceback.format_exc().strip().splitlines()[-1].split(":")[0])

    def serve(self, entry: Entry) -> None:
        """Handle a kept update in the project it was meant for: the one the person chose, else the one their lines went to when it came. While
        that project is not served the entry waits (QUEUE_WAIT ends the wait); when it no longer lists the sender nothing runs and they are told."""
        sender = entry.sender
        wanted = self.chosen.get(sender) or entry.project
        if wanted is not None and wanted not in (p["id"] for p in self.projects_for(sender)):
            if wanted not in (p["id"] for p in self.everyone) or sender not in self.listed_by.get(wanted, [sender]):
                self.owe(entry, "QUEUE_DEAD_LINE")
            return
        entry.project = wanted
        self.kept.left.remove(entry)
        self.handle_safely(providers.Update(entry.update, entry))

    def owe(self, entry: Entry, key: str) -> None:
        """Say the sentence `key` to the entry's sender, once for each chat and sentence in a tick, and remove the entry. Only a chat that a served project
        lists is told; an entry that could not be told stays for a later tick, at most OWED seconds after its message came."""
        if entry.switch:      # a change of project that is not served: before its mark goes, what came after it is lost
            self.lose(entry.sender, entry.seq)
        if entry.update is not None or entry.switch:
            self.kept.forget(entry)
        listed = self.projects_for(entry.chat) if entry.sender == entry.chat else []
        if (entry.chat, key) not in self.owed | self.unsaid and listed:
            project = self.project_of(entry.chat, listed)
            with self.sentences_for(entry.chat, project):
                if self.reply(entry.chat, self.t(key, project=project), project) is True:
                    self.owed.add((entry.chat, key))
                else:
                    self.unsaid.add((entry.chat, key))
        if (entry.chat, key) in self.owed or self.kept.clock() - entry.at > OWED:
            self.kept.left.remove(entry)
            self.kept.done(entry)

    # --- a decision typed before the restart -----------------------------------------------------------------------

    def act(self, project: dict, chat: str, op: str, pending_id: int, card=None, note=None, text=None, typed_hash=None) -> None:
        """A typed decision of a replayed update names a number, not a card: when the chat's newest card of it was sent after the message came,
        nothing is decided and the card is sent once more."""
        tracker = self.tracker()
        if tracker is not None and tracker.replay is not None and card is None and op in ("approve", "reject", "release", "answer"):
            last = self.ledger.last_card(project["id"], pending_id, chat)
            if last is not None and not sent_before(last, tracker.replay):
                if self.resend(project, chat, pending_id, force=True):
                    self.keep_cards(chat, self.t("WORD_CARD_AGAIN", project=project), project)
                else:
                    self.reply(chat, self.t("NAT_DECISION_NO_CARD", project=project), project)
                return
        super().act(project, chat, op, pending_id, card, note, text, typed_hash)


def sent_before(card: dict, at: float) -> bool:
    try:
        return datetime.datetime.fromisoformat(card["sent_at"]).timestamp() < at
    except (KeyError, TypeError, ValueError):
        return False
