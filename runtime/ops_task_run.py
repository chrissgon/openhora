#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The start and the body of a task run, and the gate where a run's effect becomes a pending approval (44-C4a).

A sibling of runtime/ops.py, which re-exports the names under their own for the shells and the tests; no shell imports this file. The
names every module of the layer shares are read as `core.<name>` (runtime/ops_core.py). What a run takes in and gives back (`_budget`)
and the use it records (`_use_start`) are read as `ops_runs.<name>`, the routing of the run as `ops_models.route`, the stop request of a
run as `ops_cancel.<name>`. `ops_runs.run_task` and `ops_runs._start` reach `_run_body`, `_prepare_run`, `_run_start` and
`PREPARE_ERRORS` at call time, through `ops_runs._task_run_module()`, because this file imports `ops_runs` (the pieces of a run) and
`ops_runs` must not import it back.

A run starts in two parts. `PREPARE_ERRORS` names what can go wrong before a run has its row; `_prepare_run` is the slow part, made
before the claim lock (the skill's meta and manifest, the routing, the skill's identity, the person's standing instructions), and
`_run_start` is the part under the claim lock (the spend limit and the run row). `_run_body` is the run itself: the copy that enters
by limits L1 to L6, the lab, the return of what the run left under the write lock (limits L7, L8, L10, L12 of runtime/workcopy.py),
with the stop request read first under that lock (L41), the change set the run made (`_changeset_of`, `_code_state`: L9, L11), the
dependency sets, and the pending decision. The gate is principle 11: `_gate_payload` recovers the payload the skill showed
(`effects.recover_payload`, limit L16) and keeps it as `payload.md`, and `_effect_or_review` opens an `effect` whose `payload_sha256`
is the hash of the effect document `effect.json` it wrote (limits L15 and L16), or a `review` with its reason; a run executes
nothing and changes nothing outside its copy. Approving an effect and executing it stay in runtime/ops.py (`approve`,
`_approve_effect`, `_execute_effect`): they read the hash this file stores and are not moved.

These bodies moved from runtime/ops.py with no change of logic; the one line that differs is the route of `_prepare_run`, which
calls `ops_models.route` where ops.py called its `_route`, the same call.

Standard library only. Runs on Python 3.9: python3 runtime/ops_task_run.py --help
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import traceback

import ops_core as core
import ops_cancel
import ops_instructions
import ops_language
import ops_models
import ops_reply
import ops_runs
import ops_send_back
import ops_sources
import autonomy
import brand_texts
import changeset
import costs
import deps as deps_sets  # the name ops.py gives it: its operation `deps` would hide the module; the bodies read it so
import documents
import drop
import earlier_answers  # noqa: E402  (what an earlier step of the request said)
import hidden_text  # noqa: E402  (a path as a person reads it)
import effects
import held_documents
import endings
import imported
import lab
import manifest
import operations
import other_models
import path_rule
import phrases
import plan
import prices as price_table
import refusal_note
import request_money
import review_open
import skill_meta
import small_text  # noqa: E402  (S6: text too small on a post's image, told on the card)
import sources
import workcopy


# --- a file read as text (the same lines as the _read of ops.py and ops_config.py; 44-C4a) ---------------------------------------


def _read(path: str):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


# --- the start and the body of a run (moved from runtime/ops.py by 44-C4a, no change of logic) -----------------------------------


MANDATORY_LINE = ("This delivery is a mandatory milestone: the next task accepts it only with your approval written in "
                  "the document. Write it there, then release.")


# What can go wrong before a run has its row: a skill the runtime knows nothing of, a lab that refuses, a store that does.
PREPARE_ERRORS = (skill_meta.SkillError, manifest.ManifestError, lab.LabError, core.OpsError, OSError, KeyError)


def start_note(failure: Exception) -> str:
    """The note of a task whose run could not start: the reason the platform words itself; an error nobody expected gives its type and place, never its message."""
    if isinstance(failure, (skill_meta.SkillError, manifest.ManifestError, lab.LabError, core.OpsError)):
        return f"the run could not start: {failure}"
    return refusal_note.unexpected(core.place(failure))


def _owner_of(root: str):
    """owner_of(path) for runtime/imported.py: the workbench skill that owns an artifact (a declared output, the artifact contract's
    one owner, placeholders read as wildcards, in either direction), or None."""
    facts = plan.skill_facts(root)

    def owner(path: str):
        for name, found in sorted(facts.items()):
            if any(plan.same_artifact(path, theirs) or plan.same_artifact(theirs, path) for theirs in found["outputs"]):
                return name
        return None
    return owner


def _said(item: dict) -> str:
    """What the step itself said on a card: the body without the sentences code put before it and without the list of
    changed files code put after it."""
    body, payload = refusal_note.unnoted(item) or item.get("title") or "", item.get("payload") or {}      # no body: the title says it
    if "changeset" not in payload:
        return body
    for head in ("\n\nChange set: ", "\n\nThe change set could not be computed: "):
        if head in body:
            return body[:body.rindex(head)]
    return body


def _report_of(ctx: dict, task: dict, current, commit: str) -> str:
    """The reply of the step of this request that made the change `current` over `commit`, the project's commit now, or "": the newest
    decision whose set has the same hash and was made over the same commit. The hash covers the files alone, so the same set over another
    commit is another result, and a report of it says nothing of this one; nor does one whose commit cannot be read."""
    store, found = ctx["store"], []
    for row in core._stored(ctx, store.tasks_list, task["parent_id"]):
        if row["id"] == task["id"] or row["state"] != "done":
            continue
        found += [p for p in core._stored(ctx, store.pending_list, "resolved", row["id"])
                  if p["kind"] == "review" and ((p.get("payload") or {}).get("changeset") or {}).get("sha256") == (current or {}).get("sha256")]
    for item in sorted(found if current else [], key=lambda p: p["id"], reverse=True):
        try:
            made = changeset.load(item["payload"].get("run_dir") or "")
        except (changeset.ChangesetError, OSError):
            made = None
        if made and made.get("sha256") == current["sha256"] and commit and made.get("project_commit") == commit:
            return _said(item)
    return ""


def _earlier_answers(ctx: dict, task: dict, web: bool) -> list:
    """What the person answered on the request and on its other tasks, oldest first: [{"said", "answer"}] for
    ops_runs.task_prompt. Only a question or a review answered by the person, never the answer of a reply stop, never of a
    cancelled task. `said` is the
    task's title instead of the step's text when this run has the web (limit L3) or that task was fed by the numbers."""
    store, found = ctx["store"], []
    for row in core._stored(ctx, store.tasks_list, task["parent_id"]):
        if row["id"] == task["id"] or row["state"] == "cancelled":
            continue
        items = [p for p in core._stored(ctx, store.pending_list, "resolved", row["id"])
                 if p["kind"] in ("question", "review") and p["resolution"] == "answered" and p["resolved_by"] == "user"
                 and (p.get("payload") or {}).get("reply") is not True and not brand_texts.texts_only(p)]
        if items:
            title = web or ops_reply.handed(ctx, row) is not None
            found += [(p["resolved_at"] or "", p["id"], {"said": row["title"] if title else _said(p), "answer": p["answer"] or ""}) for p in items]
    return [entry for _at, _id, entry in sorted(found, key=lambda f: f[:2])]


def _prepare_run(ctx: dict, task: dict, requested, keys) -> dict:
    """The slow part of a run's start, made before the claim lock: the skill's meta and manifest (a skill the runtime knows
    nothing of does not run), the routing (ops_models.route with the keys core._keys found, which the caller read from the
    secret store) and the skill's identity. A model with no key is a refusal: the run does not start."""
    skill = task["skill"]
    cfg = ctx["cfg"]
    listed = imported.entry(cfg, skill)    # a skill from outside (package I2): read from its folder, and run only when nothing refuses it
    folder = imported.skill_dir(cfg, skill)
    meta = skill_meta.declared(folder)
    known = None if listed else manifest.load(core.ROOT, skill)
    routing = ops_models.route(ctx, skill, meta, keys, task, requested)
    if routing["key_missing"]:
        raise core.OpsError(f"no key was found for {routing['model']}: {keys[routing['model']]['reason']}", 3)
    if listed:   # every condition that fails is said, before the manifest is read as the run's own (a manifest that is not whole is one of them)
        refused, facts = imported.check(cfg, skill, routing["model"], folder, owner_of=_owner_of(core.ROOT))
        if refused:
            raise core.OpsError(imported.PREFIX.format(name=skill) + "; ".join(refused), 1)
        # One hash decides: the one the checks were computed on. The folder is read again, and a difference is a refusal, never a new
        # hash to run under; the copy made at the start is compared with this identity (the content, and the manifest the hash leaves out).
        now = lab.folder_identity(folder)
        if (now["content_sha256"], now["manifest_sha256"]) != (facts["content_sha256"], facts["manifest_sha256"]):
            raise core.OpsError(imported.PREFIX.format(name=skill) + "the folder changed while its checks were made: nothing ran", 1)
        known = manifest.load_dir(folder)
        identity = {"version": facts["version"], "content_sha256": facts["content_sha256"], "manifest_sha256": facts["manifest_sha256"]}
    else:
        identity = lab.skill_identity(skill)
    return {"requested": requested, "meta": meta, "known": known, "keys": keys, "routing": routing, "identity": identity,
            "imported": folder if listed else None,
            "instructions": ops_instructions.guard(ctx, task)}   # the person's standing instructions, read once; a file that fails a check stops the run


def _gone(routing: dict, result: dict):
    """The sentence of a run whose model the provider does not offer to the account (a model the person added; the tool's own words for it are
    its adapter's data), else None."""
    if routing.get("other") is not None and result["failure"]["kind"] == "adapter" and other_models.gone(core.ROOT, routing["adapter"], result["response"]):
        return phrases.en("MODEL_GONE")
    return None


def _untested_work(ctx: dict, task: dict) -> bool:
    """Whether what a gate's card sends holds work of a model a person added: a completed run of an earlier task of the request, on a model the
    gate file does not list, that changed the change set or left a document waiting for the yes. It counts when what the run wrote is part of
    what is sent. A review that wrote its own file alone did not do the work, also where that file enters the change set. A run whose folder is gone counts: nothing says any more what it left."""
    for t in core._stored(ctx, ctx["store"].tasks_list, task["parent_id"]):
        if t["parent_id"] is None or t["state"] == "cancelled":
            continue
        for run in core._stored(ctx, ctx["store"].task_runs_list, t["id"]):
            if run["status"] != "ok" or not other_models.takes(core.ROOT, run["model"]) or lab.outside_entry(run["model"]) is None:
                continue
            folder = run["run_dir"]
            if t.get("skill") == autonomy.REVIEW_SKILL and ops_send_back.only_reviewed(ctx, t, _request_run_dirs(ctx, task["parent_id"]), held_documents):
                continue
            if not folder or not os.path.isdir(folder) or os.path.isfile(os.path.join(folder, changeset.FOLDER, changeset.JSON_FILE)) \
                    or os.path.lexists(os.path.join(folder, held_documents.FOLDER, held_documents.LIST)):
                return True
    return False


def _run_start(ctx: dict, task: dict, prepared: dict) -> dict:
    """The run's start, under the claim lock: its spend limit (before the run's own row: its reservation is not in the
    day's spend yet) and the run row. Returns what _run_body takes."""
    routing, identity = prepared["routing"], prepared["identity"]
    budget = ops_runs._budget(ctx, task.get("agent"), routing, prepared["keys"])
    money = _money_of(ctx, task, prepared, budget)
    run_id = core._stored(ctx, ctx["store"].task_run_start, task["id"], skill=task["skill"], model=routing["model"],
                          adapter=routing["adapter"], skill_version=identity["version"],
                          skill_sha256=identity["content_sha256"], web=routing["web"],
                          billing=routing["billing"] or "unknown", autonomy=routing["autonomy"])["run_id"]
    if money is not None:
        request_money.record(ctx, run_id, money)
    return {**prepared, "task": task, "budget": budget, "run_id": run_id, "money": money}


def _money_of(ctx: dict, task: dict, prepared: dict, budget):
    """What the amount of the task's request gives this run (runtime/request_money.py), or None for a request with none. Under the claim
    lock, before the run's own row: {"left", "given" (the limit of the run), "hold" (what it may spend, or None), "usual" (its limit without
    the request's, or None)}."""
    found = request_money.account(ctx, task["parent_id"])
    if found is None:
        return None
    routing = prepared["routing"]      # an unknown price never gets here: the claim lock holds it first (runtime/request_money.py gate)
    ceiling = request_money.ceiling_of(ctx, task, routing, prepared["requested"])[0]
    usual = ops_runs.task_limits(task, budget, ceiling)["max_cost"]
    given = request_money.given_of(usual, found["left"])
    if given <= 0:
        raise core.OpsError("the money of this request ran out", 1)
    return {"left": found["left"], "given": given, "hold": request_money.hold_of(ceiling, task), "usual": usual}


def _run_body(ctx: dict, started: dict) -> dict:
    """The run itself, after its row was opened (_run_start): the copy, the lab, the return of what the run left, the
    pending decision. The return into the project's files is made under the write lock."""
    cfg, store, task = ctx["cfg"], ctx["store"], started["task"]
    skill, meta, known, keys = task["skill"], started["meta"], started["known"], started["keys"]
    routing, budget, run_id = started["routing"], started["budget"], started["run_id"]
    # the task's own cost and time limits (R24) beside the run's budget and the ceiling of the model (#1590)
    other = routing.get("other")      # the settings of a model the person added to the project
    ceiling, zero = request_money.ceiling_of(ctx, task, routing, started["requested"])
    free = zero is not None      # the person wrote 0 for this model: no amount of its own stops the run; the budget of a paid key does
    limits = ops_runs.task_limits(task, budget, ceiling, cfg["raw"].get("max_cost_usd_per_run", ops_runs.PER_RUN_USD))
    money = started.get("money")      # the request's amount, only when it was approved by a limit
    capped = money is not None and (limits["max_cost"] is None or money["given"] < limits["max_cost"])      # below its usual limit
    if capped:
        limits = {**limits, "max_cost": money["given"], "cost_named": None, "day": False}
    dest = os.path.join(cfg["data_dir"], core.RUNS_DIR, str(run_id))
    out = {"ran": task["id"], "skill": skill, "run_id": run_id, "run_dir": dest, "status": "failed", "ending": None,
           "failure": None, "task_state": "failed", "pending_id": None, "returned": [], "kept": [], "left_out": [],
           "entered": None, "state": None, "routing": routing, "use": None}

    def fail(kind: str, reason: str, attempts: int = 0, digest=None, redactions=None, reported=None) -> dict:
        done = core._stored(ctx, store.task_run_finish, run_id, status="failed", failure=kind, task_state="failed",
                attempts=attempts, image_digest=digest, run_dir=dest, error=ops_runs._note(reason), task_note=ops_runs._note(reason),
                redactions=redactions, **ops_runs._reported_usage(reported, routing))
        out["failure"] = None if ops_cancel.cancelled_run(out, done) else {"kind": kind, "reason": ops_runs._note(reason)}   # a stopped run is cancelled whatever it found (R18)
        return out

    # No use is recorded for an imported skill: scripts/evidence.py records the uses of the workbench's skills (decision I2).
    out["use"] = None if started.get("imported") else ops_runs._use_start(ctx, run_id, skill, routing, instructions=bool(started["instructions"]), quiet=bool(started.get("child")))  # one use per run, also for a run made after an answer
    # Outside the run folder: the facade sets aside whatever it finds there.
    prepared_dir = os.path.join(cfg["data_dir"], core.PREPARED_DIR, str(run_id))
    skill_copy, copy = None, None
    try:
        if started.get("imported"):   # the copy is what runs, and its hash must be the hash the checks saw (limits of package I2)
            skill_copy = os.path.join(cfg["data_dir"], core.PREPARED_DIR, f"{run_id}-skill")
            copy = lab.copy_imported(started["imported"], os.path.join(skill_copy, skill))
            made = lab.folder_identity(copy)
            if (made["content_sha256"], made["manifest_sha256"]) != (started["identity"]["content_sha256"], started["identity"]["manifest_sha256"]):
                return fail("internal", "the imported skill changed after its checks: nothing ran")
        handed = drop.files(cfg["project"], task["id"])
        refused = []
        if handed and routing["web"] and not drop.WEB_TASK_TAKES_DROP:
            refused = [{"path": rel, "reason": drop.WEB_REFUSAL} for _source, rel in handed]
            handed = []
        reply = ops_reply.handed(ctx, task)   # PB24: the answer of a reply stop this task depends on
        try:   # decision D29: the newest version of each source the plan chose, as of this start; the rows say which
            sourced = ops_sources.copies_for(ctx, task if reply is None else {**task, "sources": list(dict.fromkeys([*(task.get("sources") or []), *reply["sources"]]))}, prepared_dir, started.get("unattended", True))
        except ops_sources.SourcesRefused as e:
            return fail("internal", str(e))
        # Read before the files are listed: a commit made in between is never taken for the one the copy was made from.
        listed_at = _head(cfg["project"]) if ops_runs.code_task(meta) else None
        rules = None      # the project's ignore rules as they were before the run
        if listed_at:
            try:
                rules = changeset.rules_of(cfg["project"])
            except (changeset.ChangesetError, OSError, subprocess.SubprocessError) as e:
                return fail("internal", f"the project's ignore rules could not be read: {type(e).__name__}")
        try:
            entered = workcopy.entering(cfg["project"], meta, web=routing["web"], cfg=cfg,
                                        settings_names=lab.settings_names(), prepared_dir=prepared_dir, handed=handed,
                                        sourced=sourced["files"])
        except workcopy.CopyError as e:
            return fail("internal", f"the copy could not be built: {e}")
        answered = [p for p in core._stored(ctx, store.pending_list, "resolved", task["id"]) if p["resolution"] == "answered"]
        texts = brand_texts.answers(task, entered, prepared_dir, answered)
        brand_texts.without(ctx, task, entered, prepared_dir)
        ops_sources.record_copies(ctx, run_id, task, sourced["records"])   # only the copies the run received (entering() took them all)
        if sourced["records"]:   # a task with no source returns what it always returned
            out["sources"] = [{k: r[k] for k in ("source", "version", "sha256")} for r in sourced["records"]]
        files, base, out["left_out"] = entered["files"], entered["base"], entered["left_out"] + refused
        entered_rels = {rel for _source, rel in files}
        out["entered"] = {"kind": entered["kind"], "agents_md": entered["agents_md"], "files": len(files)}
        base_state = _read(os.path.join(cfg["project"], *path_rule.STATE.split("/")))
        request = core._stored(ctx, store.task_get, task["parent_id"])
        request_text = request["text"] if reply is None else reply["text"]
        earlier = [r for r in core._stored(ctx, store.task_runs_list, task["id"]) if r["id"] != run_id]
        given = [] if reply is not None else _earlier_answers(ctx, task, routing["web"])      # a run fed by the numbers gets none
        edited = [rel for rel in documents.imported_since(cfg, earlier[-1]["started_at"] if earlier else None)
                  if rel in entered_rels and skill_meta.matches(meta["inputs"], rel)]
        code, gate = None, known.get("gate")
        if entered.get("tracked") and ops_runs.code_task(meta):
            code = _code_state(ctx, task, resume=not gate, closed=_effect_kind(gate, meta["requires"]) is not None)
            if code.get("refused"):
                return fail("internal", code["refused"])
            code["rules"], code["gate"] = rules, bool(gate)
            if code["project_commit"] != listed_at:
                return fail("internal", "the project moved to another commit while the run was being prepared: run the task again")
        current = (code or {}).get("current")
        waited, carried = [], []      # the texts an earlier try left waiting for the yes, where the project still is as that try found it (#1486)
        if ops_runs.code_task(meta):
            try:
                waited = _waiting_of(earlier)
                carried = [e for e in waited if entered["base"].get(e["path"]) == e["before"]]
            except held_documents.HeldError as e:
                return fail("internal", str(e))
        # what an earlier try of this work holds that the copy does not: what was named before, and the last refused try
        absent = {}
        if code is not None:
            absent = changeset.missing(code.get("carried", []), code.get("tried"), current, entered["base"])
            code["absent"] = absent
        # the module of the gate's effect kind; None when the word or the skill names none
        kind = _effect_kind(gate, meta["requires"])
        if kind is not None:
            refused = kind.refusal(cfg, current)
            if refused:
                return fail("internal", refused)
            code["closed"] = meta["outputs"] + meta["updates"]      # what this step may still write: the change itself is closed
        note = getattr(kind, "prompt_note", None)      # what the platform will do, said by the gate's kind
        withheld = entered["withheld"] if ops_runs.code_task(meta) else {"tracked": [], "untracked": []}      # the names, never the content
        told = ["\n".join(lines) for lines in (changeset.protected_note(cfg, entered["tracked"], skill == autonomy.REVIEW_SKILL) if ops_runs.code_task(meta) else [], refusal_note.withheld_lines(withheld), *((note(cfg, current), earlier_answers.checked(_report_of(ctx, task, current, (code or {}).get("project_commit")))) if note else ())) if lines]
        asks_left = _asks_left(task, meta, gate)      # #1589
        task_text = "\n\n".join(x for x in (task["text"], ops_send_back.second_look(ctx, task)) if x)      # #1449
        prompt = ops_runs.task_prompt(request_text, task_text, [p for p in answered if not brand_texts.texts_only(p)],
                             handed=[rel for _source, rel in handed if rel in entered_rels] + texts, edited=edited,
                             sourced=[line for line in sourced["lines"] if not line.startswith("- ") or any(f"- {rel} " in line for rel in entered_rels)],
                             instructions=started["instructions"], language_line=ops_language.run_line(cfg, task),
                             unseen=entered["undeclared"],
                             start=current, tried=(code or {}).get("tried"), absent=absent,
                             earlier=given, platform=["\n\n".join(told)] if told else (),
                             closing=endings.LEFT_ASK if asks_left else "")
        try:
            installed = _dependencies(cfg, entered, read=_reader(cfg, current))
        except deps_sets.DepsError as e:
            return fail("internal", f"dependencies: {e.reason}")

        def prepare(copy, root):
            if kind is not None:
                # T23: a skill runs only up to its gate; a runtime mode in the skills with an external effect replaces this
                kind.prepare(current, copy, root, cfg, task, request["title"])
            elif current is not None:
                changeset.apply(current, copy)  # the earlier work of the request, as an uncommitted change
            held_documents.into_copy(carried, copy)
            for r in installed:
                deps_sets.place(r, copy)

        finish = (lambda copy, _root: [deps_sets.remove(copy, r["produces"]) for r in installed]) if installed else None
        if current is None and not installed and not gate and not carried:
            prepare = None
        total = {}      # the cost limit is for every start of the run together (R24, #1590), whoever set it
        if limits["max_cost"] is not None:
            price = price_table.price_of(ops_models.price_table(ctx)[0], lab.names_of(routing["model"])) or other_models.price_entry(other)
            total["cost_of"] = lambda folder: costs.attempt_cost(folder, price)
        with lab.session(), ops_runs._key_in_environment(routing, keys):
            if money is not None:
                request_money.sent(ctx, run_id)
            start = lambda words: lab.run_skill(skill, words, files, dest, web=routing["web"], model=routing["model"],
                                   prepare=prepare, finish=finish, tmp_in_run=bool(gate),
                                   max_cost=limits["max_cost"], skill_dir=copy, **total, **({} if other is None and not free else {"other": zero if other is None else other}),
                                   **({"no_limit": True} if free and limits["max_cost"] is None else {}),
                                   **({} if limits["timeout"] is None else {"timeout": limits["timeout"]}))
            result = start(prompt)
            # The copy is removed below, so what it says of the skill's endings is read now: an imported skill's manifest is its own.
            ending_facts = manifest.ending_facts(core.ROOT, skill, skill_dir=copy) if copy else None
            if kind is not None and result["status"] == "ok":
                ended = _ending(result, meta, skill, [rel for rel, _size in _tmp_files(result.get("tmp"))], facts=ending_facts)[0]
                result = _to_the_gate(ctx, task, meta, kind, result, ended, lambda more: start(f"{prompt}\n\n{more}"),
                                              set(entered["tracked"]) | {f["path"] for f in current["files"]}, bool(answered))
    except lab.LabError as e:
        return fail("internal", f"{e.kind}: {e.reason}", getattr(e, "attempts", 0))  # attempts: how many began (A-57)
    except (core.OpsError, manifest.ManifestError) as e:      # a refusal the platform words itself: the record keeps it
        if not started.get("child"):
            traceback.print_exc()
        return fail("internal", str(e), getattr(e, "attempts", 0))
    except Exception as e:  # the task never stays `running`: the error is recorded, then shown
        if started.get("child"):      # its stderr is a file kept for days: no message (RUN-OUT)
            print(f"internal error: {core.place(e)}", file=sys.stderr)
        else:
            traceback.print_exc()
        return fail("internal", refusal_note.unexpected(core.place(e)), getattr(e, "attempts", 0))
    finally:
        shutil.rmtree(prepared_dir, ignore_errors=True)
        if skill_copy:
            shutil.rmtree(skill_copy, ignore_errors=True)
    counts, timing = result["counts"], result["timing"]
    if result["status"] != "ok":
        failure = result["failure"]
        def failed(reason):
            return fail(failure["kind"], reason, counts["attempts"], result["image_digest"], ops_runs._count(counts.get("redactions")), result.get("reported"))
        usual = ops_runs.limit_reached(limits, result) or _gone(routing, result) or failure["reason"]
        if money is None:
            return failed(usual)
        with core._claim_lock(cfg):      # no run of the request starts between the end of this one and the question to the person
            if not request_money.ran_out(ctx, task["parent_id"], run_id, money, capped, result):
                return failed(usual)
            done = failed(phrases.en("REQUEST_MONEY_STOPPED"))
            if done["failure"] is not None:      # None: the person cancelled meanwhile
                request_money.open_decision(ctx, task["parent_id"], [task["id"]])
            return done
    left = result["changes"]["created"] + result["changes"]["modified"]
    bound = manifest.bound_among(known, left)
    made = _changeset_of(ctx, task, run_id, dest, result, entered, code, bound) if code is not None else None
    with core._write_lock(cfg, wait=None):  # held from the check of the stop request to the finish: the stop request is written under it (L41)
        if ops_cancel.stop_requested(ctx, task["id"]):   # a stopped run returns nothing
            return fail("stopped", "stopped before it returned anything", counts["attempts"], result["image_digest"], ops_runs._count(counts.get("redactions")), lab.reported_usage(dest))
        record, waiting = [], []
        # a code run never writes over a text its request did not write (#1486): any record counts; with none, the text waits
        mine = {path: {r[3] for r in records} for path, records in _records(ctx, task["parent_id"]).items()} if ops_runs.code_task(meta) else None
        returned, kept, state_report = workcopy.returning(cfg["project"], result, base, base_state, skill, bound=bound,
                                                           versioned=(made or {}).get("versioned", ()),
                                                           tracked=entered.get("tracked") or () if code is None else (),
                                                           cfg=cfg, withheld=((made or {}).get("summary") or {}).get("error"),
                                                           held=(made or {}).get("held", ()), linkless=code is not None,
                                                           record=record, mine=mine, waiting=waiting)
        _record_returned(dest, run_id, task["id"], record)
        # what an earlier try left waiting and this run did not touch is in the copy as it was: it still waits
        touched = set() if ((made or {}).get("summary") or {}).get("error") else set(left) | set(result["changes"]["deleted"])
        unread_set = "error" in ((made or {}).get("summary") or {})
        gate_run = known.get("gate")      # a gate's card names what it carried in its own document; what it did not carry is said as in any run
        gone, unsaid = [], []      # what waited, was not written again and can no longer go in; what no card of this run says
        for e in waited:
            if e["path"] in touched:
                continue
            excluded = unread_set or (gate_run and e in carried)      # an unread change set holds by itself
            why = None if excluded else held_documents.unplaceable(cfg, e)
            there = why is None and _project_bytes(cfg["project"], e["path"]) == e["data"]      # the project has the waiting text
            if why is None and not there and e not in carried and not excluded:
                why = workcopy.CHANGED_KEPT      # it can go in again, but the run did not start from it: it is not waiting
            if why:
                kept.append({"path": e["path"], "class": e["class"], "reason": why})
                gone.append(e["path"])
            elif e in carried and (excluded or not there):
                waiting.append(e)
            elif unread_set and not there:
                unsaid.append(e)
        not_placed = [] if unread_set else _not_placed(cfg["project"], result["cwd"], meta, kept, {e["path"] for e in waited}, gone)
        waiting.sort(key=lambda e: e["path"])
        gate_files = _tmp_files(result.get("tmp"))
        ending, why = _ending(result, meta, skill, [rel for rel, _size in gate_files], facts=ending_facts, asks_left=asks_left)
        if ending in ("question", "blocked"):      # their cards say nothing of a lost text: the next try must
            unsaid += [e for e in waited if e["path"] in not_placed and e not in waiting and e not in unsaid]
        documents_list = held_documents.listed(cfg["project"], waiting, refusal_note.LISTED_MAX)      # before anything is placed
        if waiting or unsaid:
            try:
                held_documents.keep(dest, waiting, unsaid)
            except OSError as e:      # never done with a lost text
                return fail("internal", f"the new version of the documents could not be kept: {e.strerror}", counts["attempts"],
                            result["image_digest"], ops_runs._count(counts.get("redactions")), lab.reported_usage(dest))
        gate_found = _gate_payload(result, dest, gate_files, kind) if known.get("gate") else None
        said, left = endings.left_undone(result["response"]) if asks_left else (result["response"], None)
        # the fixed line stays on the card only where it tells the person what is missing, and then it ends the reply
        text, left_line = endings.shown(result["response"]) if asks_left else (result["response"], "")
        body, masked = workcopy.masked_reply(said if said.strip() and ending == "question" else text)
        left_line = workcopy.masked_reply(left_line)[0]
        if state_report is not None:
            out["state"] = {"accepted": len(state_report["accepted"]), "rejected": state_report["rejected"]}
        number = lambda key, kind: timing.get(key) if isinstance(timing.get(key), kind) and not isinstance(timing.get(key), bool) else None
        # Only a metered run has a cost that is billed, whatever the model; a subscription or free run keeps none (costs.py recomputes it).
        every = ops_runs._reported_usage(lab.reported_usage(dest), routing)  # the usage of every attempt, the retried ones too (R4-C7b)
        finish = dict(status="ok", ending=ending, attempts=counts["attempts"],
                      cost_usd=every.get("cost_usd", number("cost_usd", (int, float)) if routing["billing"] == "metered" else None),
                      tokens=every.get("tokens", number("total_tokens", int)), duration_ms=number("duration_ms", int),
                      skill_loaded=ops_runs._skill_loaded(timing, skill),
                      image_digest=result["image_digest"], run_dir=dest, redactions=ops_runs._count(counts.get("redactions")))
        no_voice = brand_texts.note(skill, ending, _written_texts(result, meta)[0], cfg["project"], body, answered)
        if ending == "blocked" and no_voice is None:
            # The skill stopped on a missing input that another skill writes: the task is blocked, with no pending
            # decision; the note is the first sentence of the masked reply that names the missing input (else its start),
            # and `retry` makes the task ready again.
            sentence = endings.missing_input_line(body, ending_facts or manifest.ending_facts(core.ROOT, skill))
            done = core._stored(ctx, store.task_run_finish, run_id, task_state="blocked", task_note=ops_runs._note(sentence or body), **finish)
            out.update(status="ok", ending=ending, task_state="blocked", pending_id=None, returned=returned, kept=kept)
            return out
        unread = "error" in ((made or {}).get("summary") or {})      # nothing came back: that note alone says what to do
        started = (code or {}).get("current")      # the work began on an older commit of the project
        moved = bool(started) and started.get("project_commit") != code["project_commit"] and not unread
        verdict, notes, heading = None, [], None      # a review that does not approve says so on top of its card (autonomy.review_action holds it)
        if skill == autonomy.REVIEW_SKILL and ending not in ("question", "gate"):
            verdict = endings.review_verdict(_written_texts(result, meta)[1])
            if verdict not in autonomy.PASSING and not unread:      # its sentence offers a release, which is refused
                notes = [["REVIEW_ASKS_CHANGES" if verdict == "request changes" else "REVIEW_NOT_READ", {}]]
                heading = phrases.en("TITLE_REVIEW_CHANGES" if verdict == "request changes" else "TITLE_REVIEW_NOT_CLEAR")
        back, review_files = None, []      # #1449: whether this review's work may be sent back to be repaired
        if skill == autonomy.REVIEW_SKILL and ending not in ("question", "gate") and verdict not in autonomy.PASSING and not unread \
                and made is not None and not changeset.held_back(made["summary"]):
            review_files, written = _written_texts(result, meta)
            current = (code or {}).get("current")
            try:      # this run's work, and that of each earlier run of this review
                earlier = changeset.of_task(_request_run_dirs(ctx, task["parent_id"]), task["id"]) if task["parent_id"] else []
                touched = ops_send_back.changed(meta["outputs"], [(made, current), *earlier])
            except changeset.ChangesetError:      # an older run's folder is gone: not known, so only the person sends it back
                touched = None
            back = ops_send_back.offered(ctx, task, verdict, written, touched, current)
            # A card that waits for the person whatever the mode (runtime/autonomy.py review_action) promises no round.
            kept_anyway = ending != "done" or made["summary"].get("left_out") or not_placed or known.get("mandatory_milestone")
            if back == "unclear":      # only the line is missing: say so, unless something else holds the card as well
                back = "person"
                if not kept_anyway:
                    notes.append(["REVIEW_NO_LINE", {}])
            elif back == "auto" and kept_anyway:
                back = "person"
            if back == "auto":
                notes = [["REVIEW_ASKS_CHANGES_AUTO", {}]]
            if back:
                notes.append([ops_send_back.MAY_GO_BACK, {}])
        # #1589: why a code step waits, by its fixed line alone, whatever the ending. Never where a release is refused: both sentences offer one.
        if asks_left and ending not in ("question", "gate") and left != endings.NOTHING_LEFT and not changeset.held_back((made or {}).get("summary")):
            may_pass = ending == "draft_with_questions" and bool(task.get("draft_passes"))      # whether it stops the work is the mode's to say
            notes.append(["STEP_DID_NOT_SAY" if left is None else "STEP_LEFT_A_PART_MAY_PASS" if may_pass else "STEP_LEFT_A_PART", {}])
        if unread:      # the card says so and asks for an answer
            notes.append(["RUN_WORK_NOT_READ", {}])
        if no_voice:
            notes.append([no_voice, {}])
            why = f"{why}; no voice was written, the reply is {'hidden' if no_voice == brand_texts.ASK else 'shown'}"
            body = "" if no_voice == brand_texts.ASK else body
        summary = (made or {}).get("summary") or {}
        if kind is not None and ending != "gate" and not changeset.held_back(summary):      # such a set has its own reason on the card; at the gate, _effect_or_review says why
            notes.append(["STEP_PR_ASKS" if ending == "question" else "STEP_PR_NOT_READY", {}])
        if summary.get("can_go_without"):      # never on a task with a gate: the key is not there
            notes.append(["RUN_FILES_REFUSED_CHOICE", {}])
        elif not gate and any(r["path"] and r["reason"] != changeset.TOO_BIG for r in summary.get("refused") or []):
            # whether the next run of this task goes on from the good files
            notes.append(["RUN_FILES_REFUSED" if summary.get("kept") else "RUN_FILES_REFUSED_AGAIN", {}])
        if not gate and any(r["reason"] == changeset.PROTECTED for r in summary.get("refused") or []):
            notes.append(["RUN_FILES_PROTECTED" if summary.get("can_go_without") else "RUN_FILES_PROTECTED_NOW", {}])
        if summary.get("set_aside") and ending != "gate":      # at the gate, _effect_or_review says it
            notes.append([refusal_note.SET_ASIDE, {}])
        if not gate and summary.get("left_out"):
            notes.append(["RUN_FILES_LEFT_OUT", {}])
        # never on a card whose text is asked or approved; a gate's decision says it in _effect_or_review
        lost = [] if ending == "question" or (ending == "gate" and gate_found is not None) else not_placed
        lost_notes, lost_list = refusal_note.lost(lost, out["left_out"], kept, summary)
        notes += lost_notes
        # a blocked set offers no release, so those notes were dropped: without a note of its own, the card still asks for an answer
        if lost and summary.get("blocked") and not summary.get("can_go_without") \
                and not any(key in ("RUN_FILES_REFUSED", "RUN_FILES_REFUSED_AGAIN") for key, _fields in notes):
            notes.append(["RUN_FILES_REFUSED_AGAIN", {}])
        if waiting and ending not in ("question", "gate"):      # a pull request's card says it in its own document
            notes.append(["RUN_DOCUMENTS_WAIT", {}])
        if other is not None or (known.get("gate") and _untested_work(ctx, task)):      # on every card: a question, a review, and a gate's, where it stands above what is approved
            notes.append([refusal_note.UNTESTED, {}])
        if moved and ending != "gate":      # a gate's card says it in its own document (_effect_or_review)
            notes.append(["RUN_PROJECT_MOVED", {}])
        if entered["undeclared"] and ending != "gate":      # never on a gate run: an approval card's text is what is approved
            notes.append(["RUN_FILES_NOT_SEEN", {}])
        withheld_list = "\n".join(refusal_note.cut_list([f"{refusal_note.NOT_GIVEN}{hidden_text.line_path(path)}" for path in sorted(sum(withheld.values(), []))]))
        if withheld_list and ending != "gate":      # on the person's own card every name may stand
            notes.append(["RUN_FILES_WITH_A_KEY", {}])
            lost_list = "\n".join(x for x in (lost_list, withheld_list) if x)
        small = [] if ending in ("question", "gate") or not task["parent_id"] else \
            small_text.notice(cfg["project"], cfg.get("small_text_px"), core._stored(ctx, store.tasks_list, task["parent_id"]), task["id"], returned)
        if small:      # S6: told first, and nothing more: no review is held for it
            notes.insert(0, ["RUN_IMAGE_SMALL_TEXT", {}])
        body = refusal_note.noted(notes, body)
        mandatory = ending == "done" and bool(known.get("mandatory_milestone"))
        if made is not None:
            body = body.rstrip("\n") + "\n\n" + made["text"]
        if documents_list:
            body = body.rstrip("\n") + "\n\n" + documents_list
        if lost_list:
            body = body.rstrip("\n") + "\n\n" + lost_list
        if mandatory:
            body = body.rstrip("\n") + "\n\n" + MANDATORY_LINE
        cut = len(body.encode("utf-8")) > store.BODY_MAX
        listed = "\n\n".join(part for part in (left_line, (made or {}).get("listed"), documents_list, lost_list) if part)
        if cut and listed:      # the reply is cut, never the list of the files that are not there, or that wait
            tail = "\n\n" + listed + ("\n\n" + MANDATORY_LINE if mandatory else "")
            room = store.BODY_MAX - len(tail.encode("utf-8"))
            body = body.encode("utf-8")[:room].decode("utf-8", errors="ignore") + tail
        # A run that wrote nothing and asks opens a question, which is answered. A run that wrote a declared output
        # opens a review, a draft with open questions included: its body is the whole reply, so the person reads the
        # questions and either releases the draft as it stands (its open questions stay in it, its row stays a
        # draft) or answers it, and the next run is given the answer. A run that stopped at its confirmation gate
        # (ending `gate`) opens a review too until stage 4 of the platform plan turns it into an `effect`.
        decision = {"kind": "question" if ending == "question" else "review",
                    "title": brand_texts.title(cfg) if no_voice else heading or f"{skill}: {ending.replace('_', ' ')}",
                    "body": body.encode("utf-8")[:store.BODY_MAX].decode("utf-8", errors="ignore") if cut else body,
                    "payload": {"ending": ending, "why": why, "returned": returned, "kept": kept, "run_dir": dest,
                                "entered": out["entered"], "left_out": out["left_out"], "state": out["state"],
                                "routing": routing, "use": out["use"],
                                "response_file": os.path.join(result["outputs"], "response.md"), "body_cut": cut,
                                "body_masked": masked}}
        if skill == autonomy.REVIEW_SKILL:
            decision["payload"].update(verdict=verdict, review_open=review_open.read(*_written_texts(result, meta)))
        if back:
            decision["payload"].update(send_back=back, review_files=review_files)
        if notes:
            decision["payload"]["notes"] = notes
        if small:
            decision["payload"]["small_text"] = small
        if withheld_list and ending != "gate":
            decision["payload"]["withheld_list"] = withheld_list      # so that no later run reads it (refusal_note.unnoted)
        if left_line and ending != "question":      # a card cut for a phone still ends with it (runtime/messaging_cards.py)
            decision["payload"]["left_line"] = left_line
        if waiting:
            decision["payload"]["held"] = held_documents.named(waiting)
        if not_placed:
            decision["payload"]["not_placed"] = not_placed
        if made is not None:
            decision["payload"]["changeset"] = made["summary"]
        if gate_found is not None:
            decision["payload"]["gate"] = gate_found if ending == "gate" else {**gate_found, "recovered": False,
                                                                                "why": f"the run ended {ending}, not at its gate"}
        if ending == "gate" and gate_found is not None:
            decision = _effect_or_review(ctx, task, request, dest, decision, gate_found, made, code,
                                         known["gate"]["effect"], meta["requires"], moved, documents_list)
        if kind is not None and decision["kind"] == "review":      # nobody releases it: the task is done when its pull request is opened
            decision["title"], decision["payload"]["changeset"]["unsent"] = phrases.en("TITLE_PR_NOT_OPENED"), True
        if mandatory:
            decision["payload"]["mandatory_milestone"] = True
            if cut:  # the sentence stays at the end of a body that was cut
                tail = "\n\n" + MANDATORY_LINE
                room = store.BODY_MAX - len(tail.encode("utf-8"))
                decision["body"] = body.encode("utf-8")[:room].decode("utf-8", errors="ignore") + tail
        done = core._stored(ctx, store.task_run_finish, run_id, task_state="waiting", pending=decision, **finish)
        out.update(status="ok", ending=ending, task_state="waiting", pending_id=done["pending_id"], returned=returned, kept=kept)
        return out



# --- what comes back (runtime/workcopy.py: limits L7, L8, L12, L14) and the gate: the payload, then the effect or the review (principle 11) ---


def _not_placed(project: str, cwd: str, meta: dict, kept: list, waited: set, gone: list) -> list:
    """The texts the run had for the project that are not there: every file that could not be written, a declared file of the skill (outputs and updates) or one
    an earlier try left waiting (`waited`), never the state file, kept for any reason but that the run deleted it; and every
    one of `gone`, a waiting text that can no longer be placed. A file the run wrote whose bytes are the project's now is
    none: nothing of it was lost. A card with one waits for the person (autonomy.review_action)."""
    declared, out = meta["outputs"] + meta["updates"], []
    for item in kept:
        path = item["path"]
        if path in gone:      # the copy may hold the person's own new text: the project is not compared with it
            out.append(path)
            continue
        if item["reason"] == workcopy.UNWRITTEN_KEPT:      # always said: the state file and an undeclared document too
            out.append(path)
            continue
        if item["reason"] == workcopy.DELETED_KEPT or path == path_rule.STATE \
                or not (path in waited or skill_meta.matches(declared, path)):
            continue
        try:      # what the copy holds may be a link, or no file at all: then the text counts as lost
            same = False
            source, target = os.path.join(cwd, *path.split("/")), os.path.join(project, *path.split("/"))
            # the sizes first: a text too large to enter is never read, under the write lock, only to be compared
            if lab.readable(cwd, path) and os.path.isfile(target) and os.path.getsize(source) == os.path.getsize(target):
                with open(source, "rb") as f:
                    same = f.read() == _project_bytes(project, path)
        except OSError:
            same = False
        if not same:
            out.append(path)
    return out


def _written_texts(result: dict, meta: dict) -> tuple:
    """(paths, texts) of the declared outputs of the skill among the files the run created or modified, in the same order; "" for a file that is no text."""
    cwd, changes = result["cwd"], result["changes"]
    written = [p for p in changes["created"] + changes["modified"] if skill_meta.matches(meta["outputs"], p)]
    return written, [(_read(os.path.join(cwd, *p.split("/"))) or "") if lab.readable(cwd, p) else "" for p in written]


def _asks_left(task: dict, meta: dict, gate) -> bool:
    """Whether a run is asked for the fixed line that says what it left undone (endings.LEFT_ASK, #1589): a code task,
    except the three whose result code or a later step already reads: the review (its verdict), a task with a gate (its
    payload) and a repair (the review runs again after it)."""
    return (ops_runs.code_task(meta) and not gate and task["skill"] != autonomy.REVIEW_SKILL
            and not plan.REPAIR_KEY.fullmatch(task.get("key") or ""))


def _ending(result: dict, meta: dict, skill: str, gate_files=(), facts=None, asks_left: bool = False) -> tuple:
    """(ending, why) of a completed run, from runtime/endings.py, with the skill's facts (manifest.ending_facts),
    the declared outputs without a placeholder that the copy held, unchanged, after the run, and the files found
    under the run's returned temporary folder (gate_files). `facts` is manifest.ending_facts of the skill when the caller read
    them from somewhere else than the checkout (an imported skill's copy)."""
    cwd, changes = result["cwd"], result["changes"]
    written, texts = _written_texts(result, meta)
    after = set(changes["created"] + changes["modified"] + changes["unchanged"])
    fixed = [p for p in meta["outputs"] if "<" not in p and not p.endswith("/")]
    missing = [p for p in fixed if p not in after]
    facts = dict(facts or manifest.ending_facts(core.ROOT, skill), outputs_present=[p for p in fixed if p in set(changes["unchanged"])],
                 gate_files=list(gate_files), asks_left=asks_left)
    return endings.classify(result["response"], changes, written, missing, texts, facts=facts)


def _to_the_gate(ctx: dict, task: dict, meta: dict, kind, result: dict, ending: str, start, work: set, answered: bool) -> dict:
    """The result of a task that ends in an approval (`kind`, the kind of effect its gate names), started once more, by itself, when it ended
    (`ending`) with nothing the person can approve (effects.short_of_card); else the result as it is. One new start for each run of the task, inside
    the limits of that run (lab.once_more). `work`: the files of the project it may not change; start(more): a start whose prompt ends with `more`; answered: whether the person answered this step before."""
    lacks = effects.short_of_card(result, ending, kind, ctx["cfg"], task, lab.readable, work, meta["outputs"] + meta["updates"], answered)
    if not lacks or ops_cancel.stop_requested(ctx, task["id"]):
        return result
    return lab.once_more(result, lambda: start(effects.AGAIN.format(skill=task["skill"], why=lacks)))


def _effect_kind(gate, requires):
    """The module of the effect kind a manifest's gate names (gate.effect, through effects.gate_kind), or None when
    there is no gate, its word names no kind, the kind is not one of the gate path (GATE), or the skill does not
    declare the class of provider that executes the kind (`requires`): a design skill's `create` is no pull request.
    A task with no kind runs up to its gate and opens a review, never an effect."""
    return effects.gate_kind(gate["effect"], requires) if gate else None


def _effect_or_review(ctx: dict, task: dict, request: dict, dest: str, decision: dict, gate_found: dict, made, code,
                      effect: str, requires, moved: bool = False, documents_list: str = "") -> dict:
    """The pending decision a run that stopped at its gate opens: an `effect` (the effect document's hash in
    payload_sha256) when the payload was recovered and parsed, its base and head are the configuration's, the
    configuration has code, and the change set it would commit is not blocked; else the review, its body starting
    with the reason. The classifier never guesses, and neither does this."""
    cfg = ctx["cfg"]
    kind = _effect_kind({"effect": effect}, requires)
    parsed = None
    if kind is not None and gate_found.get("payload_file"):
        with open(gate_found["payload_file"], encoding="utf-8", errors="replace") as f:
            text = f.read()
        parsed, lacking = kind.parse(text), getattr(kind, "lacks", lambda _text: "")(text)
    stored = (made or {}).get("summary") or {}
    reason, said, chosen, late = None, None, None, []      # said: the reason as a phrase, for the person's language (runtime/refusal_note.py)
    mismatch = kind.mismatch(parsed, cfg, task) if parsed is not None else None
    if kind is None:
        reason, said = f"the gate's word {effect!r} names nothing that code can do", (refusal_note.NO_KIND, {})
    elif stored.get("set_aside") and not ops_send_back.told_of_set_aside(ctx, task):      # its text may speak of what was left out: said once on a card of its own, then on the approval
        reason, said = "the step changed files that were closed to it", (refusal_note.SET_ASIDE, {})
    elif not gate_found.get("recovered"):
        reason, said = f"the payload was not recovered: {gate_found.get('why')}", ("REFUSED_PR_TEXT_MISSING", {})
    elif parsed is None:
        reason = "the payload is not in the form its kind reads" + (f': no line begins with "{lacking}"' if lacking else "")
        said = ("REFUSED_PR_TEXT_LACKS", {"line": lacking}) if lacking else ("REFUSED_PR_TEXT_FORM", {})
    elif mismatch:
        reason, said = mismatch
    elif stored.get("blocked"):
        reason, said = "the change set is blocked", ("REFUSED_PR_CHANGES_BLOCKED", {})
    elif stored.get("error"):      # never an earlier change set in its place: it is not what this run left
        reason, said = "the change set could not be computed", ("REFUSED_PR_CHANGES_UNREAD", {})
    else:
        try:
            chosen = changeset.load(dest) if stored.get("file") else (code or {}).get("current")
            late = ops_send_back.not_reviewed(ctx, task, chosen) if chosen and (chosen["files"] or chosen["removed"]) else []
        except changeset.ChangesetError as e:
            reason, said = f"the change set: {e.reason}", ("REFUSED_PR_CHANGES_UNREAD", {})
        if reason is None and (chosen is None or chosen.get("blocked") or not (chosen["files"] or chosen["removed"])):
            reason, said = "there is no unblocked change set to send", ("REFUSED_PR_NO_CHANGES", {})
    if reason is not None:
        cut = decision["body"].encode("utf-8")[:ctx["store"].BODY_MAX - 2048].decode("utf-8", errors="ignore")
        payload = {**decision["payload"], "effect": {"opened": False, "why": reason, "said": list(said)}}
        notes = [["RUN_PROJECT_MOVED", {}]] if moved else []      # the review opened in place of the card says it too, after its reason
        if decision["payload"].get("held"):
            notes.append(["RUN_DOCUMENTS_WAIT", {}])
            if documents_list and documents_list not in cut:      # a long body was cut: never the list of what waits
                cut = cut.encode("utf-8")[:ctx["store"].BODY_MAX - 2048 - len(documents_list.encode("utf-8"))].decode("utf-8", errors="ignore") + "\n\n" + documents_list
        lost = payload.get("not_placed") or []      # the same for the files left out: its list is never cut
        if lost:
            lost_notes, lost_list = refusal_note.lost(lost, payload["left_out"], payload["kept"], payload.get("changeset"))
            notes += lost_notes
            room = ctx["store"].BODY_MAX - 2048
            if len(f"{cut}\n\n{lost_list}".encode("utf-8")) > room:
                tail = "\n\n".join(part for part in (documents_list if payload.get("held") else "", lost_list) if part)
                cut = cut.encode("utf-8")[:room - len(tail.encode("utf-8")) - 2].decode("utf-8", errors="ignore") + "\n\n" + tail
            else:
                cut = f"{cut}\n\n{lost_list}"
        if notes:
            payload["notes"] = notes + list(decision["payload"].get("notes") or [])
            cut = refusal_note.noted(notes, cut)
        return {**decision, "body": f"{refusal_note.opening(reason, said)}\n\n{cut}", "payload": payload}
    doc = {**kind.document(effect, cfg, request, parsed, chosen, task, gate_found["payload_sha256"]), **review_open.left(ctx, task)}
    if moved:
        doc = {**doc, "project_moved": True}      # only when it applies: every other document keeps its form and its hash
    if chosen.get("left_out_earlier"):      # what an earlier try did and this pull request does not carry
        doc = {**doc, "left_out": _shown(chosen["left_out_earlier"])}
    waiting = decision["payload"].get("held") or []
    if waiting:      # the approved hash covers them; the yes places them
        doc = {**doc, "documents": [{"path": w["path"], "sha256": w["after"]} for w in waiting]}
    held = {w["path"] for w in waiting}
    lost = sorted(set(decision["payload"].get("not_placed") or []) - held)      # a path stands in one list only
    stay = [path for path in _left_in_project(ctx, task, chosen) if path not in held and path not in lost]
    if stay:      # the documents of the request that are not part of what is sent
        doc = {**doc, "left_in_project": stay}
    if lost:      # their new text is not in the project, and the yes does not put it there: the approval says it
        doc = {**doc, "not_placed": lost}
    if stored.get("set_aside"):
        doc = {**doc, "set_aside": stored["set_aside"]}
    if late:      # the approved hash covers what the card says of them
        doc = {**doc, "not_reviewed": late}
    path, digest = effects.write(dest, doc)
    payload = {**decision["payload"], "effect_file": path, "changeset_file": os.path.join(chosen["dir"], changeset.JSON_FILE),
               "changeset_dir": chosen["dir"], "payload_file": gate_found["payload_file"],
               "effect": {"opened": True, **kind.summary(doc)}, **({"lists": lists} if (lists := [key for key, name in refusal_note.LISTS.items() if doc.get(name)]) else {})}
    notes = review_open.notes(doc) + [n for n in payload.pop("notes", None) or [] if n[0] == refusal_note.UNTESTED]      # above what the hash covers
    if notes:
        payload["notes"] = notes
    return {"kind": "effect", "title": kind.title(doc)[:200], "body": refusal_note.noted(notes, kind.body(doc, digest)),
            "payload": payload, "payload_sha256": digest}


def _gate_payload(result: dict, dest: str, tmp_files, kind) -> dict:
    """The payload a gate run wrote, recovered (runtime/effects.py) and kept as <dest>/payload.md; everything else
    under the returned temporary folder is deleted, and only its names and sizes are kept (effects.tmp_left). Returns {"recovered",
    "why", "payload_file", "payload_sha256", "parsed", "tmp_left"[, "tmp_left_total"[, "tmp_left_file"]]}."""
    found = effects.recover_payload(result.get("response") or "", result.get("tmp"), lab.readable)
    out = {"recovered": found["recovered"], "why": found.get("why"), "payload_file": None, "payload_sha256": None,
           "parsed": False, **effects.tmp_left(dest, tmp_files)}
    if found["recovered"]:
        kept = os.path.join(dest, "payload.md")
        shutil.copyfile(found["file"], kept)
        out.update(payload_file=kept, payload_sha256=found["sha256"],
                   parsed=kind is not None and kind.parse(found["text"]) is not None)
    if result.get("tmp") and os.path.isdir(result["tmp"]) and not os.path.islink(result["tmp"]):
        shutil.rmtree(result["tmp"])
    return out


# --- the code of a run: git in the project, the change set, the dependency sets ------------------------------------------------


def _git(project: str, *args) -> "subprocess.CompletedProcess":
    """git in the project (the person's own repository, run by the host); never in a copy a run touched."""
    return subprocess.run(["git", "-C", project, *args], capture_output=True, text=True, errors="surrogateescape", timeout=120,
                          check=False)      # a name that is not UTF-8 stays itself


def _head(project: str):
    """The commit the project is at, or None when git cannot say."""
    try:
        done = _git(project, "rev-parse", "HEAD")
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def _request_run_dirs(ctx: dict, request_id: int) -> list:
    """The run folders of the completed runs of a request's tasks, newest first."""
    runs = []
    for t in core._stored(ctx, ctx["store"].tasks_list, request_id):
        if t["parent_id"] is not None:
            runs += [r for r in core._stored(ctx, ctx["store"].task_runs_list, t["id"]) if r["status"] == "ok" and r["run_dir"]]
    return [r["run_dir"] for r in sorted(runs, key=lambda r: r["id"], reverse=True)]


RETURNED_FILE = held_documents.RETURNED_FILE
_tmp_files = effects.tmp_files
_record_returned = held_documents.record_returned
NAMED_MAX = 5
UNCOMMITTED = "commit or stash the changes to tracked files first: a change set is made against a commit"


def _records(ctx: dict, request_id: int) -> dict:
    """{path: [(run id, its task is done, before, after)]} of what this request's completed runs wrote into the project,
    newest first. A run without a readable record gives none."""
    found = {}
    for t in core._stored(ctx, ctx["store"].tasks_list, request_id):
        if t["parent_id"] is None:
            continue
        for r in core._stored(ctx, ctx["store"].task_runs_list, t["id"]):
            if r["status"] != "ok" or not r["run_dir"]:
                continue
            try:
                with open(os.path.join(r["run_dir"], RETURNED_FILE), encoding="utf-8") as f:
                    for item in json.load(f)["files"]:
                        found.setdefault(item["path"], []).append((r["id"], t["state"] == "done", item["before"], item["after"]))
            except (OSError, ValueError, KeyError, TypeError):
                continue
    for records in found.values():
        records.sort(key=lambda record: record[0], reverse=True)
    return found


def _waiting_of(earlier: list) -> list:
    """What the newest completed earlier run of this task left waiting for the yes (runtime/held_documents.py)."""
    done = [r for r in earlier if r["status"] == "ok" and r["run_dir"]]
    return held_documents.load(max(done, key=lambda r: r["id"])["run_dir"], unsaid=True) if done else []


def _left_in_project(ctx: dict, task: dict, chosen: dict) -> list:
    """The files this request's runs wrote that are not part of the change set and are not as HEAD has them: what a pull
    request leaves in the project. A file HEAD does not have is named only when it is a document; the state file never is."""
    project = ctx["cfg"]["project"]
    held = {f["path"] for f in chosen["files"]} | set(chosen["removed"])
    stay = []
    for path in sorted(set(_records(ctx, task["parent_id"])) - held):
        data = _project_bytes(project, path)
        if data is None or path == path_rule.STATE:
            continue
        try:
            done = subprocess.run(["git", "--no-replace-objects", "-C", project, "cat-file", "blob", f"HEAD:{path}"],
                                  capture_output=True, timeout=120, check=False)
        except (OSError, subprocess.SubprocessError):
            done = None
        missing = done is None or done.returncode != 0
        if missing and path_rule.classify(path) != "document":
            continue      # a lint file beside a new document, say
        if missing or done.stdout != data:      # any doubt: it is named
            stay.append(path)
    return stay


def _changed_tracked(project: str) -> list:
    """[(path, HEAD object or None)] of the tracked files with uncommitted changes, the state file left out. The object
    is given only for a plain change of content: not staged, deleted, renamed, or made executable."""
    done = _git(project, "status", "--porcelain=v2", "-z", "--untracked-files=no")      # a name that is not UTF-8 raises ValueError
    if done.returncode != 0:
        raise subprocess.SubprocessError(done.stderr.strip()[:300])
    entries = iter(done.stdout.split("\0"))
    changed = []
    for entry in entries:
        if not entry or entry.startswith("#"):      # a header, `# stash 1` among them
            continue
        kind = entry[0]
        if kind == "1":
            _, status, sub, in_head, in_index, in_tree, head_object, _index_object, path = entry.split(" ", 8)
            plain = status == ".M" and sub == "N..." and in_head == in_index == in_tree and in_head in ("100644", "100755")
        else:      # a rename or a copy ("2", its old name is the next field) or a conflict ("u")
            path, plain, head_object = entry.split(" ", 9 if kind == "2" else 10)[-1], False, None
            if kind == "2":
                next(entries, None)
        if path != path_rule.STATE or kind == "2":
            changed.append((path, head_object if plain else None))
    return changed


def _written_by_request(project: str, path: str, head_object: str, records: list, current) -> bool:
    """Whether every change of `path` since HEAD was written by this request, in tasks that are done. The records are
    followed back from the file's present bytes, each step the newest one not yet used, until the bytes at HEAD: the last
    hash alone would take an unsaved edit the person made before a run wrote over it."""
    data = _project_bytes(project, path)
    have = None if data is None else hashlib.sha256(data).hexdigest()
    if current is not None:
        held = [f["path"] for f in current.get("files") or []] + list(current.get("removed") or [])
        if any(changeset.touches(path, other) for other in held) and (have is None or (current.get("started_from") or {}).get(path) != have):
            return False      # not what the set's run started from: its version of the file would cover what is there now
    done = subprocess.run(["git", "--no-replace-objects", "-C", project, "cat-file", "blob", head_object],
                          capture_output=True, timeout=120, check=False)
    if data is None or done.returncode != 0:
        return False
    committed = hashlib.sha256(done.stdout).hexdigest()
    for _run, finished, before, after in records:
        if not finished or after != have:
            return False
        have = before
        if have == committed:
            return True
    return False


def _named(paths: list) -> str:
    """The first paths by name, with line breaks and hidden characters escaped, and how many more there are."""
    shown = [p if p.isprintable() else p.encode("unicode_escape").decode("ascii") for p in sorted(paths)[:NAMED_MAX]]
    return ", ".join(shown) + (f" and {len(paths) - NAMED_MAX} more" if len(paths) > NAMED_MAX else "")


def _code_state(ctx: dict, task: dict, resume: bool = False, closed: bool = False) -> dict:
    """What a run whose copy holds versioned files starts from: {"project_commit", "current"}, or {"refused": why}. A change set is made against one commit of the project (choice K4): the run is refused while the
    project's tracked files have uncommitted changes, and when the request's current change set no longer fits the
    project (_stopped_by). Two files are left out of that check: the state file, which never travels in a change set
    (the path rule's class `state`) and which code writes into between the runs of a request, and a file this request's
    own finished runs wrote and nobody touched since (_written_by_request)."""
    project = ctx["cfg"]["project"]
    try:
        head = _git(project, "rev-parse", "HEAD")
        dirty = _changed_tracked(project) if head.returncode == 0 else []
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        return {"refused": f"git failed in the project: {str(e)[:300] or type(e).__name__}"}
    if head.returncode != 0:
        return {"refused": f"git failed in the project: {head.stderr.strip()[:300]}"}
    commit = head.stdout.strip()
    try:
        dirs = _request_run_dirs(ctx, task["parent_id"])
        if closed:      # the step of a pull request never starts from a set of its own: a try made before the work was closed to it may have stored one
            own = {r["run_dir"] for r in core._stored(ctx, ctx["store"].task_runs_list, task["id"])}
            dirs = [folder for folder in dirs if folder not in own]
        # resume: the task's own refused set, whole (never for a task with a gate)
        start = changeset.kept(dirs, task["id"]) if resume else None
        if start is not None and _stopped_by(project, start, commit):      # against its own commit: the person's text wins
            start = None
        current = start or changeset.current(dirs)
        tried = changeset.newest(dirs, task["id"]) if resume else None
        carried = (changeset.newest(dirs) or {}).get("left_out_earlier") or []
    except (OSError, subprocess.SubprocessError) as e:
        return {"refused": f"git could not be run in the project: {type(e).__name__}"}
    except changeset.ChangesetError as e:
        return {"refused": f"the request's change set: {e.reason}"}
    if dirty:
        records = _records(ctx, task["parent_id"])
        try:
            left = [path for path, blob in dirty
                    if blob and _written_by_request(project, path, blob, records.get(path, []), current)]
        except (OSError, subprocess.SubprocessError) as e:
            return {"refused": f"git could not be run in the project: {type(e).__name__}"}
        others = [path for path, _blob in dirty if path not in left]
        if others:
            return {"refused": f"{UNCOMMITTED}: {_named(others)}"}
    if current is not None:
        try:
            stopped = _stopped_by(project, current, commit)
        except (OSError, subprocess.SubprocessError, changeset.ChangesetError) as e:
            return {"refused": f"git could not be run in the project: {type(e).__name__}"}
        if stopped:
            return {"refused": f"the request's change set was made against the commit {current.get('project_commit')} and the "
                               f"project is at {commit}{stopped}: cancel the request, or put the project back on that commit"}
    return {"project_commit": commit, "current": current, **({"tried": tried} if tried else {}), **({"carried": carried} if carried else {})}


def _stopped_by(project: str, current: dict, commit: str):
    """Why the change set cannot go on at the project's commit, as the end of a sentence, else None. It goes on when
    its own commit is that one or an ancestor of it and no path changed between them touches a path of the set. When
    one of those paths is a .gitignore, every path of the set is also still versioned (else an ignore rule added since
    would drop a file without a word): only then, since a file the change itself stops ignoring is not versioned in
    the project yet. The paths named are the set's own."""
    base = current.get("project_commit")
    paths = [f["path"] for f in current.get("files") or []] + list(current.get("removed") or [])
    if base == commit:
        return None
    if _git(project, "--no-replace-objects", "merge-base", "--is-ancestor", str(base), commit).returncode != 0:
        return ", which does not come from it"
    done = subprocess.run(["git", "--no-replace-objects", "-C", project, "diff", "--name-only", "-z", "--no-renames", "--ignore-submodules=none",
                           str(base), commit, "--"], capture_output=True, timeout=120, check=False)
    if done.returncode != 0:
        return ", and git cannot say what changed between them"
    moved = [p for p in done.stdout.decode("utf-8", "surrogateescape").split("\0") if p]
    touched = sorted(p for p in paths if any(changeset.touches(p, other) for other in moved))
    if touched:
        return f", and these files of the change were changed since: {', '.join(touched)}"
    if any(p.rsplit("/", 1)[-1].casefold() == ".gitignore" for p in moved):
        lost = sorted(set(paths) - set(changeset.versioned_in(project, paths)))
        if lost:
            return f", and the project no longer versions these files of the change: {', '.join(lost)}"
    return None


def _reader(cfg: dict, current):
    """read(rel) of a dependency file as the next run sees it: the request's current change set's when it holds or
    removes the file, else the project's."""
    def read(rel):
        if current is not None:
            if rel in (current.get("removed") or []):
                return None
            for item in current.get("files") or []:
                if item["path"] == rel:
                    with open(os.path.join(current["dir"], "files", *rel.split("/")), "rb") as f:
                        return f.read()
        return _project_bytes(cfg["project"], rel)
    return read


EMPTY_CHANGESET = changeset.canonical_sha256([], [])


def _shown(left: list) -> list:
    """The missing files as a payload or a document names them: the path escaped or hidden, and the word."""
    return [{"path": hidden_text.shown_path(item["path"]), "state": item["state"]} for item in left]


def _left_out(absent: dict, made: dict, start, base=()) -> list:
    """[{"path", "state", "had"}] of what the run was told is missing and did not itself write or remove. A path refused again
    has its own line. base: the paths the project had; one of them that the run put back to the project's text is still said to be back."""
    given = {f["path"]: f["sha256"] for f in (start or {}).get("files") or []}
    done = {f["path"] for f in made["files"] if f["sha256"] != given.get(f["path"])}
    done |= set(made["removed"]) - set((start or {}).get("removed") or []) | set(given) - {f["path"] for f in made["files"]} - set(base)
    done |= {r["path"] for r in made["refused"]}
    return [{"path": path, **item} for path, item in sorted(absent.items()) if path not in done]


def _changeset_of(ctx: dict, task: dict, run_id: int, dest: str, result: dict, entered: dict, code: dict, bound) -> dict:
    """The change set a completed run left, stored in its run folder when it differs from the one it started from:
    {"summary" (for the pending decision's payload), "text" (for its body), "versioned" (the paths that never come
    back as loose files)}. When the difference cannot be taken or stored, the summary holds only "error", nothing is
    left of the change set in the run folder, and nothing of the run enters the project (workcopy.returning, withheld)."""
    checks = {"readable": lab.readable, "scan": workcopy.scan, "settings": lab.carries_settings}
    facts = {"staged": list(result["staged"]) + [path_rule.DROP_DIR], "bound": list(bound)}
    current = code.get("current")
    file = None
    try:
        made = changeset.compute(dest, result.get("base_commit"), entered["tracked"], facts, checks,
                                 protected=sources.protected_paths(ctx["cfg"]), project=ctx["cfg"]["project"],
                                 copied=entered["base"], rules=code.get("rules"), start=current)
        aside = ops_send_back.set_aside(code["closed"], made, current) if code.get("closed") is not None else []
        if aside:      # the set stays the one the step was given: the pull request takes nothing else
            made.update({key: current[key] for key in ("files", "removed", "sha256")}, refused=[], blocked=False)
        left = _left_out(code.get("absent") or {}, made, current, entered["base"])
        if made["refused"]:
            changeset.good_part(made, current, entered["base"])
            if made["can_go_without"]:      # what the next copy will lack, if the person releases it (go_without())
                said = {item["path"] for item in left}      # a file the request made that this run took away: its text may stand only in a refused one
                left += [{"path": path, "state": "not in your copy", "had": None} for path in made["undone"]["files"] if path not in said and path not in entered["base"]]
                words = changeset.missing(left, made, made, entered["base"])
                made["left_if_without"] = [{"path": path, **item} for path, item in sorted(words.items())]
        tried_blocked = bool((code.get("tried") or current or {}).get("blocked"))      # a newer set must take its place
        if made["refused"] or tried_blocked or made["sha256"] != (current["sha256"] if current else EMPTY_CHANGESET):
            made.update({"left_out_earlier": left} if left else {})
            made.update(request=task["parent_id"], task=task["id"], run=run_id, project_commit=code["project_commit"],
                        started_from={rel: entered["base"].get(rel) for rel in [f["path"] for f in made["files"]] + list(made["removed"])})
            file = changeset.store(dest, made)
    except (changeset.ChangesetError, lab.LabError, OSError, ValueError, subprocess.SubprocessError) as e:      # ValueError: git printed a name that is not UTF-8
        shutil.rmtree(os.path.join(dest, changeset.FOLDER), ignore_errors=True)      # never a half-written change set
        first = (str(getattr(e, "reason", None) or getattr(e, "strerror", None) or "").splitlines() or [""])[0]
        why = f"the change set could not be computed: {first or type(e).__name__}"
        return {"summary": {"error": why}, "text": why[0].upper() + why[1:] + ".", "versioned": []}
    summary = {"file": file, "sha256": made["sha256"], "project_commit": code["project_commit"] if file else (current or {}).get("project_commit"), "files": len(made["files"]), "removed": len(made["removed"]),
               "blocked": made["blocked"], "kept": made.get("kept", False), **({"can_go_without": True} if made.get("can_go_without") and not code["gate"] else {}), "refused": [{**item, "path": hidden_text.shown_path(item["path"])} for item in made["refused"]],
               **({"left_out": _shown(left)} if left else {}), **({"set_aside": [hidden_text.shown_path(p) for p in aside]} if aside else {})}
    lines = [f"Change set: {len(made['files'])} file(s), {len(made['removed'])} removed"
             + (", blocked" if made["blocked"] else "") + (f", sha256 {made['sha256']}" if file else ", unchanged")]
    lines += [f"- {item['change']}: {hidden_text.line_path(item['path'])}" + (" (executable)" if item["executable"] else "") for item in made["files"]]
    lines += [f"- removed: {hidden_text.line_path(rel)}" for rel in made["removed"]]
    listed = [f"- refused: {hidden_text.line_path(item['path']) or '(the whole set)'}: {item['reason']}" for item in made["refused"]]
    listed += [f"- left out, changed by this step: {hidden_text.line_path(path) or '(the whole set)'}" for path in aside]
    listed += [f"- {changeset.CARD_WORDS[item['state']]}: {hidden_text.line_path(item['path'])}" for item in left]
    if len(listed) > refusal_note.LISTED_MAX:
        listed = listed[:refusal_note.LISTED_MAX] + [f"- and {len(listed) - refusal_note.LISTED_MAX} more"]
    if made["files"] or made["removed"] or made["refused"]:
        listed.append(operations.SEE_CHANGES)      # in the list: a card that is cut keeps it
    return {"summary": summary, "text": "\n".join(lines + listed), "listed": "\n".join(listed), "versioned": made["versioned"],
            "held": made["held"], "files": made["files"], "removed": made["removed"]}


def _project_bytes(project: str, rel: str):
    """The bytes of a project's file at rel, or None when it is not a regular file inside the project."""
    path = os.path.join(project, *rel.split("/"))
    real = os.path.realpath(path)
    if os.path.islink(path) or not os.path.isfile(path) or not real.startswith(os.path.realpath(project) + os.sep):
        return None
    with open(path, "rb") as f:
        return f.read()


def _dependencies(cfg: dict, entered: dict, read=None) -> list:
    """The installed folders a run gets: for a run whose copy holds versioned files, each declared dependency set
    whose files are all there (read(rel), default the project's own file), installed or taken from the cache
    (runtime/deps.py). Empty for a run without versioned files. Raises deps.DepsError."""
    if not entered.get("tracked"):
        return []
    read = read or (lambda rel: _project_bytes(cfg["project"], rel))
    out = []
    for entry in cfg.get("dependencies") or []:
        files = deps_sets.files_for(entry, read)
        if files is not None:
            out.append(deps_sets.ensure(cfg["data_dir"], entry, files, lab.image()["digest"]))
    return out



if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
