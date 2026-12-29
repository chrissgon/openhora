"""Tests of the routines in the operations layer (package P6b): a draft approved by the hash of its exact content, a fire on a fake clock
that creates tasks only when the hash is the approved one, what moves the hash and what does not, one fire for one slot, the catch-up
rule after an outage, the routine's own consent (and the agent's never read), `auto` inside its approved providers, the brakes, and a
flow a routine cannot take. On the stand-in tree of standin_tree.py (no model, no container, no network). Offline; invented names.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_ops_routines.py
"""
from __future__ import annotations

import datetime
import json
import os
import re

import pytest

import standin_tree as st
from interface_kit import needs_node, run_lobby_node
from test_ops_flows import (CSV, FILE_FLOW, WEB_WITH_SOURCES, csv_file, new_request, ops, ops_core, ops_flows, pending, plan,  # noqa: F401
                            tasks_of, world, write_flow)

ops_models = st.load("ops_models")
ops_routines = st.load("ops_routines")
ops_steps = st.load("ops_steps")
routines = st.load("routines")
flow_files = st.load("flow_files")
autonomy = st.load("autonomy")
lab = st.load("lab")
cli = st.load("cli")
steps = st.load("steps")
skill_meta = st.load("skill_meta")

REAL = datetime.datetime.now().astimezone().replace(second=0, microsecond=0)


class Clock:
    """The fake clock: ops_flows.now() and the store's own stamps answer REAL plus an offset the test moves. The schedule is `daily at
    (REAL + 1 hour)`, so the first slot is one hour ahead of the start."""

    def __init__(self, monkeypatch):
        self.offset = datetime.timedelta(0)
        monkeypatch.setattr(ops_flows, "now", lambda: REAL + self.offset)
        real = ops_core.store_module

        def patched():      # the store stamps what it writes (an approval, a resume) with this clock, so the tests can move through days
            module = real()
            monkeypatch.setattr(module, "utcnow", lambda: (REAL + self.offset).astimezone(datetime.timezone.utc))      # undone with the test: the module is shared
            return module
        monkeypatch.setattr(ops_core, "store_module", patched)

    def to(self, **delta):
        self.offset = datetime.timedelta(**delta)
        return REAL + self.offset


@pytest.fixture
def clock(world, monkeypatch):
    return Clock(monkeypatch)


AT = (REAL + datetime.timedelta(hours=1)).strftime("%H:%M")
OTHER_AT = (REAL + datetime.timedelta(hours=3)).strftime("%H:%M")      # never AT: a change to it is always a change, at any hour the test runs (a fixed "23:59" equalled AT at 22:59)
SLOT = (REAL + datetime.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")


def ctx_of(world):
    return ops_core.context(world["path"])


def make(world, flow="demo", model="m", **extra):
    kw = dict(name=extra.pop("name", "morning"), flow=flow, every="day", at=AT, model=model, channel="terminal")
    kw.update(extra)
    return ops.routine_create(world["path"], **kw)


def approve(world, routine_id):
    shown = ops.routine_approve(world["path"], routine_id)
    return ops.routine_approve(world["path"], routine_id, shown["approve"]["sha256"], channel="terminal")


def tick(world, now):
    return ops_routines.tick(ctx_of(world), now)


def routine(world, routine_id):
    return ctx_of(world)["store"].routine_get(ctx_of(world)["conn"], routine_id)


def fires(world, routine_id):
    ctx = ctx_of(world)
    return ctx["store"].routine_fires_list(ctx["conn"], routine_id)


# --- a draft, and its approval by the hash of its exact content -----------------------------------------------------------------------


def test_a_routine_is_a_draft_that_fires_nothing_until_the_hash_of_its_exact_content_is_approved(world, clock):
    made = make(world)
    assert made["state"] == "draft" and made["approve"]["sha256"] == made["sha256"] and made["approve"]["consent_needed"] is False
    assert made["content"]["schedule"] == {"every": "day", "at": AT, "window_seconds": 86400} and made["content"]["scripts"] == []
    assert made["content"]["flow"]["name"] == "demo" and set(made["content"]["skills"]) == {"demo-asks", "demo-writes"}
    assert tick(world, clock.to(days=3)) == []                                          # a draft is not ticked
    with pytest.raises(ops_core.OpsError, match="has the hash .* now, not " + "0" * 64 + ": nothing was approved"):
        ops.routine_approve(world["path"], made["id"], "0" * 64, channel="terminal")
    approved = ops.routine_approve(world["path"], made["id"], made["sha256"], channel="terminal")
    assert approved["state"] == "active" and approved["approved_sha256"] == made["sha256"] and approved["current"] is True
    changed = ops.routine_change(world["path"], made["id"], at=OTHER_AT)
    assert changed["state"] == "draft" and changed["approved_sha256"] is None, "a change clears the approval"
    assert changed["sha256"] != made["sha256"]


def test_a_routine_takes_a_flow_that_exists_passes_the_check_and_takes_no_file(world, clock):
    write_flow(world, "survey-file", FILE_FLOW)
    with pytest.raises(ops_core.OpsError, match="takes a file \\(survey\\): nobody is there to hand a file over"):
        make(world, flow="survey-file")
    write_flow(world, "survey-web", WEB_WITH_SOURCES)
    with pytest.raises(ops_core.OpsError, match="the flow check refuses this flow as a routine's target.*requires the web"):
        make(world, flow="survey-web", params=["topic=dental"])
    with pytest.raises(ops_core.OpsError, match="no flow file"):
        make(world, flow="missing")
    ops.flow_save(world["path"], "survey-split", flow="survey-web", split=True)
    with pytest.raises(ops_core.OpsError, match="needs a value for topic"):
        make(world, flow="survey-split")
    assert make(world, flow="survey-split", params=["topic=dental"], name="split")["content"]["flow"]["params"] == {"topic": "dental"}
    for bad, word in ((dict(every="week"), "exactly"), (dict(every="minutes", minutes=25, at=None), "divides 1,440"), (dict(at="25:00"), "HH:MM"),
                      (dict(every=None, at=None), "says every")):
        with pytest.raises(ops_core.OpsError, match=word):
            make(world, name="other", **bad)
    with pytest.raises(ops_core.OpsError, match="a routine's name is lowercase words"):
        make(world, name="Not A Name")
    with pytest.raises(ops_core.OpsError, match="there is a routine named morning"):
        make(world)
        make(world)


# --- a fire --------------------------------------------------------------------------------------------------------------------------


def test_a_fire_with_the_approved_hash_creates_the_request_and_its_tasks_once_with_the_dates_filled(world, clock):
    write_flow(world, "daily-demo", {"flow": "daily-demo", "title": "Daily", "tasks": [
        {"key": "market", "skill": "demo-asks", "title": "Market of {today}", "text": "Do the market analysis for {week} (today is {today})."}]})
    made = make(world, flow="daily-demo")
    approve(world, made["id"])
    assert tick(world, clock.to(minutes=30)) == []                                      # the slot has not come
    [one] = tick(world, clock.to(minutes=61))
    assert one["status"] == "created" and one["slot"] == SLOT and one["routine"] == "morning"
    rows = tasks_of(world, one["request"])
    ctx = ctx_of(world)
    request = ctx["store"].task_get(ctx["conn"], one["request"])
    today = (REAL + datetime.timedelta(minutes=61)).date().isoformat()
    assert rows["market"]["state"] == "ready" and today in rows["market"]["title"] and request["flow"] == "daily-demo"
    assert request["model"] == "m" and "morning" in request["title"]
    assert tick(world, clock.to(minutes=62)) == [] and len(fires(world, made["id"])) == 1, "the slot is done: the next tick has nothing"
    assert routine(world, made["id"])["state"] == "active"


def test_two_fires_of_one_slot_create_tasks_once(world, clock):
    made = make(world)
    approve(world, made["id"])
    ctx = ctx_of(world)
    record = {**routine(world, made["id"]), "last_fire": None}
    first = ops_routines.fire(ctx, record, SLOT, clock.to(minutes=61))
    second = ops_routines.fire(ctx, record, SLOT, clock.to(minutes=62))
    assert first["status"] == "created" and second["status"] == "duplicate" and second["request"] is None
    requests = [t for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] is None]
    assert len(requests) == 1 and len(fires(world, made["id"])) == 1


def test_a_missed_slot_is_run_once_inside_the_window_skipped_and_noted_outside_it_and_never_once_per_missed_slot(world, clock):
    made = make(world, name="inside")
    late = make(world, name="outside", window_seconds=3600)
    approve(world, made["id"])
    approve(world, late["id"])
    out = tick(world, clock.to(days=3, hours=3))                                        # a three-day outage; the newest slot is two hours old
    mine = [o for o in out if o["routine"] == "inside"]
    assert [o["status"] for o in mine].count("created") == 1 and [o["status"] for o in mine].count("skipped") == 3
    rows = fires(world, made["id"])
    assert sorted(f["status"] for f in rows) == ["created", "skipped", "skipped", "skipped"] and "missed" in rows[1]["reason"]
    assert len([t for t in ctx_of(world)["store"].tasks_list(ctx_of(world)["conn"]) if t["parent_id"] is None]) == 1
    outside = [o for o in out if o["routine"] == "outside"]                             # its window is an hour: nothing is made up
    assert outside and {o["status"] for o in outside} == {"skipped"}
    assert all(f["status"] == "skipped" for f in fires(world, late["id"])) and "older than the window of 3600 s" in fires(world, late["id"])[0]["reason"]
    assert tick(world, clock.to(days=3, hours=4)) == [], "what was skipped is not tried again"


def test_a_routine_paused_from_a_messaging_app_records_who_paused_it_and_a_sender_without_the_group_changes_nothing(world, clock):
    """Slice S20 (review round): the pause asked in words is guarded as the bridge guards it, and its actor is kept beside the routine."""
    from test_ops_natural import KEY, PROFILES, SENDERS, with_senders
    with_senders(world)
    made = make(world)
    approve(world, made["id"])
    with pytest.raises(ops_core.OpsError):
        ops.routine_pause(world["path"], made["id"], channel="messaging", sender=KEY["plain"])      # the profile `plain` holds read and talk only
    assert ops.routines_read(world["path"], made["id"])["state"] == "active"
    PROFILES["owner"].append("routine-brakes")
    try:
        from test_ask import accept
        accept(world["path"], policies=PROFILES, messaging={"senders": SENDERS})
        assert ops.routine_pause(world["path"], made["id"], channel="messaging", sender=KEY["owner"])["state"] == "paused"
    finally:
        PROFILES["owner"].remove("routine-brakes")
    ctx = ctx_of(world)
    assert ctx["store"].cursor_get(ctx["conn"], ops_routines.ROUTINE_MOVED_BY.format(id=made["id"])) == f"pause:messaging:telegram:owner:{KEY['owner'].split(':')[1]}"


def test_a_paused_routine_fires_nothing_and_makes_up_nothing_a_cancelled_one_never_returns(world, clock):
    made = make(world)
    approve(world, made["id"])
    assert ops.routine_pause(world["path"], made["id"])["state"] == "paused"
    assert tick(world, clock.to(days=2)) == [] and fires(world, made["id"]) == []
    assert ops.routine_resume(world["path"], made["id"], channel="terminal")["state"] == "active"
    assert ops.routine_cancel(world["path"], made["id"])["state"] == "cancelled"
    assert tick(world, clock.to(days=3)) == []
    with pytest.raises(ops_core.OpsError, match="is cancelled"):
        ops.routine_approve(world["path"], made["id"], "0" * 64, channel="terminal")
    with pytest.raises(ops_core.OpsError, match="is cancelled"):
        ops.routine_change(world["path"], made["id"], at="01:00")
    with pytest.raises(ops_core.OpsError, match="cancelled"):
        ops.routine_resume(world["path"], made["id"], channel="terminal")


# --- what moves the hash, and what does not ------------------------------------------------------------------------------------------


def stopped(world, clock, text_part):
    [one] = tick(world, clock.to(minutes=61))
    assert one["status"] == "asked" and text_part in one["reason"], one
    return one


def approved_routine(world, **extra):
    made = make(world, **extra)
    approve(world, made["id"])
    return made["id"]


def test_a_changed_flow_template_stops_the_routine_and_asks_with_a_question_that_messaging_notifies(world, clock):
    write_flow(world, "daily-demo", {"flow": "daily-demo", "title": "Daily", "tasks": [
        {"key": "market", "skill": "demo-asks", "title": "Market", "text": "Do the market analysis."}]})
    rid = approved_routine(world, flow="daily-demo")
    write_flow(world, "daily-demo", {"flow": "daily-demo", "title": "Daily", "tasks": [
        {"key": "market", "skill": "demo-asks", "title": "Market", "text": "Do the market analysis, and more."}]})
    one = stopped(world, clock, "the flow's template")
    assert routine(world, rid)["state"] == "stopped" and fires(world, rid)[0]["status"] == "asked"
    ctx = ctx_of(world)
    [question] = [p for p in ctx["store"].pending_list(ctx["conn"], "open") if p["task_id"] == one["request"]]
    assert question["kind"] == "question" and "stopped at" in question["title"] and "routine-approve" in question["body"]
    assert question["payload"]["routine"] == rid
    assert tasks_of(world, one["request"]) == {}, "no task was created"
    assert tick(world, clock.to(days=3)) == [], "a stopped routine is not ticked"
    shown = ops.routine_approve(world["path"], rid)
    assert shown["state"] == "stopped" and shown["approve"]["sha256"] != shown["approved_sha256"]
    ops.routine_approve(world["path"], rid, shown["approve"]["sha256"], channel="terminal")
    assert routine(world, rid)["state"] == "active"
    assert ctx["store"].task_get(ctx["conn"], one["request"])["state"] == "cancelled", "approving cancels the request of the stop"
    assert [o["status"] for o in tick(world, clock.to(days=3, minutes=61))] == ["created"]


def test_a_routine_approved_under_content_version_1_stops_at_its_next_slot_and_asks_never_firing_on_the_old_hash(world, clock):
    rid = approved_routine(world)
    ctx = ctx_of(world)
    now = routine(world, rid)["approved_content"]
    assert now["version"] == 2 and "flow" in now and "workflow" not in now
    old = {key: value for key, value in now.items() if key != "flow"}      # the same routine as version 1 stored it: the key was `workflow`
    old["version"], old["workflow"] = 1, now["flow"]
    ctx["conn"].execute("UPDATE routines SET approved_content = ?, approved_sha256 = ? WHERE id = ?",
                        (json.dumps(old), routines.sha256_of(old), rid))
    ctx["conn"].commit()
    assert routine(world, rid)["approved_sha256"] == routines.sha256_of(old), "the old hash is what the record holds"
    one = stopped(world, clock, "the format of the approved content (version 1 to 2)")
    assert "the flow's template" not in one["reason"] and "the schedule" not in one["reason"], "only the format differs"
    assert routine(world, rid)["state"] == "stopped" and fires(world, rid)[0]["status"] == "asked"
    assert tasks_of(world, one["request"]) == {}, "no task was created on the old hash"
    shown = ops.routine_approve(world["path"], rid)
    ops.routine_approve(world["path"], rid, shown["approve"]["sha256"], channel="terminal")
    assert routine(world, rid)["state"] == "active" and routine(world, rid)["approved_content"]["version"] == 2


def set_version(world, skill, version):
    path = world["tree"] / "skills" / skill / "SKILL.md"
    text = path.read_text(encoding="utf-8")
    import re
    path.write_text(re.sub(r'version: "[0-9.]+"', f'version: "{version}"', text), encoding="utf-8")


def test_a_change_of_a_skills_x_y_stops_it_and_a_z_change_does_not(world, clock):
    rid = approved_routine(world)
    set_version(world, "demo-writes", "0.1.1")                                          # Z
    [fired] = tick(world, clock.to(minutes=61))
    assert fired["status"] == "created"
    set_version(world, "demo-writes", "0.2.0")                                          # Y
    [asked] = tick(world, clock.to(days=1, minutes=61))
    assert asked["status"] == "asked" and "the version of demo-writes (0.1 to 0.2)" in asked["reason"]
    assert routine(world, rid)["state"] == "stopped"


def test_a_changed_eval_image_stops_it(world, clock, monkeypatch):
    approved_routine(world)
    monkeypatch.setattr(lab, "image", lambda: {"name": "standin", "digest": "sha256:" + "9" * 64, "platform": "linux/arm64"})
    stopped(world, clock, "the eval image")


def test_a_new_version_of_a_source_does_not_stop_it(world, clock):
    write_flow(world, "with-source", {"flow": "with-source", "title": "With a source", "tasks": [
        {"key": "reading", "skill": "demo-writes", "title": "Read", "text": "Read the survey.", "sources": ["survey"]}]})
    ops.source_import(world["path"], "survey", file=csv_file(world))
    approved_routine(world, flow="with-source")
    [first] = tick(world, clock.to(minutes=61))
    assert first["status"] == "created"
    ops.source_import(world["path"], "survey", file=csv_file(world, "survey2.csv", CSV + "fig,9.99\n"))
    [second] = tick(world, clock.to(days=1, minutes=61))
    assert second["status"] == "created" and tasks_of(world, second["request"])["reading"]["sources"] == ["survey"]


def test_the_default_model_the_routine_follows_is_part_of_what_it_approved(world, clock):
    path = world["project"] / "docs" / "workbench" / "runtime.json"

    def default_model(word):
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["default_model"] = word
        path.write_text(json.dumps(raw), encoding="utf-8")
        ops.accept_config(world["path"], ops.project_config.load(world["path"])["sha256"])
    default_model("m")
    rid = approved_routine(world, model=None)
    assert routine(world, rid)["model"] is None and ops.routines_read(world["path"])["routines"][0]["model_word"] == "m"
    default_model("fm")
    stopped(world, clock, "the model")


def test_the_flow_failing_the_check_stops_the_routine_at_the_fire_as_it_would_at_the_save(world, clock):
    write_flow(world, "daily-demo", {"flow": "daily-demo", "title": "Daily", "tasks": [
        {"key": "market", "skill": "demo-writes", "title": "Market", "text": "Do it."}]})
    approved_routine(world, flow="daily-demo")
    write_flow(world, "daily-demo", {"flow": "daily-demo", "title": "Daily", "tasks": [
        {"key": "market", "skill": "demo-web", "title": "Market", "text": "Do it.", "sources": ["survey"]}]})
    stopped(world, clock, "the flow check refuses the flow now")


# --- the model: auto inside the approved providers, a fixed one with the routine's own consent ---------------------------------------------


def test_auto_needs_the_providers_it_may_use_and_chooses_inside_them_and_a_better_candidate_outside_them_stops_it(world, clock, monkeypatch):
    with pytest.raises(ops_core.OpsError, match="names the providers it may use"):
        make(world, model="auto")
    with pytest.raises(ops_core.OpsError, match="is not a provider of the gate file's models"):
        make(world, model="auto", providers=["nowhere"])
    made = make(world, model="auto", providers=["direct"])
    assert made["content"]["providers"] == ["direct"] and made["content"]["model"] == "auto"
    approve(world, made["id"])
    calls = []

    def route(ctx, skill, meta, keys, task=None, requested=None, approved=None):
        calls.append((skill, approved))
        return {"mode": "auto", "model": "m", "outside_provider": [], "autonomy": "proven"}
    monkeypatch.setattr(ops_models, "route", route)
    [one] = tick(world, clock.to(minutes=61))
    assert one["status"] == "created" and any(a == {None} for _, a in calls) and any(a is None for _, a in calls)     # inside the set, and open
    tasks = tasks_of(world, one["request"])
    ctx = ctx_of(world)
    assert all(t["model"] == "m" for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] == one["request"])
    assert tasks and ctx["store"].task_get(ctx["conn"], one["request"])["model"] is None

    def better_outside(ctx, skill, meta, keys, task=None, requested=None, approved=None):
        if approved is not None:
            return {"mode": "auto", "model": "m", "outside_provider": ["fm"], "autonomy": "proven"}
        return {"mode": "auto", "model": "fm", "outside_provider": [], "autonomy": "proven"}
    monkeypatch.setattr(ops_models, "route", better_outside)
    [asked] = tick(world, clock.to(days=1, minutes=61))
    assert asked["status"] == "asked" and "a better candidate is fm, from a provider the routine was not approved for" in asked["reason"]
    assert routine(world, made["id"])["state"] == "stopped"


def unproven(world):
    """The stand-in skills are proven on the model `m` and not on `fm`."""
    return "fm"


def test_the_routines_own_consent_releases_a_fixed_unproven_model_and_the_agents_consent_never_does(world, clock):
    fixed = unproven(world)
    made = make(world, model=fixed)
    assert made["approve"]["consent_needed"] is True and made["approve"]["warning"] == autonomy.CONSENT_WARNING
    assert made["approve"]["warning_sha256"] == autonomy.CONSENT_WARNING_SHA256, "the warning is P3's constant, whole"
    approve(world, made["id"])
    [one] = tick(world, clock.to(minutes=61))
    rows = tasks_of(world, one["request"])
    ctx = ctx_of(world)
    meta = skill_meta.declared(os.path.join(str(world["tree"]), "skills", "demo-asks"))
    task = ctx["store"].task_get(ctx["conn"], rows["market"]["id"]) if "market" in rows else next(iter(rows.values()))
    routing = ops_models.route(ctx, "demo-asks", meta, None, task)
    assert routing["model"] == fixed and routing["autonomy"] == "supervised" and routing["consent"] is False, "an unproven pair, no consent: reviewed"
    # the agent's consent (D38), given for this very model, is not read for a routine's task
    agent_cfg = {"business": {"pack": "biz", "mode": "autonomous", "model": fixed, "consent": {"model": fixed, "mode": "autonomous"},
                              "max_runs_per_day": 50}}
    ctx["cfg"]["area_agents"] = {"business": autonomy.agents(agent_cfg)["business"]}
    again = ops_models.route(ctx, "demo-asks", meta, None, dict(task, agent="business"))
    assert again["autonomy"] == "supervised" and again["consent"] is False
    # the routine's own consent: the flag in the terminal; it enters the hash and a new approval is needed
    before = ops.routine_approve(world["path"], made["id"])["sha256"]
    changed = ops.routine_change(world["path"], made["id"], consent=True, channel="terminal")
    assert changed["consent"] == 1 and changed["state"] == "draft" and changed["sha256"] != before
    approve(world, made["id"])
    [two] = tick(world, clock.to(days=1, minutes=61))
    task2 = next(t for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] == two["request"])
    yes = ops_models.route(ctx, "demo-asks", meta, None, task2)
    assert yes["autonomy"] == "consent" and yes["consent"] is True and any("carries the person's consent" in r for r in yes["reasons"])
    # a review of such a run is released by the routine's consent, and held when the routine no longer carries it
    run = {"task_id": task2["id"], "autonomy": "consent", "model": fixed}
    assert ops_models.consent_for_review(ctx, run, None, False) == (False, True)
    ops.routine_pause(world["path"], made["id"])
    assert ops_models.consent_for_review(ctx, run, None, False) == (False, False)
    # changing the model asks for the consent again
    ops.routine_resume(world["path"], made["id"], channel="terminal")
    moved = ops.routine_change(world["path"], made["id"], model="m")
    assert moved["consent"] == 0 and moved["content"]["consent"] == {"given": False}
    back = ops.routine_change(world["path"], made["id"], model=fixed)
    assert back["consent"] == 0, "the consent did not come back with the model"


def test_the_consent_is_given_in_the_terminal_or_on_the_page_with_the_warning_and_never_from_messaging_or_for_auto(world, clock):
    with pytest.raises(ops_core.OpsError, match="never from a messaging channel"):
        make(world, model="fm", consent=True, channel="messaging")
    with pytest.raises(ops_core.OpsError, match="with the hash of the warning it showed"):
        make(world, model="fm", consent=True, channel="page")
    with pytest.raises(ops_core.OpsError, match="needs no consent"):
        make(world, model="auto", providers=["direct"], consent=True)
    page = make(world, model="fm", consent=True, warning_sha256=autonomy.CONSENT_WARNING_SHA256, channel="page")
    assert page["consent"] == 1 and page["content"]["consent"] == {"given": True, "warning_sha256": autonomy.CONSENT_WARNING_SHA256}


@pytest.mark.parametrize("channel", [None, "", "chat", "mcp", "Terminal"])
def test_a_call_that_does_not_name_the_terminal_or_the_page_gives_nothing_that_is_the_persons(world, clock, channel):
    """The consent, the language and its yes: a caller that names no channel is not taken for the terminal (as `other-model`, `set-mode`)."""
    with pytest.raises(ops_core.OpsError, match="given in the terminal or on the page"):
        make(world, name="other", model="fm", consent=True, channel=channel)
    made = make(world, model="fm", language="pt-BR")
    for change, words in (({"consent": True}, "given in the terminal or on the page"), ({"language": "es"}, "cannot be set"), ({"language": ""}, "cannot be set")):
        with pytest.raises(ops_core.OpsError, match=words):
            ops.routine_change(world["path"], made["id"], channel=channel, **change)
    plain = make(world, name="plain")      # with no language of its own there is nothing else to stop it
    for one in (made, plain):
        with pytest.raises(ops_core.OpsError, match="is approved in the terminal or on the page"):
            ops.routine_approve(world["path"], one["id"], one["sha256"], channel=channel)
        assert ops.routine_approve(world["path"], one["id"], channel=channel)["sha256"] == one["sha256"], "a look is never refused"
        assert routine(world, one["id"])["state"] == "draft"
    now = routine(world, made["id"])
    assert (now["state"], now["consent"], now["language"]) == ("draft", 0, "pt-BR") and len(ops.routines_read(world["path"])["routines"]) == 2


def test_a_proven_pair_needs_no_consent_and_a_run_on_it_is_proven(world, clock):
    made = make(world, model="m")
    assert made["approve"]["consent_needed"] is False
    approve(world, made["id"])
    [one] = tick(world, clock.to(minutes=61))
    ctx = ctx_of(world)
    task = next(t for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] == one["request"])
    meta = skill_meta.declared(os.path.join(str(world["tree"]), "skills", task["skill"]))
    assert ops_models.route(ctx, task["skill"], meta, None, task)["autonomy"] == "proven"


# --- the kinds of step a fire may start --------------------------------------------------------------------------------------------------


def test_a_step_of_a_kind_that_is_not_unattended_is_held_for_the_person_whatever_made_the_task(world, clock, monkeypatch):
    kind = steps.Kind(name="by-hand", order=("go",), executors={"go": lambda ctx, state: {}}, unattended=False)
    monkeypatch.setitem(steps.REGISTRY, "by-hand", kind)
    write_flow(world, "with-steps", {"flow": "with-steps", "title": "Steps", "tasks": [
        {"key": "pull", "step": "by-hand", "title": "Pull", "args": {}},
        {"key": "refresh", "step": "ingest", "title": "Refresh", "args": {"source": "survey"}}]})
    approved_routine(world, flow="with-steps")
    [one] = tick(world, clock.to(minutes=61))
    assert one["status"] == "created"
    ctx = ctx_of(world)
    rows = {t["key"]: t for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] == one["request"]}
    assert ops_steps.held_reason(ctx, rows["pull"]) == "start it by hand" and ops_steps.held_reason(ctx, rows["refresh"]) is None


# --- the round and the page ------------------------------------------------------------------------------------------------------------------


def test_the_dispatchers_round_carries_the_fire_and_a_failure_of_a_routine_never_stops_it(world, clock, monkeypatch):
    approved_routine(world)
    ctx = ctx_of(world)
    ops_runs = st.load("ops_runs")
    clock.to(minutes=61)
    [one] = ops_runs._fire_routines(ctx)
    assert one["status"] == "created"
    for error, said in ((RuntimeError("Zanzibar owes us"), r"internal error: RuntimeError at ops_runs\.py:\d+ > .+"), (ops_core.OpsError("the routine is paused", 1), "the routine is paused"),
                        (ops_core.OpsError("runtime.json: Zanzibar", 3), re.escape(ops_core.NOT_CONFIGURED))):      # RUN-OUT-3: the dispatcher prints it into a kept file
        monkeypatch.setattr(ops_routines, "tick", lambda *a, e=error, **k: (_ for _ in ()).throw(e))
        [one] = ops_runs._fire_routines(ctx)
        assert set(one) == {"error"} and re.fullmatch(said, one["error"]), one


def test_the_lapsed_questions_that_cannot_be_read_and_a_push_that_breaks_leave_no_message(world, monkeypatch):
    """RUN-OUT-3: the first is printed by the dispatcher into a kept file, the second is in the answer of a run."""
    ops_runs, ctx = st.load("ops_runs"), ctx_of(world)

    def breaks(*_args, **_kwargs):
        raise KeyError("Zanzibar owes us")
    monkeypatch.setattr(ops_runs, "_now_iso", breaks)
    [lapsed] = ops_runs._lapse_waits(ctx)
    long = "the routine is paused " * 15      # longer than the 300 the place was once cut to
    for error, kept in ((ops_core.OpsError(long, 1), long), (ops_core.OpsError("runtime.json: Zanzibar", 3), ops_core.NOT_CONFIGURED)):
        monkeypatch.setattr(ops_runs, "_now_iso", lambda e=error: (_ for _ in ()).throw(e))
        assert ops_runs._lapse_waits(ctx) == [{"error": kept}]
    monkeypatch.setattr(ops_runs.documents, "push", breaks)
    [failed] = ops_runs._push_after_run(ctx, {"returned": [{"path": "docs/a.md", "class": "document"}]})["failed"]
    assert failed["path"] == "docs/a.md"
    for said in (lapsed["error"], failed["reason"]):
        assert re.fullmatch(r"internal error: KeyError at ops_runs\.py:\d+ > test_ops_routines\.py:\d+", said), said


def test_a_failed_push_keeps_the_words_of_the_documents_and_of_the_store(world, monkeypatch):
    """RUN-OUT-3: neither is an OpsError, and both say what the person acts on; a failed push is told to whoever typed the run, a dispatcher's child keeps a count."""
    ops_runs, ctx = st.load("ops_runs"), ctx_of(world)
    errors = (ops_runs.documents.DocumentsError("failed", "demo-writes: the runtime manifest is not valid JSON"),
              ops_runs.documents.DocumentsError("not configured", "the variable of the provider's token is not set"), ctx["store"].StoreError("no database: run init first"))
    configuration = ops_core.OpsError("runtime.json: Zanzibar", 3)      # it can quote the configuration's values: the fixed sentence, as everywhere for_file answers
    for error, said in [*((e, str(e)) for e in errors), (configuration, ops_core.NOT_CONFIGURED)]:
        monkeypatch.setattr(ops_runs.documents, "push", lambda *a, e=error, **k: (_ for _ in ()).throw(e))
        assert ops_runs._push_after_run(ctx, {"returned": [{"path": "docs/a.md", "class": "document"}]})["failed"] == [{"path": "docs/a.md", "reason": said}]


def test_the_list_says_for_each_routine_whether_its_hash_is_the_approved_one_and_its_last_fire(world, clock):
    rid = approved_routine(world)
    [row] = ops.routines_read(world["path"])["routines"]
    assert row["current"] is True and row["last_fire"] is None and row["model_word"] == "m"
    tick(world, clock.to(minutes=61))
    [row] = ops.routines_read(world["path"])["routines"]
    assert row["last_fire"]["status"] == "created" and row["last_fire"]["slot"] == SLOT
    detail = ops.routines_read(world["path"], rid)
    assert [f["status"] for f in detail["fires"]] == ["created"] and "approve" not in detail
    set_version(world, "demo-asks", "0.9.0")
    assert ops.routines_read(world["path"])["routines"][0]["current"] is False


def test_a_provider_set_that_differs_from_the_approved_one_stops_the_routine_at_the_fire(world, clock):
    made = make(world, model="auto", providers=["direct"])
    approve(world, made["id"])
    ctx = ctx_of(world)
    with ctx["store"].write(ctx["conn"]):      # a record changed behind the operations' back: the hash catches it all the same
        ctx["conn"].execute("UPDATE routines SET providers = '[\"direct\", \"elsewhere\"]' WHERE id = ?", (made["id"],))
    stopped(world, clock, "the approved providers")
    assert routine(world, made["id"])["state"] == "stopped"


def test_the_tasks_a_fire_creates_belong_to_the_area_agents_and_so_count_against_their_caps(world, clock, monkeypatch):
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: {"biz": ["demo-asks", "demo-writes"]}[pack])
    path = world["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["area_agents"] = {"business": {"pack": "biz", "mode": "supervised", "max_runs_per_day": 5}}
    path.write_text(json.dumps(raw), encoding="utf-8")
    ops.accept_config(world["path"], ops.project_config.load(world["path"])["sha256"])
    rid = approved_routine(world)
    [one] = tick(world, clock.to(minutes=61))
    ctx = ctx_of(world)
    assert {t["agent"] for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] == one["request"]} == {"business"}
    assert "mode" not in routine(world, rid) and "max_runs_per_day" not in routine(world, rid), "a routine carries no mode or cap of its own"


# --- the review of P6b ---------------------------------------------------------------------------------------------------------------------


def test_slots_that_passed_while_a_routine_was_paused_or_a_draft_are_not_made_up_after_the_resume_or_the_new_approval(world, clock):
    rid = approved_routine(world)
    [one] = tick(world, clock.to(minutes=61))
    assert one["status"] == "created"
    clock.to(hours=2)
    ops.routine_pause(world["path"], rid)
    clock.to(days=3, hours=1)                                                          # the slots of three days pass while it is paused
    ops.routine_resume(world["path"], rid, channel="terminal")
    assert routine(world, rid)["resumed_at"] is not None
    assert tick(world, clock.to(days=3, hours=2)) == [], "the paused slots are not made up on the resume"
    [next_slot] = tick(world, clock.to(days=4, minutes=61))
    assert next_slot["status"] == "created" and next_slot["slot"] == (REAL + datetime.timedelta(days=4, hours=1)).strftime("%Y-%m-%dT%H:%M")
    # a change turns it into a draft; the days it stays one are not owed after the new approval either
    clock.to(days=4, hours=3)
    ops.routine_change(world["path"], rid, at=(REAL + datetime.timedelta(days=4, hours=4)).strftime("%H:%M"))
    clock.to(days=8, hours=5)
    approve(world, rid)
    assert tick(world, clock.to(days=8, hours=6)) == []
    assert [o["status"] for o in tick(world, clock.to(days=9, hours=5))] == ["created"]


def test_an_auto_routine_pins_every_task_inside_its_providers_and_stops_when_none_qualifies_whatever_the_default_model_is(world, clock, monkeypatch):
    path = world["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["default_model"] = "fm"                                                         # a model on another provider than the approved set
    path.write_text(json.dumps(raw), encoding="utf-8")
    ops.accept_config(world["path"], ops.project_config.load(world["path"])["sha256"])
    made = make(world, model="auto", providers=["direct"])
    approve(world, made["id"])
    seen = []

    def nothing_inside(ctx, skill, meta, keys, task=None, requested=None, approved=None):
        seen.append((skill, approved))
        if approved is not None:      # no pair is reliable inside the set: the fallback model (outside it) is what would run
            return {"mode": "fallback", "model": "fm", "outside_provider": [], "autonomy": "supervised"}
        return {"mode": "fallback", "model": "fm", "outside_provider": [], "autonomy": "supervised"}
    monkeypatch.setattr(ops_models, "route", nothing_inside)
    [asked] = tick(world, clock.to(minutes=61))
    assert asked["status"] == "asked" and "no reliable pair with a key and a price is inside the providers the routine was approved for" in asked["reason"]
    assert "the model that would run otherwise is fm" in asked["reason"] and routine(world, made["id"])["state"] == "stopped"
    ctx = ctx_of(world)
    assert [t for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] and t["state"] != "cancelled"] == [], "no task was created to run elsewhere"


def test_the_consent_of_a_routine_that_follows_the_project_default_fixes_that_model_on_its_record_and_works_end_to_end(world, clock):
    path = world["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["default_model"] = "fm"
    path.write_text(json.dumps(raw), encoding="utf-8")
    ops.accept_config(world["path"], ops.project_config.load(world["path"])["sha256"])
    made = make(world, model=None)                                                      # the page's "New routine" with an empty model
    assert made["model_word"] == "fm" and made["content"]["model"] == "fm" and made["approve"]["consent_needed"] is True
    given = ops.routine_change(world["path"], made["id"], consent=True, warning_sha256=autonomy.CONSENT_WARNING_SHA256, channel="page")
    assert given["model"] == "fm" and given["consent"] == 1 and given["content"]["consent"]["given"] is True, "the record names the model the consent is for"
    approve(world, made["id"])
    [one] = tick(world, clock.to(minutes=61))
    ctx = ctx_of(world)
    task = next(t for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] == one["request"])
    meta = skill_meta.declared(os.path.join(str(world["tree"]), "skills", task["skill"]))
    routing = ops_models.route(ctx, task["skill"], meta, None, task)
    assert routing["model"] == "fm" and routing["autonomy"] == "consent" and routing["consent"] is True
    assert ops_models.consent_for_review(ctx, {"task_id": task["id"], "autonomy": "consent", "model": "fm"}, None, False) == (False, True)
    # a consent asked for with nothing to fix it on (the default is auto) is refused
    raw["default_model"] = "auto"
    path.write_text(json.dumps(raw), encoding="utf-8")
    ops.accept_config(world["path"], ops.project_config.load(world["path"])["sha256"])
    with pytest.raises(ops_core.OpsError, match="needs no consent"):
        make(world, name="other", model=None, consent=True)


def test_an_alias_of_the_default_model_is_hashed_as_the_id_it_names(world):
    ctx = ctx_of(world)
    assert ops_routines.effective_model(ctx, {"model": None}) == "auto"
    assert ops_routines.effective_model(ctx, {"model": "m"}) == "m"


def test_an_image_that_cannot_be_looked_up_defers_the_slot_and_never_stops_the_routine_and_is_never_approved_as_none(world, clock, monkeypatch):
    made = make(world)
    approve(world, made["id"])
    down = {"name": "standin", "digest": None, "platform": "linux/arm64", "problem": "docker is not running"}
    real = lab.image
    monkeypatch.setattr(lab, "image", lambda: down)
    [one] = tick(world, clock.to(minutes=61))
    assert one["status"] == "deferred" and "docker is not running" in one["reason"] and one["request"] is None
    assert fires(world, made["id"]) == [] and routine(world, made["id"])["state"] == "active", "no row, no stop"
    monkeypatch.setattr(lab, "image", real)
    [again] = tick(world, clock.to(minutes=62))
    assert again["status"] == "created" and again["slot"] == SLOT, "the next tick fires the same slot"
    # the image not pulled yet (a name and no digest) is the same
    monkeypatch.setattr(lab, "image", lambda: {"name": "standin", "digest": None, "platform": "linux/arm64"})
    shown = ops.routines_read(world["path"])["routines"][0]
    assert shown["sha256"] is None and "cannot be looked up" in shown["problem"]
    # an approval records a digest, never None
    other = make(world, name="second")
    with pytest.raises(ops_core.OpsError, match="the eval image cannot be looked up"):
        ops.routine_approve(world["path"], other["id"], "0" * 64, channel="terminal")
    preview = ops.routine_approve(world["path"], other["id"])      # the preview says why there is nothing to approve now
    assert "approve" not in preview and "cannot be looked up" in preview["problem"]
    assert routine(world, other["id"])["approved_sha256"] is None


def test_a_pause_or_a_change_between_the_read_of_a_routine_and_its_fire_wins(world, clock):
    made = make(world)
    approve(world, made["id"])
    ctx = ctx_of(world)
    stale = {**routine(world, made["id"]), "last_fire": None}
    ops.routine_pause(world["path"], made["id"])
    out = ops_routines.fire(ctx, stale, SLOT, clock.to(minutes=61))
    assert out["status"] == "inactive" and fires(world, made["id"]) == []
    requests = [t for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] is None]
    assert requests == []
    ops.routine_resume(world["path"], made["id"], channel="terminal")
    ops.routine_change(world["path"], made["id"], at=OTHER_AT)                           # a change: a draft, approval cleared
    again = ops_routines.fire(ctx, stale, SLOT, clock.to(minutes=62))
    assert again["status"] == "inactive" and fires(world, made["id"]) == []
    # approved again with another content: the stale hash does not fire
    approve(world, made["id"])
    assert ops_routines.fire(ctx, stale, SLOT, clock.to(minutes=63))["status"] == "inactive"


def test_one_routines_error_never_keeps_the_others_from_firing(world, clock, monkeypatch):
    first = make(world, name="first")
    second = make(world, name="second")
    approve(world, first["id"])
    approve(world, second["id"])
    real = ops_routines.fire

    def fire(ctx, record, slot, now):
        if record["name"] == "first":
            raise RuntimeError("Zanzibar invoice")
        return real(ctx, record, slot, now)
    monkeypatch.setattr(ops_routines, "fire", fire)
    out = tick(world, clock.to(minutes=61))
    [failed] = [o for o in out if o.get("routine") == "first"]
    assert failed["error"].startswith("RuntimeError at ops_routines.py:") and "Zanzibar" not in str(out)      # RUN-OUT-2
    assert [o["status"] for o in out if o.get("routine") == "second"] == ["created"]


@pytest.mark.parametrize("code, kept", [(1, "the project's store is busy: try again"), (3, ops_core.NOT_CONFIGURED)])
def test_a_refusal_that_reaches_the_tick_keeps_its_words(world, clock, monkeypatch, code, kept):
    approve(world, make(world, name="first")["id"])

    def refuse(*_args):
        raise ops_core.OpsError("the project's store is busy: try again", code)
    monkeypatch.setattr(ops_routines, "fire", refuse)
    assert {"routine": "first", "error": kept} in tick(world, clock.to(minutes=61))


SAID = "the flow has no such source: register it first"


@pytest.mark.parametrize("made, kept", [
    (lambda: ValueError("Zanzibar invoice"), "it cannot be planned now: ValueError at "),      # the place names the type: it is not said twice
    (lambda: plan.PlanRefusal(SAID), SAID), (lambda: plan.PlanError(SAID), SAID), (lambda: flow_files.FlowError(SAID), SAID),
    (lambda: flow_files.ClockError(SAID), SAID), (lambda: skill_meta.SkillError(SAID), SAID), (lambda: lab.LabError("config", SAID), SAID),
    (lambda: ops_core.OpsError(SAID, 1), SAID), (lambda: ops_core.OpsError(SAID, 3), ops_core.NOT_CONFIGURED)],
    ids=["plain", "refusal", "plan", "flow", "clock", "skill", "lab", "ops", "config"])
def test_a_routine_that_cannot_be_planned_asks_only_in_the_platforms_words(world, clock, monkeypatch, made, kept):
    """RUN-OUT-2 (#1416): a plain ValueError quotes the value, so the question says its place."""
    approve(world, make(world, name="first")["id"])

    def refuse(*_args, **_kwargs):
        raise made()
    monkeypatch.setattr(flow_files, "bind", refuse)
    [fired] = tick(world, clock.to(minutes=61))
    assert fired["status"] == "asked" and kept in fired["reason"]
    assert "Zanzibar" not in str(fired) + "\n".join(ctx_of(world)["conn"].iterdump())


def test_a_routine_that_stops_tells_the_person_why_and_the_tick_returns_the_closed_sentence(world, clock, monkeypatch):
    """The question and the fire row keep a refusal whole ("no key was found" is what the person needs); what the tick returns is printed by the
    dispatcher into a kept file, so a refusal of the configuration is one fixed sentence there."""
    routine_id = make(world, name="first")["id"]
    approve(world, routine_id)

    def refuse(*_args, **_kwargs):
        raise ops_core.OpsError(SAID, 3)
    monkeypatch.setattr(flow_files, "bind", refuse)
    [fired] = tick(world, clock.to(minutes=61))
    assert fired["reason"] == f"it cannot be planned now (OpsError): {ops_core.NOT_CONFIGURED}"
    [asked] = [p for p in ctx_of(world)["store"].pending_list(ctx_of(world)["conn"], "open") if p["kind"] == "question"]
    assert SAID in asked["body"] and ops_core.NOT_CONFIGURED not in asked["body"]
    assert fires(world, routine_id)[0]["reason"] == f"it cannot be planned now (OpsError): {SAID}"


def test_an_unknown_step_kind_is_refused_by_the_limit_and_by_the_routine(world, clock):
    write_flow(world, "vanished", {"flow": "vanished", "title": "Vanished", "tasks": [{"key": "go", "step": "no-such-kind", "title": "Go", "args": {}}]})
    with pytest.raises(ops_core.OpsError, match="a step of a kind \\(no-such-kind\\) this checkout does not have"):
        make(world, flow="vanished")
    loaded = flow_files_load(world, "vanished")
    reason = ops_routines.local_reason(ctx_of(world), loaded)
    assert reason and "cannot be shown not to reach the network" in reason, "a limit refuses what it cannot read"


def flow_files_load(world, name):
    return st.load("flow_files").load(name, str(world["tree"]), str(world["project"]))


def test_changing_or_cancelling_a_routine_closes_the_request_of_its_stop_as_approving_does(world, clock):
    write_flow(world, "daily-demo", {"flow": "daily-demo", "title": "Daily", "tasks": [
        {"key": "market", "skill": "demo-asks", "title": "Market", "text": "Do it."}]})
    for how in ("change", "cancel"):
        rid = approved_routine(world, flow="daily-demo", name=f"r-{how}")
        write_flow(world, "daily-demo", {"flow": "daily-demo", "title": "Daily", "tasks": [
            {"key": "market", "skill": "demo-asks", "title": "Market", "text": f"Do it, {how}."}]})
        [asked] = tick(world, clock.to(days=1 if how == "cancel" else 0, minutes=61))
        assert asked["status"] == "asked"
        ctx = ctx_of(world)
        assert ctx["store"].task_get(ctx["conn"], asked["request"])["state"] == "requested"
        if how == "change":
            ops.routine_change(world["path"], rid, at="23:58")
        else:
            ops.routine_cancel(world["path"], rid)
        assert ctx["store"].task_get(ctx["conn"], asked["request"])["state"] == "cancelled"
        write_flow(world, "daily-demo", {"flow": "daily-demo", "title": "Daily", "tasks": [
            {"key": "market", "skill": "demo-asks", "title": "Market", "text": "Do it."}]})


def test_a_routines_export_or_write_back_step_is_held_for_the_person_and_its_gate_is_approved_in_the_terminal_or_on_the_page_only(world, clock):
    write_flow(world, "outputs", {"flow": "outputs", "title": "Outputs", "tasks": [
        {"key": "table", "step": "export-csv", "title": "Make the table", "args": {"input": "docs/data/prices.csv", "name": "prices"}},
        {"key": "page", "step": "write-back", "title": "Write it back", "args": {"target": "page-id-1234", "content": "docs/notes/summary.md"},
         "depends_on": ["table"]}]})
    rid = approved_routine(world, flow="outputs")
    [one] = tick(world, clock.to(minutes=61))
    assert one["status"] == "created"
    ctx = ctx_of(world)
    rows = {t["key"]: t for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"] == one["request"]}
    assert rows["table"]["step_kind"] == "export-csv" and rows["page"]["step_kind"] == "write-back" and rows["table"]["agent"] == "runtime"
    assert ops_steps.held_reason(ctx, rows["table"]) == "start it by hand" and ops_steps.held_reason(ctx, rows["page"]) == "start it by hand"
    assert not ops_steps.may_dispatch(ctx, rows["table"]) and not ops_steps.may_dispatch(ctx, rows["page"]), "the dispatcher starts neither on its own"
    operations = st.load("operations")
    for channel in ("messaging", "mcp"):
        assert not operations.permitted("approve", channel, {channel: list(operations.GROUPS)}, "effect"), "a write-back's gate is approved nowhere but the terminal and the page"
    assert set(operations.EFFECT_CHANNELS) == {"terminal", "page"} and routine(world, rid)["state"] == "active"


def test_a_default_model_the_gate_file_no_longer_lists_is_that_routines_problem_and_the_list_and_the_others_still_read(world, clock):
    auto = make(world, name="follows-default", model=None, providers=["direct"])          # on auto: it follows the project's default model
    fixed = make(world, name="fixed", model="m")
    path = world["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["default_model"] = "a-model-that-was-removed"
    path.write_text(json.dumps(raw), encoding="utf-8")
    ops.accept_config(world["path"], ops.project_config.load(world["path"])["sha256"])
    rows = {r["name"]: r for r in ops.routines_read(world["path"])["routines"]}
    assert "a-model-that-was-removed" in rows["follows-default"]["problem"] and rows["follows-default"]["model_word"] is None
    assert rows["follows-default"]["sha256"] is None and rows["follows-default"]["current"] is False
    assert rows["fixed"]["model_word"] == "m" and rows["fixed"]["sha256"] and "problem" not in rows["fixed"]
    detail = ops.routines_read(world["path"], auto["id"])                                  # the preview does not raise either
    assert "problem" in detail and "approve" not in detail
    assert ops.routines_read(world["path"], fixed["id"])["approve"]["sha256"] == rows["fixed"]["sha256"]


# --- the language of a routine (issue #899) ----------------------------------------------------------------------------------------------


NOT_SHOWN = ("This routine has its own language, pt-BR, and you were not shown it, so it was not approved. Open the page again, check the language "
             "and approve.")
OTHER_SHOWN = "The language shown is not the routine's language, so it was not approved. Open the routine again and check it."


def kept_prompts(monkeypatch):
    from test_instructions_runs import kept_prompts as keep      # that module imports this one, so not at the top
    return keep(monkeypatch)


def request_of(world, request_id):
    ctx = ctx_of(world)
    return ctx["store"].task_get(ctx["conn"], request_id)


def all_routines(world):
    ctx = ctx_of(world)
    return ctx["store"].routines_list(ctx["conn"])


def test_a_routines_language_is_in_the_preview_and_on_the_request_every_skill_task_and_the_prompt_of_each_fire(world, clock, monkeypatch):
    seen = kept_prompts(monkeypatch)
    write_flow(world, "with-steps", {"flow": "with-steps", "title": "Steps", "tasks": [
        {"key": "market", "skill": "demo-asks", "title": "Market", "text": "Do the market analysis."},
        {"key": "refresh", "step": "ingest", "title": "Refresh", "args": {"source": "survey"}}]})
    made = make(world, flow="with-steps", language="pt-BR")
    assert made["language"] == "pt-BR" and made["content"]["language"] == "pt-BR"
    assert ops.routine_approve(world["path"], made["id"])["content"]["language"] == "pt-BR"
    approve(world, made["id"])
    for slot in (dict(minutes=61), dict(days=1, minutes=61)):
        [one] = tick(world, clock.to(**slot))
        assert one["status"] == "created" and request_of(world, one["request"])["language"] == "pt-BR"
        assert {r["id"]: r["language"] for r in ops.status(world["path"])["requests"]}[one["request"]] == "pt-BR"
        rows = tasks_of(world, one["request"])
        assert rows["market"]["language"] == "pt-BR" and rows["refresh"]["language"] is None, "a step is code: it has no language"
    ops.run_next(world["path"])
    assert seen and all("Language of this deliverable: `pt-BR` (requested)" in prompt for prompt in seen)


def test_a_routine_with_no_language_answers_with_no_new_key_and_follows_the_project(world, clock, monkeypatch):
    seen = kept_prompts(monkeypatch)
    made = make(world)
    approve(world, made["id"])
    for answer in (made, ops.routines_read(world["path"], made["id"]), ops.routines_read(world["path"])["routines"][0]):
        assert "language" not in answer and "language" not in answer["content"]
    [one] = tick(world, clock.to(minutes=61))
    assert request_of(world, one["request"])["language"] is None
    assert [t["language"] for t in tasks_of(world, one["request"]).values()] == [None, None]
    ops.run_next(world["path"])
    assert seen and all("Project language: `en`" in prompt and "(requested)" not in prompt for prompt in seen)


def test_a_change_an_addition_or_a_removal_of_the_language_is_a_draft_that_does_not_fire_and_the_old_hash_is_refused(world, clock):
    rid = approved_routine(world)
    for step, (given, shown) in enumerate((("pt-BR", "pt-BR"), ("es", "es"), ("", None))):
        old = routine(world, rid)["approved_sha256"]
        changed = ops.routine_change(world["path"], rid, language=given, channel="terminal")
        assert changed["state"] == "draft" and changed["approved_sha256"] is None and changed.get("language") == shown
        assert changed["content"].get("language") == shown and changed["sha256"] != old
        assert tick(world, clock.to(days=step + 1, minutes=61)) == []
        with pytest.raises(ops_core.OpsError, match="nothing was approved"):
            ops.routine_approve(world["path"], rid, old, channel="terminal")
        approve(world, rid)


@pytest.mark.parametrize("first, written", [(None, "es"), ("pt-BR", "es"), ("pt-BR", None)])
def test_a_language_written_in_the_row_after_the_approval_stops_the_routine_and_asks_naming_it(world, clock, first, written):
    rid = approved_routine(world, language=first)
    ctx = ctx_of(world)
    ctx["conn"].execute("UPDATE routines SET language = ? WHERE id = ?", (written, rid))
    ctx["conn"].commit()
    one = stopped(world, clock, "the language")
    assert routine(world, rid)["state"] == "stopped" and tasks_of(world, one["request"]) == {}
    assert request_of(world, one["request"])["language"] is None


def test_the_language_of_a_fire_is_the_one_of_the_content_it_compared_not_of_a_later_read_of_the_row(world, clock, monkeypatch):
    rid = approved_routine(world, language="pt-BR")
    real = ops_routines.content_of

    def then_moved(ctx, record, loaded=None):
        body = real(ctx, record, loaded)
        ctx["conn"].execute("UPDATE routines SET language = 'es' WHERE id = ?", (rid,))
        ctx["conn"].commit()
        return body
    monkeypatch.setattr(ops_routines, "content_of", then_moved)
    [one] = tick(world, clock.to(minutes=61))
    assert one["status"] == "created" and routine(world, rid)["language"] == "es"
    assert request_of(world, one["request"])["language"] == "pt-BR"
    assert {t["language"] for t in tasks_of(world, one["request"]).values()} == {"pt-BR"}


def test_a_bad_language_is_refused_with_the_right_form_and_nothing_is_written(world, clock):
    with pytest.raises(ops_core.OpsError, match="did you mean pt-BR") as raised:
        make(world, language="pt_br")
    assert raised.value.code == 2 and all_routines(world) == []
    rid = approved_routine(world)
    before = routine(world, rid)
    with pytest.raises(ops_core.OpsError, match="did you mean pt-BR") as raised:
        ops.routine_change(world["path"], rid, language="pt_br", channel="terminal")
    assert raised.value.code == 2 and routine(world, rid) == before


def test_a_messaging_app_never_sets_the_language_and_a_change_from_it_keeps_the_one_there(world, clock):
    refusal = "the language of a routine cannot be set from a messaging app"
    for given in ("es", ""):
        with pytest.raises(ops_core.OpsError, match=refusal) as raised:
            make(world, language=given, channel="messaging")
        assert raised.value.code == 1 and all_routines(world) == []
    rid = approved_routine(world, language="pt-BR", channel="page")
    before = routine(world, rid)
    for given in ("es", ""):
        with pytest.raises(ops_core.OpsError, match=refusal):
            ops.routine_change(world["path"], rid, at=OTHER_AT, language=given, channel="messaging")
        assert routine(world, rid) == before
    changed = ops.routine_change(world["path"], rid, at=OTHER_AT, channel="messaging")
    assert changed["language"] == "pt-BR" and changed["content"]["language"] == "pt-BR"


def test_the_brakes_leave_the_language_the_content_and_the_hash_alone(world, clock):
    rid = approved_routine(world, language="pt-BR")
    before = routine(world, rid)
    for move in (ops.routine_pause, ops.routine_resume, ops.routine_cancel):
        move(world["path"], rid, **({} if move is ops.routine_cancel else {"channel": "terminal"}))
        now = routine(world, rid)
        for key in ("language", "approved_content", "approved_sha256"):
            assert now[key] == before[key], key


def page_of(world):
    """The local service over the real operations and this project; returns a function that POSTs one JSON body."""
    import types
    import test_service as ts
    path = world["path"]
    projects = [{"id": ts.service.project_id(path), "name": "project", "path": path}]
    served = types.SimpleNamespace(svc=ts.service.Service(ops, projects, ts.TOKEN, ts.PORT, str(world["files"] / "no-interface"), log=lambda line: None),
                                   projects=projects)

    def post(tail, body):
        status, _headers, answer = ts.call(served, "POST", ts.api(served, "/routines" + tail), body)
        return status, answer
    return post


def test_the_service_routes_of_create_and_change_carry_the_language(world, clock):
    post = page_of(world)
    status, made = post("", {"name": "morning", "flow": "demo", "every": "day", "at": AT, "model": "m", "language": "pt-BR"})
    assert status == 200, made
    assert made["language"] == "pt-BR" and made["content"]["language"] == "pt-BR"
    status, changed = post(f"/{made['id']}/change", {"language": "es"})
    assert status == 200 and changed["language"] == "es"
    status, removed = post(f"/{made['id']}/change", {"language": ""})
    assert status == 200 and "language" not in removed


@pytest.mark.parametrize("way", ["service", "ops"])
def test_the_page_approves_a_language_only_when_it_says_it_showed_it(world, clock, way):
    made = make(world, language="pt-BR")
    rid, sha = made["id"], made["sha256"]
    assert rid == 1      # the sentence names it
    post = page_of(world)

    def approve_from_page(**extra):
        if way == "service":
            status, answer = post(f"/{rid}/approve", {"sha256": sha, **extra})
            return status == 200, answer.get("message", "") if status != 200 else answer
        try:
            return True, ops.routine_approve(world["path"], rid, sha, channel="page", **extra)
        except ops_core.OpsError as e:
            assert e.code == 1
            return False, str(e)
    for extra, sentence in (({}, NOT_SHOWN), ({"language_shown": ""}, NOT_SHOWN), ({"language_shown": "es"}, OTHER_SHOWN), ({"language_shown": "PT-BR"}, OTHER_SHOWN)):
        done, said = approve_from_page(**extra)
        assert not done and sentence in said, (extra, said)
        assert routine(world, rid)["state"] == "draft" and routine(world, rid)["approved_sha256"] is None
    assert ops.routine_approve(world["path"], rid, channel="page")["content"]["language"] == "pt-BR", "the preview is never refused"
    done, _said = approve_from_page(language_shown="pt-BR")
    assert done and routine(world, rid)["state"] == "active"


PAGE_BODY = r"""
import { setToken } from "@JS@/token.js";

let sent = null;
globalThis.fetch = async (url, init) => { sent = JSON.parse(init.body); return { ok: true, status: 200, json: async () => ({}) }; };
setToken("t".repeat(40));
const api = await import("@JS@/api.js");
const model = await import("@JS@/app/models/longform.js");
const content = @CONTENT@;
const line = model.contentLines(content).find(([term]) => term === "Language");
await api.routineApprove("abc", 1, "@SHA@", line ? line[1] : null);
console.log(JSON.stringify(sent));
"""


@needs_node
@pytest.mark.parametrize("language", ["pt-BR", None], ids=["its-own", "none"])
def test_the_service_accepts_the_body_the_page_sends(world, clock, tmp_path, language):
    """The page's own client and model make the body, from the content the service gave; the real route takes it."""
    made = make(world, **({"language": language} if language else {}))
    body = run_lobby_node(tmp_path, PAGE_BODY.replace("@CONTENT@", json.dumps(made["content"])).replace("@SHA@", made["sha256"]))
    assert body == {"sha256": made["sha256"], **({"language_shown": language} if language else {})}
    status, answer = page_of(world)(f"/{made['id']}/approve", body)
    assert status == 200 and answer["state"] == "active", answer


def test_the_page_approves_a_routine_with_no_language_as_before_a_stopped_one_too(world, clock):
    write_flow(world, "daily-demo", {"flow": "daily-demo", "title": "Daily", "tasks": [
        {"key": "market", "skill": "demo-asks", "title": "Market", "text": "Do it."}]})
    made = make(world, flow="daily-demo")
    post = page_of(world)
    status, answer = post(f"/{made['id']}/approve", {"sha256": made["sha256"], "language_shown": "es"})
    assert status != 200 and OTHER_SHOWN in answer["message"]
    status, answer = post(f"/{made['id']}/approve", {"sha256": made["sha256"]})
    assert status == 200 and answer["state"] == "active", answer
    write_flow(world, "daily-demo", {"flow": "daily-demo", "title": "Daily", "tasks": [
        {"key": "market", "skill": "demo-asks", "title": "Market", "text": "Do it again."}]})
    stopped(world, clock, "the flow's template")
    status, answer = post(f"/{made['id']}/approve", {"sha256": ops.routines_read(world["path"], made["id"])["sha256"]})
    assert status == 200 and answer["state"] == "active", answer


def test_the_terminal_approves_without_saying_what_it_showed_and_is_refused_when_it_says_another(world, clock):
    made = make(world, language="pt-BR")
    with pytest.raises(ops_core.OpsError, match="The language shown is not the routine's language"):
        ops.routine_approve(world["path"], made["id"], made["sha256"], language_shown="es", channel="terminal")
    assert routine(world, made["id"])["state"] == "draft"
    assert ops.routine_approve(world["path"], made["id"], made["sha256"], channel="terminal")["state"] == "active"


# --- an approval that meets a change (ROUTINE-APPROVE-RACE) --------------------------------------------------------------------------------


def between(monkeypatch, move, step="_require_language_shown"):
    """Run move() once, as another shell would, after the operation has read the routine and before it writes: right after `step`, a
    check that an approval makes there (a change makes `_check_flow`)."""
    real, left = getattr(ops_routines, step), [move]

    def patched(*args):
        out = real(*args)
        while left:
            left.pop()()
        return out
    monkeypatch.setattr(ops_routines, step, patched)


def approve_by(world, way, rid, sha):
    """(done, the sentence of the refusal): one approval from the terminal or through the page's service."""
    if way == "page":
        status, answer = page_of(world)(f"/{rid}/approve", {"sha256": sha})
        return status == 200, answer.get("message", "")
    try:
        ops.routine_approve(world["path"], rid, sha, channel="terminal")
    except ops_core.OpsError as e:
        return False, str(e)
    return True, ""


@pytest.mark.parametrize("way", ["terminal", "page"])
@pytest.mark.parametrize("before", ["draft", "active", "paused"])
def test_an_approval_that_meets_a_change_approves_nothing_and_says_the_hash_of_now(world, clock, monkeypatch, way, before):
    made = make(world)
    rid, sha = made["id"], made["sha256"]
    if before != "draft":
        approve(world, rid)
    if before == "paused":
        ops.routine_pause(world["path"], rid)
    between(monkeypatch, lambda: ops.routine_change(world["path"], rid, at=OTHER_AT))      # the clock stands still: `updated_at` alone would not show it
    done, said = approve_by(world, way, rid, sha)
    row = routine(world, rid)
    assert not done and (row["state"], row["approved_sha256"], row["approved_content"], row["approved_at"]) == ("draft", None, None, None)
    now = ops.routines_read(world["path"], rid)["sha256"]
    assert now != sha and f"the routine's content has the hash {now} now, not {sha}: nothing was approved" in said
    assert approve_by(world, way, rid, now)[0] and routine(world, rid)["approved_sha256"] == now, "the content of now is approved as before"


@pytest.mark.parametrize("way", ["terminal", "page"])
def test_an_approval_that_meets_a_pause_or_a_cancel_leaves_it_standing(world, clock, monkeypatch, way):
    for move, state, sentence in ((ops.routine_pause, "paused", "changed while it was being approved (it is paused now): nothing was approved"),
                                  (ops.routine_cancel, "cancelled", "is cancelled: it is not approved")):
        made = make(world, name=f"r-{state}")
        approve(world, made["id"])
        with monkeypatch.context() as patch:
            between(patch, lambda: move(world["path"], made["id"]))
            done, said = approve_by(world, way, made["id"], made["sha256"])
        assert not done and routine(world, made["id"])["state"] == state and sentence in said, said


# --- a change keeps the lists nobody typed (ROUTINE-CHANGE-KEEPS-LISTS) ------------------------------------------------------------------


DAILY_TOPIC = {"flow": "daily-topic", "title": "Daily", "params": {"topic": {"description": "the topic", "type": "text", "default": "x"}},
               "tasks": [{"key": "market", "skill": "demo-asks", "title": "Market", "text": "Do {topic}."}]}


def change(world, routine_id, *flags):
    return cli.run(["routine-change", "--project", world["path"], "--id", str(routine_id), *flags])


def change_code(world, routine_id, *flags):
    return cli.main(["routine-change", "--project", world["path"], "--id", str(routine_id), *flags])


def with_topic(world):
    write_flow(world, "daily-topic", DAILY_TOPIC)
    return make(world, flow="daily-topic", params=["topic=dental"])


# --- a change that meets another change (ROUTINE-CHANGE-RACE) ----------------------------------------------------------------------------


NOT_SAVED = "was changed somewhere else at the same moment, so this change was not saved"


def change_by(world, way, rid, **fields):
    """(done, the sentence of the refusal): one change from the terminal or through the page's service."""
    if way == "page":
        status, answer = page_of(world)(f"/{rid}/change", fields)
        return status == 200, answer.get("message", "")
    try:
        ops.routine_change(world["path"], rid, channel="terminal", **fields)
    except ops_core.OpsError as e:
        return False, str(e)
    return True, ""


@pytest.mark.parametrize("way", ["terminal", "page"])
def test_a_change_of_the_time_never_brings_back_the_consent_a_change_of_the_model_cleared(world, clock, monkeypatch, way):
    first, second = "m", unproven(world)
    made = make(world, model=first, consent=True)
    rid = made["id"]
    assert made["consent"] == 1 and made["approve"]["consent_needed"] is False
    between(monkeypatch, lambda: ops.routine_change(world["path"], rid, model=second), "_check_flow")      # the clock stands still, as above
    done, said = change_by(world, way, rid, at=OTHER_AT)
    now = ops.routines_read(world["path"], rid)
    assert now["model"] == second and now["consent"] == 0, "the consent was for the first model only"
    assert now["approve"]["consent_needed"] is True and now["approve"]["warning"] == autonomy.CONSENT_WARNING
    assert not done and f"Routine {rid} {NOT_SAVED}" in said and now["schedule"]["at"] == AT
    assert change_by(world, way, rid, at=OTHER_AT)[0]
    again = routine(world, rid)
    assert (again["schedule"]["at"], again["model"], again["consent"]) == (OTHER_AT, second, 0), "made again, it loses neither change"


@pytest.mark.parametrize("way", ["terminal", "page"])
def test_a_change_of_the_time_never_puts_back_the_flow_and_the_arguments_another_change_replaced(world, clock, monkeypatch, way):
    made = with_topic(world)
    rid = made["id"]
    for move, flow, params in ((dict(params=["topic=optics"]), "daily-topic", {"topic": "optics"}), (dict(flow="demo", params=[]), "demo", {})):
        with monkeypatch.context() as patch:
            between(patch, lambda: ops.routine_change(world["path"], rid, **move), "_check_flow")
            done, said = change_by(world, way, rid, at=OTHER_AT)
        row = routine(world, rid)
        assert (row["flow"], row["params"], row["schedule"]["at"]) == (flow, params, AT)
        assert not done and NOT_SAVED in said


def test_a_change_that_meets_an_approval_or_a_cancel_leaves_it_standing(world, clock, monkeypatch):
    for move, state, sentence in ((approve, "active", NOT_SAVED), (lambda w, rid: ops.routine_cancel(w["path"], rid), "cancelled", "is cancelled: it is not changed")):
        made = make(world, name=f"r-{state}")
        with monkeypatch.context() as patch:
            between(patch, lambda: move(world, made["id"]), "_check_flow")
            done, said = change_by(world, "terminal", made["id"], at=OTHER_AT)
        row = routine(world, made["id"])
        assert not done and (row["state"], row["schedule"]["at"]) == (state, AT) and sentence in said, said


def test_a_change_of_the_time_alone_in_the_terminal_keeps_the_fixed_arguments(world, clock):
    made = with_topic(world)
    approve(world, made["id"])
    changed = change(world, made["id"], "--at", OTHER_AT)
    assert changed["params"] == {"topic": "dental"} and changed["content"]["flow"]["params"] == {"topic": "dental"}
    assert changed["state"] == "draft" and changed["approved_sha256"] is None and changed["sha256"] != made["sha256"]


def test_a_routine_on_auto_takes_a_change_of_the_time_alone_and_keeps_its_providers(world, clock):
    made = make(world, model="auto", providers=["direct"])
    changed = change(world, made["id"], "--at", OTHER_AT)
    assert changed["content"]["providers"] == ["direct"] and changed["content"]["schedule"]["at"] == OTHER_AT


def test_an_empty_param_clears_the_fixed_arguments_and_new_ones_replace_the_whole_list(world, clock, capsys):
    made = with_topic(world)
    assert change(world, made["id"], "--param", "topic=optics")["params"] == {"topic": "optics"}
    before = routine(world, made["id"])
    for flags in (("--param", "", "--param", "topic=a"), ("--param", "topic=a", "--param", "")):
        assert change_code(world, made["id"], *flags) == 2
        assert '--param "" clears the list, so it goes alone' in capsys.readouterr().err
        assert routine(world, made["id"]) == before
    assert change(world, made["id"], "--param", "")["params"] == {}


def test_an_empty_provider_is_refused_on_auto_and_a_fixed_model_clears_the_providers(world, clock, capsys):
    made = make(world, model="auto", providers=["direct"])
    before = routine(world, made["id"])
    assert change_code(world, made["id"], "--provider", "") == 2
    assert routine(world, made["id"]) == before
    assert change(world, made["id"], "--model", "m")["content"].get("providers", []) == []
    assert routine(world, made["id"])["providers"] == []


def test_a_routine_that_follows_the_default_model_keeps_its_providers_while_the_default_is_a_fixed_one(world, clock):
    path = world["project"] / "docs" / "workbench" / "runtime.json"

    def default_model(word):
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["default_model"] = word
        path.write_text(json.dumps(raw), encoding="utf-8")
        ops.accept_config(world["path"], ops.project_config.load(world["path"])["sha256"])
    default_model("auto")
    made = make(world, model=None, providers=["direct"])
    default_model("m")
    changed = change(world, made["id"], "--at", OTHER_AT)
    assert changed["content"]["providers"] == [] and routine(world, made["id"])["providers"] == ["direct"], "kept, and no part of a fixed model's content"
    for flags in (("--provider", "nope"), ("--provider", ""), ("--model", "")):
        assert change(world, made["id"], *flags)["providers"] == ["direct"], flags
    default_model("auto")
    assert change(world, made["id"], "--at", AT)["content"]["providers"] == ["direct"]
    default_model("m")
    other = make(world, name="other", model=None)
    ctx = ctx_of(world)
    ctx["store"].routine_change(ctx["conn"], other["id"], providers=["direct"])
    fixed = change(world, other["id"], "--consent")
    assert fixed["model"] == "m" and fixed["providers"] == [], "the consent writes the default on the record, so the model is fixed"
    assert change(world, made["id"], "--model", "m")["providers"] == [], "a model given clears them"


def test_a_change_of_the_flow_keeps_the_arguments_and_is_refused_until_they_are_cleared(world, clock, capsys):
    made = with_topic(world)
    before = routine(world, made["id"])
    assert change_code(world, made["id"], "--flow", "demo") != 0
    assert "topic" in capsys.readouterr().err
    assert routine(world, made["id"]) == before
    changed = change(world, made["id"], "--flow", "demo", "--param", "")
    assert changed["content"]["flow"]["name"] == "demo" and changed["params"] == {}


def test_the_service_route_of_change_keeps_a_list_left_out_and_clears_an_empty_one(world, clock):
    made = with_topic(world)
    post = page_of(world)
    status, kept = post(f"/{made['id']}/change", {"at": OTHER_AT})
    assert status == 200 and kept["params"] == {"topic": "dental"}, kept
    status, cleared = post(f"/{made['id']}/change", {"params": []})
    assert status == 200 and cleared["params"] == {}, cleared


def test_a_store_at_23_with_an_approved_routine_migrates_byte_for_byte_and_still_fires(world, clock):
    rid = approved_routine(world)
    ctx = ctx_of(world)
    conn, store = ctx["conn"], ctx["store"]
    columns = [r["name"] for r in conn.execute("PRAGMA table_info(routines)") if r["name"] != "language"]
    conn.execute("ALTER TABLE routines DROP COLUMN language")      # the store as version 23 left it
    conn.execute("DELETE FROM schema_version WHERE version = 24")
    conn.commit()
    assert [r["name"] for r in conn.execute("PRAGMA table_info(routines)")] == columns
    before = [tuple(r) for r in conn.execute("SELECT * FROM routines ORDER BY id")]
    path = conn.execute("PRAGMA database_list").fetchone()[2]
    out = store.init_db(path)
    assert out["migrated_from"] == 25 and out["applied"] == [24]      # 25 (#1155) stays applied: only 24 was taken out
    after = ctx_of(world)["conn"]
    rows = [tuple(r) for r in after.execute("SELECT * FROM routines ORDER BY id")]
    assert [row[:-1] for row in rows] == before and [row[-1] for row in rows] == [None], "approved_sha256 and approved_content included"
    shown = ops.routines_read(world["path"], rid)
    assert shown["current"] is True and shown["sha256"] == shown["approved_sha256"]
    assert [o["status"] for o in tick(world, clock.to(minutes=61))] == ["created"]
