# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""What a messaging app said it did not deliver (CLOUD-FAILED): the record of it, the sentence a person reads, and when it is over.

A platform may accept a message and say later that it was not delivered. A provider that listens then writes the event `undelivered`
({"code": <the platform's own number, or null>, "cause": <a word of CAUSES>}), and `delivered` ({"still": [the codes that still fail]}) once a message sent
after the failure arrived (providers/messenger/README.md). `ListenSession.take` hands both to a `Deliveries` of this module.

One file, <state folder>/messaging-<platform>-delivery.json, mode 0600: {"version": 1, "platform", "entries": [...]}, at most ENTRIES_MAX entries. An
entry is a run of one failure: {"code", "cause", "since", "last", "count", "until", "text"}, the times in UTC, `until` null while it lasts and `text` the
sentence. A message that fails for the same code as an open entry changes that entry and adds none. The file and the log hold no text of a message, no phone
number and no chat: the events carry none, and nothing else of an event is kept.

The log gets one line for a run of a failure, at most one an hour for a code (a run that begins within the hour gets its line at the first failure after it), and
one when a failure it told of is over. A record that cannot be written is tried again every minute, since what ends a failure is said only once.

Who reads it: the local service (`delivery` in the state of the bridge, runtime/service_bridge.py) and `scripts/doctor.py --unattended`, which reads the file
itself. The person is never told on the app: the app is what fails. Nothing here sends a message again.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import uuid

VERSION = 1
FILE = "messaging-{platform}-delivery.json"
SET_ASIDE = ".unreadable"   # what a record that could not be read is renamed to; the next one replaces it
ENTRIES_MAX = 20
LOG_EVERY = 3600.0          # the seconds between two log lines of one code
WRITE_AGAIN = 60.0          # the seconds before a record that could not be written is tried again
LOGGED_MAX = 100            # the codes whose last log line is remembered
CODE_MAX = 10 ** 9
# cause -> (whether it reaches everyone the number writes to, what the person can look at). The words are the protocol's: a provider maps its platform's codes to them.
CAUSES = {
    "payment": (True, "Check the payment method of the messaging account: it may be missing, declined or over its limit."),
    "account": (True, "The app has limited or closed the messaging account. Open the account's page and read what it says."),
    "number": (True, "Check the number that sends the messages: it may be unregistered, removed or waiting for its name to be approved."),
    "access": (True, "The access openhora was given to the messaging account has ended or is not enough. Give it a new one."),
    "limit": (True, "The app is holding back this number because of complaints or too many messages. Open the account's page and check the number's quality."),
    "rate": (True, "Too many messages were sent in a short time. Wait some minutes."),
    "service": (True, "The app itself has a problem. Wait some minutes, and check its status page if it goes on."),
    "rate-person": (False, "Too many messages were sent to the same person in a short time. Wait some minutes."),
    "country": (False, "The messaging account may not write to people in that person's country. Open the account's page and read what it says."),
    "person": (False, "Check the person's number, that they have the app up to date, and that they accepted its terms and are not blocked."),
    "held": (False, "The app chose not to deliver this message to that person now. Wait a day, or ask them to write first."),
    "template": (False, "The reminder message set up in the messaging account was refused. Open the account's page and check that it is approved."),
    "content": (False, "The app did not take the message as openhora wrote it. This is a fault of openhora: report it with the code."),
    "unknown": (False, ""),
}
ONE_PERSON = ("rate-person", "country", "person", "held")      # the causes that are about who was written to


def stamp(when: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(when))


def app_name(platform: str) -> str:
    """The app as a person calls it: the platform's first word, and WhatsApp with its own capital."""
    word = platform.split("-")[0]
    return "WhatsApp" if word == "whatsapp" else word.capitalize()


def said(platform: str, entry: dict) -> str:
    """The sentence of an entry: what was not delivered, since when, how many, what to look at and the platform's code. That the app does not deliver is said only
    of a failure that reaches everyone: a person who blocked the number is one message to one person."""
    everyone, look = CAUSES[entry["cause"]]
    app, count, code = app_name(platform), entry["count"], entry["code"]
    since = entry["since"][:16].replace("T", " ") + " UTC"
    if everyone:
        start = f"{app} is not delivering messages since {since} ({count} so far)."
    else:
        whom = (" to one person" if count == 1 else " to one person or more") if entry["cause"] in ONE_PERSON else ""
        start = (f"A message{whom} was not delivered since {since}." if count == 1 else f"{count} messages{whom} were not delivered since {since}.")
    if code is None:
        meaning = f"{app} gave no code."
    else:
        meaning = f"{app} gave the code {code}." + (f" Its meaning is in {app}'s own help." if entry["cause"] == "unknown" else "")
    return " ".join(part for part in (start, look, meaning, "What was not delivered is not sent again.") if part)


def path_of(folder: str, platform: str) -> str:
    return os.path.join(folder, FILE.format(platform=platform))


def _code_ok(code) -> bool:
    return code is None or (type(code) is int and 0 <= code < CODE_MAX)


def _entry_ok(entry) -> bool:
    return (isinstance(entry, dict) and _code_ok(entry.get("code")) and isinstance(entry.get("cause"), str) and entry["cause"] in CAUSES and type(entry.get("count")) is int
            and isinstance(entry.get("since"), str) and isinstance(entry.get("last"), str) and isinstance(entry.get("text"), str)
            and "until" in entry and (entry["until"] is None or isinstance(entry["until"], str)))


def read(folder: str, platform: str) -> list:
    """The entries of the record: [] when there is none. ValueError or OSError when the file is there and cannot be read as one."""
    try:
        with open(path_of(folder, platform), encoding="utf-8") as f:
            found = json.load(f)
    except FileNotFoundError:
        return []
    entries = found.get("entries") if isinstance(found, dict) and found.get("version") == VERSION else None
    if not isinstance(entries, list) or not all(_entry_ok(e) for e in entries):
        raise ValueError("not a record of this version")
    return entries


def failing(folder: str, platform: str) -> list:
    """What is not being delivered now, for the state of the bridge: [{"code", "cause", "since", "last", "count"}], [] for nothing or an unreadable record."""
    try:
        return [{k: e[k] for k in ("code", "cause", "since", "last", "count")} for e in read(folder, platform) if e.get("until") is None]
    except (OSError, ValueError):
        return []


class Deliveries:
    """What writes the record, one per bridge, called by the thread that reads the provider's output. A record that cannot be read or written never stops the bridge."""

    def __init__(self, folder: str, platform: str, log, clock=time.time, write_again=WRITE_AGAIN):
        self.write_again, self.timer = write_again, None
        self.folder, self.platform, self.log, self.clock = folder, platform, log, clock
        self.lock = threading.Lock()
        self.logged = {}                 # what -> when its last line was written
        self.told = set()                # the codes of the open entries whose start is in the log
        try:
            self.entries = read(folder, platform)
        except (OSError, ValueError) as e:
            self.entries = []
            try:
                os.replace(path_of(folder, platform), path_of(folder, platform) + SET_ASIDE)
            except OSError:
                pass            # the next write replaces it
            log(f"the record of what was not delivered could not be read: it is set aside and starts again ({e.__class__.__name__})")

    def take(self, event: dict) -> bool:
        """One event of the provider, `undelivered` or `delivered`. False, and nothing kept, when it is not one."""
        with self.lock:
            if event.get("event") == "undelivered":
                if not _code_ok(event.get("code")):
                    return False
                cause = event.get("cause")
                self._failed(event.get("code"), cause if isinstance(cause, str) and cause in CAUSES else "unknown")
                return True
            still = event.get("still")
            if event.get("event") != "delivered" or not isinstance(still, list) or not all(_code_ok(c) for c in still):
                return False
            self._arrived(still)
            return True

    def _failed(self, code, cause: str) -> None:
        now = self.clock()
        entry = next((e for e in self.entries if e["until"] is None and e["code"] == code), None)
        if entry is None:
            entry = {"code": code, "cause": cause, "since": stamp(now), "last": stamp(now), "count": 0, "until": None}
            self.entries.append(entry)
        entry.update(cause=cause, last=stamp(now), count=entry["count"] + 1)
        entry["text"] = said(self.platform, entry)
        while len(self.entries) > ENTRIES_MAX:      # the oldest that is over goes first
            self.entries.remove(next((e for e in self.entries if e["until"] is not None), self.entries[0]))
        self._write()
        if code not in self.told and self._line(code, entry["text"]):
            self.told.add(code)

    def _arrived(self, still: list) -> None:
        over = [e for e in self.entries if e["until"] is None and e["code"] not in still]
        if not over:
            return
        now = stamp(self.clock())
        for entry in over:
            entry["until"] = now
        self._write()
        if self.told & {e["code"] for e in over}:
            self.told -= {e["code"] for e in over}
            left = any(e["until"] is None for e in self.entries)
            self.log(f"messages sent through {self.platform} are being delivered again" + (", but not all: another failure goes on" if left else ""))

    def _line(self, what, text: str) -> bool:
        now = self.clock()
        if what in self.logged and 0 <= now - self.logged[what] < LOG_EVERY:
            return False
        if len(self.logged) >= LOGGED_MAX:
            self.logged.clear()
        self.logged[what] = now
        self.log(text)
        return True

    def _retry(self) -> None:
        with self.lock:
            self.timer = None
            self._write()

    def _write(self) -> None:
        path = path_of(self.folder, self.platform)
        temporary = f"{path}.{uuid.uuid4().hex}.tmp"
        try:
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump({"version": VERSION, "platform": self.platform, "entries": self.entries}, f, indent=1)
                os.replace(temporary, path)
            except BaseException:
                try:
                    os.unlink(temporary)
                except OSError:
                    pass
                raise
        except OSError as e:
            self._line("write", f"the record of what was not delivered could not be written ({e.__class__.__name__})")
            if self.timer is None:
                timer = threading.Timer(self.write_again, self._retry)
                timer.daemon = True
                try:
                    timer.start()
                    self.timer = timer
                except RuntimeError:        # no thread can start: the next event tries again
                    pass


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
