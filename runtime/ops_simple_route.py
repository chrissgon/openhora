#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The run of the simple router on a request (package SR-3): what is only its own, beside runtime/ops_requests.py.

runtime/simple_router.py says whether the simple router answers (`chosen`), builds the prompt, checks the answer and writes it
as the lines of today's router. This file makes the calls and shapes what comes back:

  standing(routing)     the routing of a run the simple router answers (never proven) and the identity of its run row
  run(ctx, ...)         one call with no tools, and a second one when the answer is refused; the result has the shape of
                        lab.run_skill, with `response` = the route lines, `raw` (the model's last own reply), `note` (the words
                        a delivery that names no route shows) and `rest`
  call_cap(budget)      the spend limit of each of the two calls
  with_rest(cfg, ...)   a plan that covers only a part of the request says what is left
  setting_view(cfg)     what `config` shows of the key `router`: the setting, and whether the test on record is of this code

It is a part of the operations layer: no shell imports it. Standard library only. Runs on Python 3.9:
python3 runtime/ops_simple_route.py --help
"""
from __future__ import annotations

import math
import re
import sys

import ops_cancel
import ops_language
import ops_sources
import language
import lab
import phrases
import simple_router
import workcopy

SKILL_VERSION = "simple-1"
ANSWERS = "the simple router answers"
CAP_LIMIT = 0.10            # of the run, over both calls; with no budget a call has half of it
TIMEOUT_SECONDS = 600
NO_BUDGET = "no call was made: the run's budget leaves less than one cent for each of the two calls"
NOTHING = "Route: none"
PART = "part of the request"
TASKS_COUNT = re.compile(r"\((\d+ tasks?)\)$")
COUNTS = ("attempts", "timeouts", "refusals", "adapter_failures", "early_ends", "pauses", "redactions")


def standing(routing: dict) -> tuple:
    """(routing, identity): a copy of the routing that says the run is supervised and carries no proof, and the version and
    hash the run row records in place of the router skill's."""
    routing = {**routing, "proven": False, "autonomy": "supervised", "consent": False, "bands": {},
               "reasons": [*routing["reasons"], ANSWERS]}
    return routing, {"version": SKILL_VERSION, "content_sha256": simple_router.router_sha256()}


def call_cap(budget) -> float:
    """Half of the smaller of the budget and CAP_LIMIT, rounded down to the cent: the two calls stay inside the budget."""
    cents = round(min(CAP_LIMIT if budget is None else budget, CAP_LIMIT) * 100, 6)
    return math.floor(cents / 2) / 100


def run(ctx: dict, request: dict, text: str, offer: list, dest: str, *, answered, instructions: str, model: str, budget) -> dict:
    """text is the request's words (one delivery of it); answered the resolved questions of the request; instructions the
    block of the standing instructions. A first call that fails is returned as it is (and one that raises, raises); a second
    one that fails or raises gives a failed result that still holds what both calls spent. Call it where lab.run_skill is
    called: inside the lab's session, the key and the watcher."""
    cap = call_cap(budget)
    if cap < 0.01:
        return _failed("internal", NO_BUDGET)
    answers = [{"question": (p.get("body") or "").strip(), "answer": (p.get("answer") or "").strip()} for p in answered]
    project_language = language.effective(None, ops_language.project_of(ctx["cfg"]))[0]
    ask_language = not request.get("language")
    catalog = ops_sources.catalog_block(ctx)
    known = ops_sources.known_ids(ctx)

    def call(error=None):
        prompt = simple_router.build_prompt(offer, text, catalog=catalog, answers=answers, instructions=instructions,
                                            project_language=project_language, ask_language=ask_language, error=error)
        return lab.run_skill(None, prompt, [], dest, no_tools=True, model=model, max_cost=cap, timeout=TIMEOUT_SECONDS)

    def read(result):
        return simple_router.parse(result["response"], offer, known, answers=answers, project_language=project_language,
                                   ask_language=ask_language)

    first = call()
    if first["status"] != "ok":
        return first
    answer, refused = read(first)
    if answer is not None:
        return _lined(first, first["response"], answer, offer)
    if ops_cancel.stop_requested(ctx, request["id"]):   # the caller's own check ends the run as stopped
        return _lined(first, first["response"], None, offer)
    # What the first call spent, read before its output is set aside: the key proxy's count of a folder set aside is
    # added only when the next call left a count of its own (runtime/costs.py, metered_usage).
    spent = lab.reported_usage(dest)
    try:
        lab.set_aside_refused(dest)
        second = call(refused)
    except Exception as e:
        reason = f"{e.kind}: {e.reason}" if isinstance(e, lab.LabError) else f"{type(e).__name__}: {e}"
        failed = _failed("internal", reason, attempts=getattr(e, "attempts", 0))
        return _both(first, failed, spent, lab.reported_usage(dest))
    both = _both(first, second, spent, second.get("reported") or lab.reported_usage(dest))
    if both["status"] != "ok":
        return both
    answer, _ = read(second)
    return _lined(both, second["response"], answer, offer)


def _lined(result: dict, raw: str, answer, offer: list) -> dict:
    """result with the route lines as its response; an answer of None is a request the router names nothing for. `note` is
    the model's `why` of an answer that names nothing, else NOTHING: never the reply itself, which is JSON. The two skill
    lists of the timing are dropped: no skill is in a call with no tools, so the row says null, not "not loaded"."""
    lines = NOTHING if answer is None else simple_router.to_lines(answer, offer)
    note = " ".join(answer["why"].split()) if answer is not None and answer["choice"] == "none" else ""
    timing = {key: value for key, value in result["timing"].items() if key not in ("skills_loaded", "skills_used")}
    return {**result, "response": lines, "raw": raw, "note": note or NOTHING, "timing": timing,
            "rest": "" if answer is None else answer["rest"]}


def _failed(kind: str, reason: str, attempts: int = 0) -> dict:
    return {"status": "failed", "failure": {"kind": kind, "reason": reason, "detail": None}, "response": "",
            "counts": dict.fromkeys(COUNTS, 0) | {"attempts": attempts}, "timing": {}, "image_digest": None, "reported": None}


def _both(first: dict, second: dict, spent: dict, after: dict) -> dict:
    """second with the counts and times of both calls. A failed one also carries `reported`, never less than what the first
    call had already spent."""
    out = {**second, "image_digest": second.get("image_digest") or first.get("image_digest"),
           "counts": {key: (first["counts"].get(key) or 0) + (second["counts"].get(key) or 0) for key in COUNTS}}
    out["timing"] = {}
    for key in ("duration_ms", "total_tokens", "cost_usd"):
        found = [t[key] for t in (first["timing"], second["timing"])
                 if isinstance(t.get(key), (int, float)) and not isinstance(t.get(key), bool)]
        if found:
            out["timing"][key] = sum(found)
    if out["status"] != "ok":
        out["reported"] = {key: max((v for v in (spent.get(key), (after or {}).get(key)) if v is not None), default=None)
                           for key in ("cost_usd", "total_tokens")}
    return out


def with_rest(cfg: dict, decision: dict, rests: list, numbers=None) -> dict:
    """The plan decision with what its tasks do not cover: one entry of payload["unrouted"] and one line after `Source:` for
    each rest, and the title says that it is a part. The tasks, and so the plan's hash, do not change. numbers, for a request of
    several deliveries, holds the delivery of each rest, which its line then names."""
    kept = [(number, workcopy.masked_reply(rest)[0]) for number, rest in zip(numbers or [None] * len(rests), rests) if rest]
    if not kept:
        return decision
    rests = [rest for _, rest in kept]
    with phrases.scope(None):     # the project's language, whoever the line is being handled for
        item = phrases.text("REST_OF_REQUEST", cfg)
    payload = decision["payload"]
    entries = [{"item": item, "why": PART, "reply": rest} for rest in rests]
    body = decision["body"].split("\n")
    at = next(n for n, line in enumerate(body) if line.startswith("Source:")) + 1
    body[at:at] = [f"Not planned: {rest}" if number is None else f"Not planned (delivery {number}): {rest}" for number, rest in kept]
    return {**decision, "title": TASKS_COUNT.sub(rf"(\1, a {PART})", decision["title"]), "body": "\n".join(body),
            "payload": {**payload, "unrouted": [*(payload.get("unrouted") or []), *entries]}}


def setting_view(cfg: dict) -> dict:
    """{"setting", "tested"}: the project's `router`, and whether the record of the test is of this code, this prompt, this
    model and this adapter. It chooses no model and starts nothing; any fault reads as not tested."""
    try:
        tested = simple_router.load()["tested"]
        matches = tested is not None and tested["router_sha256"] == simple_router.router_sha256() \
            and tested["model"] == simple_router.MODEL and tested["adapter"] == simple_router.ADAPTER
    except Exception:
        matches = False
    return {"setting": cfg["router"], "tested": matches}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
