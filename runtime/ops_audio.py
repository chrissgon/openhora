#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The operations of a project's audio library and of the sounds of a video (package VQ-P5-2): `audio-import`, `audio-list`, `audio-remove` and `video-audio-approve`. The library is
the person's own music and sound-effect files, kept outside git and outside the project in `<data_dir>/media-library/` (runtime/audio_library.py); the library sends nothing off this
computer, so no operation here has a consent word (runtime/ops_media_consent.py: there is no word for audio, decision D2).

  audio_import(project, file, kind, licence, item_id=None, confirm=False, channel=None)
                  terminal only (it reads a path on this computer). Without `confirm`: what would be stored (the id, the kind, the licence, the size) and whether the same file is already there; nothing
                  is read but the file's bytes for a hash and nothing is written. With `confirm`: the renderer's `audio-normalise` makes the file the library's form (PCM 48 kHz stereo WAV, at most
                  600 s) in a scratch folder of the library, and the file is moved into place and the index written. The same file twice is the same item (`replayed`). `licence` is your own words
                  (1 to 120 printable characters) and is shown at the approval and at delivery.
  audio_list(project, channel=None)       the items: id, kind, seconds, licence, source, added_at; no file content, no path, no hash of your file.
  audio_remove(project, item_id, confirm=False, channel=None)
                  without `confirm` it removes nothing and says what would go; refused `audio_in_use` while a video that has not ended has an approval of its sounds that names the item. A delivered
                  video keeps its own record of what it mixed: removing an item never touches a stored render.
  video_audio_approve(project, task, hash=None, channel=None)
                  the sounds of a new video that waits at the caption review: without `hash` the set document (the review's sound choices and, for each item they name, its kind, hash, licence and
                  source), its hash and the licences, as the person reads them; with the current hash `audio-approved.json` is written and the video may continue. A stale hash is refused
                  (`stale_hash`). A review that names no sound needs no approval (`needed` false). The step kind refuses to continue or to render a set that is not approved
                  (`audio_not_approved`), a file that changed (`audio_changed`) and sounds on a recording with no sound (`audio_without_sound`).

`audio-import` and `audio-remove` change local files: the local network's socket may not call them (runtime/operations.py `LAN_REFUSED_OPS`), nor `video-audio-approve`; `audio-list` shows only
ids, kinds, lengths and the person's own licence words and may cross it. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import audio_library  # noqa: E402
import audio_set  # noqa: E402
import media  # noqa: E402
import ops_core as core  # noqa: E402
import ops_media  # noqa: E402
import ops_media_edit  # noqa: E402
import ops_media_stock  # noqa: E402
import ops_step_seams  # noqa: E402
import phrases  # noqa: E402

NORMALISE_TIMEOUT = 360      # the renderer's container ends at 300 s (providers/renderer/_host.py verb_audio_normalise), the host waits a minute more
AUDIO_REFUSALS = {      # the renderer's closed codes for a file it cannot make a sound of (providers/renderer/_host.py), and what to tell the person
    "audio_type": "that file is not a sound this program reads (WAV, FLAC, MP3, Ogg or M4A)",
    "audio_too_long": "that sound is longer than 600 seconds",
    "audio_unreadable": "that sound cannot be read",
    "audio_corrupt": "that sound file is damaged",
}
UNFINISHED_NOT = ("done", "cancelled")      # a video in one of these states is over; any other may still be continued or retried
SHA256 = re.compile(r"[0-9a-f]{64}")
IMPORT_WARNING = "nothing is stored until it is confirmed; the licence you write is shown when a video that uses this sound is approved and delivered"
REMOVE_WARNING = "this removes the sound from the library for good; a video already delivered keeps its own record of what it used"


def _fail(code: str, text: str, status: int = 1) -> "core.OpsError":
    return core.OpsError(f"{code}: {text}", status)


def _lib(e: "audio_library.LibError") -> "core.OpsError":
    """The OpsError of a refusal of the library: usage is the caller's (2), every other one is a state of the library (1). A message of the library never holds a licence or a path."""
    return _fail(e.code, str(e), 2 if e.code == "usage" else 1)


def _engine_of(ctx: dict):
    """The media engine of this project (a seam: a test puts a fake in its place)."""
    store = ops_step_seams.MediaStore(ctx)
    return ops_step_seams.MediaEngine(store.root(), store.renderer())


def _row(item: dict) -> dict:
    return {k: item[k] for k in ("id", "kind", "seconds", "licence", "source", "added_at")}


def audio_import(project: str, file, kind, licence, item_id=None, confirm=False, channel=None) -> dict:
    """Import one of your own sound files into the project's audio library. Without `confirm`: {"stored": False, "preview": {...}, "warning"} and nothing is written. With `confirm`:
    {"stored": True, "replayed": bool, "item": the row}. core.OpsError for a file that cannot be used, a kind, a licence or an id that is not valid, a full library, or an engine
    that cannot make the sound."""
    ctx = core.context(project)
    ops_media._channel(ctx, "audio-import", channel)
    if not (type(confirm) is bool or confirm is None):
        raise core.OpsError("confirm is true or false", 2)
    data_dir = ctx["cfg"]["data_dir"]
    try:
        audio_library.check_kind(kind)
        audio_library.check_licence(licence)
        if item_id is not None:
            audio_library.check_id(item_id)
        path = os.path.abspath(file) if isinstance(file, str) and file else file
        digest, size = audio_library.hash_source(path)
        held = audio_library.items(data_dir)
    except audio_library.LibError as e:
        raise _lib(e) from None
    same = next((i for i in held if i["source_sha256"] == digest), None)
    if same is not None and same["kind"] != kind:
        raise _fail("exists_other_kind", f"that file is already in the library as {same['id']}, of the other kind")
    taken = {i["id"] for i in held}
    if item_id is not None and item_id in taken and same is None:
        raise _fail("usage", f"the id {item_id} is already in the library", 2)
    chosen = same["id"] if same else (item_id or audio_library.derive_id(os.path.basename(path), taken, kind))
    if not confirm:
        return {"stored": False, "warning": IMPORT_WARNING,
                "preview": {"id": chosen, "kind": kind, "licence": licence, "source": audio_library.OWN, "file": os.path.basename(path), "bytes": size,
                            "already": same["id"] if same else None}}
    if same is not None:      # the same file again: it is the same item, and the renderer is not asked
        return {"stored": True, "replayed": True, "item": _row(same)}
    try:
        with audio_library.scratch(data_dir) as folder:
            try:
                done = _engine_of(ctx).call("renderer:video", "audio-normalise", ["--in", path, "--out", folder], NORMALISE_TIMEOUT)
            except ops_step_seams.StepServiceError as e:
                code = (e.reason or "").split(" ")[0]
                if e.code == "refused" and code in AUDIO_REFUSALS:
                    raise _fail(code, AUDIO_REFUSALS[code]) from None
                raise _fail("engine_refused" if e.code == "refused" else "not_configured" if e.code == "not_configured" else "engine_failed",
                            "the renderer could not make this sound") from None
            if not isinstance(done, dict) or done.get("ok") is not True:
                raise _fail("engine_failed", "the renderer could not make this sound")
            if isinstance(done.get("source_sha256"), str) and done["source_sha256"] != digest:
                raise _fail("engine_failed", "the renderer read another file than the one named")
            made = audio_library.add(data_dir, scratch_path=folder, normalised=done, kind=kind, licence=licence, source_sha256=digest, item_id=item_id, name=os.path.basename(path))
    except audio_library.LibError as e:
        raise _lib(e) from None
    return {"stored": True, "replayed": made["replayed"], "item": _row(made["item"])}


def audio_list(project: str, channel=None) -> dict:
    """The items of the project's audio library, in the order they were added: {"items": [row], "bytes": the folder's size, "quota": its limit}."""
    ctx = core.context(project)
    ops_media._channel(ctx, "audio-list", channel)
    data_dir = ctx["cfg"]["data_dir"]
    try:
        rows = audio_library.listing(data_dir)
    except audio_library.LibError as e:
        raise _lib(e) from None
    return {"items": rows, "bytes": audio_library.usage(data_dir), "quota": audio_library.LIBRARY_QUOTA_BYTES}


def _approved_names(ctx: dict, task: dict) -> set:
    """The ids of the library items the approval of the sounds of a video names (`audio-approved.json`), or an empty set when it has none or cannot be read."""
    rid = (task.get("step_args") or {}).get("media")
    if not isinstance(rid, str):
        return set()
    try:
        found = json.loads(media.read_work(ctx["cfg"]["data_dir"], rid, ops_media_edit.AUDIO_APPROVED).decode("utf-8"))
        return {i["id"] for i in found.get("items") or [] if isinstance(i, dict) and isinstance(i.get("id"), str)}
    except (media.MediaError, ValueError, UnicodeDecodeError, RecursionError, AttributeError):
        return set()


def _users(ctx: dict, item_id: str) -> list:
    """The ids of the tasks of videos that have not ended whose approved sounds name the item: they still mix it, so it is not removed from under them."""
    store = ctx["store"]
    out = []
    for task in core._stored(ctx, store.tasks_list):
        if store.is_step_task(task) and task.get("step_kind") == ops_media_edit.KIND and task.get("state") not in UNFINISHED_NOT and item_id in _approved_names(ctx, task):
            out.append(task["id"])
    return sorted(out)


def audio_remove(project: str, item_id, confirm=False, channel=None) -> dict:
    """Remove one sound from the library for good. Without `confirm`: {"id", "removed": False, "item": the row, "warning"}. With it: {"id", "removed": True}. Refused `audio_in_use` while a
    video that has not ended has an approval of its sounds that names it."""
    ctx = core.context(project)
    ops_media._channel(ctx, "audio-remove", channel)
    if not (type(confirm) is bool or confirm is None):
        raise core.OpsError("confirm is true or false", 2)
    try:
        found = audio_library.get(ctx["cfg"]["data_dir"], item_id)
    except audio_library.LibError as e:
        raise _lib(e) from None
    def guard(_item=None):
        users = _users(ctx, item_id)
        if users:
            raise _fail("audio_in_use", f"{item_id} is in the approved sounds of the video of task {users[0]}, which has not ended: finish the video, cancel it or change its sounds first")
    guard()
    if not confirm:
        return {"id": item_id, "removed": False, "item": _row(found), "warning": REMOVE_WARNING}
    try:
        audio_library.remove(ctx["cfg"]["data_dir"], item_id, guard=guard)      # asked again under the library's lock, which the approval takes too
    except audio_library.LibError as e:
        raise _lib(e) from None
    return {"id": item_id, "removed": True}


def _lines(items: list, cfg) -> list:
    """The page's own lines of the sounds, one per item, the licence in the person's own words (this computer's page and the terminal only, never a card)."""
    return [phrases.text("VID_AUDIO_LINE_MUSIC" if i["kind"] == "music" else "VID_AUDIO_LINE_SFX", cfg, id=i["id"], source=i["source"], licence=i["licence"], sha=i["sha256"][:12]) for i in items]


def video_audio_approve(project: str, task_id, hash=None, channel=None) -> dict:      # noqa: A002  (the flag is --hash)
    """The sounds of a new video that waits at the caption review, for the person to read and approve. Without `hash`: {"needed": whether the review names any sound, "approved": whether the
    current set is approved, "set": the set document, "sha256", "licences": [{id, kind, licence, source}], "lines": the same, as the page and the terminal read them}. With `hash` equal to the
    set's current hash: `audio-approved.json` is written ({hash, at, task, items}) and {"approved": True, "sha256", "licences", "lines"} is answered. A stale hash is refused (`stale_hash`); a
    review with no sound needs none (`no_audio`); a sound the library no longer holds is `audio_item_unknown` and one of the wrong kind `audio_kind`."""
    ctx = core.context(project)
    ops_media._channel(ctx, "video-audio-approve", channel)
    task, rid, state = ops_media_stock._task(ctx, task_id)
    mend = (task, state)
    ops_media_stock._at_review(ctx, task, state)
    data_dir = ctx["cfg"]["data_dir"]
    review, _ = ops_media_stock._read_review(ops_step_seams.MediaStore(ctx), rid)
    audio = review["audio"]
    lock = audio_library.locked(data_dir) if audio_set.has_choices(audio) else contextlib.nullcontext()
    try:
        with lock:      # the items are read and the approval written under the library's lock, which `audio-remove` takes to check that no approval names the item
            return _approve(ctx, task_id, rid, audio, hash, mend)
    except audio_library.LibError as e:      # the folder is opened when the block is entered, so a missing or linked library is met here
        raise _lib(e) from None


def _approve(ctx: dict, task_id, rid: str, audio: dict, hash, mend) -> dict:      # noqa: A002
    data_dir = ctx["cfg"]["data_dir"]
    try:
        held = {i["id"]: i for i in audio_library.items(data_dir)}
    except audio_library.LibError as e:
        raise _lib(e) from None
    for name in audio_set.names(audio):
        if name not in held:
            raise _fail("audio_item_unknown", f"{name} is not in the library")
    for name, place in _places(audio):
        if held[name]["kind"] != place:
            raise _fail("audio_kind", f"{name} is a {'music bed' if held[name]['kind'] == 'music' else 'sound effect'}: it cannot be used as {'music' if place == 'music' else 'a sound effect'}")
    needed = audio_set.has_choices(audio)
    document = audio_set.set_document(task_id, audio, held)
    digest = audio_set.set_hash(document)
    try:
        existing = json.loads(media.read_work(data_dir, rid, ops_media_edit.AUDIO_APPROVED).decode("utf-8"))
    except (media.MediaError, ValueError, UnicodeDecodeError, RecursionError):
        existing = None
    current = needed and audio_set.approval_matches(document, existing)
    licences = [{k: i[k] for k in ("id", "kind", "licence", "source")} for i in document["items"]]
    lines = _lines(document["items"], ctx["cfg"])
    if hash is None:
        return {"needed": needed, "approved": current, "set": document, "sha256": digest, "licences": licences, "lines": lines}
    if not (isinstance(hash, str) and SHA256.fullmatch(hash)):
        raise core.OpsError("the hash is 64 lowercase hexadecimal characters", 2)
    if not needed:
        raise _fail("no_audio", "this video has no music or sound effect to approve")
    if hash != digest:
        raise _fail("stale_hash", f"the set is not the one that hash names; read it again (current sha256 {digest})")
    record = {"hash": digest, "at": audio_library.stamp(), "task": task_id, "items": document["items"]}
    ops_media_edit.reopen(ctx, *mend)      # the checks passed: a video stopped at the render starts over from `remap`; a read above did not
    try:
        media.write_work(data_dir, rid, ops_media_edit.AUDIO_APPROVED, (json.dumps(record, sort_keys=True) + "\n").encode("utf-8"))
    except media.MediaError as e:
        raise ops_media._media_error(e) from None
    return {"approved": True, "sha256": digest, "licences": licences, "lines": lines}


def _places(audio: dict) -> list:
    """[(item id, the kind the place needs)] for every place the review's choices name an item."""
    out = []
    if isinstance(audio.get("bed"), dict):
        out.append((audio["bed"]["item"], "music"))
    out += [(v, "sfx") for v in (audio.get("sfx_by_event") or {}).values()]
    out += [(r["item"], "sfx") for r in audio.get("sfx") or []]
    return out


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
