#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The run of the simple router on a request (package SR-3): what is only its own, beside runtime/ops_requests.py.

runtime/simple_router.py builds the prompt, checks an answer and writes it as route lines; runtime/quick_answer.py builds
and reads the quick answer. This file makes the calls, compares the two answers and shapes what comes back:

  run(ctx, ...)         two calls with no tools at the same time, and one more for each refused answer; a route only when
                        both name it, or one names a flow and the other a step of it (wider). When one reads a question, a third call gives the quick answer. The result has the shape
                        of lab.run_skill, with `response` = the route lines or the answer, `raw` (the first call's last reply),
                        `note` (the words a delivery that names no route shows), `rest`, `why` (of an answer that names no
                        route) and `direct` (the quick answer, or ""). With the switch of the size on (size_on), a route
                        to a flow with a choice of size also makes the two calls of runtime/change_level.py, and the
                        result has `level`: what they add to the route. So does a route to a skill of LARGE_FLOWS
                        (runtime/large_flows.json), and it becomes a route to the flow when the work is too large for the
                        skill alone (outgrown)
  size_on(model)        whether the size of a change is read from the request when model answers the route: the file
                        SWITCH lists the model; off when absent
  call_cap(budget)      the spend limit of each call
  with_rest(cfg, ...)   a plan that covers only a part of the request says what is left
  router_view(cfg)      what `config` shows of the router: each model's band, the ids that wait for a test and the ids whose
                        line in the routing table is another one now

It is a part of the operations layer: no shell imports it. Standard library only. Runs on Python 3.9:
python3 runtime/ops_simple_route.py --help
"""
from __future__ import annotations

import math
import json
import os
import re
import sys
import threading

import change_level
import costs
import flow_files
import ops_cancel
import ops_core as core
import ops_language
import ops_models
import ops_sources
import language
import lab
import phrases
import plan
import quick_answer
import router
import simple_router
import workcopy

SKILL_VERSION = "simple-3"
CAP_LIMIT = 0.40            # of the run, over the calls of the choice; with no budget a call has a quarter of it
CALLS = 4                   # two at the same time, and one more for each of the two answers when it is refused
SECOND = "failed-1000"      # where the second call of a run works: a folder whose spend every reader of a run counts
SET_ASIDE = ("failed-", "early-end-", "paused-")   # what an attempt of a call leaves in the call's folder
THIRD = "failed-2000"       # where the quick answer's call works, for the same reason
SIZES = ("failed-3000", "failed-4000")    # where the two calls that read the size work
SWITCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "change_level.json")    # {"on": true, "models": [...]}; absent: off
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "large_flows.json"), encoding="utf-8") as _file:
    LARGE_FLOWS = json.load(_file)      # {a skill that changes code or tests alone: the flow that does the same work when it is large}
NO_ANSWER = "the quick answer is empty"
TIMEOUT_SECONDS = 600
SIZE_TIMEOUT_SECONDS = 120   # of a call that reads the size: the route lock is held, and a size is never worth a long wait
NO_BUDGET = "no call was made: the run's budget leaves less than one cent for each of the four calls"
NOTHING = "Route: none"
NO_ROUTE = "the router names no route"    # the words of router.read_route for a route of none, before the choices
UNUSABLE = "unusable"                    # the choice of a call with no usable answer
LOST = {"cost_usd": None, "total_tokens": None, "unknown": True}    # a run's spend when a count of one of its calls was lost
PART = "part of the request"
TASKS_COUNT = re.compile(r"\((\d+ tasks?)\)$")
COUNTS = ("attempts", "timeouts", "refusals", "adapter_failures", "early_ends", "pauses", "redactions")


def call_cap(budget) -> float:
    """A quarter of the smaller of the budget and CAP_LIMIT, rounded down to the cent: the calls stay inside the budget."""
    cents = round(min(CAP_LIMIT if budget is None else budget, CAP_LIMIT) * 100, 6)
    return math.floor(cents / CALLS) / 100


def size_on(model: str) -> bool:
    """Whether the size of a change is read from the request: SWITCH holds exactly {"on": true, "models": [names]}, a
    list that is not empty of model ids as the gate file lists them, and model (the one that answers the route) is in it."""
    try:
        with open(SWITCH, encoding="utf-8") as f:
            found = json.load(f, object_pairs_hook=change_level.once)    # a key twice is not read
    except (OSError, ValueError, RecursionError):
        return False
    if not isinstance(found, dict) or set(found) != {"on", "models"} or found["on"] is not True:
        return False
    models = found["models"]
    return isinstance(models, list) and all(isinstance(m, str) and m for m in models) and model in models


def _has_sizes(choice: str, offer: list) -> bool:
    """Whether choice is a flow the project has and whose levels do not all hold the same steps."""
    if not any(e["id"] == choice and e["here"] and e["shape"] == "flow" for e in offer):
        return False
    name = choice[len(router.FLOW_PREFIX):]
    try:
        if not flow_files.levels_of(name, core.ROOT):
            return False
        gated = flow_files.gated_skills(flow_files.load(name, core.ROOT)["tasks"], core.ROOT)
        every = [flow_files.at_level(name, level, gated, core.ROOT)["tasks"] for level in flow_files.LEVELS]
    except flow_files.FlowError:    # the plan says why
        return False
    return any(tasks != every[0] for tasks in every)


def outgrown(answer: dict, level) -> bool:
    """Whether the work of a skill alone is work for its flow, by the size two readable answers gave (change_level.join): large, or
    standard when the router says that the skill leaves a part (`rest`). A size nobody read, or a small one, keeps the skill alone."""
    size = (level or {}).get("size_read")
    return size == "large" or size == "standard" and bool(answer["rest"])


def wider(answers: list, offer: list, sized: bool):
    """The place in answers, two that name different choices, of the one that names a flow of the project, when the other names a
    skill that flow runs (in its own tasks or in the steps of its large form) and so says the same work, less of it: it leaves a
    `rest`, or, with sized (the size is read next, so a small change stays one task), it is a writer of code (plan.CODE_WRITERS).
    None for any other two: a skill alone with nothing left may be all that was asked."""
    for at, one in enumerate(answers):
        step, name = answers[1 - at], one["choice"][len(router.FLOW_PREFIX):]
        if not any(e["id"] == one["choice"] and e["here"] and e["shape"] == "flow" for e in offer) \
                or not (step["rest"] or sized and step["choice"] in plan.CODE_WRITERS and _has_sizes(one["choice"], offer)):
            continue
        try:
            steps = (flow_files.levels_of(name, core.ROOT) or {}).get("one_job_steps")
            skills = {t.get("skill") for flow in (name, steps) if flow for t in flow_files.load(flow, core.ROOT)["tasks"]}
        except flow_files.FlowError:    # the plan says why
            continue
        if step["choice"] in skills:
            return at
    return None


def run(ctx: dict, request: dict, text: str, offer: list, dest: str, *, answered, instructions: str, model: str, budget,
        decided: bool = False, brief: str = "") -> dict:
    """text is the request's words (one delivery of it); answered the resolved questions of the request; instructions the
    block of the standing instructions; decided True when the person already asked for the work, so `question` is no answer;
    brief the document written for the request, "" for none.
    Two calls with the same prompt run at the same time, the first in `dest` and the second in `dest`/SECOND; an answer that
    is refused is asked once more, after both ended. A call that fails or raises gives a failed result that holds what every
    call spent. Only lab.run_skill runs on a thread: the store and the stop checks are read here. Call it where lab.run_skill
    is called: inside the lab's session, the key and the watcher."""
    cap = call_cap(budget)
    if cap < 0.01:
        return _failed("internal", NO_BUDGET)
    answers = [{"question": (p.get("body") or "").strip(), "answer": (p.get("answer") or "").strip()} for p in answered]
    project_language = language.effective(None, ops_language.project_of(ctx["cfg"]))[0]
    ask_language = not request.get("language")
    catalog = ops_sources.catalog_block(ctx)
    known = ops_sources.known_ids(ctx)
    project = simple_router.about(ctx["cfg"]["project"])
    folders = (dest, os.path.join(dest, SECOND))

    def words(error=None):
        return simple_router.build_prompt(offer, text, catalog=catalog, answers=answers, instructions=instructions,
                                          project_language=project_language, ask_language=ask_language, error=error,
                                          project=project, decided=decided, brief=brief)

    def read(result):
        return simple_router.parse(result["response"], offer, known, answers=answers, project_language=project_language,
                                   ask_language=ask_language, decided=decided)

    def together(asks: list, results=None, **control) -> list:
        """The results of the calls of asks, [(folder, prompt)], made at the same time, put in `results` as they end.
        control: what replaces the timeout of a call, and what else lab.run_skill takes."""
        results = [None] * len(asks) if results is None else results

        def one(at, folder, prompt):
            try:
                results[at] = lab.run_skill(None, prompt, [], folder, no_tools=True, model=model, max_cost=cap,
                                            **{"timeout": TIMEOUT_SECONDS, **control})
            except Exception as e:
                reason = f"{e.kind}: {e.reason}" if isinstance(e, lab.LabError) else core.place(e)      # never the message, which can quote the request (RUN-OUT-2)
                results[at] = _failed("internal", reason, attempts=getattr(e, "attempts", 0))

        threads = [threading.Thread(target=one, args=(at, *ask), name=f"simple-router-{at}") for at, ask in enumerate(asks)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        _move_up(dest)
        return results

    def stopped():       # the caller's own check then ends the run as stopped
        return ops_cancel.stop_requested(ctx, request["id"])

    prompt = words()
    rounds = [together([(folder, prompt) for folder in folders])]
    results = list(rounds[0])
    if any(r["status"] != "ok" for r in results):
        return _total(rounds, results, dest)
    read_of = [read(r) for r in results]

    def asked_question():
        return any(answer is not None and answer["choice"] == "question" for answer, _ in read_of)

    again = [at for at, (answer, _) in enumerate(read_of) if answer is None]
    if again and not asked_question() and not stopped():
        try:
            for at in again:
                lab.set_aside_refused(folders[at])
            _move_up(dest)
        except Exception as e:
            failed = _failed("internal", f"{e.kind}: {e.reason}" if isinstance(e, lab.LabError) else core.place(e))
            return _total([*rounds, [failed]], [failed], dest)
        rounds.append(together([(folders[at], words(read_of[at][1])) for at in again]))
        for at, result in zip(again, rounds[1]):
            results[at] = result
        if any(r["status"] != "ok" for r in results):
            return _total(rounds, results, dest)
        for at in again:
            read_of[at] = read(results[at])
    out = _total(rounds, results, dest)
    if stopped():
        return _lined(out, results[0]["response"], None, offer)
    if asked_question():
        third = together([(os.path.join(dest, THIRD), quick_answer.build_prompt(
            text, project, request.get("language") or "", answers, instructions))])
        out = _total([*rounds, third], [*results, *third], dest)
        if out["status"] != "ok":
            return out
        answer = quick_answer.read(third[0]["response"])
        if answer is None:
            return {**out, "status": "failed", "failure": {"kind": "internal", "reason": NO_ANSWER, "detail": None},
                    "reported": lab.reported_usage(dest)}
        return {**_lined(out, answer, None, offer), "response": answer, "direct": answer}
    first, second = (answer for answer, _ in read_of)
    raw = results[0]["response"]
    if None not in (first, second) and first["choice"] != second["choice"]:
        at = wider([first, second], offer, not decided and len(rounds) == 1 and size_on(model))
        if at is not None:
            first = second = (first, second)[at]
            raw = results[at]["response"]
    if first is None or second is None or first["choice"] != second["choice"]:
        choices = ", ".join(UNUSABLE if a is None else a["choice"] for a in (first, second))
        return _lined(out, results[0]["response"], None, offer, why=f"{NO_ROUTE} ({choices})", two=None not in (first, second))
    lined = _lined(out, raw, first, offer)
    # One asked once more reads no size: a run keeps CALLS calls.
    if decided or len(rounds) > 1:
        return lined
    sized, level, whole = [None] * len(SIZES), None, router.FLOW_PREFIX + LARGE_FLOWS.get(first["choice"], "")
    try:    # whatever fails here, the route stays, with no size (so every step), and what was spent is counted
        alone = first["choice"] in LARGE_FLOWS
        if not (size_on(model) and _has_sizes(whole if alone else first["choice"], offer)):
            return lined
        words_of_size = change_level.build_prompt(text, answers)
        # One start and no retry: a paused account or a slow call is an unusable answer, never a wait.
        together([(os.path.join(dest, name), words_of_size) for name in SIZES], sized,
                 timeout=SIZE_TIMEOUT_SECONDS, retries=0, one_start=True)
        level = change_level.join(*(change_level.read(r["response"]) if r["status"] == "ok" else None for r in sized))
        if alone and outgrown(first, level):     # `rest` stays: the flow may do it, and what it cannot do is never lost in silence
            first = {**first, "choice": whole}
        elif alone:
            level = None
    except Exception as e:
        print(f"the size of the change was not read: {core.place(e)}", file=sys.stderr)
    made = [r for r in sized if r is not None]
    if not made:
        return lined
    out = _total([*rounds, made], results, dest)
    return {**_lined(out, raw, first, offer), **({} if level is None else {"level": level})}


def _move_up(dest: str) -> None:
    """What the attempts of the calls after the first set aside, moved into dest as failed-<n> (the first n free): the
    readers of a run's spend and the clean-up look there and no deeper."""
    n = 1
    for folder in (os.path.join(dest, name) for name in (SECOND, THIRD, *SIZES)):
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            if name.startswith(SET_ASIDE) and os.path.isdir(os.path.join(folder, name)):
                while os.path.lexists(os.path.join(dest, f"failed-{n}")):
                    n += 1
                os.rename(os.path.join(folder, name), os.path.join(dest, f"failed-{n}"))


def _total(rounds: list, results: list, dest: str) -> dict:
    """The first call's result with what every call of the run spent: the counts and tokens and cost summed, the time of
    each round that of its longer call. rounds holds every call, results the last one of each: when one of these failed, its
    failure is the run's. A failed run also carries `reported`, what its calls reported; so does any run of which a count was
    lost, whose spend is then unknown: the other call's figure alone would be smaller than what was spent."""
    calls = [r for made in rounds for r in made]
    failed = next((r for r in results if r["status"] != "ok"), None)
    out = dict(failed or results[0])
    out["image_digest"] = next((r["image_digest"] for r in calls if r.get("image_digest")), None)
    out["counts"] = {key: sum(r["counts"].get(key) or 0 for r in calls) for key in COUNTS}
    out["timing"] = {}
    for key in ("total_tokens", "cost_usd"):
        found = [r["timing"][key] for r in calls if _number(r["timing"].get(key))]
        if found:
            out["timing"][key] = sum(found)
    longest = [max((r["timing"]["duration_ms"] for r in made if _number(r["timing"].get("duration_ms"))), default=None)
               for made in rounds]
    if any(value is not None for value in longest):
        out["timing"]["duration_ms"] = sum(value or 0 for value in longest)
    meter = costs.metered_usage(dest)
    if meter is not None and meter["unknown_responses"]:
        out["reported"] = dict(LOST)
    elif failed is not None:
        out["reported"] = lab.reported_usage(dest)
    return out


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _lined(result: dict, raw: str, answer, offer: list, why: str = "", two: bool = False) -> dict:
    """result with the route lines as its response; an answer of None is a request the router names nothing for, and so is a
    flow or skill the project does not have, which `why` then names. `note` is the model's `why` of an answer that chooses
    nothing on the list, else NOTHING: never the reply itself, which is JSON. The two skill lists of the timing are dropped:
    no skill is in a call with no tools, so the row says null, not "not loaded". `two_answers`: two readable answers chose differently."""
    if answer is not None and any(e["id"] == answer["choice"] and not e["here"] for e in offer):
        why, answer = f"{NO_ROUTE} ({answer['choice']})", None
    lines = NOTHING if answer is None else simple_router.to_lines(answer, offer)
    note = " ".join(answer["why"].split()) if answer is not None and answer["choice"] == "none" else ""
    timing = {key: value for key, value in result["timing"].items() if key not in ("skills_loaded", "skills_used")}
    return {**result, "response": lines, "raw": raw, "note": note or NOTHING, "timing": timing,
            "rest": "" if answer is None else answer["rest"], "why": why, "direct": "", **({"two_answers": True} if two else {})}


def _failed(kind: str, reason: str, attempts: int = 0) -> dict:
    return {"status": "failed", "failure": {"kind": kind, "reason": reason, "detail": None}, "response": "",
            "counts": dict.fromkeys(COUNTS, 0) | {"attempts": attempts}, "timing": {}, "image_digest": None, "reported": None}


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


def router_view(cfg: dict) -> dict:
    """{"router": {model: band}, "waiting", "changed"}: each model's band for the router as a run would see it
    (ops_models.router_entry), the ids that wait for a test and the ids whose line in the routing table is another one now.
    It chooses no model and runs no router, though resolving the packs may start a subprocess; any fault reads as no id."""
    def of(read, fallback):
        try:
            return read()
        except Exception:
            return fallback

    return {"router": of(lambda: {p["model"]: p["band"] for p in ops_models.router_entry(cfg)["pairs"]}, {}),
            "waiting": of(lambda: simple_router.waiting(cfg, core.ROOT), []),
            "changed": of(lambda: simple_router.changed(cfg, core.ROOT), [])}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
