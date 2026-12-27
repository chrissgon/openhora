"""Tests of the chrome's models (`interface/js/app/models/chrome.js`, package A-6 of the new interface): the top bar, the left list (Rooms and Places, its
counters), the follow bar, the agent rail, the decision toasts, the world controls and the phone shell, built from the service's answers. The module is
pure, so it runs under Node over the demo fixtures (`interface/js/mocks/fixtures/`, the real operations' answers that scripts/demo_fixtures.py writes).
Every name, id and count a case checks is read from those fixture files and worked out here in Python, never typed as a literal (the plan's section 6,
rule 3b), so that a new dataset of the fixtures leaves these tests green. The cases of the state precedence (activity REQ-42) change copies of the
fixtures' own answers. One case draws the models in the blocks of a computer frame over the fake document.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_models_chrome.py
"""
from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from test_interface_blocks import run_node

REPO = Path(__file__).resolve().parents[2]
INTERFACE = REPO / "interface"
CHROME = INTERFACE / "js" / "app" / "models" / "chrome.js"
ROUTES = INTERFACE / "js" / "app" / "routes.js"
FIXTURES = INTERFACE / "js" / "mocks" / "fixtures"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")

PLANNING = "planning"
FINAL = {"done", "cancelled"}
TURN_REASONS = ["agent at max_parallel", "project at max_running", "artifact in use", "a code task of the request runs", "could not start, tried again shortly"]
PREFS = {"mode": "dark", "bubbles": "important", "daylight": "automatic", "sound": False, "seasons": True, "storage": "ok"}


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


PROJECTS = fixture("projects")
STATUS = fixture("status")
AGENTS = fixture("agents")
PENDING = fixture("pending")
COSTS = fixture("costs")
ENTRY = PROJECTS["projects"][0]
PID = ENTRY["id"]


def reads(**changes) -> dict:
    """The chosen project's answers as the fixtures hold them, with `changes` replacing a read (None leaves it out)."""
    own = {"status": STATUS, "agents": AGENTS, "pending": PENDING, "costs": COSTS}
    own.update(changes)
    return {PID: {k: v for k, v in own.items() if v is not None}}


def run(tmp_path: Path, body: str, **values) -> dict:
    """Run `body`, an ES module that imports the chrome as `C` and the routes as `R` and sets `out`, under Node; `values` are given as constants."""
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in values.items())
    script = tmp_path / "check.mjs"
    script.write_text(f'import * as C from "{CHROME.as_uri()}";\nimport * as R from "{ROUTES.as_uri()}";\n{consts}const out = {{}};\n'
                      f"{body}\nconsole.log(JSON.stringify(out));\n", encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def chrome(tmp_path: Path, projects=PROJECTS, project_reads=None, chosen=PID, memory=None) -> dict:
    return run(tmp_path, "Object.assign(out, C.chromeOf({ projects: P, reads: READS, chosen: CHOSEN, memory: MEMORY, prefs: PREFS }));",
               P=projects, READS=reads() if project_reads is None else project_reads, CHOSEN=chosen, MEMORY=memory or {}, PREFS=PREFS)


# --- what the fixtures say, worked out here --------------------------------------------------------------------------------------------------------


def owner(row: dict) -> str:
    return row.get("agent") or PLANNING


def all_tasks(status: dict) -> list:
    return [t for r in status.get("requests", []) for t in r.get("tasks", [])]


def working(status: dict, agents: dict) -> set:
    names = {owner(t) for t in all_tasks(status) if t.get("state") == "running"}
    if any(r.get("state") == "running" or r.get("routing") for r in status.get("requests", [])):
        names.add(PLANNING)
    return names & {a["name"] for a in agents["agents"]}


def area_key(agent: dict) -> str:
    return "reception" if agent["name"] == PLANNING else (agent.get("pack") or agent["name"])


def area_order(agents: dict) -> list:
    ordered = [a for a in agents["agents"] if a["name"] == PLANNING] + [a for a in agents["agents"] if a["name"] != PLANNING]
    keys = []
    for a in ordered:
        if area_key(a) not in keys:
            keys.append(area_key(a))
    return keys


def tracked(status: dict, choice=None):
    open_ = sorted((r for r in status.get("requests", []) if r.get("state") not in FINAL), key=lambda r: -r["id"])
    if not open_:
        return None, open_
    for r in open_:
        if r["id"] == choice:
            return r, open_
    for r in open_:
        if any(t.get("state") == "running" for t in r.get("tasks", [])) or r.get("routing"):
            return r, open_
    return open_[0], open_


# --- the module stays pure ---------------------------------------------------------------------------------------------------------------------------


def test_the_module_is_type_checked_and_pure():
    text = CHROME.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check\n"), "a new module of js/app carries the pragma"
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(("//", "*", "/**")))
    imports = re.findall(r'^\s*import\b.*?from\s+"([^"]+)"', code, re.M)
    assert imports == ["../routes.js", "./delivery.js", "./panel-state.js"], \
        "the chrome imports only the pure routes, to build the Places rows' hashes, the pure rows of what is not delivered and the pure words of a panel's state"
    for word in ("document", "window", "location", "history", "localStorage", "sessionStorage", "fetch(", "setTimeout", "addEventListener", "api."):
        assert word not in code, f"the chrome's models are pure: `{word}` is the shell's or a mount's"


def test_the_fixtures_hold_what_the_cases_need():
    assert ENTRY["config"]["accepted"] is True, "the fixtures' project is accepted"
    assert AGENTS["agents"] and any(a["name"] == PLANNING for a in AGENTS["agents"]), "the fixtures list the planning agent among the agents"
    assert any(a["name"] != PLANNING for a in AGENTS["agents"]), "the fixtures list an area agent"
    assert PENDING["pending"], "the fixtures hold an open decision"


# --- the top bar and the phone -----------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_top_bar_and_the_phone_carry_the_projects_the_inbox_and_no_invented_spend(tmp_path):
    out = chrome(tmp_path)
    switcher = [{"id": p["id"], "name": p["name"]} for p in PROJECTS["projects"]]
    top, phone = out["top"], out["phone"]
    assert top["projects"] == switcher and phone["projects"] == switcher
    assert top["selected"] == PID and phone["selected"] == PID
    assert top["inbox"] == {"state": "ready", "count": len(PENDING["pending"])} == phone["inbox"]
    # no credential meter and no live figure: the service has no credentials read (G-20) nor live read (G-19)
    assert top["credentials"] == [] and top["live"] is None and top["notLive"] == 0
    assert phone["credentials"] == [] and phone["live"] is None
    assert top["settings"] == {**PREFS, "lan": False, "disabled": False}, "the preferences as given; no LAN until pairing (G-38)"
    assert out["controls"] == {"canEdit": False}, "the editor is not offered until the layout read (G-27)"


@needs_node
def test_the_inbox_counts_open_pending_before_the_pending_read_and_loads_before_the_projects(tmp_path):
    out = chrome(tmp_path, project_reads=reads(pending=None))
    assert out["top"]["inbox"] == {"state": "ready", "count": ENTRY["open_pending"]}
    out = chrome(tmp_path, projects=None, project_reads={})
    assert out["top"]["inbox"] == {"state": "loading", "count": 0}
    assert out["list"]["state"] == "loading"


@needs_node
def test_the_spend_of_the_day_is_the_sum_of_the_agents_figures_the_service_gave(tmp_path):
    caps = COSTS["caps"]
    expected = {"usdRecorded": round(sum(c["usd_recorded"] for c in caps), 2), "usdReserved": round(sum(c["usd_reserved"] for c in caps), 2),
                "runs": sum(c["runs_total_today"] for c in caps), "read": True, "unpriced": unpriced(caps)}
    assert chrome(tmp_path)["spend"] == expected
    rows = AGENTS["agents"]
    from_agents = {"usdRecorded": round(sum(a["usd_recorded"] for a in rows), 2), "usdReserved": round(sum(a["usd_reserved"] for a in rows), 2),
                   "runs": sum(a["runs_total_today"] for a in rows), "read": True, "unpriced": unpriced(rows)}
    assert chrome(tmp_path, project_reads=reads(costs=None))["spend"] == from_agents
    assert chrome(tmp_path, project_reads=reads(costs=None, agents=None))["spend"]["read"] is False


def unpriced(rows: list) -> bool:
    return any(r.get("runs_today", 0) > 0 or r.get("runs_without_cost", 0) > 0 for r in rows)


def figures(*rows: tuple) -> dict:
    """A costs answer with one cap row for each (usd recorded, runs, runs on a cap, runs with no cost)."""
    return {"caps": [{"agent": f"a{i}", "usd_recorded": usd, "usd_reserved": 0.5, "runs_total_today": total, "runs_today": counted,
                      "runs_without_cost": lost} for i, (usd, total, counted, lost) in enumerate(rows)], "rows": []}


def two_listed() -> dict:
    other = {**copy.deepcopy(ENTRY), "id": "0123456789ab", "name": "Second shop"}
    return {**PROJECTS, "projects": [ENTRY, other]}


@needs_node
def test_the_top_bar_carries_the_chosen_projects_day_and_the_city_every_projects(tmp_path):
    two = {**reads(costs=figures((1.0, 2, 0, 0))), "0123456789ab": {"costs": figures((0.42, 1, 0, 0))}}
    day = {"usdRecorded": 1.0, "usdReserved": 0.5, "runs": 2, "read": True, "unpriced": False, "every": False}
    out = chrome(tmp_path, projects=two_listed(), project_reads=two)
    assert out["top"]["day"] == day and out["phone"]["day"] == day
    city = run(tmp_path, "Object.assign(out, C.chromeOf({ projects: P, reads: READS, chosen: CHOSEN, city: true, prefs: PREFS }));",
               P=two_listed(), READS=two, CHOSEN=PID, PREFS=PREFS)
    every = {"usdRecorded": 1.42, "usdReserved": 1.0, "runs": 3, "read": True, "unpriced": False, "every": True}
    assert city["top"]["day"] == every and city["phone"]["day"] == every


@needs_node
def test_a_day_with_one_unread_project_is_not_known(tmp_path):
    city = run(tmp_path, "Object.assign(out, C.chromeOf({ projects: P, reads: READS, chosen: CHOSEN, city: true, prefs: PREFS }));",
               P=two_listed(), READS=reads(), CHOSEN=PID, PREFS=PREFS)
    assert city["top"]["day"]["read"] is False
    assert chrome(tmp_path, project_reads=reads(costs=None, agents=None))["top"]["day"]["read"] is False
    refused = copy.deepcopy(PROJECTS)
    refused["projects"][0]["config"]["accepted"] = False
    assert chrome(tmp_path, projects=refused)["top"]["day"]["read"] is False, "a project not accepted gives no figures"


@needs_node
def test_runs_with_no_recorded_cost_make_the_day_unpriced(tmp_path):
    for row, expected in (((1.0, 2, 0, 0), False), ((0.0, 2, 2, 0), True), ((1.0, 2, 0, 1), True)):
        assert chrome(tmp_path, project_reads=reads(costs=figures(row)))["top"]["day"]["unpriced"] is expected, row


@needs_node
def test_a_row_without_figures_is_not_a_day_of_zero(tmp_path):
    bare = {"caps": [{"agent": "planning", "max_runs_per_day": 12}], "rows": []}
    assert chrome(tmp_path, project_reads=reads(costs=bare))["top"]["day"]["read"] is False
    capless = {"caps": [], "rows": [{"agent": "planning"}]}
    assert chrome(tmp_path, project_reads=reads(costs=capless))["top"]["day"]["read"] is False
    assert chrome(tmp_path, project_reads=reads(costs={"caps": [], "rows": []}))["top"]["day"]["read"] is True


@needs_node
def test_a_project_not_accepted_is_not_a_list_that_loads(tmp_path):
    refused = copy.deepcopy(PROJECTS)
    refused["projects"][0]["config"]["accepted"] = False
    out = chrome(tmp_path, projects=refused, project_reads=reads(agents=None, status=None))
    assert out["list"]["state"] == "not-accepted" and out["list"]["counters"] is None
    answered = chrome(tmp_path, project_reads={PID: {"notAccepted": True}})
    assert answered["list"]["state"] == "not-accepted"


# --- the left list --------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_list_holds_every_agent_once_by_area_in_the_configurations_order(tmp_path):
    out = chrome(tmp_path)["list"]
    assert out["state"] == "ready" and out["chosen"] == PID and out["tab"] == "rooms" and out["open"] is True
    project = next(p for p in out["projects"] if p["id"] == PID)
    keys = area_order(AGENTS)
    assert len(project["areas"]) == len(keys)
    rows = [a for area in project["areas"] for a in area["agents"]]
    assert sorted(r["id"] for r in rows) == sorted(a["name"] for a in AGENTS["agents"]), "every agent once, its service name as the row's id"
    reception = project["areas"][0]
    assert reception["name"] == "Reception" and [r["id"] for r in reception["agents"]] == [PLANNING]
    assert reception["agents"][0]["name"] == "Reception" and reception["agents"][0]["reception"] is True, "agents REQ-85: the row is named Reception"
    for area, key in zip(project["areas"][1:], keys[1:]):
        names = [a["name"] for a in AGENTS["agents"] if a["name"] != PLANNING and area_key(a) == key]
        assert [r["id"] for r in area["agents"]] == names, "the configuration's order inside an area (agents REQ-11)"
        assert all(r["name"] == r["id"] for r in area["agents"]), "an area agent's row shows the service's name as it came"
    by_name = {a["name"]: a for a in AGENTS["agents"]}
    for row in rows:
        agent = by_name[row["id"]]
        assert row["decisions"] == sum(1 for d in PENDING["pending"] if owner(d) == row["id"])
        assert (row["runs"], row["cap"]) == (agent["runs_today"], agent["max_runs_per_day"])
        assert "activity" not in row, "no activity line until the doing-now read (G-24)"


@needs_node
def test_the_counters_count_the_rooms_the_agents_and_the_working_ones(tmp_path):
    counters = chrome(tmp_path)["list"]["counters"]
    areas = len(area_order(AGENTS)) - 1   # the reception's room is one of the four fixed rooms
    assert counters == {"rooms": areas + 4, "agents": len(AGENTS["agents"]), "working": len(working(STATUS, AGENTS))}
    loading = chrome(tmp_path, project_reads=reads(agents=None))
    assert loading["list"]["counters"] == {"rooms": None, "agents": None, "working": None}
    assert loading["list"]["state"] == "loading"


@needs_node
def test_the_places_are_the_world_objects_and_each_opens_its_route(tmp_path):
    out = chrome(tmp_path)["list"]
    project = next(p for p in out["projects"] if p["id"] == PID)
    keys = [p["key"] for p in project["places"]]
    boards = ["board-reception"] + [f"board-{k}" for k in area_order(AGENTS)[1:]]
    assert keys == ["instructions", "held-files", "routines", "videos", "reminders", *boards, "archive", "control"]
    assert not any(p["key"].startswith("channel-") for p in project["places"]), "no channel row until the platforms read (G-9)"
    parsed = run(tmp_path, "out.routes = KEYS.map((k) => R.parse(C.placeHash(PID, k))); out.unknown = C.placeHash(PID, 'nowhere');", KEYS=keys, PID=PID)
    assert parsed["unknown"] is None
    for key, route in zip(keys, parsed["routes"]):
        assert route["project"] == PID
        if key == "control":
            assert route["name"] == "control"
        else:
            assert route["name"] == "object", key
            kind = "board" if key.startswith("board-") else key
            assert route["kind"] == kind
            assert route["objectId"] == {"board": key[len("board-"):], "archive": "sources"}.get(kind, "project")


@needs_node
def test_the_list_row_gives_back_the_agent_its_route_names(tmp_path):
    area_agent = next(a["name"] for a in AGENTS["agents"] if a["name"] != PLANNING)
    out = run(tmp_path, """
const model = C.chromeOf({ projects: P, reads: READS, chosen: PID, memory: { selected: AREA }, prefs: PREFS });
out.reception = C.agentIdOf(model.list.projects, PID, "Reception");
out.area = C.agentIdOf(model.list.projects, PID, AREA);
out.unknown = C.agentIdOf(model.list.projects, PID, "nobody-at-all");
out.hash = C.agentRowHash(model.list.projects, PID, "Reception");
out.listSelected = model.list.selected;
out.railSelected = model.rail.selected;
const reception = C.chromeOf({ projects: P, reads: READS, chosen: PID, memory: { selected: PLANNING }, prefs: PREFS });
out.receptionSelected = reception.list.selected;
""", P=PROJECTS, READS=reads(), PID=PID, AREA=area_agent, PLANNING=PLANNING, PREFS=PREFS)
    assert out["reception"] == PLANNING and out["area"] == area_agent and out["unknown"] is None
    assert out["hash"] == f"#/p/{PID}/agent/{PLANNING}"
    assert out["listSelected"] == area_agent and out["railSelected"] == area_agent
    assert out["receptionSelected"] == "Reception", "the list draws the reception's row selected by its row name"


# --- the follow bar -------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_follow_bar_tracks_the_request_of_decisions_req_10(tmp_path):
    request, open_ = tracked(STATUS)
    out = chrome(tmp_path)["follow"]
    assert request is not None, "the fixtures hold an open request"
    assert out["request"] == {"id": request["id"], "title": request["title"]}
    assert out["open"] == len(open_)
    tasks = sorted(request["tasks"], key=lambda t: t["id"])
    assert [s["title"] for s in out["steps"]] == [t["title"] for t in tasks]
    states = {"done", "running", "waiting", "failed"}
    assert [s["state"] for s in out["steps"]] == [t["state"] if t["state"] in states else "ready" for t in tasks]
    assert all(s["agent"] == ("Reception" if owner(t) == PLANNING else owner(t)) for s, t in zip(out["steps"], tasks))
    rooms = [s["room"] for s in out["steps"] if s["state"] == "running"]
    assert out["now"] == list(dict.fromkeys(rooms))
    # the person's choice wins while it is open; an unknown one falls back to the rule
    other = next(r for r in open_ if r["id"] != request["id"]) if len(open_) > 1 else request
    chosen = chrome(tmp_path, memory={"follow": other["id"]})["follow"]
    assert chosen["request"]["id"] == other["id"]
    assert chrome(tmp_path, memory={"follow": 10 ** 9})["follow"]["request"]["id"] == request["id"]


@needs_node
def test_the_follow_bar_is_hidden_with_no_open_request_and_its_arrows_go_round(tmp_path):
    closed = copy.deepcopy(STATUS)
    for r in closed["requests"]:
        r["state"] = "done"
    assert chrome(tmp_path, project_reads=reads(status=closed))["follow"] == {"request": None, "open": 0, "steps": [], "now": []}
    _, open_ = tracked(STATUS)
    ids = [r["id"] for r in open_]
    out = run(tmp_path, "out.next = IDS.map((id) => C.nextRequest(S, id, 1)); out.prev = IDS.map((id) => C.nextRequest(S, id, -1));", S=STATUS, IDS=ids)
    assert out["next"] == ids[1:] + ids[:1] and out["prev"] == ids[-1:] + ids[:-1]


# --- the rail ---------------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_rail_shows_each_agent_with_its_room_its_task_and_its_decisions(tmp_path):
    out = chrome(tmp_path)["rail"]
    assert out["project"] == ENTRY["name"] and out["accepted"] is True and out["statesRead"] is True
    keys = area_order(AGENTS)
    assert [a["room"] for a in out["agents"]] == sorted((area_key(a) for a in AGENTS["agents"]), key=keys.index)
    running = {}
    for t in sorted(all_tasks(STATUS), key=lambda t: t["id"]):
        if t.get("state") == "running":
            running.setdefault(owner(t), []).append(t)
    for agent in out["agents"]:
        mine = running.get(agent["id"], [])
        assert agent["task"] == ({"id": mine[0]["id"], "number": mine[0]["id"], "title": mine[0]["title"]} if mine else None)
        assert agent["moreTasks"] == max(0, len(mine) - 1)
        assert agent["decisions"] == sum(1 for d in PENDING["pending"] if owner(d) == agent["id"])
        assert ("area" in agent) is (agent["id"] != PLANNING), "the reception carries no area word"
    assert {a["id"] for a in out["agents"] if a["state"] == "working"} == working(STATUS, AGENTS)
    unread = chrome(tmp_path, project_reads=reads(agents=None))["rail"]
    assert unread["agents"] is None and unread["statesRead"] is False
    nostatus = chrome(tmp_path, project_reads=reads(status=None))["rail"]
    assert nostatus["statesRead"] is False


# --- the toasts ---------------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_toasts_are_the_decisions_opened_after_the_load_and_not_closed(tmp_path):
    keys = [f"{PID}/{d['id']}" for d in PENDING["pending"]]
    out = run(tmp_path, "out.keys = C.decisionKeys(P, READS);", P=PROJECTS, READS=reads())
    assert out["keys"] == keys
    assert chrome(tmp_path, memory={"baseline": keys})["toasts"]["items"] == [], "what was open at the load raises no toast"
    fresh = chrome(tmp_path, memory={"baseline": keys[1:], "closed": []})["toasts"]
    first = PENDING["pending"][0]
    assert fresh["items"] == [{"id": first["id"], "project": PID, "projectName": ENTRY["name"], "kind": first["kind"], "agent": owner(first),
                               "createdAt": first["created_at"]}]
    assert fresh["closed"] == [] and fresh["shifted"] is False
    shut = chrome(tmp_path, memory={"baseline": keys[1:], "closed": keys[:1]})["toasts"]
    assert shut["items"] == [], "a closed toast stays closed, by its key across projects"


# --- the agents' states (activity REQ-42's precedence, v1 from status and agents) ------------------------------------------------------------------------


def states_of(tmp_path: Path, status: dict, agents: dict, pending=None, accepted=True) -> dict:
    own = {"status": status, "agents": agents}
    if pending is not None:
        own["pending"] = pending
    out = run(tmp_path, "out.states = Object.fromEntries(C.agentStates(OWN, ACC));", OWN=own, ACC=accepted)
    return out["states"]


def bare(status: dict) -> dict:
    """The fixture's status with no request, no decision and nothing held."""
    s = copy.deepcopy(status)
    s["requests"], s["pending"], s["held"] = [], [], []
    return s


def one_agent() -> tuple[dict, str]:
    """The fixture's agents, with no queued task and no cap reached; and the name of its first area agent."""
    a = copy.deepcopy(AGENTS)
    for row in a["agents"]:
        row["queued"], row["runs_today"], row["usd_today"], row["enabled"], row["acting_mode"] = 0, 0, 0, True, row.get("mode") or "supervised"
    return a, next(row["name"] for row in a["agents"] if row["name"] != PLANNING)


def with_task(status: dict, agent: str, state: str, task_id: int = 900001, waiting_for=None) -> dict:
    s = copy.deepcopy(status)
    s["requests"].append({"id": task_id - 1, "state": "planned", "title": "r", "tasks": [{"id": task_id, "title": "t", "agent": agent, "state": state,
                                                                                         "waiting_for": waiting_for or []}]})
    return s


@needs_node
def test_the_state_precedence_of_activity_req_42(tmp_path):
    agents, name = one_agent()
    base = bare(STATUS)
    assert states_of(tmp_path, base, agents)[name] == "idle"
    running = with_task(base, name, "running")
    assert states_of(tmp_path, running, agents)[name] == "working"
    stopped = copy.deepcopy(agents)
    next(r for r in stopped["agents"] if r["name"] == name)["acting_mode"] = "stopped"
    assert states_of(tmp_path, running, stopped)[name] == "working", "(1) working comes before (2) off"
    assert states_of(tmp_path, base, stopped)[name] == "off"
    disabled = copy.deepcopy(agents)
    next(r for r in disabled["agents"] if r["name"] == name)["enabled"] = False
    decided = copy.deepcopy(base)
    decided["pending"] = [{"id": 900100, "kind": "review", "agent": name, "created_at": ""}]
    assert states_of(tmp_path, decided, disabled)[name] == "off", "(2) off comes before (3) waiting"
    assert states_of(tmp_path, decided, agents)[name] == "waiting"
    ready = with_task(base, name, "ready")
    held = copy.deepcopy(ready)
    held["held"] = [{"task_id": 900001, "agent": name, "reason": "a reason of its own"}]
    held_and_decided = copy.deepcopy(held)
    held_and_decided["pending"] = decided["pending"]
    assert states_of(tmp_path, held_and_decided, agents)[name] == "waiting", "(3) waiting comes before (4) held"
    assert states_of(tmp_path, held, agents)[name] == "held"
    turn = copy.deepcopy(ready)
    turn["held"] = [{"task_id": 900001, "agent": name, "reason": TURN_REASONS[0]}]
    assert states_of(tmp_path, turn, agents)[name] == "queued", "a turn reason keeps the task queued"
    assert states_of(tmp_path, ready, agents)[name] == "queued"
    capped = copy.deepcopy(agents)
    row = next(r for r in capped["agents"] if r["name"] == name)
    row["max_runs_per_day"] = max(1, row.get("max_runs_per_day") or 0)
    row["runs_today"], row["caps_in_use"] = row["max_runs_per_day"], {"runs": True, "spend": True}
    assert states_of(tmp_path, ready, capped)[name] == "held", "a reached cap holds a ready task"
    planned = with_task(base, name, "planned", waiting_for=[{"task_id": 1, "request_id": None, "reason": "r"}])
    assert states_of(tmp_path, planned, agents)[name] == "queued", "a planned task that waits on a dependency is queued"
    counted = copy.deepcopy(agents)
    next(r for r in counted["agents"] if r["name"] == name)["queued"] = 1
    assert states_of(tmp_path, base, counted)[name] == "queued"


@needs_node
def test_the_reception_works_while_a_request_is_routed_and_a_decision_with_no_agent_is_its(tmp_path):
    agents, _ = one_agent()
    routed = bare(STATUS)
    routed["requests"] = [{"id": 900000, "state": "requested", "title": "r", "routing": {"run": 1}, "tasks": []}]
    assert states_of(tmp_path, routed, agents)[PLANNING] == "working"
    decided = bare(STATUS)
    decided["pending"] = [{"id": 900100, "kind": "plan", "agent": None, "created_at": ""}]
    assert states_of(tmp_path, decided, agents)[PLANNING] == "waiting"
    # the pending read, when made, is the decisions' source, not the status read
    assert states_of(tmp_path, decided, agents, pending={"pending": []})[PLANNING] == "idle"


@needs_node
def test_a_project_not_accepted_draws_every_agent_not_accepted_and_raises_nothing(tmp_path):
    refused = copy.deepcopy(PROJECTS)
    refused["projects"][0]["config"]["accepted"] = False
    out = chrome(tmp_path, projects=refused)
    project = next(p for p in out["list"]["projects"] if p["id"] == PID)
    assert {r["state"] for area in project["areas"] for r in area["agents"]} == {"not-accepted"}
    assert out["rail"]["accepted"] is False
    assert out["top"]["inbox"] == {"state": "ready", "count": 0}
    assert out["toasts"]["items"] == []
    assert out["spend"]["runs"] == 0
    answered_412 = chrome(tmp_path, project_reads={PID: {**reads()[PID], "notAccepted": True}})
    assert answered_412["rail"]["accepted"] is False


# --- the blocks take the models ----------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_a_computer_frame_draws_the_models_of_the_fixtures(tmp_path):
    body = """
import "@FAKE@";
import { h } from "@JS@/dom.js";
import { createDesktopFrame } from "@JS@/screens/frame.js";
import * as C from "@JS@/app/models/chrome.js";
const model = C.chromeOf({ projects: P, reads: READS, chosen: PID, memory: { baseline: [] }, prefs: PREFS });
const frame = createDesktopFrame({ backdrop: () => h("div", {}) });
frame.top.set(model.top);
frame.list.set(model.list);
frame.follow.set(model.follow);
frame.rail.set(model.rail);
frame.toasts.set(model.toasts);
frame.controls.set(model.controls);
const text = (node) => node.textContent || "";
const out = {
  rows: Array.from(frame.list.el.querySelectorAll("[data-key]")).map((n) => n.getAttribute("data-key")).filter((k) => k.startsWith("agent:")),
  top: text(frame.top.el),
  follow: text(frame.follow.el),
  toasts: Array.from(frame.toasts.el.children).length,
};
console.log(JSON.stringify(out));
"""
    for k, v in {"P": PROJECTS, "READS": reads(), "PID": PID, "PREFS": PREFS}.items():
        body = f"const {k} = {json.dumps(v)};\n" + body
    out = run_node(tmp_path, body)
    assert sorted(out["rows"]) == sorted(f"agent:{PID}/{a['name']}" for a in AGENTS["agents"])
    assert f"{len(PENDING['pending'])}" in out["top"]
    request, _ = tracked(STATUS)
    assert request["title"] in out["follow"]
    assert out["toasts"] >= 1


# --- the terminal toast's notice (TERM-TOAST) -----------------------------------------------------------------------------------------------


@needs_node
def test_the_terminal_notice_of_each_state_on_each_layout_and_a_closed_key(tmp_path):
    out = run(tmp_path, """
const s = (state, command = null) => ({ state, command, message: null });
const at = (service, layout, closed = []) => C.terminalNoticeOf(service, { project: "northwind-site", layout, address: "192.0.2.10:8443", closed });
const accept = "openhora accept-config --project northwind-site";
Object.assign(out, {
  deskLost: at(s("unreachable"), "desk"), phoneLost: at(s("unreachable"), "phone"),
  refused: at(s("not-accepted", accept), "desk"), refusedPhone: at(s("not-accepted", accept), "phone"), noCommand: at(s("not-accepted"), "desk"),
  none: ["ready", "loading", "empty", "unknown-project"].map((state) => at(s(state, accept), "desk")),
  closedLost: at(s("unreachable"), "desk", ["unreachable"]), closedRefused: at(s("not-accepted", accept), "desk", new Set([`not-accepted\\nnorthwind-site\\n${accept}`])),
  otherCommand: at(s("not-accepted", accept + " --sha256 aa"), "desk", [`not-accepted\\nnorthwind-site\\n${accept}`]),
  otherProject: C.terminalNoticeOf(s("not-accepted", accept), { project: "harbor-app", layout: "desk", address: "a:1", closed: [`not-accepted\\nnorthwind-site\\n${accept}`] }),
});
""")
    accept = "openhora accept-config --project northwind-site"
    assert out["deskLost"] == {"key": "unreachable", "kind": "unreachable", "address": None, "retry": True}, "the computer: Try again, no address"
    assert out["phoneLost"] == {"key": "unreachable", "kind": "unreachable", "address": "192.0.2.10:8443", "retry": False}, "the phone: the address, and it polls"
    key = f"not-accepted\nnorthwind-site\n{accept}"
    assert out["refused"] == {"key": key, "kind": "not-accepted", "command": accept} == out["refusedPhone"]
    assert out["noCommand"] is None, "a project not accepted waits for the command a 412 gave"
    assert out["none"] == [None] * 4
    assert out["closedLost"] is None and out["closedRefused"] is None, "a closed key gives no notice"
    assert out["otherCommand"]["command"].endswith("--sha256 aa"), "a configuration changed again is a new notice"
    assert out["otherProject"]["key"].startswith("not-accepted\nharbor-app\n"), "another project's key is its own"


@needs_node
def test_the_kept_notices_forget_a_key_when_its_state_ends(tmp_path):
    out = run(tmp_path, """
const s = (state) => ({ state, command: null, message: null });
const key = `not-accepted\\n${PID}\\ncmd`;
const accepted = { projects: PROJECTS.projects.map((p) => ({ ...p, config: { ...p.config, accepted: true } })) };
const refused = { projects: PROJECTS.projects.map((p) => ({ ...p, config: { ...p.config, accepted: false } })) };
const keep = (closed, service, projects, reads = {}) => [...C.keptNotices(closed, { service, projects, reads })];
Object.assign(out, {
  lostStill: keep(["unreachable"], s("unreachable"), accepted), lostEnded: keep(["unreachable"], s("ready"), accepted), lostLoading: keep(["unreachable"], s("loading"), null),
  refusedStill: keep([key], s("not-accepted"), refused), acceptedEnded: keep([key], s("ready"), accepted, { [PID]: {} }),
  list412: keep([key], s("not-accepted"), accepted, { [PID]: { notAccepted: true } }),
  unknownProject: keep([key], s("loading"), null), switched: keep([key], s("ready"), accepted, { [PID]: { notAccepted: true } }),
  both: keep(["unreachable", key], s("unreachable"), refused), stranger: keep(["something else"], s("ready"), accepted),
});
""", PROJECTS=PROJECTS, PID=PID)
    key = f"not-accepted\n{PID}\ncmd"
    assert out["lostStill"] == ["unreachable"] and out["lostEnded"] == [] and out["lostLoading"] == [], "unreachable is forgotten as soon as the service is not unreachable"
    assert out["lostLoading"] == [], "(loading is not unreachable)"
    assert out["refusedStill"] == [key] and out["acceptedEnded"] == [], "a not-accepted key is forgotten once the project is accepted"
    assert out["list412"] == [key], "the list says accepted but a read answered 412: not accepted still"
    assert out["unknownProject"] == [key], "a list not read yet forgets nothing"
    assert out["switched"] == [key], "switching to another project and back forgets nothing: the key names its project"
    assert out["both"] == ["unreachable", key] and out["stranger"] == [], "only the two known kinds of key are kept"


@needs_node
def test_a_service_without_the_platforms_read_lists_the_messaging_apps_it_runs(tmp_path):
    bridge = {"platform": "telegram", "state": "running", "exit_code": None}
    row = {"code": None, "cause": "account", "since": "2026-09-03T14:05:00Z", "last": "2026-09-03T14:05:00Z", "count": 1}
    failing = {**bridge, "platform": "whatsapp-cloud", "delivery": [row]}

    def channels(messaging, project_reads=None):
        out = chrome(tmp_path, projects={**PROJECTS, "messaging": messaging}, project_reads=project_reads)["list"]
        return [p for p in next(p for p in out["projects"] if p["id"] == PID)["places"] if p["key"].startswith("channel-")]

    assert channels(bridge) == [{"key": "channel-telegram", "name": "Telegram", "icon": "message-square", "unread": True}], "one object, delivering: no mark"
    both = channels([bridge, failing])
    assert [(p["key"], p.get("warn")) for p in both] == [("channel-telegram", None), ("channel-whatsapp-cloud", True)]
    assert channels(None) == [] and channels([{"platform": "no such route/", "state": "running"}]) == []
    read = reads(platforms={"platforms": [{"platform": "whatsapp-cloud"}]})
    assert ["unread" in p for p in channels(bridge, read)] == [False], "a row of the platforms read is not marked as unread"
    assert [(p["key"], p.get("warn")) for p in channels([bridge, failing], read)] == [("channel-whatsapp-cloud", True)], \
        "once the platforms read answers, its rows are the channels, each with its bridge's mark"


@needs_node
def test_the_day_keeps_a_cost_under_half_a_cent_and_says_when_a_project_is_left_out(tmp_path):
    body = "Object.assign(out, C.chromeOf({ projects: P, reads: READS, chosen: CHOSEN, city: true, prefs: PREFS }));"
    two = {**reads(costs=figures((0.004, 1, 0, 0))), "0123456789ab": {"costs": figures((0.0, 0, 0, 0))}}
    city = run(tmp_path, body, P=two_listed(), READS=two, CHOSEN=PID, PREFS=PREFS)
    assert city["top"]["day"]["usdRecorded"] == 0.004 and "left" not in city["top"]["day"]
    refused = two_listed()
    refused["projects"][1]["config"] = {**refused["projects"][1]["config"], "accepted": False}
    city = run(tmp_path, body, P=refused, READS=two, CHOSEN=PID, PREFS=PREFS)
    assert city["top"]["day"]["left"] is True and city["phone"]["day"]["left"] is True and city["top"]["day"]["every"] is True


def test_a_late_refusal_names_its_text_and_project_and_leads_to_its_place(tmp_path):
    out = run(tmp_path, """
const projects = { projects: [{ id: PID, name: "First project" }] };
const late = (place, id = "", order = 1) => C.lateNoticeOf({ key: `k-${place}`, place, project: PID, id, order }, projects);
out.none = C.lateNoticeOf(null, projects);
out.chat = late("chat", "planning");
out.profile = late("profile", "ada", 2);
out.memory = late("memory", "ada");
out.instructions = late("instructions");
out.description = late("description", "prices");
out.routine = late("routine");
out.unnamed = C.lateNoticeOf({ key: "k", place: "routine", project: "gone", id: "", order: 1 }, null).sentence;
""", PID=PID)
    assert out["none"] is None
    chat = out["chat"]
    assert (chat["key"], chat["kind"], chat["of"], chat["agent"], chat["tab"]) == ("late\n1", "late", "k-chat", "planning", "Chat")
    assert chat["title"] == "Your message did not go through" and chat["sentence"] == "It was for Reception, in First project. Open it to read why."
    assert chat["hash"] == f"#/p/{PID}/agent/planning"
    said = {name: out[name]["sentence"] for name in ("profile", "memory", "instructions", "description", "routine")}
    assert said == {name: f"It is {what}, in First project. Open it to read why." for name, what in
                    (("profile", "the profile of Ada"), ("memory", "a memory of Ada"), ("instructions", "the instructions"),
                     ("description", "the description of prices"), ("routine", "the new routine"))}
    assert {out[name]["title"] for name in said} == {"Your text was not saved"} and out["profile"]["key"] == "late\n2"
    assert [out[name]["tab"] for name in said] == ["Profile", "Profile", None, None, None]
    assert [out[name]["hash"] for name in said] == [f"#/p/{PID}/agent/ada", f"#/p/{PID}/agent/ada", f"#/p/{PID}/object/instructions/project",
                                                    f"#/p/{PID}/object/source/prices", f"#/p/{PID}/object/routines/project"]
    assert out["unnamed"] == "It is the new routine, in gone. Open it to read why."
