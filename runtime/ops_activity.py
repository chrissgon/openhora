#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""What happened, and when (PAGE-TODAY, #1522): the reads a room's board and the city's day are drawn from.

  clock(project)                  the time now, its zone, today's date and the moment today began, by the clock of the computer that runs openhora
  task_history(project, task_id)  the changes of one task that have a record: it was created, ran, waited, ended

Every change comes from a row of the store that holds its time. A change no row records is left out and never guessed; `left_out` says which kinds are:

  states     a planned task that became ready, and an earlier end that a later change replaced
  ends       something ended and its time is not known, because the task board's own writes move the only time its row has

A day is the machine's local day, by the rules of its zone on that day (ops_reminders.local_at): 23 or 25 hours when the clock changes. A stored time is told as it
was stored, also when the clock was wrong that day.

Sibling of runtime/ops.py, which exposes the two under their names and passes its `status` through _with_done. It reads and writes nothing else. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calendar_document  # noqa: E402  (the same folder: the name of the machine's zone)
import ops_core as core  # noqa: E402
import ops_reminders as local  # noqa: E402  (now, local_of, local_at: the machine's clock, which a test replaces)

UTC = datetime.timezone.utc
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _iso(moment: datetime.datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _edges(day) -> tuple:
    """(the day, its first moment, the next day's first moment) of `day` (YYYY-MM-DD; None is today), the moments as the store writes them."""
    if day is None:
        date = local.now().date()
    else:
        try:
            date = datetime.date.fromisoformat(day) if DAY.fullmatch(day) else None
            date and date + datetime.timedelta(days=1)
        except (ValueError, OverflowError):
            date = None
        if date is None:
            raise core.OpsError("day is a date, YYYY-MM-DD", 2)
    midnight = lambda d: _iso(local.local_at(datetime.datetime.combine(d, datetime.time(0, 0))))
    return date.isoformat(), midnight(date), midnight(date + datetime.timedelta(days=1))


def _known_end(row: dict):
    """When a request or a step task that is done or cancelled ended, or None. Nothing changes such a row any more but the task board's mirror (task_remote_set),
    so its last change is its end when it is on no board."""
    return row["updated_at"] if row["state"] in ("done", "cancelled") and not row["mirrored"] else None


def _with_done(ctx: dict, channel: str | None, tasks: list, requests: list) -> list:
    """The requests of `status`, for the page alone with `done_at` on each done task: when it was done, None when no record says (`tasks` are the store's whole rows). A task is done
    by its last change, and one that is on the task board by the decision that ended it. No other reader's answer changes."""
    if channel != "page":
        return requests
    done = [t for t in tasks if t["state"] == "done"]
    said = core._stored(ctx, ctx["store"].ends_by_decision) if any(t.get("remote_id") for t in done) else {}
    at = {t["id"]: said.get(t["id"]) if t.get("remote_id") else t["updated_at"] for t in done}
    return [{**r, "tasks": [{**t, "done_at": at[t["id"]]} if t["id"] in at else t for t in r["tasks"]]} for r in requests]


def clock(project: str | None = None) -> dict:
    """{"zone", "approximate", "offset_minutes", "now", "day", "day_start"}: the clock of the computer that runs openhora. `zone` is a name such as Europe/Lisbon, or
    the offset when the machine gives no name (`approximate` is then true); `now` and `day_start` are moments in UTC, `day` is today's local date. The project
    changes nothing: the clock is the machine's."""
    now = local.now()
    zone = calendar_document.zone_name()
    day, start, _ = _edges(now.date().isoformat())
    return {"zone": zone, "approximate": "/" not in zone, "offset_minutes": int(now.utcoffset().total_seconds() // 60), "now": _iso(now), "day": day, "day_start": start}


def task_history(project: str, task_id: int) -> dict:
    """{"changes": [{"task", "from", "to", "at"}], "left_out"} of one task or request, oldest first. `from` is the state the change requires, None when the record
    does not say it. Every change has a record that holds its time: the row was made, a run began or ended, a decision was made."""
    ctx = core.context(project)
    task = core._stored(ctx, ctx["store"].task_get, task_id)
    rows = core._stored(ctx, ctx["store"].moments, "", "~", task_id)
    request = task["parent_id"] is None
    out = [] if request else [(task["created_at"], 0, None, "planned")]      # every task of a plan is stored `planned`; a request's first state has no record
    if not request:
        opened = {d["run_id"] for d in rows["decisions"]}
        for r in rows["runs"]:
            out.append((r["started_at"], 4, "ready", "running"))
            to = "waiting" if r["id"] in opened else "failed" if r["status"] == "failed" else "blocked" if r["ending"] == "blocked" else None
            if r["ended_at"] and to:
                out.append((r["ended_at"], 1, "running", to))
        for d in rows["decisions"]:
            to = {"answered": "ready", "lapsed": "ready", "released": "done", "approved": "done", "rejected": "cancelled"}.get(d["resolution"])
            if to and d["kind"] in ("question", "review", "effect", "your_document") and not (task["step_kind"] and to == "ready"):
                out.append((d["resolved_at"], 2, "waiting", to))
    row = rows["tasks"][0]
    if row.get("failed_at"):
        out.append((row["failed_at"], 3, "running", "failed"))
    end = _known_end(row)
    known = [c for c in out if c[3] == task["state"]]
    if end and not (known and known[-1][0] == end):
        out.append((end, 3, None, task["state"]))
    changes = [{"task": task_id, "from": a, "to": b, "at": at} for at, _, a, b in sorted(out, key=lambda c: c[:2])]
    ended = task["state"] not in ("done", "cancelled") or any(c["to"] == task["state"] for c in changes)
    return {"changes": changes, "left_out": ["states", *([] if ended else ["ends"])]}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
