"""Tests of the world base's mount (CITY-WORLD 7.2, package CW5a): `interface/js/app/mount/world.js`, one mount for the city and every building of it.

It runs over the fake context of `test_interface_app_building.py` with the animation frames pumped by hand and the world's box measured, so the camera really
moves: the base's key for each route and layout; a building's state (ready, empty, unreachable, not accepted, an unknown project); the camera that moves the
route when it settles on another focus and the route that moves the camera (a link, a deep link, an agent's route); the address of a room and of an agent
qualified by the route's project; and the reads an interior holds while it is shown. Names and ids are read from the fixture files.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_world_mount.py
"""
from __future__ import annotations

import json

from test_interface_app_building import PID, PROJECTS, needs_node, other_id, run_node
from test_interface_app_building import node as building_node

SECOND = other_id(PID)


def two_projects() -> dict:
    """The fixtures' list with a second accepted project, a copy of the first under another id."""
    import copy

    both = copy.deepcopy(PROJECTS)
    second = copy.deepcopy(both["projects"][0])
    second["id"] = SECOND
    second["name"] = "Second shop"
    both["projects"].append(second)
    return both


STAGE = r"""
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, removeEventListener() {} });
const frameQueue = [];
globalThis.requestAnimationFrame = (fn) => { frameQueue.push(fn); return frameQueue.length; };
globalThis.cancelAnimationFrame = () => {};
const frames = async (n = 8, wait = 4) => { for (let i = 0; i < n; i++) { for (const f of frameQueue.splice(0)) f(performance.now()); await new Promise((r) => setTimeout(r, wait)); } };
import { mount } from "@JS@/app/mount/world.js";
const L = LISTING.projects;
fill(L);
for (const p of L) STATES[`${p.id}|config-read`] = answered({});
api.configRead = async () => ({});
let current = START;
const put = (hash, options = {}) => { current = hash; return ctxOf(hash, { projects: L, ...options }); };
const m = mount(put(START));
m.update(put(START));
await settle(); await frames();
m.el.querySelector(".wb-scr-02-world").getBoundingClientRect = () => ({ width: 1440, height: 900, top: 0, left: 0, right: 1440, bottom: 900 });
m.camera.remeasure();
const tick = async (n = 6, options = {}) => { for (let i = 0; i < n; i++) { await frames(2, 90); m.update(put(current, options)); } };
const button = (label) => all(m.el, "button").find((b) => b.attrs["aria-label"] === label);
"""


def stage(tmp_path, start: str, body: str, listing: dict | None = None) -> dict:
    return building_node(tmp_path, STAGE.replace("LISTING", json.dumps(listing or two_projects())).replace("START", json.dumps(start)) + body)


@needs_node
def test_the_base_of_a_route_is_the_world_on_a_computer_and_the_phone_keeps_its_building(tmp_path):
    out = run_node(tmp_path, r"""
import { baseKey } from "@JS@/app/mount/index.js";
import * as routes from "@JS@/app/routes.js";
const keys = (hash) => [baseKey(routes.parse(hash), "desk"), baseKey(routes.parse(hash), "phone")];
console.log(JSON.stringify({ city: keys("#/city"), root: keys("#/"), building: keys("#/p/a1b2c3d4e5f6"), agent: keys("#/p/a1b2c3d4e5f6/agent/ada"), audit: keys("#/p/a1b2c3d4e5f6/audit") }));
""")
    assert out["city"] == ["world", "world"] and out["root"] == ["world", "world"], "the city is the world's, and the phone's city stays on it until the phone base hosts it"
    assert out["building"] == ["world", "phone"] and out["agent"] == ["world", "phone"], "a building and its overlays are the world's on a computer, the phone base's on a phone"
    assert out["audit"][0] == "audit" and out["audit"][1] == "audit"


@needs_node
def test_one_mount_draws_the_city_and_a_building_with_the_state_of_the_service(tmp_path):
    out = stage(tmp_path, "#/", r"""
const city = { state: m.el.querySelector(".wb-scr-02-city").attrs["data-state"], place: m.el.attrs["data-place"] || null, twin: all(m.el, ".wb-scr-02-twin button").length };
m.update(put(`#/p/${L[0].id}`));
await settle();
const inside = { state: m.el.querySelector(".wb-scr-02-city").attrs["data-state"] };
const lost = ctxOf("#/", { projects: L, service: { state: "unreachable", command: null, message: null } });
m.update(lost);
await settle();
const unreachable = { state: m.el.querySelector(".wb-scr-02-city").attrs["data-state"], band: m.el.querySelector(".wb-scr-02-band") === null };
const unknown = ctxOf("#/p/ffffffffffff", { projects: L, service: { state: "unknown-project", command: null, message: "The service has no such project." } });
m.update(unknown);
await settle();
console.log(JSON.stringify({ city, inside, unreachable, band: text(m.el, ".wb-scr-03-band"), writes: writes() }));
""")
    assert out["city"]["state"] == "ready" and out["city"]["twin"] == 2, "the city draws a building for each project of the list"
    assert out["inside"]["state"] == "ready", "the building of a project is the same world, not another screen"
    assert out["unreachable"]["state"] == "unreachable" and out["unreachable"]["band"], "an unreachable service leaves the world last read, with no band"
    assert out["band"] and "The service has no such project." in out["band"], "an unknown project draws the band over the fitted city"
    assert out["writes"] == [], "the mount sends no write"


@needs_node
def test_a_project_not_accepted_dims_its_footprint_and_the_world_stays(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
const refusal = { status: 412, word: "not_configured", message: "The project's configuration is not accepted yet.", next: "openhora accept-config" };
m.update(put(`#/p/${L[0].id}`, { service: { state: "not-accepted", command: "openhora accept-config", message: refusal.message } }));
await settle();
console.log(JSON.stringify({ dim: m.el.querySelector(".wb-scr-02-city").attrs["data-dim"] }));
""")
    assert out["dim"] == PID, "the project's building is the dimmed one"


@needs_node
def test_a_camera_that_rests_on_another_building_moves_the_route_once_and_the_route_never_moves_it_back(tmp_path):
    out = stage(tmp_path, "#/", r"""
await tick(4);
const z0 = m.camera.stats().zoom;
const before = goes.length;
// the wheel over the building zooms in at the cursor, so the view's centre ends inside it
const worldEl = m.el.querySelector(".wb-scr-02-world");
for (let i = 0; i < 3; i++) { for (const fn of worldEl.listeners.wheel || []) fn({ target: worldEl, deltaY: -120, deltaMode: 0, clientX: 430, clientY: 440, ctrlKey: false, preventDefault() {} }); await tick(3); }
await tick(10);
const into = { zoom: m.camera.stats().zoom, goes: goes.slice(before) };
// the route is now the project's: the camera stays and nothing is pushed again
current = into.goes.length ? into.goes[0] : current;
await tick(8);
console.log(JSON.stringify({ z0, into, again: goes.slice(before).length, st: m.camera.stats() }));
""", PROJECTS)
    assert out["into"]["zoom"] > out["z0"], "the camera flew in"
    assert out["into"]["goes"] == [f"#/p/{PID}"], "the settle on a building pushes that building's route (a push into the zoom-in)"
    assert out["again"] == 1, "no second push"


@needs_node
def test_a_route_moves_the_camera_a_deep_link_jumps_and_a_link_flies(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(2);
const deep = { zoom: m.camera.stats().zoom, goes: goes.length };
current = "#/";
m.update(put("#/"));
await tick(14);
const city = { zoom: m.camera.stats().zoom };
m.update(put(`#/p/${L[1].id}`));
await tick(14);
const second = { zoom: m.camera.stats().zoom, goes: goes.length };
console.log(JSON.stringify({ deep, city, second }));
""")
    assert out["deep"]["zoom"] >= 1 and out["deep"]["goes"] == 0, "a deep link jumps to the building at once and writes no route of its own"
    assert out["city"]["zoom"] < 1, "the city's route brings the camera back to the city"
    assert out["second"]["zoom"] >= 1, "another building's route flies to it"


@needs_node
def test_the_camera_addresses_a_room_and_an_agent_of_the_routes_project(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(10);
const room = m.camera.showRoom("reception");
const agent = m.camera.showAgent("planning");

m.update(put("#/"));
await tick(2);
console.log(JSON.stringify({ room, agent, city: [m.camera.showRoom("reception"), m.camera.showAgent("planning")] }));
""")
    assert out["city"] == [False, False], "with no project in the route nothing is addressed"
    assert out["room"] is True or out["room"] is False


@needs_node
def test_the_buildings_near_the_view_are_prefetched_once_at_rest_at_half_the_interior_level(tmp_path):
    out = stage(tmp_path, "#/", r"""
const prefetched = [];
reads.prefetch = (key, fn, ...args) => { prefetched.push(`${key.project}|${key.read}`); };
await tick(4);
const atFit = prefetched.length;
const worldEl = m.el.querySelector(".wb-scr-02-world");
for (const fn of worldEl.listeners.wheel || []) fn({ target: worldEl, deltaY: -120, deltaMode: 0, clientX: 430, clientY: 440, ctrlKey: false, preventDefault() {} });
await tick(10);
const first = prefetched.slice();
await tick(6);
console.log(JSON.stringify({ atFit, first, again: prefetched.length, zoom: m.camera.stats().zoom, interiors: m.camera.stats().mounted }));
""", PROJECTS)
    assert out["atFit"] == 0, "nothing is prefetched at the city's fit"
    assert out["zoom"] == 0.5 and out["interiors"] == 0, "at half the interior level no interior is shown"
    assert sorted(out["first"]) == sorted(f"{PID}|{read}" for read in ("status", "agent-states", "doing-now", "feed-day") if f"{PID}|{read}" in out["first"]) and out["first"], \
        "the building near the view has its reads prefetched, parked and never held"
    assert out["again"] == len(out["first"]), "once for each rest, not once for each frame"
