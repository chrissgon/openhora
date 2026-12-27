#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Which project folders the shells have read well before (SERVICE-STARTS, #1532): the one fact that tells a project whose folder or settings file is gone from a path
that was mistyped. The local service, the MCP mode and the messaging bridge read it at their start (runtime/shell_kit.py, `projects_of`).

One file, <state folder>/projects.json (runtime/messaging_ledger.py, `state_dir`; the bridge's --state-dir moves it), mode 0600: {"version": 1, "ids": [<project id>, ...]}, the newest last. An id is the
first 12 characters of the sha256 of a folder's real path: the file holds no path, no name and no word of a project. It gives no right: a project named here is listed
and marked when it cannot be read, and nothing starts in it. A file that cannot be read or written is one log line, and the start goes on as if it were empty.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import re
import sys
import uuid

import messaging_ledger as state

FILE = "projects.json"
VERSION = 1
KEPT = 1000                # ids kept, the newest
MAX_BYTES = 1 << 16
ID = re.compile(r"[0-9a-f]{12}")


def read(log, folder=None) -> list:
    """The ids, oldest first; [] when there is no file, or none that can be read. `folder` is the state folder a shell was given (None: the common one)."""
    try:
        with os.fdopen(os.open(os.path.join(state.state_dir(folder), FILE), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
            data = json.loads(f.read(MAX_BYTES))
        return [i for i in data["ids"] if isinstance(i, str) and ID.fullmatch(i)]
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as e:
        log(f"the list of known projects could not be read ({type(e).__name__})")
        return []


def add(ids, log, folder=None) -> None:
    """Remember these ids. Nothing is written when all are known. Two starts at once may lose one of the two additions: the next start adds it again."""
    before = read(log, folder)
    new = [i for i in ids if i not in before]
    if not new:
        return
    temporary = None
    try:
        path = os.path.join(state.prepare_state_dir(folder), FILE)
        temporary = f"{path}.{uuid.uuid4().hex}.tmp"
        with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
            json.dump({"version": VERSION, "ids": (before + new)[-KEPT:]}, f)
        os.replace(temporary, path)
    except (OSError, state.StateError) as e:
        log(f"the list of known projects could not be written ({type(e).__name__})")
        try:
            os.unlink(temporary or "")
        except OSError:
            pass


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
