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
                        a delivery that names no route shows), `rest` and `missing` (the chosen id when the project lacks it).
                        With simple_router.AFTER_DIRECT not "off", an answer `direct` is checked by one more call; a "no" gives
                        `none` or, with "again", one call that may not answer `direct`: never more than three calls
  call_cap(budget, n)   the spend limit of each of n calls
  with_rest(cfg, ...)   a plan that covers only a part of the request says what is left
  setting_view(cfg)     what `config` shows of the key `router`: the setting, whether the test on record is of this code and
                        list, the ids that wait for a test and the ids whose line in the routing table is another one now

It is a part of the operations layer: no shell imports it. Standard library only. Runs on Python 3.9:
python3 runtime/ops_simple_route.py --help
"""
from __future__ import annotations

import math
import re
import sys

import ops_cancel
import ops_core as core
import ops_language
import ops_sources
import language
import lab
import phrases
import simple_router
import workcopy

SKILL_VERSION = "simple-1"
ANSWERS = "the simple router answers"
CAP_LIMIT = 0.10            # of the run, over all its calls; with no budget a call has its part of it
TIMEOUT_SECONDS = 600
NO_BUDGET = "no call was made: the run's budget leaves less than one cent for each call"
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


def call_cap(budget, calls: int = 2) -> float:
    """The smaller of the budget and CAP_LIMIT divided by the calls, rounded down to the cent: the calls stay inside the budget."""
    cents = round(min(CAP_LIMIT if budget is None else budget, CAP_LIMIT) * 100, 6)
    return math.floor(cents / calls) / 100


def run(ctx: dict, request: dict, text: str, offer: list, dest: str, *, answered, instructions: str, model: str, budget) -> dict:
    """text is the request's words (one delivery of it); answered the resolved questions of the request; instructions the
    block of the standing instructions. A first call that fails is returned as it is (and one that raises, raises); a later
    one that fails or raises gives a failed result that still holds what every call spent. Call it where lab.run_skill is
    called: inside the lab's session, the key and the watcher."""
    after = simple_router.AFTER_DIRECT
    checking = after != "off"
    cap = call_cap(budget, 3) if checking else call_cap(budget)
    affordable = cap >= 0.01
    if not affordable:       # no money for a third call: two calls, no check, and a `direct` is not given
        cap = call_cap(budget)
    if cap < 0.01:
        return _failed("internal", NO_BUDGET)
    answers = [{"question": (p.get("body") or "").strip(), "answer": (p.get("answer") or "").strip()} for p in answered]
    project_language = language.effective(None, ops_language.project_of(ctx["cfg"]))[0]
    ask_language = not request.get("language")
    catalog = ops_sources.catalog_block(ctx)
    known = ops_sources.known_ids(ctx)

    def prompt(error=None):
        return simple_router.build_prompt(offer, text, catalog=catalog, answers=answers, instructions=instructions,
                                          project_language=project_language, ask_language=ask_language, error=error)

    def call(words):
        return lab.run_skill(None, words, [], dest, no_tools=True, model=model, max_cost=cap, timeout=TIMEOUT_SECONDS)

    def another(before, words):
        """One more call, with what every call spent. What was spent is read first, before the output is set aside: the
        key proxy's count of a folder set aside is added only when the next call left a count of its own (runtime/costs.py,
        metered_usage)."""
        spent = lab.reported_usage(dest)
        try:
            lab.set_aside_refused(dest)
            new = call(words)
        except Exception as e:
            reason = f"{e.kind}: {e.reason}" if isinstance(e, lab.LabError) else f"{type(e).__name__}: {e}"
            failed = _failed("internal", reason, attempts=getattr(e, "attempts", 0))
            return _both(before, failed, spent, lab.reported_usage(dest))
        return _both(before, new, spent, new.get("reported") or lab.reported_usage(dest))

    def read(result):
        return simple_router.parse(result["response"], offer, known, answers=answers, project_language=project_language,
                                   ask_language=ask_language)

    def stopped():       # the caller's own check then ends the run as stopped
        return ops_cancel.stop_requested(ctx, request["id"])

    result = call(prompt())
    if result["status"] != "ok":
        return result
    answer, refused = read(result)
    retried = answer is None
    if retried:
        if stopped():
            return _lined(result, result["response"], None, offer)
        result = another(result, prompt(refused))
        if result["status"] != "ok":
            return result
        answer, _ = read(result)
    reply = result["response"]
    if not checking or answer is None or answer["choice"] != "direct":
        return _lined(result, reply, answer, offer)
    if not affordable:
        return _withheld(ctx, result, "NOT_GIVEN_SMALL_LIMIT", offer)
    if stopped():
        return _lined(result, NOTHING, None, offer)
    result = another(result, simple_router.check_prompt(text, answer["text"]))
    if result["status"] != "ok":
        return result
    if simple_router.parse_check(result["response"]):
        return _lined(result, reply, answer, offer)
    if after == "again" and not retried:
        if stopped():
            return _lined(result, NOTHING, None, offer)
        result = another(result, prompt(simple_router.NOT_FOR_ANY))
        if result["status"] != "ok":
            return result
        answer, _ = read(result)
        if answer is not None and answer["choice"] not in ("direct", "none"):
            return _lined(result, result["response"], answer, offer)
    return _withheld(ctx, result, "NOT_GIVEN", offer)   # the advice was refused and nothing else stands


def _withheld(ctx: dict, result: dict, key: str, offer: list) -> dict:
    """result as a request the router names nothing for, whose words are the sentence of `key`: neither the advice that is not
    given nor the check's answer is what a person reads."""
    with phrases.scope(None):     # the project's language, whoever the line is being handled for
        sentence = phrases.text(key, ctx["cfg"])
    return {**_lined(result, sentence, None, offer), "note": sentence}


def _lined(result: dict, raw: str, answer, offer: list) -> dict:
    """result with the route lines as its response; an answer of None is a request the router names nothing for. `note` is
    the model's `why` of an answer that names nothing, else NOTHING: never the reply itself, which is JSON. The two skill
    lists of the timing are dropped: no skill is in a call with no tools, so the row says null, not "not loaded"."""
    lines = NOTHING if answer is None else simple_router.to_lines(answer, offer)
    note = " ".join(answer["why"].split()) if answer is not None and answer["choice"] == "none" else ""
    timing = {key: value for key, value in result["timing"].items() if key not in ("skills_loaded", "skills_used")}
    missing = "" if answer is None else next((e["id"] for e in offer if e["id"] == answer["choice"] and not e["here"]), "")
    return {**result, "response": lines, "raw": raw, "note": note or NOTHING, "timing": timing,
            "rest": "" if answer is None else answer["rest"], "missing": missing}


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
    """{"setting", "tested", "waiting", "changed"}: the project's `router`; whether the record of the test is of this code,
    this prompt, this list, this model and this adapter; the ids that wait for a test; the ids whose line in the routing table
    is another one now. It chooses no model and runs no router, though resolving the packs may start a subprocess; any fault reads as not tested, or as no id."""
    try:
        tested = simple_router.load()["tested"]
        matches = tested is not None and tested["router_sha256"] == simple_router.router_sha256() \
            and tested["list_sha256"] == simple_router.list_sha256() \
            and tested["model"] == simple_router.MODEL and tested["adapter"] == simple_router.ADAPTER
    except Exception:
        matches = False

    def ids(of) -> list:
        try:
            return of(cfg, core.ROOT)
        except Exception:
            return []

    return {"setting": cfg["router"], "tested": matches, "waiting": ids(simple_router.waiting), "changed": ids(simple_router.changed)}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
