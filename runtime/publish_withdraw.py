#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Withdrawing a scheduled post (package PB18): when a request is cancelled, a decision is rejected or a request ends cancelled while its post was being
scheduled, the job `publish-<key>` that approval set is cancelled, through the scheduler's own `cancel` verb (its dry run, then `--confirmed`).

  request(ctx, request_id, skip)   the posts of the request's `publish-post` tasks that have a job folder, withdrawn
  task(ctx, task_id)               the same for one task
  after_approval(ctx, task)        the same for the task when its request was cancelled while the approval was scheduling

A post is looked for only where a job was set: the task's effect document names the key, and the folder the scheduling made for that key in the data
folder must exist. Each answer is {"job", "state", "by_hand"} where state is `cancelled` or `not_cancelled` (the scheduler would not: the job already ran,
was never set, or the scheduler could not be asked; the reason is given, and `by_hand` says how to look and cancel). Nothing here raises: it runs after a
cancel or a rejection that has already been recorded, and a failure to withdraw is reported, never hidden.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import effect_publish  # noqa: E402
import effects  # noqa: E402
import publish_document  # noqa: E402
import publish_schedule  # noqa: E402

STEP_KIND = "publish-post"
EFFECTS_DIR = "step-effects"      # <data_dir>/step-effects/<task id>/<cycle>/effect.json (runtime/ops_step_effects.py)


def keys_of(data_dir: str, task_id: int) -> list:
    """The keys of the posts the task prepared, from its effect documents (every cycle): a name that is a key, once each."""
    base = os.path.join(data_dir, EFFECTS_DIR, str(task_id))
    found = []
    try:
        cycles = sorted(os.listdir(base))
    except OSError:
        return []
    for cycle in cycles:
        path = os.path.join(base, cycle, effects.EFFECT_FILE)
        try:
            with open(path, encoding="utf-8") as f:
                doc = json.load(f)
            key = doc["idempotency_key"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if isinstance(key, str) and publish_document.KEY.fullmatch(key) and key not in found:
            found.append(key)
    return found


def has_job_folder(data_dir: str, key: str) -> bool:
    """Whether the scheduling made a folder for the key (it makes it before it asks the scheduler, so a folder is no proof that a job exists)."""
    return os.path.isdir(os.path.join(data_dir, publish_schedule.FOLDER, key))


def withdraw_job(call, key: str) -> dict:
    """Cancel the job of the key with the scheduler's cancel verb: the dry run, then `--confirmed`."""
    job = publish_schedule.job_id(key)
    by_hand = publish_document.withdraw_by_hand(key)
    plan = ["--id", job]
    try:
        call.scheduler("cancel", plan + ["--dry-run"])
        call.scheduler("cancel", plan + ["--confirmed"])
    except effects.EffectError as e:
        return {"job": job, "state": "not_cancelled", "reason": str(e.reason)[:200], "by_hand": f"if the post is still scheduled, {by_hand}"}
    return {"job": job, "state": "cancelled", "by_hand": by_hand}


def task(ctx: dict, task_id: int) -> list:
    """The posts of one task, withdrawn. [] when it set no job."""
    try:
        data_dir = ctx["cfg"]["data_dir"]
        keys = [k for k in keys_of(data_dir, task_id) if has_job_folder(data_dir, k)]
        if not keys:
            return []
        call = effect_publish.caller(ctx["cfg"], ctx["root"])
        return [withdraw_job(call, k) for k in keys]
    except Exception as e:      # noqa: BLE001 - this runs after a cancel that is recorded: say what could not be done, never fail it
        return [{"job": None, "state": "not_cancelled", "reason": f"{e.__class__.__name__}: {str(e)[:150]}",
                 "by_hand": "read the scheduler's `list` for jobs named publish-<key> and cancel the ones whose post should not go out"}]


def request(ctx: dict, request_id: int, skip=()) -> list:
    """The posts of the request's `publish-post` tasks, withdrawn, except the tasks in `skip` (a write that is running: its own approval withdraws it)."""
    store, out = ctx["store"], []
    try:
        rows = store.tasks_list(ctx["conn"], request_id)
    except Exception:      # noqa: BLE001
        return []
    for row in rows:
        if row.get("step_kind") == STEP_KIND and row["id"] not in skip:
            out += task(ctx, row["id"])
    return out


def after_approval(ctx: dict, task_row: dict) -> list:
    """What an approval does once its job is set: if the request was cancelled meanwhile, the job is cancelled. [] otherwise."""
    try:
        parent = task_row.get("parent_id")
        if parent is None or ctx["store"].task_get(ctx["conn"], parent)["state"] != "cancelled":
            return []
    except Exception:      # noqa: BLE001
        return []
    return task(ctx, task_row["id"])


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
