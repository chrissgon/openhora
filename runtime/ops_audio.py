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
  audio_list(project, channel=None)       the items: id, kind, seconds, licence, source, added_at, description, role; no file content, no path, no hash of your file.
  audio_remove(project, item_id, confirm=False, channel=None)
                  without `confirm` it removes nothing and says what would go; refused `audio_in_use` while a video that has not ended has an approval of its sounds that names the item. A delivered
                  video keeps its own record of what it mixed: removing an item never touches a stored render.
  video_audio_approve(project, task, hash=None, channel=None)
                  the sounds of a new video that waits at the caption review: without `hash` the set document (the review's sound choices and, for each item they name, its kind, hash, licence and
                  source), its hash and the licences, as the person reads them; with the current hash `audio-approved.json` is written and the video may continue. A stale hash is refused
                  (`stale_hash`). A review that names no sound needs no approval (`needed` false). The step kind refuses to continue or to render a set that is not approved
                  (`audio_not_approved`), a file that changed (`audio_changed`) and sounds on a recording with no sound (`audio_without_sound`).

Sounds found online (package VQ-P5-3b, decision `docs/decisions/2026-12-12-vq-p5-3-audio-sources.md`): `audio-find`, `audio-fetch`, `audio-keep` and `audio-listen-file`.

  audio_find(project, kind, query, confirm=False, channel=None)
                  without `confirm` it sends nothing and says which words go to which accepted sources that serve the kind, and every warning of those sources. With it each source is searched once (the
                  sources at the same time), at most two candidates from each, merged round robin, at most six, each with a handle `c1` to `c6`; the find is kept in the library's folder as
                  `.found-<sha12>.json` for a day. Refusals: `stock_off` (no source of this project serves the kind), `stock_not_accepted` (a source's widening item is not accepted yet).
  audio_fetch(project, find, candidate, confirm=False, channel=None)
                  the candidate's source fetches the one file into a scratch folder of the library and the renderer's `audio-normalise` makes it the library's form, kept as the listen copy
                  `.listen-<sha12>.wav` (0400, swept after a day). Without `confirm` nothing is sent.
  audio_keep(project, find, candidate, item_id=None, confirm=False, channel=None)
                  moves the listen copy into the library as an item: `source` is the source's name, `licence` is written by code (`<licence id>, <source> item <item id>`), `author` and `credit` are
                  what the source said and the credit line a CC BY licence asks for (null for CC0 and public domain), `source_sha256` is the hash of the downloaded file, so the same sound twice is
                  `replayed`. Without `confirm` it says what would be stored.
  audio_listen_file(project, file, channel=None)
                  the page's player: the bytes of one listen copy (`<sha12>.wav`), never an item of the library.

`audio-find`, `audio-fetch`, `audio-keep` and `audio-listen-file` are the terminal's and this computer's page's alone: the local network's socket may not call them. No source is named here: the sources are
the implementations of the class `stock:media` that the project's `media.stock` lists and their data files, read as data (runtime/media_stock.py).

The sound guide (package VQ-P5-4a, decision `docs/decisions/2026-12-13-vq-p5-4-sound-guide.md`; `shared/references/video-sound.json`, read by runtime/sound_guide.py): a library item has a `description` and a `role`.

  audio_role(project, item_id, role=None, clear=False, confirm=False, channel=None)
                  without `confirm` it changes nothing and says what would change, and which item loses the role; with it the role is set (the item that held it loses it, in the same write) or cleared. A role the guide
                  does not have is refused `unknown_role`, a role of the other kind `role_kind`.
  audio_starter(project, confirm=False, channel=None)
                  the guide's starter set of CC0 sounds. Without `confirm` it sends nothing and lists each entry (role, kind, description, licence, source, held or not) and the sources that would be contacted. With it
                  each entry the library does not hold is fetched through the same path as `audio-fetch` (the class `stock:media`, its caps, its signature and licence checks), its sha256 and licence must be the pinned ones
                  (`changed`, `licence_changed`), the renderer normalises it and the library keeps it, with the entry's description and role, no author and no credit (CC0 asks for none). A role another sound holds stays
                  with that sound. One entry's refusal never stops the others.
  `audio-keep` and `audio-import` take an optional `role` (and `audio-import` an optional `description`); `audio-list` shows both fields.

`audio-import`, `audio-remove`, `audio-role` and `audio-starter` change local files or send nothing but through the class: the local network's socket may not call them (runtime/operations.py `LAN_REFUSED_OPS`), nor `video-audio-approve`; `audio-list` shows only
ids, kinds, lengths and the person's own licence words and may cross it. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import concurrent.futures
import contextlib
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import audio_library  # noqa: E402
import audio_set  # noqa: E402
import media  # noqa: E402
import media_stock  # noqa: E402
import ops_core as core  # noqa: E402
import ops_media  # noqa: E402
import ops_media_edit  # noqa: E402
import ops_media_stock  # noqa: E402
import ops_step_seams  # noqa: E402
import phrases  # noqa: E402
import sound_guide  # noqa: E402

NORMALISE_TIMEOUT = 360      # the renderer's container ends at 300 s (providers/renderer/_host.py verb_audio_normalise), the host waits a minute more
AUDIO_REFUSALS = {      # the renderer's closed codes for a file it cannot make a sound of (providers/renderer/_host.py), and what to tell the person
    "audio_type": "that file is not a sound this program reads (WAV, FLAC, MP3, Ogg or M4A)",
    "audio_too_long": "that sound is longer than 600 seconds",
    "audio_unreadable": "that sound cannot be read",
    "audio_corrupt": "that sound file is damaged",
}
UNFINISHED_NOT = ("done", "cancelled")      # a video in one of these states is over; any other may still be continued or retried
SHA256 = re.compile(r"[0-9a-f]{64}")
SEARCH_TIMEOUT, FETCH_TIMEOUT = 60, 300
CHANNELS = (None, "terminal", "page")
HANDLE = re.compile(r"c[1-6]")
FIND_ID = re.compile(r"[0-9a-f]{12}")
LISTEN_FILE = re.compile(r"[0-9a-f]{12}\.wav")
FIND_PER_SOURCE, FIND_MAX = media_stock.PER_SOURCE, media_stock.PER_SLOT
KEYS_SEARCH = {"ok", "source", "kind", "candidates", "dropped", "requests", "cached", "previews", "warning"}
KEYS_CANDIDATE = {"item", "kind", "seconds", "author", "title", "licence", "page"}
KEYS_FETCH = {"ok", "source", "item", "kind", "file", "bytes", "sha256", "licence", "author", "title", "page", "seconds", "requests"}
FOUND_VERSION = 1
IMPORT_WARNING = "nothing is stored until it is confirmed; the licence you write is shown when a video that uses this sound is approved and delivered"
KEEP_WARNING = "nothing is stored until it is confirmed; a sound under a licence that asks for credit puts its credit in the delivery and the caption"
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
    return {k: item[k] for k in ("id", "kind", "seconds", "licence", "source", "added_at", "description", "role")}


def _guide(ctx: dict) -> dict:
    """The sound guide of the workbench checkout the project names, checked: `guide_missing` or `guide_invalid` (OpsError) when it cannot be used. Nothing is guessed."""
    try:
        return sound_guide.load(ctx["cfg"]["workbench"])
    except sound_guide.GuideError as e:
        raise _fail(e.code, str(e)) from None


def _check_role(ctx: dict, role, kind: str):
    """The role as the guide has it for a sound of `kind`, or None for no role. `unknown_role` when the guide has no such role, `role_kind` when it is a role of the other kind; usage for a form that is not a role."""
    try:
        audio_library.check_role(role)
    except audio_library.LibError as e:
        raise _lib(e) from None
    if role is None:
        return None
    wanted = sound_guide.role_kind(_guide(ctx), role)
    if wanted is None:
        raise _fail("unknown_role", f"the sound guide has no role {role}")
    if wanted != kind:
        raise _fail("role_kind", f"the role {role} is for a {'music bed' if wanted == 'music' else 'sound effect'}, and this sound is not")
    return role


def _normalise(ctx: dict, path: str, folder: str, digest: str) -> dict:
    """The renderer's `audio-normalise` of the file `path` into `folder`: its answer, checked (the renderer must have read the file whose sha256 is `digest`); OpsError for a file it cannot use."""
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
    return done


def audio_import(project: str, file, kind, licence, item_id=None, confirm=False, channel=None, description=None, role=None) -> dict:
    """Import one of your own sound files into the project's audio library. Without `confirm`: {"stored": False, "preview": {...}, "warning"} and nothing is written. With `confirm`:
    {"stored": True, "replayed": bool, "item": the row}. core.OpsError for a file that cannot be used, a kind, a licence or an id that is not valid, a full library, or an engine
    that cannot make the sound. `description` (your own words, at most 60 characters) and `role` (a role of the sound guide for this kind) are optional; a role another sound holds moves to this one."""
    ctx = core.context(project)
    ops_media._channel(ctx, "audio-import", channel, yes=bool(confirm))
    if not (type(confirm) is bool or confirm is None):
        raise core.OpsError("confirm is true or false", 2)
    data_dir = ctx["cfg"]["data_dir"]
    try:
        audio_library.check_kind(kind)
        audio_library.check_licence(licence)
        audio_library.check_description(description)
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
    role = _check_role(ctx, role, kind)
    chosen = same["id"] if same else (item_id or audio_library.derive_id(os.path.basename(path), taken, kind))
    if not confirm:
        return {"stored": False, "warning": IMPORT_WARNING,
                "preview": {"id": chosen, "kind": kind, "licence": licence, "source": audio_library.OWN, "file": os.path.basename(path), "bytes": size,
                            "already": same["id"] if same else None, "description": description, "role": role, "takes_role_from": _holder(held, role, chosen)}}
    if same is not None:      # the same file again: it is the same item, and the renderer is not asked
        return {"stored": True, "replayed": True, "item": _with_role(data_dir, same, role)}
    try:
        with audio_library.scratch(data_dir) as folder:
            done = _normalise(ctx, path, folder, digest)
            made = audio_library.add(data_dir, scratch_path=folder, normalised=done, kind=kind, licence=licence, source_sha256=digest, item_id=item_id, name=os.path.basename(path),
                                     description=description, role=role)
    except audio_library.LibError as e:
        raise _lib(e) from None
    return {"stored": True, "replayed": made["replayed"], "item": _with_role(data_dir, made["item"], role if made["replayed"] else None)}


def _holder(held: list, role, mine=None):
    """The id of the item that holds `role` now and is not `mine` (it loses the role when `mine` takes it), or None."""
    return next((i["id"] for i in held if role is not None and i["role"] == role and i["id"] != mine), None)


def _with_role(data_dir: str, item: dict, role) -> dict:
    """The row of an item that already was in the library, after the role asked for (when one was) is set on it: the same file again is the same item, and the person's word on its role holds."""
    if role is None or item["role"] == role:
        return _row(item)
    try:
        return _row(audio_library.set_role(data_dir, item["id"], role)["item"])
    except audio_library.LibError as e:
        raise _lib(e) from None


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


ROLE_WARNING = "nothing changes until it is confirmed; a sound that holds this role now loses it"


def audio_role(project: str, item_id, role=None, clear=False, confirm=False, channel=None) -> dict:
    """Give a sound of the library a role of the sound guide, or take its role away (`clear`): exactly one of `role` and `clear`. Without `confirm`: {"changed": False, "id", "role": the role it would
    have, "was": the role it has, "takes_role_from": the id of the sound that would lose the role or None, "warning"} and nothing is written. With it: {"changed": True, "item": the row, "cleared": the id of
    the sound that lost the role or None}, the two changes in one write. `unknown_role` and `role_kind` for a role the guide does not have or one of the other kind."""
    ctx = core.context(project)
    ops_media._channel(ctx, "audio-role", channel)
    for flag in (confirm, clear):
        if not (type(flag) is bool or flag is None):
            raise core.OpsError("confirm and clear are true or false", 2)
    if bool(clear) == (role is not None):
        raise core.OpsError("give either --role <name> or --clear", 2)
    data_dir = ctx["cfg"]["data_dir"]
    try:
        found = audio_library.get(data_dir, item_id)
        held = audio_library.items(data_dir)
    except audio_library.LibError as e:
        raise _lib(e) from None
    wanted = _check_role(ctx, role, found["kind"])

    def guard(locked_item):      # the role-kind check again on the item as read under the library's lock
        _check_role(ctx, role, locked_item["kind"])
    if not confirm:
        return {"changed": False, "id": item_id, "role": wanted, "was": found["role"], "takes_role_from": _holder(held, wanted, item_id), "warning": ROLE_WARNING}
    try:
        done = audio_library.set_role(data_dir, item_id, wanted, guard=guard)
    except audio_library.LibError as e:
        raise _lib(e) from None
    return {"changed": True, "item": _row(done["item"]), "cleared": done["cleared"]}


def _lines(items: list, cfg) -> list:
    """The page's own lines of the sounds, one per item, the licence in the person's own words (this computer's page and the terminal only, never a card)."""
    return [phrases.text("VID_AUDIO_LINE_MUSIC" if i["kind"] == "music" else "VID_AUDIO_LINE_SFX", cfg, id=i["id"], source=i["source"], licence=i["licence"], sha=i["sha256"][:12]) for i in items]


def video_audio_approve(project: str, task_id, hash=None, channel=None) -> dict:      # noqa: A002  (the flag is --hash)
    """The sounds of a new video that waits at the caption review, for the person to read and approve. Without `hash`: {"needed": whether the review names any sound, "approved": whether the
    current set is approved, "set": the set document, "sha256", "licences": [{id, kind, licence, source}], "lines": the same, as the page and the terminal read them}. With `hash` equal to the
    set's current hash: `audio-approved.json` is written ({hash, at, task, items}) and {"approved": True, "sha256", "licences", "lines"} is answered. A stale hash is refused (`stale_hash`); a
    review with no sound needs none (`no_audio`); a sound the library no longer holds is `audio_item_unknown` and one of the wrong kind `audio_kind`."""
    ctx = core.context(project)
    ops_media._channel(ctx, "video-audio-approve", channel, yes=hash is not None)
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
    credits = [i["credit"] for i in document["items"] if i.get("credit")]      # VQ-P5-3b: the credit lines of the CC BY sounds the person is about to approve (this computer's page and the terminal)
    extra = {"credits": credits} if credits else {}
    if hash is None:
        return {"needed": needed, "approved": current, "set": document, "sha256": digest, "licences": licences, "lines": lines, **extra}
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
    return {"approved": True, "sha256": digest, "licences": licences, "lines": lines, **extra}


def _places(audio: dict) -> list:
    """[(item id, the kind the place needs)] for every place the review's choices name an item."""
    out = []
    if isinstance(audio.get("bed"), dict):
        out.append((audio["bed"]["item"], "music"))
    out += [(v, "sfx") for v in (audio.get("sfx_by_event") or {}).values()]
    out += [(r["item"], "sfx") for r in audio.get("sfx") or []]
    return out


# --- sounds found online (VQ-P5-3b) --------------------------------------------------------------------------------------------------------


def _sources_for(ctx: dict):
    """The sources of a call (the seam of runtime/ops_media_stock.py, the one a test replaces)."""
    return ops_media_stock._sources_for(ctx)


def _need_audio_sources(ctx: dict, kind: str) -> list:
    """The licensed sources this project uses that serve the sound kind, accepted: `stock_off` when none serves it, `stock_not_accepted` when the person has not accepted one of them (the record of
    `accept-config --widen` does not hold its item)."""
    cfg = ctx["cfg"]
    names = media_stock.audio_sources(cfg, kind)
    if not names:
        raise _fail("stock_off", "no source of this project serves this kind of sound: media.stock in docs/workbench/runtime.json lists the sources")
    if ops_media_stock._unaccepted(ctx, names):
        raise _fail("stock_not_accepted", phrases.text("VID_STOCK_NOT_ACCEPTED", cfg))
    return names


def _check_kind_and_query(kind, query) -> str:
    try:
        audio_library.check_kind(kind)
    except audio_library.LibError as e:
        raise _lib(e) from None
    if not isinstance(query, str) or not media_stock.SEARCH.fullmatch(query.strip()):
        raise core.OpsError("the search is words of ASCII letters, at most 60 characters", 2)
    return query.strip()


def _warnings(root: str, names) -> list:
    """[{"source", "warning"}] for the sources among `names` whose data file carries a warning, in the order of `names`."""
    out = []
    for name in names:
        found = media_stock.warning_of(root, name)
        if found:
            out.append({"source": name, "warning": found})
    return out


def _audio_candidate(source: str, kind: str, raw):
    """(candidate, None) for a candidate a source answered, or (None, reason) with reason `shape`, `licence` or `floor`. The shape is closed; the licence must be in the accepted tuple and a
    licence that asks for credit needs an author; the length must be inside the kind's floor. Text is cleaned and cut as the class cuts it."""
    if not isinstance(raw, dict) or set(raw) != KEYS_CANDIDATE:
        return None, "shape"
    item, seconds = raw["item"], raw["seconds"]
    if not (isinstance(item, str) and ops_media_stock.ITEM.fullmatch(item)) or raw["kind"] != kind or not ops_media_stock._number(seconds) or seconds <= 0:
        return None, "shape"
    licence, author = raw["licence"], ops_media_stock._text(raw["author"], ops_media_stock.TEXT)[:audio_library.AUTHOR_MAX].strip()      # the library's own cap: a longer author is cut here, never refused at the keep
    if licence not in media_stock.LICENCES_ACCEPTED or (media_stock.needs_credit(licence) and not author):
        return None, "licence"
    low, high = media_stock.AUDIO_FLOOR[kind]
    if not low <= seconds <= high:
        return None, "floor"
    page = raw["page"] if isinstance(raw["page"], str) and len(raw["page"]) <= ops_media_stock.PAGE and (not raw["page"] or ops_media_stock.URL.fullmatch(raw["page"])) else ""
    return {"source": source, "item": item, "kind": kind, "licence": licence, "author": author, "title": ops_media_stock._text(raw["title"], ops_media_stock.TEXT), "page": page,
            "seconds": round(float(seconds), 3)}, None


def _shown(handle: str, c: dict) -> dict:
    """A candidate as the answers show it: its handle, title, author, licence id, length and source. No file name, no URL but the library's own page."""
    return {"candidate": handle, "source": c["source"], "item": c["item"], "kind": c["kind"], "title": c["title"], "author": c["author"], "licence": c["licence"], "seconds": c["seconds"], "page": c["page"]}


def audio_find(project: str, kind, query, confirm=False, hash=None, channel=None) -> dict:      # noqa: A002  (the flag is --hash)
    """Search the sources of this project that serve the sound kind. Without `confirm` it sends nothing and answers {"confirmed": False, "kind", "query", "sources", "warnings", "message"}. With
    it each source is searched once (at the same time): {"confirmed": True, "find": the id the later calls name, "refused": [{source, code}] for a source that refused, "kind", "query", "found", "candidates": [{candidate: "c1".., source, item, kind, title, author, licence, seconds, page}],
    "dropped", "warnings", "message"}, and the find is kept for a day (`.found-<sha12>.json`). The preview also answers `sha256`, of what would be sent; `confirm` searches only with `hash` equal
    to it, and answers `stale` with the new preview otherwise. core.OpsError for every refusal, with nothing kept."""
    ctx = core.context(project)
    ops_media._channel(ctx, "audio-find", channel)
    if not (type(confirm) is bool or confirm is None):
        raise core.OpsError("confirm is true or false", 2)
    query = _check_kind_and_query(kind, query)
    names = _need_audio_sources(ctx, kind)
    root, cfg = ctx["root"], ctx["cfg"]
    held = ops_media_stock.previewed(cfg, "audio-find", {"kind": kind, "query": query, "sources": names, "count": FIND_PER_SOURCE},
                                     {"kind": kind, "query": query, "sources": names, "warnings": _warnings(cfg["workbench"], names),
                                      "message": phrases.text("VID_AUDIO_FIND_PREVIEW", cfg, sources=", ".join(names), kind=kind, words=query)}, confirm, hash)
    if held is not None:
        return held
    data_dir = cfg["data_dir"]
    try:
        folder = audio_library.root_of(data_dir)      # an audio search downloads nothing; the library's folder is the real, private folder the class asks for
    except audio_library.LibError as e:
        raise _lib(e) from None
    sources = _sources_for(ctx)

    def run_source(name: str):
        try:
            done = sources.call(name, "search", ["--kind", kind, "--query", query, "--count", str(FIND_PER_SOURCE), "--out", folder], SEARCH_TIMEOUT)
        except ops_media_stock.Refused as e:
            return e.code
        rows = done.get("candidates") if done.get("ok") is True and set(done) <= KEYS_SEARCH and isinstance(done.get("candidates"), list) else None
        return "failed" if rows is None else rows[:FIND_PER_SOURCE]      # a string is the closed code a source refused with

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(names))) as pool:
        jobs = [(name, pool.submit(run_source, name)) for name in names]
        results = [(name, job.result()) for name, job in jobs]
    dropped = {"shape": 0, "licence": 0, "floor": 0, "source": 0}
    per_source, reached, refused = [], [], []
    for name, rows in results:      # the order of `names` is the order of media.stock: the merge's round robin
        if isinstance(rows, str):
            dropped["source"] += 1
            refused.append({"source": name, "code": rows})      # the source's name from its data file, the closed code it refused with
            continue
        reached.append(name)
        kept = []
        for raw in rows:
            got, why = _audio_candidate(name, kind, raw)
            if got is None:
                dropped[why] += 1
            else:
                kept.append(got)
        per_source.append(kept)
    merged = media_stock.merge(per_source, FIND_MAX)
    warnings = _warnings(cfg["workbench"], reached)
    handled = [dict(c, handle=f"c{n + 1}") for n, c in enumerate(merged)]
    nonce = "%d" % time.time_ns()      # one run of the search is its own find: the id the later calls name is bound to what this answer shows
    doc = {"version": FOUND_VERSION, "kind": kind, "query": query, "at": audio_library.stamp(), "nonce": nonce, "sources": reached, "warnings": {w["source"]: w["warning"] for w in warnings},
           "candidates": handled}
    try:
        name = audio_library.found_name(kind, query, nonce)
        audio_library.write_found(data_dir, name, doc)
    except audio_library.LibError as e:
        raise _lib(e) from None
    return {"confirmed": True, "find": audio_library.found_id(name), "kind": kind, "query": query, "found": len(handled), "refused": refused, "candidates": [_shown(c["handle"], c) for c in handled], "dropped": dropped, "warnings": warnings,
            "message": phrases.text("VID_AUDIO_FOUND", cfg, found=len(handled))}


def _found_candidate(ctx: dict, find, handle) -> tuple:
    """(file name, document, candidate) of the handle `c1` to `c6` in the find `find` (the id `audio-find` answered). Refusals: usage for an id or a handle of the wrong form, `no_find` when
    that search is gone (a search is kept for a day) or was never made, `stale_find` when a newer search of the same kind has been made since, `no_candidate` when the search has no such handle."""
    if not (isinstance(find, str) and FIND_ID.fullmatch(find)):
        raise core.OpsError("the search is the id audio-find answered: 12 hexadecimal characters", 2)
    if not (isinstance(handle, str) and HANDLE.fullmatch(handle)):
        raise core.OpsError("the candidate is c1 to c6", 2)
    try:
        founds = audio_library.read_founds(ctx["cfg"]["data_dir"])
    except audio_library.LibError as e:
        raise _lib(e) from None
    wanted = f".found-{find}.json"
    mine = next(((name, doc) for name, doc, _ in founds if name == wanted), None)
    if mine is None or mine[1].get("version") != FOUND_VERSION:
        raise _fail("no_find", "that search is gone or was never made (audio-find --confirm; a search is kept for a day)")
    name, doc = mine
    newest = next((n for n, d, _ in founds if d.get("kind") == doc.get("kind")), None)      # `founds` is newest first
    if newest != name:
        raise _fail("stale_find", "a newer search for this kind of sound was made: use the candidates of that one, or search again")
    for row in doc.get("candidates") if isinstance(doc.get("candidates"), list) else []:
        if isinstance(row, dict) and row.get("handle") == handle:
            return name, doc, _checked_row(row)
    raise _fail("no_candidate", f"that search holds no {handle}")


def _checked_row(row: dict) -> dict:
    """A stored candidate checked again (the file is the library folder's, but it is read as untrusted): the closed shape of `_audio_candidate` and the keys the later steps need."""
    got, why = _audio_candidate(str(row.get("source")), row.get("kind"), {k: row.get(k) for k in KEYS_CANDIDATE}) if row.get("kind") in audio_library.KINDS else (None, "shape")
    if got is None or not (isinstance(row.get("source"), str) and audio_library.SOURCE.fullmatch(row["source"])):
        raise _fail("no_find", "the kept search is damaged: search again")
    out = dict(got, handle=row["handle"])
    listen = row.get("listen")
    if isinstance(listen, dict):
        if not (set(listen) == {"sha256", "source_sha256", "seconds"} and isinstance(listen["sha256"], str) and audio_library.SHA256.fullmatch(listen["sha256"])
                and isinstance(listen["source_sha256"], str) and audio_library.SHA256.fullmatch(listen["source_sha256"]) and audio_library._is_num(listen["seconds"])
                and 0 < listen["seconds"] <= audio_library.SECONDS_MAX + 0.5):
            raise _fail("no_find", "the kept search is damaged: search again")
        out["listen"] = dict(listen)
    return out


def _still_accepted(ctx: dict, c: dict) -> None:
    """The source of a candidate is still one this project uses for the kind, and its item is accepted: `source_off` and `stock_not_accepted` otherwise."""
    if c["source"] not in media_stock.audio_sources(ctx["cfg"], c["kind"]):
        raise _fail("source_off", "this candidate comes from a source this project no longer uses: search again")
    if ops_media_stock._unaccepted(ctx, [c["source"]]):
        raise _fail("stock_not_accepted", phrases.text("VID_STOCK_NOT_ACCEPTED", ctx["cfg"]))


def _download(sources, source: str, kind: str, item: str, licence: str, folder: str, cap: int, timeout: int, licence_code: str = "licence_refused") -> tuple:
    """(path, sha256) of the file the source `source` fetched for the item `item` into `folder`, through the class `stock:media` (the one downloader of sounds: `audio-fetch` and `audio-starter` both call it).
    The answer must be in the closed shape, under the licence `licence` (else `licence_code`), within `cap` bytes, and the file on disk must be the one the source reported. OpsError for each refusal."""
    try:
        got = sources.call(source, "fetch", ["--kind", kind, "--item", item, "--out", folder, "--max-bytes", str(cap)], timeout)
    except ops_media_stock.Refused as e:
        raise _fail("fetch_" + e.code, "a source could not give the file") from None
    file_name, size, digest = got.get("file"), got.get("bytes"), got.get("sha256")
    if got.get("ok") is not True or not set(got) <= KEYS_FETCH or not (isinstance(file_name, str) and media_stock.PROVIDER_FILE.fullmatch(file_name) and file_name.startswith("full-")):
        raise _fail("fetch_failed", "a source's answer is not in the shape the library keeps")
    if got.get("licence") not in media_stock.LICENCES_ACCEPTED or got.get("licence") != licence or got.get("item") != item:
        raise _fail(licence_code, "a fetched file is not under the licence the candidate had")
    if type(size) is not int or not 0 < size <= cap or not (isinstance(digest, str) and audio_library.SHA256.fullmatch(digest)):
        raise _fail("fetch_failed", "a source's answer is not in the shape the library keeps")
    path = os.path.join(folder, file_name)
    try:
        info = os.lstat(path)
        held = media.sha256_of(path)
    except (OSError, media.MediaError):
        raise _fail("fetch_failed", "the fetched file is not the one the source reported") from None
    if not os.path.isfile(path) or os.path.islink(path) or info.st_size != size or held != digest:
        raise _fail("fetch_failed", "the fetched file is not the one the source reported")
    return path, digest


def audio_fetch(project: str, find, candidate, confirm=False, hash=None, channel=None) -> dict:      # noqa: A002  (the flag is --hash)
    """Fetch the file of one candidate of the find `find` (the id `audio-find` answered) and make the listen copy. Without `confirm`: {"fetched": False, "candidate", "source", "bytes_at_most", "warnings", "message"} and nothing is
    sent. With it: {"fetched": True, "candidate", "listen": "<sha12>.wav", "seconds", "already": the id of the item the library already holds of this file or None, "warnings", "message"}.
    The file is the one the source's own answer names (no URL passes here), downloaded under the class's caps, normalised by the renderer's container; the listen copy is not an item.
    The preview also answers `sha256`, of what would be downloaded; `confirm` does it only with `hash` equal to it, and answers `stale` with the new preview otherwise."""
    ctx = core.context(project)
    ops_media._channel(ctx, "audio-fetch", channel)
    if not (type(confirm) is bool or confirm is None):
        raise core.OpsError("confirm is true or false", 2)
    name, doc, c = _found_candidate(ctx, find, candidate)
    _still_accepted(ctx, c)
    cfg, data_dir = ctx["cfg"], ctx["cfg"]["data_dir"]
    cap = media_stock.AUDIO_BYTES[c["kind"]]
    warnings = _warnings(cfg["workbench"], [c["source"]])
    sends = {"find": find, "candidate": candidate, "source": c["source"], "item": c["item"], "kind": c["kind"], "licence": c["licence"], "bytes": cap}
    held = ops_media_stock.previewed(cfg, "audio-fetch", sends, {"fetched": False, "candidate": candidate, "source": c["source"], "kind": c["kind"], "bytes_at_most": cap, "warnings": warnings,
                                                                 "message": phrases.text("VID_AUDIO_FETCH_PREVIEW", cfg, candidate=candidate, source=c["source"], mib=-(-cap // 1_000_000))}, confirm, hash)
    if held is not None:
        return held
    sources = _sources_for(ctx)
    try:
        with audio_library.scratch(data_dir) as folder:
            path, digest = _download(sources, c["source"], c["kind"], c["item"], c["licence"], folder, cap, FETCH_TIMEOUT)
            done = _normalise(ctx, path, folder, digest)
            seconds = done.get("seconds")
            audio_library.make_listen(data_dir, scratch_path=folder, normalised=done)
    except audio_library.LibError as e:
        raise _lib(e) from None
    try:
        audio_library.set_listen(data_dir, name, candidate, {"sha256": done["sha256"], "source_sha256": digest, "seconds": round(float(seconds), 3)})      # read again and written under the library's lock
        same = audio_library.find_source(data_dir, digest)
    except audio_library.LibError as e:
        raise _lib(e) from None
    return {"confirmed": True, "fetched": True, "candidate": candidate, "kind": c["kind"], "listen": done["sha256"][:12] + ".wav", "seconds": round(float(seconds), 3), "already": same["id"] if same else None,
            "warnings": warnings, "message": phrases.text("VID_AUDIO_FETCHED", cfg, candidate=candidate)}


def _credit_of(c: dict):
    """The credit line the candidate's licence asks for (built by code, as a picture's is), or None for CC0 and public domain."""
    if not media_stock.needs_credit(c["licence"]):
        return None
    return media_stock.credit_line({"licence": c["licence"], "title": c["title"], "author": c["author"], "page": c["page"], "source": c["source"]})


def audio_keep(project: str, find, candidate, item_id=None, confirm=False, channel=None, role=None) -> dict:
    """Keep the listen copy of one candidate in the project's audio library. Without `confirm`: {"stored": False, "preview": {id, kind, licence, source, author, credit, seconds, already}, "warnings"}
    and nothing is written. With it: {"stored": True, "replayed": bool, "item": the row, "credit"}. The same downloaded file twice is the same item (`replayed`). The item's `description` is the
    cleaned title; `role` (optional) is a role of the sound guide for the kind, and a sound that holds it loses it."""
    ctx = core.context(project)
    ops_media._channel(ctx, "audio-keep", channel, yes=bool(confirm))
    if not (type(confirm) is bool or confirm is None):
        raise core.OpsError("confirm is true or false", 2)
    name, doc, c = _found_candidate(ctx, find, candidate)
    _still_accepted(ctx, c)
    listen = c.get("listen")
    if listen is None:
        raise _fail("not_fetched", f"fetch {candidate} first (audio-fetch --confirm) and listen to it")
    cfg, data_dir = ctx["cfg"], ctx["cfg"]["data_dir"]
    try:
        if item_id is not None:
            audio_library.check_id(item_id)
        held = audio_library.items(data_dir)
    except audio_library.LibError as e:
        raise _lib(e) from None
    same = next((i for i in held if i["source_sha256"] == listen["source_sha256"]), None)
    if same is not None and same["kind"] != c["kind"]:
        raise _fail("exists_other_kind", f"that file is already in the library as {same['id']}, of the other kind")
    taken = {i["id"] for i in held}
    if item_id is not None and item_id in taken and same is None:
        raise _fail("usage", f"the id {item_id} is already in the library", 2)
    role = _check_role(ctx, role, c["kind"])
    chosen = same["id"] if same else (item_id or audio_library.derive_id(c["title"], taken, c["kind"]))
    description = audio_library.clean_description(c["title"])
    licence = f"{c['licence']}, {c['source']} item {c['item']}"
    author, credit = c["author"] or None, _credit_of(c)
    warnings = _warnings(cfg["workbench"], [c["source"]])
    if not confirm:
        return {"stored": False, "preview": {"id": chosen, "kind": c["kind"], "licence": licence, "source": c["source"], "author": author, "credit": credit, "seconds": listen["seconds"],
                                            "already": same["id"] if same else None, "description": description, "role": role, "takes_role_from": _holder(held, role, chosen)},
                "warnings": warnings, "warning": KEEP_WARNING}
    if same is not None:      # the same file again: it is the same item, and the listen copy is not asked for
        return {"stored": True, "replayed": True, "item": _with_role(data_dir, same, role), "credit": same["credit"]}
    try:
        with audio_library.scratch(data_dir) as folder:
            normalised = dict(audio_library.restore_listen(data_dir, listen["sha256"], folder), seconds=listen["seconds"])
            made = audio_library.add(data_dir, scratch_path=folder, normalised=normalised, kind=c["kind"], licence=licence, source_sha256=listen["source_sha256"], item_id=item_id,
                                     name=c["title"], source=c["source"], author=author, credit=credit, description=description, role=role)
        audio_library.drop_listen(data_dir, listen["sha256"])
    except audio_library.LibError as e:
        raise _lib(e) from None
    return {"stored": True, "replayed": made["replayed"], "item": _with_role(data_dir, made["item"], role if made["replayed"] else None), "credit": made["item"]["credit"]}


STARTER_CODES = {"not_ready": "not_ready", "timeout": "timeout"}


def _starter_view(entry: dict, held: dict) -> dict:
    """An entry of the guide's starter set as the answers show it: the role, kind, description, licence and source, and whether the library holds the file already (the item's id, or None)."""
    mine = held.get(entry["source_sha256"])
    return {**{k: entry[k] for k in ("role", "kind", "description", "licence", "source")}, "held": mine["id"] if mine else None}


def _starter_one(ctx: dict, sources, entry: dict) -> dict:
    """Fetch and keep one starter entry the library does not hold: {"status": "kept", "id", "role": the role the item holds, "role_kept_by": the id of the sound that kept the role, or None} or {"status": a closed
    refusal code}. Every refusal of the one entry is a code here and never stops the others."""
    cfg, data_dir = ctx["cfg"], ctx["cfg"]["data_dir"]
    kind, source = entry["kind"], entry["source"]
    if source not in media_stock.audio_sources(cfg, kind) or ops_media_stock._unaccepted(ctx, [source]):
        return {"status": "stock_off"}      # a source this project does not use for the kind, or has not accepted: nothing is sent for it
    cap = media_stock.AUDIO_BYTES[kind]
    try:
        with audio_library.scratch(data_dir) as folder:
            path, digest = _download(sources, source, kind, entry["item"], entry["licence"], folder, cap, FETCH_TIMEOUT, "licence_changed")
            if digest != entry["source_sha256"]:
                return {"status": "changed"}      # the file the source serves is not the one that was listened to: nothing is kept
            done = _normalise(ctx, path, folder, digest)
            made = audio_library.add(data_dir, scratch_path=folder, normalised=done, kind=kind, licence=f"{entry['licence']}, {source} item {entry['item']}", source_sha256=digest,
                                     name=entry["description"], source=source, description=entry["description"], role=entry["role"], role_if_free=True)
    except audio_library.LibError as e:
        return {"status": "library_full" if e.code == "library_full" else "failed"}
    except core.OpsError as e:
        code = str(e).split(":")[0]
        if code == "licence_changed":
            return {"status": "licence_changed"}
        return {"status": STARTER_CODES.get(code.replace("fetch_", "", 1), "failed")}
    try:
        item = made["item"]
        kept_by = None if item["role"] == entry["role"] or made["replayed"] else _holder(audio_library.items(data_dir), entry["role"], item["id"])
    except audio_library.LibError:
        return {"status": "failed"}      # a library that cannot be read after the keep: reported on this entry, never the whole call
    return {"status": "held" if made["replayed"] else "kept", "id": item["id"], "role": item["role"], "role_kept_by": kept_by}


def audio_starter(project: str, confirm=False, hash=None, channel=None) -> dict:      # noqa: A002  (the flag is --hash)
    """The starter set of the sound guide (CC0 and public-domain sounds only). Without `confirm` it sends nothing: {"confirmed": False, "entries": [{role, kind, description, licence, source, held}], "sources",
    "warnings", "message"}; an empty list says there is no starter set yet. With it each entry the library does not hold is fetched in order and kept: {"confirmed": True, "entries": [{role, kind, description,
    licence, source, held, status, id?, role_kept_by?}], "kept", "message"}; `status` is `kept`, `held` or `stock_off`, `changed`, `licence_changed`, `not_ready`, `timeout`, `failed`, `library_full`. A guide
    that is not valid is `guide_invalid` and nothing is sent. A role another sound holds stays with that sound. A preview that would fetch something also answers `sha256`, of what would be
    fetched; `confirm` does it only with `hash` equal to it, and answers `stale` with the new preview otherwise."""
    ctx = core.context(project)
    ops_media._channel(ctx, "audio-starter", channel, yes=bool(confirm))
    if not (type(confirm) is bool or confirm is None):
        raise core.OpsError("confirm is true or false", 2)
    guide = _guide(ctx)
    cfg, data_dir = ctx["cfg"], ctx["cfg"]["data_dir"]
    try:
        held = {i["source_sha256"]: i for i in audio_library.items(data_dir)}
    except audio_library.LibError as e:
        raise _lib(e) from None
    entries = [_starter_view(e, held) for e in guide["starter"]]
    if not entries:
        return {"confirmed": bool(confirm), "entries": [], "sources": [], "warnings": [], "message": phrases.text("VID_AUDIO_STARTER_NONE", cfg)}
    todo = [e for e in guide["starter"] if e["source_sha256"] not in held]
    names = []
    for e in todo:
        if e["source"] not in names:
            names.append(e["source"])
    if not todo:
        return {"confirmed": bool(confirm), "entries": [dict(e, status="held") for e in entries] if confirm else entries, "sources": [], "warnings": [], **({"kept": 0} if confirm else {}),
                "message": phrases.text("VID_AUDIO_STARTER_ALL_HELD", cfg)}
    sends = {"entries": [[e["role"], e["kind"], e["source"], e["item"], e["source_sha256"], e["licence"]] for e in todo]}
    held = ops_media_stock.previewed(cfg, "audio-starter", sends, {"entries": entries, "sources": names, "warnings": _warnings(cfg["workbench"], names),
                                                                   "message": phrases.text("VID_AUDIO_STARTER_PREVIEW", cfg, count=len(todo), sources=", ".join(names) or "-")}, confirm, hash)
    if held is not None:
        return held
    sources = _sources_for(ctx)
    results = {}
    for e in todo:
        results[e["source_sha256"]] = _starter_one(ctx, sources, e)
    out = []
    for e, shown in zip(guide["starter"], entries):
        got = results.get(e["source_sha256"])
        out.append(dict(shown, status="held") if got is None else dict(shown, **got))
    kept = sum(1 for r in out if r["status"] == "kept")
    return {"confirmed": True, "entries": out, "kept": kept, "warnings": _warnings(cfg["workbench"], names),
            "message": phrases.text("VID_AUDIO_STARTER_DONE", cfg, kept=kept, total=len(out))}


def audio_listen_file(project: str, file, channel=None) -> dict:
    """One listen copy for the page's player: {"media_type": "audio/wav", "data": bytes}. Only `<sha12>.wav` of a copy `audio-fetch` made and that is not yet a day old; never an item of the library."""
    ctx = core.context(project)
    ops_media._channel(ctx, "audio-listen-file", channel)
    if not (isinstance(file, str) and LISTEN_FILE.fullmatch(file)):
        raise core.OpsError("the file is <12 hexadecimal characters>.wav", 2)
    try:
        return {"media_type": "audio/wav", "data": audio_library.read_listen(ctx["cfg"]["data_dir"], file[:12])}
    except audio_library.LibError as e:
        raise _lib(e) from None


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
