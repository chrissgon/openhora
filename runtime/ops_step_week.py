#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The `week` service of a step kind (package PB22): `WeekPosts`, what `prepare-week` (runtime/step_prepare_week.py) asks to add the `week-post` tasks of its
week and to say the week. Split from runtime/ops_step_seams.py (size budget), which hands it its error class and puts it in `services()`.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import publish_document  # noqa: E402
import steps  # noqa: E402
import week_document  # noqa: E402
import week_summary  # noqa: E402

WEEK_PARENT_KIND = "prepare-week"      # the names of runtime/step_prepare_week.py's and runtime/step_week_post.py's kinds, which this module cannot import (a test holds them equal)
WEEK_CHILD_KIND = "week-post"
ATTACH_KIND = "attach-image"      # runtime/step_attach_image.py's kind: the images of a week that were refused are read from its tasks


class WeekPosts:
    """The posts of a week (package PB22): what `prepare-week` asks to add the `week-post` tasks of its week and to say the week (runtime/step_prepare_week.py).
    `add` adds one task of the kind `week-post` to the caller's OWN request, only for a caller that is a running `prepare-week` task, with the kind taken from
    this module's constant and the request taken from the caller's row; `added` and `refusals` read; `summary` writes the week's summary record that the
    messaging bridge sends (runtime/week_summary.py). It opens no decision and approves nothing: each task added opens its own, which the person approves."""

    def __init__(self, ctx: dict, error):
        self._ctx, self._error = ctx, error

    def _caller(self, task_id: int) -> dict:
        store, conn = self._ctx["store"], self._ctx["conn"]
        try:
            row = store.task_get(conn, task_id)
        except store.StoreError:
            raise self._error("refused") from None
        if row.get("step_kind") != WEEK_PARENT_KIND or row.get("state") != "running" or row.get("parent_id") is None:
            raise self._error("refused")
        return row

    def _tasks(self, request_id: int) -> list:
        store, conn = self._ctx["store"], self._ctx["conn"]
        return [r for r in store.tasks_list(conn, request_id) if r.get("parent_id") == request_id]

    def add(self, task_id: int, content: str, platform: str) -> dict:
        """The `week-post` task of this post in the caller's request: {"task", "key", "state", "added"}. The same post twice is the same task
        (`added` False); the same key with other arguments is `post_conflict`."""
        caller = self._caller(task_id)
        found = publish_document.CONTENT_PATH.fullmatch(content) if isinstance(content, str) else None
        if not found or not isinstance(platform, str) or not publish_document.PLATFORM.fullmatch(platform):
            raise self._error("refused")
        key, args = week_document.child_key(found.group("key")), {"post": content, "platform": platform}
        for row in self._tasks(caller["parent_id"]):
            if row.get("key") == key:
                if row.get("step_kind") == WEEK_CHILD_KIND and row.get("step_args") == args:
                    return {"task": row["id"], "key": key, "state": row["state"], "added": False}
                raise self._error("post_conflict")
        try:
            made = steps.add_task(self._ctx["store"], self._ctx["conn"], WEEK_CHILD_KIND, args, key=key, title=f"Publish {found.group('key')}",
                                  text="One post of the week: prepared, then opened for its own approval (prepare-week).",
                                  request_id=caller["parent_id"], depends_on=[caller["key"]])
        except (steps.StepFailure, self._ctx["store"].StoreError):
            raise self._error("refused") from None
        return {"task": made["task"], "key": key, "state": made["state"], "added": True}

    def added(self, task_id: int) -> list:
        """[{"task", "key", "content", "state"}] of the `week-post` tasks of the caller's request."""
        caller = self._caller(task_id)
        return [{"task": r["id"], "key": r["key"], "content": (r.get("step_args") or {}).get("post"), "state": r["state"]}
                for r in self._tasks(caller["parent_id"]) if r.get("step_kind") == WEEK_CHILD_KIND]

    def refusals(self, task_id: int) -> list:
        """The images refused by the `attach-image` tasks of the caller's request that are done, each cut to {"post", "limit", "found", "allowed"} and
        checked; anything else is dropped."""
        caller, out = self._caller(task_id), []
        for row in self._tasks(caller["parent_id"]):
            if row.get("step_kind") != ATTACH_KIND or row.get("state") != "done":
                continue
            try:
                refused = row["step_state"]["steps"]["attach"]["result"]["refused"]
            except (KeyError, TypeError):
                continue
            for entry in refused if isinstance(refused, list) else []:
                cut = week_document.refusal_of(entry)
                if cut is not None:
                    out.append(cut)
        return out[:week_document.POSTS_MAX]

    def summary(self, task_id: int, cycle: int, record: dict) -> str:
        """Write the week's summary record (the caller's task and the time are set here); returns its path. StepServiceError summary_refused."""
        self._caller(task_id)
        try:
            return week_summary.write(self._ctx["cfg"]["data_dir"], {**record, "task": task_id, "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, cycle)
        except (ValueError, OSError):
            raise self._error("summary_refused") from None


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
