#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The releases a person makes from the task board (#1480). A sibling of runtime/ops.py, which calls it from `sync`, `dispatch` and `run-next`; no
shell imports this file.

`done` on a board item is read by board.pull, which releases nothing. After `sync` let the write lock go (after_pull), a release with no run
of a model is made at once, as on the platform. One that is followed by a run of the router (a brief) is kept in the store, the review open,
and `dispatch` or `run-next` makes it (ops_round._make_kept): the short job calls `sync` too, is stopped after 5 minutes and calls no model, and a release stopped
between the review and the router loses the next steps for good.

Standard library only. Runs on Python 3.9: python3 runtime/ops_board.py --help
"""
from __future__ import annotations

import contextlib
import sys

import ops_core as core
import ops_cancel
import ops_round
import board
import changeset


@contextlib.contextmanager
def after_pull(ctx: dict, out: dict):
    """Around `sync`'s hold of the write lock: what the person did on the board is made after the block, also when the block fails (the
    documents platform), and the failure is raised after it."""
    try:
        yield
    except core.OpsError:
        ops_cancel.after_sync(ctx, out, _release)
        raise
    ops_cancel.after_sync(ctx, out, _release)


def _release(ctx: dict, shown: dict, task_id: int, pending_id: int) -> None:
    """One review set to done on the board: kept for `dispatch` (listed under "kept_for_dispatch"), made now ("released") or refused
    ("refused"). The item's note says a kept or a refused one while its review is open."""
    store = ctx["store"]
    note = board.release_note(pending_id)
    try:
        item = core._stored(ctx, store.pending_get, pending_id)
        held = changeset.held_back((item.get("payload") or {}).get("changeset"))
        if item["status"] == "open" and not held and ops_round._brief_delivery(ctx, core._stored(ctx, store.task_get, task_id)):
            core._stored(ctx, store.cursor_set, note, board.RELEASE_WAITS)
            shown.setdefault("kept_for_dispatch", []).append({"task_id": task_id, "pending_id": pending_id})
            return
        done = ops_round._release(ctx, pending_id, by="board")
    except core.OpsError as e:
        core._stored(ctx, store.cursor_set, note, board.NOT_RELEASED)
        shown.setdefault("refused", []).append({"task": task_id, "state": "done", "reason": str(e)})
    else:
        shown.setdefault("released", []).append(done)


def with_kept(project: str, round_of) -> dict:
    """`run-next`: the kept releases first, so that what they make ready may be the task it picks, then round_of(), whose "released" lists
    them too."""
    made = ops_round._make_kept(core.context(project))
    out = round_of()
    if made:
        out["released"] = made + out.get("released", [])
    return out


def after_no_agents(project: str, out: dict) -> dict:
    """`dispatch`: a round with area agents makes the kept releases itself, on its own connection (ops_round._mode_releases). A round that
    ended for the lack of an area agent has no such step (no "released"), so they are made here."""
    if "released" not in out:
        made = ops_round._make_kept(core.context(project))
        if made:
            out["released"] = made
    return out


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
