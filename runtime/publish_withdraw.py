#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Withdrawing a scheduled post (package PB18): when a request is cancelled, a decision is rejected or a request ends cancelled while its post was being
scheduled, the job `publish-<key>` that approval set is cancelled, through the scheduler's own `cancel` verb (its dry run, then `--confirmed`).

  request(ctx, request_id, skip)   the posts of the request's `publish-post` tasks that have a job folder, withdrawn
  task(ctx, task_id)               the same for one task
  after_approval(ctx, task)        the same for the task when its request was cancelled while the approval was scheduling (not when it ended "nothing to do")

A post is looked for only where this task's approval set a job: the task's effect document (a post of the word `publish`) names the key, the folder the
scheduling made for that key and the first 16 characters of the task's approved hash must exist, and the scheduler's `list` must show the job of that id
running runtime/publish_job.py with that key and that hash: another approval's job of the same key, or a job some other tool set, is never cancelled. Each answer is {"job", "state", "by_hand"} where state is `cancelled` or `not_cancelled` (the scheduler would not: the job already ran,
was never set, or the scheduler could not be asked; the reason is given, and `by_hand` says how to look and cancel). Nothing here raises: it runs after a
cancel or a rejection that has already been recorded, and a failure to withdraw is reported, never hidden.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import effect_publish  # noqa: E402
import error_place  # noqa: E402
import effects  # noqa: E402
import publish_document  # noqa: E402
import publish_schedule  # noqa: E402

STEP_KIND = "publish-post"
STEP_KINDS = ("publish-post", "week-post")      # PB22: the kinds whose tasks prepare a post (runtime/step_week_post.py is `publish-post`'s own preparation)
EFFECTS_DIR = "step-effects"      # <data_dir>/step-effects/<task id>/<cycle>/effect.json (runtime/ops_step_effects.py)


def posts_of(data_dir: str, task_id: int) -> list:
    """[(key, approved hash)] of the posts the task prepared, from its effect documents (every cycle): only a document that is a post of the word
    `publish` (`effect` and `operation`), whose key is a name. The hash is the one the person approves: the sha256 of the document's canonical text."""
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
            if doc["effect"] != publish_document.WORD or doc["operation"] != publish_document.OPERATION:
                continue
            key, digest = doc["idempotency_key"], publish_document.sha(effects._text(doc))
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if isinstance(key, str) and publish_document.KEY.fullmatch(key) and (key, digest) not in found:
            found.append((key, digest))
    return found


def runs_this_approval(job, key: str, digest: str) -> bool:
    """Whether the scheduler's job is the one this approval set: its id is `publish-<key>` and its argv runs runtime/publish_job.py with --key <key> and
    --approved-sha256 <digest>."""
    argv = job.get("argv") if isinstance(job, dict) else None
    if job.get("id") != publish_schedule.job_id(key) or not isinstance(argv, list) or not all(isinstance(a, str) for a in argv):
        return False
    # The real scheduler stores the argv with every file argument swapped for its copy in the job's own folder (`files/<file name>`), so the script is
    # recognised by its file name; the id, `--key` and `--approved-sha256` are not files and stay as they were scheduled.
    ran = any(os.path.basename(a) == publish_schedule.JOB_SCRIPT for a in argv)
    pair = lambda flag, value: any(argv[i] == flag and argv[i + 1] == value for i in range(len(argv) - 1))  # noqa: E731
    return ran and pair("--key", key) and pair("--approved-sha256", digest)


JOB_ID = re.compile(r"[a-z0-9][a-z0-9.-]{0,62}")      # the scheduler's rule for a job id
UNREAD = "the scheduler cannot read the saved data of this job, so it is not known whether this approval set it"


def not_cancelled_because(answer):
    """Why the scheduler's answer to `cancel --confirmed` does not say the post was stopped before it could go out, or None. Only a clear status
    `cancelled` says it: an answer that is no object, has no status or has one that says nothing of how the job ended is never taken as cancelled."""
    answer = answer if isinstance(answer, dict) else {}
    status = answer.get("status")
    if answer.get("record_problem"):
        return "the job was stopped, but its saved data could not be used, so it is not known whether it ran: look for the post"
    if status == "done":
        return "the job already ran, so the post is out: look for it"
    if status == "failed" or answer.get("interrupted"):
        return "the job was stopped while it ran or had failed, so the post may be out: look for it"
    if status in ("refused", "missed"):
        return f"the job had already ended without publishing ({status})"
    if status != "cancelled":
        return "the scheduler did not say what happened to the job, so it is not known whether it ran: look for the post"
    if answer.get("unloaded") is False:
        return "the job is recorded as cancelled and will not run, but its removal could not be confirmed: run the scheduler's cancel again"
    return None


def withdraw_job(call, key: str, digest: str) -> dict:
    """Cancel the job this approval set, with the scheduler's cancel verb (the dry run, then `--confirmed`), after the scheduler's `list` shows that the
    job of that id is this approval's."""
    job = publish_schedule.job_id(key)
    by_hand = publish_document.withdraw_by_hand(key)

    def not_cancelled(reason: str) -> dict:
        return {"job": job, "state": "not_cancelled", "reason": reason[:200], "by_hand": f"if the post is still scheduled, {by_hand}"}
    try:
        listed = call.scheduler("list", [])
        jobs = listed.get("jobs") if isinstance(listed, dict) else None
        if not isinstance(jobs, list):
            return not_cancelled("the scheduler's list is not a list of jobs")
        if not any(isinstance(j, dict) and runs_this_approval(j, key, digest) for j in jobs):
            unread = [str(j.get("id")) for j in jobs if isinstance(j, dict) and j.get("status") == "unreadable"]
            if job in unread:
                return not_cancelled(UNREAD)
            if any(not JOB_ID.fullmatch(other) for other in unread):      # a folder whose name says nothing of whose job it holds
                return not_cancelled("the scheduler cannot read the saved data of a job that may be this one, so it is not known whether this approval set it")
            return not_cancelled("no job of the scheduler was set by this approval (it already ran, or another approval or another tool owns the id)")
        plan = ["--id", job]
        shown = call.scheduler("cancel", plan + ["--dry-run"])
        would = shown.get("would_cancel") if isinstance(shown, dict) else None
        if isinstance(would, dict) and would.get("status") == "unreadable":
            return not_cancelled(UNREAD)
        answer = call.scheduler("cancel", plan + ["--confirmed"])
        why = not_cancelled_because(answer)
        if why:
            return not_cancelled(why)
    except effects.EffectError as e:
        return not_cancelled(str(e.reason))
    return {"job": job, "state": "cancelled", "by_hand": by_hand}


def approved(data_dir: str, task_id: int) -> list:
    """[(key, approved hash)] of the task's posts whose approval made a snapshot folder: a job may have been set. The folder stays after a withdrawal."""
    return [(k, d) for k, d in posts_of(data_dir, task_id) if os.path.isdir(publish_schedule.snapshot_folder(data_dir, k, d))]


def task(ctx: dict, task_id: int) -> list:
    """The posts of one task whose approval made a snapshot folder, withdrawn. [] when it set no job."""
    try:
        mine = approved(ctx["cfg"]["data_dir"], task_id)
        if not mine:
            return []
        call = effect_publish.caller(ctx["cfg"], ctx["root"])
        return [withdraw_job(call, k, d) for k, d in mine]
    except Exception as e:      # noqa: BLE001 - this runs after a cancel that is recorded: say what could not be done, never fail it
        if isinstance(e, effects.EffectError):      # the platform's own reason
            why = f"{e.__class__.__name__}: {str(e)[:150]}"
        else:      # this answer can reach a phone: the type alone, and the place goes to the log (#1496)
            why = e.__class__.__name__
            print(f"error: a scheduled post could not be withdrawn: {error_place.trail(e)}", file=sys.stderr)
        return [{"job": None, "state": "not_cancelled", "reason": why,
                 "by_hand": "read the scheduler's `list` for jobs named publish-<key> and cancel the ones whose post should not go out"}]


def request(ctx: dict, request_id: int, skip=()) -> list:
    """The posts of the request's `publish-post` and `week-post` tasks, withdrawn, except the tasks in `skip` (a write that is running: its own approval withdraws it)."""
    store, out = ctx["store"], []
    try:
        rows = store.tasks_list(ctx["conn"], request_id)
    except Exception:      # noqa: BLE001
        return []
    for row in rows:
        if row.get("step_kind") in STEP_KINDS and row["id"] not in skip:
            out += task(ctx, row["id"])
    return out


def after_approval(ctx: dict, task_row: dict) -> list:
    """What an approval does once its job is set: if the request was cancelled meanwhile, the job is cancelled. [] otherwise. A request that is
    `cancelled` with a `nothing_code` was not cancelled by anybody: it ended "nothing to do" (#1155), possibly by this very approval closing its last
    task, and the post the person approved stays."""
    try:
        parent = task_row.get("parent_id")
        request = None if parent is None else ctx["store"].task_get(ctx["conn"], parent)
        if request is None or request["state"] != "cancelled" or request.get("nothing_code"):
            return []
    except Exception:      # noqa: BLE001
        return []
    return task(ctx, task_row["id"])


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
