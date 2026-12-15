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
import hashlib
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
    """The first 12 hex characters of the sha256 of the presets' `lut_grades` as canonical JSON: a change of a look's numbers voids the stills drawn with the old ones.
    core.OpsError when the presets hold no looks."""
    try:
        with open(os.path.join(root, *ops_media_edit.PRESETS), encoding="utf-8") as f:
            found = json.load(f)["lut_grades"]
    except (OSError, ValueError, KeyError, TypeError):
        raise _fail("the renderer's looks cannot be read") from None
    return hashlib.sha256(json.dumps(found, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:12]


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


def _asset_files(data_dir: str, rid: str) -> dict:
    """{slot: (asset file name in the stock folder, its sha256)} of the pictures and clips the media set fetched, {} when there is none."""
    try:
        found = media_stock.read_doc(data_dir, rid, media_stock.SET)
    except media_stock.StockError:
        return {}
    rows = found.get("assets") if isinstance(found, dict) and found.get("phase") == "fetched" else None
    out = {}
    for a in rows or []:
        if isinstance(a, dict) and isinstance(a.get("slot"), str) and isinstance(a.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", a["sha256"]):
            out[a["slot"]] = (step_media.STOCK_ASSET.format(sha12=a["sha256"][:12], ext="mp4" if a.get("kind") == "clip" else "png"), a["sha256"])
    return out


def _wanted(ctx: dict, task_id, rid: str) -> list:
    """[(slot, asset file name, asset sha256, look)] of the cutaways the review's pick fills, over the words of a predicted look: what the page shows beside each switch."""
    shown = ops_media_edit.view(ctx, task_id)["view"]
    files = _asset_files(ctx["cfg"]["data_dir"], rid)
    out = []
    for row in shown["slots"]:
        slot = row.get("slot")
        if row.get("look") and row.get("pick") and slot in files:
            out.append((slot, files[slot][0], files[slot][1], row["look"]))
    return out[:captions.STOCK_SLOTS_MAX]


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


def video_look_stills(project: str, task_id, channel=None) -> dict:
    """Draw the look stills of the video of `task_id`, or replay them. Returns {"task", "drawn": the number of files made now, "replayed": the number already there, "looks",
    "slots"}. core.OpsError: the channel may not call it, the task is not a new video, no face still was made, the recording was removed, the renderer is not configured or
    refused or failed. Nothing is written but the files and, last, the record."""
    ctx = core.context(project)
    ops_media._channel(ctx, "video-look-stills", channel)
    _, rid, state = ops_media._video_task(ctx, task_id)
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
    wanted = _wanted(ctx, task_id, rid)
    jobs = [("look", look, None) for look in ids if not (look in held["looks"] and _present(store, rid, held["looks"][look]))]
    for slot, asset, sha, look in wanted:
        row = held["slots"].get(slot)
        if not (row and row["asset"] == sha[:12] and row["look"] == look and _present(store, rid, row["name"])):
            jobs.append(("slot", look, (slot, asset, sha)))

    def draw(job):
        kind, look, slot = job
        if kind == "look":
            return job, _name_of(_call(engine, "still", ["--in", raw, "--at-ms", str(at), "--look", look, "--out", folder]), look)
        return job, _name_of(_call(engine, "grade-picture", ["--in", store.path(rid, slot[1]), "--look", look, "--out", folder]), look)

    with concurrent.futures.ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        done = list(pool.map(draw, jobs))
    looks = {k: v for k, v in held["looks"].items() if k in ids and _present(store, rid, v)}
    slots = {s: r for s, r in held["slots"].items() if any(w[0] == s and w[3] == r["look"] and w[2][:12] == r["asset"] for w in wanted) and _present(store, rid, r["name"])}
    for (kind, look, slot), name in done:
        if kind == "look":
            looks[look] = name
        else:
            slots[slot[0]] = {"asset": slot[2][:12], "look": look, "name": name}
    record = {"version": VERSION, "face": face, "presets": key, "looks": looks, "slots": slots}
    try:
        store.write(rid, RECORD, json.dumps(record, sort_keys=True).encode("utf-8"))      # last: a record only names files that are there
    except ops_step_seams.StepServiceError:
        raise _fail(TEXT["engine_failed"]) from None
    made = len(done)
    return {"task": task_id, "drawn": made, "replayed": len(ids) + len(wanted) - made, "looks": len(looks), "slots": len(slots)}


def view_part(ctx: dict, store, rid: str, state: dict, shown: dict):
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
    files = _asset_files(ctx["cfg"]["data_dir"], rid)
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
