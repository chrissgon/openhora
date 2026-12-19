#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The notices of a scheduled publication on a messaging app (package PB18, REQ-15 and REQ-16): at each tick of the bridge, for every served project, the
records the job left in <data dir>/publish-notices/pending/ (runtime/publish_notice.py) are sent to the project's listed senders, and each is moved to
sent/ once every sender was told.

  After a publication  one line with the post's key and its address as the publisher printed it (when the address is in the platform's form). No button.
  After a failure      one line with the key, the closed code and the next step. Nothing more is published for that key until the person acts.
  After a missed job   the same, and the question "publish now, or at the next free slot of the week?" (EDGE-15).
  After a week is prepared (PB22)  the week's summary (runtime/week_summary.py): one line per post with its slot, its first line and whether it has a card, and
                       what was not read. It approves nothing; each post is approved on its own card.

A notice is a notice and never an effect (it asks to publish nothing and carries no action): it goes only to the senders the project's accepted
configuration lists for the platform (`bridge.settings`), read at the moment of sending, that may read what waits. Delivery is at least once: a record
whose send failed or was deferred stays pending and is tried again at the next tick; a sender already told is not told again (`told`, in memory).

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phrases  # noqa: E402
import publish_notice  # noqa: E402
import week_summary  # noqa: E402


class Notices:
    """The publication notices of one bridge."""

    def __init__(self, bridge):
        self.bridge = bridge
        self.told = set()      # (path of a record, chat): a sender already told about it

    def deliver(self) -> None:
        """Send what is waiting, for every served project. Nothing here ends the bridge: an error is logged by its class alone."""
        bridge = self.bridge
        for project in bridge.projects:
            try:
                settings = bridge.settings(project)
            except Exception as e:      # noqa: BLE001 - a project that cannot be read is skipped; the next tick tries again
                bridge.log(f"publication notices could not be read ({e.__class__.__name__})")
                continue
            if not settings or not settings["senders"]:
                continue
            try:
                data_dir = bridge.ops.config(project["path"])["data_dir"]
            except Exception:      # noqa: BLE001 - no readable configuration: no data folder, so nothing was scheduled for this project
                continue
            chats = [c for c in settings["senders"] if bridge.ops.operations.permitted("pending", "messaging", settings["policy"], None, bridge.key(c))]
            for path, record in publish_notice.pending(data_dir):
                try:
                    done = bool(chats) and all(self.tell(project, chat, path, record) for chat in chats)
                except Exception as e:      # noqa: BLE001
                    bridge.log(f"a publication notice could not be sent ({e.__class__.__name__})")
                    continue
                if done:
                    try:
                        publish_notice.mark_sent(data_dir, path)
                        self.told = {t for t in self.told if t[0] != path}
                    except OSError as e:
                        bridge.log(f"a publication notice could not be marked sent ({e.__class__.__name__})")
            for path, record in week_summary.pending(data_dir):
                try:
                    done = bool(chats) and all(self.tell_summary(project, chat, path, record) for chat in chats)
                except Exception as e:      # noqa: BLE001
                    bridge.log(f"a week's summary could not be sent ({e.__class__.__name__})")
                    continue
                if done:
                    try:
                        week_summary.mark_sent(data_dir, path)
                        self.told = {t for t in self.told if t[0] != path}
                    except OSError as e:
                        bridge.log(f"a week's summary could not be marked sent ({e.__class__.__name__})")

    def tell(self, project: dict, chat: str, path: str, record: dict) -> bool:
        """Whether `chat` has been told about the record (now, or before)."""
        if (path, chat) in self.told:
            return True
        bridge = self.bridge
        key, fields = publish_notice.phrase(record)
        text = bridge.t(key, project=project, chat=chat, **fields)      # the project's language is read by `t` from the project and the chat
        if record["status"] == "failed":
            text += "\n" + bridge.t(publish_notice.next_key(record), project=project, chat=chat)
        sent = bridge.reply(chat, text, project)
        if sent is True:
            self.told.add((path, chat))
            return True
        return False

    def tell_summary(self, project: dict, chat: str, path: str, record: dict) -> bool:
        """Whether `chat` has been told the week's summary (now, or before): its lines in the project's language, in one message, with no button. It
        approves nothing: each post is approved on its own card."""
        if (path, chat) in self.told:
            return True
        bridge, text = self.bridge, []
        for key, fields in week_summary.lines(record):
            said = {}
            for name, value in fields.items():
                said[name[:-4] if name.endswith("_key") else name] = bridge.t(value, project=project, chat=chat) if name.endswith("_key") else value
            text.append(bridge.t(key, project=project, chat=chat, **said))
        sent = bridge.reply(chat, "\n".join(text), project)
        if sent is True:
            self.told.add((path, chat))
            return True
        return False


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
