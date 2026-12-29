#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The start of a request inside the limit the person accepted once (issue 1032, package 3; `team_limit` of the configuration).

When a plan opens, code checks it. Inside the limit, code gives the approval the person gives today, through the same functions, with the
plan's hash: the decision says `limit`, who asked, and keeps the amount and the hash of the configuration. Outside it, the plan waits and
the reply says why. With no limit nothing changes. No model decides any of this and no word of the request is read. It approves a plan and
nothing else: no review is released and no effect is approved by it.

  why_not(limit, agents, payload, open_to, priced)   the rule, pure: the first check that fails, or None
  start(ctx, pending_id, channel, sender)            check the open plan and approve it
  routed, drained, closing, open_id                  what each caller says of it
  subtasks(ctx, request_id, chosen)                  the sub-tasks of a backlog of a request with an amount: added alone only inside the limit

A check that raises counts as failed: the plan waits. Sibling of runtime/ops.py; no shell imports this file. Standard library only. Runs
on Python 3.9: python3 runtime/team_limit.py --help
"""
from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lab  # noqa: E402
import operations  # noqa: E402
import ops_actor  # noqa: E402
import ops_config  # noqa: E402
import ops_core as core  # noqa: E402
import ops_models  # noqa: E402
import ops_waits  # noqa: E402
import other_models  # noqa: E402
import phrases  # noqa: E402
import plan  # noqa: E402
import policy_widening  # noqa: E402
import prices as price_table  # noqa: E402
import request_money  # noqa: E402

CHANNELS = ("terminal", "chat", "page", "messaging")      # never the MCP mode, and never a call that names none
QUEUE = "queue"      # ops_say.DRAIN: the page's queue counts as the page
OTHER = ("TEAM_WHY_OTHER", {})
DELIVERY = re.compile(r"d([0-9]+)-")      # the key of a task of one of several deliveries (plan.delivery_tasks); any other is of the first


def _task_why(limit: dict, agents: dict, task: dict, priced):
    """Why one task is outside the limit, or None."""
    skill, agent = task.get("skill"), task.get("agent")
    if not skill:      # a step task
        return OTHER
    if skill not in limit["skills"]:
        return "TEAM_WHY_SKILL", {}
    if agent is None:
        return OTHER
    if agent not in limit["agents"]:
        return "TEAM_WHY_AGENT", {"agent": agent}
    entry = agents.get(agent) or {}
    if not entry.get("enabled") or entry.get("mode") == "stopped":
        return "TEAM_WHY_STOPPED", {"agent": agent}
    return None


def _unread(payload: dict, task: dict) -> bool:
    """Whether a task writes code and nobody said its delivery touches no security: a flow with no levels, a single code skill."""
    found = DELIVERY.match(task.get("key") or "")
    delivery = int(found.group(1)) if found else 1
    return task.get("skill") in plan.CODE_WRITERS \
        and not any(v.get("delivery") == delivery and v.get("security") is False for v in payload.get("levels") or [])


def why_not(limit: dict, agents: dict, payload: dict, open_to: bool, priced):
    """The first of the six checks a plan fails, as (phrase key, fields), or None. limit: `team_limit`; agents: `area_agents`; payload: the
    plan's; open_to: whether who asked, and where, may start a plan at all; priced(task): whether the cost of the task's run can be known."""
    if not open_to:
        return OTHER
    tasks = payload.get("tasks") or []
    for task in tasks:
        found = _task_why(limit, agents, task, priced)
        if found:
            return found
    if not tasks:
        return OTHER
    if payload.get("repair_rounds") and plan.REPAIR_SKILL not in limit["skills"]:
        return "TEAM_WHY_SKILL", {}
    if payload.get("unrouted") or payload.get("missing") or payload.get("cycles"):
        return "TEAM_WHY_PART", {}
    if any(t.get("web") and t.get("sources") for t in tasks):
        return "TEAM_WHY_WEB", {}
    if any(level.get("security") is not False for level in payload.get("levels") or []) or any(_unread(payload, t) for t in tasks):
        return "TEAM_WHY_SECURITY", {}
    if any(t.get("no_money_limit") or not priced(t) for t in tasks):
        return "TEAM_WHY_COST", {}
    return None


def _priced(ctx: dict, request: dict):
    """priced(task) for one request: the model the task would run on now has a known price. It is asked again when the run starts (request_money.gate)."""
    keys = core._keys()

    def priced(task: dict) -> bool:
        model = ops_models.planned_on(ctx, request, task, keys)
        if model is None:
            return False
        mine = (ctx["cfg"].get("other_models") or {}).get(model)
        return bool(price_table.price_of(ops_models.price_table(ctx)[0], lab.names_of(model)) or other_models.price_entry(mine))

    return priced


def _shown(ctx: dict) -> bool:
    """Whether the limit in force is one the person was shown and accepted (policy_widening): a limit nobody was shown never counts."""
    secret = ops_config._digest_key(ctx)
    record = core._stored(ctx, ctx["store"].cursor_get, policy_widening.TEAM_LIMIT)
    return not policy_widening.team_limit_widening(record, ctx["cfg"], secret)


def _who(ctx: dict, channel, sender):
    """(the channel whose rules hold, the actor to record, whether it may start a plan): a line typed through the MCP mode or the page is
    done as `chat` and was theirs (ops_actor.carried_by); the page's queue is the page."""
    actor = "page" if channel == QUEUE else ops_actor.label(ctx["cfg"], channel, sender)
    where = "messaging" if channel == "messaging" else {"page-lan": "page"}.get(actor, actor)
    may = where in CHANNELS and (where != "messaging" or bool(sender)) \
        and operations.refusal("approve", where, ctx["cfg"]["channels"], "plan", sender=sender) is None \
        and (where != "messaging" or operations.refusal("cancel", where, ctx["cfg"]["channels"], sender=sender) is None)      # told how to stop
    return where, actor, may


def _asked_elsewhere(ctx: dict, request_id: int) -> bool:
    """Whether the request is a routine's or came from the task board (its item is kept by an acceptance with no `what`)."""
    if core._stored(ctx, ctx["store"].routine_of_request, request_id):
        return True
    return any(p["kind"] == "acceptance" and not (p.get("payload") or {}).get("what")
               for p in core._stored(ctx, ctx["store"].pending_list, "all", request_id))


def _say_why(ctx: dict, why: tuple) -> str:
    return phrases.text("TEAM_WAITS", ctx["cfg"], why=phrases.text(why[0], ctx["cfg"], **why[1]))


def _started(ctx: dict, request_id: int, usd) -> dict:
    shown = str(int(usd)) if usd == int(usd) else phrases.decimal(f"{usd:.2f}", ctx["cfg"])
    return {"started": True, "said": phrases.text("TEAM_STARTED", ctx["cfg"], usd=shown, request=request_id)}


def _decided(ctx: dict, item: dict) -> dict:
    """What to say of a plan somebody else decided meanwhile: that it started, only when the limit approved it; else nothing, since the
    person's own act was told to them."""
    if item.get("resolved_by") == request_money.BY and item.get("resolution") == "approved":
        return _started(ctx, item["task_id"], json.loads(item["answer"])["max_usd"])
    return {"started": None, "said": None}


def start(ctx: dict, pending_id: int, channel, sender=None):
    """Approve the open plan when it is inside the limit. None when there is no limit or no plan, else {"started", "said"}: the sentence
    that goes under the plan ("started" None: decided meanwhile by another act, nothing is said). The settings are read again here: the
    planning agent may have thought for a long time, and what is in force now holds. A file not accepted yet leaves the plan waiting. A
    process that dies between the check and the approval leaves it waiting too."""
    if not ctx["cfg"].get("team_limit"):
        return None
    item = core._stored(ctx, ctx["store"].pending_get, pending_id)
    if item["kind"] != "plan":
        return None
    if item["status"] != "open":
        return _decided(ctx, item)
    try:
        now = core.context(ctx["cfg"]["project"])      # refused while the file is not the accepted one
        limit = now["cfg"].get("team_limit")
        if not limit:
            return None
        where, actor, may = _who(now, channel, sender)
        request = core._stored(now, now["store"].task_get, item["task_id"])
        payload = item.get("payload") or {}
        open_to = may and not _asked_elsewhere(now, request["id"]) and _shown(now)
        why = why_not(limit, now["cfg"]["area_agents"], payload, open_to, _priced(now, request) if open_to else None)
        if why is None:
            stated = payload.get("plan_sha256")
            if plan.plan_hash(payload.get("tasks") or []) != stated:
                raise core.OpsError("the plan's tasks do not have the hash it states", 1)
            ops_waits.only_on_plans(item, None, stated, where, now["cfg"]["channels"], None, sender)
            note = json.dumps({"max_usd": limit["max_usd_per_request"], "config_sha256": now["cfg"]["sha256"]})
            ops_waits.approve_plan(now, item, None, actor, by=request_money.BY, note=note)
            return _started(ctx, item["task_id"], limit["max_usd_per_request"])
    except Exception as e:      # a check that raises counts as failed: the plan waits (unless it was decided before the error)
        print(f"a request was not started by the limit: {core.place(e)}", file=sys.stderr)
        item = core._stored(ctx, ctx["store"].pending_get, pending_id)
        if item["status"] != "open":
            return _decided(ctx, item)
        why = OTHER
    return {"started": False, "said": _say_why(ctx, why)}


def routed(ctx: dict, out: dict, channel, sender=None) -> dict:
    """What `route` answers, after the start of the plan it opened: unchanged with no limit or no plan; else with "started" and "said",
    and no open decision once it started, so that no shell offers a button for it."""
    done = start(ctx, out["pending_id"], channel, sender) if out.get("pending_id") else None
    if done is None:
        return out
    if done["started"] is None:
        return {**out, "pending_id": None}
    return {**out, **done, **({"pending_id": None} if done["started"] else {})}


def drained(ctx: dict, done: dict):
    """The open decision of a queued route after the start: the queue is the page's."""
    return routed(ctx, done, QUEUE).get("pending_id")


def closing(ctx: dict, item: dict, channel, sender=None) -> list:
    """The last lines of a plan's reply in the conversation: how to approve it, or that it started, or why it waits."""
    next_line = phrases.text("PLAN_NEXT", ctx["cfg"], pending=item["id"])
    done = start(ctx, item["id"], channel, sender)
    if done is None:
        return [next_line]
    if done["started"] is None:
        return []
    return [done["said"]] if done["started"] else [done["said"], next_line]


def open_id(ctx: dict, item: dict):
    """The id of the decision a reply leaves open: None for a plan the limit just started."""
    if item["kind"] == "plan" and ctx["cfg"].get("team_limit") \
            and core._stored(ctx, ctx["store"].pending_get, item["id"])["status"] != "open":
        return None
    return item["id"]


def subtasks(ctx: dict, request_id: int, chosen: dict) -> dict:
    """plan.subtasks' {"create", "ask"} for a request with an amount: a task outside the limit in force, and what depends on it, is asked."""
    if request_money.amount(ctx, request_id) is None:
        return chosen
    limit, out = ctx["cfg"].get("team_limit"), set()
    try:
        open_to = bool(limit) and _shown(ctx)
        priced = _priced(ctx, core._stored(ctx, ctx["store"].task_get, request_id)) if open_to else None
        for t in chosen["create"]:
            if not open_to or _task_why(limit, ctx["cfg"]["area_agents"], t, priced) or t["skill"] in plan.CODE_WRITERS or not priced(t):      # nobody read a sub-task for security
                out.add(t["key"])
    except Exception as e:      # as in start: what cannot be checked is asked
        print(f"the sub-tasks of a request were not checked against the limit: {core.place(e)}", file=sys.stderr)
        out = {t["key"] for t in chosen["create"]}
    for _ in chosen["create"]:
        out |= {t["key"] for t in chosen["create"] if set(t.get("depends_on") or []) & out}
    return {"create": [t for t in chosen["create"] if t["key"] not in out],
            "ask": [t for t in chosen["create"] if t["key"] in out] + list(chosen["ask"])}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
