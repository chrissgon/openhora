#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The recording checklist (package VQ-P10c, issue #1066): what to check before recording a video, each item a fault that occurred in a real raw recording,
written as the project's language. It is advice: nothing here checks, measures or refuses a recording, and no step, render or upload reads it.

  video_checklist(project, channel=None)                                  the operation `video-checklist`: the version, the title, the items, the advice and the text as lines (terminal and page)
  video_phone_checklist(project, channel=None, sender=None, mark=None)    the messaging bridge's helper (not an operation): whether a sender who holds `media-phone` is due the checklist, and
                                                                          the record that it was sent, once per sender, project and version (a store cursor named by a hash of the sender's key)

`CHECKLIST_VERSION` is raised by hand when an item's text, the list or its order changes; runtime/tests/test_media_checklist.py pins the hash of the items to it.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import ops_core as core  # noqa: E402
import ops_media  # noqa: E402
import ops_media_phone  # noqa: E402
import phrases  # noqa: E402

CHECKLIST_VERSION = 1
ITEMS = ("VID_CHECKLIST_FACE", "VID_CHECKLIST_HANDS", "VID_CHECKLIST_BACKGROUND", "VID_CHECKLIST_LIGHT")
SENT = "video-checklist:sent:"             # the cursor prefix; the name stays within the store's 128 characters and holds no identifier


def _lines(cfg: dict) -> dict:
    """The checklist in the project's language."""
    title = phrases.text("VID_CHECKLIST_TITLE", cfg)
    items = [phrases.text(key, cfg) for key in ITEMS]
    advice = phrases.text("VID_CHECKLIST_ADVICE", cfg)
    text = title + "\n" + "\n".join(f"{n}. {item}" for n, item in enumerate(items, 1)) + "\n" + advice
    return {"version": CHECKLIST_VERSION, "title": title, "items": items, "advice": advice, "text": text}


def video_checklist(project, channel=None) -> dict:
    """The checklist. core.OpsError when the channel may not call it. It reads no file, no recording and no store row."""
    ctx = core.context(project)
    ops_media._channel(ctx, "video-checklist", channel)
    return _lines(ctx["cfg"])


def _name(sender: str) -> str:
    return SENT + hashlib.sha256(sender.encode("utf-8")).hexdigest()[:32]


def video_phone_checklist(project, channel=None, sender=None, mark=None) -> dict:
    """Without `mark`: whether this sender is due the checklist (the record is not this version) and the keys of its items. With `mark`, which must be
    CHECKLIST_VERSION: the record that it was sent. Refused for any channel but `messaging` and for a sender whose profile lacks `media-phone`."""
    ctx = ops_media_phone._checked(project, "video-phone-start", channel, sender)
    name = _name(sender)
    if mark is None:
        seen = core._stored(ctx, ctx["store"].cursor_get, name)
        return {"due": seen != str(CHECKLIST_VERSION), "version": CHECKLIST_VERSION, "keys": list(ITEMS)}
    if isinstance(mark, bool) or not isinstance(mark, int) or mark != CHECKLIST_VERSION:
        raise core.OpsError("the checklist's version is not the current one", 2)
    core._stored(ctx, ctx["store"].cursor_set, name, str(CHECKLIST_VERSION))
    return {"due": False, "version": CHECKLIST_VERSION}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
