#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The look stills of a new video's caption review (package VQ-P10b): the frame of the face box (the still the `still` step made) drawn once through each look of the
renderer's presets, and each cutaway's approved picture graded by the look its words are predicted to take, so that the person sees a look before choosing it. Advisory:
the render's own pass decides what the video looks like.

  video_look_stills(project, task_id, channel=None)             draw them (or replay them) for one video; returns the counts
  video_look_still_file(project, task_id, name, channel=None)   the bytes of one look still, for the page

The rules of this module:

  * It writes through the renderer's verbs `still --look` and `grade-picture` only; the files are `still-<sha12>.png` in the recording's own folder, named by hash, so the
    store's retention and a new face still (which removes every `still-*.png`) take them away with the recording.
  * The record `look-stills.json` (a closed work file) says which still is which look, under a key: the face still's own name and the sha256 of the presets' `lut_grades`.
    A record that does not match the current face still and presets, or is not what this module writes, is absent. A file is served only when the record under the
    current key lists it.
  * A look or a slot whose still is already there is not drawn again. The calls are made at most four at a time (they are independent: each is its own container).
  * Nothing is drawn when the recording was removed by the retention: the stills are drawn from the recording.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import concurrent.futures
import contextlib
import hashlib
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import captions  # noqa: E402
import media  # noqa: E402
import media_stock  # noqa: E402
import ops_core as core  # noqa: E402
import ops_media  # noqa: E402
import ops_media_edit  # noqa: E402
import ops_step_seams  # noqa: E402
import step_media  # noqa: E402
import steps  # noqa: E402

CLASS = "renderer:video"
TIMEOUT = 300
PARALLEL = 4                                        # container calls at once (each is its own container and its own work folder: independent, principle 7)
RECORD, VERSION = step_media.LOOK_STILLS, 1
STILL = media.STILL
ID = re.compile(r"[a-z0-9-]{1,32}")
SLOT = re.compile(r"[A-Za-z0-9_.-]{1,64}")
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
RECORD_LIMIT = 64 * 1024
NO_FACE = "no still was made for this video"
RAW_GONE = "the recording was removed after 7 days; the looks cannot be drawn"
TEXT = {"not_configured": step_media.ENGINE_NEXT["not_configured"], "refused": "the renderer refused to draw the looks",
        "engine_failed": "the renderer could not draw the looks"}


def _fail(text: str, status: int = 1) -> "core.OpsError":
    return core.OpsError(text, status)


def _presets_key(root: str) -> str:
    """`<12 hex of the sha256 of the presets' `lut_grades` as canonical JSON>.<12 hex of the renderer image's definition hash>`: a change of a look's numbers, or a new image, voids the stills drawn before.
    core.OpsError when the presets hold no looks."""
    try:
        with open(os.path.join(root, *ops_media_edit.PRESETS), encoding="utf-8") as f:
            found = json.load(f)["lut_grades"]
    except (OSError, ValueError, KeyError, TypeError):
        raise _fail("the renderer's looks cannot be read") from None
    return hashlib.sha256(json.dumps(found, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:12] + "." + _image_key(root)


def _image_key(root: str) -> str:
    """The first 12 hex characters of the renderer image's definition hash (the renderer's own `_image.definition_hash`, loaded by path as the doctor loads it: the tag of the image is that
    hash), or `none` when the folder has no definition: a new image draws the stills again, as a change of the presets does."""
    folder = os.path.join(root, "providers", "renderer")
    try:
        spec = importlib.util.spec_from_file_location("_openhora_renderer_image", os.path.join(folder, "_image.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.definition_hash(folder)[:12]
    except (OSError, ImportError, AttributeError, ValueError, KeyError, TypeError):
        return "none"


def _record(data_dir: str, rid: str, face, key: str, ids: list):
    """The record as it stands under this face still and these presets, or None: absent, not JSON, not closed, another key, a name that is not a still's, a look or a slot that is
    not what this module writes."""
    try:
        doc = json.loads(media.read_work(data_dir, rid, RECORD, RECORD_LIMIT).decode("utf-8"))
    except (media.MediaError, ValueError, UnicodeDecodeError, RecursionError):
        return None
    if not isinstance(doc, dict) or set(doc) != {"version", "face", "presets", "looks", "slots"} or doc["version"] != VERSION or doc["face"] != face or doc["presets"] != key:
        return None
    looks, slots = doc["looks"], doc["slots"]
    if not isinstance(looks, dict) or not isinstance(slots, dict) or len(slots) > captions.STOCK_SLOTS_MAX:
        return None
    if not all(k in ids and isinstance(v, str) and STILL.fullmatch(v) for k, v in looks.items()):
        return None
    for slot, row in slots.items():
        if not isinstance(slot, str) or not SLOT.fullmatch(slot) or not isinstance(row, dict) or set(row) != {"asset", "look", "name"} \
                or not isinstance(row["asset"], str) or not isinstance(row["look"], str) or row["look"] not in ids \
                or not isinstance(row["name"], str) or not STILL.fullmatch(row["name"]):
            return None
    return doc


def _present(store, rid: str, name: str) -> bool:
    try:
        store.path(rid, name)
    except ops_step_seams.StepServiceError:
        return False
    return True


def _asset_files(ctx: dict, store, task_id, rid: str, picks: dict, check_bytes: bool = True) -> tuple:
    """({slot: (asset file name in the stock folder, its sha256)}, {slot: why not}) of the pictures and clips the render would be given for the review's `picks` ({slot: "source:item"}).
    A slot gets a still only when the render's own checks pass for it (`step_media.stock_pick`, the one function `_stock_assets` is made of): the pick is the set's, the set's approval holds
    its hash, the licence is allowed or is `unverified` with its own approval, and (with `check_bytes`, a press; not the review view, which hashes no file) the file still hashes to the set's sha256. A slot that fails them has the reason the render's refusal gives."""
    files, why = {}, {}
    try:
        number = int(task_id)
    except (TypeError, ValueError):
        return files, why
    for slot, pick in sorted(picks.items()):
        try:
            found = step_media.stock_pick(number, ctx["cfg"], store, rid, slot, pick, check_bytes=check_bytes)
        except steps.StepFailure as e:
            why[slot] = e.next or step_media.STOCK_NOT_APPROVED
            continue
        asset = found["asset"]
        files[slot] = (step_media.STOCK_ASSET.format(sha12=asset["sha256"][:12], ext="mp4" if asset.get("kind") == "clip" else "png"), asset["sha256"])
    return files, why


def _wanted(ctx: dict, store, task_id, rid: str) -> tuple:
    """([(slot, asset file name, asset sha256, look)], {slot: why not}) of the cutaways whose current, approved pick the render would draw, over the words of a predicted look: what the
    page shows beside each switch."""
    shown = ops_media_edit.view(ctx, task_id)["view"]
    rows = [r for r in shown["slots"] if r.get("look") and isinstance(r.get("pick"), str) and isinstance(r.get("slot"), str)]
    files, why = _asset_files(ctx, store, task_id, rid, {r["slot"]: r["pick"] for r in rows})
    out = [(r["slot"], files[r["slot"]][0], files[r["slot"]][1], r["look"]) for r in rows if r["slot"] in files]
    return out[:captions.STOCK_SLOTS_MAX], why


def _engine_of(ctx: dict, store):
    """The engine that draws the stills: the project's renderer (a seam: a test puts a fake in its place)."""
    return ops_step_seams.MediaEngine(store.root(), store.renderer())


def _call(engine, verb: str, args: list) -> dict:
    try:
        return engine.call(CLASS, verb, args, TIMEOUT)
    except ops_step_seams.StepServiceError as e:
        raise _fail(TEXT.get(e.code, TEXT["engine_failed"])) from None


def _name_of(done: dict, look: str) -> str:
    name = done.get("name") if isinstance(done, dict) else None
    if not isinstance(name, str) or not STILL.fullmatch(name) or done.get("look") != look:
        raise _fail("the renderer's look still is not what was asked for")
    return name


@contextlib.contextmanager
def _one_press(ctx: dict, task_id):
    """One press at a time for a task: a second one, while the first draws, is refused (the lock file `look-stills-<task>.lock`, taken without waiting and released at the end)."""
    fd = core._try_lock(ctx["cfg"], "look-stills-%s.lock" % int(task_id))
    if fd is None:
        raise core.RunBusy("the looks of this video are being drawn already", 1)
    try:
        yield
    finally:
        os.close(fd)


def video_look_stills(project: str, task_id, channel=None) -> dict:
    """Draw the look stills of the video of `task_id`, or replay them. Returns {"task", "drawn": the number of files made now, "replayed": the number already there, "looks",
    "slots", "skipped": [{"slot", "message"}: why a cutaway has no still, the shape of the media step's own `skipped`]}. core.OpsError: the channel may not call it, the task is not a new video, no face still was made, the recording was removed, the renderer is not
    configured or refused or failed, or another press of this task is still drawing. A call that fails for some stills keeps the ones that were drawn (the record is written with them) and
    then raises, so the next press draws only the rest. Nothing is written but the files and, last, the record."""
    ctx = core.context(project)
    ops_media._channel(ctx, "video-look-stills", channel)
    task, rid, state = ops_media._video_task(ctx, task_id)
    with _one_press(ctx, task["id"]):
        return _draw(ctx, task["id"], rid, state)


def _draw(ctx: dict, task_id, rid: str, state: dict) -> dict:
    face = ops_media_edit._still_name(state)
    if face is None:
        raise _fail(NO_FACE)
    store = ops_step_seams.MediaStore(ctx)
    ids = ops_media_edit._look_ids(store.root())
    if not ids:
        raise _fail("the renderer's looks cannot be read")
    key = _presets_key(store.root())
    try:
        raw = store.raw(rid)
    except ops_step_seams.StepServiceError:
        raise _fail(RAW_GONE) from None
    try:
        at = step_media.still_offset(json.loads(media.read_work(ctx["cfg"]["data_dir"], rid, step_media.ANALYSIS).decode("utf-8")))
    except (media.MediaError, ValueError, KeyError, TypeError, UnicodeDecodeError, RecursionError):
        raise _fail("the recording's analysis cannot be read") from None
    folder = store.folder(rid)
    held = _record(ctx["cfg"]["data_dir"], rid, face, key, ids) or {"looks": {}, "slots": {}}
    engine = _engine_of(ctx, store)
    wanted, skipped = _wanted(ctx, store, task_id, rid)
    jobs = [("look", look, None) for look in ids if not (look in held["looks"] and _present(store, rid, held["looks"][look]))]
    for slot, asset, sha, look in wanted:
        row = held["slots"].get(slot)
        if not (row and row["asset"] == sha[:12] and row["look"] == look and _present(store, rid, row["name"])):
            jobs.append(("slot", look, (slot, asset, sha)))

    def draw(job):
        kind, look, slot = job
        try:
            if kind == "look":
                return job, _name_of(_call(engine, "still", ["--in", raw, "--at-ms", str(at), "--look", look, "--out", folder]), look), None
            return job, _name_of(_call(engine, "grade-picture", ["--in", store.path(rid, slot[1]), "--look", look, "--sha256", slot[2], "--out", folder]), look), None
        except core.OpsError as e:      # one that fails does not take the others with it: what was drawn is kept below
            return job, None, e

    with concurrent.futures.ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        done = list(pool.map(draw, jobs))
    looks = {k: v for k, v in held["looks"].items() if k in ids and _present(store, rid, v)}
    slots = {s: r for s, r in held["slots"].items() if any(w[0] == s and w[3] == r["look"] and w[2][:12] == r["asset"] for w in wanted) and _present(store, rid, r["name"])}
    failed = []
    for (kind, look, slot), name, error in done:
        if error is not None:
            failed.append(error)
        elif kind == "look":
            looks[look] = name
        else:
            slots[slot[0]] = {"asset": slot[2][:12], "look": look, "name": name}
    record = {"version": VERSION, "face": face, "presets": key, "looks": looks, "slots": slots}
    if failed and len(failed) == len(done):      # nothing was drawn: the record stays as it was
        raise _fail(str(failed[0]))
    try:
        store.write(rid, RECORD, json.dumps(record, sort_keys=True).encode("utf-8"))      # last, and with what succeeded: a record only names files that are there
    except ops_step_seams.StepServiceError:
        raise _fail(TEXT["engine_failed"]) from None
    if failed:
        raise _fail("%s (%d of %d stills were drawn and kept: press again to draw the rest)" % (failed[0], len(done) - len(failed), len(done)))
    made = len(done)
    return {"task": task_id, "drawn": made, "replayed": len(ids) + len(wanted) - made, "looks": len(looks), "slots": len(slots), "skipped": [{"slot": k, "message": v} for k, v in sorted(skipped.items())]}


def view_part(ctx: dict, store, rid: str, state: dict, shown: dict, task_id=None):
    """The stills the caption review shows, {"face", "looks": {id: name}, "slots": {slot: name}}, or None when none is drawn under the current face still and presets. A read: nothing is
    drawn or written. A slot's still is shown only while its picture and its predicted look are the ones it was drawn for."""
    face = ops_media_edit._still_name(state)
    ids = ops_media_edit._look_ids(store.root())
    if face is None or not ids:
        return None
    try:
        held = _record(ctx["cfg"]["data_dir"], rid, face, _presets_key(store.root()), ids)
    except core.OpsError:
        return None
    if held is None:
        return None
    rows = [r for r in shown.get("slots") or [] if isinstance(r.get("pick"), str) and isinstance(r.get("slot"), str)]
    files, _ = _asset_files(ctx, store, task_id, rid, {r["slot"]: r["pick"] for r in rows}, check_bytes=False)
    slots = {}
    for row in shown.get("slots") or []:
        have = held["slots"].get(row.get("slot"))
        if have and row.get("look") == have["look"] and row.get("slot") in files and files[row["slot"]][1][:12] == have["asset"]:
            slots[row["slot"]] = have["name"]
    return {"face": held["face"], "looks": dict(held["looks"]), "slots": slots}


def video_look_still_file(project: str, task_id, name, channel=None) -> dict:
    """One look still of a video: {"media_type": "image/png", "data": the bytes}. The name must match a still's and be listed in the record under the current face still and
    presets; anything else, and a file that is not a PNG, is refused. core.OpsError."""
    ctx = core.context(project)
    ops_media._channel(ctx, "video-look-still-file", channel)
    _, rid, state = ops_media._video_task(ctx, task_id)
    store = ops_step_seams.MediaStore(ctx)
    ids = ops_media_edit._look_ids(store.root())
    listed = None
    if isinstance(name, str) and STILL.fullmatch(name) and ids:
        try:
            held = _record(ctx["cfg"]["data_dir"], rid, ops_media_edit._still_name(state), _presets_key(store.root()), ids)
        except core.OpsError:
            held = None
        if held is not None:
            listed = set(held["looks"].values()) | {r["name"] for r in held["slots"].values()}
    if listed is None or name not in listed:
        raise _fail("not a look still of this video", 1)
    try:
        data = media.read_work(ctx["cfg"]["data_dir"], rid, name, ops_media.STILL_LIMIT)
    except media.MediaError as e:
        raise ops_media._media_error(e) from None
    if not data.startswith(PNG_MAGIC):
        raise _fail("the look still is not a PNG image")
    return {"media_type": "image/png", "data": data}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
