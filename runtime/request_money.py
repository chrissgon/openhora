#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The money of a request (issue 1032, package 2). A request whose plan was approved by a limit (`by="limit"`, with the note {"max_usd"}
kept as the decision's answer) has one amount, in dollars at list price, for all the runs of its tasks. A plan a person approved has none,
and nothing here changes what happens to it.

  total   the amount, and once more for each accepted decision of this kind (an `acceptance` with `what: request-money`)
  used    every run of its tasks: a finished one what it spent (costs.attempt_cost of its folder and of its set-aside attempts), a running
          one or one whose cost is not known what it may spend: the ceiling of its model, or the task's own larger amount; a run of a model
          with no ceiling, the amount it was given; a run that ended before the lab was started, nothing
  start   a run starts when what is left covers what it may spend, or when nothing else of the request runs and at least
          autonomy.MIN_RUN_BUDGET_USD is left; it gets the smaller of its usual limit and what is left. A model whose price nobody knows
          does not start
  end     when the money ends one decision opens: yes gives the same amount once more and retries the stopped tasks, no cancels the request

The check before a start is made under the claim lock (runtime/ops_runs.py `_start`), so two tasks never take the same money. The runs of
the planning agent are outside the amount. A run can pass it by the price of its last answer.

Sibling of runtime/ops.py; no shell imports this file. Standard library only. Runs on Python 3.9: python3 runtime/request_money.py --help
"""
from __future__ import annotations

import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autonomy  # noqa: E402
import costs  # noqa: E402
import dispatcher  # noqa: E402  (the money words of a held task)
import imported  # noqa: E402
import lab  # noqa: E402
import ops_core as core  # noqa: E402
import ops_models  # noqa: E402
import other_models  # noqa: E402
import phrases  # noqa: E402
import prices as price_table  # noqa: E402
import skill_meta  # noqa: E402

WHAT = "request-money"       # payload["what"] of the decision
BY = "limit"                 # who approved a plan that has an amount
CURSOR = "request-money:run:{run}"      # of a run of such a request: {"spend": what it may spend, "sent": whether the lab was started}
SLACK = 1e-9                 # amounts are sums of floats of cents


def amount(ctx: dict, request_id: int):
    """The dollars each approval gives the request, or None when its plan was not approved by a limit. A note that cannot be read is 0: no run
    starts."""
    plans = [p for p in core._stored(ctx, ctx["store"].pending_list, "resolved", request_id)
             if p["kind"] == "plan" and p["resolution"] == "approved" and p["resolved_by"] == BY]
    if not plans:
        return None
    try:
        found = float(json.loads(plans[-1]["answer"])["max_usd"])
    except (TypeError, ValueError, KeyError, OverflowError):
        return 0.0
    return found if math.isfinite(found) and found > 0 else 0.0


def _decisions(ctx: dict, request_id: int) -> list:
    return [p for p in core._stored(ctx, ctx["store"].pending_list, "all", request_id)
            if p["kind"] == "acceptance" and (p.get("payload") or {}).get("what") == WHAT]


def _spent(ctx: dict, run: dict):
    """What a finished run spent, in dollars, or None when it is not known (no folder, a count that is not whole)."""
    cfg, model = ctx["cfg"], run["model"]
    written = _written(ctx, run)
    if written is not None and written.get("sent") is False:      # the lab was never started: nothing reached a model
        return 0.0
    folder = run.get("run_dir") or os.path.join(cfg["data_dir"], core.RUNS_DIR, str(run["id"]))
    try:
        price = price_table.price_of(ops_models.price_table(ctx)[0], lab.names_of(model)) \
            or other_models.price_entry((cfg.get("other_models") or {}).get(model))
        main = costs.attempt_cost(folder, price)
        names = os.listdir(folder)
    except (OSError, lab.LabError):
        return None
    aside = [costs.attempt_cost(os.path.join(folder, n), price) for n in names if n.startswith(costs.ATTEMPT_PREFIXES)]
    if main is None or None in aside:
        return None
    if costs.counted_usd(os.path.join(folder, "outputs")) is not None or costs.metered_usage(folder) is None:      # the dollars of the last start alone: the proxy's, or, with no proxy, the adapter's
        return main + sum(aside)
    return max(main, sum(aside))      # a figure of the tokens, which already holds every start


def _written(ctx: dict, run: dict):
    """What record and sent kept of a run, or None when there is nothing to read."""
    try:
        found = json.loads(core._stored(ctx, ctx["store"].cursor_get, CURSOR.format(run=run["id"])) or "null")
    except ValueError:
        return None
    return found if isinstance(found, dict) else None


def _may_spend(ctx: dict, run: dict):
    """What a run may spend, as written when it started; else the ceiling of its model; else None."""
    written = _written(ctx, run)
    try:
        if written is not None:
            return float(written["spend"])
        return lab.reference(run["model"]).get("task_ceiling_usd")
    except (KeyError, TypeError, ValueError, lab.LabError):
        return None


def account(ctx: dict, request_id: int):
    """{"amount", "total", "used", "left", "running" (the ids of the tasks with a run in progress), "open" (the id of the open decision, or
    None)} of a request with an amount; None for any other."""
    given = amount(ctx, request_id)
    if given is None:
        return None
    decisions = _decisions(ctx, request_id)
    total = given * (1 + sum(1 for p in decisions if p["status"] == "resolved" and p["resolution"] == "accepted"))
    used, running = 0.0, []
    for task in core._stored(ctx, ctx["store"].tasks_list, request_id):
        if task["parent_id"] is None:
            continue
        for run in core._stored(ctx, ctx["store"].task_runs_list, task["id"]):
            spent = None
            if run["status"] == "running":
                running.append(task["id"])
            else:
                spent = _spent(ctx, run)
            if spent is None:
                spent = _may_spend(ctx, run)
            used += total if spent is None else spent      # nothing says what it may cost: all of it
    return {"amount": given, "total": total, "used": used, "left": max(total - used, 0.0), "running": running,
            "open": next((p["id"] for p in decisions if p["status"] == "open"), None)}


def run_ceiling(facts: dict, mine, free: bool):
    """The ceiling in dollars of one run of a model (#1590), the one rule of the run itself, of the plan's card (ops_large.most) and of the
    money of a request: the person's own `limit_usd`, else `task_ceiling_usd` of its gate entry. For a model of the workbench's own list their
    amount only lowers that ceiling, whatever the file says. None for a model whose money limit the person took away for this run (free), or,
    of a model they added, whose price they say nobody knows. facts: lab.reference; mine: the person's settings of the model, or None."""
    mine, outside = mine or {}, facts.get("outside")
    if free or (outside and mine.get("price") == other_models.UNKNOWN):
        return None
    own, most = mine.get("limit_usd"), facts.get("task_ceiling_usd")
    if not own:
        return most
    return own if outside or most is None else min(own, most)


def ceiling_of(ctx: dict, task: dict, routing: dict, requested=None) -> tuple:
    """(run_ceiling of this task's run, the settings of no limit or None): what a run given this routing has."""
    zero = ops_models.unlimited(ctx, task, routing["model"], requested)      # the person wrote 0 for this model: no amount of its own stops the run
    mine = routing.get("other")
    if mine is None:      # a model of the workbench's own list: what the person wrote for it is in the project's settings alone
        mine = (ctx["cfg"].get("other_models") or {}).get(routing["model"])
    if zero is None and mine is None:
        return lab.reference(routing["model"]).get("task_ceiling_usd"), None
    return run_ceiling(lab.reference(routing["model"]) if zero is None else {}, mine, zero is not None), zero


def hold_of(ceiling, task: dict):
    """What a run of this task may spend: the ceiling of its model, or the task's own amount when that is larger; None with no ceiling."""
    return None if ceiling is None else max(ceiling, task.get("max_cost_usd") or 0.0)


def word(found: dict, hold, routing: dict):
    """Why a run of a request with this account may not start, one of the money words of runtime/dispatcher.py, or None. hold: hold_of."""
    if unpriced(routing):
        return dispatcher.MONEY_UNKNOWN
    if found["open"] is not None:      # nothing else of the request starts while the person is asked
        return dispatcher.MONEY_ENDED
    if hold is not None and found["left"] + SLACK >= hold:
        return None
    if found["running"]:
        return dispatcher.MONEY_WAITS
    return None if found["left"] + SLACK >= autonomy.MIN_RUN_BUDGET_USD else dispatcher.MONEY_ENDED


def given_of(usual, left: float) -> float:
    """The limit of a run: the smaller of its usual one (None: none) and what is left, never rounded up to the cent."""
    return math.floor((left if usual is None else min(usual, left)) * 100 + 1e-6) / 100


def open_decision(ctx: dict, request_id: int, stopped: list) -> None:
    """Ask the person for the same amount once more, unless it is being asked. stopped: the tasks a yes retries. The caller holds the claim
    lock, so that one decision opens."""
    found = account(ctx, request_id)
    if found is None or found["open"] is not None:
        return
    cfg = ctx["cfg"]
    request = core._stored(ctx, ctx["store"].task_get, request_id)
    if request["state"] == "cancelled" or request.get("stop_requested_at"):
        return
    money = lambda value: phrases.decimal(f"{value:.2f}", cfg)  # noqa: E731
    with phrases.scope(request.get("language") or phrases.current_scope()):
        title = phrases.text("REQUEST_MONEY_TITLE", cfg)
        body = phrases.text("REQUEST_MONEY_BODY", cfg, used=money(found["used"]), total=money(found["total"]), more=money(found["amount"]))
    core._stored(ctx, ctx["store"].acceptance_open, task_id=request_id, what=WHAT, title=title, body=body,
                 payload={"stopped": list(stopped), "max_usd": found["amount"]})


def ran_out(ctx: dict, request_id: int, run_id: int, money: dict, bound: bool, result: dict) -> bool:
    """Whether a run that failed was stopped by the request's money, asked before its end is recorded. bound: its limit was what was left of
    the amount, below its usual one. result: of lab.run_skill."""
    stop = result.get("cost_stop")
    reached = result.get("money_stop") is not None or bool(result.get("budget_stop")) or stop is not None
    if not reached:
        return False
    if bound and (result.get("money_stop") is not None or (stop or {}).get("spent") is not None):      # a stop at the count of tokens is not the money's
        return True
    found = account(ctx, request_id)      # this run is still in progress there: it counts what it may spend
    held = money["given"] if money["hold"] is None else money["hold"]
    spent = _spent(ctx, core._stored(ctx, ctx["store"].task_run_get, run_id))
    left = found["total"] - found["used"] + held - (held if spent is None else spent)
    return left + SLACK < autonomy.MIN_RUN_BUDGET_USD


def record(ctx: dict, run_id: int, money: dict) -> None:
    """Keep what a run that just started may spend."""
    spend = money["given"] if money["hold"] is None else money["hold"]
    core._stored(ctx, ctx["store"].cursor_set, CURSOR.format(run=run_id), json.dumps({"spend": spend, "sent": False}))


def sent(ctx: dict, run_id: int) -> None:
    """Said right before the lab is started: from here on, what the run spent is what its folder says, and unknown is what it may spend."""
    written = _written(ctx, {"id": run_id}) or {}
    core._stored(ctx, ctx["store"].cursor_set, CURSOR.format(run=run_id), json.dumps({**written, "sent": True}))


def gate(ctx: dict, task: dict, routing: dict, requested=None):
    """Why the amount of the task's request holds its start, a money word of runtime/dispatcher.py, or None (also for a request with no
    amount). When the money ended, the person is asked here. The caller holds the claim lock."""
    found = account(ctx, task["parent_id"]) if task.get("skill") else None
    if found is None:
        return None
    why = word(found, hold_of(ceiling_of(ctx, task, routing, requested)[0], task), routing)
    if why == dispatcher.MONEY_ENDED:
        open_decision(ctx, task["parent_id"], [])
    return why


def gate_next(ctx: dict, task: dict, requested):
    """gate for a task run_next looks at before it is chosen, taking the claim lock; a routing that cannot be made is left to the run,
    which says why."""
    if not task.get("skill") or amount(ctx, task["parent_id"]) is None:
        return None
    try:
        routing = ops_models.route(ctx, task["skill"], skill_meta.declared(imported.skill_dir(ctx["cfg"], task["skill"])), core._keys(), task, requested)
    except (skill_meta.SkillError, lab.LabError, core.OpsError, OSError):
        return None
    with core._claim_lock(ctx["cfg"]):
        return gate(ctx, task, routing, requested)


def trim(snapshot: dict, decided: dict) -> None:
    """Of the tasks a round chose to start, keep only those the money of their request covers together; the others are held with MONEY_WAITS
    (the claim lock stays the rule: this only spares a child that would be refused). Pure. snapshot["money_starts"] is {task id: {"request",
    "hold"}} and snapshot["money_requests"] {request id: {"left", "busy"}}."""
    starts = snapshot.get("money_starts") or {}
    requests = {key: dict(value) for key, value in (snapshot.get("money_requests") or {}).items()}
    kept = []
    for task_id in decided["start"]:
        found = starts.get(task_id)
        if found is None:
            kept.append(task_id)
            continue
        money, hold = requests[found["request"]], found["hold"]
        if hold is not None and money["left"] + SLACK >= hold:
            money["left"] -= hold
        elif not money["busy"] and money["left"] + SLACK >= autonomy.MIN_RUN_BUDGET_USD:
            money["left"] = 0.0
        else:
            decided["held"].append({"task_id": task_id, "why": dispatcher.MONEY_WAITS})
            continue
        money["busy"] = True
        kept.append(task_id)
    decided["start"] = kept
    return decided


def unpriced(routing: dict) -> bool:
    """Whether the run's model has a price nobody knows: no limit in dollars can stop it, so it takes no request with an amount."""
    return (routing.get("other") or {}).get("price") == other_models.UNKNOWN


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
