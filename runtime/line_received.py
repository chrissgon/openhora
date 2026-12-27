#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""When the messaging bridge received the line a thread is working on (package 1c, issue #1071): the one moment the bridge leaves for the operations layer, made as runtime/line_card.py is.

The bridge stamps each update when the platform hands it over, holds the stamp on the thread that handles it and on every job it starts for it, and `turn_gate.admit` reads it: a line with no stamp, or
received at or before the delivery of the notice to its sender, is one the sender has not been told about, and it goes to no model.

  hold(received)   a context manager: inside it, `current()` on the calling thread is `received` (a number; anything else holds None); the earlier value comes back on exit, an exception included
  current()        the calling thread's moment (seconds since the epoch), or None

The ORDER of what came (LINE-ONCE-2, issue 1404): a line that waited or is tried again must not read a list that was made after it came. One count, for the lines and the lists of the process:

  tick()           the next number of the count: a line takes one when it arrives (runtime/ops_turn.py `arrived`), a list when it is made
  line(number, stops)  a context manager: the calling thread reads the line that came at `number` (None: no line of a messaging app); the earlier value comes back on exit. `stops`: for a stop
                   word, the lines of the write draft that was open when it came, else None
  after(record)    whether `record` (a list, with its number in "n") was made after the line the thread reads: False when the thread reads none, or the record has no number
  newer(draft, said)  whether the line `said` is not an answer to the question of a write draft, the one rule of DRAFT-ONCE (its text in the function)

Nothing here holds a line, a name or a path. Standard library only. Runs on Python 3.9: python3 runtime/line_received.py --help
"""
from __future__ import annotations

import contextlib
import itertools
import sys
import threading
import time

_local = threading.local()
_count = itertools.count(1)


def current():
    """The moment the calling thread's line was received, or None."""
    return getattr(_local, "received", None)


@contextlib.contextmanager
def hold(received):
    """Hold `received` for the calling thread while the block runs (None unless it is a number, a bool excluded); restore the earlier value on exit."""
    before = current()
    _local.received = received if type(received) in (int, float) else None
    try:
        yield
    finally:
        _local.received = before


def tick() -> int:
    """The next number of the count (each is given once, whatever thread asks)."""
    return next(_count)


@contextlib.contextmanager
def reply_to_card():
    """Hold, while the block runs, that the line the calling thread reads is a reply to a card (CARD-CANCEL): it answers no question a draft keeps."""
    before = to_card()
    _local.card = True
    try:
        yield
    finally:
        _local.card = before


def to_card() -> bool:
    return getattr(_local, "card", False)


@contextlib.contextmanager
def line(number, stops=None):
    """Hold the number of the line the calling thread reads while the block runs, and `stops`; restore the earlier values on exit."""
    before = getattr(_local, "line", None), getattr(_local, "stops", None)
    _local.line, _local.stops = number, stops
    try:
        yield
    finally:
        _local.line, _local.stops = before


def newer(draft, said=None) -> bool:
    """Whether the line the calling thread reads is no answer to the question of a write draft, which it then neither answers nor drops (DRAFT-ONCE). `draft` holds when its question was made
    ("kept"), when its send ended well ("shown"), that it failed ("failed") and the lines it took ("said"). In order:
      a stop word answers the draft that goes on from the one open when it came, whatever the times;
      else no line answers a question made after it came (by the count), or one whose send failed;
      a line received at or before "kept" does not answer, one received after "shown" does;
      between the two (the send was still ending) it answers, unless it repeats a line the draft already took: that is a second delivery.
    A time later than now is ignored (the clock was set back). False when no moment is held for the line."""
    taken, stops = draft.get("said") or [], getattr(_local, "stops", None)
    if stops and taken[:len(stops)] == stops:
        return False
    if after(draft) or draft.get("failed"):
        return True
    received, now = current(), time.time()
    if received is None:
        return False
    kept, shown = (at if at is not None and at <= now else None for at in (draft.get("kept"), draft.get("shown")))
    if kept is not None and received <= kept:
        return True
    if shown is not None and received > shown:
        return False
    return said is not None and said.strip() in taken


def after(record) -> bool:
    """Whether `record` was made after the line the calling thread reads."""
    number = getattr(_local, "line", None)
    return number is not None and record is not None and record.get("n", 0) > number


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
