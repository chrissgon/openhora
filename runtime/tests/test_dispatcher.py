"""Tests of the dispatcher (stage 6, WP-6.6): the pure function runtime/dispatcher.py decide(), and the operations
dispatch, poll and handler_call of runtime/ops.py on the stand-in tree of standin_tree.py. Offline; invented names.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_dispatcher.py
"""
from __future__ import annotations

import copy
import json
from types import SimpleNamespace
import re

import pytest

import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_runs = st.load("ops_runs")
plan = st.load("plan")
autonomy = st.load("autonomy")
dispatcher = st.load("dispatcher")
ops_round = st.load("ops_round")

AGENTS = {"business": {"pack": "biz", "mode": "autonomous", "max_runs_per_day": 10, "max_usd_per_day": 1.0}}
PACKS = {"biz": ["demo-asks", "demo-writes"], "code": ["demo-code"]}
HANDLER = '''import json, sys
VERBS = ("tick", "preview")
verb = sys.argv[1]
if verb not in VERBS:
    sys.exit(2)
print(json.dumps({"status": "not-due", "verb": verb, "args": sys.argv[2:]}))
'''


# --- the pure function --------------------------------------------------------------------------------------------


def agent(mode="autonomous", runs=0, cap=5, usd=0.0, usd_cap=1.0, enabled=True):
    entry = {"pack": "p", "enabled": enabled, "mode": mode, "max_runs_per_day": cap, "max_usd_per_day": usd_cap}
    return {"entry": entry, "facts": autonomy.facts("x", {"x": entry}, [], "2026-10-06T00:00:00Z"),
            "spent": {"runs_counted": runs, "usd_metered": usd, "runs_without_cost": 0}}


def ready(task_id, name, milestone=0):
    return {"id": task_id, "agent": name, "state": "ready", "milestone": milestone, "parent_id": 1}


def allow(task, running, holding, agents, max_running):
    """An admit that lets every task in: these tests are about the modes and the caps, not the slots."""
    return True, ""


def decide(snapshot):
    """The decision with every task admitted, and `start` as the first task started, or None: these tests read one start."""
    got = dispatcher.decide(snapshot, autonomy.review_action, autonomy.may_start, allow)
    return {**got, "start": got["start"][0] if got["start"] else None}


def test_nothing_starts_while_the_projects_limit_is_reached():
    running = [{"id": 3, "agent": "a", "request_id": 1, "code": False, "footprint": frozenset()}]
    got = dispatcher.decide({"running": running, "ready": [ready(4, "a")], "reviews": [], "agents": {"a": agent()},
                             "tier": {4: "strong"}, "billing": {4: "subscription"}, "max_running": 1},
                            autonomy.review_action, autonomy.may_start, parallel.admit)
    assert got == {"release": [], "start": [], "held": [{"task_id": 4, "why": parallel.PROJECT_FULL}]}


def test_the_oldest_ready_task_whose_agent_may_start_is_the_one_started():
    got = decide({"running": None, "ready": [ready(4, "a"), ready(5, "a")], "reviews": [],
                  "agents": {"a": agent()}, "tier": {4: "strong", 5: "strong"},
                  "billing": {4: "subscription", 5: "subscription"}})
    assert got["start"] == 4 and got["held"] == []


def test_a_task_of_a_stopped_agent_is_held_and_a_later_task_of_another_agent_starts():
    got = decide({"running": None, "ready": [ready(4, "a"), ready(5, "b")], "reviews": [],
                  "agents": {"a": agent(mode="stopped"), "b": agent()}, "tier": {4: "strong", 5: "floor"},
                  "billing": {4: "subscription", 5: "metered"}})
    assert got["start"] == 5 and got["held"] == [{"task_id": 4, "why": "stopped"}]


def test_a_task_at_its_agent_s_cap_is_held_with_the_cap_s_name():
    got = decide({"running": None, "ready": [ready(4, "a"), ready(5, "b")], "reviews": [],
                  "agents": {"a": agent(runs=5, cap=5), "b": agent(usd=1.0, usd_cap=1.0)}, "tier": {4: "strong", 5: "floor"},
                  "billing": {4: "subscription", 5: "metered"}})
    assert got["start"] is None
    assert got["held"] == [{"task_id": 4, "why": "cap: runs per day"}, {"task_id": 5, "why": "cap: usd per day"}]


def test_the_function_changes_nothing_and_imports_no_sibling():
    source = (st.RUNTIME / "dispatcher.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(import|from)\s+(ops|lab|autonomy|plan|proof)\b", source, re.M)
    assert "sqlite" not in source and "open_db" not in source and "store_module" not in source
    snapshot = {"running": None, "ready": [ready(4, "a", milestone=1)], "agents": {"a": agent()}, "tier": {4: "strong"}, "billing": {4: "subscription"},
                "reviews": [{"pending": {"id": 9, "kind": "review", "payload": {"ending": "done", "why": "wrote"}},
                             "task": ready(2, "a"), "agent": "a", "proven": True, "mandatory": False}]}
    before = copy.deepcopy(snapshot)
    assert decide(snapshot) == {"release": [9], "start": 4, "held": []}
    assert snapshot == before


def test_a_send_back_is_no_release():
    card = {"id": 9, "kind": "review", "payload": {"ending": "done", "why": "wrote", "verdict": "request changes", "send_back": "auto"}}
    snapshot = {"running": None, "ready": [], "agents": {"a": agent()}, "tier": {}, "billing": {},
                "reviews": [{"pending": card, "task": dict(ready(2, "a"), skill="eng-code-review"), "agent": "a", "proven": True, "mandatory": False}]}
    assert decide(snapshot) == {"release": [], "send_back": [9], "start": None, "held": []}


# --- the operations, on the stand-in tree -----------------------------------------------------------------------------


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: list(PACKS[pack]))
    flows = built["tree"] / "flows"
    (flows / "chain.json").write_text(json.dumps({"flow": "chain", "title": "Chain", "tasks": [
        {"key": "profile", "skill": "demo-writes", "title": "Profile", "text": "write the profile."},
        {"key": "market", "skill": "demo-asks", "title": "Market", "text": "study the market.",
         "depends_on": ["profile"]}]}), encoding="utf-8")
    (flows / "single.json").write_text(json.dumps({"flow": "single", "title": "Single", "tasks": [
        {"key": "profile", "skill": "demo-writes", "title": "Profile", "text": "write the profile."}]}), encoding="utf-8")
    (flows / "pair.json").write_text(json.dumps({"flow": "pair", "title": "Pair", "tasks": [
        {"key": "first", "skill": "demo-writes", "title": "First", "text": "write it."},
        {"key": "second", "skill": "demo-asks", "title": "Second", "text": "ask."}]}), encoding="utf-8")
    business = built["project"] / "docs" / "business"
    business.mkdir(parents=True)
    (business / "market.md").write_text("# Market analysis\n\n- Owner: demo-asks\n- Status: draft\n", encoding="utf-8")
    configure(built, AGENTS)
    return built


def configure(tree, agents, handlers=None) -> None:
    path = tree["project"] / "docs" / "workbench" / "runtime.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["area_agents"] = agents
    if handlers is not None:
        raw["handlers"] = handlers
    path.write_text(json.dumps(raw), encoding="utf-8")
    project = str(tree["project"])
    ops.accept_config(project, ops.project_config.load(project)["sha256"])


def planned(tree, flow: str) -> int:
    path = str(tree["project"])
    request = ops.request(path, "Invented request.", title="Invented")["request"]
    pending_id = ops.route(path, request, flow)["pending_id"]
    ops.approve(path, pending_id, ops.pending(path, pending_id)["payload"]["plan_sha256"])
    return request


def store_rows(tree, request=None):
    ctx = ops_core.context(str(tree["project"]))
    return ctx["store"].tasks_list(ctx["conn"], request)


def test_a_round_releases_what_the_mode_releases_then_runs_the_next_task(tree):
    path = str(tree["project"])
    planned(tree, "chain")
    out = ops.dispatch(path)
    assert [(r["status"], r["ending"]) for r in out["ran"]] == [("ok", "done"), ("ok", "question")]
    assert [r["by"] for r in out["released"]] == ["mode:autonomous"]
    assert st.calls(tree["adapter"]) == ["demo-writes 1", "demo-asks 1"]
    assert out["stopped"] == "no task is ready"
    assert [p["kind"] for p in ops.pending(path)["pending"]] == ["question"]  # a question is never released


def test_a_release_by_a_mode_is_recorded_as_the_mode_s_and_the_delivery_stays_a_draft(tree):
    path = str(tree["project"])
    state = tree["project"] / "docs" / "workbench" / "state.md"
    planned(tree, "chain")
    before = state.read_text(encoding="utf-8").lower().count("approved")
    approved = ops.progress(path)["summary"]["decisions"]["approved"]  # the person's approval of the plan
    out = ops.dispatch(path)
    item = ops.pending(path, out["released"][0]["pending_id"])
    assert (item["resolution"], item["resolved_by"]) == ("released", "mode:autonomous")
    assert state.read_text(encoding="utf-8").lower().count("approved") == before
    summary = ops.progress(path)["summary"]["decisions"]
    assert summary["released_by_mode"] == 1 and summary["released_by_you"] == 0 and summary["approved"] == approved


def test_a_set_released_by_a_mode_ends_with_one_acceptance_for_the_person(tree):
    path = str(tree["project"])
    request = planned(tree, "single")
    out = ops.dispatch(path)
    assert out["released"][0]["acceptance"] is not None
    accept = ops.pending(path, out["released"][0]["acceptance"])
    assert (accept["kind"], accept["task_id"], accept["title"]) == (
        "acceptance", request, f"Accept the deliveries of request {request}")
    assert accept["payload"]["what"] == "deliveries" and accept["payload"]["released"] == [out["released"][0]["pending_id"]]
    assert [p["kind"] for p in ops.pending(path)["pending"]] == ["acceptance"]


def test_a_task_no_agent_owns_is_held_and_can_still_be_run_by_hand(tree):
    path = str(tree["project"])
    got = decide({"running": None, "ready": [ready(4, None), ready(5, "ghost")], "reviews": [],
                  "agents": {"a": agent()}, "tier": {}, "billing": {}})
    assert got["start"] is None and [h["why"] for h in got["held"]] == [dispatcher.NO_AGENT] * 2
    ops.request(path, "Invented request.", flow="single")  # stage 1's request: its tasks name no agent
    out = ops.dispatch(path)
    assert out["ran"] == [] and out["held"][0]["why"] == dispatcher.NO_AGENT
    assert ops.run_next(path)["skill"] == "demo-writes"


def test_a_round_stops_at_its_budget_and_starts_no_new_run(tree):
    path = str(tree["project"])
    planned(tree, "chain")
    out = ops.dispatch(path, budget_seconds=0)
    assert out["ran"] == [] and "budget" in out["stopped"] and st.calls(tree["adapter"]) == []
    assert [t["state"] for t in store_rows(tree) if t["parent_id"]] == ["ready", "planned"]


def test_a_round_stops_after_a_failure_the_next_run_would_repeat(tree):
    path = str(tree["project"])
    planned(tree, "pair")
    st.fail(tree["adapter"], "auth", 9)
    out = ops.dispatch(path)
    assert len(out["ran"]) == 1 and out["ran"][0]["status"] == "failed"
    assert out["stopped"].startswith("a run failed (auth)")
    assert [t["state"] for t in store_rows(tree) if t["parent_id"]] == ["failed", "ready"]


def test_the_poll_ends_a_task_whose_process_died_and_starts_nothing(tree):
    path = str(tree["project"])
    planned(tree, "chain")
    ctx = ops_core.context(path)
    task = next(t["id"] for t in store_rows(tree) if t["state"] == "ready" and t["parent_id"])
    ctx["conn"].execute("UPDATE tasks SET state = 'running' WHERE id = ?", (task,))      # as a killed process leaves it: running, and nobody holds its lock
    ctx["conn"].commit()
    assert ops.poll(path)["recovered"] == [task] and st.calls(tree["adapter"]) == []
    row = next(t for t in store_rows(tree) if t["id"] == task)
    assert (row["state"], row["note"]) == ("failed", ops_runs.ORPHAN_NOTE)
    assert ops.poll(path)["recovered"] == []


def test_the_poll_leaves_a_live_task_alone(tree):
    path = str(tree["project"])
    planned(tree, "chain")
    ctx = ops_core.context(path)
    task = next(t["id"] for t in store_rows(tree) if t["state"] == "ready" and t["parent_id"])
    ctx["conn"].execute("UPDATE tasks SET state = 'running' WHERE id = ?", (task,))
    ctx["conn"].commit()
    with ops_core._task_lock(ctx["cfg"], task):
        assert ops.poll(path)["recovered"] == []
    assert next(t for t in store_rows(tree) if t["id"] == task)["state"] == "running"


def test_the_poll_calls_no_model_and_starts_no_task(tree):
    path = str(tree["project"])
    planned(tree, "chain")
    ran = ops.run_next(path)
    calls = st.calls(tree["adapter"])
    out = ops.poll(path)
    assert st.calls(tree["adapter"]) == calls and out["synced"] is None and out["expired"] == 0
    assert [r["pending_id"] for r in out["released"]] == [ran["pending_id"]]
    assert [t["state"] for t in store_rows(tree) if t["parent_id"]] == ["done", "ready"]  # made ready, not started


def test_a_handler_is_called_only_by_a_name_and_a_verb_it_lists(tree):
    path = str(tree["project"])
    folder = tree["tree"] / "runtime" / "handlers"
    folder.mkdir(parents=True)
    (folder / "demo_handler.py").write_text(HANDLER, encoding="utf-8")
    configure(tree, AGENTS, {"demo-handler": {"agent": "business", "dispatch": True}})
    out = ops.handler_call(path, "demo-handler", "preview", {"since": "7d"})
    assert out == {"status": "not-due", "verb": "preview", "args": ["--project", path, "--since", "7d"], "exit_code": 0}
    for name, verb in (("demo-handler", "publish"), ("no-such-handler", "tick")):
        with pytest.raises(ops.OpsError) as refused:
            ops.handler_call(path, name, verb)
        assert refused.value.code == 2
    assert ops.dispatch(path)["handlers"]["demo-handler"]["status"] == "not-due"
    configure(tree, {"business": dict(AGENTS["business"], mode="stopped")},
              {"demo-handler": {"agent": "business", "dispatch": True}})
    assert ops.dispatch(path)["handlers"] == {}  # an agent that is stopped gets no tick


def test_run_next_returns_what_it_returned_before(tree):
    path = str(tree["project"])
    planned(tree, "single")
    out = ops.run_next(path)
    assert set(out) == {"ran", "skill", "run_id", "run_dir", "status", "ending", "failure", "task_state", "pending_id",
                        "returned", "kept", "left_out", "entered", "state", "routing", "use", "recovered"}
    assert ops.run_next(path) == {"ran": None, "reason": "no task is ready", "recovered": [], "pending": 1}


def test_a_round_without_the_credential_of_the_tasks_model_starts_nothing_and_says_why(tree, monkeypatch):
    path = str(tree["project"])
    planned(tree, "chain")
    monkeypatch.setattr(lab, "credential_missing", lambda model=None: ["EXAMPLE_REFERENCE_KEY"])
    out = ops.dispatch(path)
    assert out["ran"] == [] and st.calls(tree["adapter"]) == []
    assert "EXAMPLE_REFERENCE_KEY" in out["stopped"] and "secret store" in out["stopped"] and "Python" in out["stopped"]
    assert [t["state"] for t in store_rows(tree) if t["parent_id"]] == ["ready", "planned"]  # no task failed


# --- the parallel path (PAR-2): decide(..., admit) -----------------------------------------------------------------


parallel = st.load("parallel")


def pready(task_id, name, request_id=1, code=False, footprint=()):
    return {"id": task_id, "agent": name, "state": "ready", "milestone": 0, "parent_id": request_id,
            "code": code, "footprint": sorted(footprint)}


def prun(task_id, name, request_id=1, code=False, footprint=()):
    return {"id": task_id, "agent": name, "request_id": request_id, "code": code, "footprint": sorted(footprint)}


def pagent(max_parallel=1, **kw):
    got = agent(**kw)
    got["entry"] = dict(got["entry"], max_parallel=max_parallel)
    return got


def psnapshot(ready_tasks, running=(), holding=None, refused=None, agents=None, max_running=3, per_run_usd=0.5):
    names = {t["agent"] for t in list(ready_tasks) + list(running) if t["agent"]}
    return {"running": list(running), "ready": list(ready_tasks), "reviews": [], "agents": agents or {n: pagent() for n in names},
            "tier": {}, "billing": {t["id"]: "subscription" for t in ready_tasks}, "waits": {},
            "holding": [{"id": r["id"], "agent": r["agent"]} for r in running] if holding is None else holding,
            "refused": refused or {}, "max_running": max_running, "per_run_usd": per_run_usd}


def pdecide(snapshot):
    return dispatcher.decide(snapshot, autonomy.review_action, autonomy.may_start, parallel.admit)


def test_two_ready_tasks_of_two_agents_with_disjoint_footprints_both_start():
    got = pdecide(psnapshot([pready(4, "a", footprint={"docs/a.md"}), pready(5, "b", footprint={"docs/b.md"})]))
    assert got == {"release": [], "start": [4, 5], "held": []}


def test_a_second_task_of_a_full_agent_is_held():
    got = pdecide(psnapshot([pready(4, "a", footprint={"docs/a.md"}), pready(5, "a", footprint={"docs/b.md"})]))
    assert got["start"] == [4] and got["held"] == [{"task_id": 5, "why": parallel.AGENT_FULL}]
    wide = psnapshot([pready(4, "a", footprint={"docs/a.md"}), pready(5, "a", footprint={"docs/b.md"})], agents={"a": pagent(2)})
    assert pdecide(wide)["start"] == [4, 5]


def test_a_waiting_task_holds_its_agents_slot():
    snap = psnapshot([pready(5, "a", footprint={"docs/b.md"})], holding=[{"id": 3, "agent": "a"}])
    assert pdecide(snap) == {"release": [], "start": [], "held": [{"task_id": 5, "why": parallel.AGENT_FULL}]}


def test_a_task_whose_footprint_overlaps_a_running_one_is_held():
    snap = psnapshot([pready(5, "b", request_id=2, footprint={"docs/plans/<task>.md"})],
                     running=[prun(3, "a", footprint={"docs/plans/<task>.md"})])
    assert pdecide(snap)["held"] == [{"task_id": 5, "why": parallel.IN_USE}]


def test_two_code_tasks_of_one_request_never_start_together():
    snap = psnapshot([pready(4, "a", code=True, footprint={"x/a"}), pready(5, "b", code=True, footprint={"x/b"})])
    got = pdecide(snap)
    assert got["start"] == [4] and got["held"] == [{"task_id": 5, "why": parallel.CODE_IN_REQUEST}]


def test_the_project_ceiling_holds_the_rest():
    snap = psnapshot([pready(4, "a", footprint={"d/a"}), pready(5, "b", footprint={"d/b"}), pready(6, "c", footprint={"d/c"})],
                     max_running=2)
    got = pdecide(snap)
    assert got["start"] == [4, 5] and got["held"] == [{"task_id": 6, "why": parallel.PROJECT_FULL}]


def test_the_daily_cap_counts_the_starts_of_the_same_round():
    snap = psnapshot([pready(4, "a", footprint={"d/a"}), pready(5, "a", footprint={"d/b"})],
                     agents={"a": pagent(2, runs=4, cap=5)})
    got = pdecide(snap)
    assert got["start"] == [4] and got["held"] == [{"task_id": 5, "why": "cap: runs per day"}]
    metered = psnapshot([pready(4, "a", footprint={"d/a"}), pready(5, "a", footprint={"d/b"})],
                        agents={"a": pagent(2, usd=0.6, usd_cap=1.0)}, per_run_usd=0.5)
    metered["billing"] = {4: "metered", 5: "metered"}
    got = pdecide(metered)
    assert got["start"] == [4] and got["held"] == [{"task_id": 5, "why": "cap: usd per day"}]


def test_a_recently_refused_task_is_held_retry_soon():
    snap = psnapshot([pready(4, "a", footprint={"d/a"}), pready(5, "b", footprint={"d/b"})], refused={"4": "refused"})
    got = pdecide(snap)
    assert got["start"] == [5] and got["held"] == [{"task_id": 4, "why": parallel.RETRY_SOON}]


def test_the_dispatcher_words_equal_the_parallel_words():
    for word in (parallel.PROJECT_FULL, parallel.AGENT_FULL, parallel.CODE_IN_REQUEST, parallel.IN_USE, parallel.RETRY_SOON):
        assert word in dispatcher.REASONS, word


def test_decide_needs_an_admit_and_the_one_at_a_time_rule_is_gone():
    snapshot = {"running": None, "ready": [ready(4, "a"), ready(5, "a")], "reviews": [], "agents": {"a": agent()},
                "tier": {}, "billing": {4: "subscription", 5: "subscription"}}
    with pytest.raises(TypeError):
        dispatcher.decide(snapshot, autonomy.review_action, autonomy.may_start)
    assert dispatcher.decide(snapshot, autonomy.review_action, autonomy.may_start, allow) == {"release": [], "start": [4, 5], "held": []}


def test_two_answered_holders_never_block_each_other_forever():
    # tasks 4 and 5 both wait for their agent's one slot as answered holders: each already holds it, so neither is refused
    snap = psnapshot([pready(4, "a", footprint={"d/a"}), pready(5, "a", footprint={"d/b"})],
                     holding=[{"id": 4, "agent": "a"}, {"id": 5, "agent": "a"}])
    assert pdecide(snap)["start"] == [4, 5]


def test_held_of_lists_the_parallel_holds():
    snap = psnapshot([pready(4, "a", footprint={"d/a"}), pready(5, "a", footprint={"d/b"})],
                     running=[prun(3, "c", footprint={"d/c"})])
    decided = pdecide(snap)
    got = dispatcher.held_of(snap, decided)
    assert got == [{"task_id": 5, "agent": "a", "reason": parallel.AGENT_FULL}] or got == [
        {"task_id": 4, "agent": "a", "reason": parallel.AGENT_FULL}, {"task_id": 5, "agent": "a", "reason": parallel.AGENT_FULL}]
    assert all(h["reason"] in dispatcher.REASONS for h in got)


BROKEN_HANDLER = '''VERBS = ("tick", "preview")
import sys
if sys.argv[1] == "preview":
    sys.exit("error: the list is empty")
raise ValueError("could not read the answer\\nthe purple heron owes the baker nine lanterns")
'''


def test_a_handler_that_breaks_is_said_by_its_type_and_place_and_keeps_its_own_words_otherwise(tree):
    path = str(tree["project"])
    folder = tree["tree"] / "runtime" / "handlers"
    folder.mkdir(parents=True)
    (folder / "demo_handler.py").write_text(BROKEN_HANDLER, encoding="utf-8")
    configure(tree, AGENTS, {"demo-handler": {"agent": "business", "dispatch": True}})
    with pytest.raises(ops.OpsError) as broke:
        ops.handler_call(path, "demo-handler", "tick")
    round_said = ops.dispatch(path)["handlers"]["demo-handler"]
    for said in (str(broke.value), round_said["error"]):
        assert "printed no JSON object (exit 1): unexpected error ValueError" in said and "demo_handler.py:" in said
        assert "heron" not in said and "could not read" not in said
    assert "heron" not in "\n".join(ops_core.context(path)["conn"].iterdump())
    with pytest.raises(ops.OpsError) as refused:
        ops.handler_call(path, "demo-handler", "preview")
    assert str(refused.value) == "the handler demo-handler preview printed no JSON object (exit 1): error: the list is empty"


def test_a_handler_that_prints_what_is_no_utf8_does_not_end_the_round(tree):
    path = str(tree["project"])
    folder = tree["tree"] / "runtime" / "handlers"
    folder.mkdir(parents=True)
    (folder / "demo_handler.py").write_text('VERBS = ("tick",)\nimport sys\nsys.stdout.buffer.write(b"\\xff")\n'
                                            'sys.stderr.buffer.write(b"error: caf\\xe9 is closed")\nsys.exit(1)\n', encoding="utf-8")
    configure(tree, AGENTS, {"demo-handler": {"agent": "business", "dispatch": True}})
    assert ops.dispatch(path)["handlers"]["demo-handler"] == {
        "error": "the handler demo-handler tick printed no JSON object (exit 1): error: caf\ufffd is closed", "code": 1}


# --- what a mode released is shown when the request ends, however it ends --------------------------------------------


steps = st.load("steps")
ops_grants = st.load("ops_grants")
WENT_AHEAD = ("Some parts of this request went ahead without you, as your settings allow. They are in the list below. "
              "Read them and say if you accept them.")
WENT_AHEAD_PT = ("Algumas partes deste pedido seguiram sem você, como as suas configurações permitem. Elas estão na lista abaixo. "   # validate: allow english-only -- the approved sentence
                 "Leia e diga se aceita.")   # validate: allow english-only -- the approved Portuguese sentence


def acceptances(path, status="open") -> list:
    ctx = ops_core.context(path)
    return [p for p in ctx["store"].pending_list(ctx["conn"], status) if p["kind"] == "acceptance"]


def released_by_mode(path) -> list:
    ctx = ops_core.context(path)
    return [p["id"] for p in ctx["store"].pending_list(ctx["conn"], "resolved") if str(p["resolved_by"]).startswith("mode:")]


def with_step(tree, end: str):
    """'single', one text, and a step after it: the mode releases the text, and the store's own moves end the step (no container)."""
    path = str(tree["project"])
    request = planned(tree, "single")
    ctx = ops_core.context(path)
    step = steps.add_task(ctx["store"], ctx["conn"], "ingest", {"source": "survey", "file": "a.csv", "sha256": "0" * 64}, key="last",
                          title="Last", text="Last.", request_id=request, depends_on=["profile"])["task"]
    ops.run_next(path)
    ops.poll(path)  # the mode releases the text; a poll starts no task
    assert released_by_mode(path) and acceptances(path) == []  # the request has not ended yet
    ctx = ops_core.context(path)
    ctx["store"].task_claim(ctx["conn"], step)
    if end == "done":
        ctx["store"].step_task_move(ctx["conn"], step, state="done", by="code")
    else:
        ctx["store"].step_task_nothing(ctx["conn"], step, code="no_posts_planned", note="Nothing.", note_after="Nothing.")
    return path, request


@pytest.mark.parametrize("end, state", [("done", "done"), ("nothing", "cancelled")])
def test_a_request_that_a_step_ends_shows_what_the_mode_released(tree, end, state):
    path, request = with_step(tree, end)
    ops.dispatch(path)
    [shown] = acceptances(path)
    assert next(t for t in store_rows(tree) if t["id"] == request)["state"] == state
    assert shown["task_id"] == request and shown["payload"]["released"] == released_by_mode(path)
    assert shown["body"].startswith(f"{WENT_AHEAD}\n\nRequest {request} is done, and an autonomy mode released these deliveries")
    assert shown["payload"]["notes"] == [["DELIVERIES_WITHOUT_YOU", {}]]
    assert ops_grants.refusal_note.decision(shown, {"language": "pt-BR"})["body"].startswith(WENT_AHEAD_PT + "\n\nRequest ")


@pytest.mark.parametrize("word", ["approve", "reject"])
def test_the_acceptance_of_a_request_with_nothing_to_do_is_decided_and_not_asked_again(tree, word):
    path, request = with_step(tree, "nothing")
    ops.dispatch(path)
    [shown] = acceptances(path)
    getattr(ops, word)(path, shown["id"])
    ops.dispatch(path)
    ops.poll(path)
    assert acceptances(path) == [] and len(acceptances(path, "all")) == 1
    assert next(t for t in store_rows(tree) if t["id"] == request)["state"] == "cancelled"


def test_a_text_the_mode_released_is_shown_when_the_person_releases_the_last(tree):
    path = str(tree["project"])
    (tree["tree"] / "flows" / "two.json").write_text(json.dumps({"flow": "two", "title": "Two", "tasks": [
        {"key": "first", "skill": "demo-writes", "title": "First", "text": "write it."},
        {"key": "second", "skill": "demo-writes", "title": "Second", "text": "write it.", "depends_on": ["first"], "milestone": True}]}),
        encoding="utf-8")
    configure(tree, {"business": {**AGENTS["business"], "mode": "milestones"}})
    planned(tree, "two")
    ops.dispatch(path)
    [waiting] = [p for p in ops.pending(path)["pending"] if p["kind"] == "review"]
    ops.release(path, waiting["id"])
    ops.dispatch(path)
    [shown] = acceptances(path)
    assert shown["payload"]["released"] == released_by_mode(path) and waiting["id"] not in shown["payload"]["released"]


def test_a_poll_of_a_project_with_no_area_agents_left_shows_what_a_mode_released(tree):
    path, _ = with_step(tree, "done")
    configure(tree, {})
    ops.poll(path)
    [shown] = acceptances(path)
    assert shown["payload"]["released"] == released_by_mode(path)


def test_two_rounds_that_read_the_same_releases_open_one_acceptance(tree):
    path, request = with_step(tree, "done")
    ctx = ops_core.context(path)
    seen = ctx["store"].unlisted_releases(ctx["conn"])[request]  # what a second round read before the first one wrote
    ops.poll(path)
    assert ops_round._deliveries_acceptance(ops_core.context(path), request, seen) is None
    ops.poll(path)
    assert len(acceptances(path, "all")) == 1


def test_a_second_acceptance_lists_only_what_the_first_did_not(tree):
    path, request = with_step(tree, "done")
    ops.poll(path)
    first = released_by_mode(path)
    ctx = ops_core.context(path)
    ctx["store"].tasks_add(ctx["conn"], request, [{"key": "more", "skill": "demo-writes", "title": "More", "text": "write it."}])
    # tasks_add leaves the task with no agent; the plan's own tasks name theirs
    ctx["conn"].execute("UPDATE tasks SET agent = 'business' WHERE key = 'more'")
    ctx["conn"].commit()
    (tree["project"] / "docs" / "business" / "icp.md").unlink()  # so that the new task changes a file, and the mode releases it
    ops.dispatch(path)  # the new text is written
    ops.dispatch(path)  # and the mode releases it, which ends the request again
    new = [i for i in released_by_mode(path) if i not in first]
    assert new and [p["payload"]["released"] for p in acceptances(path)] == [first, new]


def test_a_request_the_person_cancels_asks_nothing(tree):
    path = str(tree["project"])
    request = planned(tree, "chain")
    ops.run_next(path)
    ops.poll(path)
    ops.cancel(path, request)
    ops.dispatch(path)
    assert released_by_mode(path) and acceptances(path, "all") == []


# --- never early, never about the past, and one refusal stops nothing ------------------------------------------------


def test_a_request_whose_planner_is_still_running_is_not_asked_about(tree):
    path, request = with_step(tree, "done")
    ctx = ops_core.context(path)
    run = ctx["conn"].execute("INSERT INTO task_runs (task_id, skill, model, adapter, web, started_at) VALUES (?, 'core-orchestrator', "
                              "'m', 'a', 0, '2026-01-01T00:00:00.000000Z')", (request,)).lastrowid
    ctx["conn"].commit()
    assert ctx["store"].unlisted_releases(ctx["conn"]) == {}
    ctx["conn"].execute("UPDATE task_runs SET status = 'ok' WHERE id = ?", (run,))
    ctx["conn"].commit()
    assert list(ctx["store"].unlisted_releases(ctx["conn"])) == [request]


def unmarked(tree) -> tuple:
    """A request a mode ended with no round after it, as one that ended before this version: (path, request)."""
    path = str(tree["project"])
    request = planned(tree, "single")
    ran = ops.run_next(path)
    ops_round._release(ops_core.context(path), ran["pending_id"], by="mode:autonomous")
    assert next(t for t in store_rows(tree) if t["id"] == request)["state"] == "done"
    return path, request


def test_a_request_that_ended_before_the_first_round_asks_nothing_and_a_new_one_asks(tree):
    path, old = unmarked(tree)
    ops.poll(path)
    ctx = ops_core.context(path)
    ctx["store"].task_remote_set(ctx["conn"], old, remote_id="item-1", remote_version="1", written_sha256=None)  # the board moves its time
    ops.dispatch(path)
    assert acceptances(path, "all") == []
    (tree["project"] / "docs" / "business" / "icp.md").unlink()
    new = planned(tree, "single")
    ops.dispatch(path)
    assert [p["task_id"] for p in acceptances(path, "all")] == [new]


def test_a_request_on_the_board_that_ends_after_the_first_round_is_asked_about(tree):
    path = str(tree["project"])
    ops.poll(path)
    request = planned(tree, "single")
    ctx = ops_core.context(path)
    ctx["store"].task_remote_set(ctx["conn"], request, remote_id="item-1", remote_version="1", written_sha256=None)
    ops.dispatch(path)
    assert [p["task_id"] for p in acceptances(path, "all")] == [request]


def test_a_request_that_refuses_its_acceptance_is_held_and_the_round_goes_on(tree, monkeypatch):
    path, request = with_step(tree, "done")
    ctx = ops_core.context(path)

    def refuses(*args, **kwargs):
        raise ctx["store"].StoreError("a pending decision's body is too long")

    monkeypatch.setattr(ctx["store"], "acceptance_open", refuses)
    sent = []
    monkeypatch.setattr(ops_round.ops_send_back, "send_back", lambda ctx, pending_id, by: sent.append(pending_id) or {"repair_id": 0})
    snapshot = {"reviews": [{"pending": {"id": 999}, "agent": "business", "task": {"id": 1}}],
                "agents": {"business": agent()}}
    decided = {"release": [], "send_back": [999]}
    ops_round._mode_releases(ctx, [], snapshot, decided)
    assert sent == [999] and [(h["task_id"], "too long" in h["why"]) for h in decided["held"]] == [(request, True)]
    assert "too long" in str(ops.dispatch(path)["held"])


def test_a_request_that_the_first_round_s_own_release_ends_is_asked_about(tree):
    path = str(tree["project"])
    request = planned(tree, "single")
    ops.run_next(path)      # a run by hand is no round: nothing has kept the moment yet
    ctx = ops_core.context(path)
    assert ctx["store"].cursor_peek(ctx["conn"], "acceptance:since") is None
    ops.poll(path)          # the first round: its release ends the request
    assert [p["task_id"] for p in acceptances(path)] == [request]


def test_the_card_of_an_acceptance_with_a_note_is_drawn_in_the_reader_s_language():
    bridge, asked = st.load("messaging_bridge"), []
    stub = SimpleNamespace(ops=SimpleNamespace(pending=lambda path, **keys: asked.append(keys) or {"body": "in their language"}))
    item = {"id": 7, "kind": "acceptance", "body": "stored", "payload": {"notes": [["DELIVERIES_WITHOUT_YOU", {}]]}}
    assert bridge.Bridge.for_reader(stub, {"path": "p"}, item, "telegram:1")["said_body"] == "in their language"
    assert asked == [{"pending_id": 7, "channel": "messaging", "sender": "telegram:1"}]
    bare = dict(item, payload={})
    assert bridge.Bridge.for_reader(stub, {"path": "p"}, bare, "telegram:1") == bare
