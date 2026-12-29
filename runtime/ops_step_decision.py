#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The `design_decision` service of a step kind (package PB23): `DesignDecisions`, what the step kind `design-decision` (runtime/step_design_decision.py) asks to
add its record task and to know that every post it waits for was approved. Split from runtime/ops_step_seams.py (size budget), which hands it its error class and
puts it in `services()`.

The service has two public methods and no others. Both take the id of the task that asks and read that task's own row, never an argument's word:

  add_record(task_id)   one task of the kind `design-decision` in the record form, added to the caller's OWN request (its `parent_id`), only for a running flow-form
                        caller, once (a retry finds it), depending on the `week-post` task of every post the week's `attach-image` task attached
  approved(task_id)     true only for a record task whose every dependency is a `week-post` task that is `done` (a week-post task is done only on the approval of its
                        post's exact hash)

It writes no file and approves nothing.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import publish_document  # noqa: E402
import steps  # noqa: E402

DECISION_KIND = "design-decision"      # the names of runtime/step_design_decision.py's, runtime/step_week_post.py's and runtime/step_attach_image.py's kinds, which this module cannot import (a test holds them equal)
ATTACH_KIND = "attach-image"
WEEK_CHILD_KIND = "week-post"
RECORD_TASK = "decision-record"


class DesignDecisions:
    """The record task of a week's design decision (package PB23): see the module's docstring."""

    def __init__(self, ctx: dict, error):
        self._ctx, self._error = ctx, error

    def _caller(self, task_id) -> dict:
        store, conn = self._ctx["store"], self._ctx["conn"]
        if not isinstance(task_id, int) or isinstance(task_id, bool):
            raise self._error("refused")
        try:
            row = store.task_get(conn, task_id)
        except store.StoreError:
            raise self._error("refused") from None
        if row.get("step_kind") != DECISION_KIND or row.get("state") != "running" or row.get("parent_id") is None:
            raise self._error("refused")
        return row

    def _tasks(self, request_id: int) -> list:
        store, conn = self._ctx["store"], self._ctx["conn"]
        return [r for r in store.tasks_list(conn, request_id) if r.get("parent_id") == request_id]

    def add_record(self, task_id: int) -> dict:
        """{"added": bool, "why": "added"|"present"|"no_image_posts"|"not_offered", "task": id|None, "posts": int}. StepServiceError refused for a caller that
        is not a running flow-form `design-decision` task."""
        caller = self._caller(task_id)
        args = caller.get("step_args") or {}
        if args.get("record"):
            raise self._error("refused")
        rows = self._tasks(caller["parent_id"])
        attached, children, present = set(), {}, None
        for row in rows:
            kind = row.get("step_kind")
            if row.get("key") == RECORD_TASK:
                present = row
            elif kind == ATTACH_KIND and row.get("state") == "done":
                try:
                    items = row["step_state"]["steps"]["attach"]["result"]["attached"]
                except (KeyError, TypeError):
                    continue
                for item in items if isinstance(items, list) else []:
                    post = item.get("post") if isinstance(item, dict) else None
                    if isinstance(post, str) and publish_document.CONTENT_PATH.fullmatch(post):
                        attached.add(post)
            elif kind == WEEK_CHILD_KIND and row.get("state") != "cancelled":      # cancelled: the week went by hand
                post = (row.get("step_args") or {}).get("post")
                if isinstance(post, str):
                    children[post] = row["key"]
        if present is not None:
            return {"added": False, "why": "present", "task": present["id"], "posts": len(attached)}
        if not attached:
            return {"added": False, "why": "no_image_posts", "task": None, "posts": 0}
        if any(p not in children for p in attached):
            return {"added": False, "why": "not_offered", "task": None, "posts": len(attached)}
        try:
            made = steps.add_task(self._ctx["store"], self._ctx["conn"], DECISION_KIND, {"week": args.get("week"), "record": True}, key=RECORD_TASK,
                                  title="Record the images' direction",
                                  text="Record the week's image direction as decided, now that every image post is approved (design-decision).",
                                  request_id=caller["parent_id"], depends_on=[children[p] for p in sorted(attached)])
        except (steps.StepFailure, self._ctx["store"].StoreError):
            raise self._error("refused") from None
        return {"added": True, "why": "added", "task": made["task"], "posts": len(attached)}

    def approved(self, task_id: int) -> bool:
        """Whether the caller is a record task whose every dependency is a done `week-post` task (and it has one)."""
        store, conn = self._ctx["store"], self._ctx["conn"]
        try:
            row = store.task_get(conn, task_id) if isinstance(task_id, int) and not isinstance(task_id, bool) else None
        except store.StoreError:
            return False
        if not row or row.get("step_kind") != DECISION_KIND or not (row.get("step_args") or {}).get("record"):
            return False
        deps = list(row.get("depends_on") or [])
        if not deps:
            return False
        try:
            found = [store.task_get(conn, d) for d in deps]
        except store.StoreError:
            return False
        return all(t.get("step_kind") == WEEK_CHILD_KIND and t.get("state") == "done" for t in found)


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
