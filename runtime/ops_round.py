#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The dispatcher's round and the releases a mode makes: what a round reads before it decides, what a release starts, and the tick of the
handlers (44-C4b).

A sibling of runtime/ops.py, which re-exports the names under their own for the shells and the tests; no shell imports this file. The names
every module of the layer shares are read as `core.<name>` (runtime/ops_core.py). What a run takes in and gives back and the held record
are read as `ops_runs.<name>`, the routing of a skill on a model as `ops_models.route`, the router's run on a delivery as
`ops_requests.<name>`, the derived waits as `ops_waits.<name>`. `ops_runs.dispatch`, `ops_runs._round` and `ops_runs._pass` reach this
file at call time, through `ops_runs._round_module()`, because this file imports `ops_runs` (the held record, the children, the pieces of a
run) and `ops_runs` must not import it back. The operations `poll` and `release` stay in runtime/ops.py and call `ops_round.<name>`.

What a round reads before it decides: `_snapshot` (the tasks running, the ready tasks with the model each would run on, the open reviews,
whether the pair that ran is proven and the person's consent covers it, each area agent's facts; `_proven_on`), `_configuration_moved`
(a narrowing accepted in the middle of a round stops the next start), `_credential_stop` and `_image_stop` (a run that cannot start from
this process or this machine, so no task fails for it), and `_stops_the_round` with `DISPATCH_BUDGET`, `STOPPING_FAILURES` and
`STOPPING_REASONS` (a failure the next run would repeat, and the seconds after which a round starts no new run). What a release starts:
`_mode_releases`, `_accept_what_modes_released` and `_deliveries_acceptance` (the releases each agent's mode makes, and the acceptance that lists them), `_release`
(a pending decision resolved as released, for the person and for a mode), and what follows it (`_after_release`): the brief's delivery
routed again (`_brief_delivery`, `_reroute`, `_not_rerouted`, `_not_rerouted_decision`, `_approved_plan`) and the backlog's sub-tasks
(`_backlog_subtasks`). `_ticks` is the tick of every handler whose `dispatch` is true; it calls the operation `handler_call`, which stays in
runtime/ops.py (it is a row of the table), through `ops_facade.function("handler_call")`. Nothing here approves or executes an effect, and
no limit's code moved: the release of a delivery is not an approval.

These bodies moved from runtime/ops.py with no change of logic. The two lines that differ are the route of `_snapshot`, which calls
`ops_models.route` where ops.py called its `_route` (the same call, as `ops_requests._router_call` does since 44-C3), and the call of
`handler_call` in `_ticks`, which goes through the seam.

Standard library only. Runs on Python 3.9: python3 runtime/ops_round.py --help
"""
from __future__ import annotations

import codecs
import contextlib
import json
import os
import re
import stat
import sys

import ops_core as core
import ops_facade
import ops_language
import ops_models
import ops_requests
import ops_runs
import request_money
import team_limit
import ops_send_back
import ops_steps
import ops_waits
import autonomy
import board
import changeset
import dispatcher
import flow_files
import held_documents
import hidden_text
import imported
import lab
import language as language_rules  # the name ops.py gives it; the bodies read it so
import parallel
import phrases
import plan
import project_config
import refusal_note
import secret_state
import skill_meta
import workcopy


# --- stage 6: what follows a release: the brief's delivery routed again, the backlog's sub-tasks (moved from runtime/ops.py by 44-C4b, no change of logic) ---


def _release(ctx: dict, pending_id: int, by: str, actor=None) -> dict:
    """pending_resolve(released) and then _after_release, for the person (by "user") and for a mode ("mode:<mode>")."""
    item = core._stored(ctx, ctx["store"].pending_get, pending_id)
    held = changeset.held_back((item.get("payload") or {}).get("changeset")) if item["kind"] == "review" else None
    blocked = f"pending decision {pending_id}: {held}: answer with what to change, or cancel the request"
    # the person alone may go on without the refused files, where the card offers it (changeset.good_part); no mode, no board
    without = bool(held and by == "user" and (item["payload"]["changeset"] or {}).get("can_go_without") and item["status"] == "open")
    if held and not without and item["status"] == "open":      # a closed decision is refused by the resolve, as not open
        raise core.OpsError(blocked, 1)
    task = core._stored(ctx, ctx["store"].task_get, item["task_id"])
    routed = item["kind"] == "review" and _brief_delivery(ctx, task) is not None
    with core._route_lock(ctx["cfg"]) if routed else contextlib.nullcontext():
        if routed:   # asked before the review is resolved: without the key the steps that follow it would be lost (#1480)
            keys = core._keys()
            routing = ops_models.router_route(ctx, keys)
            if routing["key_missing"]:
                raise core.OpsError(f"no key was found for {routing['model']}: {keys[routing['model']]['reason']}", 3)
        waits = (item.get("payload") or {}).get("held") if item["kind"] == "review" and item["status"] == "open" else None
        with core._write_lock(ctx["cfg"]) if waits or without else contextlib.nullcontext():
            # placed before the decision is stored, so that the next step never starts on the old text (#1486)
            # read again inside the lock: an answer or a cancel may have closed it while this waited, and nothing is placed then
            still = waits and core._stored(ctx, ctx["store"].pending_get, pending_id)["status"] == "open"
            # the set is written before the decision is stored: a crash between the two leaves an open review, released again or answered
            left = _go_without(ctx, item, task, blocked) if without else None
            placed = held_documents.release(ctx, item, mode=by.startswith("mode:")) if still else None
            out = ops_waits.settled(ctx, core._stored(ctx, ctx["store"].pending_resolve, pending_id, resolution="released", by=by, actor=actor))
        after = _after_release(ctx, item)
        if left is not None:
            out = {**out, "without": left}
        if placed is not None:
            after = {**after, "documents": placed}
    return {**out, "after": after} if after else out


def _go_without(ctx: dict, item: dict, task: dict, blocked: str):
    """Write the set of a blocked review as the one that goes on without its refused files, and return their paths as a
    person reads them; None when the decision is no longer open (the resolve then refuses it). The caller holds the
    write lock. Refused when another task of the request is running or stored a set after it, or when a stored file
    changed."""
    if core._stored(ctx, ctx["store"].pending_get, item["id"])["status"] != "open":
        return None
    run_dir = item["payload"]["run_dir"]
    # a task is claimed under this lock and reads the sets after it: none starts between the check and the write
    with core._claim_lock(ctx["cfg"]):
        # a running task began from the set as it was, and its own set would take this one's place without its files
        if any(t["state"] == "running" for t in core._stored(ctx, ctx["store"].tasks_list, task["parent_id"]) if t["parent_id"] is not None):
            raise core.OpsError(f"pending decision {item['id']}: another task of this request is still running: "
                                "wait for it to end; if it saves changes, answer this review instead of releasing it", 1)
        try:
            newest = changeset.newest(ops_runs._task_run_module()._request_run_dirs(ctx, task["parent_id"]))
            if newest is None or newest["dir"] != os.path.join(run_dir, changeset.FOLDER):
                raise core.OpsError(f"pending decision {item['id']}: another task of this request saved its changes after this one: "
                                    "answer with what to change, or cancel the request", 1)
            made = changeset.go_without(run_dir)
        except changeset.ChangesetError as e:
            raise core.OpsError(f"pending decision {item['id']}: {e.reason}", 1) from None
    if made is None:
        raise core.OpsError(blocked, 1)
    return [hidden_text.shown_path(entry["path"]) for entry in made["without"]]


def _approved_plan(ctx: dict, request_id: int):
    """The payload of the request's approved `plan` pending decision (the newest), or None: the one source of the
    plan's deliveries and limits after its approval."""
    found = [p for p in core._stored(ctx, ctx["store"].pending_list, "resolved", request_id)
             if p["kind"] == "plan" and p["resolution"] == "approved"]
    return found[-1]["payload"] if found else None


BRIEF_CHARS = 8000       # of a brief in the router's prompt
BRIEF_BYTES = 64 * 1024  # what is read of it, and looked at for a credential


def _brief_delivery(ctx: dict, task: dict):
    """(k, delivery, plan payload) when task is the brief after which a delivery of its approved plan is routed again,
    else None. k is the delivery's number in the person's list, from the brief's own key (`d<k>-brief`): the plan's
    `deliveries` leave out the items that were not routed. A key with no number takes the position."""
    if task.get("parent_id") is None:
        return None
    approved = _approved_plan(ctx, task["parent_id"]) or {}
    for k, delivery in enumerate(approved.get("deliveries") or [], 1):
        if delivery.get("reroute_after") and delivery["reroute_after"] == task["key"]:
            own = re.match(r"d([0-9]+)-", task["key"])
            return int(own[1]) if own else k, delivery, approved
    return None


def _after_release(ctx: dict, item: dict) -> dict:
    """What a release of a review starts, by the person or by a mode (WP-6.5): (a) the brief's delivery routed again,
    with the brief's path from the files the run returned (never from the reply); (b) the backlog's sub-tasks, when the
    task's skill owns the product backlog and the run returned it. Returns {"reroute": ..., "subtasks": ...}, each only
    when it applied. The caller holds the route lock when (a) applies."""
    out = {}
    if item["kind"] != "review":
        return out
    task = core._stored(ctx, ctx["store"].task_get, item["task_id"])
    returned = [r.get("path") for r in (item.get("payload") or {}).get("returned") or [] if isinstance(r, dict)]
    found = _brief_delivery(ctx, task)
    if found is not None:
        out["reroute"] = _reroute(ctx, task, returned, *found)
    if task.get("skill") and task["skill"] == plan.owner_of(plan.BACKLOG, core.ROOT) and plan.BACKLOG in returned:
        out["subtasks"] = _backlog_subtasks(ctx, task)
    return out


def _brief_text(project: str, rel: str) -> tuple:
    """(the first BRIEF_CHARS characters of the brief, "") or ("", why it is not read): a regular file of UTF-8 inside the
    project, reached by no link, with nothing that looks like a credential in what was read."""
    refused = f"the brief {rel} was not read: "
    root = os.path.realpath(project)
    path = os.path.join(root, *rel.split("/"))
    if os.path.realpath(path) != os.path.normpath(path):
        return "", refused + "it is reached by a link"
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        with os.fdopen(os.open(path, flags), "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                return "", refused + "it is not a regular file"
            data = f.read(BRIEF_BYTES + 1)
        text = codecs.getincrementaldecoder("utf-8-sig")().decode(data[:BRIEF_BYTES], final=len(data) <= BRIEF_BYTES)
    except (OSError, UnicodeDecodeError):
        return "", refused + "it cannot be read as UTF-8 text"
    if workcopy.credential_findings(text):
        return "", refused + "it holds what looks like a credential"
    return text[:BRIEF_CHARS], ""


def _reroute(ctx: dict, task: dict, returned: list, k: int, delivery: dict, approved: dict) -> dict:
    """Route delivery k again, once, with the brief's text beside the item (_brief_text). A route to a flow or a skill opens
    an `acceptance` of kind subtasks with its tasks (keys d<k>-..., the first ones after the brief); a second route to
    the brief skill, a reply that asks or names no valid route, a missing brief or a failed run opens an `acceptance`
    of kind deliveries that shows the reason and the router's whole reply: the delivery reaches the person, never a
    third run."""
    store = ctx["store"]
    request = core._stored(ctx, store.task_get, task["parent_id"])
    briefs = [rel for rel in returned if rel and rel.startswith(plan.BRIEFS_DIR)]
    if not briefs:
        return _not_rerouted(ctx, request, k, delivery, "the brief task returned no file under " + plan.BRIEFS_DIR, "")
    parts = plan.split(request["text"])
    text = ops_requests._item_text(parts["preamble"] if len(parts["items"]) > 1 else "", delivery["item"])
    brief, why = _brief_text(ctx["cfg"]["project"], briefs[0])
    if why:
        return _not_rerouted(ctx, request, k, delivery, why, "")
    call = ops_requests._router_call(ctx, request, text, reroute=True, brief=brief)
    if call["failed"]:
        if call["out"]["status"] == "cancelled":   # the request is being cancelled: nothing is opened for it (R18)
            return {"delivery": k, "run_id": call["out"]["run_id"], "pending_id": None, "routed": False, "why": "cancelled"}
        return _not_rerouted(ctx, request, k, delivery, f"the router's run failed: {call['out']['failure']['reason']}",
                             "", run_id=call["out"]["run_id"])
    read, body = call["read"], call["body"]
    why, tasks, refused = None, None, None
    if read["kind"] != "route":
        why = "the router asked" if read["kind"] == "question" else read.get("why") or "no route"
    else:
        route_read = ops_requests._checked(ctx, read)
        checked = route_read["checked"]
        if not checked["ok"]:
            why = checked["why"]
        elif checked.get("skill") == plan.BRIEF_SKILL:
            why = "the router named the brief again: a delivery is routed again once"
        else:
            try:
                flows = {checked["flow"]: flow_files.load(checked["flow"], core.ROOT)} if "flow" in checked else {}
                tasks = plan.delivery_tasks(dict(route_read, title=plan.title_of(delivery["item"])), k, flows, core.ROOT,
                                            plan.pack_skills(ctx["cfg"], core.ROOT), prefix=True)
                skills = plan.agent_skills(ctx["cfg"], core.ROOT)
                inside = {t["key"] for t in tasks}
                for t in tasks:
                    if not [d for d in t["depends_on"] if d in inside]:
                        t["depends_on"] = [task["key"]] + t["depends_on"]
                    plan.assign(t, skills, imported=(ctx["cfg"].get("imported_skills") or {}).get("skills", {}))
                ops_models.mark_no_limit(ctx, request, language_rules.with_language(tasks, request.get("language") or route_read.get("language")))
            except (flow_files.FlowError, plan.PlanError, ValueError) as e:
                why, tasks = f"no task can be planned from the route: {plan.why(e, core.place)}", None      # RUN-OUT-3: a mode prints it into a kept file
                refused = e.record() if isinstance(e, plan.NotRunnable) else None
    finish = call["finish"]
    if tasks is None:
        decision = _not_rerouted_decision(request, k, delivery, why, "" if refused else body, call["common"])   # never the router's words for it
        if refused:      # the approved title and sentence alone, which a phone says in its language: the technical `why` stays in the record
            decision["title"], decision["body"] = phrases.en("TITLE_CANNOT_YET"), phrases.en("BODY_KIND_NOT_YET")
            decision["payload"]["not_runnable"] = refused
        ending = "question" if read["kind"] == "question" else "unclassified"
    else:
        lines = [f"Delivery {k} ({delivery['item']}) was routed again after its brief ({briefs[0]}): {read['line']}.",
                 "Accept to add these tasks to request " + str(request["id"]) + ":", ""]
        lines += [f"- {t['key']}: {t['title']} ({t.get('skill') or 'step ' + t['step']}, agent {t['agent'] or 'none'})" for t in tasks]
        lines += [""] + ([plan.passes_line(tasks), ""] if plan.passes_line(tasks) else [])
        lines += [language_rules.payload_line({"tasks": tasks, "project_language": ops_language.project_of(ctx["cfg"])})]
        lines += ["", plan.no_limit_line(tasks)] if plan.no_limit_line(tasks) else []
        said = {"repair_rounds": 1} if plan.repairable(tasks) else {}      # #1449: this card says it, so its tasks may
        lines += ["", phrases.en("PLAN_REPAIR_ROUND")] if said else []
        decision = {"kind": "acceptance", "title": f"Accept the tasks of delivery {k}, routed after its brief",
                    "body": "\n".join(lines), "payload": {"what": "subtasks", "delivery": k, "brief": briefs[0],
                                                          "route": read["line"], "tasks": tasks, **said, **call["common"]}}
        ending = "done"
    done = core._stored(ctx, store.route_run_finish, call["out"]["run_id"], ending=ending, pending=decision, **finish)
    return {"delivery": k, "run_id": call["out"]["run_id"], "pending_id": done["pending_id"],
            "routed": tasks is not None and not done["cancelled"], "why": why}


def _not_rerouted_decision(request: dict, k: int, delivery: dict, why: str, reply: str, common: dict) -> dict:
    body = (f"Delivery {k} of request {request['id']} ({delivery['item']}) was not planned after its brief: {why}. "
            "Accepting records that you read this; start a new request for this delivery when you want it.")
    if reply:
        body += "\n\nThe router's reply, whole:\n\n" + reply
    return {"kind": "acceptance", "title": f"Delivery {k} was not routed after its brief",
            "body": body, "payload": {"what": "deliveries", "delivery": k, "why": why, **common}}


def _not_rerouted(ctx: dict, request: dict, k: int, delivery: dict, why: str, reply: str, run_id=None) -> dict:
    decision = _not_rerouted_decision(request, k, delivery, why, reply, {})
    opened = core._stored(ctx, ctx["store"].acceptance_open, task_id=request["id"], what="deliveries",
                     title=decision["title"], body=decision["body"], payload=decision["payload"])
    return {"delivery": k, "run_id": run_id, "pending_id": opened["pending_id"], "routed": False, "why": why}


def _backlog_subtasks(ctx: dict, task: dict) -> dict:
    """The product backlog's todo tasks as sub-tasks of the request, within the limits of its approved plan (read from
    that plan's payload and nowhere else): those inside are added at once (tasks_add), the others wait in one
    `acceptance` of kind subtasks. A task the request already has is not proposed again."""
    store, request_id = ctx["store"], task["parent_id"]
    approved = _approved_plan(ctx, request_id) or {}
    limits = approved.get("limits") or {}
    try:
        proposed = plan.backlog_tasks(os.path.join(ctx["cfg"]["project"], *plan.BACKLOG.split("/")), core.ROOT)
    except ValueError as e:
        return {"error": plan.why(e, core.place)}      # RUN-OUT-3: a PlanRefusal whole; a mode prints it into a kept file
    rows = [t for t in core._stored(ctx, store.tasks_list, request_id) if t["parent_id"] is not None]
    known = {t["key"] for t in rows if t.get("key")}
    planned = {t.get("key") for t in approved.get("tasks") or []}
    proposed = [p for p in proposed if p["key"] not in known]
    if not proposed:
        return {"created": [], "pending_id": None}
    language_rules.with_language(proposed, ops_language.of_plan(approved, core._stored(ctx, store.task_get, request_id), task))
    skills = plan.agent_skills(ctx["cfg"], core.ROOT)
    for p in proposed:
        try:
            p["agent"] = plan.agent_of(p["skill"], skills) if skills else None
        except ValueError:
            p["agent"] = None  # no agent owns it: it waits, and the person can run it by hand
    chosen = team_limit.subtasks(ctx, request_id, plan.subtasks(limits, len([t for t in rows if t.get("key") not in planned]), proposed, known))
    created = ops_waits.add_subtasks(ctx, request_id, chosen["create"])["tasks"] if chosen["create"] else []
    pending_id = None
    if chosen["ask"]:
        lines = [f"The product backlog proposes {len(chosen['ask'])} task(s) outside the approved plan's limits "
                 f"({limits.get('max_subtasks', 0)} sub-tasks of {', '.join(limits.get('subtask_skills') or []) or 'no skill'}):", ""]
        lines += [f"- {t['key']}: {t['title']}" + (f" (after {', '.join(t['depends_on'])})" if t["depends_on"] else "")
                  for t in chosen["ask"]]
        lines += ["", language_rules.payload_line({"tasks": chosen["ask"], "project_language": ops_language.project_of(ctx["cfg"])})]
        said = plan.no_limit_line(ops_models.mark_no_limit(ctx, {"id": request_id}, chosen["ask"]))
        lines += ["", said] if said else []
        pending_id = core._stored(ctx, store.acceptance_open, task_id=request_id, what="subtasks",
                             title=f"Accept {len(chosen['ask'])} sub-task(s) of request {request_id}",
                             body="\n".join(lines), payload={"tasks": chosen["ask"]})["pending_id"]
    return {"created": [t["id"] for t in created], "pending_id": pending_id}



# --- stage 6: the dispatcher's round (moved from runtime/ops.py by 44-C4b, no change of logic) ---------------------------------------


DISPATCH_BUDGET = 2700     # seconds after which a round starts no new run (the worker's limit is 240 minutes)


# A run that failed so: the next run of the round would fail the same way, so the round stops.
STOPPING_FAILURES = ("auth", "settings")


STOPPING_REASONS = ("container:", "config:")  # a LabError of these kinds, recorded as an internal failure



def _proven_on(ctx: dict, routed, task: dict, run) -> bool:
    """Whether the skill of a task is proven now on the model its run used (the proof of that model, read now); with no run
    (a review of a stand-in), on the model the task would run on."""
    try:
        return bool(routed(task["skill"], task, (run or {}).get("model")).get("proven"))
    except core.OpsError:
        return False


def _snapshot(ctx: dict, keys) -> dict:
    """What dispatcher.decide reads, from the store, the proof (proof.route through _route) and the runtime manifests:
    the tasks running (with the children started and not yet claimed), the slot holders, the ready tasks oldest first with
    the model each would run on and the code flag and footprint of their skill, the open reviews with their agent, whether
    the pair that ran is proven and whether the person's consent covers it, and mandatory flag, the tasks a child could not start lately (`refused`), the project's `max_running`, and each area
    agent's facts, a day's spend and its entry (_agents_of_the_day). A run of the router (its task is a request, so its
    agent is None) counts against the planning agent."""
    store, cfg = ctx["store"], ctx["cfg"]
    agents = cfg["area_agents"]
    tasks = ops_waits.current_tasks(ctx)  # the waits derived again first: a round decides from what is now
    by_id = {t["id"]: t for t in tasks}
    proofs = {}

    def routed(skill: str, task=None, requested=None) -> dict:
        slot = (skill, (task or {}).get("id"), requested)
        if slot not in proofs:
            try:
                meta = skill_meta.declared(imported.skill_dir(cfg, skill))
            except (skill_meta.SkillError, OSError, ValueError) as e:   # a moved or deleted imported folder holds its task, not the round
                raise core.OpsError(f"the skill {skill} cannot be read now: {e}", 1) from None
            proofs[slot] = ops_models.route(ctx, skill, meta, keys, task, requested)
        return proofs[slot]

    cache = {}
    parallel_part = ops_runs.parallel_state(ctx, tasks, cache)
    starting = parallel_part.pop("starting")  # started and not yet claimed: counted as running, not decided again
    out = {**parallel_part,
           "ready": [{**t, "code": ops_runs.task_facts(t, cache, cfg)[1], "footprint": ops_runs.task_facts(t, cache, cfg)[0]}
                     for t in tasks if t["state"] == "ready" and t["parent_id"] is not None and t["id"] not in starting],
           "reviews": [], "agents": ops_runs._agents_of_the_day(ctx, keys), "model": {}, "billing": {},
           "max_running": cfg["max_running"], "per_run_usd": cfg["raw"].get("max_cost_usd_per_run", ops_runs.PER_RUN_USD)}
    for item in core._stored(ctx, store.pending_list):
        task = by_id.get(item["task_id"])
        if item["kind"] != "review" or task is None or not task.get("skill"):
            continue
        runs = core._stored(ctx, store.task_runs_list, task["id"])
        run = runs[-1] if runs else None  # the run that opened this review
        proven, consent = ops_models.consent_for_review(ctx, run, agents.get(task.get("agent")),
                                                        _proven_on(ctx, routed, task, run))
        out["reviews"].append({"pending": item, "task": task, "agent": task.get("agent"), "proven": proven, "consent": consent,
                               "mandatory": plan.mandatory(task["skill"], core.ROOT)})
    _money(ctx, out, tasks, starting, routed)
    for task in out["ready"]:
        if task.get("agent") in agents and task.get("skill"):
            try:
                routing = routed(task["skill"], task)
            except ops_models.ModelRefused:
                out.setdefault("no_model", []).append(task["id"])
                continue
            except core.OpsError as e:  # a model the gate file does not list: the task is held, the round goes on
                out.setdefault("refused", {})[task["id"]] = str(e)
                continue
            out["model"][task["id"]], out["billing"][task["id"]] = routing["model"], routing["billing"]
    out["waits"] = ops_waits.waiting_for(ctx)  # a ready task with an open wait starts nowhere (dispatcher.decide)
    ops_steps.annotate(ctx, out)  # the brake of the step tasks, and which kinds the dispatcher may start (runtime/ops_steps.py)
    return out


def _money(ctx: dict, out: dict, tasks: list, starting: set, routed) -> None:
    """For the ready tasks of the requests with an amount (runtime/request_money.py): out["money"] holds those it holds now, with the word,
    and the person is asked when it ended; out["money_starts"] and out["money_requests"] are what request_money.trim reads of the others. A
    child started and not yet claimed takes its part of the money first."""
    accounts = {}
    for task in sorted(tasks, key=lambda t: (t["id"] not in starting, t["id"])):
        request_id = task["parent_id"]
        if request_id is None or not task.get("skill") or task["state"] != "ready":
            continue
        if request_id not in accounts:
            accounts[request_id] = request_money.account(ctx, request_id)
        found = accounts[request_id]
        if found is None:
            continue
        try:
            routing = routed(task["skill"], task)
            hold = request_money.hold_of(request_money.ceiling_of(ctx, task, routing)[0], task)
        except (core.OpsError, ops_models.ModelRefused, lab.LabError):      # the loop below holds it with its own reason
            continue
        money = out.setdefault("money_requests", {}).setdefault(request_id, {"left": found["left"], "busy": bool(found["running"])})
        if task["id"] in starting:
            money["left"] = 0.0 if hold is None else max(money["left"] - hold, 0.0)
            money["busy"] = True
            continue
        why = request_money.word(found, hold, routing)
        if why:
            out.setdefault("money", {})[task["id"]] = why
            if why == dispatcher.MONEY_ENDED and found["open"] is None:
                with core._claim_lock(ctx["cfg"]):
                    request_money.open_decision(ctx, request_id, [])
        else:
            out.setdefault("money_starts", {})[task["id"]] = {"request": request_id, "hold": hold}


def _mode_releases(ctx: dict, released: list, snapshot: dict, decided: dict, skip=None) -> list:
    """Apply the releases a decision lists, each as the mode of its agent (by "mode:<mode>"), with what a release starts
    (_after_release). A review skip(task) names is left for later (poll leaves the brief's release, which runs the
    router, to dispatch). After the releases, each request that has ended is asked about (_accept_what_modes_released).
    Returns [{"pending_id", "task_id", "by", ...}], with "acceptance" on the last release an acceptance opened now lists."""
    reviews = {r["pending"]["id"]: r for r in snapshot["reviews"]}
    agents = snapshot["agents"]
    out, refused = [], {}
    core._stored(ctx, ctx["store"].releases_mark)      # before any release: a request this round ends is asked about
    if skip is None:   # a round of dispatch first makes what the board kept, on the round's own connection
        out = _make_kept(ctx)
    kept = {r["pending_id"] for r in out}
    for pending_id in decided["release"]:
        if pending_id in kept:
            continue
        review = reviews[pending_id]
        if skip is not None and skip(review["task"]):
            continue
        by = "mode:" + autonomy.mode_of(agents[review["agent"]]["facts"])
        try:
            done = _release(ctx, pending_id, by=by)
        except core.OpsError as e:
            if e.code == 3:   # no key for the router: the review stays open, and the round goes on
                refused[str(pending_id)] = list(lab.credential_missing(lab.resolve_model(ops_models.router_route(ctx, core._keys())["model"])))
                why = "credential"
            elif (review["pending"].get("payload") or {}).get("held"):
                why = str(e)      # documents that wait and cannot be placed hold their own task, never the round (#1486)
            else:
                raise
            decided.setdefault("held", []).append({"task_id": review["task"]["id"], "pending_id": pending_id, "why": why})
            continue
        out.append({"pending_id": pending_id, "task_id": review["task"]["id"], "by": by,
                    **({"after": done["after"]} if done.get("after") else {})})
        released.append(pending_id)
    for acceptance, listed in _accept_what_modes_released(ctx, decided.setdefault("held", [])):
        found = [entry for entry in out if entry["pending_id"] in listed]
        if found:
            found[-1]["acceptance"] = acceptance
    for pending_id in decided.get("send_back") or []:      # a review that asked for changes: nothing is released (#1449)
        review = reviews[pending_id]
        by = "mode:" + autonomy.mode_of(agents[review["agent"]]["facts"])
        try:
            done = ops_send_back.send_back(ctx, pending_id, by=by)
        except core.OpsError as e:      # the card stays open and the round goes on: the next one tries again
            decided.setdefault("held", []).append({"task_id": review["task"]["id"], "pending_id": pending_id, "why": str(e)})
            continue
        out.append({"pending_id": pending_id, "task_id": review["task"]["id"], "by": by, "sent_back": done["repair_id"]})
    if skip is None:   # a round of dispatch: what it could not release replaces what the last one could not
        _record_refused(ctx, refused)
    return out


def _poll_releases(ctx: dict) -> list:
    """What `poll` releases: what each area agent's mode releases, the brief's release apart, which runs the router and
    is left to dispatch. With no area agent left nothing is released, and what a mode released before is still shown."""
    if not ctx["cfg"]["area_agents"]:
        _accept_what_modes_released(ctx, [])
        return []
    snapshot = _snapshot(ctx, core._keys())
    decided = dispatcher.decide(snapshot, autonomy.review_action, autonomy.may_start, parallel.admit)
    return _mode_releases(ctx, [], snapshot, decided, skip=lambda task: _brief_delivery(ctx, task) is not None)


def _make_kept(ctx: dict) -> list:
    """The releases that wait for a run of the router. An entry counts only while its review is open, so a cancel, an answer or a newer
    review drops it, and so does a move of its item (board.pull). A refusal, a missing router key among them (_release), releases
    nothing, the item says board.NOT_RELEASED and the entry is dropped; a busy router keeps it for the next call. Returns
    [{"pending_id", "task_id", "by", "after"}] of those made."""
    if not board.enabled(ctx["cfg"]):
        return []
    store = ctx["store"]
    made = []
    for item in core._stored(ctx, store.pending_list, "open"):
        note = board.release_note(item["id"])
        if item["kind"] != "review" or core._stored(ctx, store.cursor_peek, note) != board.RELEASE_WAITS:
            continue
        try:
            done = _release(ctx, item["id"], by="board")
        except core.RunBusy:
            continue
        except core.OpsError:
            core._stored(ctx, store.cursor_set, note, board.NOT_RELEASED)
            continue
        made.append({"pending_id": item["id"], "task_id": item["task_id"], "by": "board",
                     **({"after": done["after"]} if done.get("after") else {})})
    return made


def _record_refused(ctx: dict, refused: dict) -> None:
    """Keep {pending id: the missing variables} as the cursor RELEASE_REFUSED, written only when it differs: a write raises the store's
    change counter, and open pages reload."""
    value = json.dumps(refused, sort_keys=True, separators=(",", ":"))
    if value != (core._stored(ctx, ctx["store"].cursor_peek, core.RELEASE_REFUSED) or "{}"):
        core._stored(ctx, ctx["store"].cursor_set, core.RELEASE_REFUSED, value)


def _accept_what_modes_released(ctx: dict, held: list) -> list:
    """Ask the store, whatever ended the request: for every request that ended by itself, one acceptance of the
    deliveries a mode released in it that no acceptance of it lists (part 0, F.3). A mode's release, the person's
    release, a step's end and an executed effect all end a request, and each is seen here. A request whose acceptance
    is refused is added to `held` and the others go on. Returns [(the acceptance's pending id, [the ids it lists])]
    of those opened now."""
    core._stored(ctx, ctx["store"].releases_mark)
    made = []
    for request_id, released in core._stored(ctx, ctx["store"].unlisted_releases).items():
        try:
            acceptance = _deliveries_acceptance(ctx, request_id, released)
        except core.OpsError as e:
            held.append({"task_id": request_id, "why": str(e)})
            continue
        if acceptance is not None:
            made.append((acceptance, released))
    return made


def _deliveries_acceptance(ctx: dict, request_id: int, released: list):
    """One acceptance of kind deliveries on an ended request, listing the reviews `released` names; None when another
    process has listed one of them since they were read."""
    store = ctx["store"]
    tasks = {t["id"]: t for t in core._stored(ctx, store.tasks_list, request_id) if t["parent_id"] is not None}
    by_mode = [p for p in core._stored(ctx, store.pending_list, "resolved") if p["id"] in released]
    lines = [f"Request {request_id} is done, and an autonomy mode released these deliveries without you. Each stays a "
             "draft: read it, then accept (a note records what you think), or reject.", ""]
    lines += [f"- task {p['task_id']} ({tasks[p['task_id']]['skill']}): {tasks[p['task_id']]['title']}, released by "
              f"{p['resolved_by']}, pending decision {p['id']}" for p in by_mode]
    notes = [["DELIVERIES_WITHOUT_YOU", {}]]
    opened = core._stored(ctx, store.acceptance_open, task_id=request_id, what="deliveries",
                          title=f"Accept the deliveries of request {request_id}", body=refusal_note.noted(notes, "\n".join(lines)),
                          payload={"released": released, "notes": notes}, unlisted_only=True)
    return None if opened is None else opened["pending_id"]


def _stops_the_round(ran: dict):
    """The reason a round stops after this run, or None: a failure the next run would repeat."""
    failure = ran.get("failure") or {}
    if failure.get("kind") in STOPPING_FAILURES:
        return f"a run failed ({failure['kind']}): the next run would fail the same way"
    if failure.get("kind") == "internal" and str(failure.get("reason") or "").startswith(STOPPING_REASONS):
        return f"a run could not reach the container ({failure['reason'][:200]}): the next run would fail the same way"
    return None


def _configuration_moved(ctx: dict) -> bool:
    """Whether the configuration this round loaded is no longer the file or no longer the accepted one: the file's hash
    or the accepted hash differs from the one the round started with. The round then ends, so that a narrowing accepted
    in the middle of it (the page stopped an agent) stops the next start."""
    try:
        now = core._config_of(ctx["cfg"]["project"])
    except core.OpsError:
        return True
    accepted = core._stored(ctx, ctx["store"].cursor_get, project_config.ACCEPTED)
    return now["sha256"] != ctx["cfg"]["sha256"] or accepted != ctx["cfg"]["sha256"]


def _credential_stop(model: str | None = None):
    """(reason, why, missing) no run on the model can start from this process, or None: its credential is neither set
    nor found in the secret store (lab.credential_missing). The model is the default model (the first lab model) when none
    is named. The reason is `secret store` when this interpreter cannot read the store at all (the library is missing), else
    `credential`. Named with the interpreter, since a scheduled job's interpreter may not read the store (open point O1)."""
    try:
        model = lab.resolve_model(model)
    except lab.LabError:
        if lab.outside_entry(model) is None:      # a model the person added to the project has no entry in the gate file
            raise
    missing = lab.credential_missing(model)
    if not missing:
        return None
    reason = "credential" if dispatcher.store_readable() == "ok" else "secret store"
    locked = secret_state.unreadable_sentence(core.ROOT, names=missing) if reason == "credential" else ""   # a locked store is not a missing key (I3)
    return reason, (f"{locked}; the credential of {model} ({', '.join(missing)}) cannot be read" if locked else
                    f"the credential of {model} ({', '.join(missing)}) is neither set nor found in the secret store") + (
                    f" from {sys.executable} (Python {sys.version.split()[0]}): no run starts. See contracts/runtime.md, "
                    "\"The dispatcher's two jobs\""), list(missing)


def _image_stop():
    """("image", why) when the eval image is not on this machine although the lab runs in a container (a run would
    fail for it), else None. A machine the lab cannot look at (no container executor, no docker) says nothing."""
    seen = lab.image()
    if seen.get("problem"):
        return "image", f"the eval image cannot be looked up ({seen['problem']}): no run starts, and no task fails for it. See connections", []
    if seen.get("name") and not seen.get("digest"):
        return "image",f"the eval image {seen['name']} is not on this machine: no run starts, and no task fails for it. See connections", []
    return None



# --- the handlers' ticks of a round ---------------------------------------------------------------------------------


def _ticks(ctx: dict, project: str) -> dict:
    """The tick of every handler whose `dispatch` is true and whose agent is enabled; a failure is recorded, never
    raised."""
    out = {}
    agents = ctx["cfg"]["area_agents"]
    for name, entry in sorted((ctx["cfg"].get("handlers") or {}).items()):
        agent = agents.get(entry.get("agent")) or {}
        if not entry.get("dispatch") or not agent.get("enabled") or agent.get("mode") == "stopped":
            continue
        try:
            out[name] = ops_facade.function("handler_call")(project, name, "tick")
        except core.OpsError as e:
            out[name] = {"error": str(e), "code": e.code}
    return out



if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
