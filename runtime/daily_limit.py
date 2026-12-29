#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The daily caps at a start of one task (contracts/runtime.md, "The daily caps"). A round of the service asks every rule of the task's
agent. A start the person makes by hand (`run-next`, `run-task` typed in a terminal) is held by the two caps alone, names the cap it
reached, and goes past it for one run with `--past-the-limit`.

runtime/ops_runs.py makes the check that counts, under the claim lock; nothing here starts a run.

Sibling of runtime/ops.py; no shell imports this file. Standard library only. Runs on Python 3.9: python3 runtime/daily_limit.py --help
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autonomy  # noqa: E402
import imported  # noqa: E402
import lab  # noqa: E402
import ops_core as core  # noqa: E402
import ops_models  # noqa: E402
import phrases  # noqa: E402
import skill_meta  # noqa: E402

# a cap word of autonomy.may_start: (the phrase that names it, the agent's key that holds the number)
CAPS = {"cap: runs per day": ("RUN_CAP_RUNS", "max_runs_per_day"), "cap: usd per day": ("RUN_CAP_USD", "max_usd_per_day")}


def word(ctx: dict, task: dict, billing, day: dict, checked: bool, past_the_limit: bool):
    """Why the rules of the task's agent hold this start (a word of autonomy.may_start), or None. A start by hand (`checked`
    false) asks for the daily caps alone, so a stopped agent and a route no manifest bills start as they did; with
    `past_the_limit` no cap holds. A task of no area agent is held by nothing here. `day`: ops_runs._agents_of_the_day."""
    cfg = ctx["cfg"]
    found = day.get(task.get("agent"))
    if found is None:
        return None
    ok, why = autonomy.may_start(task["agent"], cfg["area_agents"], found["facts"] if checked else {"enabled": True},
                                 found["spent"], billing)
    if ok or (why in CAPS and past_the_limit) or (why not in CAPS and not checked):
        return None
    return why


def hold(ctx: dict, task: dict, billing, day: dict, checked: bool, past_the_limit: bool, requested):
    """The refusal of a start the rules of the task's agent hold, or None. At a cap it names the limit (`named`)."""
    why = word(ctx, task, billing, day, checked, past_the_limit)
    if why is None:
        return None
    held = {"ran": None, "reason": why, "held": True, "task": task["id"]}
    verb = "run-task" if checked else "run-next"
    return {**held, **named(ctx, task, why, verb, requested)} if why in CAPS else held


def named(ctx: dict, task: dict, why: str, verb: str, requested) -> dict:
    """What a refusal at a cap says beside its word: the task, `said` (the sentence that names the limit, in the language of
    the task's request) and `commands` (the start that goes past it)."""
    cfg = ctx["cfg"]
    key, entry_key = CAPS[why]
    limit = cfg["area_agents"][task["agent"]][entry_key]
    request = core._stored(ctx, ctx["store"].task_get, task["parent_id"])
    with phrases.scope(request.get("language") or phrases.current_scope()):
        if not limit:      # written as 0 or not written at all: there is none to have used
            sentence = phrases.text(f"{key}_NONE", cfg, agent=task["agent"])
        else:
            if entry_key == "max_usd_per_day":
                limit = phrases.decimal(f"{limit:.2f}", cfg)
            sentence = phrases.text(key, cfg, agent=task["agent"], limit=limit)
    args = {"task_id": task["id"]} if verb == "run-task" else {}
    command = core._command(verb, cfg["project"], uv=True, model=requested, past_the_limit=True, **args)
    way_out = f"({entry_key} in docs/workbench/runtime.json; --past-the-limit)"      # both verbs are the terminal's alone
    return {"held": True, "task": task["id"], "said": f"{sentence} {way_out}", "commands": [command]}


def passed_over(capped) -> dict:
    """What an answer of run-next says of the older task a cap kept back when it ran another: its number and the cap's word, no sentence."""
    return {"passed_over": {"task": capped[0]["id"], "reason": capped[1]}} if capped else {}


def of_next(ctx: dict, requested, read_day):
    """The look run-next takes at each ready task before it chooses one: task -> the cap that keeps it back, or None. The keys and
    the day are read once, at the first task of an area agent (read_day: ops_runs._agents_of_the_day). A routing that cannot
    be made is left to the run, which says why. Only to choose: the check that counts is made under the claim lock."""
    found = []

    def look(task: dict):
        if not task.get("skill") or task.get("agent") not in ctx["cfg"]["area_agents"]:
            return None
        if not found:
            keys = core._keys()
            found.extend((keys, read_day(ctx, keys)))
        keys, day = found
        try:
            meta = skill_meta.declared(imported.skill_dir(ctx["cfg"], task["skill"]))
            routing = ops_models.route(ctx, task["skill"], meta, keys, task, requested)
        except (skill_meta.SkillError, lab.LabError, core.OpsError, OSError):
            return None
        return word(ctx, task, routing["billing"], day, False, False)

    return look


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
