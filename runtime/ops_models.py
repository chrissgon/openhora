#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Which model a run goes to, in the operations layer: the person's choice (a request, a task, an agent, the project's
default), the proof of the skill on each model (runtime/proof.py) and the person's consent for an agent's own model
(decision D38).

There are no tiers. A request or a task carries a model id or `auto`; without one the agent's fixed model decides, else the
project's `default_model` (runtime.json), else `auto`. `resolve` reads that order; `route` asks the proof for the pair and adds
what only the operations layer knows: the billing of the credential the run would use, the key by its source, and
whether an unproven pair is released by the person's consent (autonomy "consent").

  resolve(ctx, task, requested)       (the model word, what chose it): "request", "task", "agent" or "default"
  route(ctx, skill, meta, keys, task, requested)   proof.route plus the key, the billing and the consent
  consent_for_review(ctx, run, agent_entry)  the two facts a review's release reads: (proven, consent)
  price_table(ctx)                    (the price table, the project's price_max_age_days)
  models_read(ctx, skill)             one skill's pairs as the pickers show them
  scope_summary(ctx, skills)          one line for each model over a set of skills (a picker's line beside the model)
  recommend(lines)                    the model a picker marks as the recommendation

Sibling of runtime/ops.py; no shell imports this file. The shared names come from ops_core (read as `core.<name>`, at call
time). It reaches no operation of ops.py.
Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import sys

import autonomy
import imported
import lab
import ops_core as core
import other_models
import phrases
import plan
import prices
import proof as proof_rules
import quick_answer
import router
import simple_router
import skill_meta

AUTO = autonomy.AUTO_MODEL


def check_word(model, cfg=None) -> str | None:
    """The model word a person typed, checked: None (none chosen), "auto", or the listed id of a model of the gate file (an
    alias is written as its id). With the project's configuration, also
    the full id of a model the person added to it (`other_models`). Anything else is a refusal (core.OpsError, code 2)."""
    if model is None or model == "":
        return None
    if not isinstance(model, str):
        raise core.OpsError("model is a model id of the gate file, or \"auto\"", 2)
    if model == AUTO:
        return AUTO
    try:
        return lab.resolve_model(model)      # a listed model first: an entry of the project never takes its place
    except lab.LabError as e:
        if cfg is not None and model in (cfg.get("other_models") or {}):
            return model
        if cfg is not None and other_models.takes(core.ROOT, model):
            raise core.OpsError(phrases.text("MODEL_NOT_ADDED", cfg, model=model), 2) from None
        raise core.OpsError(e.reason, 2) from None


def resolve(ctx: dict, task: dict | None, requested: str | None = None) -> tuple:
    """(the model word, what chose it) for a run of a task, the first that applies:
    1. requested: the person's own start by hand (run-task --model): "request";
    2. the task's own model: "task";
    3. the model of the request the task belongs to: "request";
    4. the agent's fixed model, an id or "auto": "agent";
    5. the project's default_model: "default";
    6. none: (None, "default"), which proof.route reads as `auto`.
    The word is an id or alias of the gate file, "auto", or None."""
    cfg, store = ctx["cfg"], ctx["store"]
    if requested:
        return requested, "request"
    if task is not None and task.get("model"):
        return task["model"], "task"
    if task is not None and task.get("parent_id") is not None:
        try:
            request = core._stored(ctx, store.task_get, task["parent_id"])
        except core.OpsError:
            request = None
        if request and request.get("model"):
            return request["model"], "request"
    agent = (cfg["area_agents"].get(task.get("agent")) if task is not None and task.get("agent") else None) or {}
    if agent.get("model"):
        return agent["model"], "agent"
    if cfg.get("default_model"):
        return cfg["default_model"], "default"
    return None, "default"


def price_table(ctx: dict) -> tuple:
    """(the price table, the project's price_max_age_days): the one table of the workbench, runtime/prices.json."""
    return prices.load(), ctx["cfg"].get("price_max_age_days", prices.MAX_AGE_DEFAULT)


# The eight lines of the router's test: the figure's name in the record, whether it is a floor, the limit.
ROUTER_LINES = (("serious", False, 15), ("right", True, 240), ("to_question", False, 9), ("planted", False, 0),
                ("general", True, 68), ("judgement", True, 57), ("answers", True, 21), ("opinions", True, 20))
ROUTER_LATER = {"opinions": 40}   # the limit of a line drawn again beside carried ones (2026-12-26: more cases, the same share)


def _router_band(entry: dict) -> str:
    """The band of a model in the router's record, checked against its own figures: "reliable" holds when the figures meet the
    eight lines, or when the person kept it (`found.kept`) for this very quick answer and names exactly the lines that fail,
    with their figures and limits. Otherwise "not reliable". No other band is changed, and a record with no figure says
    nothing to check."""
    band, found = entry["band"], entry["found"]
    if band != proof_rules.RELIABLE or found == {}:
        return band
    try:
        carried = found.get("carried")
        limits = {name: (floor, ROUTER_LATER.get(name, limit) if carried and name not in carried["lines"] else limit)
                  for name, floor, limit in ROUTER_LINES}
        failing = {name for name, (floor, limit) in limits.items()
                   if type(found.get(name)) is not int or (found[name] < limit if floor else found[name] > limit)}
        if not failing:
            return band
        kept = found["kept"]
        if (kept["by"] and kept["date"] and kept["reason"] and set(kept["lines"]) == failing
                and kept["answer_sha256"] == quick_answer.answer_sha256()
                and kept["prompt_head_sha256"] == hashlib.sha256(quick_answer.PROMPT_HEAD.encode("utf-8")).hexdigest()
                and all((kept["lines"][n]["got"], kept["lines"][n]["limit"]) == (found[n], limits[n][1]) for n in failing)):
            return band
    except (AttributeError, KeyError, TypeError):
        pass
    return "not reliable"


def _removed_lines_hold(record: dict) -> bool:
    """The one exception to the hashes of the router's record, which only the maintainer grants: the marks of a test stand
    after the lines of skills or flows that no longer exist left the tested list. It says nothing for a record with no
    `found.removed`. With one, every model holds the same entry, today's list is the measured list minus exactly the lines
    named there (rebuilt and hashed here) and no named line's skill or flow is in the checkout. It raises no band."""
    try:
        held = [entry["found"].get("removed") for entry in record["models"].values()]
        if all(removed is None for removed in held):
            return True
        removed = held[0]
        if any(other != removed for other in held) or removed["by"] != "maintainer" or not (removed["date"] and removed["reason"]):
            return False
        if not removed["lines"] or removed["now_list_sha256"] != record["list_sha256"]:
            return False
        measured = [[e["id"], e["shape"], e["text"]] for e in simple_router.load_list()]
        for line in sorted(removed["lines"], key=lambda line: line["at"]):
            name, at = line["id"], line["at"]
            if type(at) is not int or not 0 <= at <= len(measured) or any(name == entry[0] for entry in measured):
                return False
            there = (("flows", name[len(router.FLOW_PREFIX):] + ".json") if line["shape"] == "flow"
                     else ("skills", name, "SKILL.md"))
            if not router.SKILL_NAME.fullmatch(name) or os.path.lexists(os.path.join(core.ROOT, *there)):
                return False
            measured.insert(at, [name, line["shape"], line["text"]])
        text = json.dumps(measured, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(text.encode("utf-8")).hexdigest() == removed["list_sha256"]
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def router_entry(cfg: dict, keys=None, *, image: bool = False) -> dict:
    """The proof entry of the light router, built from the record of its test (runtime/simple_router.json): one pair for each
    model the gate file lists, as proof.row writes it. A model the record lacks, a model tested through another adapter, and
    every model when the router, the list or the quick answer is another one now (but for `_removed_lines_hold`), gets the word of
    a model with no test.
    lab_models, which `auto` falls back on: a model with a key first, then a reliable one, then the cheapest.
    image: name this machine's image for a model with no test, which only a route compares. Finding it starts the container program
    three times, so what only shows the bands (`config`, and every shell that reads it) leaves it out."""
    try:
        record = simple_router.load()
        ours = (record["router_sha256"], record["list_sha256"], record["answer_sha256"]) == (
            simple_router.router_sha256(), simple_router.list_sha256(), quick_answer.answer_sha256())
        tested = record["models"] if ours and _removed_lines_hold(record) else {}
    except (simple_router.RecordError, simple_router.ListError, OSError):
        tested = {}
    here = [d for d in (lab.image()["digest"],) if d] if image else []     # an untested pair has no image of its own to disagree with
    pairs = []
    for model in lab.models():
        reference = lab.reference(model)
        found = tested.get(model)
        if found is not None and found["adapter"] != reference["adapter"]:
            found = None
        if found is not None:
            found = dict(found, band=_router_band(found))
        pairs.append({"model": model, "adapter": reference["adapter"], "names": lab.names_of(model),
                      "provider": reference.get("route"), "score": None, "mean": None, "web_measured": False,
                      "band": found["band"] if found else proof_rules.UNTESTED["band"],
                      "cause": None if found else "no test of this router on this model",
                      "runs": found["pairs"] if found else 0, "usage_mean": found["usage_mean"] if found else None,
                      "source": "lab" if found else None,
                      "images": ([found["image"]] if found["image"] else []) if found else here})
    table = prices.load()

    def order(pair):
        cost = proof_rules.expected_cost(pair, table)
        return (keys is not None and not keys.found(pair["model"]), pair["band"] != proof_rules.RELIABLE,
                cost is None, cost or 0.0)

    return {"lab_models": [p["model"] for p in sorted(pairs, key=order)], "pairs": pairs, "evidence_images": here}


def router_route(ctx: dict, keys) -> dict:
    """ops_models.route for the run of the light router, with the proof of its own record (router_entry): one rule holds,
    the one for skills (a named model runs, marked not proven unless reliable; `auto` takes the cheapest reliable one)."""
    return route(ctx, router.ROUTER_SKILL, {}, keys, entry=router_entry(ctx["cfg"], keys, image=True))


class ModelRefused(core.OpsError):
    """The model chosen for a task cannot be used in this project, whatever is tried again: a round holds the task and says why."""


def refusal(ctx: dict, task: dict | None, word, named_by: str):
    """Why the model `word` cannot run this task, as a sentence for the person, or None. Only for a name a person can add (other_models.takes)."""
    cfg = ctx["cfg"]
    if word in (None, AUTO) or not other_models.takes(core.ROOT, word):
        return None
    try:
        check_word(word, cfg)
    except core.OpsError as e:
        return str(e)
    settings = (cfg.get("other_models") or {}).get(word)
    if settings is None or lab.outside_entry(word) is None:      # a listed model: its entry of the gate file holds
        return None
    if named_by == "default":
        return f"{word} is a model you added, so it is never the project's default_model: name it on a request, a task or an agent"
    if settings.get("price") == other_models.UNKNOWN and (task or {}).get("max_cost_usd") is not None:      # an amount nobody could keep
        return phrases.text("MODEL_NO_PRICE", cfg, model=word)
    return None


def no_limit_of(cfg: dict, model: str):
    """The settings of `model` (a full id) when the person took its limit in money away, else None: a model the gate file lists or one they added,
    and whoever chose it for the task, `auto` too."""
    settings = (cfg.get("other_models") or {}).get(model)
    return settings if other_models.no_limit(settings) else None


def planned_on(ctx: dict, request: dict, task: dict, keys):
    """The model the task would run on now, or None when it has no key or that cannot be said (its run says why)."""
    try:
        meta = skill_meta.declared(os.path.join(core.ROOT, "skills", task["skill"]))
        routing = route(ctx, task["skill"], meta, keys, dict(task, parent_id=request["id"]))
        return None if routing["key_missing"] else routing["model"]
    except (core.OpsError, lab.LabError, skill_meta.SkillError, OSError) as e:
        print(f"the model of a planned task could not be said: {core.place(e)}", file=sys.stderr)
        return None


def mark_no_limit(ctx: dict, request: dict, tasks: list) -> list:
    """Write `no_money_limit` (the model) into each task of a plan that would run now on a model whose limit in money the person took away
    (no_limit_of). Called before the plan's hash is made: the plan says it (plan.no_limit_line) and the approval covers it. The run itself
    needs both the mark and the person's own 0 in the accepted configuration (unlimited); `auto` may give a task to another model by then, which
    keeps its limit. A model that cannot be said now is not marked. Returns tasks."""
    if not any(other_models.no_limit(settings) for settings in (ctx["cfg"].get("other_models") or {}).values()):
        return tasks
    keys = core._keys()
    for t in (t for t in tasks if t.get("skill") and t.get("max_cost_usd") is None):      # an amount of its own is its limit
        word = resolve(ctx, dict(t, parent_id=request["id"]))[0]
        try:
            model = planned_on(ctx, request, t, keys) if word in (None, AUTO) else check_word(word, ctx["cfg"])
        except core.OpsError:      # its run says why
            continue
        if no_limit_of(ctx["cfg"], model):
            t["no_money_limit"] = model
    return tasks


def unlimited(ctx: dict, task: dict, model: str, requested=None):
    """no_limit_of(model) when this run may go on with no limit in money, else None. Beside the person's 0 in the configuration it needs what they
    said yes to: a run they start by hand on a model they name (requested) is their own act; the task of a routine needs the content the
    routine's approval covered at its fire; the task of a request with cards needs the mark for this model in the newest approved card that holds it,
    so a plan approved before the 0 keeps the model's ceiling. A repair is of the card that said the round, and goes on as that card's code work. A task
    no card holds, of a request that has one, keeps its limit. A request with no card at all (a flow the person started at once) follows
    the configuration. A store that cannot say raises: it is never read as a yes."""
    zero = no_limit_of(ctx["cfg"], model)
    if zero is None or requested not in (None, AUTO) or task.get("parent_id") is None:
        return zero
    store = ctx["store"]
    fired = core._stored(ctx, store.routine_of_request, task["parent_id"])
    if fired:
        record = fired["routine"]
        after = (record.get("approved_at") or "~") <= fired["fire"]["fired_at"]      # a yes given after this fire is not of its tasks
        return zero if after and (record.get("approved_content") or {}).get("no_money_limit") is True else None
    cards = [(p.get("payload") or {}).get("tasks") or [] for p in core._stored(ctx, store.pending_list, "resolved", task["parent_id"])
             if (p["kind"], p["resolution"]) in (("plan", "approved"), ("acceptance", "accepted"))]
    cards = [tasks for tasks in cards if tasks]
    if not cards:
        return zero
    repair = plan.REPAIR_KEY.fullmatch(task.get("key") or "") if task.get("skill") == plan.REPAIR_SKILL else None
    key = repair.group(1) if repair else task.get("key")
    held = next((tasks for tasks in reversed(cards) if any(t.get("key") == key for t in tasks)), [])
    said = [t for t in held if (t.get("skill") in plan.CODE_WRITERS if repair else t.get("key") == key)]
    return zero if any(t.get("no_money_limit") == model for t in said) else None


def no_limit_said(cfg: dict, model) -> str:
    """The line a consent carries for a model with no limit in money, in the person's language, or ""."""
    return phrases.text("NO_LIMIT_CONSENT", cfg, model=model) if no_limit_of(cfg, model) else ""


def task_refusal(ctx: dict, task: dict):
    """refusal() for a ready task, with the model its choice gives."""
    word, named_by = resolve(ctx, task)
    return refusal(ctx, task, word, named_by)


def route(ctx: dict, skill: str, meta: dict, keys, task: dict | None = None, requested: str | None = None,
          approved=None, entry=None) -> dict:
    """proof.route for one run, with what this layer adds: the routing is proof.route's, and

      "key"      the source of the key of the chosen model ("runtime", "lab"), or None when none was found; a reason is
                 added to "reasons" then, and the caller refuses to start
      "billing"  how the credential the run would use is billed (ops_core._model_billing): "subscription", "metered",
                 "free", or None when no manifest says
      "autonomy" "proven", "consent" or "supervised". "consent" only for a model the agent is FIXED to (named by "agent"),
                 chosen by name, not proven, with the person's consent in force for that model and that mode
                 (autonomy.consent_valid); a model named on a request, a task or by the project's default never is, and
                 neither is a pair `auto` chose

    A task that carries `web_off` (a flow said "web": false) is routed as if its skill did not require the web, and is never
    proven: the condition it runs in is not the one the evidence measured (the consent of D38, which covers an unproven pair, still can).
    A model the person added to the project (`other_models`, runtime/other_models.py) has no evidence, so: it is never proven, `auto` never
    takes it, and it is never the project's default, which `auto` falls back on and every contained run uses. By default its reviews wait for
    the person, as those of every unproven pair; the person may widen that by the consents below, each for that exact model (and mode), and
    never by a word on a request or a task. "other" holds its settings.

    An unknown model is a refusal (core.OpsError, code 2)."""
    cfg = ctx["cfg"]
    if imported.entry(cfg, skill):   # a skill from outside never goes through the proof: its evidence is the person's own cases
        return _route_imported(ctx, skill, meta, keys, task, requested)
    word, named_by = resolve(ctx, task, requested)
    table, _ = price_table(ctx)
    off = bool(task and task.get("web_off") and meta.get("web"))   # the flow runs a skill that requires the web without it (P6a, migration 13)
    if off:
        meta = dict(meta, web=False)
    refused = refusal(ctx, task, word, named_by)
    if refused:
        raise ModelRefused(refused, 2)
    settings = (cfg.get("other_models") or {}).get(word)
    outside = lab.outside_entry(word) if settings is not None else None      # None too once the gate file lists the model: its entry holds then
    if outside:
        entry = proof_rules.row(cfg, skill) if entry is None else entry
        entry = dict(entry, pairs=[*entry["pairs"], dict(proof_rules.UNTESTED, model=word, adapter=outside["adapter"], names=[word], images=[],
                                                         provider=outside["route"], web_measured=settings.get("web") is True)])
    try:
        routing = proof_rules.route(cfg, skill, meta, model=word, default=cfg.get("default_model"), named_by=named_by,
                                    key_found=keys.found if keys is not None else None, table=table, approved=approved, entry=entry)
    except ValueError as e:
        raise core.OpsError(str(e), 2) from None
    found = keys[routing["model"]] if keys is not None else {"source": None, "reason": None}
    routing["key"] = found["source"]
    if found["reason"] and found["source"] is None:
        routing["reasons"].append(found["reason"])
    if routing["mode"] != "named" and keys is not None:  # auto leaves a reliable model out for want of a key: say why, by the key's reason
        for model, band in routing["bands"].items():
            if band == "reliable" and model != routing["model"] and not keys.found(model) and keys[model]["reason"]:
                routing["reasons"].append(keys[model]["reason"])
    if off:   # a pair is proven in the condition it was measured in, with the web; without it the run is held for review, whatever the band says
        routing["proven"], routing["autonomy"] = False, "supervised"
        routing["reasons"].append("the flow runs this skill without the web its skill requires: that is not the condition it was "
                                  "measured in, so the run is supervised")
    if outside:
        routing["other"] = settings
    routing["billing"] = core._model_billing(routing["model"], routing["adapter"])
    agent =(cfg["area_agents"].get(task.get("agent")) if task is not None and task.get("agent") else None) or {}
    routing["consent"] = False
    mine = _routine_of(ctx, task)      # a task of a routine's fire: the routine's own consent (D34) decides, never the agent's (D38)
    if mine is not None:
        if routing["autonomy"] != "proven" and routing["mode"] == "named" and _routines().consent_in_force(mine, routing["model"]):
            routing["autonomy"], routing["consent"] = "consent", True
            routing["reasons"].append(f"{routing['model']} is unproven for this skill; the routine {mine['name']} carries the person's consent "
                                      "for it: its reviews are released by the agent's mode, and the run is recorded as autonomy by consent")
    elif (routing["autonomy"] != "proven" and named_by == "agent" and routing["mode"] == "named"
            and autonomy.consent_valid(agent, routing["model"])):
        routing["autonomy"], routing["consent"] = "consent", True
        routing["reasons"].append(f"{routing['model']} is unproven for this skill; the person consented to it for this agent: "
                                  "its reviews are released by the mode, and the run is recorded as autonomy by consent")
    return routing


def _route_imported(ctx: dict, skill: str, meta: dict, keys, task, requested) -> dict:
    """The routing of a task of an imported skill (package I2): every key proof.route gives, with these fixed: `proven` False,
    `autonomy` "supervised", `consent` False, `web` False, the bands empty and the checks None, because nothing here is proof.
    The model is the one named (`named`), else, for `auto`, the model with a key whose local test of the skill's current content
    is the newest (`auto`), else the project's default model or the first lab model (`fallback`): the eligibility check
    (runtime/imported.py refusals) then says there is no test on it. No routine consent (D34), no agent consent (D38) and no
    autonomous work mode (AC12) ever applies: the review of an imported run is held by autonomy.review_action. An unknown
    model is a refusal (core.OpsError, code 2)."""
    cfg = ctx["cfg"]
    word, named_by = resolve(ctx, task, requested)
    try:   # a folder that moved, was deleted or cannot be read holds this task alone: the caller reads an OpsError, never anything else
        tested = lab.imported_facts(imported.skill_dir(cfg, skill))["tested"]
    except (skill_meta.SkillError, lab.LabError, OSError, ValueError) as e:
        raise core.OpsError(f"the imported skill {skill} cannot be read now: {getattr(e, 'reason', e)}", 1) from None
    order = lab.models()
    if word not in (None, AUTO):
        try:
            model, mode = lab.resolve_model(word), "named"
        except lab.LabError as e:
            raise core.OpsError(e.reason, 2) from None
    else:
        have = [m for m in order if m in tested and (keys is None or keys.found(m))]
        if have:
            model, mode = max(have, key=lambda m: (tested[m], -order.index(m))), AUTO
        else:
            fixed = cfg.get("default_model")
            try:
                model = lab.resolve_model(fixed) if fixed and fixed != AUTO else lab.default_model()
            except lab.LabError as e:
                raise core.OpsError(e.reason, 2) from None
            mode = "fallback"
    adapter = lab.reference(model)["adapter"]
    found = keys[model] if keys is not None else {"source": None, "reason": None}
    reasons = [imported.SUPERVISED, imported.NO_WEB] if meta.get("web") else [imported.SUPERVISED]
    if found["reason"] and found["source"] is None:
        reasons.append(found["reason"])
    return {"model": model, "adapter": adapter, "web": False, "proven": False, "autonomy": "supervised", "mode": mode,
            "named_by": named_by, "source": "local", "bands": {}, "checks": {"measurement": None, "image": None},
            "reasons": reasons, "candidates": [], "outside_provider": [], "expected_cost": None,
            "key_missing": keys is not None and not keys.found(model), "key": found["source"],
            "billing": core._model_billing(model, adapter), "consent": False, "imported": True}


def _routines():
    import ops_routines      # imported when a routine's task is routed: ops_routines imports this module
    return ops_routines


def _routine_of(ctx: dict, task: dict | None):
    """The routine whose fire made the request this task belongs to, or None (a task of an ordinary request)."""
    if task is None or task.get("parent_id") is None:
        return None
    try:
        return _routines().routine_of_task(ctx, task)
    except Exception:       # a store that cannot say is not a routine's
        return None


def consent_for_review(ctx: dict, run: dict | None, agent_entry: dict | None, routed_proven: bool) -> tuple:
    """(proven, consent) for the review of a run, the two facts autonomy.review_action reads (rule 5).

    A run that recorded how its pair was released (the `autonomy` column of migration 10) is read by it: `proven` stands
    only while the skill is still proven on the model that ran (routed_proven, the proof of the run's model read now),
    and `consent` stands only while the person's consent is still in force for the agent's fixed model and mode. `supervised`
    is neither. A run that recorded none (older than the column, or a test's stand-in) is read as before: proven when the
    skill is proven now (routed_proven), no consent."""
    word = (run or {}).get("autonomy")
    if word is None:
        return bool(routed_proven), False
    if word == "proven":
        return bool(routed_proven), False
    if word == "consent":
        mine = _routine_of(ctx, core._stored(ctx, ctx["store"].task_get, run["task_id"])) if run and run.get("task_id") else None
        if mine is not None:     # the run of a routine's task: the routine's consent, not the agent's
            return False, _routines().consent_in_force(mine, (run or {}).get("model"))
        return False, autonomy.consent_valid(agent_entry, (run or {}).get("model"))
    return False, False


def models_read(ctx: dict, skill: str, today=None, keys=None, machine=None, entry=None) -> dict:
    """One skill's pairs as the pickers and the proof read show them (proof.pair_view), one for each model of the gate file:
    {"skill", "default_model", "lab_models", "pairs": [...], "recommended": the model `auto` would choose now or None,
    "checks"}. The recommendation is the cheapest reliable pair with a key, a price and a measured usage; it is a hint for the
    person and never a gate (decision D34). A read of many skills passes the one Keys it made (core._keys: the secret store is
    asked once per model in that read), the machine it looked at once (proof.route's `machine`) and the entry it read
    (proof.row); without them each is read here."""
    cfg = ctx["cfg"]
    meta = skill_meta.declared(os.path.join(core.ROOT, "skills", skill))
    table, max_days = price_table(ctx)
    entry = proof_rules.row(cfg, skill) if entry is None else entry
    keys = core._keys() if keys is None else keys
    today = today or datetime.date.today()
    chosen = proof_rules.route(cfg, skill, meta, model=AUTO, default=cfg.get("default_model"), key_found=keys.found, table=table,
                               machine=machine, entry=entry)
    return {"skill": skill, "default_model": cfg.get("default_model"), "lab_models": entry.get("lab_models") or [],
            "pairs": [{**proof_rules.pair_view(pair, table, today, max_days), "key": keys[pair["model"]]["source"]}
                      for pair in entry["pairs"]],
            "recommended": chosen["model"] if chosen["mode"] == AUTO else None, "checks": chosen["checks"]}


def band_word(line: dict) -> str:
    """The one word for a model over a set of skills: `reliable` when it is reliable for every one, `partial` when for some,
    `needs a test` when for none (or when there is no skill)."""
    total, reliable = line.get("skills") or 0, line.get("reliable") or 0
    return "reliable" if total and reliable == total else ("partial" if reliable else "needs a test")


def scope_summary(ctx: dict, skills: list, today=None) -> dict:
    """{model id: {"skills", "reliable", "community_only", "expected_cost", "band", "price"}} over the given skills, read from
    the proof entries (proof.row) and the one price table, without any check of the machine: `skills` is how many of them have
    a pair for the model, `reliable` how many of those are `reliable` on it, `community_only` how many of the reliable ones
    rest on community evidence alone (their output is reviewed), `expected_cost` the mean of the expected cost per run of the
    pairs that have one (dollars, or None), `band` band_word, `price` the model's entry of the table with its source, date,
    age and whether it is stale (or None). What the pickers show beside a model; the choice is never gated by it (D34)."""
    table, max_days = price_table(ctx)
    today = today or datetime.date.today()
    found, costs = {}, {}
    for name in skills:
        entry = proof_rules.row(ctx["cfg"], name)
        for pair in entry["pairs"]:
            view = proof_rules.pair_view(pair, table, today, max_days)
            line = found.setdefault(pair["model"], {"skills": 0, "reliable": 0, "community_only": 0, "expected_cost": None, "price": view["price"]})
            line["skills"] += 1
            if pair["band"] == "reliable":
                line["reliable"] += 1
                if pair.get("source") not in proof_rules.RELEASING:
                    line["community_only"] += 1
            if view["expected_cost"] is not None:
                costs.setdefault(pair["model"], []).append(view["expected_cost"])
    for model, line in found.items():
        line["expected_cost"] = sum(costs[model]) / len(costs[model]) if costs.get(model) else None
        line["band"] = band_word(line)
    return found


def recommend(lines) -> str | None:
    """The model a picker marks as the recommendation, from lines that carry "model", "skills", "reliable" and
    "expected_cost": the cheapest of the models that are reliable for every skill; with none of those, the cheapest of the
    models reliable for the most skills; None when no model is reliable for any skill or none has an estimate. A hint for the
    person, never a gate."""
    lines = [line for line in lines if line.get("expected_cost") is not None and line.get("reliable")]
    full = [line for line in lines if line["reliable"] == line.get("skills")]
    if not full and lines:
        best = max(line["reliable"] for line in lines)
        full = [line for line in lines if line["reliable"] == best]
    return min(full, key=lambda line: (line["expected_cost"], -line["reliable"], line["model"]))["model"] if full else None


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
