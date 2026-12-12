#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The draft of a video and the person's word on it (package VQ-P11-2): the pure part, no store and no provider.

A draft is the renderer's cheap picture of the edit the render will make (`draft-<sha12>.mp4`, a file kind of its own: never `render-`). The person looks at it and says "render it", or
changes something and a new draft is made. The word "render it" is an approval of this one draft, bound to its sha256 and to the hash of the inputs it was drawn from:

  inputs    {"edl": sha256 of edl.json, "beats": sha256 of beats.json, "assets": [{"slot", "sha256"}] the approved pictures handed to the engine, "audio": [{"id", "sha256"}] the approved
            sounds handed to it, "stock_approval": sha256 of the file that approves the media set (or None), "audio_approval": sha256 of the file that approves the sounds (or None)}
  record    `draft.json`, written by the step that made the draft: {"name", "sha256", "size", "seconds", "platform_checked", "inputs", "inputs_sha256"}
  approval  `draft-approved.json`, written by the operation `video-draft-approve`: {"draft_sha256", "inputs_sha256", "at", "task"}

An approval holds only when its two hashes are the record's and the inputs read again now hash to the record's `inputs_sha256`. The approval of a draft is never the approval of a render: the delivery
accepts a `render-` name and the hash its own approval names, and this module has no part in it (the tests of runtime/tests/test_draft_hard_limit.py plant a draft where a render is expected).

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys

NAME = re.compile(r"draft-[0-9a-f]{12}\.mp4")
SHA256 = re.compile(r"[0-9a-f]{64}")
RECORD, APPROVED = "draft.json", "draft-approved.json"
NAME_PATTERN = r"draft-[0-9a-f]{12}\.mp4"      # = media.DRAFT (the store removes by this string)
INPUT_KEYS = ("edl", "beats", "assets", "audio", "stock_approval", "audio_approval", "transcript", "review", "vocabulary", "platform")
FILE_KEYS = ("edl", "beats", "stock_approval", "audio_approval", "transcript", "review")      # the parts of the inputs a file of the recording's folder tells (the operation checks these; the render checks all of them)
# The renderer's answer to `draft` carries no image id (providers/renderer/_docker.py RESULT_SCHEMAS["draft"]), so the image is not part of the inputs.


def _digest(value) -> bool:
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def inputs_doc(edl: str, beats: str, assets: list, audio: list, stock_approval, audio_approval, transcript=None, review=None, vocabulary=None, platform=None) -> dict:
    """The inputs document: every part a hash or a sorted list of {slot or id, sha256}. A hash that is None (no file) stays None. `transcript` is the edited transcript, `review` the review
    (the choices of the person), `vocabulary` the presets file and `platform` the platform file handed to the draft."""
    return {"edl": edl, "beats": beats, "transcript": transcript, "review": review, "vocabulary": vocabulary, "platform": platform,
            "assets": sorted(({"slot": a["slot"], "sha256": a["sha256"]} for a in assets), key=lambda r: r["slot"]),
            "audio": sorted(({"id": a["id"], "sha256": a["sha256"]} for a in audio), key=lambda r: r["id"]),
            "stock_approval": stock_approval, "audio_approval": audio_approval}


def inputs_hash(doc: dict) -> str:
    return hashlib.sha256(json.dumps(doc, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def check_inputs(doc) -> bool:
    """Whether `doc` has the shape `inputs_doc` makes."""
    if not isinstance(doc, dict) or set(doc) != set(INPUT_KEYS):
        return False
    if not _digest(doc["edl"]) or not _digest(doc["beats"]):
        return False
    for key in ("stock_approval", "audio_approval", "transcript", "review", "vocabulary", "platform"):
        if doc[key] is not None and not _digest(doc[key]):
            return False
    for key, ident in (("assets", "slot"), ("audio", "id")):
        rows = doc[key]
        if not isinstance(rows, list) or len(rows) > 100:
            return False
        for row in rows:
            if not isinstance(row, dict) or set(row) != {ident, "sha256"} or not isinstance(row[ident], str) or not _digest(row["sha256"]):
                return False
    return True


def make_record(name: str, digest: str, size: int, seconds, inputs: dict) -> dict:
    return {"name": name, "sha256": digest, "size": size, "seconds": seconds, "platform_checked": True, "inputs": inputs, "inputs_sha256": inputs_hash(inputs)}


def check_record(record) -> bool:
    """Whether `draft.json` is what `make_record` writes: a name of the draft kind bound to its sha256, a size, and inputs that hash to `inputs_sha256`."""
    if not isinstance(record, dict) or set(record) != {"name", "sha256", "size", "seconds", "platform_checked", "inputs", "inputs_sha256"}:
        return False
    name, digest, size = record["name"], record["sha256"], record["size"]
    if not isinstance(name, str) or not NAME.fullmatch(name) or not _digest(digest) or name[6:18] != digest[:12]:
        return False
    if type(size) is not int or size < 1 or record["platform_checked"] is not True or not check_inputs(record["inputs"]):
        return False
    seconds = record["seconds"]
    if seconds is not None and (isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds <= 0):
        return False
    return record["inputs_sha256"] == inputs_hash(record["inputs"])


def make_approval(record: dict, at: str, task: int) -> dict:
    return {"draft_sha256": record["sha256"], "inputs_sha256": record["inputs_sha256"], "at": at, "task": task}


def approval_matches(approval, record) -> bool:
    """Whether `approval` (the content of `draft-approved.json`, or None) approves exactly `record`'s draft and inputs."""
    if not isinstance(approval, dict) or not isinstance(record, dict):
        return False
    return approval.get("draft_sha256") == record.get("sha256") and approval.get("inputs_sha256") == record.get("inputs_sha256") and _digest(approval.get("draft_sha256"))


def changed_files(record: dict, now: dict) -> list:
    """The names of the parts of the inputs that a file read now tells and that are not what the draft was drawn from ([] when none changed). `now` is {part: sha256 or None} for FILE_KEYS."""
    return [key for key in FILE_KEYS if now.get(key) != record["inputs"].get(key)]


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
