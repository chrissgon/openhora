#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""A task that a limit stopped, and the person who has it go on from its unfinished files (#1590; TASK-GO-ON).

A start that a limit in dollars, in tokens, of the day or in time stopped leaves a copy with its files. What passes the checks of a finished run is stored in
its run folder as a change set marked `unfinished` and `blocked` (runtime/ops_task_run.py `_keep_unfinished`): nothing enters the project, no other task,
review, card or delivery reads it, and the next start does not get it by itself. Only `retry` with the choice `go_on` gives it to the next start of the
same task; without it the start begins from zero, also after a choice made before.

  at_a_limit(result)           whether a failed run was stopped by one of those limits, and not by the person, the provider or the tool
  bring_back(dest)             the copy of the last start back in its place, when that start was set aside and no money was left for another
  offered(ctx, row)            {"go_on": {"files": how many}} for a task row the person may ask it for, else {}: what the page and the terminal show
  said(ctx, row)               the task row, its note without the offer when the choice is no longer there
  choose(ctx, task)            the run whose files the next start gets; OpsError in the person's words when they cannot be used
  asked(ctx, task, runs)       the set the person asked this start to go on from, or None; the choice is used once
  went_on(current, task_id)    how many unfinished files the work of this task began with, or 0: its result then waits for the person in every mode

The files are used only as they were stored (each hash is checked) and only while the project has, at each of their paths, what the stopped start found there,
and while no other step of the request finished work since: the set holds all the work of the request, as every change set does.
A choice that cannot be kept is refused before anything is spent, never turned into a start from zero. git, project_bytes and stopped_by are read here and by the
run itself. Standard library only. Runs on Python 3.9: python3 runtime/go_on.py --help
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import changeset  # noqa: E402  (the same folder)
import costs  # noqa: E402  (the names of the folders of a start that was set aside)
import ops_core as core  # noqa: E402
import phrases  # noqa: E402

OFFER = "GO_ON_OFFER"      # the end of the note of a stop whose files were kept
CURSOR = "go-on:{}"      # the choice of the person for a task: the id of the run whose files the next start gets (written by the store's task_retry)
MOVED, OTHER_WORK, UNREADABLE = "GO_ON_PROJECT_CHANGED", "GO_ON_OTHER_WORK", "GO_ON_NOT_READABLE"
UNFINISHED_LINE = ("Before anything else: your copy holds the files of an earlier start of this task, which was stopped before it ended. They are "
                   "unfinished: nobody checked them, and one of them may end in the middle. Read each one and check it against what this task "
                   "asks before you build on it; write again what does not hold:")


def git(project: str, *args) -> "subprocess.CompletedProcess":
    """git in the project (the person's own repository, run by the host); never in a copy a run touched."""
    return subprocess.run(["git", "-C", project, *args], capture_output=True, text=True, errors="surrogateescape", timeout=120,
                          check=False)      # a name that is not UTF-8 stays itself


def project_bytes(project: str, rel: str):
    """The bytes of a project's file at rel, or None when it is not a regular file inside the project."""
    path = os.path.join(project, *rel.split("/"))
    real = os.path.realpath(path)
    if os.path.islink(path) or not os.path.isfile(path) or not real.startswith(os.path.realpath(project) + os.sep):
        return None
    with open(path, "rb") as f:
        return f.read()


def stopped_by(project: str, current: dict, commit: str):
    """Why the change set cannot go on at the project's commit, as the end of a sentence, else None. It goes on when
    its own commit is that one or an ancestor of it and no path changed between them touches a path of the set. When
    one of those paths is a .gitignore, every path of the set is also still versioned (else an ignore rule added since
    would drop a file without a word): only then, since a file the change itself stops ignoring is not versioned in
    the project yet. The paths named are the set's own."""
    base = current.get("project_commit")
    paths = [f["path"] for f in current.get("files") or []] + list(current.get("removed") or [])
    if base == commit:
        return None
    if git(project, "--no-replace-objects", "merge-base", "--is-ancestor", str(base), commit).returncode != 0:
        return ", which does not come from it"
    done = subprocess.run(["git", "--no-replace-objects", "-C", project, "diff", "--name-only", "-z", "--no-renames", "--ignore-submodules=none",
                           str(base), commit, "--"], capture_output=True, timeout=120, check=False)
    if done.returncode != 0:
        return ", and git cannot say what changed between them"
    moved = [p for p in done.stdout.decode("utf-8", "surrogateescape").split("\0") if p]
    touched = sorted(p for p in paths if any(changeset.touches(p, other) for other in moved))
    if touched:
        return f", and these files of the change were changed since: {', '.join(touched)}"
    if any(p.rsplit("/", 1)[-1].casefold() == ".gitignore" for p in moved):
        lost = sorted(set(paths) - set(changeset.versioned_in(project, paths)))
        if lost:
            return f", and the project no longer versions these files of the change: {', '.join(lost)}"
    return None


def request_run_dirs(ctx: dict, request_id: int) -> list:
    """The run folders of the completed runs of a request's tasks, newest first."""
    runs = []
    for t in core._stored(ctx, ctx["store"].tasks_list, request_id):
        if t["parent_id"] is not None:
            runs += [r for r in core._stored(ctx, ctx["store"].task_runs_list, t["id"]) if r["status"] == "ok" and r["run_dir"]]
    return [r["run_dir"] for r in sorted(runs, key=lambda r: r["id"], reverse=True)]


def at_a_limit(result: dict) -> bool:
    kind = (result.get("failure") or {}).get("kind")
    return kind != "stopped" and bool(result.get("budget_stop") or result.get("cost_stop") or kind == "timeout")


def bring_back(dest: str) -> bool:
    copy = os.path.join(dest, "cwd")
    if not os.path.lexists(copy):
        aside = [os.path.join(dest, name) for name in os.listdir(dest) if name.startswith(costs.ATTEMPT_PREFIXES)] if os.path.isdir(dest) else []
        aside = [folder for folder in aside if os.path.isdir(os.path.join(folder, "cwd")) and not os.path.islink(os.path.join(folder, "cwd"))]
        if aside:
            shutil.move(os.path.join(max(aside, key=lambda folder: os.stat(folder).st_mtime_ns), "cwd"), copy)
    return os.path.isdir(copy) and not os.path.islink(copy)


def _newest(runs: list):
    """(run, set) of the newest start that a limit stopped and that left files, or None. Nothing older than a run that ended counts: its work took their place."""
    for run in sorted(runs, key=lambda r: r["id"], reverse=True):
        if run["status"] == "ok":
            return None
        found = changeset.load(run["run_dir"]) if run["run_dir"] and os.path.isdir(run["run_dir"]) else None
        if found is not None and found.get("unfinished"):
            return run, found
    return None


def _size(found: dict) -> int:
    return len(found["files"]) + len(found["removed"])


def _other_work(ctx: dict, task: dict, found: dict) -> bool:
    """Whether the finished work of the request is no longer what the stopped start began with (`beneath`): a set holds all the work of its request, so
    going on from this one would throw away what another step finished since."""
    now = changeset.current(request_run_dirs(ctx, task["parent_id"]))
    return (now or {}).get("sha256") != found.get("beneath")


def _moved(project: str, found: dict) -> bool:
    """Whether the project no longer has, at a path of the set, what the stopped start found there, or went back past its commit."""
    head = git(project, "rev-parse", "HEAD")
    if head.returncode != 0 or stopped_by(project, found, head.stdout.strip()):
        return True
    began = found.get("started_from") or {}
    for path in [f["path"] for f in found["files"]] + list(found["removed"]):
        data = project_bytes(project, path)
        if data is None and os.path.lexists(os.path.join(project, *path.split("/"))):
            return True      # a link or a folder stands there: no file to read is not "nothing there"
        if (None if data is None else hashlib.sha256(data).hexdigest()) != began.get(path):
            return True
    return False


def _checked(ctx: dict, task: dict, runs: list):
    """(run, set), or the key of the sentence that says why not."""
    try:
        found = _newest(runs)
        return UNREADABLE if found is None else OTHER_WORK if _other_work(ctx, task, found[1]) else MOVED if _moved(ctx["cfg"]["project"], found[1]) else found
    except (changeset.ChangesetError, OSError, ValueError, subprocess.SubprocessError):
        return UNREADABLE


def offered(ctx: dict, row: dict) -> dict:
    if row.get("state") != "failed" or row.get("parent_id") is None:
        return {}
    try:
        found = _newest(core._stored(ctx, ctx["store"].task_runs_list, row["id"]))
        found = None if found is None or _other_work(ctx, row, found[1]) else found
    except (changeset.ChangesetError, OSError, ValueError):
        return {}
    return {} if found is None else {"go_on": {"files": _size(found[1])}}


def said(ctx: dict, row: dict) -> dict:
    """The task row whose note offers the choice only while it is there: another step may have finished work since, or the files may be gone."""
    offer, note = " " + phrases.en(OFFER), row.get("note")
    if row.get("state") != "failed" or not isinstance(note, str) or not note.endswith(offer) or offered(ctx, row):
        return row
    return {**row, "note": note[:-len(offer)]}


def choose(ctx: dict, task: dict) -> int:
    found = _checked(ctx, task, core._stored(ctx, ctx["store"].task_runs_list, task["id"])) if task["state"] == "failed" else UNREADABLE
    if isinstance(found, str):
        raise core.OpsError(phrases.text(found, ctx["cfg"]), 1)
    return found[0]["id"]


def asked(ctx: dict, task: dict, runs: list):
    name = CURSOR.format(task["id"])
    run_id = core._stored(ctx, ctx["store"].cursor_get, name)
    if not run_id:
        return None
    core._stored(ctx, ctx["store"].cursor_drop, name)      # used once: a start that nobody asked to go on begins from zero
    found = _checked(ctx, task, runs)
    if isinstance(found, str) or str(found[0]["id"]) != run_id:
        raise core.OpsError(phrases.en(found if isinstance(found, str) else UNREADABLE), 1)
    return found[1]


def went_on(current, task_id: int) -> int:
    held = current or {}
    return _size(held) if held.get("unfinished") else held.get("went_on") or 0 if held.get("task") == task_id else 0


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
