# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""A message that comes while the messaging bridge stops is told of, never served (LISTEN-STOP).

A provider that listens goes on handing messages over while a stop waits for the jobs, and saves its place: nobody would see them again. `StopBridge` handles none
of them. When the provider has closed, `finish` writes the chats of the listed senders whose messages are left, the chat alone and never a word of the message, to
`<state folder>/messaging-<platform>-untold.json` (0600), and the next start tells them QUEUE_STOPPED ("send it again") before its first cards. A chat whose
line the bridge already had (waiting, being started, read by the interpreter) and could not tell of the stop goes there too. Nothing is ever replayed, so nothing can be done twice or in another project.

A message sent while no provider listened comes as an update marked `missed`, with no word of it (Discord; DISCORD-GAP): its sender is told the same sentence, once.

A provider that is polled loses no message (its place is saved after the batch). Not covered: a kill or a crash, the one message whose handling
the signal cuts, and what the inbox drops when it is full. No log line holds a sender, a chat or a text. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import time
import uuid

import messaging_bridge as bridge

FILE = "messaging-{platform}-untold.json"
MAX_CHATS = 1000              # the newest are kept
MAX_AGE = 7 * 86400.0         # a chat that cannot be told is tried this long
MAX_BYTES = 1 << 20
RETRY = 3600.0                # seconds before a chat that could not be told is tried again: a send can go out and still count as failed


class StopBridge(bridge.Bridge):
    def __init__(self, *args, state_dir: str, wall=time.time, **more):
        super().__init__(*args, **more)
        self.untold_path, self.wall = os.path.join(state_dir, FILE.format(platform=self.platform)), wall
        self.tried = {}                    # chat -> when it last could not be told
        self.told = {}                     # chat -> the connection (`generation`) on which it was told
        self.untold = self.read_untold()   # chat -> when it was not answered

    # --- the file ------------------------------------------------------------------------------------------------

    def read_untold(self) -> dict:
        try:
            with os.fdopen(os.open(self.untold_path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
                data = json.loads(f.read(MAX_BYTES))
            return {chat: float(at) for chat, at in data.items() if type(at) in (int, float)}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError, ArithmeticError, AttributeError, RecursionError):
            self.log("the list of chats to tell after a stop could not be read; it is left out")
            return {}

    def note(self, text: str) -> None:
        """A log line that never ends a stop: whoever read the log may be gone already."""
        try:
            self.log(text)
        except (OSError, ValueError):
            pass

    def save_untold(self) -> None:
        """Atomic, mode 0600; no file when no chat is left. A failure is logged and leaves no file: the chats are still told while this process runs."""
        temporary = f"{self.untold_path}.{uuid.uuid4().hex}.tmp"
        try:
            left = sorted(dict(self.untold).items(), key=lambda item: item[1])[-MAX_CHATS:]
            if not left:
                if os.path.lexists(self.untold_path):
                    os.unlink(self.untold_path)
                return
            with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
                json.dump(dict(left), f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporary, self.untold_path)
        except OSError as e:
            self.note(f"the list of chats to tell after a stop could not be written ({e.__class__.__name__})")
            for path in (temporary, self.untold_path):      # an old list would tell a person who was told and served since; none tells nobody
                try:
                    os.unlink(path)
                except OSError:
                    pass

    # --- telling ---------------------------------------------------------------------------------------------------

    def said_stopped(self, chat: str, project=None) -> bool:
        """`Bridge.tell_stopped` (the sentence QUEUE_STOPPED, a failure logged), and whether it went out."""
        self.scope.replied = None      # this thread's own last piece sent (`Bridge.reply`)
        super().tell_stopped(chat, project)
        return self.scope.replied is not None

    def tell_stopped(self, chat: str, project=None) -> None:
        """A line the bridge already had: when the stop cannot tell its chat, the next start does."""
        self.untold[chat] = self.wall()      # first: a send that hangs is still under way when `finish` writes the file
        if self.said_stopped(chat, project):
            self.untold.pop(chat, None)

    def tell_untold(self, chat: str) -> bool:
        listed = self.projects_for(chat)
        if not listed or not self.said_stopped(chat, self.project_of(chat, listed)):
            return False
        self.told[chat] = getattr(getattr(self.messenger, "session", None), "generation", 0)
        self.tried.pop(chat, None)
        self.forget(chat)
        return True

    def forget(self, chat: str) -> None:
        self.untold.pop(chat, None)
        self.save_untold()

    def tick(self) -> None:
        """What a stop left is told before the cards, so that a card stays the last message of its chat."""
        if self.untold:
            self.recheck()      # a project accepted since the last look sends its first cards in this very tick
        for chat, at in list(self.untold.items()):
            if not abs(self.wall() - at) <= MAX_AGE:
                self.forget(chat)
            elif self.projects_for(chat) and not abs(self.wall() - self.tried.get(chat, 0.0)) < RETRY:
                self.tried[chat] = self.wall()
                self.tell_untold(chat)
        super().tick()

    def handle(self, update: dict) -> None:
        """A chat not told yet that writes is told first, or not at all: "send it again" after its new message was served would ask for that one twice."""
        chat = str(update.get("chat"))
        if update.get("missed") is True:
            return self.missed(chat) if chat == str(update.get("sender")) else None
        if chat in self.untold and not self.tell_untold(chat):
            self.forget(chat)
        super().handle(update)

    def missed(self, chat: str) -> None:
        """A message the provider found that was sent while nobody listened (`missed`, providers/messenger/README.md). A sentence already said on this connection
        covers it. With a newer line of the chat behind it nothing is said: "send it again" would ask for that one twice."""
        session = self.messenger.session
        with session.inbox_cv:
            newer = any(u.get("chat") == chat and u.get("action") is None and not u.get("missed") for u in session.inbox)
        if newer or not (self.projects_for(chat) or chat in self.aside.senders()) or self.told.get(chat) == session.generation:
            return
        self.untold[chat] = self.wall()
        if not abs(self.wall() - self.tried.get(chat, 0.0)) < RETRY:
            self.tried[chat] = self.wall()
            self.tell_untold(chat)
        if chat in self.untold:
            self.save_untold()

    # --- the stop --------------------------------------------------------------------------------------------------

    def finish(self) -> None:
        """After the provider closed: the listed senders (in their own private chat, as `Bridge._handle` admits them) whose messages are left go to the file."""
        session, listed = getattr(self.messenger, "session", None), set()
        for project in self.projects:      # one read for each project, however many strangers wrote
            try:
                listed.update((self.settings(project) or {"senders": ()})["senders"])
            except Exception:  # noqa: BLE001 - a configuration that cannot be read now lists nobody, and the stop goes on
                continue
        listed |= self.aside.senders()      # and those of a project set aside, as they were last read
        left = list(session.inbox) if session is not None else []      # the session's lock is not taken: a signal may have left it held
        unanswered = listed & {str(update.get("sender")) for update in left if str(update.get("chat")) == str(update.get("sender"))
                               and not (update.get("missed") and self.told.get(update["chat"]) == session.generation)}
        self.untold.update(dict.fromkeys(unanswered, self.wall()))
        self.save_untold()
        if unanswered:
            self.note(f"stopped with message(s) of {len(unanswered)} chat(s) not answered: they are told at the next start")
