#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The sound guide of a new video, read as data (package VQ-P5-4a, decision `docs/decisions/2026-12-13-vq-p5-4-sound-guide.md`): `shared/references/video-sound.json`, whose prose is
`video-sound.md`. It names the roles a sound of the audio library may hold (`bed`, `whoosh`, `ding`), the default role of the bed and of each audio event, and the starter set of CC0
sounds the program may fetch. The runtime reads it to pre-fill the sounds of a video's review (runtime/audio_set.py `prefill`) and for the operations `audio-role` and `audio-starter`.

The file is closed and versioned. `check(doc)` returns the document, or raises `GuideError("guide_invalid", ...)`: a file that does not match is refused with that one code and nothing
is guessed. `load(root)` reads the file of a workbench checkout and checks it (`guide_missing` when there is none). Pure besides that one read. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import re
import sys

VERSION = 1
REL = os.path.join("shared", "references", "video-sound.json")
FILE_LIMIT = 64 * 1024
KINDS = ("music", "sfx")
EVENTS = ("cut", "card", "keyword", "transition")      # = runtime/captions.py AUDIO_EVENTS (a test compares)
ROLE = re.compile(r"[a-z][a-z0-9-]{0,23}")
ROLES_MAX = 12
STARTER_MAX = 12
WORDS_MAX = 60
LICENCES = ("cc0-1.0", "pdm-1.0")      # the starter set asks for no credit (decision D2)
STARTER_KEYS = {"source", "kind", "item", "role", "licence", "source_sha256", "description"}
SOURCE = re.compile(r"[a-z][a-z0-9-]{0,31}")      # = runtime/audio_library.py SOURCE
ITEM = re.compile(r"[A-Za-z0-9_-]{1,64}")      # = runtime/ops_media_stock.py ITEM (a test compares)
SHA256 = re.compile(r"[0-9a-f]{64}")


class GuideError(Exception):
    """A refusal of the guide: `code` is `guide_invalid` or `guide_missing`; the message never holds the file's text."""

    def __init__(self, message: str, code: str = "guide_invalid"):
        super().__init__(message)
        self.code = code


def _words(value) -> bool:
    return isinstance(value, str) and 1 <= len(value) <= WORDS_MAX and value.isprintable() and value == value.strip()


def check(doc) -> dict:
    """The guide, or GuideError: the keys are closed at every level, the roles are at most ROLES_MAX, `defaults` names roles of the right kind (the bed a music role, an event a sfx
    role, or null), and `starter` has at most STARTER_MAX entries with a CC0 or public-domain licence, a role that exists with the entry's kind, at most one entry per role, and no file (its sha256, or its source and item) twice."""
    def bad(why):
        raise GuideError("the sound guide is not valid: " + why)
    if not isinstance(doc, dict) or set(doc) != {"version", "note", "roles", "defaults", "starter"}:
        bad("keys")
    if doc["version"] != VERSION or type(doc["version"]) is not int or not isinstance(doc["note"], str) or not 1 <= len(doc["note"]) <= 1200:
        bad("version or note")
    roles = doc["roles"]
    if not isinstance(roles, dict) or not 1 <= len(roles) <= ROLES_MAX:
        bad("roles")
    for name, row in roles.items():
        if not (isinstance(name, str) and ROLE.fullmatch(name)) or not isinstance(row, dict) or set(row) != {"kind", "words"} or row["kind"] not in KINDS or not _words(row["words"]):
            bad("a role")
    defaults = doc["defaults"]
    if not isinstance(defaults, dict) or set(defaults) != {"bed", "events"} or not isinstance(defaults["events"], dict) or set(defaults["events"]) != set(EVENTS):
        bad("defaults")
    if defaults["bed"] is not None and not (isinstance(defaults["bed"], str) and roles.get(defaults["bed"], {}).get("kind") == "music"):
        bad("the bed is a music role or null")
    for event, role in defaults["events"].items():
        if role is not None and not (isinstance(role, str) and roles.get(role, {}).get("kind") == "sfx"):
            bad(f"the effect of {event} is a sfx role or null")
    starter = doc["starter"]
    if not isinstance(starter, list) or len(starter) > STARTER_MAX:
        bad("starter")
    seen, shas, items = set(), set(), set()
    for row in starter:
        if not isinstance(row, dict) or set(row) != STARTER_KEYS:
            bad("a starter entry")
        if not (isinstance(row["source"], str) and SOURCE.fullmatch(row["source"])) or row["kind"] not in KINDS or not (isinstance(row["item"], str) and ITEM.fullmatch(row["item"])):
            bad("a starter entry")
        if row["licence"] not in LICENCES or not (isinstance(row["source_sha256"], str) and SHA256.fullmatch(row["source_sha256"])) or not _words(row["description"]):
            bad("a starter entry")
        if not (isinstance(row["role"], str) and roles.get(row["role"], {}).get("kind") == row["kind"]) or row["role"] in seen:
            bad("a starter entry's role")
        seen.add(row["role"])
        if row["source_sha256"] in shas or (row["source"], row["item"]) in items:
            bad("a starter file is listed twice")
        shas.add(row["source_sha256"])
        items.add((row["source"], row["item"]))
    return doc


def load(root) -> dict:
    """The checked guide of the workbench checkout `root`: `guide_missing` when the file is not there, `guide_invalid` when it cannot be read or does not match."""
    path = os.path.join(root, REL)
    try:
        with open(path, "rb") as f:
            data = f.read(FILE_LIMIT + 1)
    except FileNotFoundError:
        raise GuideError("there is no sound guide in this checkout", "guide_missing") from None
    except OSError:
        raise GuideError("the sound guide cannot be read") from None
    if len(data) > FILE_LIMIT:
        raise GuideError("the sound guide is too large")
    try:
        doc = json.loads(data.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise GuideError("the sound guide is not JSON") from None
    return check(doc)


def role_kind(guide: dict, role) -> str:
    """The kind of a role of the guide, or None when the guide has no such role."""
    row = guide["roles"].get(role) if isinstance(role, str) else None
    return row["kind"] if row else None


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
