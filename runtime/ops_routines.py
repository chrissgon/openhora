#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The operations over routines (package P6b; decisions D23, D24, D31 to D35, findings S3, S10, I5, F4, F12) and the tick that fires them.

A routine is a flow started by a schedule, with no one at the plan card. It is created as a draft, from the terminal or the page
(from messaging only when the project's `channels.messaging` grants the group `routine-edit`, and never for a flow that holds a
networked script or that a standing effect policy covers: limit L33), and it is active only when the person has approved the sha256 of
its exact content (runtime/routines.py, `content`). It carries no mode, cap, policy or standing approval of its own: the tasks a fire
creates are the area agents' tasks, count against their daily caps and follow their modes.

A routine may have a language of its own (issue #899; runtime/language.py has the tag rule): set in the terminal or by the service, never
from a messaging app, part of the approved content only when set, and at a fire written on the request and on every task that runs a
skill. Without one the routine follows the project's `language` setting. The page approves a routine that has one only when it says it
showed it (`language_shown`).

  routines(project[, routine_id])                  the routines with their state, content, hash now and last fire; with an id, its fires and,
                                                   for a draft, what approving it needs (the preview)
  routine_create(project, name, flow, ...)         a draft; the flow must pass the flow check and take no file (nobody is there to hand one over)
  routine_change(project, routine_id, ...)         change fields; the approval is cleared and the routine is a draft again
  routine_approve(project, routine_id[, sha256, language_shown])   without sha256 a preview (the content, its hash, the consent warning when one is needed);
                                                   with it, refused unless it is the hash of the content now
  routine_pause / routine_resume / routine_cancel  the brakes; cancel is final, a routine is never deleted

tick(ctx) is what a dispatcher round calls (runtime/ops_runs.py): for each active routine, the slots due (runtime/routines.py: the
catch-up rule), and for the one to fire:
  1. the flow is read and passes the flow check again (D27); its content is recomputed and its hash must equal the approved one,
     else the routine stops and asks: a stopped routine, and one request with a question that says what differs, which messaging
     notifies like any pending decision;
  2. the dates are filled from the clock, the plan is built as for a manual request, and each task is an ordinary task of its area
     agent: the dispatcher's rules (modes, caps, kinds that may start unattended, the runtime's brake) apply to it;
  3. the fire is written once, with its request, in one transaction keyed by (routine, slot), under the claim lock (finding I5).
For `auto` the cheapest reliable pair inside the approved providers chooses each task's model; a better candidate outside them stops the
routine and asks (D35). A fixed model the lab has no evidence for runs unattended only with the routine's own consent (D34): the
warning is the agent consent's text (autonomy.CONSENT_WARNING), the consent enters the hash, a change of the model clears it, and the
agent's consent (D38) is never read for a routine's task (runtime/ops_models.py).

The shared names come from ops_core, read as `core.<name>` at call time. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import autonomy  # noqa: E402
import flow_check  # noqa: E402
import flow_files  # noqa: E402
import imported  # noqa: E402
import lab  # noqa: E402
import language as language_rules  # noqa: E402
import operations  # noqa: E402
import ops_cancel  # noqa: E402
import ops_actor  # noqa: E402
import ops_core as core  # noqa: E402
import ops_flows  # noqa: E402
import ops_instructions  # noqa: E402
import ops_language  # noqa: E402
import ops_models  # noqa: E402
import ops_waits  # noqa: E402
import phrases  # noqa: E402
import plan  # noqa: E402
import proof as proof_rules  # noqa: E402
import routines  # noqa: E402
import skill_meta  # noqa: E402
import steps  # noqa: E402

AUTO = ops_models.AUTO
DIRECT = "direct"        # the word for a model the gate file routes to no provider (proof: provider None)
FIELDS = ("flow", "params", "schedule", "model", "consent", "providers", "window_seconds", "language")


# --- the content -----------------------------------------------------------------------------------------------------------------------


def _project(ctx: dict) -> str:
    return ctx["cfg"]["project"]


def _flow(ctx: dict, name: str) -> dict:
    try:
        return flow_files.load(name, core.ROOT, _project(ctx))
    except flow_files.FlowError as e:
        raise core.OpsError(str(e), 2) from None


def effective_model(ctx: dict, record: dict) -> str:
    """The word that chooses the model of a routine's tasks: its own, else the project's default_model, else `auto`; an alias is written
    as the id it names (the hash covers the id). Written into every request a fire makes, so that no agent's fixed model decides for a
    routine. OpsError (2) when the word is no model of the gate file."""
    if record.get("model"):
        return ops_models.check_word(record["model"], ctx["cfg"])
    return _default(ctx)


class ImageUnavailable(core.OpsError):
    """The eval image cannot be looked up or is not on this machine: its digest is unknown, so a hash cannot be computed or approved.
    A fire defers its slot for it, never stops the routine."""


def _xy(skill: str) -> str:
    try:
        version = skill_meta.declared(os.path.join(core.ROOT, "skills", skill))["version"] or ""
    except skill_meta.SkillError as e:
        raise core.OpsError(str(e), 2) from None
    return ".".join(version.split(".")[:2])


def content_of(ctx: dict, record: dict, loaded: dict | None = None) -> dict:
    """The content an approval covers (routines.content) for the record as it is now, with the flow, the skills' X.Y and the image
    read now. OpsError (2) when the flow cannot be read."""
    loaded = loaded or _flow(ctx, record["flow"])
    word = effective_model(ctx, record)
    skills = {t["skill"]: _xy(t["skill"]) for t in loaded["tasks"] if "skill" in t}
    seen = lab.image()
    if not seen.get("digest"):      # docker is down, or the image is not pulled yet: a digest of None must never be hashed or approved
        raise ImageUnavailable("the eval image cannot be looked up (" + str(seen.get("problem") or "it is not on this machine; pull it: the setup step of the doctor")
                               + "): the routine's content cannot be hashed now", 3)
    return routines.content(
        schedule=record["schedule"], window_seconds=record.get("window_seconds"), flow=loaded["flow"],
        template_sha256=flow_files.template_sha256(loaded), params=record["params"], skills=skills, image=seen["digest"],
        scripts=steps.routine_slots(loaded["tasks"], core.ROOT),
        model=word, consent=bool(record.get("consent")) and word != AUTO, warning_sha256=autonomy.CONSENT_WARNING_SHA256,
        providers=record.get("providers") or [] if word == AUTO else [],
        instructions=ops_instructions.hash_of(ctx["cfg"]["project"]),   # the person's standing instructions: the file's sha256, only when it is there
        language=record.get("language"), no_money_limit=bool(_no_money_limit(ctx, word, loaded["tasks"])))


def _no_money_limit(ctx: dict, word: str, tasks: list) -> list:
    """The models with no limit in money that a routine whose tasks run on `word` may use: that one, or, for `auto`, each listed one. None when
    every task of a skill names an amount of its own, which is its limit."""
    if all(t.get("max_cost_usd") is not None for t in tasks if t.get("skill")):
        return []
    names = [word] if word != AUTO else sorted(name for name in ctx["cfg"].get("other_models") or {} if lab.outside_entry(name) is None)
    return [name for name in names if ops_models.no_limit_of(ctx["cfg"], name)]


def _preview(ctx: dict, record: dict) -> dict:
    body = content_of(ctx, record)
    return {"content": body, "sha256": routines.sha256_of(body)}


# --- the hard limit of S10 ---------------------------------------------------------------------------------------------------------------


def local_reason(ctx: dict, loaded: dict):
    """Why a flow may be made a routine, or a routine changed, only from the terminal or the page (limit L33), or None: it holds a
    step of a kind that reaches the network (Kind.networked: the project script of package P9), or it holds a skill with a side effect
    that a standing approval of its area agent covers. Computed from the checkout and the store, never from what a channel says."""
    for t in loaded["tasks"]:
        if "step" in t:
            try:
                if steps.kind_of(t["step"]).networked:
                    return f"the task {t['key']} is a {t['step']} step, which reaches the network"
            except steps.StepFailure:      # a limit refuses what it cannot read, never skips it
                return f"the task {t['key']} is a step of a kind ({t['step']}) this checkout does not have, so it cannot be shown not to reach the network"
    cfg = ctx["cfg"]
    if not cfg.get("area_agents"):
        return None
    covered = {(a.get("bounds") or {}).get("agent") for a in core._stored(ctx, ctx["store"].approvals_list, status="active", scope="standing")}
    if not covered:
        return None
    agents = plan.agent_skills(cfg, core.ROOT)
    for t in loaded["tasks"]:
        if "skill" not in t:
            continue
        try:
            effects = skill_meta.declared(os.path.join(core.ROOT, "skills", t["skill"]))["side_effects"]
            owner = plan.agent_of(t["skill"], agents)
        except (skill_meta.SkillError, ValueError):
            continue
        if effects and owner in covered:
            return f"the task {t['key']} ({t['skill']}) has a side effect that a standing approval of {owner} covers"
    return None


def _require_local(ctx: dict, channel, *flows) -> None:
    if channel in operations.ROUTINE_LOCAL_CHANNELS:
        return
    for loaded in flows:
        reason = local_reason(ctx, loaded)
        if reason:
            raise core.OpsError(f"a routine whose flow holds a networked script, or that a standing effect policy covers, is made and "
                                f"changed only in the terminal or on the page, whatever the project's policy grants: {reason}", 1)


# --- validating a record ---------------------------------------------------------------------------------------------------------------


IMPORTED_REFUSAL = ("routines of imported skills are not supported yet: a skill from outside runs only as a task the person plans "
                    "and starts, supervised (limit L84)")


def _names_imported(loaded: dict):
    """The first skill of a flow that is no skill of this checkout (a skill from outside), or None."""
    for t in loaded["tasks"]:
        if t.get("skill") and not os.path.isfile(os.path.join(core.ROOT, "skills", t["skill"], "SKILL.md")):
            return t["skill"]
    return None


def _check_runnable(ctx: dict, loaded: dict, channel: str | None) -> None:
    """A flow with a skill a run would refuse at its start is not made, changed or approved as a routine (#1439). One already
    active keeps firing: fire() plans it with refuse False, and its other tasks run."""
    for t in loaded["tasks"]:
        if t.get("skill"):
            try:
                plan.runnable(t["skill"], core.ROOT)
            except plan.NotRunnable as e:
                raise core._not_runnable(ctx["cfg"], e, channel, str(e)) from None


def _check_flow(ctx: dict, name: str, params: dict, channel: str | None = None) -> dict:
    loaded = _flow(ctx, name)
    if _names_imported(loaded):
        raise core.OpsError(f"{IMPORTED_REFUSAL}: {_names_imported(loaded)} in the flow {name}", 2)
    _check_runnable(ctx, loaded, channel)
    for t in loaded["tasks"]:
        if "step" in t:
            try:
                steps.kind_of(t["step"])
            except steps.StepFailure:
                raise core.OpsError(f"the task {t['key']} of the flow {name} is a step of a kind ({t['step']}) this checkout does not have", 2) from None
    if flow_files.file_params(loaded):
        raise core.OpsError(f"the flow {name} takes a file ({', '.join(flow_files.file_params(loaded))}): nobody is there to hand a "
                            "file over when a routine fires, so it cannot be a routine's target", 2)
    try:
        bound = flow_files.bind(loaded, params, ops_flows.now(), {})
    except (flow_files.FlowError, ValueError) as e:
        missing = getattr(e, "missing", None)
        if channel == "page" and missing:      # the page has a field, not a flag
            raise core.OpsError(phrases.text("ROUTINE_NEEDS_VALUE", ctx["cfg"], names=", ".join(missing), example=f"{missing[0]}=..."), 2) from None
        raise core.OpsError(str(e), 2) from None
    for t in bound["flow"]["tasks"]:      # PB29: the arguments a routine gives its steps are checked when it is made or changed, as a plan checks them
        if "step" in t:
            try:
                steps.kind_of(t["step"]).check(t.get("args") if t.get("args") is not None else {})
            except steps.StepFailure as e:
                raise core.OpsError(f"the task {t['key']} of the flow {name} has arguments its step refuses ({e.code} {e.field})"
                                    + (f": {e.next}" if e.next else ""), 2) from None
    found = flow_check.check(loaded, core.ROOT)
    if not found["ok"]:
        raise core.OpsError("the flow check refuses this flow as a routine's target: " + " ".join(f["sentence"] + "." for f in found["findings"])
                            + " Save a split of it (flow-save --split) or change it.", 1)
    return loaded


def _default(ctx: dict) -> str:
    """The project's default model as an id of the gate file, or `auto`."""
    return ops_models.check_word(ctx["cfg"].get("default_model") or AUTO) or AUTO


def _providers_known() -> set:
    return {lab.reference(m).get("route") or DIRECT for m in lab.models()}


def _providers_for(cfg: dict, loaded: dict) -> list:
    """What a person may choose from, sorted: the providers with a reliable model for every skill of the flow; when none serves them all, those with one for any skill; and
    every provider of the gate file when none has one."""
    each = [{pair.get("provider") or DIRECT for pair in proof_rules.row(cfg, t["skill"])["pairs"] if pair["band"] == proof_rules.RELIABLE}
            for t in loaded["tasks"] if "skill" in t and not imported.entry(cfg, t["skill"])]
    return sorted((set.intersection(*each) if each else set()) or set().union(*each) or _providers_known())


def _check_providers(word: str, providers, channel: str | None = None, cfg: dict | None = None, loaded: dict | None = None) -> list:
    known = _providers_known()
    chosen = sorted(set(providers or []))
    unknown = [p for p in chosen if p not in known]
    if unknown:
        raise core.OpsError(f"{', '.join(unknown)} is not a provider of the gate file's models; they are: {', '.join(sorted(known))}", 2)
    if word == AUTO and not chosen:
        if channel == "page":
            raise core.OpsError(phrases.text("ROUTINE_NEEDS_PROVIDER", cfg, providers=", ".join(_providers_for(cfg, loaded))), 2)
        raise core.OpsError("a routine on `auto` names the providers it may use (--provider, repeated): the cheapest reliable pair inside "
                            "them is chosen, and a better candidate outside them stops the routine and asks", 2)
    return chosen


def _schedule(old: dict | None, given: dict) -> dict:
    fields = {k: v for k, v in given.items() if v is not None}
    base = {} if (old is None or "every" in fields) else dict(old)
    try:
        return routines.check_schedule({**base, **fields})
    except ValueError as e:
        raise core.OpsError(str(e), 2) from None


def _consent_given(channel, consent, warning_sha256, word: str) -> bool:
    """Whether the routine's consent (D34) is given by this call: the terminal's flag, or the page's with the hash of the warning it
    showed; never from another channel or from a call that names none, never for `auto` (which releases only proven pairs)."""
    if not consent:
        return False
    if word == AUTO:
        raise core.OpsError("a routine on `auto` needs no consent: it releases only the pairs the evidence proves", 2)
    if channel == "page":
        if warning_sha256 != autonomy.CONSENT_WARNING_SHA256:
            raise core.OpsError("the page gives the consent with the hash of the warning it showed", 2)
    elif channel != "terminal":
        raise core.OpsError("the consent of a routine is given in the terminal or on the page, never from a messaging channel", 1)
    return True


def _language_given(channel, language):
    """The language this call gives a routine (None: none, "" included); given from a messaging app it is refused, "" included, as the
    consent is; a text that is not a tag is refused (ops_language.checked)."""
    if language is not None and channel not in operations.ROUTINE_LOCAL_CHANNELS:
        raise core.OpsError("the language of a routine cannot be set from a messaging app", 1)
    return ops_language.checked(language)


def _require_language_shown(channel, shown: str | None, language: str | None) -> None:
    """A person approves no language they were not shown. The terminal's preview prints the content, so it may say nothing;
    every other channel, and a call that names none, says which language it showed, and nothing means none."""
    given = shown or None
    if given == language or (given is None and channel == "terminal"):
        return
    if given is None:
        raise core.OpsError(f"This routine has its own language, {language}, and you were not shown it, so it was not approved. "
                            "Open the page again, check the language and approve.", 1)
    raise core.OpsError("The language shown is not the routine's language, so it was not approved. Open the routine again and check it.", 1)


# --- the operations ---------------------------------------------------------------------------------------------------------------------


def _row(ctx: dict, routine_id: int) -> dict:
    return core._stored(ctx, ctx["store"].routine_get, routine_id)


def _view(ctx: dict, record: dict) -> dict:
    out = {k: v for k, v in record.items() if k != "approved_content" and not (k == "language" and v is None)}
    try:
        shown = _preview(ctx, record)
        out.update(sha256=shown["sha256"], content=shown["content"], current=shown["sha256"] == record.get("approved_sha256"))
    except core.OpsError as e:
        out.update(sha256=None, content=None, current=False, problem=str(e))
    try:
        out["model_word"] = effective_model(ctx, record)
    except core.OpsError as e:      # a default model the gate file no longer lists is this routine's problem, not the whole list's
        out["model_word"] = None
        out.setdefault("problem", str(e))
    return out


def routines_read(project: str, routine_id: int | None = None) -> dict:
    """The routines, each with its state, its approved hash, the hash of its content now and whether they are equal, and its last fire.
    With an id: that routine with its fires (newest first) and, while it is not approved, `approve`: what approving it needs
    ({"sha256", "consent_needed", "warning", "warning_sha256", "command"}, and "no_limit", the sentence of a routine that may run with no limit in money)."""
    ctx = core.context(project)
    if routine_id is None:
        return {"routines": [_view(ctx, r) for r in core._stored(ctx, ctx["store"].routines_list)]}
    record = _row(ctx, routine_id)
    out = _view(ctx, record)
    out["fires"] = core._stored(ctx, ctx["store"].routine_fires_list, routine_id, 50)
    if record["state"] in ("draft", "stopped") and out.get("sha256"):
        needed = _consent_needed(ctx, record)
        out["approve"] = {"sha256": out["sha256"], "consent_needed": needed,
                          "warning": autonomy.CONSENT_WARNING if needed else None,
                          "warning_sha256": autonomy.CONSENT_WARNING_SHA256 if needed else None,
                          "command": core._command("routine-approve", project, routine_id=routine_id, sha256=out["sha256"])}
        if out["content"].get("no_money_limit"):      # what the hash covers, in words
            out["approve"]["no_limit"] = phrases.text("NO_LIMIT_CONSENT", ctx["cfg"], model=", ".join(_no_money_limit(ctx, out["content"]["model"], _flow(ctx, record["flow"])["tasks"])))
    return out


def _consent_needed(ctx: dict, record: dict) -> bool:
    """Whether the model is fixed and unproven for a skill of the flow, so that the routine's tasks wait at their first review
    unless the routine carries its consent (D34)."""
    try:
        word = effective_model(ctx, record)
    except core.OpsError:      # the routine's own view says why; there is no warning to show for a model that does not exist
        return False
    if word == AUTO or record.get("consent"):
        return False
    keys = core._keys()
    try:
        loaded = _flow(ctx, record["flow"])
        for skill in sorted({t["skill"] for t in loaded["tasks"] if "skill" in t}):
            meta = skill_meta.declared(os.path.join(core.ROOT, "skills", skill))
            if ops_models.route(ctx, skill, meta, keys, None, word)["autonomy"] != "proven":
                return True
    except (core.OpsError, skill_meta.SkillError):
        return False
    return False


def routine_create(project: str, name: str, flow: str, params: list | None = None, every: str | None = None, at: str | None = None,
                   weekday: int | None = None, minutes: int | None = None, model: str | None = None, providers: list | None = None,
                   window_seconds: int | None = None, consent: bool = False, warning_sha256: str | None = None,
                   language: str | None = None, channel: str | None = None) -> dict:
    """Create a routine as a draft (it fires nothing until routine_approve). `flow` is the flow (a workbench's or the project's); `params`
    its fixed arguments, "name=value" (the dates are filled at each fire); the schedule is every day at HH:MM, every week on a weekday at
    HH:MM, or every N minutes; `model` is a model id of the gate file, `auto` or nothing (the project's default); `providers` the
    approved set for `auto`; `consent` the routine's own consent for a fixed model (D34); `language` the language of its deliverables
    (none: the project's). Returns the routine and what approving it needs."""
    ctx = core.context(project)
    tag = _language_given(channel, language)
    fixed = ops_flows.parse_params(params)
    loaded = _check_flow(ctx, flow, fixed, channel)
    _require_local(ctx, channel, loaded)
    schedule = _schedule(None, {"every": every, "at": at, "weekday": weekday, "minutes": minutes})
    chosen = ops_models.check_word(model, ctx["cfg"])
    word = chosen or _default(ctx)
    given = _consent_given(channel, consent, warning_sha256, word)
    if given and chosen is None:      # the consent is for a model: the one the project's default names is written on the record
        chosen = word
    record = core._stored(ctx, ctx["store"].routine_add, name=name, flow=flow, params=fixed, schedule=schedule, model=chosen, consent=given,
                          providers=_check_providers(word, providers, channel, ctx["cfg"], loaded) if word == AUTO else [], window_seconds=window_seconds, language=tag)
    return routines_read(project, record["id"])


def routine_change(project: str, routine_id: int, flow: str | None = None, params: list | None = None, every: str | None = None,
                   at: str | None = None, weekday: int | None = None, minutes: int | None = None, model: str | None = None,
                   providers: list | None = None, window_seconds: int | None = None, consent: bool = False,
                   warning_sha256: str | None = None, language: str | None = None, channel: str | None = None) -> dict:
    """Change a routine: what is given replaces what is there. The approval is cleared and the routine is a draft until the person
    approves the new content's hash. A change of the model clears the consent unless it is given again. A `language` of "" removes the
    routine's own language; none given keeps it. `params` of None keeps the fixed arguments and an empty list
    clears them; `providers` the same for a routine on `auto`, which needs at least one. A fixed model has no providers: giving one clears them.
    What is kept (the consent, the flow, the arguments) is worked out from the routine as it was read here, so a routine that changed
    after that read is not changed: the store compares the row in its own transaction, writes nothing and says so."""
    ctx = core.context(project)
    tag = _language_given(channel, language)
    old = _row(ctx, routine_id)
    new_flow = flow or old["flow"]
    fixed = ops_flows.parse_params(params) if params is not None else old["params"]
    loaded = _check_flow(ctx, new_flow, fixed, channel)
    _require_local(ctx, channel, loaded, _flow(ctx, old["flow"]))
    fields = {"flow": new_flow, "params": fixed}
    if any(v is not None for v in (every, at, weekday, minutes)):
        fields["schedule"] = _schedule(old["schedule"], {"every": every, "at": at, "weekday": weekday, "minutes": minutes})
    if model is not None:
        fields["model"] = ops_models.check_word(model, ctx["cfg"])
    if window_seconds is not None:
        fields["window_seconds"] = window_seconds
    if language is not None:
        fields["language"] = tag
    word = fields.get("model", old["model"]) or _default(ctx)
    changed_model = "model" in fields and fields["model"] != old["model"]
    fields["consent"] = _consent_given(channel, consent, warning_sha256, word) or (bool(old["consent"]) and not changed_model and word != AUTO)
    if fields["consent"] and fields.get("model", old["model"]) is None:      # the consent is for a model: the project's default is written on the record
        fields["model"] = word
    if word == AUTO:
        fields["providers"] = _check_providers(word, providers if providers is not None else old["providers"], channel, ctx["cfg"], loaded)
    elif fields.get("model", old["model"]) is not None:
        fields["providers"] = []      # a fixed model has none; a routine that only follows the project's default keeps its set, for when that is `auto` again
    core._stored(ctx, ctx["store"].routine_change, routine_id, read=old, **fields)
    _close_stops(ctx, routine_id)
    return routines_read(project, routine_id)


def _other_hash(now: str, given: str) -> core.OpsError:
    return core.OpsError(f"the routine's content has the hash {now} now, not {given}: nothing was approved", 1)


def routine_approve(project: str, routine_id: int, sha256: str | None = None, language_shown: str | None = None,
                    channel: str | None = None) -> dict:
    """Without sha256, the preview (routines_read with the id). With it: refused unless it is the sha256 of the content now, and unless
    `language_shown` fits the content's language (_require_language_shown); then the routine is active, with that content on record,
    and a request an earlier stop left open is cancelled. A routine that changed after it was read here is not approved: the store
    compares the row in its own transaction, and the refusal says the hash of the content now."""
    ctx = core.context(project)
    record = _row(ctx, routine_id)
    if record["state"] == "cancelled":
        raise core.OpsError(f"routine {routine_id} is cancelled: it is not approved", 1)
    if sha256 is None:
        return routines_read(project, routine_id)
    if channel not in operations.ROUTINE_LOCAL_CHANNELS:      # the yes, not the look; a call that names no channel is not the terminal
        raise core.OpsError("a routine is approved in the terminal or on the page", 1)
    shown = _preview(ctx, record)
    if sha256 != shown["sha256"]:
        raise _other_hash(shown["sha256"], sha256)
    _require_language_shown(channel, language_shown, shown["content"].get("language"))
    _check_runnable(ctx, _flow(ctx, record["flow"]), channel)
    try:
        core._stored(ctx, ctx["store"].routine_approve, routine_id, sha256=sha256, by="user", content=shown["content"], read=record)
    except core.OpsError as refused:
        fresh = _row(ctx, routine_id)      # read only to word the refusal: nothing was written
        now = _view(ctx, fresh)["sha256"] if fresh["state"] != "cancelled" else None
        raise (_other_hash(now, sha256) if now and now != sha256 else refused) from None
    _close_stops(ctx, routine_id)
    return routines_read(project, routine_id)


def _close_stops(ctx: dict, routine_id: int) -> None:
    """Cancel the requests that earlier stops of the routine left open (the question of a stop): approving, changing or cancelling the
    routine answers them."""
    for fire in core._stored(ctx, ctx["store"].routine_fires_list, routine_id, 20):
        if fire["status"] == "asked" and fire["request_id"]:
            try:
                core._stored(ctx, ops_cancel.request_cancel, fire["request_id"], by="user", context=ctx)
            except core.OpsError:
                pass      # already answered, cancelled or gone


ROUTINE_MOVED_BY = "routine-moved-by:{id}"      # who made the last move of a routine (S20), beside it: no column holds it; the actor label of runtime/ops_actor.py


def routine_pause(project: str, routine_id: int, channel: str | None = None, sender: str | None = None) -> dict:
    """Pause an active routine: no slot fires while it is paused, and the slots it passes are not made up (the window is not kept). From a messaging app the sender's profile must
    cover `routine-pause` (checked here, as the bridge checks it) and the actor of the move is recorded beside the routine (`ROUTINE_MOVED_BY`)."""
    ctx = core.context(project)
    ops_actor.guard(ctx, "routine-pause", channel, sender)
    core._stored(ctx, ctx["store"].routine_move, routine_id, "pause")
    label = ops_actor.label(ctx["cfg"], channel, sender)
    if label:
        core._stored(ctx, ctx["store"].cursor_set, ROUTINE_MOVED_BY.format(id=routine_id), f"pause:{label}")
    return routines_read(project, routine_id)


def routine_resume(project: str, routine_id: int, channel: str | None = None) -> dict:
    """Resume a paused routine, in the terminal or on the page, by name. Its approval stands; a fire still compares the hash."""
    ops_actor.only_in(operations.ROUTINE_LOCAL_CHANNELS, channel, "a routine is resumed in the terminal or on the page")
    ctx = core.context(project)
    core._stored(ctx, ctx["store"].routine_move, routine_id, "resume")
    return routines_read(project, routine_id)


def routine_cancel(project: str, routine_id: int) -> dict:
    """Cancel a routine for good (a routine is never deleted; its fires stay on record)."""
    ctx = core.context(project)
    core._stored(ctx, ctx["store"].routine_move, routine_id, "cancel")
    _close_stops(ctx, routine_id)
    return routines_read(project, routine_id)


# --- the tick ----------------------------------------------------------------------------------------------------------------------------


def _since(record: dict):
    """The local time (naive) from which a routine counts its slots: its approval or its last resume, whichever is later. What passed
    while it was paused or a draft is not owed."""
    import datetime
    zone = ops_flows.now().tzinfo
    moments = []
    for key in ("approved_at", "resumed_at"):
        if record.get(key):
            moment = datetime.datetime.fromisoformat(record[key].replace("Z", "+00:00"))
            moments.append(moment.astimezone(zone).replace(tzinfo=None) if moment.tzinfo else moment)
    return max(moments) if moments else datetime.datetime.fromisoformat(record["created_at"].replace("Z", "+00:00")).astimezone(zone).replace(tzinfo=None)


def tick(ctx: dict, now=None) -> list:
    """Fire what is due. For each active routine: the slots after its newest fire row, its approval or its last resume, whichever is
    latest, up to now; the newest is fired if it is younger than the window and every older one is recorded skipped (the catch-up rule);
    all are skipped otherwise. Returns [{"routine", "slot", "status", "reason", "request"}] with status created, asked, skipped,
    deferred (the eval image cannot be looked up: no row is written, the next tick tries again) or inactive (the routine was paused,
    changed or approved again while this tick worked: nothing is written); a routine whose handling raises gives one
    {"routine", "error"} line and never keeps the others from firing."""
    now = now or ops_flows.now()
    local = now.replace(tzinfo=None)
    out = []
    for record in core._stored(ctx, ctx["store"].routines_list):
        if record["state"] != "active" or not record.get("approved_sha256"):
            continue
        try:
            out += _tick_one(ctx, record, now, local)
        except Exception as e:      # one routine's failure is its own line; the others still fire
            said = str(core.for_file(e))[:300] if isinstance(e, core.OpsError) else core.place(e)      # a refusal keeps its words, another error none (RUN-OUT-2)
            out.append({"routine": record["name"], "error": said})
    return out


def _tick_one(ctx: dict, record: dict, now, local) -> list:
    out = []
    last = record.get("last_fire") or {}
    found = routines.due(record["schedule"], last.get("slot"), _since(record), local, record.get("window_seconds"))
    if not found["fire"] and not found["skipped"]:
        return out
    for slot in found["skipped"]:
        with core._claim_lock(ctx["cfg"]):
            made = core._stored(ctx, ctx["store"].routine_fire, routine_id=record["id"], slot=slot, status="skipped",
                                approved_sha256=record["approved_sha256"],
                                reason=f"missed: not made up (the newest slot is {'fired' if found['fire'] else 'older than the window of ' + str(found['window']) + ' s'}"
                                       + (f"; {found['skipped_count']} slots were missed in all" if found["skipped_count"] > len(found["skipped"]) else "") + ")")
        if made.get("inactive"):
            return out + [{"routine": record["name"], "slot": slot, "status": "inactive", "reason": "the routine changed while this tick worked", "request": None}]
        out.append({"routine": record["name"], "slot": slot, "status": "skipped", "reason": "missed", "request": None})
    if found["fire"]:
        out.append(fire(ctx, record, found["fire"], now))
    return out


def _ask(ctx: dict, record: dict, slot: str, why: str, extra: dict | None = None, returned: str | None = None) -> dict:
    """Stop the routine and ask: one fire row `asked`, one request with a question, the routine `stopped`; under the claim lock. `why` is what the
    person reads; `returned`, when given, is the reason the tick returns instead: the dispatcher prints it into a kept file."""
    title = f"Routine {record['name']} stopped at {slot}"[:200]
    command = core._command("routine-approve", ctx["cfg"]["project"], routine_id=record["id"])
    body = (f"The routine {record['name']} did not start its tasks for the slot {slot}: {why}.\n\nIt is stopped. Read it with "
            f"`routines --id {record['id']}`, and when you accept its content as it is now, approve it: {command} (then --sha256 with the hash it prints). "
            "Answering this question only closes it; approving the routine cancels this request.")
    with core._claim_lock(ctx["cfg"]):
        made = core._stored(ctx, ctx["store"].routine_fire, routine_id=record["id"], slot=slot, status="asked", reason=why[:900],
                            approved_sha256=record["approved_sha256"],
                            question={"title": title, "body": body, "payload": {"routine": record["id"], "slot": slot, **(extra or {})}},
                            state="stopped")
    if made.get("inactive"):
        return {"routine": record["name"], "slot": slot, "status": "inactive", "reason": "the routine changed while this tick worked", "request": None}
    return {"routine": record["name"], "slot": slot, "status": "asked", "reason": returned or why, "request": made.get("request")}


def _models_for(ctx: dict, record: dict, tasks: list):
    """For `auto`: every skill task is pinned to the cheapest reliable pair inside the approved providers (its `model` is set, so that no
    default of the project or of an agent can send it elsewhere), or the sentence of why none can be: no reliable pair inside the set,
    or a better candidate that only a provider outside it offers. Returns (tasks, None) or (None, why)."""
    approved = {None if p == DIRECT else p for p in record.get("providers") or []}
    keys, chosen = core._keys(), {}
    for skill in sorted({t["skill"] for t in tasks if t.get("skill")}):
        meta = skill_meta.declared(os.path.join(core.ROOT, "skills", skill))
        inside = ops_models.route(ctx, skill, meta, keys, None, AUTO, approved=approved)
        open_ = ops_models.route(ctx, skill, meta, keys, None, AUTO)
        if open_["mode"] == AUTO and open_["model"] != inside["model"] and open_["model"] in (inside.get("outside_provider") or []):
            return None, (f"for {skill} a better candidate is {open_['model']}, from a provider the routine was not approved for "
                          f"(it may use: {', '.join(record.get('providers') or [])})")
        if inside["mode"] != AUTO:
            return None, (f"for {skill} no reliable pair with a key and a price is inside the providers the routine was approved for "
                          f"({', '.join(record.get('providers') or [])}); the model that would run otherwise is {inside['model']}")
        chosen[skill] = inside["model"]
    return [dict(t, model=chosen[t["skill"]]) if t.get("skill") else t for t in tasks], None


def fire(ctx: dict, record: dict, slot: str, now) -> dict:
    """Fire one slot of one routine, once (module text). Returns {"routine", "slot", "status": created|asked|deferred|inactive|duplicate,
    "reason", "request"}."""
    store, cfg = ctx["store"], ctx["cfg"]
    try:
        loaded = _flow(ctx, record["flow"])
        if _names_imported(loaded):
            return _ask(ctx, record, slot, f"{IMPORTED_REFUSAL}: {_names_imported(loaded)}")
        found = flow_check.check(loaded, core.ROOT)
        if not found["ok"]:
            return _ask(ctx, record, slot, "the flow check refuses the flow now: " + " ".join(f["sentence"] for f in found["findings"]))
        now_content = content_of(ctx, record, loaded)
        digest = routines.sha256_of(now_content)
        if digest != record["approved_sha256"]:
            differs = routines.differences(record.get("approved_content") or {}, now_content)
            return _ask(ctx, record, slot, "its content changed since you approved it (" + ", ".join(differs) + ")",
                        {"approved_sha256": record["approved_sha256"], "sha256": digest})
        bound = flow_files.bind(loaded, record["params"], now, {})
        ops_flows._check_sources(ctx, bound["flow"])
        agents = plan.agent_skills(cfg, core.ROOT)
        tasks = plan.from_flow(bound["flow"], core.ROOT, plan.pack_skills(cfg, core.ROOT), refuse=False)
        tasks = [dict(t) for t in tasks]
        for t in tasks:
            plan.assign(t, agents, imported=(cfg.get("imported_skills") or {}).get("skills", {}))
        word = effective_model(ctx, record)
        if word == AUTO:
            tasks, why = _models_for(ctx, record, tasks)
            if why:
                return _ask(ctx, record, slot, why)
        language = now_content.get("language")      # from the content just compared with the approved hash, never from another read
        language_rules.with_language(tasks, language)
        waits = ops_waits.for_plan(ctx, tasks, None)["store"]
    except ImageUnavailable as e:      # not the routine's fault: the slot is tried again at the next tick (and skipped if the window passes first)
        return {"routine": record["name"], "slot": slot, "status": "deferred", "reason": str(e), "request": None}
    except (core.OpsError, flow_files.FlowError, plan.PlanError, ValueError, skill_meta.SkillError, lab.LabError) as e:
        said = str(e) if isinstance(e, core.OpsError) else plan.why(e, core.place, lab.LabError)      # a plain ValueError quotes its value (RUN-OUT-2)
        begins = f"it cannot be planned now ({type(e).__name__})" if said == str(e) else "it cannot be planned now"      # a place names the type itself
        printed = f"{begins}: {core.for_file(e)}" if isinstance(e, core.OpsError) else None      # a refusal of the configuration can quote its values
        return _ask(ctx, record, slot, f"{begins}: {said}", returned=printed)
    request = {"title": f"{record['name']} · {slot}"[:200], "text": f"Routine {record['name']}, slot {slot}. Dates: today {bound['bound']['dates']['today']}, "
                                                                f"week {bound['bound']['dates']['week']} ({bound['bound']['dates']['zone']}). "
                                                                f"Next week {bound['bound']['dates']['next_week']}, from {bound['bound']['dates']['next_monday']}.",
               "flow": bound["flow"]["flow"], "tasks": tasks, "waits": waits, "model": None if word == AUTO else word, "language": language}
    with core._claim_lock(cfg):
        made = core._stored(ctx, store.routine_fire, routine_id=record["id"], slot=slot, status="created", reason=None, request=request,
                            approved_sha256=record["approved_sha256"])
    if made.get("inactive"):
        return {"routine": record["name"], "slot": slot, "status": "inactive", "reason": "the routine was paused, changed or approved again while this tick worked", "request": None}
    if not made.get("fired"):
        return {"routine": record["name"], "slot": slot, "status": "duplicate", "reason": "this slot was already fired", "request": None}
    ops_waits.rederive(ctx)
    return {"routine": record["name"], "slot": slot, "status": "created", "reason": None, "request": made["request"]}


# --- what a routine's task asks (the consent) --------------------------------------------------------------------------------------------


def routine_of_task(ctx: dict, task: dict | None):
    """The routine whose fire made the request a task belongs to, or None."""
    if task is None or task.get("parent_id") is None:
        return None
    found = ctx["store"].routine_of_request(ctx["conn"], task["parent_id"])
    return found["routine"] if found else None


def consent_in_force(record: dict | None, model) -> bool:
    """Whether a routine's own consent (D34) holds for a run on `model`: the routine is active, carries the consent, and its fixed model is
    that one. A routine on `auto` or on the default has none to give."""
    if not record or record["state"] != "active" or not record.get("consent") or not record.get("model") or record["model"] == AUTO:
        return False
    if record["model"] == model:      # the id as it was written, a model the person added included
        return True
    try:
        return lab.resolve_model(record["model"]) == model
    except lab.LabError:
        return False


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
