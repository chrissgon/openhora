#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The person's word on the draft of a new video (package VQ-P11-2): `video-draft-approve`, "render it".

A draft (`draft-<sha12>.mp4`, runtime/draft_set.py) is the renderer's small, fast picture of the edit the render will make. The video waits at the stop `draft-review` (runtime/step_media.py) while the
person looks at it. The word "render it" is an approval of this one draft, bound to its sha256 and to the hash of the inputs it was drawn from (the edit list, the beats, the approved pictures and sounds):

  video_draft_approve(project, task_id, hash=None, channel=None)
                  without `hash`: {"needed": True, "approved": bool, "draft": {name, sha256, size, seconds}, "inputs_sha256"} for the draft the video waits at (`not_at_draft` when it waits at none);
                  with the draft's current sha256: `draft-approved.json` is written ({draft_sha256, inputs_sha256, at, task}) and {"approved": True, ...} is answered. A hash that is not the draft's is
                  `stale_hash` (a render's hash, or an old draft's, is that too). When an input changed since the draft was drawn (the edit list, the beats or the approval of a media set or of the
                  sounds) or the file is no longer the one drawn, the word is refused (`draft_changed`), the draft is void, and the question is answered so that the next run makes a new draft after `check`.

Approving the draft does not continue the video and is not the delivery's approval: the stop passes at the person's `continue` (the page's button answers it after this call), the step checks this
approval before it lets the render start, and the render is delivered only by the approval of its own hash at the gate `deliver`, which reads no file this module writes (principle 11).

A bare `continue` at the stop (terminal, page, Inbox or a messaging card) is the same word for the draft the question's payload names: the stop writes the approval itself, bound to that draft and inputs
(runtime/step_media.py `_draft_ready`), or sends the video back to `remap` when that draft is no longer the current one. The local network's socket may not call the operation (runtime/operations.py `LAN_REFUSED_OPS`). Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import audio_library  # noqa: E402  (its `stamp`)
import draft_set  # noqa: E402
import media  # noqa: E402
import ops_core as core  # noqa: E402
import ops_media  # noqa: E402
import ops_media_edit  # noqa: E402
import ops_media_stock  # noqa: E402
import ops_step_seams  # noqa: E402
import ops_waits  # noqa: E402
import step_media  # noqa: E402
import steps  # noqa: E402

SHA256 = re.compile(r"[0-9a-f]{64}")
NOT_AT_DRAFT = "this video is not waiting at its draft"


def _fail(code: str, text: str, status: int = 1) -> "core.OpsError":
    return core.OpsError(f"{code}: {text}", status)


def _record(data_dir: str, rid: str):
    """The draft's record, read and checked, or None when there is none (or it is not what the step writes)."""
    try:
        found = json.loads(media.read_work(data_dir, rid, draft_set.RECORD).decode("utf-8"))
    except (media.MediaError, ValueError, UnicodeDecodeError, RecursionError):
        return None
    return found if draft_set.check_record(found) else None


def _file_sha(data_dir: str, rid: str, name: str):
    """The sha256 of a work file as it is now, or None when it is not there."""
    try:
        return media.sha256_of(media.path_of(data_dir, rid, name))
    except media.MediaError:
        return None


def _now(data_dir: str, rid: str) -> dict:
    """The parts of the inputs a file tells, as they are now (draft_set.FILE_KEYS)."""
    return {"edl": _file_sha(data_dir, rid, step_media.EDL), "beats": _file_sha(data_dir, rid, step_media.BEATS),
            "stock_approval": _file_sha(data_dir, rid, step_media.STOCK_APPROVED), "audio_approval": _file_sha(data_dir, rid, step_media.AUDIO_APPROVED),
            "transcript": _file_sha(data_dir, rid, step_media.EDITED), "review": _file_sha(data_dir, rid, step_media.REVIEW)}


def _void(ctx: dict, item: dict, rid: str) -> None:
    """The draft is no longer the edit's: its question is answered by code first (so that a `continue` cannot pass it), and its files go second, so the next run starts over from `remap` and makes a new
    draft. A crash between the two leaves files with no question: the next run starts over all the same, and the purge sweeps what is left."""
    cfg = ctx["cfg"]
    with core._write_lock(cfg, wait=None):
        ops_waits.settled(ctx, core._stored(ctx, ctx["store"].pending_resolve, item["id"], resolution="answered", by="code", answer=step_media.DRAFT_BACK))
    try:
        media.remove_work(cfg["data_dir"], rid, [media.DRAFT, step_media.DRAFT_JSON, step_media.DRAFT_APPROVED])
    except media.MediaError:
        pass


def _checked(ctx: dict, task_id, void: bool = False):
    """(task, state, rid, the open question, the record) of a video that waits at its draft, or a refusal. A record that is gone is `draft_missing`; only the approval (`void`) also answers the
    question and removes the files, so that a read changes nothing."""
    task, rid, state = ops_media_stock._task(ctx, task_id)
    mode, item = ops_media_edit._where(ctx, task, state) if (task["state"] == "waiting" and steps.step_status(state, step_media.DRAFT_STEP) == "waiting") else (None, None)
    if mode != "draft":
        raise _fail("not_at_draft", NOT_AT_DRAFT)
    record = _record(ctx["cfg"]["data_dir"], rid)
    if record is None or _file_sha(ctx["cfg"]["data_dir"], rid, record["name"]) != record["sha256"]:
        if void:
            _void(ctx, item, rid)      # a draft that is gone is no dead end: the question is answered, and the next run of the video makes a new draft and asks again
        raise _fail("draft_missing", "the draft is not there any more: run the video again to make a new one")
    return task, state, rid, item, record


def _approve(ctx: dict, task_id, task, rid: str, item: dict, record: dict, digest) -> dict:
    data_dir = ctx["cfg"]["data_dir"]
    if not (isinstance(digest, str) and SHA256.fullmatch(digest)):
        raise core.OpsError("the hash is 64 lowercase hexadecimal characters", 2)
    if digest != record["sha256"]:
        raise _fail("stale_hash", f"that is not the draft this video waits at; read it again (current sha256 {record['sha256']})")
    if draft_set.changed_files(record, _now(data_dir, rid)):
        _void(ctx, item, rid)
        raise _fail("draft_changed", "an input of the edit changed since the draft was drawn: this draft is void and a new one is made when the video runs again")
    approval = draft_set.make_approval(record, audio_library.stamp(), task_id)
    try:
        media.write_work(data_dir, rid, draft_set.APPROVED, (json.dumps(approval, sort_keys=True) + "\n").encode("utf-8"))
    except media.MediaError as e:
        raise ops_media._media_error(e) from None
    return {"approved": True, "sha256": record["sha256"], "name": record["name"], "inputs_sha256": record["inputs_sha256"]}


def video_draft_approve(project: str, task_id, hash=None, channel=None) -> dict:      # noqa: A002  (the flag is --hash)
    """The draft a new video waits at, for the person to look at and approve. Without `hash`: {"needed": True, "approved": whether this draft is approved, "draft": {...}, "inputs_sha256"}. With
    `hash` equal to the draft's sha256: `draft-approved.json` is written and {"approved": True, "sha256", "name", "inputs_sha256"} is answered. `not_at_draft`, `draft_missing` (a read of it changes nothing; the approval answers the question), `stale_hash` and
    `draft_changed` (which voids the draft) are the refusals."""
    ctx = core.context(project)
    ops_media._channel(ctx, "video-draft-approve", channel, yes=hash is not None)
    task, state, rid, item, record = _checked(ctx, task_id, void=hash is not None)
    data_dir = ctx["cfg"]["data_dir"]
    if hash is None:
        try:
            held = json.loads(media.read_work(data_dir, rid, draft_set.APPROVED).decode("utf-8"))
        except (media.MediaError, ValueError, UnicodeDecodeError, RecursionError):
            held = None
        return {"needed": True, "approved": draft_set.approval_matches(held, record),
                "draft": {k: record[k] for k in ("name", "sha256", "size", "seconds")}, "inputs_sha256": record["inputs_sha256"]}
    return _approve(ctx, task_id, task, rid, item, record, hash)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
