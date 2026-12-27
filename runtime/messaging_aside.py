#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The projects the messaging bridge cannot read now (SERVICE-STARTS, #1532): one that fails is set aside, and the others are served whole.

A project is set aside when its settings cannot be read, whatever the error, and is looked at again at every notice period, and when one of its senders writes. While
it is aside nothing is read of it (a locked store costs its wait once, not once per message), nothing is done in it, and its waiting lines wait. A line, a tap or a reply
that is for it is answered with one sentence, and is never given to another project of the same person, except where nothing says who its people are (below).

Who is told is a sender the settings listed when they were last read well, or, for a store that is damaged since the start, a sender the settings file lists. That list
is memory only, and it only decides who reads a sentence with the project's name: every right is read from the accepted settings, as before. When neither can be read,
a card of the project that the chat was sent is the one thing that names a reader: a tap or a reply to it is answered, and a typed line of that sender goes to their other project.

What an answer was said to decides the project (CARD-CANCEL): the card that is tapped or replied to, and, for a bare word, the card that is the chat's last message.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import sys
import threading
import time

import card_words
import messaging_provider as provider
import natural
import phrases
import shell_kit

AGAIN = 5.0      # seconds in which a project that did not answer is not asked twice (a tick may look at the projects two times)


class Aside:
    def __init__(self, bridge, channel: str):
        self.bridge, self.channel = bridge, channel
        self.why = {}        # project id -> (a word of shell_kit.UNREAD, when it was set aside)
        self.known = {}      # project id -> {"senders": [...], "cfg": {what the phrase table reads}, "said": {sender: the language of their sentences}}
        self.lock = threading.Lock()

    # --- which projects ------------------------------------------------------------------------------------------

    def put(self, project: dict, error: Exception) -> None:
        bridge, word = self.bridge, shell_kit.problem_of(error, project["path"], self.bridge.ops.OpsError)
        with self.lock:
            first = project["id"] not in self.why
            self.why[project["id"]] = (word, time.monotonic())
            bridge.projects = [p for p in bridge.projects if p["id"] != project["id"]]
        if first and project["id"] not in self.known:
            self.from_file(project)

    def back(self, project: dict, found: dict) -> None:
        """The settings were read well: what to say to whom, for the day they cannot be read."""
        if found.get("accepted"):
            self.known[project["id"]] = self.facts(found)
        with self.lock:
            if getattr(self.bridge.scope, "looking", False):      # only a look of the bridge ends the time aside: a read that was late would leave the project told as fine and not served
                self.why.pop(project["id"], None)

    def facts(self, found: dict) -> dict:
        messaging, bridge = found.get("messaging") or {}, self.bridge
        senders = list((messaging.get("senders") or {}).get(bridge.platform) or [])
        said = {}
        for sender in senders:
            try:
                said[sender] = phrases.sentence_override(found, self.channel, bridge.key(sender))
            except Exception:      # noqa: BLE001 - the sentence is then in the project's language
                pass
        return {"senders": senders, "cfg": {"language": found.get("language"), "page_url": messaging.get("page_url")}, "said": said}

    def from_file(self, project: dict) -> None:
        """A project that was never read well here: the senders its settings file lists, when the file can be read (the damage is then in the store)."""
        try:
            raw = self.bridge.ops.project_config.load(project["path"])["raw"]
            senders = [s["id"] if isinstance(s, dict) else s for s in ((raw.get("messaging") or {}).get("senders") or {}).get(self.bridge.platform) or []]
            self.known[project["id"]] = {"senders": senders, "cfg": {"language": raw.get("language")}, "said": {}}
        except Exception:      # noqa: BLE001 - nobody can be told
            pass

    def just_waited(self, project: dict) -> bool:
        word, at = self.why.get(project["id"]) or (None, 0.0)
        return word == "busy" and time.monotonic() - at < AGAIN

    def of(self, sender: str) -> list:
        """The projects set aside now that list the sender, in the order given."""
        return [p for p in self.bridge.everyone if p["id"] in self.why and sender in (self.known.get(p["id"]) or {"senders": ()})["senders"]]

    def senders(self) -> set:
        return {s for ident in list(self.why) for s in (self.known.get(ident) or {"senders": ()})["senders"]}

    # --- a person writes -----------------------------------------------------------------------------------------

    def look(self, sender: str) -> None:
        """A sender writes: their projects are read again now, so that a repaired one answers at once (one whose store does not answer waits for the notice period)."""
        if any(self.why.get(p["id"], ("busy",))[0] != "busy" for p in self.of(sender)):
            self.bridge.recheck(again=False)

    def said_to(self, update: dict, chat: str, read=None):
        """The ledger's record of the card this update was said to, or None: the card tapped, the card replied to, or, for a bare word, the card that is the chat's last message.
        `read` is the line's own reader of a message's record (`messaging_turn.Turn.record`), so that a line reads each record once."""
        ledger = self.bridge.ledger
        if update.get("action"):
            return ledger.by_action(chat, update["action"])
        if update.get("reply_to"):
            return read(str(update["reply_to"]))
        text, last = update.get("text") or "", self.bridge.last_sent.get(chat)
        return read(last) if last and (natural.only_answers(text) or card_words.card_word(text)) else None

    def meant(self, update: dict, sender: str, chat: str, listed: list, read):
        """The project set aside that this update is for, or None: the one of the card it was said to, else the one `/project` names, else the one the sender chose, else the first."""
        if not self.why:
            return None      # nothing is aside: the ledger is not read here, so that a line reads each record once
        card = self.said_to(update, chat, read)
        if card is not None:      # an answer to a card is about that card's project and no other, whoever is listed now
            return next((p for p in self.bridge.everyone if p["id"] == card["project"] and p["id"] in self.why), None)
        held = self.of(sender)
        if not held:
            return None
        words = (update.get("text") or "").split()
        if listed and words and words[0].lower() == "/project":
            named = " ".join(words[1:]).lower()
            return next((p for p in held if named in (p["name"].lower(), p["id"])), None)      # any other name is the way to another project
        serves = {p["id"] for p in held + listed}
        order = [p for p in self.bridge.everyone if p["id"] in serves]
        first = next((p for p in order if p["id"] == self.bridge.chosen.get(sender)), order[0])
        return first if any(p is first for p in held) else None

    def sentence(self, project: dict) -> str:
        """The sentence that a project cannot be opened, in its language as it was last read."""
        return phrases.text("PROJECT_ASIDE", (self.known.get(project["id"]) or {}).get("cfg") or {}, name=project["name"])

    def tell(self, project: dict, chat: str, others=False) -> None:
        """One sentence: the project cannot be opened, and nothing was done."""
        known = self.known.get(project["id"]) or {}
        with phrases.scope((known.get("said") or {}).get(chat)):
            text = self.sentence(project)
            self.bridge.reply(chat, text + (" " + phrases.text("PROJECT_ASIDE_OTHERS", known.get("cfg") or {}) if others else ""))

    def answer(self, update: dict, sender: str, chat: str, listed: list, read) -> bool:
        """Whether the update was for a project set aside: nothing is done with it, and its sender is told. A sender the project no longer lists is told nothing."""
        if not ((update.get("text") or "").strip() or update.get("action") or update.get("attachments") or update.get("text_length")):
            return False      # nothing to answer
        project = self.meant(update, sender, chat, listed, read)
        if project is None:
            return False
        if update.get("action_ref"):
            try:
                self.bridge.messenger.ack(update["action_ref"])
            except provider.MessengerError as e:
                self.bridge.log(f"a button could not be acknowledged ({e.kind})")
        known = self.known.get(project["id"])
        if known is not None and sender not in known["senders"]:
            self.bridge.log(self.bridge.DROPPED)
        else:
            self.tell(project, chat, bool(listed))
        return True

    def failed(self, project, chat: str, error: Exception, done: bool = False) -> bool:
        """For a refusal of the operations layer in the middle of a line: True when its project cannot be read, and then the chat was told that, in place of the error's own
        words. `done`: something of the line was carried out already, so it may not be finished. A refusal of the store is looked into now: the project may just have failed."""
        if project is None:
            return False
        if getattr(error, "of_store", False) and project["id"] not in self.why:
            try:
                self.bridge.settings(project)
            except self.bridge.ops.OpsError:
                pass
        if project["id"] not in self.why:
            return False
        if done:
            self.broke(chat, project)
        else:
            self.tell(project, chat)
        return True

    # --- a line that broke ----------------------------------------------------------------------------------------

    def broke(self, chat: str, project=None) -> None:
        """A fault ended a line: a listed sender is told, once, that it may not be finished. It never raises."""
        bridge = self.bridge
        try:
            if chat not in self.senders() and not any(chat in k["senders"] for k in list(self.known.values())):
                return
            known = self.known.get((project or {}).get("id")) or next(k for k in list(self.known.values()) if chat in k["senders"])
            with phrases.scope(known["said"].get(chat)):
                bridge.reply(chat, phrases.text("LINE_BROKE", known["cfg"]))
        except Exception as e:      # noqa: BLE001
            bridge.log(f"a chat could not be told of a fault ({e.__class__.__name__})")

    def told(self, project: dict, chat: str, call):
        """`call`, a job of a line: when it breaks, its chat is told."""
        def run():
            try:
                return call()
            except Exception:
                self.broke(chat, project)
                raise
        return run


class Marks:
    """What went out and could not be marked as sent, because the project failed in between: no reminder and no hand-over of the project goes out before it is marked,
    so that none goes out twice; cards and publications still go out. Memory only: a bridge that ends before the project is repaired sends those once more."""

    def __init__(self, bridge):
        self.bridge, self.left = bridge, {}      # project id -> [a call that marks one]

    def mark(self, project: dict, call) -> None:
        """`call` now; when it fails, the later ticks try it."""
        try:
            call()
        except Exception:
            self.left.setdefault(project["id"], []).append(call)
            raise

    def settle(self, project: dict) -> None:
        """Mark what is left of the project; an error of the project is raised, and nothing of it is sent in this tick."""
        waiting = self.left.get(project["id"]) or []
        while waiting:
            try:
                waiting[0]()
            except self.bridge.ops.OpsError as e:
                if e.code != 1 or getattr(e, "busy", False):      # busy files refuse nothing: the mark waits
                    raise
                self.bridge.settings(project)      # raises while the project cannot be read: the mark waits. Else it was refused: the item is no longer there to mark
                self.bridge.log("what went out could not be marked: the project refused the record")
            waiting.pop(0)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
