#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The router's run on a request: the request that waits for its route, the light router run once on it (or once on each delivery of a
request that lists several), and the pending decision that run opens (44-C3).

A sibling of runtime/ops.py, which exposes `route` (the operation), and of runtime/ops_round.py, which holds `_reroute` (the route of a delivery
after its brief, moved in 44-C4b); both call the pieces here as `ops_requests.<name>`; no shell imports this file. The names every module of the layer
shares are read as `core.<name>` (runtime/ops_core.py). What a run takes in and gives back (`task_prompt`, `_budget`, `_note`,
`_reported_usage`, `_skill_loaded`, `_count`, `_key_in_environment`) and the use it records (`_use_start`) are read as
`ops_runs.<name>`, the routing of the run as `ops_models.route`. The conversation reaches `_route_request` at call time,
`ops_say._requests` in `ops_say._route_line` and `ops_say._drain_route`, because this file imports `ops_say` (the person's line the
router is shown, the question of a reply that names no route) and `ops_say` must not import it back.

`_route_request` holds the route lock and runs the router once (`_route_run`) or once per delivery (`_route_deliveries`); `_router_call`
is the one run: the standing instructions, the copy the router sees, the budget, the container, and the reply read by
runtime/router.py; `_checked` and `_combined` check a route against the flow files and the pack in scope and build the plan; the
decision a reply opens is a plan, a question, or the question of a reply that names no route (`_not_recognised`). The limits around
the run (L1 to L8, runtime/workcopy.py) and the approval of the plan are unchanged: the plan is a pending decision of exact content
and no task exists before the person approves it. These bodies moved from runtime/ops.py with no change of logic.

Standard library only. Runs on Python 3.9: python3 runtime/ops_requests.py --help
"""
from __future__ import annotations

import contextlib
import os
import re
import sys

import ops_core as core
import ops_cancel
import ops_flows
import ops_instructions
import ops_language
import ops_large
import ops_models
import ops_runs
import ops_say
import ops_simple_route
import ops_sources
import ops_waits
import flow_files
import lab
import phrases
import plan
import router
import simple_router
import workcopy



# --- the router's run on a request (moved from runtime/ops.py by 44-C3, no change of logic) ----------------------------------------


def _routable(ctx: dict, request_id: int) -> dict:
    """The request's row, refused when it is a task or does not wait for its route."""
    request = core._stored(ctx, ctx["store"].task_get, request_id)
    if request["parent_id"] is not None:
        raise core.OpsError(f"task {request_id} is not a request: route the request it belongs to", 1)
    if request["state"] != "requested":
        raise core.OpsError(f"request {request_id} is {request['state']}: only a request that waits for its route is routed", 1)
    return request


def _route_request(ctx: dict, request_id: int, held: bool = False) -> dict:
    """The router's run on a request, holding the route lock (RunBusy when the router answers another request): the body
    of route() without a flow, and what route_queued calls. `held`: the caller is inside `core._route_lock` of this project
    already and stays in it until this returns (`ops_say._route_line`, which takes it before the request exists, and `ops_say._drain_route` pass it)."""
    with contextlib.nullcontext() if held else core._route_lock(ctx["cfg"]):
        recovered = ops_runs._recover(ctx, holding_route=True)
        request = _routable(ctx, request_id)
        try:
            parts = plan.split(request["text"])
        except plan.TooMany as e:
            raise core.OpsError(phrases.text("REQUEST_LISTS_TOO_MANY", ctx["cfg"], n=e.listed, limit=plan.MAX_DELIVERIES), 2) from None
        except ValueError as e:
            raise core.OpsError(str(e), 2) from None
        if len(parts["items"]) > 1:
            return {**_route_deliveries(ctx, request, parts), "recovered": recovered["tasks"]}
        return {**_route_run(ctx, request), "recovered": recovered["tasks"]}


def _router_call(ctx: dict, request: dict, text: str, *, reroute: bool = False, brief: str = "") -> dict:
    """One run of the light router on a request, with text as the request's words (runtime/ops_simple_route.py): calls with
    no tools and no copy of the project. Returns {"out", "failed"} and, for a run that did not fail, "response", "body",
    "finish" (the arguments of route_run_finish), "common" (the payload keys every decision of the run carries) and "read"
    (router.read_route, or the quick answer as kind "direct"). A failed run is finished here; a run that did not fail is
    finished by the caller, with its decision.
    "rest" is what the router's choice leaves out of the request, "" otherwise."""
    cfg, store, skill = ctx["cfg"], ctx["store"], router.ROUTER_SKILL
    try:
        keys = core._keys()
        routing = ops_models.router_route(ctx, keys)
        if routing["key_missing"]:
            raise core.OpsError(f"no key was found for {routing['model']}: {keys[routing['model']]['reason']}", 3)
        identity = {"version": ops_simple_route.SKILL_VERSION, "content_sha256": simple_router.router_sha256()}
        with core._claim_lock(cfg):  # the budget and the run row are one step: two starts cannot pass the same cap
            budget = ops_runs._budget(ctx, plan.PLANNING, routing, keys)
            run_id = core._stored(ctx, store.route_run_start, request["id"], skill=skill, model=routing["model"],
                                  adapter=routing["adapter"], skill_version=identity["version"],
                                  skill_sha256=identity["content_sha256"], web=False, reroute=reroute,
                                  billing=routing["billing"] or "unknown", autonomy=routing["autonomy"])["run_id"]
    except (lab.LabError, OSError, KeyError) as e:
        said = e if isinstance(e, lab.LabError) else core.place(e)      # RUN-OUT-3: another error's message can quote what a file holds
        raise core.OpsError(f"the router ({skill}) could not start: {said}", 1) from None
    dest = os.path.join(cfg["data_dir"], core.RUNS_DIR, str(run_id))
    out = {"routed": False, "request": request["id"], "source": "router", "run_id": run_id, "run_dir": dest,
           "status": "failed", "ending": None, "failure": None, "pending_id": None, "kind": None, "kept": [],
           "left_out": [], "entered": None, "routing": routing, "use": None}

    def fail(kind: str, reason: str, attempts: int = 0, digest=None, redactions=None, reported=None) -> dict:
        done = core._stored(ctx, store.route_run_finish, run_id, status="failed", failure=kind, attempts=attempts,
                image_digest=digest, run_dir=dest, error=ops_runs._note(reason), redactions=redactions,
                **ops_runs._reported_usage(reported, routing))
        out["failure"] = None if ops_cancel.cancelled_run(out, done) else {"kind": kind, "reason": ops_runs._note(reason)}   # a request being cancelled: cancelled (R18)
        return {"out": out, "failed": True}

    held, why = ops_instructions.for_run(cfg["project"])   # the standing instructions; a file that fails a check stops the run
    if why:
        return fail("internal", why)
    try:
        offer = simple_router.offered(cfg, core.ROOT)
    except Exception as e:  # no list: a broken file, flow or routing table
        worded = isinstance(e, (simple_router.ListError, flow_files.FlowError, plan.PlanError))
        return fail("internal", f"{simple_router.NO_LIST}: {e if worded else core.place(e)}")
    try:
        answered = [] if reroute else [p for p in core._stored(ctx, store.pending_list, "resolved", request["id"])
                                       if p["kind"] == "question" and p["resolution"] == "answered"]
        # Two router runs of two projects in one service process share the lab's process-wide session (lab.session ends
        # every container of the process when it closes): the whole session is held under one guard. Task runs are
        # processes of their own and never take it.
        with core._LAB_GUARD, lab.session(), ops_runs._key_in_environment(routing, keys), ops_cancel.watch(ctx, request["id"]):
            result = ops_simple_route.run(ctx, request, text, offer, dest, answered=answered, instructions=held,
                                          model=routing["model"], budget=budget, decided=reroute, brief=brief)
    except lab.LabError as e:
        return fail("internal", f"{e.kind}: {e.reason}", getattr(e, "attempts", 0))  # attempts: how many began (A-57)
    except core.OpsError as e:  # a refusal the platform words, the store's say: whole, as a question says it (ops_ask)
        return fail("internal", str(e), getattr(e, "attempts", 0))
    except Exception as e:  # the run row never stays `running`: its type and place are recorded and shown, never its message (RUN-OUT-2)
        print(f"internal error: {core.place(e)}", file=sys.stderr)
        return fail("internal", core.place(e), getattr(e, "attempts", 0))
    counts, timing = result["counts"], result["timing"]
    if result["status"] != "ok":
        failure = result["failure"]
        return fail(failure["kind"], failure["reason"], counts["attempts"], result["image_digest"],
                    ops_runs._count(counts.get("redactions")), result.get("reported"))
    if ops_cancel.stop_requested(ctx, request["id"]):   # the request is being cancelled: its reply is not read, nothing is opened
        return fail("stopped", "cancelled while the router answered", counts["attempts"], result["image_digest"], ops_runs._count(counts.get("redactions")), result.get("reported") or lab.reported_usage(dest))
    if result["direct"]:
        read = {"kind": "direct", "next": result["direct"]}
    else:
        read = router.read_route(result["response"], ignore_language=bool(request.get("language")))
    if result.get("level") and read["kind"] == "route":   # the size of the change, read from the request (#1450)
        read = {**read, **result["level"]}
    if result.get("why"):   # which answers of the router led to no route, for the decision's record
        read = {**read, "why": result["why"]}
    if result.get("two_answers"):   # two readable answers chose differently: the question says that, not that it was not understood
        read = {**read, "two_answers": True}
    # A reply the router names nothing for is shown as the model wrote it, not as the lines code made of it.
    body, masked = workcopy.masked_reply(result["raw"] if read["kind"] == "unclassified" else result["response"])
    body = body.encode("utf-8")[:store.BODY_MAX].decode("utf-8", errors="ignore")
    # One of several deliveries shows its reply in the plan or in the question: the router's words, not its JSON.
    shown = workcopy.masked_reply(result["note"])[0] if read["kind"] == "unclassified" else body
    number = lambda key, kind: timing.get(key) if isinstance(timing.get(key), kind) and not isinstance(timing.get(key), bool) else None
    every = ops_runs._reported_usage(result.get("reported") or lab.reported_usage(dest), routing)  # the usage of every attempt, the retried ones too (R4-C7b)
    finish = dict(status="ok", attempts=counts["attempts"],
                  cost_usd=every.get("cost_usd", number("cost_usd", (int, float)) if routing["billing"] == "metered" else None),
                  tokens=every.get("tokens", number("total_tokens", int)), duration_ms=number("duration_ms", int),
                  image_digest=result["image_digest"], run_dir=dest, redactions=ops_runs._count(counts.get("redactions")))
    common = {"run_dir": dest, "response_file": os.path.join(result["outputs"], "response.md"), "kept": out["kept"],
              "routing": routing, "use": out["use"], "body_masked": masked}
    return {"out": out, "failed": False, "response": result["response"], "body": body, "finish": finish,
            "common": common, "read": read, "shown": shown, "rest": result.get("rest", "")}


def _checked(ctx: dict, read: dict) -> dict:
    """read_route() of a reply with "checked": router.check_route() against the flow files and the pack in scope."""
    return dict(read, checked=router.check_route(read, flow_files.names(core.ROOT), plan.pack_skills(ctx["cfg"], core.ROOT),
                                                 known_sources=ops_sources.known_ids(ctx)))


def _imported(cfg: dict) -> dict:
    """The entries of the project's imported_skills ({name: entry}); plan.agent_for reads the person's `agent` choice in them."""
    return (cfg.get("imported_skills") or {}).get("skills", {})


def _combined(ctx: dict, request: dict, routed: list) -> dict:
    """plan.combine for these routed deliveries, with the flow files they name, the agents' packs, the gate file's
    limits and the past runs of their skills. Raises plan.PlanError, ValueError, flow_files.FlowError."""
    cfg = ctx["cfg"]
    flows = {}
    for entry in routed:
        flow = ((entry.get("route") or {}).get("checked") or {}).get("flow")
        if flow and flow not in flows:
            flows[flow] = flow_files.load(flow, core.ROOT)
    reference = lab.reference()
    limits = {"max_running": cfg["max_running"], "timeout_seconds": reference["timeout_seconds"],
              "retries": reference["retries"]}
    skills = plan.agent_skills(cfg, core.ROOT)
    pack = plan.pack_skills(cfg, core.ROOT)
    forced = ops_sources.forced_for(ctx, request["text"])  # the sources an @mention names are in the plan whatever the router chose
    mine = ops_language.project_of(cfg)
    exists = ops_waits._exists(cfg["project"])
    large, most = ops_large.models(ctx, request), ops_large.most(ctx, request)
    now = ops_large.models_now(ctx, request)
    mark = lambda tasks: ops_models.mark_no_limit(ctx, request, tasks)      # noqa: E731
    out = plan.combine(request, routed, flows, skills, core.ROOT, pack=pack, limits=limits, past=[], forced=forced, project_language=mine,
                       imported=_imported(cfg), exists=exists, large=large, mark=mark, most=most, models=now)
    ops_flows.vet(ctx, out["tasks"])
    past = []
    for skill in dict.fromkeys(t["skill"] for t in out["tasks"] if t.get("skill")):
        past += core._stored(ctx, ctx["store"].task_runs_of_skill, skill)
    return plan.combine(request, routed, flows, skills, core.ROOT, pack=pack, limits=limits, past=past, forced=forced,
                        project_language=mine, imported=_imported(cfg), exists=exists, large=large, mark=mark, most=most, models=now) if past else out


def with_routes(decision: dict, routed: list) -> dict:
    """The plan decision with the routes it was built from (payload `routed`), when a delivery of it is of a flow with levels:
    `plan-level` (runtime/ops_plan_level.py) plans them again. What a route holds of the model's own words (`rest`, a quick
    answer's `next`) is stored masked, as the plan shows it."""
    if not decision["payload"].get("levels"):
        return decision
    kept = []
    for entry in routed:
        route = entry.get("route")
        if route and isinstance(route.get("next"), str):
            route = dict(route, next=workcopy.masked_reply(route["next"])[0])
        kept.append(dict(entry, route=route, rest=workcopy.masked_reply(entry.get("rest", ""))[0]))
    return {**decision, "payload": {**decision["payload"], "routed": kept}}


def _route_run(ctx: dict, request: dict) -> dict:
    """One run of the router on a request of one delivery (stage 3's behaviour): a valid route becomes a plan (through
    plan.combine), a reply that asks a question, anything else a question that names the flow command."""
    store = ctx["store"]
    call = _router_call(ctx, request, request["text"])
    out = call["out"]
    if call["failed"]:
        return out
    read, body, finish, common = call["read"], call["body"], call["finish"], call["common"]
    why, refused = read.get("why"), None    # refused: the record of a skill that cannot be run (plan.NotRunnable)
    if read["kind"] == "route":
        decision = None
        try:
            route_read = _checked(ctx, read)
            if route_read["checked"]["ok"]:
                combined = _combined(ctx, request, [{"item": request["text"], "route": route_read, "reply": body}])
                if combined["plan"] is not None:
                    decision = ops_waits.annotate(ctx, request, {"kind": "plan", **combined["plan"]})
                    decision = with_routes(decision, [{"item": request["text"], "route": route_read, "reply": body,
                                                               "rest": call["rest"]}])
                else:  # the route was valid and the plan was not: the one delivery was left out (plan.combine says why)
                    why = combined["unrouted"][0]["why"] if combined["unrouted"] else why
                    refused = combined["unrouted"][0].get("not_runnable") if combined["unrouted"] else None
            else:
                why = route_read["checked"]["why"]
        except (flow_files.FlowError, plan.PlanError, ValueError) as e:
            decision, why = None, f"no plan can be built from the route: {plan.why(e, core.place)}"
        if decision is not None:
            decision["payload"] = {**decision["payload"], **common}
            decision = ops_simple_route.with_rest(ctx["cfg"], decision, [call["rest"]])
            done = core._stored(ctx, store.route_run_finish, out["run_id"], ending="done", pending=decision, **finish)
            out.update(status="ok", ending="done", routed=True, kind="plan", pending_id=done["pending_id"])
            return out
    if read["kind"] == "direct":  # a direct turn: nothing to plan and nothing to ask; the conversation answers it
        core._stored(ctx, store.route_run_finish, out["run_id"], ending="done", **finish)
        out.update(status="ok", ending="done", routed=False, kind="direct", next=read["next"])
        return out
    if read["kind"] == "question":
        decision = {"kind": "question", "title": phrases.en("TITLE_ROUTER_ASKS"), "body": body,
                    "payload": {"ending": "question", **common}}
        ending = "question"
    else:
        decision = _not_recognised(store, request, body, why, common, refused, two=bool(read.get("two_answers")))
        ending = "unclassified"
    done = core._stored(ctx, store.route_run_finish, out["run_id"], ending=ending, pending=decision, **finish)
    out.update(status="ok", ending=ending, kind="question", pending_id=done["pending_id"])
    return out


def _not_recognised(store, request: dict, body: str, why, common: dict, refused=None, two: bool = False) -> dict:
    """The question of a reply that names no route: its body is one sentence, and the reply whole is in the payload
    (`raw`) with the two actions the page offers (`actions`: choose a flow, cancel the request). refused: the record (or records) of a
    skill that cannot be run (plan.NotRunnable); the question then says that the work cannot be done yet, and keeps the record.
    two: the two readings of the request chose differently; the question says so."""
    raw = body.encode("utf-8")[:ops_say.RAW_MAX].decode("utf-8", errors="ignore")
    return {"kind": "question", "title": phrases.en("TITLE_CANNOT_YET" if refused else "TITLE_ROUTE_UNRECOGNISED"),
            # stored in English; a card and the conversation say it in the language (phrases.body)
            "body": (phrases.en("BODY_CANNOT_YET") if refused else phrases.en("BODY_TWO_ANSWERS") if two else ops_say.NOT_NAMED).format(request=request["id"]),
            "payload": {"ending": "unclassified", "why": why, "raw": raw, "actions": list(ops_say.NOT_NAMED_ACTIONS), **common,
                        **({"not_runnable": refused} if refused else {}), **({"two_answers": True} if two else {})}}


def _item_text(preamble: str, item: str) -> str:
    return f"{preamble}\n\n{item}" if preamble else item


def _route_deliveries(ctx: dict, request: dict, parts: dict) -> dict:
    """A request that lists several deliveries (decision P3): one router run per item, each with the text
    "<preamble>\n\n<item>"; then one plan of every routed delivery, a delivery starting after an earlier one only when it reads what that one writes (plan.combine),
    opened with the last run. An item whose reply asks, names no valid route or cannot be planned goes to the plan's
    "unrouted" with the whole reply. When no item was routed, the last run opens one question: the router's, with the questions alone, when an item asked one, else the
    one of a reply that names no route. Either keeps in its payload what the person reads before it (#1474): "answers", the quick answers, and "not_found", the items
    neither answered nor asked about."""
    store = ctx["store"]
    routed, runs, last = [], [], None
    items = parts["items"]
    for k, item in enumerate(items, 1):
        call = _router_call(ctx, request, _item_text(parts["preamble"], item))
        if call["failed"]:
            return {**call["out"], "deliveries": len(items), "runs": runs + [call["out"]["run_id"]]}
        read = call["read"]
        entry = {"item": item, "route": None, "reply": call["shown"], "rest": call["rest"]}
        if read["kind"] == "route":
            entry["route"] = _checked(ctx, read)
            ending = "done" if entry["route"]["checked"]["ok"] else "unclassified"
        else:
            entry["route"] = None if read["kind"] == "question" else read
            ending = {"question": "question", "direct": "done"}.get(read["kind"], "unclassified")
        routed.append(entry)
        runs.append(call["out"]["run_id"])
        if k < len(items):
            core._stored(ctx, store.route_run_finish, call["out"]["run_id"], ending=ending, **call["finish"])
        else:
            last = (call, ending)
    call, ending = last
    out = call["out"]
    if all((entry["route"] or {}).get("kind") == "direct" for entry in routed):   # every delivery was a question: the answers are the outcome, none is lost
        core._stored(ctx, store.route_run_finish, out["run_id"], ending=ending, **call["finish"])
        out.update(status="ok", ending="done", routed=False, kind="direct", next="\n\n".join(e["route"]["next"] for e in routed),
                   deliveries=len(items), runs=runs)
        return out
    try:
        combined = _combined(ctx, request, routed)
        why = None
    except (flow_files.FlowError, plan.PlanError, ValueError) as e:
        combined, why = None, f"no plan can be built from the routes: {plan.why(e, core.place)}"
    if combined is not None and combined["plan"] is not None:
        decision = ops_waits.annotate(ctx, request, {"kind": "plan", **combined["plan"]})
        decision = with_routes(decision, routed)
        decision["payload"] = {**decision["payload"], **call["common"], "router_runs": runs}
        planned = {d["item"] for d in combined["deliveries"]}   # a delivery left out is shown whole, with no rest of it
        left = [(n, e["rest"]) for n, e in enumerate(routed, 1) if e["item"] in planned]
        decision = ops_simple_route.with_rest(ctx["cfg"], decision, [rest for _, rest in left], [n for n, _ in left])
        kind = "plan"
    else:
        replies = "\n\n".join(f"--- delivery {n}: {e['item']} ---\n{e['reply'].rstrip()}" for n, e in enumerate(routed, 1))
        answers = [e["route"]["next"] for e in routed if (e["route"] or {}).get("kind") == "direct"]
        asks = [e for e in routed if e["route"] is None]
        cannot = {u["item"]: u["not_runnable"] for u in (combined or {}).get("unrouted", []) if "not_runnable" in u}
        apart = {"answers": answers, "not_found": [{"n": n, "item": e["item"], **({"not_runnable": cannot[e["item"]]} if e["item"] in cannot else {})} for n, e in enumerate(routed, 1)
                                                   if e["route"] is not None and e["route"]["kind"] != "direct"]} if answers or asks else {}
        common = {**call["common"], "router_runs": runs, **apart}
        if asks:      # the questions alone, numbered over the whole list: the answers are not in the body, which a phone's card reads questions out of
            questions = [q for e in asks for q in phrases.question_lines(e["reply"]) or [e["reply"].strip()]]
            body = "\n".join(re.sub(r"^Q[0-9]+:", f"Q{n}:", q) for n, q in enumerate(questions, 1))
            decision = {"kind": "question", "title": phrases.en("TITLE_ROUTER_ASKS"), "body": body.encode("utf-8")[:store.BODY_MAX].decode("utf-8", errors="ignore"),
                        "payload": {"ending": "question", **common}}
        else:
            refused = [u["not_runnable"] for u in (combined or {}).get("unrouted", []) if "not_runnable" in u]
            every = bool(refused) and len(refused) == len(combined["unrouted"]) - len(answers)      # nothing but a quick answer was left out for another reason
            decision = _not_recognised(store, request, (why or "No delivery of the request was routed.") + "\n\n" + replies,
                                       why or "no delivery was routed", common, refused if every else None)
            if not every:
                decision["title"] = "No delivery was routed"
                if refused:
                    decision["payload"]["not_runnable"] = refused
        kind = "question"
    done = core._stored(ctx, store.route_run_finish, out["run_id"], ending=ending, pending=decision, **call["finish"])
    out.update(status="ok", ending=ending, routed=kind == "plan", kind=kind, pending_id=done["pending_id"],
               deliveries=len(items), runs=runs,
               unrouted=len(combined["unrouted"]) if combined is not None else len(items))
    return out


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
