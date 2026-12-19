#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""What a skill task receives from the reply stop of the step task it depends on (package PB24): the person's answer to the week's numbers and the files they sent.

  handed(ctx, task)   {"text": the request text, "sources": [source ids]}, or None

A step task of the kind `ask-and-wait` (runtime/step_ask_and_wait.py) ends its `reply` stop with the decision's id in its step result; the answer's text is only in
that decision, in the store (limit L87). The task that depends on the step is given the question and the answer as its request text (runtime/ask_document.py `frame`),
and the sources the answering sender added through a messaging app between the first question and the task's start: the converted text of a CSV file or a spreadsheet,
at most MAX_SOURCES of them. A file that is only held (an image, a file nobody added) has no source and is never among them. The request's own text is not given to such a task.

Sibling of runtime/ops_task_run.py, which calls it. The shared names come from ops_core. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import ask_document  # noqa: E402
import ops_core as core  # noqa: E402

MAX_SOURCES = 5


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _when(value):
    """A datetime with its zone from a stored time (the store writes a `Z`), or None."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith(("Z", "z")) else value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=datetime.timezone.utc)


def _answered_step(ctx: dict, task: dict):
    """The newest step task among the task's direct dependencies whose reply stop ended answered: (the task, the stop's result), or None."""
    store, found = ctx["store"], []
    for task_id in task.get("depends_on") or []:
        dependency = core._stored(ctx, store.task_get, task_id)
        result = ((((dependency.get("step_state") or {}).get("steps") or {}).get("reply") or {}).get("result")) or {}
        if dependency.get("step_kind") and result.get("answered") is True:
            found.append((dependency, result))
    return max(found, key=lambda item: item[0]["id"]) if found else None


def handed(ctx: dict, task: dict):
    """What a skill task receives from the reply stop of a step task it depends on: {"text": the request text, "sources": [source ids]}, or None when no
    direct dependency is a step task whose `reply` stop ended answered."""
    if task.get("step_kind"):
        return None
    store = ctx["store"]
    chosen = _answered_step(ctx, task)
    if chosen is None:
        return None
    step, result = chosen
    decision = core._stored(ctx, store.pending_get, result.get("decision"))
    if decision["status"] != "resolved" or decision.get("resolution") != "answered" or (decision.get("payload") or {}).get("reply") is not True \
            or decision["task_id"] != step["id"] or not (decision.get("answer") or "").strip():
        return None
    text = ask_document.frame(decision["body"], decision["answer"], decision.get("resolved_at") or "")
    return {"text": text, "sources": _sources(ctx, decision, result)}


def _sources(ctx: dict, decision: dict, result: dict) -> list:
    """The source ids of the files the answering sender added between the first question and now, newest first, at most MAX_SOURCES."""
    first, now = _when(result.get("first")), _when(_now())
    if first is None:
        return []
    actor = decision.get("actor") or ""
    only = None
    if actor.startswith("messaging:"):
        parts = actor.split(":", 3)
        if len(parts) == 4:
            only = (parts[1], parts[3])
    rows = core._stored(ctx, ctx["store"].attachments_list, ["added"])
    chosen = []
    for row in rows:
        at = _when(row.get("decided_at"))
        if not row.get("source_id") or at is None or not first <= at <= now:
            continue
        if only is not None and (row.get("platform"), row.get("sender")) != only:
            continue
        chosen.append((at, row["id"], row["source_id"]))
    chosen.sort(reverse=True)
    return list(dict.fromkeys(source for _at, _id, source in chosen))[:MAX_SOURCES]


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
