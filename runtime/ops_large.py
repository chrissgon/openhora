#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The model of the tasks of a large change of code (package SONNET-3), in the operations layer: what runtime/plan.py combine asks for.

  models(ctx, request)   the function combine calls with the tasks of a delivery at the largest level: it writes the model
                         chosen for large code work (runtime/large_code.py) into each task whose model nobody named, and
                         returns {"model", "model_note"}: the model its code step would run on now, and the phrase that says
                         what is known of it at this size; {} when no model could start now, so that the card names none
  most(ctx, request)     the function build calls with one task: the dollars of the limit its run will be given (REAL-JOB-2)
  models_now(ctx, request)  the function build calls with the tasks that run a skill: the model each would take now, and the
                         ones not proven on this machine (the plan's payload `models`, outside its hash)

A model the person named (on the plan, the request's, the agent's, the project's default) is never replaced. The model is in the tasks, so
it is in the hash the person approves. It is a choice and not a proof: whether a run is released stays with
runtime/ops_models.py and runtime/autonomy.py. Nothing here calls a model.

Sibling of runtime/ops.py; no shell imports this file. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import sys

import autonomy
import imported
import lab
import large_code
import ops_core as core
import ops_models
import ops_runs
import other_models
import plan
import request_money
import skill_meta

CHOSEN, NOT_FINISHED, NOT_TESTED = "LARGE_CHOSEN", "LARGE_NOT_FINISHED", "LARGE_NOT_TESTED"


def review_note(tasks: list) -> dict:
    """{"review_note": the phrase that says the lab has not tested the model of the added review} for a model the gate file does not list, else {}."""
    model = next((t.get("model") for t in tasks if autonomy.last_review(t)), None)
    try:
        return {"review_note": "REVIEW_NOT_TESTED"} if model and lab.outside_entry(model) is not None else {}
    except lab.LabError:      # no gate file to ask: nothing is said
        return {}


def models(ctx: dict, request: dict):
    """The function of the module's docstring, for one request. The keys and the record are read once, and only when a delivery
    is large. With "review_note" (review_note) when the review the person added is by a model the lab has not tested. A record that cannot be read chooses nothing: the plan is still made, and its card warns."""
    kept = {}

    def known() -> dict:
        if not kept:
            try:
                kept.update(chosen=large_code.load(), failed=large_code.not_finished())
            except large_code.RecordError as e:
                print(str(e), file=sys.stderr)
                kept.update(chosen=[], failed=[])
            kept.update(keys=core._keys(), listed={m: lab.reference(m)["adapter"] for m in lab.models()})
        return kept

    def write(tasks: list) -> dict:
        return {**work(tasks), **review_note(tasks)}

    def work(tasks: list) -> dict:
        facts = known()
        for t in (t for t in tasks if t.get("skill")):
            word, _ = ops_models.resolve(ctx, dict(t, parent_id=request["id"]))
            model = large_code.pick(word, facts["chosen"], facts["listed"], facts["keys"].found)
            if model:
                t["model"] = model
        code = next((t for t in tasks if t.get("skill") in plan.CODE_WRITERS), None)
        model = ops_models.planned_on(ctx, request, code, facts["keys"]) if code else None
        if model is None:
            return {}
        note = CHOSEN if model in [c["model"] for c in facts["chosen"]] else NOT_FINISHED if model in facts["failed"] else NOT_TESTED
        return {"model": model, "model_note": note}

    return write


def _limit(ctx: dict, task: dict, model: str):
    """The dollars of the limit a run of `task` on `model` is given now, or None when nothing sets one or it cannot be known."""
    facts = lab.reference(model)
    per_run = ctx["cfg"]["raw"].get("max_cost_usd_per_run", ops_runs.PER_RUN_USD)
    budget = per_run if core._model_billing(facts["model"], facts["adapter"]) in (None, "metered") else None      # as ops_runs._budget
    mine = (ctx["cfg"].get("other_models") or {}).get(facts["model"]) or {}      # what the person wrote for a model (runtime/other_models.py)
    if facts.get("outside") and mine.get("price") == other_models.UNKNOWN:
        return None
    # as runtime/ops_task_run.py gives it to the run: a 0 takes the ceiling away from a task the plan marks (ops_models.mark_no_limit),
    # never the task's own amount or a paid key's limit
    ceiling = request_money.run_ceiling(facts, mine, task.get("no_money_limit") == facts["model"])
    return ops_runs.task_limits(task, budget, ceiling)["max_cost"]


def most(ctx: dict, request: dict):
    """The function of the module's docstring. The limit is the run's own (ops_runs.task_limits), for the model the task names. A task on
    `auto` names none: the greatest limit among the models with a key, since any of them may be chosen. What is left of an agent's day
    can only make it less. None when one of those models has no limit or its price is not known. With no model to ask (no key),
    the task's own `max_cost_usd`, which holds whatever the model, or None. It is what holds now: the run reads the settings again."""
    kept = {}

    def of(task: dict):
        try:
            if not kept:
                kept["keys"] = core._keys()
            word, _ = ops_models.resolve(ctx, dict(task, parent_id=request["id"]))
            named = [word] if word not in (None, ops_models.AUTO) else [m for m in lab.models() if kept["keys"].found(m)]
            found = [_limit(ctx, task, model) for model in named]
        except (core.OpsError, lab.LabError) as e:
            print(f"the limit of a task could not be said: {core.place(e)}", file=sys.stderr)
            return None
        if not named:
            return task.get("max_cost_usd")
        return max(found) if all(found) else None

    return of


def models_now(ctx: dict, request: dict):
    """The function of the module's docstring: [{"model", "tasks", "unproven"}] (keys of tasks), from ops_models.route, which the
    run uses too. An entry also has "usd", the limit of that model, and "usd_tasks", the keys it is for, when tasks of it name no model and no amount of their own
    (the plan's "Limits of a task" then says the greatest of all the models `auto` may choose). A task whose model cannot be said is left out.
    Tasks whose model has no key, beside tasks with one, are a last entry whose "model" is None and "own" True. Else one entry whose "model" is None, with those tasks, only when no model of the gate file, nor one the project added, has a key. Whatever goes wrong, the plan is made: the line
    only informs."""

    def said(e: Exception) -> None:
        print(f"the model of a planned task could not be said: {core.place(e)}", file=sys.stderr)

    def of(tasks: list) -> list:
        now, keyless, keys = {}, [], None
        for t in tasks:
            try:
                keys = keys or core._keys()
                meta = skill_meta.declared(imported.skill_dir(ctx["cfg"], t["skill"]))      # the folder the run reads too
                routing = ops_models.route(ctx, t["skill"], meta, keys, dict(t, parent_id=request["id"]))
                if routing["key_missing"]:
                    keyless.append(t["key"])
                    continue
                one = now.setdefault(routing["model"], {"model": routing["model"], "tasks": [], "unproven": []})
                one["tasks"].append(t["key"])
                if not routing["proven"]:
                    one["unproven"].append(t["key"])
                mine = dict(t, parent_id=request["id"])
                if t.get("max_cost_usd") is None and ops_models.resolve(ctx, mine)[0] in (None, ops_models.AUTO):
                    usd = _limit(ctx, t, routing["model"])
                    if usd:
                        one["usd"] = usd
                        one.setdefault("usd_tasks", []).append(t["key"])      # a task with an amount of its own is not among them
            except Exception as e:
                said(e)
        if now or not keyless:
            own = [{"model": None, "tasks": keyless, "unproven": [], "own": True}] if now and keyless else []      # theirs alone have no key
            return [*now.values(), *own]
        try:
            if any(keys.found(m) for m in [*lab.models(), *(ctx["cfg"].get("other_models") or {})]):
                return []
        except Exception as e:
            said(e)
            return []
        return [{"model": None, "tasks": keyless, "unproven": []}]

    return of


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
