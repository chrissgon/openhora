#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The configuration's acceptance in the operations layer: who may accept a change of docs/workbench/runtime.json, and
the three operations that change or accept it.

A change of the configuration takes effect only when its hash is the accepted one (contracts/runtime.md, "The
configuration, and who may accept a change of it"). The accepted hash has one writer, `_record_acceptance`, and three
paths reach it, each under the configuration lock (ops_core._config_lock):

  accept_config   the person, in the terminal, who typed the hash after reading the file: `by: "person"`
  set_mode        a move down the order of the modes (code, because it widens nothing): `by: "code:narrowing"`
  set_mode --accept   a move up the order, set and accepted in one step by the person, in the terminal only
                  (ACCEPT_CHANNELS): `by: "person"`, and only when the file was the accepted one before the call, so
                  the one difference this accepts is the mode the command names. A configuration with any other
                  unaccepted change is refused and nothing is written: the person reads the file and runs accept-config.
  give_consent    the consent of one agent given on the page (`by: "person:page"`), on the same condition: the file was the
                  accepted one, and the hash the page read is that file's.
  set_model       the model an agent is fixed to (or `auto`, or the project's default again). Fixing a model on an
                  agent in an autonomous mode, or raising an agent with a model fixed to one, is the person's consent
                  (decisions D34 and D38): it shows autonomy.CONSENT_WARNING and is given with `consent`, a flag of its
                  own, distinct from `accept` (which accepts the hash), in the terminal; the consent is stored with
                  the agent and names the model and the mode, so changing either asks again. A move DOWN the order of
                  the modes is never withheld and never asks.
  give_consent    the same consent, given on the page: the page sends the model, the mode, the hash of the configuration
                  it read and the hash of the warning it showed; the call checks all four, writes the model and the
                  consent of that one agent and accepts that one change (`by: "person:page"`). A messaging channel and
                  the MCP mode have neither operation: they can never consent.

Functions:
  _record_acceptance(ctx, cfg, sha256, by)   record the accepted hash, who accepted it, and the state file's Checkpoints line
  write_checkpoints(cfg)                    the state file's "- Checkpoints:" line rewritten from the area agents
  accept_config(project, sha256)            the person accepts a hash
  set_mode(project, agent, mode[, accept, channel, consent])   set one area agent's autonomy mode
  set_model(project, agent, model[, accept, channel, consent])  fix one area agent's model, and record the consent that needs
  give_consent(project, agent, model, mode, config_sha256, warning_sha256[, channel])  the page's consent
  other_model(project, model[, price, ..., remove, accept])  add a model the gate file does not list to the project, or take it out

Sibling of runtime/ops.py, which exposes the operations under their names; no shell imports this file. The shared
names come from ops_core (read as `core.<name>`, at call time). It reaches no operation of ops.py.
Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import secrets
import sys

import operations
import ops_core as core
import autonomy
import ops_models
import lab
import other_models
import path_rule
import phrases
import conversation
import policy_widening
import project_config
import sources
import state_merge
import ops_google_folders
import ops_steps

ACCEPTED_BY = "config:accepted-by"  # the store's cursor that says who accepted the hash in ACCEPTED: "person" or "code:narrowing"
ACCEPT_CHANNELS = ("terminal",)     # the only channel that may pass `accept` to set_mode: the person, in the terminal
CONSENT_CHANNELS = ("terminal",)    # the only channel that may pass `consent` to set_mode and set_model; the page has give_consent
PAGE_CONSENT_BY = "person:page"     # the store's record of who accepted the hash a page's consent made


def _sha256(path: str):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def _read(path: str):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def _record_acceptance(ctx: dict, cfg: dict, sha256: str, by: str, folder: bool = True, adopt: bool = False, record: bool = True, shown: bool = False) -> dict:
    """Record sha256 as the accepted hash of cfg's file, and who accepted it, and rewrite the state file's Checkpoints
    line. The one writer of the accepted hash: accept_config (the person, in the terminal) and set_mode (code, for a
    move down the order of the modes, which widens nothing; the person, for a move up, with `accept` from the terminal)
    call it, and nothing else does. `folder` is False for a narrowing that code accepts (set_mode, a move down): a brake is
    accepted whatever the state of the sources folder, which every use of the folder checks again (limits L21 to L23). `adopt`
    (accept_config only, so the person in the terminal) lets a folder marked for another project be taken over by this one; the
    answer then carries "adopted" {"from", "to"}, the old and the new identity.
    `record` writes `config:effective`, which holds the file's own entries: what the checkout adds to them (defaults, implied groups) is applied when it is read,
    so a rewrite under a newer checkout hides nothing. `shown` belongs to accept_config alone, which listed what the file gives before the person typed its hash:
    it writes `config:team-limit`, `config:accounts` and `config:fallbacks`: the first is the limit of a team request it listed, and the others' items the checkout decides (the fallback companies in force, a stock source's terms, a consent
    word's terms version). Written by another caller, they would record as accepted what nobody was shown. Returns {"previous", "checkpoints"}."""
    adopted = None
    if folder:
        try:
            try:
                evidence = lab.local_evidence_base()
            except lab.LabError:
                evidence = None  # a checkout without its lab runs nothing: every later use of the folder asks again and needs the lab
            adopted = sources.ready_for_acceptance(cfg, evidence, adopt).get("adopted")  # limit L21: dedicated, 0700, marked for this project
        except sources.SourcesError as e:
            more = ""
            if e.code == "foreign":   # the command that takes the folder over, with the hash of the file just read
                more = ". To take it over: " + core._command("accept-config", cfg["project"], sha256=sha256, adopt_sources=True)
            raise core.OpsError(f"the configuration was not accepted: the sources folder is refused ({e}){more}", 1) from None
    previous = core._stored(ctx, ctx["store"].cursor_get, project_config.ACCEPTED)
    core._stored(ctx, ctx["store"].cursor_set, ACCEPTED_BY, by)
    if record:   # only accept_config, and a mode change when a record exists already: nothing else ends the unknown state of a project accepted before the record
        secret = _digest_key(ctx, create=True)      # the digests of both records are keyed: a name written into the file cannot be chosen to collide with one
        core._stored(ctx, ctx["store"].cursor_set, policy_widening.EFFECTIVE, policy_widening.dump(policy_widening.snapshot(cfg), secret))   # POL-1/POL-2: what the file accepted now effectively has is what the next acceptance compares with
        if shown:
            core._stored(ctx, ctx["store"].cursor_set, policy_widening.TEAM_LIMIT, policy_widening.dump_team_limit(cfg, secret))   # issue #1032: no key is recorded too, so a limit written again is listed again
            core._stored(ctx, ctx["store"].cursor_set, policy_widening.ACCOUNTS, policy_widening.dump_accounts(cfg, secret))   # FND: the accounts it names, for the same comparison
            core._stored(ctx, ctx["store"].cursor_set, policy_widening.FALLBACKS, policy_widening.dump_fallbacks(None, secret))   # S41-10: the fallback companies in force that the person was shown: the runtime sends a line to one only while this record holds it
    core._stored(ctx, ctx["store"].cursor_set, project_config.ACCEPTED, sha256)
    done = {"previous": previous, "checkpoints": write_checkpoints(cfg)}
    if adopted:
        done["adopted"] = adopted
    return done


def _digest_key(ctx: dict, create: bool = False) -> str:
    """The project's key of the digests (policy_widening.KEY), from the store; made at random when `create` and there is none (under the configuration lock,
    which every acceptance holds). Without one a read uses PENDING_SECRET, which no digest of an older record matches."""
    found = core._stored(ctx, ctx["store"].cursor_get, policy_widening.KEY)
    if found or not create:
        return found or policy_widening.PENDING_SECRET
    made = secrets.token_hex(16)
    core._stored(ctx, ctx["store"].cursor_set, policy_widening.KEY, made)
    return made


def _widening_refusal(cfg: dict, listed: list, digest) -> "core.OpsError":
    """The refusal of a file that widens a channel or a sender, or where the platform may write in the person's own accounts, and was accepted without the hash of what it widens: the list, what each gives away, and the command."""
    return core.OpsError("the file widens what a channel may do or what a listed sender may do (or where the platform may write in your accounts), and nothing was accepted. It gives, and the accepted file did not:"
                         + policy_widening.lines(listed) + "\nTo accept it, run: "
                         + core._command("accept-config", cfg["project"], sha256=cfg["sha256"], widen=digest), 1)


def _widening_of(ctx: dict, cfg: dict, row=None) -> list:
    """The widenings of this configuration over the file the person accepted last (policy_widening): read from the store's cursors."""
    got = lambda name: core._stored(ctx, ctx["store"].cursor_get, name)
    before = got(project_config.ACCEPTED) is not None
    secret = _digest_key(ctx)
    wide = (policy_widening.widening(policy_widening.baseline(got(policy_widening.EFFECTIVE), got(policy_widening.LEGACY), before), policy_widening.snapshot(cfg), secret)
            + policy_widening.account_widening(got(policy_widening.ACCOUNTS), cfg, secret))      # FND: the accounts the platform may write to
    wide += policy_widening.fallback_widening(got(policy_widening.FALLBACKS), policy_widening.snapshot(cfg), secret, wide)      # S41-10: a fallback company not shown yet
    wide += policy_widening.team_limit_widening(got(policy_widening.TEAM_LIMIT), cfg, secret)      # issue #1032
    return wide + conversation.items(cfg, got(conversation.RECORD), secret, row)      # 1b: the conversation on the messaging app


def accept_config(project: str, sha256: str, adopt_sources: bool = False, widen: str | None = None) -> dict:
    """Record the hash of the project's configuration that the person accepts, after reading the file. The only
    operation that accepts any change of it (set_mode accepts a move down the order of the modes, and, for the person
    in the terminal, the one move up it sets), and the only one that runs on a configuration that was not accepted.
    A file that gives a channel or a listed sender a group that the accepted file did not effectively give it (a grant of operations.GRANTS, or a
    group inside the channel's ceiling such as release or retry; the default for messaging, the ceiling otherwise; a sender moved to a wider profile)
    is accepted only with `widen`, the sha256 of the widening list that `config` shows (policy_widening.widening_sha256): without it the call
    stops and prints the list and the command (the hash proves no reading: whoever can run accept-config can compute it). A project accepted
    before the record of what a file effectively has is asked once for what it lists beyond the defaults.
    A Google folder given as a path ("/Documentos") is resolved to its folder id first, through the Drive provider (runtime/ops_google_folders.py); one that is missing or
    ambiguous refuses the acceptance and names the path.
    Returns {"accepted", "previous", "path", "checkpoints", "widened"}, and "google_folders" ({name: {"path", "id"}}) when the file names such a path: "widened" lists what this acceptance gave away."""
    ctx = core.context(project, check_config=False)
    cfg = ctx["cfg"]
    with core._config_lock(cfg):
        cfg = core._config_of(project)  # the file as it is now, under the lock
        if sha256 != cfg["sha256"]:
            raise core.OpsError(f"the file's hash is {cfg['sha256']} and you typed {sha256}: nothing was accepted", 1)
        resolved = ops_google_folders.resolve(cfg)      # S11: a Google folder given as a path becomes its id here; the widening below and the record are made with the ids
        cfg = ops_google_folders.with_ids(cfg, resolved)
        row = conversation.shown_row(cfg)      # 1b: read once, so that the record holds the terms that were listed
        listed = _widening_of(ctx, cfg, row)
        refused = policy_widening.fallback_refusal(listed)      # S41-10: no consent to a company that is not named
        if refused:
            raise core.OpsError(refused, 1)
        digest = policy_widening.widening_sha256(listed)
        if listed and widen != digest:
            raise _widening_refusal(cfg, listed, digest)
        ops_google_folders.keep(cfg, resolved)
        done = _record_acceptance(ctx, cfg, sha256, "person", adopt=adopt_sources, shown=True)
        # 1b: after the acceptance, because a new project has no key of the digests before it; only the person's acceptance writes this record
        record = conversation.record_text(cfg, _digest_key(ctx, create=True), row)
        if record is not None:
            core._stored(ctx, ctx["store"].cursor_set, conversation.RECORD, record)
    out = {"accepted": sha256, "previous": done["previous"], "path": cfg["path"], "checkpoints": done["checkpoints"], "widened": listed}
    if cfg.get("google_folders"):
        out["google_folders"] = cfg["google_folders"]      # each path beside the id it was resolved to
    if done.get("adopted"):
        out["sources_folder_adopted"] = done["adopted"]
    return out


def write_checkpoints(cfg: dict):
    """The state file's "- Checkpoints:" line rewritten from the area agents (autonomy.state_checkpoints): only its
    value changes, and only when the configuration has area agents and the file did not change between its read and
    the write (L12). Returns {"written", "value"}, or a text saying why nothing was written."""
    if cfg["raw"].get("area_agents") is None:
        return "no area agents are configured"
    target = os.path.join(cfg["project"], *path_rule.STATE.split("/"))
    with core._write_lock(cfg):  # inside the config lock when the acceptance calls it: config lock first, then the write lock
        if not os.path.isfile(target) or os.path.islink(target):
            return "the project has no state file"
        value = autonomy.state_checkpoints(cfg["area_agents"])
        before = _sha256(target)
        text, found = state_merge.with_checkpoints(_read(target), value)
        if not found:
            return "no line to write"
        if _sha256(target) != before:
            return "the state file changed while the line was being written; it is written at the next acceptance"
        temporary = f"{target}.{os.getpid()}.tmp"
        with open(temporary, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(temporary, target)
        return {"written": True, "value": value}


def _consent_refusal(project: str, agent: str, what: str, **command) -> "core.OpsError":
    """The refusal of a change that needs the person's consent and was not given it: the warning, once (autonomy.CONSENT_WARNING),
    and the one command that gives the consent, in the terminal, with `--consent` (the consent) and `--accept` (the hash, in
    the same step); the page draws the command with Copy and builds none, and gives the consent itself with give_consent."""
    return core.OpsError(f"{what} {autonomy.CONSENT_WARNING} To consent, run this command in the terminal: "
                         f"{core._command(command.pop('verb'), project, agent=agent, consent=True, accept=True, **command)}", 2)


def _change_agent(ctx: dict, cfg: dict, project: str, agent: str, edit, unchanged: bool, narrowing: bool, accept: bool,
                  answer: dict, person: str = "person") -> dict:
    """_change_file for one agent's entry: `edit(entry)` changes it in the copy to be written."""
    return _change_file(ctx, cfg, project, lambda raw: edit(raw["area_agents"][agent]), unchanged, narrowing, accept, answer, person)


def _change_file(ctx: dict, cfg: dict, project: str, edit, unchanged: bool, narrowing: bool, accept: bool,
                 answer: dict, person: str = "person") -> dict:
    """The locked step the operations share. Under the configuration lock the file and the accepted hash are read again:
    another change (a request at the same time, the terminal) may have finished since context() read them. The call writes
    the accepted copy plus one edit, so it goes on only when the file is still that accepted copy; else
    it writes nothing, and the caller asks again. `edit(raw)` changes the copy to be written;
    `unchanged` says the entry already holds what the call asks (nothing is written); `narrowing` says the change widens
    nothing (code accepts the new hash); `accept` is the person's, in the terminal. Returns `answer` with config_sha256,
    accepted, by, next, and checkpoints after an acceptance."""
    with core._config_lock(cfg):
        fresh = core._config_of(project)
        accepted = core._stored(ctx, ctx["store"].cursor_get, project_config.ACCEPTED)
        if fresh["sha256"] != cfg["sha256"] or accepted != cfg["sha256"]:
            raise core.OpsError("the configuration changed while this call was running: nothing was written; read it, "
                                "and ask again", 1)
        if unchanged:
            return {**answer, "config_sha256": cfg["sha256"], "accepted": True, "by": None, "next": None, "unchanged": True}
        raw = json.loads(json.dumps(fresh["raw"]))
        edit(raw)
        text = json.dumps(raw, indent=2, ensure_ascii=False) + "\n"
        new = hashlib.sha256(text.encode("utf-8")).hexdigest()  # the hash of the exact bytes written, taken before the file is replaced
        temporary = f"{cfg['path']}.{os.getpid()}.tmp"
        with open(temporary, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(temporary, cfg["path"])
        out = {**answer, "config_sha256": new, "accepted": False, "by": None,
               "next": core._command("accept-config", cfg["project"], sha256=new)}
        if narrowing or accept:
            try:
                written = project_config.load(project)
            except project_config.ConfigError as e:
                raise core.OpsError(str(e), 3) from None
            if written["sha256"] == new:  # nothing else changed the file between the write and this read
                by = "code:narrowing" if narrowing else person
                has_record = policy_widening.parse(core._stored(ctx, ctx["store"].cursor_get, policy_widening.EFFECTIVE)) is not None
                done = _record_acceptance(ctx, written, new, by, folder=not narrowing, record=has_record)
                out.update(accepted=True, by=by, next=None, checkpoints=done["checkpoints"])
            else:  # the file is not the one this call wrote: nothing is accepted, and the hash to read and accept is the file's
                out.update(config_sha256=written["sha256"],
                           next=core._command("accept-config", cfg["project"], sha256=written["sha256"]))
    return out


def set_mode(project: str, agent: str, mode: str, accept: bool = False, channel=None, consent: bool = False) -> dict:
    """Set one area agent's autonomy mode: only area_agents.<agent>.mode of runtime.json changes, and the consent stored with
    the agent (decision P1: the mode is the configuration's word). A move down the order of the modes (autonomy.MODES:
    stopped < supervised < milestones < autonomous < autonomous-with-policy) widens nothing, so code accepts the new hash at
    once, as the acceptance accept-config writes, recorded `code:narrowing`, and no operation refuses afterwards. A move up
    leaves the hash unaccepted: every operation then refuses until the person accepts it (accept-config), and `next` is the
    command, unless the person passes `accept` in the terminal: then the hash is accepted in the same locked step,
    recorded `person`, on one condition checked under the lock, that the configuration was the accepted one before
    this change (so the only difference accepted is this mode). Any other state (another unaccepted change, a file that
    moved since the call began) is refused and nothing is written: the person reads the file and runs accept-config.
    `accept` is refused (code 2, before anything is read) from any channel but ACCEPT_CHANNELS: the local page, the
    conversation and the MCP mode can never accept what widens an agent. A narrowing with `accept` behaves as without
    it. The same mode changes nothing.
    A mode that releases reviews without the person (autonomy.CONSENT_MODES) on an agent fixed to a model (decision D38)
    needs the person's consent, given by `consent`, a flag of its own (not `accept`, which accepts the hash) and the
    terminal's alone (CONSENT_CHANNELS, code 2 from any other channel), after the warning (autonomy.CONSENT_WARNING): without
    it a move up or the same mode is refused (code 2) with the warning and the command, and nothing is written. With it, the
    consent is stored with the agent, names the model and the mode, and the answer carries the warning ("warning"), which
    the terminal prints. A move DOWN is never withheld and never asks: from one consent mode to the other (autonomous-with-policy
    to autonomous) a valid consent for the higher mode is carried to the lower one; to any other mode it is dropped.
    An agent with no model fixed stores none, and a consent that no longer names the agent's model and mode is removed.
    Returns {"agent", "mode", "consent" ({"model", "mode"} as stored, or None), "config_sha256", "accepted", "by"
    ("code:narrowing", "person" or None), "next" (the command, or None)}, with "checkpoints" after an acceptance, "warning"
    when this call gave the consent and "unchanged" true when the mode was the one set. Two calls at once, or a
    call and the terminal, never overlap (_config_lock), and a call that finds the file or the accepted hash moved since it
    began writes nothing and is refused (code 1): code never accepts a widening that a stale copy of the file would bring.
    The channel's policy (operations.refusal): from the page a move down is always done and a move up only when the
    page's policy lists the group `set-mode` (refused with code 1, before the lock and any write)."""
    if accept and channel not in ACCEPT_CHANNELS:
        raise core.OpsError("a mode is set and accepted in one step only by the person, in the terminal "
                            "(set-mode --accept); here, set the mode and accept it with accept-config in the terminal", 2)
    if consent and channel not in CONSENT_CHANNELS:
        raise core.OpsError("the consent that a mode releasing reviews needs is given by the person, in the terminal "
                            "(set-mode --consent); on the page it is given with the model (give-consent)", 2)
    if agent == "runtime":   # the pseudo-agent that owns step tasks: two modes, a brake kept in the store, no configuration (ops_steps.py)
        return ops_steps.set_steps_mode(project, mode, channel)
    ctx = core.context(project)
    cfg = ctx["cfg"]
    if mode not in autonomy.MODES:
        raise core.OpsError(f"a mode is one of {', '.join(autonomy.MODES)}", 2)
    if agent not in cfg["area_agents"]:
        raise core.OpsError(f"{agent!r} is not an agent of area_agents in {cfg['path']}", 2)
    entry = cfg["area_agents"][agent]
    old = entry["mode"]
    # The page's brake (decisions M-12, M-13): a move DOWN the order of the modes is never withheld, a move up needs the group
    # `set-mode` in the page's policy. Read before the lock and before any write; the direction is known only here.
    if channel == "page" and old != mode and not autonomy.narrows(old, mode) \
            and not operations.policy_allows("set-mode", channel, cfg["channels"]):
        raise core.OpsError(operations.not_enabled("set-mode", channel), 1)
    after = {**entry, "mode": mode}
    needs = autonomy.consent_needed(after)
    down = old != mode and autonomy.narrows(old, mode)
    valid_before = autonomy.consent_valid(entry, entry.get("model"))  # the consent in force for the mode the agent is in now
    asked = False
    if needs and down:
        # A move down is never withheld and never asks: the consent for the higher consent mode follows to the lower one.
        carried = valid_before
    elif needs:
        carried = autonomy.consent_valid({**after, "consent": entry.get("consent")}, after["model"])
        if not carried and not consent:
            raise _consent_refusal(project, agent, f"{agent} is fixed to the model {after['model']}, and {mode} releases its "
                                   f"reviews without you. {ops_models.no_limit_said(cfg, after['model'])}".rstrip(), verb="set-mode", mode=mode)
        asked = not carried
    else:
        carried = False
    target = {"model": after["model"], "mode": mode} if needs and (carried or asked) else None

    def edit(raw_entry):
        raw_entry["mode"] = mode
        if target is not None:
            raw_entry["consent"] = dict(target)
        else:
            raw_entry.pop("consent", None)

    answer = {"agent": agent, "mode": mode, "consent": target}
    if target and ops_models.no_limit_said(cfg, target["model"]):
        answer["no_limit"] = ops_models.no_limit_said(cfg, target["model"])
    if asked:
        answer["warning"] = autonomy.CONSENT_WARNING
    return _change_agent(ctx, cfg, project, agent, edit, old == mode and entry.get("consent") == target, down, accept, answer)


def set_model(project: str, agent: str, model: str, accept: bool = False, channel=None, consent: bool = False) -> dict:
    """Fix one area agent to a model: only area_agents.<agent>.model of runtime.json changes, and the consent stored with the
    agent. model is a model id of the gate file (an alias is written as its id), "auto" (the agent's tasks are routed by the
    evidence and the price) or "default" (the agent keeps no model of its own: the request's, else the project's default_model
    or auto, decides).
    Fixing a model on an agent in an autonomous mode (autonomy.CONSENT_MODES) is the person's consent (decisions D34 and
    D38): the reviews of that agent's runs on a model with no reliable evidence are released by the mode, and each such run is
    recorded as autonomy by consent. It is given with `consent`, a flag of its own and distinct from `accept` (which accepts
    the hash), after the warning (autonomy.CONSENT_WARNING), in the terminal only (CONSENT_CHANNELS, code 2 from any other
    channel; the page gives it with give_consent); without it the call is refused (code 2) with the warning and the command,
    and nothing is written; with it the answer carries the warning ("warning"), which the terminal prints. The consent is
    stored with the agent and names the model and the mode: changing either asks again, and a consent that no longer names
    the agent's model and mode is removed. Like set_mode, a change that fixes a model leaves the hash unaccepted until the
    person accepts it (accept-config, or `accept` here in the terminal, on the same condition as set_mode); going back to
    the default widens nothing and is accepted by code.
    Returns {"agent", "model" (the id, "auto" or None), "consent" (what is stored: {"model", "mode"} or None),
    "config_sha256", "accepted", "by", "next"}, with "warning" when this call gave the consent and "unchanged" true when
    nothing changes."""
    if accept and channel not in ACCEPT_CHANNELS:
        raise core.OpsError("a model is fixed and accepted in one step only by the person, in the terminal "
                            "(set-model --accept); here, fix the model and accept it with accept-config in the terminal", 2)
    if consent and channel not in CONSENT_CHANNELS:
        raise core.OpsError("the consent that a model on an autonomous agent needs is given by the person, in the terminal "
                            "(set-model --consent); on the page, with give-consent", 2)
    ctx = core.context(project)
    cfg = ctx["cfg"]
    if agent not in cfg["area_agents"]:
        raise core.OpsError(f"{agent!r} is not an agent of area_agents in {cfg['path']}", 2)
    if not isinstance(model, str) or not model.strip():
        raise core.OpsError("model is a model id of the gate file, \"auto\", or \"default\"", 2)
    word = None if model == "default" else ops_models.check_word(model, cfg)
    # The page's policy: from the page, fixing a model needs the group `set-mode` (going back to the default or to auto never
    # does: it widens nothing). Read before the lock and before any write.
    if channel == "page" and word not in (None, autonomy.AUTO_MODEL) and not operations.policy_allows("set-model", channel, cfg["channels"]):
        raise core.OpsError(operations.not_enabled("set-model", channel), 1)
    entry = cfg["area_agents"][agent]
    after = {**entry}
    after.pop("model", None)
    if word is not None:
        after["model"] = word
    needs = autonomy.consent_needed(after)
    valid = needs and autonomy.consent_valid({**after, "consent": entry.get("consent")}, after["model"])
    if needs and not valid and not consent:
        raise _consent_refusal(project, agent, f"{agent} is in {entry['mode']} mode, and fixing {word} on it means its reviews are "
                               f"released without you. {ops_models.no_limit_said(cfg, word)}".rstrip(), verb="set-model", model=word)

    def edit(raw_entry):
        if word is None:
            raw_entry.pop("model", None)
        else:
            raw_entry["model"] = word
        if needs:
            raw_entry["consent"] = {"model": word, "mode": entry["mode"]}
        else:
            raw_entry.pop("consent", None)

    stored = {"model": word, "mode": entry["mode"]} if needs else None
    unchanged = entry.get("model") == word and entry.get("consent") == stored
    answer = {"agent": agent, "model": word, "consent": stored}
    if stored and ops_models.no_limit_said(cfg, word):
        answer["no_limit"] = ops_models.no_limit_said(cfg, word)
    if needs and not valid:
        answer["warning"] = autonomy.CONSENT_WARNING
    return _change_agent(ctx, cfg, project, agent, edit, unchanged, word in (None, autonomy.AUTO_MODEL), accept, answer)


def _listed_ceiling(model: str):
    """`task_ceiling_usd` of a model of the workbench's own list, the most a person may write for it; None for any other name."""
    try:
        return None if lab.outside_entry(model) else lab.reference(model).get("task_ceiling_usd")
    except lab.LabError:      # not a model: the check of the key says why
        return None


def other_model(project: str, model: str, price: str | None = None, price_source: str | None = None, limit_usd: str | None = None,
                limit_use: int | None = None, web: bool = False, remove: bool = False, accept: bool = False, channel=None) -> dict:
    """Add one model that the gate file does not list to the project, or take it out: only other_models.<model> of runtime.json changes.
    Without `accept` nothing is written: the answer shows the settings, the price a run would be limited by, what a person must know
    ("notice") and the command that accepts it ("next"). With `accept` (the terminal only) the entry is written and the hash accepted in one
    step, on the same condition as set_mode: the file was the accepted one before. `price`: other_models.parse_price; read only when
    runtime/prices.json has none for the model. The settings given replace those the model had. `remove` widens nothing, so code accepts it."""
    if channel not in ACCEPT_CHANNELS:
        raise core.OpsError("a model is added to a project in the terminal", 2)
    ctx = core.context(project)
    cfg = ctx["cfg"]
    have = cfg.get("other_models") or {}
    holders = {"agents": sorted(n for n, a in cfg["area_agents"].items() if (a.get("consent") or {}).get("model") == model),
               "routines": sorted(r["name"] for r in core._stored(ctx, ctx["store"].routines_list) if r["consent"] and r["model"] == model and r["state"] != "cancelled")}

    stops = (f"clearing the consent took the approval of {', '.join(holders['routines'])} too: such a routine starts nothing until routine-approve"
             if holders["routines"] else None)

    def clear(raw):
        for name in holders["agents"]:
            raw["area_agents"][name].pop("consent", None)

    def clear_routines():      # first, since it only narrows: such a routine is a draft until the person approves it again
        for row in core._stored(ctx, ctx["store"].routines_list):
            if row["name"] in holders["routines"]:
                core._stored(ctx, ctx["store"].routine_change, row["id"], read=core._stored(ctx, ctx["store"].routine_get, row["id"]), consent=False)
    if remove:
        if model not in have:
            raise core.OpsError(f"{model} is not in other_models of this project: there is nothing to take out", 2)
        if not (lab.outside_entry(model) or other_models.no_limit(have[model])):      # a lower amount of a listed model: nothing was given for it
            holders, stops = {"agents": [], "routines": []}, None
        clear_routines()
        return _change_file(ctx, cfg, project, lambda raw: (raw["other_models"].pop(model), clear(raw)), False, True, accept,
                            {"model": model, "removed": True, "consents_cleared": holders, "routines_stopped": stops})
    try:
        settings = {} if price is None else {"price": other_models.parse_price(price, price_source, datetime.date.today().isoformat())}
        settings.update({} if limit_usd is None else {"limit_usd": other_models.typed_limit(limit_usd)}, **({} if limit_use is None else {"limit_tokens": limit_use}))
        settings.update({"web": True} if web else {})
        most = _listed_ceiling(model)
        if most is not None and set(settings) == {"limit_usd"} and settings["limit_usd"] > most:
            raise core.OpsError(phrases.text("MODEL_LIMIT_ABOVE", cfg, model=model, ceiling=phrases.decimal(f"{most:.2f}", cfg)), 2)
        other_models.checked(core.ROOT, {**{m: have[m] for m in have if m != model}, model: settings})
    except ValueError as e:
        raise core.OpsError(str(e), 2) from None
    bare = settings.get("price") == other_models.UNKNOWN
    free = other_models.no_limit(settings)      # the person wrote 0: no amount stops a run
    if bare and limit_usd is not None and not free:
        raise core.OpsError("with --price unknown there is no limit in dollars: use --limit-use", 2)
    outside = lab.outside_entry(model)
    if outside is None:
        amount = set(settings) == {"limit_usd"} and (free or _listed_ceiling(model) is not None)      # with no ceiling there is nothing to lower
        if not amount or ops_models.check_word(model) != model:      # its full id, and the amount alone
            raise core.OpsError(f"{model} is on the workbench's own list: it needs nothing to be used, and only its limit in money can be lowered or taken away (its full id, --limit-usd <n> or 0)", 2)
        outside = lab.reference(model)
    typed = other_models.price_entry(settings)
    prices = None if bare else lab.upstream_prices(model, outside, typed) if lab.outside_entry(model) else lab.upstream_prices(model)
    if prices is None and not bare:
        lacks = lab.unpriced(model, outside, typed) if lab.outside_entry(model) else model
        zero = "_NO_LIMIT" if free else ""      # with no limit in money, --price unknown leaves no limit in tokens either: none is promised
        raise core.OpsError(phrases.text("MODEL_NO_PRICE", cfg, model=model) + " " + phrases.text("MODEL_PRICE_FORM" + zero, cfg) if lacks == model else
                            phrases.text("MODEL_NO_SMALL_PRICE" + zero, cfg, model=model, small=lacks), 1)
    # a consent was given for the model as it was: a model added again, with the web turned on or with no limit any more, asks for it again
    # A lower limit of a listed model asks nobody again: it only stops earlier
    added = lab.outside_entry(model) and (model not in have or (settings.get("web") is True and not have[model].get("web")))
    again = any(holders.values()) and bool(added or (free and not other_models.no_limit(have.get(model))))
    answer = {"model": model, "settings": settings, "price": prices[model] if prices else other_models.UNKNOWN,
              "price_from": "you" if lab.typed_price(model, settings) else "runtime/prices.json" if prices else None,
              "limit_usd": other_models.NO_LIMIT if free else (settings.get("limit_usd") or outside["task_ceiling_usd"]) if prices else None,
              "limit_tokens": settings.get("limit_tokens") or (outside["run_token_budget"] if prices is None and not free else None),
              "consents": holders, "consents_cleared": bool(again), "routines_stopped": stops if again else None, "notice": phrases.text("MODEL_ADD_NOTICE", cfg, model=model) if lab.outside_entry(model) else None}
    if free:      # what ends such a run beside the person
        asked = lab.reference(model)
        answer["time_limit"] = {"seconds_each_try": asked["timeout_seconds"], "tries": asked["retries"] + 1}
        # what a plan approved before keeps: the ceiling (every model of the list and every adapter has one), or, with a price nobody knows,
        # the number of tokens, the one thing that stops such a run
        most = outside.get("task_ceiling_usd")
        kept = phrases.text("NO_LIMIT_KEPT_TOKENS", cfg, amount=settings.get("limit_tokens") or outside["run_token_budget"]) if bare else \
            phrases.text("NO_LIMIT_KEPT_USD", cfg, amount=phrases.decimal(f"{most:.2f}", cfg) if most else "-")
        answer["no_limit"] = phrases.text("NO_LIMIT_NOTICE", cfg, model=model, tries=asked["retries"] + 1, ceiling=kept).split("\n") + ([phrases.text("NO_LIMIT_NO_PRICE", cfg)] if bare else [])
    if not accept:
        return {**answer, "written": False, "next": core._command("other-model", project, model=model, price=price, price_source=price_source,
                                                                  limit_usd=limit_usd, limit_use=limit_use, web=web, accept=True)}

    def edit(raw):
        raw.setdefault("other_models", {})[model] = settings
        if again:
            clear(raw)
    if again:
        clear_routines()
    return {**_change_file(ctx, cfg, project, edit, have.get(model) == settings, False, accept, answer), "written": True}


def give_consent(project: str, agent: str, model: str, mode: str, config_sha256: str, warning_sha256: str,
                 channel=None) -> dict:
    """The person's consent, given on the page (decision D38: on the page or in the terminal). The page shows the warning
    (autonomy.CONSENT_WARNING) and an explicit button; it sends the model, the mode, the hash of the configuration it read and
    the sha256 of the warning text it showed. The call writes the model and the consent of that one agent, accepts that one
    change (`by: "person:page"`), and nothing else, on these conditions, each refused with nothing written:
    the channel is the page (code 2: the terminal has `set-model --consent`; messaging and the MCP mode have no such operation);
    the page's policy lists the group `consent`, which `set-mode` does not imply (code 1); the warning's hash is the sha256 of the text this service holds
    (code 2: the page did not show the exact text); the model is a model id of the gate file, not `auto` or `default`
    (code 2: they need no consent); the agent exists and its mode is `mode`, one of autonomy.CONSENT_MODES (code 2: the
    consent names the mode the agent is in); config_sha256 is the hash of the configuration as it is now, and that hash is
    the accepted one (code 1 when the file moved since the page read it; code 3 when the configuration was not accepted:
    nothing is accepted here but this consent). Returns {"agent", "model", "mode", "consent" ({"model", "mode"}), "warning",
    "config_sha256", "accepted", "by" ("person:page"), "next"}, with "unchanged" true when that consent is already stored."""
    if channel != "page":
        raise core.OpsError("this consent is given on the page; in the terminal use set-model --consent (set-mode --consent for a "
                            "mode), and messaging and the MCP mode can never give it", 2)
    ctx = core.context(project)
    cfg = ctx["cfg"]
    if not operations.policy_allows("give-consent", channel, cfg["channels"]):
        raise core.OpsError(operations.not_enabled("give-consent", channel), 1)
    if warning_sha256 != autonomy.CONSENT_WARNING_SHA256:
        raise core.OpsError("the warning the page showed is not the text this service holds: nothing was written; reload the page "
                            "and read the warning again", 2)
    if agent not in cfg["area_agents"]:
        raise core.OpsError(f"{agent!r} is not an agent of area_agents in {cfg['path']}", 2)
    word = ops_models.check_word(model, cfg) if isinstance(model, str) else None
    if word in (None, autonomy.AUTO_MODEL) or model == "default":
        raise core.OpsError("a consent names a model id of the gate file; auto and default need none", 2)
    entry = cfg["area_agents"][agent]
    if mode not in autonomy.CONSENT_MODES or entry["mode"] != mode:
        raise core.OpsError(f"{agent} is in {entry['mode']} mode now and the consent names {mode!r}: a consent names the mode the "
                            f"agent is in, one of {', '.join(autonomy.CONSENT_MODES)}; nothing was written", 2)
    if config_sha256 != cfg["sha256"]:
        raise core.OpsError("the configuration changed since the page read it: nothing was written; reload the page", 1)
    stored = {"model": word, "mode": mode}

    def edit(raw_entry):
        raw_entry["model"] = word
        raw_entry["consent"] = dict(stored)

    out = _change_agent(ctx, cfg, project, agent, edit, entry.get("model") == word and entry.get("consent") == stored, False,
                        True, {"agent": agent, "model": word, "mode": mode, "consent": stored,
                               "warning": autonomy.CONSENT_WARNING,
                               **({"no_limit": ops_models.no_limit_said(cfg, word)} if ops_models.no_limit_said(cfg, word) else {})}, person=PAGE_CONSENT_BY)
    return out


if __name__ == "__main__":
    print(__doc__.strip())
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
