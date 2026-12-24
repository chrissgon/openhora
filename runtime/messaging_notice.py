#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The notice to each sender and the line it holds (package 1c, issue #1071; limit L63): nothing written in words leaves before the person was told where it goes.

`Notices(bridge)` is what the messaging bridge holds. When a free line of a sender who was not told would go to a model, the bridge `hold`s it: the line waits here, in memory only, and the
notice goes to the chat with its two buttons (or the two words that stand for them). It is the chat's last message, so that a "yes" after it answers it and no card.

  hold(project, chat, text, card)   keep this line and send the notice; a line that loses its place is told so (CONV_NOTSENT). `card` is the ledger's record of the card the line changes, else None
  again(project, chat)              send the notice once more (a word received before the notice was delivered answers nothing)
  answer(project, chat, rec, word)  "continue" sends the held line, "off" drops it and does what /conversation off does; `rec` is the notice's ledger record
  read_normally(project, chat)      a free line received after the delivery is read as usual: the held one is dropped and the sender told
  dropped_by_off(project, chat)     /conversation off was typed: the line held for this project is dropped; True when there was one
  sweep()                           forget a line held longer than HELD_SECONDS

What is held is the line, one for each chat, for ten minutes: never in a log, a store, a queue or a file, and lost on a restart. The sender is told about a line that was not sent; the record of who was
told (the store's cursor, runtime/conversation.py) holds digests and a time.

A `messaging_*` module may not import the operations layer: this one takes the bridge and asks it. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import threading

import messaging_provider as provider

HELD_SECONDS = 600.0      # as the draft of a reminder (NR-1)
KIND = "conversation-notice"      # the ledger's kind of the notice; it is no decision card (messaging_bridge.NOT_DECISION)


class Notices:
    def __init__(self, bridge):
        self.bridge = bridge
        self.held = {}      # chat -> {"project", "text", "card", "card_pending", "at" (the bridge's monotonic clock)}; memory only
        self.lock = threading.Lock()      # the update thread and the job threads both hold lines

    def _take(self, chat: str):
        with self.lock:
            return self.held.pop(chat, None)

    def _current(self, chat: str):
        """The line that waits, or None (one that waited too long is gone)."""
        with self.lock:
            found = self.held.get(chat)
            if found is not None and self.bridge.monotonic() - found["at"] > HELD_SECONDS:
                del self.held[chat]
                return None
            return found

    def not_sent(self, project: dict, chat: str) -> None:
        self.bridge.reply(chat, self.bridge.t("CONV_NOTSENT", project=project), project)

    def hold(self, project: dict, chat: str, text: str, card=None) -> None:
        bridge = self.bridge
        older = self._current(chat)
        pending = card.get("pending_id") if card else bridge.waiting_card(project, chat)
        if pending is None and older is not None and older["project"]["id"] == project["id"]:
            pending = older["card_pending"]      # the notice is the last message now: the card that waited before it is the one that comes back
        with self.lock:
            self.held[chat] = {"project": project, "text": text, "card": dict(card) if card else None, "card_pending": pending, "at": bridge.monotonic()}
        if older is not None:
            self.not_sent(older["project"], chat)      # before the notice, which stays the last message
        self._send(project, chat, pending)

    def again(self, project: dict, chat: str) -> None:
        held = self._current(chat)
        self._send(project, chat, held["card_pending"] if held else None)

    def _send(self, project: dict, chat: str, card_pending) -> None:
        """Send the notice as `ask_plan` sends its question. Only a delivery the platform confirmed makes the sender told; after any other end the line stays held and the next free line sends it again."""
        bridge = self.bridge
        key = bridge.key(chat)
        try:
            company = bridge.ops.conversation_company(project["path"])
        except bridge.ops.OpsError as e:
            bridge.oops(chat, e, project)
            return
        if company is None:      # no sentence for the route: the person cannot be told, so nothing is sent
            bridge.reply(chat, bridge.t("CONV_NA", project=project), project)
            return
        caps = bridge.messenger.capabilities()
        head = bridge.t("CONV_NOTICE", project=project, company=company)
        labels = [bridge.t("CONV_BTN_CONTINUE", project=project), bridge.t("CONV_BTN_OFF", project=project)]
        text = head + " " + bridge.t("CONV_NOTICE_TAP", project=project)
        limit = int(caps.get("max_button_label") or 0)
        buttons = bool(caps.get("buttons") and int(caps.get("max_buttons") or 0) >= 2 and not caps.get("actions_need_reply") and len(text) <= int(caps.get("max_text") or 0)
                       and (not limit or all(len(label) <= limit for label in labels)))
        actions, sent = {}, None
        if buttons:
            seq = bridge.ledger.next_seq()
            yes, no = f"{seq}:conv-continue", f"{seq}:conv-off"
            actions = {yes: "continue", no: "off"}
            try:
                sent = bridge.deliver(chat, {"text": text, "actions": [{"id": yes, "label": labels[0]}, {"id": no, "label": labels[1]}], "link": None, "document": None})
            except provider.MessengerError as e:
                if e.kind != "deferred":
                    bridge.log(f"the notice could not be sent ({e.kind})")
            bridge.last_message[chat] = str(sent) if sent else None
        else:
            text = head + " " + bridge.t("CONV_NOTICE_WORDS", project=project)
            bridge.scope.replied = None
            if bridge.reply(chat, text, project) is True:
                sent = getattr(bridge.scope, "replied", None)
        if not sent:
            return
        at = bridge.wall()
        try:
            bridge.ledger.add({"project": project["id"], "pending_id": None, "kind": KIND, "content_sha256": "", "chat": chat, "message_id": str(sent), "actions": actions,
                               "sent_at": bridge.clock(), "whole": True, "approvable": False, "blocked": None, "effect_word": None, "delivered": at, "card_pending": card_pending})
        except OSError as e:
            bridge.log(f"the ledger could not be written ({e.__class__.__name__})")
            return      # with no record no answer can be read: the sender is not marked as told, and the next free line sends the notice again
        try:
            bridge.ops.conversation_told(project["path"], key, at)
        except bridge.ops.OpsError as e:
            bridge.oops(chat, e, project)

    def answer(self, project: dict, chat: str, rec: dict, word: str) -> None:
        if word == "off":
            self._off(project, chat, rec)
        else:
            self._continue(project, chat)

    def _off(self, project: dict, chat: str, rec: dict) -> None:
        bridge = self.bridge
        held = self._current(chat)
        dropped = self.dropped_by_off(project, chat)
        bridge.conversation_reply(project, chat, "off")
        if dropped:
            self.not_sent(project, chat)
        pending = (held["card_pending"] if dropped else None) or rec.get("card_pending")
        if pending is not None:
            bridge.resend(project, chat, pending, force=True)      # the card that waited comes back, and is the last message again

    def dropped_by_off(self, project: dict, chat: str) -> bool:
        held = self._current(chat)
        if held is None or held["project"]["id"] != project["id"]:
            return False
        self._take(chat)
        return True

    def _continue(self, project: dict, chat: str) -> None:
        """Send the held line from the place that held it, as received now (the caller holds the answer's moment). A line of another project goes on waiting for its own notice."""
        bridge = self.bridge
        held = self._current(chat)
        if held is None or held["project"]["id"] != project["id"]:
            self.not_sent(project, chat)
            return
        self._take(chat)
        text, card = held["text"], held["card"]
        try:
            if bridge.ops.exact_answer(project["path"], bridge.key(chat), text):      # a list came after the line was held: a "2" could be read against it
                self.not_sent(project, chat)
                return
            if card is None:
                bridge.decide(project, chat, text)
                return
            item = bridge.ops.pending(project["path"], pending_id=card["pending_id"])
        except bridge.ops.OpsError as e:
            bridge.oops(chat, e, project)
            return
        if item.get("status", "open") != "open" or bridge.card_hash(item) != card["content_sha256"] or not bridge.revise_waiting(card, None, text, "text", [project], chat):
            self.not_sent(project, chat)

    def read_normally(self, project: dict, chat: str) -> None:
        held = self._current(chat)
        if held is not None:
            self._take(chat)
            self.not_sent(held["project"], chat)

    def sweep(self) -> None:
        with self.lock:
            for chat in [c for c, held in self.held.items() if self.bridge.monotonic() - held["at"] > HELD_SECONDS]:
                del self.held[chat]
