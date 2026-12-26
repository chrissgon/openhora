#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""An error nobody expected, said by its type and place and never by its message, which can quote a request, a file or an answer (RUN-OUT-2 and RUN-OUT-3).

  place(error)     `KeyError at ops_steps.py:210 > steps.py:541`: the last calls; what an output file, the run's row, a note and a reply keep
  trail(error)     the same with more calls, and each error behind it: what a log keeps
  quiet(log)       what no code caught in this process goes to `log` as its trail: the main program, a thread, a finalizer

A leaf: it imports nothing of the runtime, so any file may import it at its top. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import errno
import os
import re
import sys
import threading
import traceback

PLACES = 8           # how many calls of an error's place are named: the last ones
TRAIL_PLACES = 60    # the same for a log: every call of an ordinary error, and the last ones of a recursion that has no end
TRAIL_ERRORS = 5     # how many errors of a chain a log names
UNKNOWN = "unknown"  # said instead of what cannot be said
NAME = re.compile(r"[\w.-]{1,60}")


def _name(value: str) -> str:
    """A file's or a class's name as a line says it: an odd one, which could break the line or carry content, is UNKNOWN."""
    return value if NAME.fullmatch(value) else UNKNOWN


def place(error: BaseException, last: int = PLACES) -> str:
    """Its type (with the system's word, such as ENOSPC) and the base name and line of each call, the innermost last; never its message and never a path.
    It never raises: an error whose own parts cannot be read is UNKNOWN."""
    try:
        number = error.errno if isinstance(error, OSError) else None
        word = errno.errorcode.get(number) if isinstance(number, int) else None
        calls = [(os.path.basename(frame.f_code.co_filename), line) for frame, line in traceback.walk_tb(error.__traceback__)][-last:]     # no source is read
        places = " > ".join(f"{_name(name)}:{line or 0}" for name, line in calls)
        return _name(type(error).__name__) + (f" {word}" if word else "") + (f" at {places}" if places else "")
    except Exception:
        return UNKNOWN


def trail(error: BaseException) -> str:
    """One line for a log: the place of the error, then of the error it came from, and so on; an error raised `from None` names none, as Python shows it.
    It never raises."""
    said, seen = [], set()
    try:
        while error is not None and id(error) not in seen and len(said) < TRAIL_ERRORS:
            said.append(place(error, TRAIL_PLACES))
            seen.add(id(error))
            behind = error.__cause__
            error = behind if behind is not None or error.__suppress_context__ else error.__context__
    except Exception:
        said.append(UNKNOWN)
    return "; from ".join(said)


def quiet(log) -> None:
    """For the start of a program whose standard error is a log. It changes the whole process, so only a program's own start calls it."""
    def said(kind, error) -> str:
        return trail(error) if error is not None else _name(str(getattr(kind, "__name__", UNKNOWN)))     # Python may hand a hook no error, only its type

    def main(kind, error, _trace):
        log(f"internal error: {said(kind, error)}")

    def thread(args):
        if args.exc_type is not SystemExit:
            log(f"internal error in a thread: {said(args.exc_type, args.exc_value)}")

    def removal(args):
        log(f"internal error while an object was removed: {said(args.exc_type, args.exc_value)}")

    sys.excepthook, threading.excepthook, sys.unraisablehook = main, thread, removal
