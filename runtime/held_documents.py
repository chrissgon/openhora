#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The documents that wait for the person's yes (issue #1486). A code run never writes over a text its request did not write
(workcopy.returning, `mine`): the new version is kept in the run folder and enters the project when the card of the run is
released, or its pull request approved.

  <run_dir>/held/files/<path>    the new version
  <run_dir>/held/held.json       what waits: path, class, before and after (sha256); written last. An item marked `unsaid` does not
                                 wait: the run's card could not say it was lost, and the next try reads it to say it
  <run_dir>/held/before/<path>   the text that was there, saved before the new one is placed

  keep(dest, waiting, unsaid)    stores what waits (OSError when it cannot: the run fails)
  load(dest, unsaid=False)       what waits (with unsaid, the unsaid items too), each with its bytes; [] when nothing does; HeldError when it is not what was stored
  place(ctx, dest, run, task)    {"placed", "left"}: writes each text whose project file is still `before`, and records it in
                                 returned.json; a file changed or deleted since stays the person's and is listed
  release(ctx, item), done(ctx, item, ...)   place() for a released card and for an executed effect
  check(doc, payload)            an effect's document names exactly what waits
  into_copy(entries, copy)       a run made again starts from the text that waits
  listed(project, entries, n)    the lines of the card, with the lines added and removed

Standard library only. Runs on Python 3.9: python3 runtime/held_documents.py --help
"""
from __future__ import annotations

import difflib
import functools
import hashlib
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import documents  # noqa: E402  (the same folder)
import effects  # noqa: E402
import hidden_text  # noqa: E402
import ops_core as core  # noqa: E402
import ops_runs  # noqa: E402
import path_rule  # noqa: E402
import sources  # noqa: E402
import workcopy  # noqa: E402

FOLDER, LIST = "held", "held.json"
RETURNED_FILE = "returned.json"      # what the host wrote into the project after a run
COUNTED_MAX = 2000      # lines of either text up to which the card counts the lines added and removed
UNREAD = "the documents that wait in the run folder cannot be read"


class HeldError(Exception):
    """What waits in a run folder is not what was stored there."""


def record_returned(dest: str, run_id: int, task_id: int, files: list) -> None:
    """Keep <run_dir>/returned.json, what the host wrote into the project after this run (also when nothing). A record
    that cannot be written is left out: the next code step then refuses the files it cannot account for."""
    try:
        handle, temporary = tempfile.mkstemp(dir=dest, prefix=RETURNED_FILE, suffix=".tmp")
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            json.dump({"run": run_id, "task": task_id, "files": files}, f)
        os.replace(temporary, os.path.join(dest, RETURNED_FILE))
    except OSError as e:
        print(f"the record of what came back was not kept: {e.strerror}", file=sys.stderr)


def _join(top: str, rel: str) -> str:
    return os.path.join(top, *rel.split("/"))


def named(entries: list) -> list:
    """What a card's payload records of them."""
    return [{"path": e["path"], "before": e["before"], "after": e["after"]} for e in entries]


def keep(dest: str, waiting: list, unsaid: list = ()) -> None:
    folder = os.path.join(dest, FOLDER)
    shutil.rmtree(folder, ignore_errors=True)
    for entry in [*waiting, *unsaid]:
        workcopy._write(_join(os.path.join(folder, "files"), entry["path"]), entry["data"])
    items = [{"class": e["class"], **item} for e, item in zip(waiting, named(waiting))]
    items += [{"class": e["class"], **item, "unsaid": True} for e, item in zip(unsaid, named(unsaid))]
    workcopy._write(os.path.join(folder, LIST), json.dumps({"files": items}).encode("utf-8"))


def load(dest: str, unsaid: bool = False) -> list:
    folder = os.path.join(dest, FOLDER)
    if not os.path.lexists(os.path.join(folder, LIST)):
        return []
    try:
        with open(os.path.join(folder, LIST), encoding="utf-8") as f:
            items = json.load(f)["files"]
        out = []
        for item in items:
            if item.get("unsaid") and not unsaid:
                continue
            rel = item["path"]
            if path_rule.normal(rel) != rel:
                raise HeldError(f"{UNREAD}: a path is not in its normal form")
            with open(_join(os.path.join(folder, "files"), rel), "rb") as f:
                data = f.read()
            if hashlib.sha256(data).hexdigest() != item["after"]:
                raise HeldError(f"{UNREAD}: {hidden_text.shown_path(rel)} is not what was stored")
            out.append({"path": rel, "class": item["class"], "before": item["before"], "after": item["after"], "data": data})
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise HeldError(f"{UNREAD}: {type(e).__name__}") from None
    return out


def _may_write(cfg: dict, project: str, rel: str) -> bool:
    """The checks of workcopy.returning on the project's side, asked again when the text is placed."""
    target, parts = _join(project, rel), rel.split("/")
    return not (sources.inside(cfg, target) or not workcopy._project_inside(project, rel) or workcopy._protected_alias(project, target)
                or workcopy._cannot_be_written(target, ()) or any(os.path.islink(os.path.join(project, *parts[:i])) for i in range(1, len(parts))))


def unplaceable(cfg: dict, entry: dict):
    """Why the text that waits cannot enter the project now (a reason of workcopy), or None when it can, or is there."""
    project = os.path.realpath(cfg["project"])
    try:
        now = workcopy.project_sha(_join(project, entry["path"]))
    except OSError:
        return workcopy.UNREAD_KEPT
    if now == entry["after"]:
        return None
    if now != entry["before"]:
        return workcopy.CHANGED_KEPT
    return None if _may_write(cfg, project, entry["path"]) else workcopy.NOT_WRITABLE


def place(ctx: dict, dest: str, run_id: int, task_id: int, refuse: bool = False) -> dict:
    """With `refuse`, for a review card, a file that cannot be written raises its OSError instead of going to `left`: the
    card stays open, so that the next step never starts on the old text. What was placed before it stays placed."""
    cfg = ctx["cfg"]
    project = os.path.realpath(cfg["project"])
    placed, left = [], []
    with core._write_lock(cfg):
        try:
            with open(os.path.join(dest, RETURNED_FILE), encoding="utf-8") as f:
                record = list(json.load(f)["files"])
        except (OSError, ValueError, KeyError, TypeError):
            record = []
        try:
            for entry in load(dest):
                rel = entry["path"]
                target = _join(project, rel)
                if unplaceable(cfg, entry):
                    left.append(rel)
                    continue
                now = workcopy._sha256(target)
                line = {"path": rel, "before": entry["before"], "after": entry["after"]}
                saved = _join(os.path.join(dest, FOLDER, "before"), rel)
                if now == entry["after"]:
                    if line in record or workcopy._sha256(saved) != entry["before"]:
                        continue      # it was there already, or an earlier call placed and recorded it
                else:
                    try:
                        with open(target, "rb") as f:
                            workcopy._write(saved, f.read())
                        workcopy._write(target, entry["data"])
                    except OSError:      # this file alone stays as it is, and is named; the new version stays in the run folder
                        if refuse:
                            raise
                        left.append(rel)
                        continue
                record.append(line)      # also for a write whose record a crash lost
                record_returned(dest, run_id, task_id, record)
                placed.append({"path": rel, "class": entry["class"]})
        finally:      # also when a later file stopped it: what was placed is pushed
            if placed and documents.enabled(cfg):
                ops_runs._push_after_run(ctx, {"returned": placed})
    return {"placed": [p["path"] for p in placed], "left": left}


def release(ctx: dict, item: dict, mode: bool = False) -> dict:
    """place() for a card about to be released; OpsError when what it shows cannot be placed, and nothing is released. With
    `mode`, a release nobody reads the result of, one text that cannot be placed refuses it before any is placed."""
    payload = item.get("payload") or {}
    try:
        if named(load(payload.get("run_dir") or "")) != payload.get("held"):
            raise HeldError(f"{UNREAD}: they are not the ones the card names")
        stay = [(e["path"], why) for e in load(payload["run_dir"]) if (why := unplaceable(ctx["cfg"], e))] if mode else []
        if stay:
            raise HeldError("; ".join(f"{hidden_text.shown_path(path)}: {why}" for path, why in stay))
        return place(ctx, payload["run_dir"], item["run_id"], item["task_id"], refuse=True)
    except (HeldError, OSError) as e:
        raise core.OpsError(f"pending decision {item['id']} is not released: {e}; answer it to run the task again, or cancel "
                            "the request", 1) from None


def check(ctx: dict, item: dict, doc: dict) -> dict:
    """The effect's document, when its decision is still open and it names exactly what waits in the run folder.
    Asked under the write lock, which a no takes too (resolving). EffectError("deviation") else."""
    if doc.get("documents"):
        payload = item.get("payload") or {}
        if core._stored(ctx, ctx["store"].pending_get, item["id"])["status"] != "open":
            raise effects.EffectError("deviation", f"pending decision {item['id']} is no longer open")
        try:
            waiting = [{"path": e["path"], "sha256": e["after"]} for e in load(payload.get("run_dir") or "")]
        except HeldError as e:
            raise effects.EffectError("deviation", str(e)) from None
        if waiting != doc["documents"]:
            raise effects.EffectError("deviation", "the documents that wait are not the ones the effect names")
    return doc


def resolving(ctx: dict, item: dict):
    """The store's pending_resolve for an answer or a rejection of `item`. When documents wait on it, it takes the write
    lock: a no given while they are placed, or while their effect is executed, waits and is then refused."""
    stored = ctx["store"].pending_resolve
    if not (item.get("payload") or {}).get("held"):
        return stored

    @functools.wraps(stored)
    def under_the_lock(*args, **kwargs):
        with core._write_lock(ctx["cfg"]):
            return stored(*args, **kwargs)

    return under_the_lock


def done(ctx: dict, item: dict, doc: dict, approval_id, result: dict, actor=None) -> dict:
    """An executed effect: what waits is placed, then the effect is done. The effect is out, so no failure to place keeps it
    open (answered or rejected, it would be sent again, or said to be rejected): the result names what was not placed."""
    placed = None
    if doc.get("documents"):
        try:
            placed = place(ctx, item["payload"]["run_dir"], item["run_id"], item["task_id"])
        except Exception as e:
            placed = _not_placed(ctx, doc, e)
    if placed is not None:
        result = {**result, "documents": placed}      # kept with the decision, not only answered
    out = core._stored(ctx, ctx["store"].effect_done, item["id"], approval_id, by="user", result=result, actor=actor)
    return out if placed is None else {**out, "documents": placed}


def _not_placed(ctx: dict, doc: dict, error: Exception) -> dict:
    """What the project holds after a placing that broke off: the paths that have the new text, and the others."""
    project = os.path.realpath(ctx["cfg"]["project"])
    there = [d["path"] for d in doc["documents"] if workcopy._sha256(_join(project, d["path"])) == d["sha256"]]
    return {"placed": there, "left": [d["path"] for d in doc["documents"] if d["path"] not in there], "error": type(error).__name__}


def into_copy(entries: list, copy: str) -> None:
    for entry in entries:
        workcopy._write(_join(copy, entry["path"]), entry["data"])


def listed(project: str, entries: list, most: int) -> str:
    """One line for each document that waits, with the lines added and removed against the project's text now."""
    lines = []
    for entry in entries[:most]:
        try:
            with open(_join(project, entry["path"]), "rb") as f:
                old = f.read().decode("utf-8", errors="replace").splitlines()
        except OSError:
            old = []
        new = entry["data"].decode("utf-8", errors="replace").splitlines()
        if max(len(old), len(new)) > COUNTED_MAX:      # comparing two long texts takes seconds, under the write lock
            lines.append(f"- waiting: {hidden_text.shown_path(entry['path'])}")
            continue
        codes = difflib.SequenceMatcher(None, old, new).get_opcodes()      # autojunk: repetitive lines take half a minute without it
        added = sum(j2 - j1 for tag, _i1, _i2, j1, j2 in codes if tag != "equal")
        removed = sum(i2 - i1 for tag, i1, i2, _j1, _j2 in codes if tag != "equal")
        lines.append(f"- waiting: {hidden_text.shown_path(entry['path'])} (+{added} -{removed} lines)")
    if len(entries) > most:
        lines.append(f"- and {len(entries) - most} more")
    return "\n".join(lines)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
