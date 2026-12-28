#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The level of a plan (issue #1450): the person changes how big the change is, and code plans it again.

A sibling of runtime/ops.py, which exposes `plan_level` (the operation `plan-level`) and calls `refuse_replaced` before it
approves or rejects, and `named` for the plan of a flow the person named. The routes of the plan are kept in its payload
(`routed`, ops_requests.with_routes), so a change runs no router: the same code builds the plan
(ops_requests._combined, ops_waits.annotate, ops_simple_route.with_rest), and the store replaces the old decision by a new
one in one transaction (`plan_replace`). A plan is never edited in place: the old id can no longer be approved.

Usage: a library. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import contextlib
import sys

import ops_core as core
import ops_actor
import ops_requests
import ops_simple_route
import ops_waits
import flow_files
import phrases
import plan

REPLACED_BY = "plan-level"   # resolved_by of a plan a change replaced
# the payload keys of the router's run, which a change keeps (the others are built again)
RUN_KEYS = ("run_dir", "response_file", "kept", "routing", "use", "body_masked", "router_runs")


def named(request: dict, flow: str):
    """The `levels` of the plan of a flow the person named: every step, and no choice. None for a flow with no levels."""
    if not flow_files.levels_of(flow, core.ROOT):
        return None
    return [{"delivery": 1, "item": request["text"], "level": flow_files.LEVELS[-1], "reason": "LEVEL_NAMED",
             "by": "person", "security": None, "offers": []}]


def refuse_replaced(ctx: dict, item: dict) -> None:
    """Refuse an act on a plan that a change replaced, in the person's language."""
    if item["kind"] == "plan" and item["status"] == "cancelled" and item.get("resolved_by") == REPLACED_BY:
        raise core.OpsError(phrases.text("PLAN_REPLACED", ctx["cfg"]), 1)


@contextlib.contextmanager
def _lost_race(ctx: dict, pending_id: int):
    """Around a write on a plan: when it is refused because a change replaced the plan meanwhile, say so as
    `refuse_replaced` does, not in the store's words."""
    try:
        yield
    except core.OpsError:
        refuse_replaced(ctx, core._stored(ctx, ctx["store"].pending_get, pending_id))
        raise


def approve_plan(ctx: dict, item: dict, go_ahead, actor) -> dict:
    """ops_waits.approve_plan for ops.approve, which says PLAN_REPLACED when a change won."""
    with _lost_race(ctx, item["id"]):
        return ops_waits.approve_plan(ctx, item, go_ahead, actor)


def reject_plan(ctx: dict, pending_id: int, note, actor) -> dict:
    """The store's plan_reject for ops.reject, which says PLAN_REPLACED when a change won."""
    with _lost_race(ctx, pending_id):
        return core._stored(ctx, ctx["store"].plan_reject, pending_id, by="user", note=note, actor=actor)


def _chosen(levels: list, delivery, size: bool = True) -> dict:
    """The entry of `levels` a change is for: the delivery named, else the only one with a choice (of a size, when size is true)."""
    found = [v for v in levels if v["delivery"] == delivery] if delivery is not None else [v for v in levels if v["offers"] or not size]
    if len(found) == 1:
        return found[0]
    if delivery is None and found:
        raise core.OpsError("several deliveries of this plan have a choice of size: name one with --delivery "
                            + ", ".join(str(v["delivery"]) for v in found), 2)
    raise core.OpsError("this plan has no choice of size" if delivery is None else
                        f"delivery {delivery} of this plan has no size to change", 1)


def _form(one: dict, form) -> None:
    """Write into a route the form of a large change the person asked for: steps, or one go again."""
    if form is not None:
        one.pop("form", None)
        if form == plan.STEPS:
            one["form"] = form


def plan_level(project: str, pending_id: int, sha256: str, level: str | None = None, delivery: int | None = None,
               channel: str | None = None, sender: str | None = None, form: str | None = None) -> dict:
    """Plan an open plan again with another level, or a large change in steps, for one of its deliveries, and replace it: {"pending_id" (the new one),
    "request_id", "replaced", "plan_sha256", "level"}. At least one of level and
    form is needed. form: `steps`, for a large change the plan does in one go or a flow with that choice, whatever `security`
    says (more care needs no proof), or `one-go`, back to it, only when `security` is exactly False. sha256 is the plan's hash the person saw. `small` only when the
    route's `security` is exactly False. No router runs, and no task exists before the new plan is approved. A plan that
    cannot be built again leaves the old one open."""
    if level is None and form is None:
        raise core.OpsError("say what changes: --level or --form", 2)
    ctx = core.context(project)
    ops_actor.guard(ctx, "plan-level", channel, sender)
    actor = ops_actor.label(ctx["cfg"], channel, sender)
    item = core._stored(ctx, ctx["store"].pending_get, pending_id)
    refuse_replaced(ctx, item)
    if item["kind"] != "plan" or item["status"] != "open":
        raise core.OpsError(f"pending decision {pending_id} is not an open plan", 1)
    payload = item.get("payload") or {}
    if sha256 != payload.get("plan_sha256"):
        raise core.OpsError(f"the plan's hash is {payload.get('plan_sha256')} and you typed {sha256}: nothing was changed", 1)
    chosen = _chosen(payload.get("levels") or [], delivery, size=level is not None)
    if level is not None and not chosen["offers"]:
        raise core.OpsError("this plan has no choice of size", 1)
    if level == "small" and chosen["security"] is not False:
        raise core.OpsError(phrases.text("LEVEL_SECURITY" if chosen["security"] is True else "LEVEL_NO_SMALL", ctx["cfg"]), 1)
    if level is not None and level not in chosen["offers"]:
        raise core.OpsError(f"the size {level} has the same steps as another: choose one of {', '.join(chosen['offers'])}", 1)
    if not payload.get("routed"):      # a flow the person named, or a plan of an older version
        raise core.OpsError("this plan is not the router's: it has nothing to choose", 1)
    routed = [dict(entry) for entry in payload["routed"]]
    one = routed[chosen["delivery"] - 1]
    one["route"] = dict(one["route"], **({} if level is None else {"level": level, "level_by": "person"}))
    _form(one["route"], form)
    request = core._stored(ctx, ctx["store"].task_get, item["task_id"])
    try:
        combined = ops_requests._combined(ctx, request, routed)
    except (flow_files.FlowError, plan.PlanError, ValueError) as e:
        raise core.OpsError(f"no plan can be built: {plan.why(e, core.place)}", 1) from None
    entry = next((v for v in (combined["plan"] or {"payload": {}})["payload"].get("levels") or [] if v["delivery"] == chosen["delivery"]), {})
    if form is not None and not entry.get("steps" if form == plan.STEPS else "one_job"):
        raise core.OpsError("this change cannot be done in one go: it may touch security" if form == plan.ONE_GO and entry.get("forms")
                            else "only a large feature or code change has a choice between steps and one go", 1)
    before = [d["item"] for d in payload.get("deliveries") or []]
    if combined["plan"] is None or [d["item"] for d in combined["deliveries"]] != before:
        why = "; ".join(u["why"] for u in combined["unrouted"]) or "no task"
        raise core.OpsError(f"no plan can be built: {why}", 1)
    decision = ops_requests.with_routes(ops_waits.annotate(ctx, request, {"kind": "plan", **combined["plan"]}), routed)
    several = len(routed) > 1
    planned = {d["item"] for d in combined["deliveries"]}
    left = [(n if several else None, e.get("rest", "")) for n, e in enumerate(routed, 1) if e["item"] in planned]
    decision = ops_simple_route.with_rest(ctx["cfg"], decision, [rest for _, rest in left], [n for n, _ in left])
    new = {**decision["payload"], **{k: payload[k] for k in RUN_KEYS if k in payload}}
    with _lost_race(ctx, pending_id):
        done = core._stored(ctx, ctx["store"].plan_replace, pending_id, sha256=sha256, title=decision["title"],
                            body=decision["body"], payload=new, by=REPLACED_BY, actor=actor)
    return {**done, "plan_sha256": new["plan_sha256"], "level": entry["level"], **({"form": form} if form else {})}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
