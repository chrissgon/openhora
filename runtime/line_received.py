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
  line(number)     a context manager: the calling thread reads the line that came at `number` (None: no line of a messaging app); the earlier value comes back on exit
  after(record)    whether `record` (a list, with its number in "n") was made after the line the thread reads: False when the thread reads none, or the record has no number
  newer(draft)     whether the question of a write draft was asked after the line came, by the count ("n") or by the clock ("shown", "kept"): the line is then not its answer

Nothing here holds a line, a name or a path. Standard library only. Runs on Python 3.9: python3 runtime/line_received.py --help
"""
from __future__ import annotations

import contextlib
import itertools
import sys
import threading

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
def line(number):
    """Hold the number of the line the calling thread reads while the block runs; restore the earlier value on exit."""
    before = getattr(_local, "line", None)
    _local.line = number
    try:
        yield
    finally:
        _local.line = before


def newer(draft) -> bool:
    """Whether a write draft's question was asked after the line the calling thread reads came, so the line is not its answer (DRAFT-ONCE): by the count when the line's place is held, and by the
    clock when the line was received before the question went out ("shown", the bridge's; until then "kept", when it was made)."""
    received = current()
    return after(draft) or (received is not None and received <= (draft.get("shown") or draft.get("kept") or 0))


def after(record) -> bool:
    """Whether `record` was made after the line the calling thread reads."""
    number = getattr(_local, "line", None)
    return number is not None and record is not None and record.get("n", 0) > number


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
