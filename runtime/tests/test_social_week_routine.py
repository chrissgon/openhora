"""Tests of the Monday routine of the flow `social-week` (PB23: flows/social-week.json started by runtime/ops_routines.py): the terminal makes and approves it by the hash of its
content and a messaging app cannot make it; it lists every Monday at eight; a Monday firing prepares the next week, before and after a daylight-saving change; three missed
Mondays fire one and skip two; and the Monday plan never waits on a Friday ask that failed. The tree is the stand-in one, with a stand-in for each skill the flow names (the
steps are the repository's own). Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_social_week_routine.py
"""
from __future__ import annotations

import datetime
import json
import shutil
import time
import zoneinfo

import pytest

import standin_tree as st
from test_ops_flows import ops, ops_core, ops_flows, plan, world  # noqa: F401  (the fixture and the modules of the flows' tests)

ops_routines = st.load("ops_routines")
routines = st.load("routines")
phone_refusal = st.load("phone_refusal")
operations = st.load("operations")
steps = st.load("steps")
steps.load_builtin()

BRT = datetime.timezone(datetime.timedelta(hours=-3), "BRT")
CREATED = datetime.datetime(2038, 10, 6, 10, 0, tzinfo=BRT)       # a Wednesday: the first Monday slot is 2038-10-11 at 08:00
SENDER = "telegram:830461975213"
ROOT_REPO = str(st.REPO)


class Clock:
    """ops_flows.now() and the store's own stamps answer one moment the test moves."""

    def __init__(self, monkeypatch, start):
        self.now = start
        monkeypatch.setattr(ops_flows, "now", lambda: self.now)
        real = ops_core.store_module

        def patched():
            module = real()
            monkeypatch.setattr(module, "utcnow", lambda: self.now.astimezone(datetime.timezone.utc))
            return module
        monkeypatch.setattr(ops_core, "store_module", patched)

    def to(self, now):
        self.now = now
        return now


@pytest.fixture
def clock(world, monkeypatch):
    monkeypatch.setenv("TZ", "Etc/GMT+3")      # UTC-03:00 the year round
    time.tzset()
    yield Clock(monkeypatch, CREATED)
    monkeypatch.undo()
    time.tzset()


@pytest.fixture
def social(world, clock, monkeypatch):
    """The repository's flow file and a stand-in for each of the four skills it names, in the pack of one agent."""
    tree = world["tree"]
    (tree / "flows").mkdir(exist_ok=True)
    shutil.copy(st.REPO / "flows" / "social-week.json", tree / "flows" / "social-week.json")
    for name, inputs, outputs in (("mkt-content-plan", "docs/workbench/state.md, docs/marketing/analytics.md", "docs/marketing/calendar.md"),
                                  ("mkt-analytics", "docs/workbench/state.md", "docs/marketing/analytics.md"),
                                  ("mkt-social-copy", "docs/marketing/calendar.md", "docs/marketing/content/<post>.md"),
                                  ("design-brief", "docs/marketing/content/<post>.md", "docs/design/briefs/<task>.md"),
                                  ("design-execute", "docs/design/briefs/<task>.md", "docs/design/results/<task>.md")):
        st.skill(tree, name, inputs, outputs)
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: sorted(p.name for p in (tree / "skills").iterdir()))
    return world


def ctx_of(world):
    return ops_core.context(world["path"])


def make(world, **extra):
    kw = dict(name="social-week", flow="social-week", params=["platform=linkedin"], every="week", weekday=1, at="08:00", model="m", channel="terminal")
    kw.update(extra)
    return ops.routine_create(world["path"], **kw)


def approve(world, routine_id):
    shown = ops.routine_approve(world["path"], routine_id)
    return ops.routine_approve(world["path"], routine_id, shown["approve"]["sha256"], channel="terminal")


def tick(world, now):
    return ops_routines.tick(ctx_of(world), now)


def tasks_of_request(world, request):
    ctx = ctx_of(world)
    return {t["key"]: t for t in ctx["store"].tasks_list(ctx["conn"], request) if t["parent_id"] == request and t.get("key")}


def test_ac_2_a_messaging_sender_cannot_create_the_routine_and_the_terminal_can(social):
    raw = json.loads((social["project"] / "docs" / "workbench" / "runtime.json").read_text(encoding="utf-8"))
    raw["messaging"] = {"senders": {"telegram": ["830461975213"]}}
    (social["project"] / "docs" / "workbench" / "runtime.json").write_text(json.dumps(raw), encoding="utf-8")
    shown = ops.config(social["path"])
    ops.accept_config(social["path"], shown["sha256"], widen=shown.get("widening_sha256"))
    cfg = ctx_of(social)["cfg"]
    # the default policy of a messaging app holds no group that creates a routine, and the refusal a phone reads is the plain sentence that names the project's settings
    assert operations.GROUPS["routine-edit"]["operations"] == ("routine-create", "routine-change")
    assert not [g for g in operations.DEFAULT_POLICY["messaging"] if "routine-create" in operations.GROUPS[g]["operations"]]
    refused = operations.refusal("routine-create", "messaging", None, sender=SENDER)
    assert refused == operations.not_enabled("routine-create", "messaging")
    assert phone_refusal.said(refused, "messaging", cfg) == phone_refusal.sentence(cfg) and "settings" in phone_refusal.sentence(cfg)
    assert phone_refusal.plain(f"error: {refused}", cfg) == phone_refusal.sentence(cfg)
    assert operations.permitted("routine-pause", "messaging", None) and operations.permitted("routine-cancel", "messaging", None)      # the brakes are what reaches a routine by default
    # typed on a messaging app, the line is no command of the conversation: it makes nothing
    typed = ops.say(social["path"], "/routine-create social-week", channel="messaging", sender=SENDER)
    phrases = st.load("phrases")
    assert typed["reply"] == phrases.text("CMD_NOT_UNDERSTOOD", cfg) + "\n\n" + phrases.text("HELP", cfg) and ops.routines_read(social["path"])["routines"] == []      # the phone's own answer (#1435)
    # the terminal makes it, and it is approved by the hash of its content
    made = make(social)
    assert made["state"] == "draft" and made["content"]["schedule"]["every"] == "week" and made["content"]["flow"]["params"] == {"platform": "linkedin"}
    approved = approve(social, made["id"])
    assert approved["state"] == "active"
    assert [r["state"] for r in ops.routines_read(social["path"])["routines"]] == ["active"]


def test_a_routine_takes_manual_yes_and_refuses_another_word_when_it_is_made(social):
    made = make(social, params=["platform=linkedin", "manual=yes"])
    assert made["content"]["flow"]["params"] == {"platform": "linkedin", "manual": "yes"}
    with pytest.raises(ops_core.OpsError, match="give manual as yes or no"):
        make(social, name="other", params=["platform=linkedin", "manual=perhaps"])


def test_ac_33_the_routine_lists_every_week_on_monday_at_eight(social):
    made = make(social)
    approve(social, made["id"])
    listed = ops.routines_read(social["path"])["routines"][0]
    assert {k: listed["schedule"][k] for k in ("every", "weekday", "at")} == {"every": "week", "weekday": 1, "at": "08:00"}
    assert listed["name"] == "social-week" and listed["state"] == "active"


def fired_request(social, clock, when):
    out = [o for o in tick(social, clock.to(when)) if o["status"] == "created"]
    assert len(out) == 1, out
    return out[0]["request"]


def test_a_routine_fired_on_monday_and_after_a_daylight_saving_change_prepares_the_next_week(social, clock, monkeypatch):
    approve(social, make(social)["id"])
    request = fired_request(social, clock, datetime.datetime(2038, 10, 11, 8, 0, 30, tzinfo=BRT))
    tasks = tasks_of_request(social, request)
    # prepare-week stores the Monday of the week it was given (its own check): the same prepared week as attach's and decision's label
    assert tasks["publish"]["step_args"] == {"week": "2038-10-18", "platform": "linkedin", "manual": "no"} and tasks["topics"]["step_args"] == {"week": "2038-10-18", "platform": "linkedin"}
    assert tasks["attach"]["step_args"] == {"platform": "linkedin", "week": "2038-W42"} and tasks["decision"]["step_args"] == {"week": "2038-W42"}
    ctx = ctx_of(social)
    assert "Next week 2038-W42, from 2038-10-18." in ctx["store"].task_get(ctx["conn"], request)["text"]
    assert tasks["plan"]["draft_passes"] == 1 and tasks["brief"]["draft_passes"] is None and tasks["render"]["draft_passes"] == 1
    # the Monday after the change of daylight-saving time in Berlin: the zone of the clock moves, the week prepared is the week after
    berlin = zoneinfo.ZoneInfo("Europe/Berlin")
    request = fired_request(social, clock, datetime.datetime(2038, 11, 1, 8, 0, 30, tzinfo=berlin))
    tasks = tasks_of_request(social, request)
    assert tasks["publish"]["step_args"]["week"] == "2038-11-08" and tasks["attach"]["step_args"]["week"] == "2038-W45"
    assert tasks["topics"]["step_args"] == {"week": "2038-11-08", "platform": "linkedin"}


def test_ac_24_three_missed_mondays_fire_once_and_skip_two(social, clock):
    approve(social, make(social)["id"])
    out = tick(social, clock.to(datetime.datetime(2038, 10, 25, 9, 0, tzinfo=BRT)))      # the Mondays of 11, 18 and 25 October passed
    statuses = sorted(o["status"] for o in out)
    assert statuses == ["created", "skipped", "skipped"], out
    created = [o for o in out if o["status"] == "created"][0]
    assert created["slot"].startswith("2038-10-25")
    assert {o["slot"][:10] for o in out if o["status"] == "skipped"} == {"2038-10-11", "2038-10-18"}
    assert tick(social, clock.to(datetime.datetime(2038, 10, 25, 9, 5, tzinfo=BRT))) == []


def friday(world, ask_state):
    """Friday's request: an ask (a step task that ends `ask_state`) and, behind it, the `mkt-analytics` task that would write the numbers."""
    ctx = ctx_of(world)
    made = ctx["store"].request_add(ctx["conn"], title="Friday numbers", text="Read the week's numbers.", flow="social-numbers", tasks=[
        {"key": "ask", "step": "topics-card", "args": {}, "footprint": [], "title": "Ask", "text": "Ask."},
        {"key": "analyse", "skill": "mkt-analytics", "title": "Analyse", "text": "Analyse.", "depends_on": ["ask"]}])
    rows = tasks_of_request(world, made["request"] if "request" in made else made["id"])
    if ask_state != "ready":
        ctx["store"].step_task_move(ctx["conn"], rows["ask"]["id"], state=ask_state, by="code")
    return rows


def monday_plan_waits(world, clock):
    approve(world, make(world)["id"])
    request = fired_request(world, clock, datetime.datetime(2038, 10, 11, 8, 0, 30, tzinfo=BRT))
    ctx = ctx_of(world)
    plan_task = tasks_of_request(world, request)["plan"]
    return plan_task, ctx["store"].waits_list(ctx["conn"], task_id=plan_task["id"])


def test_a_monday_fire_does_not_wait_on_a_friday_ask_that_failed(social, clock):
    friday(social, "failed")
    assert not (social["project"] / "docs" / "marketing" / "analytics.md").exists()
    plan_task, waits = monday_plan_waits(social, clock)
    assert waits == [] and plan_task["state"] == "ready"


def test_the_same_monday_waits_while_the_friday_ask_can_still_be_answered(social, clock):
    friday(social, "ready")
    plan_task, waits = monday_plan_waits(social, clock)
    assert [w["path"] for w in waits] == ["docs/marketing/analytics.md"] and plan_task["state"] != "ready"


def test_with_the_real_skill_the_input_is_optional_so_a_failed_friday_never_holds_monday():
    facts = plan.skill_facts(ROOT_REPO)["mkt-content-plan"]
    if "docs/marketing/analytics.md" not in facts["inputs"]:
        pytest.skip("mkt-content-plan does not read docs/marketing/analytics.md yet (NS43, PR #1221): this check waits for that merge")
    assert "docs/marketing/analytics.md" not in facts["required"]


# --- #1155: an empty week ends closed ---------------------------------------------------------------------------------------------------------------


def test_a_routine_on_an_empty_week_closes_its_request_with_no_stuck_task(social, clock, monkeypatch):
    seams = st.load("ops_step_seams")
    ops_steps = st.load("ops_steps")
    told = []

    class Notice:
        def send(self, text):
            told.append(text)
            return 1

    real = seams.services
    monkeypatch.setattr(seams, "services", lambda ctx: {**real(ctx), "notice": Notice()})
    approve(social, make(social)["id"])
    request = fired_request(social, clock, datetime.datetime(2038, 10, 11, 8, 0, 30, tzinfo=BRT))
    tasks = tasks_of_request(social, request)
    ctx = ctx_of(social)
    ctx["conn"].execute("UPDATE tasks SET state = 'done' WHERE id = ?", (tasks["plan"]["id"],))      # the plan's stand-in ran and wrote no slot
    ctx["conn"].execute("UPDATE tasks SET state = 'ready' WHERE id = ?", (tasks["topics"]["id"],))
    out = ops_steps.run_step(social["path"], tasks["topics"]["id"])
    assert out["nothing"] == "no_posts_planned" and told == ["no posts planned for week 2038-10-18"], out
    ctx = ctx_of(social)
    top = ctx["store"].task_get(ctx["conn"], request)
    assert (top["state"], top["nothing_code"]) == ("cancelled", "no_posts_planned")
    states = {key: row["state"] for key, row in tasks_of_request(social, request).items()}
    assert states.pop("plan") == "done" and set(states.values()) == {"cancelled"}, states
    assert "publish" in states
    now = ops.progress(social["path"])["progress"]
    assert now["stuck"] == [] and request not in [r["id"] for r in now["requests"]]
