"""Tests of the start of a request inside the limit (issue 1032, package 3): when a plan opens, code checks it against the accepted
`team_limit`; inside it, code gives the approval the person gives today, and outside it the plan waits and the reply says why. With no
limit nothing changes. Offline, on the stand-in tree of test_chat.py (no model, no container). Invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_team_limit.py
"""
from __future__ import annotations

import copy
import json
import subprocess

import pytest

import standin_tree as st
from test_chat import AGENTS, say, tree  # noqa: F401  (the fixture of the conversation's tests)

ops = st.load("ops")
ops_core = st.load("ops_core")
ops_round = st.load("ops_round")
phrases = st.load("phrases")
plan = st.load("plan")
team_limit = st.load("team_limit")
request_money = st.load("request_money")

LIMIT = {"agents": ["business"], "skills": ["demo-asks", "demo-writes"], "max_usd_per_request": 10}
ASK = "Which market should the invented studio go after first?"
lab = st.load("lab")
CODE = {"provider": "github", "repo": "example-org/web", "base": "main"}


def git(folder, *args) -> str:
    command = ["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.test", "-c", "commit.gpgsign=false", "-C", str(folder), *args]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def configure(tree, **keys) -> None:
    project = str(tree["project"])
    path = tree["project"] / "docs" / "workbench" / "runtime.json"
    raw = {**json.loads(path.read_text(encoding="utf-8")), **keys}
    path.write_text(json.dumps({k: v for k, v in raw.items() if v is not None}), encoding="utf-8")
    found = ops.config(project)
    ops.accept_config(project, found["sha256"], widen=found["widening_sha256"])


def store(tree):
    ctx = ops_core.context(str(tree["project"]))
    return ctx, ctx["store"]


def plan_decisions(tree, rid):
    ctx, db = store(tree)
    return [p for p in db.pending_list(ctx["conn"], "all", rid) if p["kind"] == "plan"]


def rows(tree, rid):
    ctx, db = store(tree)
    return [t for t in db.tasks_list(ctx["conn"], rid) if t["parent_id"]]


def routed(tree, channel="terminal", text="Study the market."):
    """A request planned from the demo flow by the operation `route`."""
    path = str(tree["project"])
    rid = ops.request(path, text, title="Study")["request"]
    return rid, ops.route(path, rid, flow="demo", channel=channel)


def waits_because(out, key, **fields):
    assert out["started"] is False and out["pending_id"]
    assert out["said"] == phrases.en("TEAM_WAITS").format(why=phrases.en(key).format(**fields))


# --- with no limit --------------------------------------------------------------------------------------------------------------


def test_with_no_limit_the_reply_and_the_open_plan_are_as_today(tree):
    out = say(tree, ASK)
    assert out["pending_id"] and out["reply"].splitlines()[-1] == phrases.en("PLAN_NEXT").format(pending=out["pending_id"])
    assert rows(tree, out["request_id"]) == [] and plan_decisions(tree, out["request_id"])[0]["status"] == "open"
    _rid, done = routed(tree)
    assert set(done) == {"routed", "pending_id", "source", "flow", "cancelled", "recovered"}


# --- inside the limit -----------------------------------------------------------------------------------------------------------


def test_inside_the_limit_the_tasks_exist_and_the_decision_says_the_limit(tree):
    configure(tree, team_limit=LIMIT)
    out = say(tree, ASK)
    rid = out["request_id"]
    assert out["pending_id"] is None
    assert out["reply"].splitlines()[-1] == phrases.en("TEAM_STARTED").format(usd="10", request=rid)
    assert "- market: Market (demo-asks)" in out["reply"]
    decision = plan_decisions(tree, rid)[0]
    assert (decision["status"], decision["resolution"], decision["resolved_by"], decision["actor"]) == ("resolved", "approved", "limit", "chat")
    ctx, _db = store(tree)
    assert json.loads(decision["answer"]) == {"max_usd": 10, "config_sha256": ctx["cfg"]["sha256"]}
    assert [t["skill"] for t in rows(tree, rid)] == ["demo-asks", "demo-writes"]
    assert request_money.account(ctx, rid)["total"] == 10


def test_route_starts_it_too_and_carries_no_open_decision(tree):
    configure(tree, team_limit=LIMIT)
    rid, out = routed(tree)
    assert out["started"] is True and out["pending_id"] is None and rows(tree, rid)


def test_the_pages_queue_counts_as_the_page(tree):
    configure(tree, team_limit=LIMIT)
    path = str(tree["project"])
    rid = ops.request(path, ASK, title="Study")["request"]
    ctx, _db = store(tree)
    st.load("ops_say").queue_route(ctx, rid)
    ops.route_queued(path)
    decision = plan_decisions(tree, rid)[0]
    assert (decision["resolved_by"], decision["actor"]) == ("limit", "page")


# --- outside the limit ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("limit, key, fields", [
    ({**LIMIT, "skills": ["demo-writes"]}, "TEAM_WHY_SKILL", {}),
    ({**LIMIT, "agents": ["other"]}, "TEAM_WHY_AGENT", {"agent": "business"})])
def test_outside_the_list_the_plan_waits_and_says_why(tree, limit, key, fields):
    configure(tree, area_agents={**AGENTS, "other": {"pack": "planning"}}, team_limit=limit)
    rid, out = routed(tree)
    waits_because(out, key, **fields)
    assert rows(tree, rid) == [] and plan_decisions(tree, rid)[0]["status"] == "open"


def test_a_line_outside_the_limit_says_why_before_the_way_to_approve(tree):
    configure(tree, team_limit={**LIMIT, "skills": ["demo-writes"]})
    out = say(tree, ASK)
    assert out["reply"].splitlines()[-2:] == [
        phrases.en("TEAM_WAITS").format(why=phrases.en("TEAM_WHY_SKILL")), phrases.en("PLAN_NEXT").format(pending=out["pending_id"])]


def test_a_stopped_agent_waits(tree):
    configure(tree, team_limit=LIMIT, area_agents={"business": {**AGENTS["business"], "mode": "stopped"}})
    _rid, out = routed(tree)
    waits_because(out, "TEAM_WHY_STOPPED", agent="business")


@pytest.mark.parametrize("channel", ["mcp", None])
def test_the_mcp_mode_and_no_channel_always_wait(tree, channel):
    configure(tree, team_limit=LIMIT)
    rid, out = routed(tree, channel)
    waits_because(out, "TEAM_WHY_OTHER")
    assert rows(tree, rid) == []


def test_a_line_of_the_mcp_mode_waits(tree):
    configure(tree, team_limit=LIMIT)
    out = ops.say(str(tree["project"]), ASK, channel="mcp")
    assert rows(tree, out["request_id"]) == [] and out["pending_id"]
    assert phrases.en("TEAM_WAITS").format(why=phrases.en("TEAM_WHY_OTHER")) in out["reply"]


def test_a_messaging_sender_starts_only_if_they_may_approve_a_plan(tree):
    configure(tree, team_limit=LIMIT, channels={"messaging": ["read", "talk"]})
    path = str(tree["project"])
    ctx, _db = store(tree)
    rid = ops.request(path, ASK, title="Study")["request"]
    ops.route(path, rid, flow="demo")
    assert team_limit.start(ctx, plan_decisions(tree, rid)[0]["id"], "messaging", "telegram:111")["started"] is False
    assert team_limit.start(ctx, plan_decisions(tree, rid)[0]["id"], "messaging", None)["started"] is False
    configure(tree, channels={"messaging": ["read", "talk", "approve-plans"]})
    ctx, _db = store(tree)
    assert team_limit.start(ctx, plan_decisions(tree, rid)[0]["id"], "messaging", "telegram:111")["started"] is True
    assert plan_decisions(tree, rid)[0]["actor"] == "messaging:telegram:default:111"


def test_a_limit_nobody_was_shown_never_counts(tree):
    configure(tree, team_limit=LIMIT)
    ctx, db = store(tree)
    db.cursor_set(ctx["conn"], "config:team-limit", '{"v":1,"limit":null}')
    _rid, out = routed(tree)
    waits_because(out, "TEAM_WHY_OTHER")


def test_a_request_from_the_task_board_always_waits(tree):
    configure(tree, team_limit=LIMIT)
    path = str(tree["project"])
    ctx, db = store(tree)
    made = db.request_from_board(ctx["conn"], title="Study", text=ASK, remote_id="CARD-1", remote_version="1", by="board")
    ops.approve(path, made["pending_id"])
    out = ops.route(path, made["request"], flow="demo", channel="terminal")
    waits_because(out, "TEAM_WHY_OTHER")


def test_a_plan_replaced_by_another_level_waits(tree, monkeypatch):
    configure(tree, team_limit=LIMIT)
    monkeypatch.setattr(team_limit, "start", lambda *a, **k: pytest.fail("plan-level starts nothing"))
    source = (st.REPO / "runtime" / "ops_plan_level.py").read_text(encoding="utf-8")
    assert "team_limit" not in source


def test_a_check_that_raises_leaves_the_plan_open(tree, monkeypatch):
    configure(tree, team_limit=LIMIT)

    def broken(*_args, **_kwargs):
        raise KeyError("invented")
    monkeypatch.setattr(team_limit, "why_not", broken)
    rid, out = routed(tree)
    waits_because(out, "TEAM_WHY_OTHER")
    assert plan_decisions(tree, rid)[0]["status"] == "open"


# --- the pure rule, one row of the table each -----------------------------------------------------------------------------------

ENTRY = {"enabled": True, "mode": "milestones"}
GOOD = {"tasks": [{"key": "a", "skill": "demo-writes", "agent": "business", "web": False}], "missing": [], "cycles": [],
        "levels": [{"security": False}]}


def why(change=None, *, limit=LIMIT, entry=ENTRY, open_to=True, priced=True):
    payload = copy.deepcopy(GOOD)
    if change:
        change(payload)
    return team_limit.why_not(limit, {"business": entry}, payload, open_to, lambda task: priced)


def test_a_plan_that_holds_everything_has_no_reason():
    assert why() is None


@pytest.mark.parametrize("change, kwargs, key", [
    (None, {"open_to": False}, "TEAM_WHY_OTHER"),
    (lambda p: p["tasks"][0].update(skill=None, step="ingest"), {}, "TEAM_WHY_OTHER"),
    (lambda p: p["tasks"][0].update(skill="demo-code"), {}, "TEAM_WHY_SKILL"),
    (lambda p: p["tasks"][0].update(agent="code"), {}, "TEAM_WHY_AGENT"),
    (lambda p: p["tasks"][0].update(agent=None), {}, "TEAM_WHY_OTHER"),
    (None, {"entry": {"enabled": False, "mode": "milestones"}}, "TEAM_WHY_STOPPED"),
    (None, {"entry": {"enabled": True, "mode": "stopped"}}, "TEAM_WHY_STOPPED"),
    (lambda p: p.update(repair_rounds=1), {}, "TEAM_WHY_SKILL"),
    (lambda p: p.update(unrouted=[{"item": "x"}]), {}, "TEAM_WHY_PART"),
    (lambda p: p.update(missing=[{"path": "x"}]), {}, "TEAM_WHY_PART"),
    (lambda p: p.update(cycles=[{"sentence": "x"}]), {}, "TEAM_WHY_PART"),
    (lambda p: p["tasks"][0].update(web=True, sources=["survey"]), {}, "TEAM_WHY_WEB"),
    (lambda p: p.update(levels=[{"security": None}]), {}, "TEAM_WHY_SECURITY"),
    (lambda p: p.update(levels=[{"security": True}]), {}, "TEAM_WHY_SECURITY"),
    (lambda p: p["tasks"][0].update(no_money_limit="m"), {}, "TEAM_WHY_COST"),
    (None, {"priced": False}, "TEAM_WHY_COST")])
def test_each_row_of_the_table_has_its_reason(change, kwargs, key):
    assert why(change, **kwargs)[0] == key


# --- after the start -----------------------------------------------------------------------------------------------------------


def test_sub_tasks_of_a_started_request_are_added_only_inside_the_limit(tree):
    configure(tree, team_limit={**LIMIT, "skills": ["demo-writes"]})
    ctx, _db = store(tree)
    chosen = {"create": [{"key": "b1", "skill": "demo-writes", "agent": "business", "depends_on": []},
                         {"key": "b2", "skill": "demo-asks", "agent": "business", "depends_on": []},
                         {"key": "b3", "skill": "demo-writes", "agent": "business", "depends_on": ["b2"]}], "ask": []}
    assert team_limit.subtasks(ctx, 1, chosen) == chosen      # a request with no amount: as today
    configure(tree, team_limit=LIMIT)
    rid = say(tree, ASK)["request_id"]
    configure(tree, team_limit={**LIMIT, "skills": ["demo-writes"]})
    ctx, _db = store(tree)
    out = team_limit.subtasks(ctx, rid, chosen)
    assert [t["key"] for t in out["create"]] == ["b1"] and [t["key"] for t in out["ask"]] == ["b2", "b3"]


def test_a_task_that_ends_in_an_effect_still_opens_its_decision_and_nothing_is_sent(tmp_path, monkeypatch):
    """The start approves the plan alone: the effect keeps the approval of its exact content (principle 11)."""
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: ["demo-code", "demo-gate"])
    project = built["project"]
    (project / "src").mkdir()
    (project / "src" / "app.py").write_text("v1\n")
    (project / ".gitignore").write_text(".workbench-local/\n")
    configure(built, code=CODE, area_agents={"code": {"pack": "eng", "max_runs_per_day": 10}},
              team_limit={"agents": ["code"], "skills": ["demo-code", "demo-gate"], "max_usd_per_request": 10})
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        git(project, *args)
    (built["tree"] / "providers" / "vcs" / "answers.json").write_text(
        json.dumps({"base_commit": git(project, "rev-parse", "HEAD").strip(), "branch_exists": False}))
    (built["adapter"] / "code.sh").write_text("echo v2 > src/app.py\n")
    path = str(project)
    rid = ops.request(path, "Carry the providers a skill needs.", title="Carry the providers")["request"]
    assert ops.route(path, rid, flow="gate-demo", channel="terminal")["started"] is True
    first = ops.run_next(path)
    ops.release(path, first["pending_id"])
    out = ops.run_next(path)
    item = ops.pending(path, out["pending_id"])
    assert (item["kind"], item["status"]) == ("effect", "open")
    ctx, db = store(built)
    assert db.approvals_list(ctx["conn"]) == []
    calls = built["tree"] / "providers" / "vcs" / "calls.jsonl"
    assert "pr-open" not in (calls.read_text() if calls.is_file() else "")


@pytest.mark.parametrize("channel", [None, "chat", "messaging"])
def test_more_money_is_given_only_on_a_named_channel_of_the_person(tree, channel):
    configure(tree, team_limit=LIMIT)
    rid = say(tree, ASK)["request_id"]
    ctx, db = store(tree)
    opened = db.acceptance_open(ctx["conn"], task_id=rid, what="request-money", title="t", body="b", payload={"stopped": []})
    with pytest.raises(ops.OpsError):
        ops.approve(str(tree["project"]), opened["pending_id"], channel=channel, sender="telegram:111" if channel == "messaging" else None)
    ctx, db = store(tree)
    assert db.pending_get(ctx["conn"], opened["pending_id"])["status"] == "open"
    ops.approve(str(tree["project"]), opened["pending_id"], channel="page")
