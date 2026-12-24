"""Tests of the city's model and mount (package C-1 of the new interface): `interface/js/app/models/city.js` and `interface/js/app/mount/world.js`,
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

from test_interface_app_building import AGENTS, JS_APP, PENDING, PID, PROJECTS, SHELL, fixture, needs_node, other_id, pure_module, run_node
from test_interface_app_building import node as building_node

NAMES = [p.get("name") or p["id"] for p in PROJECTS["projects"]]


FRAMES = r"""
// the city's world draws on animation frames: a queue the test pumps by hand
const frameQueue = [];
globalThis.requestAnimationFrame = (fn) => { frameQueue.push(fn); return frameQueue.length; };
globalThis.cancelAnimationFrame = () => {};
const frames = async (n = 8) => { for (let i = 0; i < n; i++) { for (const f of frameQueue.splice(0)) f(performance.now()); await new Promise((r) => setTimeout(r, 4)); } };
const twinNames = (m) => all(m.el, ".wb-scr-02-twin button").map((b) => b.textContent);
"""


def node(tmp_path, body: str, **extra) -> dict:
    return building_node(tmp_path, FRAMES + body, **extra)


def two_projects() -> dict:
    """The fixtures' list with a second project, not accepted, after the first."""
    second = copy.deepcopy(PROJECTS["projects"][0])
    second.update({"id": other_id(PID), "name": f"{NAMES[0]} two", "config": {**second.get("config", {}), "accepted": False}, "open_pending": 0})
    return {"projects": [*copy.deepcopy(PROJECTS["projects"]), second]}


def test_the_model_is_type_checked_and_pure():
    pure_module(JS_APP / "models" / "city.js", ["./chrome.js", "../dress.js", "../world.js", "../../office/city/plan.js", "../../office/art/city/facade.js",
                                                "../../office/art/core/rng.js", "../../office/hash.js"])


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
def test_a_building_has_one_floor_per_area_room_clamped_to_one_to_four(tmp_path):
    listing = two_projects()
    out = node(tmp_path, r"""
import { cityProjects } from "@JS@/app/models/city.js";
const L = LISTING.projects;
const row = (name, pack) => ({ name, pack });
const reception = row("planning", "planning");
const two = { agents: [reception, row("ada", "engineering"), row("bruno", "marketing"), row("carl", "marketing")] };
const six = { agents: [reception, ...["a", "b", "c", "d", "e", "f"].map((n) => row(`agent-${n}`, `pack-${n}`))] };
const alone = { agents: [reception] };
const packs = { agents: [reception, row("dev", "dev"), row("qa", "qa")] };
const config = { areas: [{ agent: "dev", area: "engineering" }, { agent: "qa", area: "engineering" }] };
const floors = (agents, configRead) => cityProjects([L[0]], { [L[0].id]: { agents, ...(configRead ? { configRead } : {}) } })[0].floors;
console.log(JSON.stringify({ two: floors(two), six: floors(six), alone: floors(alone), packs: floors(packs), mapped: floors(packs, config),
  unread: cityProjects(L, {})[0], notAccepted: cityProjects(L, { [L[1].id]: { agents: two } })[1] }));
""".replace("LISTING", json.dumps(listing)))
    assert out["two"] == 2, "the areas engineering and marketing, the Reception left out"
    assert out["six"] == 4, "six areas draw four floors"
    assert out["alone"] == 1, "the Reception alone: the least, one floor"
    assert out["packs"] == 2 and out["mapped"] == 1, "a configuration that maps two packs into one area gives one floor fewer than the packs"
    assert "floors" not in out["unread"], "a project whose agents are not read has no floors"
    assert "floors" not in out["notAccepted"], "a project not accepted has no floors"


@needs_node
def test_a_clock_that_only_moved_on_keeps_an_interiors_key_and_what_the_world_is_made_from_changes_it(tmp_path):
    """The service's `now` differs at every read, so it is no part of the key (W2-145): what the clock decides is in it, the dress by the date and the light by the offset."""
    out = node(tmp_path, r"""
import { interiorOf } from "@JS@/app/models/city.js";
const entry = { id: "p1", name: "One", config: { accepted: true } };
const agents = { agents: [{ name: "planning", pack: "planning" }, { name: "ada", pack: "engineering" }] };
const at = (now, offset = 0, more = {}) => interiorOf({ entry, reads: { agents, clock: { zone: "UTC", now, offset_minutes: offset }, ...more }, daylight: "day" }).key;
const base = at("2026-03-10T12:00:00Z");
console.log(JSON.stringify({ later: at("2026-03-10T12:00:30Z") === base, dress: at("2026-12-24T12:00:00Z") === base, offset: at("2026-03-10T12:00:00Z", 60) === base,
  status: at("2026-03-10T12:00:00Z", 0, { agentStates: { agents: [{ agent: "ada", state: "waiting" }] } }) === base }));
""")
    assert out == {"later": True, "dress": False, "offset": False, "status": False}, out


@needs_node
def test_the_mount_reads_each_accepted_projects_configuration_for_its_floors(tmp_path):
    listing = two_projects()
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/world.js";
const L = LISTING.projects;
api.configRead = async (...args) => { calls.push(["configRead", ...args]); return {}; };
const heads = (m) => all(m.el, ".wb-scr-02-twin button").length;
const m = mount(ctxOf("#/", { projects: L }));
m.update(ctxOf("#/", { projects: L }));
await settle();
const usedFirst = [...reads.used];
m.update(ctxOf("#/", { projects: L.slice(1) }));
const releasedOnLeave = [...reads.released];
m.dispose();
// a client without the read leaves the city as it was
delete api.configRead;
const calm = mount(ctxOf("#/", { projects: L }));
calm.update(ctxOf("#/", { projects: L }));
await settle();
calm.update(ctxOf("#/", { projects: L }));
console.log(JSON.stringify({ usedFirst, releasedOnLeave, released: reads.released, calls: calls.map((c) => c.join(" ")), calm: heads(calm) }));
""".replace("LISTING", json.dumps(listing)))
    first = listing["projects"][0]
    assert f"{first['id']}|config-read" in out["usedFirst"] and f"{first['id']}|agents" in out["usedFirst"], "each accepted project's configuration is read beside its agents"
    assert f"{first['id']}|config-read" in out["releasedOnLeave"], "a project that leaves the list lets its configuration go"
    assert out["released"].count(f"{first['id']}|config-read") == 1, "the city closing lets the rest go once"
    assert f"configRead {first['id']}" in out["calls"] and out["calm"] == 2


@needs_node
def test_the_mount_draws_the_floors_its_configuration_gives_and_a_412_leaves_one(tmp_path):
    listing = two_projects()
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/world.js";
const L = LISTING.projects;
api.configRead = async (...args) => { calls.push(["configRead", ...args]); return {}; };
const height = (m) => Number(m.el.querySelector(".wb-scr-02-bld").attrs["data-floors"]);
STATES[`${L[0].id}|config-read`] = answered({});
const m = mount(ctxOf("#/", { projects: L }));
m.update(ctxOf("#/", { projects: L })); await settle(); await frames();
const before = height(m);
STATES[`${L[0].id}|config-read`] = answered({ areas: [{ agent: "bruno", area: "engineering" }, { agent: "clara", area: "engineering" }] });
m.update(ctxOf("#/", { projects: L })); await settle(); await frames();
const mapped = height(m);
STATES[`${L[0].id}|config-read`] = refused(412);
m.update(ctxOf("#/", { projects: L })); await settle(); await frames();
const refusedH = height(m);
console.log(JSON.stringify({ before, mapped, refusedH }));
""".replace("LISTING", json.dumps(listing)))
    assert out["before"] == 3, "the fixture's agents fill three areas besides the Reception: 3 floors"
    assert out["mapped"] == 1, "the configuration maps bruno and clara into engineering: 1 floor"
    assert out["refusedH"] == 1, "a 412 marks the project not accepted: no floors, 1 is drawn"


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
import { mount } from "@JS@/app/mount/world.js";
const L = LISTING.projects;
const m = mount(ctxOf("#/", { projects: L }));
m.update(ctxOf("#/", { projects: L }));
await settle();
const buildings = all(m.el, ".wb-scr-02-twin button");
const labels = buildings.map((b) => b.textContent);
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
    assert out["state"] == "ready" and out["labels"] == [NAMES[0], second["name"]], "one building per project (its twin entry), named as the list names it"
    assert out["goes"] == [out["building"]], "a building opens its project's building (FLOW-1)"
    assert out["usedFirst"] == ["|projects", f"{first['id']}|agents"], "the agents of the accepted project only, and the list's own read (G-4's start line)"
    assert out["releasedOnLeave"] == [f"{first['id']}|agents"], "a project that leaves the list lets its read go"
    assert sorted(out["released"]) == sorted(["|projects", f"{first['id']}|agents", f"{first['id']}|agents"]), "the city closing lets every read go"
    assert set(out["calls"]) == {f"agents {first['id']}", "projects"} and out["writes"] == [], "the mount reads the agents and sends no write"


@needs_node
def test_the_states_empty_unreachable_and_the_canvas_refused(tmp_path):
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/world.js";
const L = FIX.projects.projects;
const state = (m) => m.el.querySelector(".wb-scr-02-city").attrs["data-state"];
const empty = mount(ctxOf("#/", { projects: [], service: { state: "empty", command: null, message: null } }));
empty.update(ctxOf("#/", { projects: [], service: { state: "empty", command: null, message: null } }));
// the page puts the terminal toast in the chrome's toasts (main.js); the toasts block draws it, and its Try again is the toasts handler's
const withNotice = (hash, options) => {
  const made = ctxOf(hash, options);
  made.chrome = { ...made.chrome, toasts: { ...made.chrome.toasts, notice: terminalNoticeOf(made.service, { project: null, layout: made.layout, address: made.address }) } };
  return made;
};
const first = ctxOf("#/");
first.handlers = { toasts: { onRetry: () => first.reload() } };
const lost = mount(first);
const lostCtx = withNotice("#/", { service: { state: "unreachable", command: null, message: null } });
lost.update(lostCtx);
await settle();
lost.update(lostCtx);
all(lost.el, ".wb-blk-toast-term button").find((b) => b.textContent === "Try again").click();
const create = document.createElement;
document.createElement = (tag) => { const n = create(tag); if (tag === "canvas") n.getContext = () => null; return n; };
const blank = mount(ctxOf("#/"));
blank.update(ctxOf("#/"));
document.createElement = create;
const phone = mount(ctxOf("#/", { layout: "phone" }));
phone.update(withNotice("#/", { layout: "phone", service: { state: "unreachable", command: null, message: null } }));
console.log(JSON.stringify({
  empty: { state: state(empty), card: text(empty.el, ".wb-scr-03-state"), code: text(empty.el, ".wb-scr-03-state code") },
  lost: { state: state(lost), band: lost.el.querySelector(".wb-scr-02-band") ? "band" : null, toast: text(lost.el, ".wb-blk-toast-term"), buildings: all(lost.el, ".wb-scr-02-twin button").length, reloads },
  blank: { state: state(blank), place: text(blank.el, ".wb-scr-03-state") },
  phone: { notice: text(phone.el, ".wb-blk-toast-term"), pnotice: phone.el.querySelector(".wb-blk-pnotice") === null, items: all(phone.el, ".wb-blk-toast").length },
}));
""")
    assert out["empty"]["state"] == "empty" and "The service has no project." in out["empty"]["card"]
    assert out["empty"]["code"] == "", "no start command until the service gives it in the project list (G-4): nothing is invented"
    assert out["lost"]["state"] == "unreachable" and "Try again" in out["lost"]["toast"] and out["lost"]["band"] is None \
        and out["lost"]["buildings"] == min(3, len(NAMES)), "the terminal toast over the city last read, no band"
    assert out["lost"]["reloads"] == 1, "Try again asks one reload"
    assert out["blank"]["state"] == "no-canvas" and all(n in out["blank"]["place"] for n in NAMES), "the canvas refused: the twin list in full"
    assert "127.0.0.1:8765" in out["phone"]["notice"] and out["phone"]["pnotice"] and out["phone"]["items"] == 1, \
        "on a phone the terminal toast, alone in the toasts place, names the address the page was opened on"


@needs_node
def test_the_shell_draws_the_city_through_the_mount(tmp_path):
    out = run_node(tmp_path, SHELL.replace("__FIX__", json.dumps({n: fixture(n) for n in ("projects", "versions", "status", "agents", "pending", "costs")}))
                   .replace("__START__", json.dumps("#/")) + r"""
app.start();
await settle();
console.log(JSON.stringify({ base: app.state().base, state: root.querySelector(".wb-scr-02-city").attrs["data-state"],
  buildings: all(root, ".wb-scr-02-twin button").map((b) => b.textContent), agents: calls.filter((c) => c[0] === "agents").map((c) => c[1]) }));
""")
    accepted = [p["id"] for p in PROJECTS["projects"] if p.get("config", {}).get("accepted")]
    assert out["base"] == "world" and out["state"] == "ready" and out["buildings"] == NAMES[:3]
    assert sorted(set(out["agents"])) == sorted(accepted), "the city reads each accepted project's agents"


@needs_node
def test_clicking_an_agent_in_an_interior_opens_that_projects_agent_route(tmp_path):
    """M16: the route stays the city's while zoomed in, but a click on an agent in a mounted interior goes to its own project's agent drawer."""
    listing = two_projects()
    out = node(tmp_path, r"""
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, removeEventListener() {} });
import { mount } from "@JS@/app/mount/world.js";
const L = LISTING.projects;
STATES[`${L[0].id}|config-read`] = answered({});
api.configRead = async () => ({});
const m = mount(ctxOf("#/", { projects: L }));
m.update(ctxOf("#/", { projects: L }));
await settle(); await frames();
// the fake document measures nothing: the world's box is given one, and the camera measured again
m.el.querySelector(".wb-scr-02-world").getBoundingClientRect = () => ({ width: 1440, height: 900, top: 0, left: 0, right: 1440, bottom: 900 });
m.camera.remeasure();
// fly to the first building, at the interior level or above
m.camera.flyTo({ kind: "building", id: L[0].id });
await frames(4);
let figures = [];
for (let i = 0; i < 80 && !figures.length; i++) {
  await frames(2);
  m.update(ctxOf("#/", { projects: L }));
  figures = all(m.el, ".wb-scr-02-int [data-agent]").filter((f) => f.attrs["data-agent"] !== "planning");
}
const before = goes.length;
if (figures.length) figures[0].click();
console.log(JSON.stringify({ figures: figures.length, interiors: all(m.el, ".wb-scr-02-int").length, goes: goes.slice(before), project: L[0].id }));
""".replace("LISTING", json.dumps(listing)))
    assert out["interiors"] >= 1, "zoomed in, the interior of the building in view is mounted"
    assert out["figures"] >= 1 and len(out["goes"]) == 1 and out["goes"][0].startswith(f"#/p/{out['project']}/agent/"), \
        "a click on an agent pushes that project's agent route (the building base opens it)"


STAGE = r"""
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, removeEventListener() {} });
import { mount } from "@JS@/app/mount/world.js";
const L = LISTING.projects;
STATES[`${L[0].id}|config-read`] = answered({});
api.configRead = async () => ({});
const m = mount(ctxOf("#/", { projects: L }));
m.update(ctxOf("#/", { projects: L }));
await settle(); await frames();
m.el.querySelector(".wb-scr-02-world").getBoundingClientRect = () => ({ width: 1440, height: 900, top: 0, left: 0, right: 1440, bottom: 900 });
m.camera.remeasure();
const button = (label) => all(m.el, "button").find((b) => b.attrs["aria-label"] === label);
const settleCity = async (n = 30) => { for (let i = 0; i < n; i++) { await frames(2); m.update(ctxOf("#/", { projects: L })); } };
const statusReads = () => [...reads.used].filter((k) => k.endsWith("|status"));
"""


@needs_node
def test_zoom_in_zoom_out_and_fit_work_in_the_city(tmp_path):
    """B2: the world's three controls are wired in the city as the building wires them."""
    out = node(tmp_path, STAGE.replace("LISTING", json.dumps(two_projects())) + r"""
await settleCity(6);
const z0 = m.camera.stats().zoom;
button("Zoom in").click(); await settleCity(10);
const zIn = m.camera.stats().zoom;
button("Zoom in").click(); await settleCity(10);
const zIn2 = m.camera.stats().zoom;
button("Zoom out").click(); await settleCity(10);
const zOut = m.camera.stats().zoom;
button("Fit the world").click(); await settleCity(10);
console.log(JSON.stringify({ z0, zIn, zIn2, zOut, zFit: m.camera.stats().zoom }));
""")
    assert out["zIn"] > out["z0"] and out["zIn2"] > out["zIn"], "Zoom in zooms in the city"
    assert out["zOut"] < out["zIn2"], "Zoom out zooms out"
    assert out["zFit"] == out["z0"], "Fit goes back to the city's fit"


@needs_node
def test_an_interior_is_mounted_when_the_plan_comes_after_the_first_frame_and_only_shown_interiors_hold_their_reads(tmp_path):
    """B1 and M5: the set the geometry wants is told to the mount whatever the model holds, so a late plan still mounts; no interior's full reads are held while only facades
    show, they are held while shown and let go after the building is left."""
    out = node(tmp_path, STAGE.replace("LISTING", json.dumps(two_projects())) + r"""
await settleCity(6);
const atFit = { status: statusReads(), interiors: all(m.el, ".wb-scr-02-int").length };
m.camera.flyTo({ kind: "building", id: L[0].id });
await settleCity(60);
const inside = { status: statusReads(), interiors: all(m.el, ".wb-scr-02-int").length, mounted: m.camera.stats().mounted };
const releasedBefore = reads.released.filter((k) => k.endsWith("|status")).length;
button("Fit the world").click();
await settleCity(60);
console.log(JSON.stringify({ atFit, inside, releasedBefore, released: reads.released.filter((k) => k.endsWith("|status")).length, id: L[0].id }));
""")
    assert out["atFit"]["status"] == [] and out["atFit"]["interiors"] == 0, "at the city's fit no interior's reads are held"
    assert out["inside"]["interiors"] >= 1 and out["inside"]["mounted"] >= 1, "zoomed in, the interior mounts"
    assert f"{out['id']}|status" in out["inside"]["status"], "and its full reads are held while it is shown"
    assert out["released"] > out["releasedBefore"], "they are let go once the building is left (m13)"
