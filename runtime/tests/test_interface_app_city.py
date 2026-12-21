"""Tests of the city's model and mount (package C-1 of the new interface): `interface/js/app/models/city.js` and `interface/js/app/mount/city.js`,
SCREEN-2 on a computer and on a phone, fed from the service's answers.

The model is pure and runs under Node over the demo fixtures (`interface/js/mocks/fixtures/`): one building per project of the list, named as the list names
it, with its agents and its waiting signal for the twin list, and the city's state for the service's and the browser's. The mount runs over the fake
context of `test_interface_app_building.py` (a fake read cache and a fake client that record what the mount reads): it reads each accepted project's
agents and nothing else, lets them go when a project leaves the list or the city closes, opens a building's route, and asks one reload on Try again. Last,
the shell draws the city through this mount. The names, ids and counts a case checks come from the fixture files (the plan's section 6, rule 3b); a
second project is a copy of the fixtures' first under another id.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_city.py
"""
from __future__ import annotations

import copy
import json

from test_interface_app_building import AGENTS, JS_APP, PENDING, PID, PROJECTS, SHELL, fixture, needs_node, node, other_id, pure_module, run_node

NAMES = [p.get("name") or p["id"] for p in PROJECTS["projects"]]


def two_projects() -> dict:
    """The fixtures' list with a second project, not accepted, after the first."""
    second = copy.deepcopy(PROJECTS["projects"][0])
    second.update({"id": other_id(PID), "name": f"{NAMES[0]} two", "config": {**second.get("config", {}), "accepted": False}, "open_pending": 0})
    return {"projects": [*copy.deepcopy(PROJECTS["projects"]), second]}


def test_the_model_is_type_checked_and_pure():
    pure_module(JS_APP / "models" / "city.js", ["./chrome.js", "../dress.js"])


@needs_node
def test_one_building_per_project_with_its_agents_and_waiting_signal(tmp_path):
    listing = two_projects()
    out = node(tmp_path, r"""
import { agentReadsOf, cityProjects } from "@JS@/app/models/city.js";
const L = LISTING.projects;
const [a, b] = L;
const read = { [a.id]: { agents: FIX.agents, pending: FIX.pending }, [b.id]: { agents: FIX.agents } };
console.log(JSON.stringify({
  read: cityProjects(L, read), unread: cityProjects(L, {}), refused: cityProjects(L, { [a.id]: { agents: FIX.agents, notAccepted: true } }),
  wanted: agentReadsOf(L),
}));
""".replace("LISTING", json.dumps(listing)))
    first, second = listing["projects"]
    assert [p["id"] for p in out["read"]] == [first["id"], second["id"]] and [p["name"] for p in out["read"]] == [NAMES[0], second["name"]], \
        "the list's order and names"
    assert out["read"][0]["agents"] == len(AGENTS["agents"]) and out["read"][0]["waiting"] is (len(PENDING["pending"]) > 0), \
        "an accepted project read: its agents counted and its waiting signal from its pending decisions"
    assert "agents" not in out["read"][1], "a project the list holds as not accepted counts no agent, whatever was read"
    assert out["unread"][0].get("waiting") is (first["open_pending"] > 0) and "agents" not in out["unread"][0], \
        "before its reads answered: the list's own count of open decisions, and no agent count"
    assert "agents" not in out["refused"][0], "a project whose read answered 412 counts no agent"
    assert out["wanted"] == [first["id"]], "the city reads the agents of the projects the list holds as accepted only"


@needs_node
def test_the_city_state_is_the_services_then_the_canvas(tmp_path):
    out = node(tmp_path, r"""
import { cityStateOf } from "@JS@/app/models/city.js";
const s = (state) => ({ state, command: null, message: null });
const out = {};
for (const state of ["loading", "empty", "unreachable", "ready", "not-accepted", "unknown-project"]) out[state] = [cityStateOf(s(state), true), cityStateOf(s(state), false)];
console.log(JSON.stringify(out));
""")
    assert out == {"loading": ["loading", "loading"], "empty": ["empty", "empty"], "unreachable": ["unreachable", "unreachable"],
                   "ready": ["ready", "no-canvas"], "not-accepted": ["ready", "no-canvas"], "unknown-project": ["ready", "no-canvas"]}


@needs_node
def test_the_mount_draws_the_buildings_opens_one_and_reads_the_accepted_projects_agents_only(tmp_path):
    listing = two_projects()
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/city.js";
const L = LISTING.projects;
const m = mount(ctxOf("#/", { projects: L }));
m.update(ctxOf("#/", { projects: L }));
await settle();
const buildings = all(m.el, ".wb-scr-02-bld");
const labels = buildings.map((b) => b.attrs["aria-label"]);
buildings[0].click();
const usedFirst = [...reads.used];
m.update(ctxOf("#/", { projects: L.slice(1) }));
const releasedOnLeave = [...reads.released];
m.update(ctxOf("#/", { projects: L }));
m.dispose();
console.log(JSON.stringify({ state: m.el.querySelector(".wb-scr-02-city").attrs["data-state"], labels, goes, usedFirst, releasedOnLeave,
  released: reads.released, calls: calls.map((c) => c.join(" ")), writes: writes(), building: routes.buildingHash(L[0].id) }));
""".replace("LISTING", json.dumps(listing)))
    first, second = listing["projects"]
    assert out["state"] == "ready" and out["labels"] == [f"Open {NAMES[0]}", f"Open {second['name']}"], "one building per project, named as the list names it"
    assert out["goes"] == [out["building"]], "a building opens its project's building (FLOW-1)"
    assert out["usedFirst"] == ["|projects", f"{first['id']}|agents"], "the agents of the accepted project only, and the list's own read (G-4's start line)"
    assert out["releasedOnLeave"] == [f"{first['id']}|agents"], "a project that leaves the list lets its read go"
    assert sorted(out["released"]) == sorted(["|projects", f"{first['id']}|agents", f"{first['id']}|agents"]), "the city closing lets every read go"
    assert set(out["calls"]) == {f"agents {first['id']}", "projects"} and out["writes"] == [], "the mount reads the agents and sends no write"


@needs_node
def test_the_states_empty_unreachable_and_the_canvas_refused(tmp_path):
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/city.js";
const L = FIX.projects.projects;
const state = (m) => m.el.querySelector(".wb-scr-02-city").attrs["data-state"];
const empty = mount(ctxOf("#/", { projects: [], service: { state: "empty", command: null, message: null } }));
empty.update(ctxOf("#/", { projects: [], service: { state: "empty", command: null, message: null } }));
const lost = mount(ctxOf("#/"));
lost.update(ctxOf("#/", { service: { state: "unreachable", command: null, message: null } }));
lost.el.querySelector(".wb-scr-02-band button").click();
const create = document.createElement;
document.createElement = (tag) => { const n = create(tag); if (tag === "canvas") n.getContext = () => null; return n; };
const blank = mount(ctxOf("#/"));
blank.update(ctxOf("#/"));
document.createElement = create;
const phone = mount(ctxOf("#/", { layout: "phone" }));
phone.update(ctxOf("#/", { layout: "phone", service: { state: "unreachable", command: null, message: null } }));
console.log(JSON.stringify({
  empty: { state: state(empty), card: text(empty.el, ".wb-scr-02-state"), code: text(empty.el, ".wb-scr-02-state code") },
  lost: { state: state(lost), band: text(lost.el, ".wb-scr-02-band"), buildings: all(lost.el, ".wb-scr-02-bld").length, reloads },
  blank: { state: state(blank), place: text(blank.el, ".wb-scr-02-state") },
  phone: { notice: text(phone.el, ".wb-blk-pnotice") },
}));
""")
    assert out["empty"]["state"] == "empty" and "The service has no project." in out["empty"]["card"]
    assert out["empty"]["code"] == "", "no start command until the service gives it in the project list (G-4): nothing is invented"
    assert out["lost"]["state"] == "unreachable" and "Try again" in out["lost"]["band"] and out["lost"]["buildings"] == min(3, len(NAMES)), \
        "the band over the city last read"
    assert out["lost"]["reloads"] == 1, "Try again asks one reload"
    assert out["blank"]["state"] == "no-canvas" and all(n in out["blank"]["place"] for n in NAMES), "the canvas refused: the twin list in full"
    assert "127.0.0.1:8765" in out["phone"]["notice"], "on a phone the shell's notice names the address the page was opened on"


@needs_node
def test_the_shell_draws_the_city_through_the_mount(tmp_path):
    out = run_node(tmp_path, SHELL.replace("__FIX__", json.dumps({n: fixture(n) for n in ("projects", "versions", "status", "agents", "pending", "costs")}))
                   .replace("__START__", json.dumps("#/")) + r"""
app.start();
await settle();
console.log(JSON.stringify({ base: app.state().base, state: root.querySelector(".wb-scr-02-city").attrs["data-state"],
  buildings: all(root, ".wb-scr-02-bld").map((b) => b.attrs["aria-label"]), agents: calls.filter((c) => c[0] === "agents").map((c) => c[1]) }));
""")
    accepted = [p["id"] for p in PROJECTS["projects"] if p.get("config", {}).get("accepted")]
    assert out["base"] == "city" and out["state"] == "ready" and out["buildings"] == [f"Open {n}" for n in NAMES[:3]]
    assert sorted(set(out["agents"])) == sorted(accepted), "the city reads each accepted project's agents"
