#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The messaging bridge's part of a week published by hand (package PB29): each post's hand-over at its time, as separate messages, and the address a sender sends back.

At each tick of the bridge (`Bridge._tick`, `--notice-every`, 60 s by default; no scheduler job is made), for every served project, the operations layer says which hand-overs are due
(`handovers_due`). Each goes to the project's listed senders whose profile covers approving a post (`approve-effect-publish`), in their private chat, as separate messages with no button:

  1  what to do: the day, time and zone of the slot, where it goes, and the steps (post the caption with the image, post the first comment, reply with the post's address); `Late:`
     first when the slot has passed
  2  the caption, whole, alone: the post's text as the content file holds it
  3  the first comment, whole, alone, when the platform takes one and the post has one
  4  the image, as a file of its own (a document), only when its bytes hash to the sha256 the attach step recorded (runtime/messaging_post_image.py `send_image`, which hashes them
     again); otherwise a line says why and where to take it from

An app that is set to counts only gets message 1, with no caption, comment or image. Every message that went out is a record of the ledger of kind `handover`, so a reply to any of them is
the address of the post (runtime/messaging_turn.py row `reply`): `replied` asks the operations layer to record it (`handover_mark`), which checks the sender, the record and the address
against the platform's data file, and answers in one sentence. This module reads no file and no store, and logs no text, path, key or address.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import functools
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import messaging_cards as cards  # noqa: E402
import messaging_post_image  # noqa: E402
import messaging_provider as provider  # noqa: E402
import phrases  # noqa: E402

CHANNEL = "messaging"
SETTLE_WAIT = 1.0      # seconds a mark waits for the project's files, so that the loop is not held (SERVICE-STARTS)
KIND = "handover"      # the kind of a ledger record that is a message of a hand-over
EFFECT_KIND = "effect:publish"
REFUSED = "address_refused: "
WHY = {"changed": "HANDOVER_WHY_CHANGED", "missing": "HANDOVER_WHY_MISSING", "not_attached": "HANDOVER_WHY_NOT_ATTACHED", "other_image": "HANDOVER_WHY_OTHER_IMAGE",
       "app": "HANDOVER_WHY_APP"}
RECORDED = {"set": "HANDOVER_RECORDED", "already": "HANDOVER_RECORDED", "kept": "HANDOVER_RECORDED_KEPT", "no_row": "HANDOVER_RECORDED_NO_ROW",
            "unreadable": "HANDOVER_RECORDED_CALENDAR_UNREADABLE"}
REFUSAL_KEYS = {"not_an_address": "HANDOVER_REFUSED_NOT_AN_ADDRESS", "scheme": "HANDOVER_REFUSED_SCHEME", "host": "HANDOVER_REFUSED_HOST", "path": "HANDOVER_REFUSED_PATH",
                "no_form": "HANDOVER_REFUSED_NO_FORM"}


class Handovers:
    """The hand-overs of one bridge."""

    def __init__(self, bridge):
        self.bridge, self.begun = bridge, {}      # (project id, hand-over id) -> the chats a hand-over that is not marked yet reached

    # --- the tick ------------------------------------------------------------------------------------------------------

    def deliver(self) -> None:
        """Send what is due, for every served project. Nothing here ends the bridge: an error is logged by its class alone. An operations object without the helpers sends nothing."""
        bridge = self.bridge
        due = getattr(bridge.ops, "handovers_due", None)
        if due is None:
            return
        for project in bridge.projects:
            if bridge.marks.left.get(project["id"]):
                continue      # something that went out is not marked yet (`Reminders.deliver`, earlier in the tick, tries it once): nothing is sent again
            try:
                settings = bridge.settings(project)
                if not settings or not settings["senders"]:
                    continue
                chats = [c for c in settings["senders"]
                         if bridge.ops.operations.refusal("approve", CHANNEL, settings["policy"], EFFECT_KIND, sender=bridge.key(c)) is None]
                if not chats:
                    continue
                entries = due(project["path"], channel=CHANNEL)
            except Exception as e:      # noqa: BLE001 - a project that cannot be read is skipped; the next tick tries again
                bridge.log(f"the hand-overs could not be read ({e.__class__.__name__})")
                continue
            for entry in entries:
                try:
                    if entry["phase"] == "remind":
                        self.remind(project, chats, entry, settings)
                    else:
                        self.send_to(project, chats, entry, settings)
                except provider.MessengerError as e:
                    if e.kind == "not-configured":
                        raise
                    bridge.log(f"a hand-over could not be sent ({e.kind})")      # deferred: the next tick tries again
                except Exception as e:      # noqa: BLE001
                    bridge.log(f"a hand-over could not be sent ({e.__class__.__name__})")

    def send_to(self, project: dict, chats: list, entry: dict, settings: dict) -> None:
        """The hand-over `entry` to each chat; the chats where its first message went out are recorded as the ones it was sent to (none: the next tick tries again, until it is missed)."""
        bridge = self.bridge
        reached = self.begun.setdefault((project["id"], entry["id"]), [])      # kept when a fault cuts the round: the next tick goes on with the others
        for chat in chats:
            if bridge.key(chat) not in reached:
                self.hand_over(project, chat, entry["id"], settings, functools.partial(reached.append, bridge.key(chat)))
        del self.begun[(project["id"], entry["id"])]
        if reached:
            bridge.marks.mark(project, functools.partial(bridge.ops.handover_sent, project["path"], entry["id"], sent_to=reached, late=entry["phase"] == "send-late",
                                                         channel=CHANNEL, wait=SETTLE_WAIT))

    def remind(self, project: dict, chats: list, entry: dict, settings: dict) -> None:
        """One reminder, to each chat the hand-over was sent to (and that still may receive it), once: the record is marked when at least one went out."""
        bridge = self.bridge
        told = False
        for chat in chats:
            if bridge.key(chat) not in entry["sent_to"]:
                continue
            text = bridge.t("HANDOVER_REMIND", project=project, chat=chat, **self.when(project, chat, entry))
            try:
                told = self.say(project, chat, text, entry["id"]) is not None or told
            except provider.MessengerError as e:
                if e.kind == "not-configured":
                    raise
                bridge.log(f"a hand-over reminder could not be sent ({e.kind})")
        if told:
            bridge.marks.mark(project, functools.partial(bridge.ops.handover_reminded, project["path"], entry["id"], channel=CHANNEL, wait=SETTLE_WAIT))

    # --- one hand-over to one chat -------------------------------------------------------------------------------------

    def when(self, project: dict, chat: str, parts: dict) -> dict:
        """The fields {day, time, zone, place} a sentence about a hand-over needs, in the project's language."""
        bridge, slot = self.bridge, parts["slot_parts"]
        where = parts["platform"] if not parts.get("account_kind") else bridge.t("HANDOVER_WHERE_ACCOUNT", project=project, chat=chat, platform=parts["platform"],
                                                                              account_kind=parts["account_kind"])
        return {"day": bridge.t(phrases.WEEKDAY_KEYS[slot["weekday"]], project=project, chat=chat), "time": slot["time"], "zone": slot["zone"], "place": where}

    def say(self, project: dict, chat: str, text: str, handover_id: str, document=None):
        """One message of a hand-over, in the pieces the app takes, no button; each piece that went out is a ledger record of kind `handover`. Returns the id of the last
        piece, or None when the platform deferred it. A MessengerError of another kind is raised."""
        bridge, last = self.bridge, None
        for piece in cards.split(text, bridge.messenger.capabilities()["max_text"]):
            sent = bridge.deliver(chat, {"text": piece, "actions": [], "link": None, "document": document})
            self.record(project, chat, sent, handover_id)
            last = str(sent) if sent else last
        return last

    def record(self, project: dict, chat: str, sent, handover_id: str) -> None:
        """The ledger's record of a message that went out, so that a reply to it is the post's address."""
        if not sent:
            return
        try:
            self.bridge.ledger.add({"project": project["id"], "pending_id": None, "kind": KIND, "content_sha256": "", "chat": chat, "message_id": str(sent), "actions": {},
                                    "sent_at": self.bridge.clock(), "whole": False, "approvable": False, "blocked": None, "effect_word": None, "handover": handover_id})
        except OSError as e:
            self.bridge.log(f"the ledger could not be written ({e.__class__.__name__})")

    def hand_over(self, project: dict, chat: str, handover_id: str, settings: dict, out) -> bool:
        """The hand-over to one chat: True when its first message went out, and `out` was then called, whatever fails after it. False when it was refused or the platform
        deferred it (the next tick tries again)."""
        bridge = self.bridge
        try:
            parts = bridge.ops.handover_parts(project["path"], handover_id, channel=CHANNEL, sender=bridge.key(chat))
        except bridge.ops.OpsError as e:
            if getattr(e, "of_store", False):
                raise      # the store failed, nothing was refused: the chat gets it at a later tick
            bridge.log(f"a hand-over was refused ({e.__class__.__name__})")
            return False
        t = lambda key, **fields: bridge.t(key, project=project, chat=chat, **fields)      # noqa: E731
        fields = self.when(project, chat, parts)
        lines = [t("HANDOVER_LATE", time=fields["time"])] if parts["late"] else []
        lines.append(t("HANDOVER_HEAD", **fields))
        counts = settings["notices"] == "count"      # an app that is set to counts gets no word of the project (runtime/messaging_cards.py)
        if counts:
            lines.append(t("HANDOVER_COUNT_ONLY"))
        else:
            number = 1
            lines.append(t("HANDOVER_STEP_CAPTION_IMAGE" if parts["image"] is not None else "HANDOVER_STEP_CAPTION"))
            if parts["comment"]:
                lines.append(t("HANDOVER_STEP_COMMENT"))
                number += 1
            lines.append(t("HANDOVER_STEP_REPLY", n=number + 1))
            if parts["image_problem"]:
                lines.append(t("HANDOVER_IMAGE_NOT_SENT", why=t(WHY[parts["image_problem"]])))
            if parts["content_problem"]:
                lines.append(t("HANDOVER_NO_TEXT", content=parts["content"]))
        try:
            first = self.say(project, chat, "\n".join(lines), handover_id)
        except provider.MessengerError as e:
            if e.kind == "deferred":
                return False
            bridge.log(f"a hand-over could not be sent ({e.kind})")
            if e.kind == "not-configured":
                raise
            return False
        if first is None:
            return False
        out()
        if counts:
            return True
        try:
            if parts["caption"]:
                self.say(project, chat, parts["caption"], handover_id)
            if parts["comment"]:
                self.say(project, chat, parts["comment"], handover_id)
            if parts["image"] is not None:
                done = messaging_post_image.send_image(bridge, project, chat, parts["image"], settings, expected_sha256=parts["image_sha256"], key="HANDOVER_IMAGE")
                if done["state"] == "sent":
                    self.record(project, chat, done.get("message_id"), handover_id)
                else:
                    self.say(project, chat, t("HANDOVER_IMAGE_NOT_SENT", why=t(WHY["app"])), handover_id)
        except provider.MessengerError as e:
            bridge.log(f"a part of a hand-over could not be sent ({e.kind})")
            if e.kind == "not-configured":
                raise
            try:
                self.say(project, chat, t("HANDOVER_PIECE_FAILED"), handover_id)
            except provider.MessengerError:
                pass
        return True

    # --- the address sent back -----------------------------------------------------------------------------------------

    def replied(self, project: dict, chat: str, card: dict, text: str) -> None:
        """A reply to a message of a hand-over: `text` is the address of the post. The operations layer checks it and records it; the answer is one sentence."""
        bridge = self.bridge
        t = lambda key, **fields: bridge.t(key, project=project, chat=chat, **fields)      # noqa: E731
        try:
            found = bridge.ops.handover_mark(project["path"], card["handover"], text, channel=CHANNEL, sender=bridge.key(chat))
        except bridge.ops.OpsError as e:
            message = str(e)
            if message.startswith(REFUSED):
                key = REFUSAL_KEYS.get(message[len(REFUSED):], "HANDOVER_REFUSED_NOT_AN_ADDRESS")
                bridge.reply(chat, t(key), project)
            else:
                bridge.reply(chat, message, project, guard=True)
            return
        line = t(RECORDED[found["calendar"]], address=found["address"], status=found["status"] or "")
        if found.get("replaced"):
            line += " " + t("HANDOVER_REPLACED", old=found["replaced"])
        bridge.reply(chat, line, project)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
