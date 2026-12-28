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

A model the person named (on the plan, the request's, the agent's, the project's default) is never replaced. The model is in the tasks, so
it is in the hash the person approves. It is a choice and not a proof: whether a run is released stays with
runtime/ops_models.py and runtime/autonomy.py. Nothing here calls a model.

Sibling of runtime/ops.py; no shell imports this file. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import os
import sys

import lab
import large_code
import ops_core as core
import ops_models
import plan
import skill_meta

CHOSEN, NOT_FINISHED, NOT_TESTED = "LARGE_CHOSEN", "LARGE_NOT_FINISHED", "LARGE_NOT_TESTED"


def models(ctx: dict, request: dict):
    """The function of the module's docstring, for one request. The keys and the record are read once, and only when a delivery
    is large. A record that cannot be read chooses nothing: the plan is still made, and its card warns."""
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
        facts = known()
        for t in (t for t in tasks if t.get("skill")):
            word, _ = ops_models.resolve(ctx, dict(t, parent_id=request["id"]))
            model = large_code.pick(word, facts["chosen"], facts["listed"], facts["keys"].found)
            if model:
                t["model"] = model
        code = next((t for t in tasks if t.get("skill") in plan.CODE_WRITERS), None)
        model = _of(ctx, request, code, facts["keys"]) if code else None
        if model is None:
            return {}
        note = CHOSEN if model in [c["model"] for c in facts["chosen"]] else NOT_FINISHED if model in facts["failed"] else NOT_TESTED
        return {"model": model, "model_note": note}

    return write


def _of(ctx: dict, request: dict, task: dict, keys):
    """The model the task would run on now, or None when it has no key or that cannot be said (its run says why)."""
    try:
        meta = skill_meta.declared(os.path.join(core.ROOT, "skills", task["skill"]))
        routing = ops_models.route(ctx, task["skill"], meta, keys, dict(task, parent_id=request["id"]))
        return None if routing["key_missing"] else routing["model"]
    except (core.OpsError, lab.LabError, skill_meta.SkillError, OSError) as e:
        print(f"the model of a large change could not be said: {core.place(e)}", file=sys.stderr)
        return None


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
