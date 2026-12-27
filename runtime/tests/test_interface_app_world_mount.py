"""Tests of the world base's mount (CITY-WORLD 7.2, package CW5a): `interface/js/app/mount/world.js`, one mount for the city and every building of it.

It runs over the fake context of `test_interface_app_building.py` with a fake clock the test advances (the mount's clock seam: the world's frames, its flights and its 400 ms
settle all run on it, never on wall time) and the world's box measured, so the camera really moves: the base's key for each route and layout; a building's state (ready, empty, unreachable, not accepted, an unknown project); the camera that moves the
route when it settles on another focus and the route that moves the camera (a link, a deep link, an agent's route); the address of a room and of an agent
qualified by the route's project; and the reads an interior holds while it is shown. Names and ids are read from the fixture files.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_world_mount.py
"""
from __future__ import annotations

import json

import pytest

from test_interface_app_building import AGENTS, PID, PROJECTS, needs_node, only_reception, other_id, run_node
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
// the fake clock: the world's frames run only when the test advances time, so a flight and the 400 ms settle are exact
const frameQueue = [];
let T = 1000;
const clock = { raf: (fn) => { frameQueue.push(fn); return frameQueue.length; }, caf: () => {}, now: () => T, reduced: () => false, hidden: () => false, hour: () => 12,
  wall: () => Date.UTC(2026, 5, 15, 12) };
const advance = (ms, step = 16) => { const end = T + ms; while (T < end) { T += step; for (const f of frameQueue.splice(0)) f(T); } };
const peeks = [];
reads.peek = (key) => { peeks.push(`${key.project || ""}|${key.read}`); const s = STATES[`${key.project || ""}|${key.read}`]; return s && s.loaded ? s : null; };
import { mount } from "@JS@/app/mount/world.js";
const L = LISTING.projects;
const [A, B] = [L[0].id, L[1] ? L[1].id : null];
const [PID, SECOND] = [A, B];
fill(L);
for (const p of L) STATES[`${p.id}|config-read`] = answered({});
api.configRead = async () => ({});
/*PRE*/
const log = [];
let current = START;
let opts = {};
const parentOf = (route) => (route.project ? routes.buildingHash(route.project) : routes.cityHash());
// the shell's own part: a route the mount writes becomes the route of the next draw, as the page does
const put = (hash = current, extra = {}) => {
  const made = ctxOf(hash, { projects: L, ...opts, ...extra });
  made.clock = clock;
  made.can = () => globalThis.SAY !== false;      // the page may write unless a test takes it away
  made.showTab = (...args) => { (globalThis.TABS ||= []).push(args); return true; };
  made.go = (h) => { log.push(`go ${h}`); current = h; };
  made.replace = (h) => { log.push(`replace ${h}`); current = h; };
  made.close = (to) => { log.push(`close ${to || ""}`); current = to || parentOf(made.route); };
  return made;
};
const m = mount(put(START));
m.update(put(START));
await settle(); advance(200);
m.el.querySelector(".wb-scr-02-world").getBoundingClientRect = () => ({ width: 1440, height: 900, top: 0, left: 0, right: 1440, bottom: 900 });
m.camera.remeasure();
const tick = async (ms = 1000) => { for (let i = 0; i < ms / 100; i++) { advance(100); m.update(put()); await settle(); } };
const worldEl = m.el.querySelector(".wb-scr-02-world");
const px = (v) => parseFloat(String(v));
// where a building's centre is on the screen, from its placed box and the camera
const screenOf = (id) => {
  const box = all(m.el, ".wb-scr-02-bld").find((n) => n.attrs["data-project"] === id);
  const st = m.camera.stats();
  const p = Number(box.attrs["data-placed"]);
  const wx = (px(box.style.props.left) + px(box.style.props.width) / 2) / p, wy = (px(box.style.props.top) + px(box.style.props.height) / 2) / p;
  return { sx: 720 + (wx - st.x) * st.zoom, sy: 450 + (wy - st.y) * st.zoom, wx, wy };
};
const wheel = async (x, y, dir, steps = 1) => {
  for (let i = 0; i < steps; i++) { for (const fn of worldEl.listeners.wheel || []) fn({ target: worldEl, deltaY: -dir * 120, deltaMode: 0, clientX: x, clientY: y, ctrlKey: false, preventDefault() {} }); advance(100); m.update(put()); }
};
const wheelAt = (id, dir, steps) => { const at = screenOf(id); return wheel(at.sx, at.sy, dir, steps); };
const pressPan = (key) => m.camera.key({ key, preventDefault() {} }, null);
const panTo = async (id) => {
  for (let i = 0; i < 400; i++) {
    const st = m.camera.stats();
    const at = screenOf(id);
    const dx = at.wx - st.x, dy = at.wy - st.y;
    if (Math.abs(dx) < 120 / st.zoom && Math.abs(dy) < 80 / st.zoom) break;
    pressPan(Math.abs(dx) * 0.6 > Math.abs(dy) ? (dx > 0 ? "ArrowRight" : "ArrowLeft") : (dy > 0 ? "ArrowDown" : "ArrowUp"));
    advance(48); m.update(put());
  }
};
const button = (label) => all(m.el, "button").find((b) => b.attrs["aria-label"] === label);
"""


def stage(tmp_path, start: str, body: str, listing: dict | None = None, pre: str = "") -> dict:
    """Run `body` over the mounted world at `start`; `pre` runs before the mount (the reads' states, the document)."""
    return building_node(tmp_path, STAGE.replace("LISTING", json.dumps(listing or two_projects())).replace("START", json.dumps(start)).replace("/*PRE*/", pre) + body)


@needs_node
def test_the_base_of_a_route_is_the_world_on_a_computer_and_the_phone_base_on_a_phone(tmp_path):
    out = run_node(tmp_path, r"""
import { baseKey } from "@JS@/app/mount/index.js";
import * as routes from "@JS@/app/routes.js";
const keys = (hash) => [baseKey(routes.parse(hash), "desk"), baseKey(routes.parse(hash), "phone")];
console.log(JSON.stringify({ city: keys("#/city"), root: keys("#/"), building: keys("#/p/a1b2c3d4e5f6"), agent: keys("#/p/a1b2c3d4e5f6/agent/ada"), audit: keys("#/p/a1b2c3d4e5f6/audit") }));
""")
    assert out["city"] == ["world", "phone"] and out["root"] == ["world", "phone"], "the city is the world's on a computer and the phone base's on a phone (CW5b)"
    assert out["building"] == ["world", "phone"] and out["agent"] == ["world", "phone"], "a building and its overlays are the world's on a computer, the phone base's on a phone"
    assert out["audit"][0] == "audit" and out["audit"][1] == "audit"


@needs_node
def test_the_settles_of_the_camera_push_replace_and_close_the_route_on_the_fake_clock(tmp_path):
    """6.3 (m18): a settle that reads a building pushes it, a settle on another replaces it, one below the building level closes to the city. (Split from the route's
    own histories so that neither run nears the node timeout.)"""
    out = stage(tmp_path, "#/city", r"""
await tick(500);
const fit = m.camera.stats().zoom;
const out = { fit };
await wheelAt(A, 1, 5); await tick(900);
out.push = { log: log.slice(), route: current, zoom: m.camera.stats().zoom, focus: m.camera.stats().focus };
await panTo(B); await tick(900);
out.replace = { log: log.slice(), route: current, focus: m.camera.stats().focus };
await wheel(720, 450, -1, 5); await tick(900);
out.close = { log: log.slice(), route: current, zoom: m.camera.stats().zoom, focus: m.camera.stats().focus };
console.log(JSON.stringify(out));
""")
    assert out["fit"] < 1
    assert out["push"]["log"] == [f"go #/p/{PID}"] and out["push"]["zoom"] >= 1 and out["push"]["focus"] == PID, "a settle in a building pushes its route, once"
    assert out["replace"]["log"][1:] == [f"replace #/p/{SECOND}"] and out["replace"]["focus"] == SECOND, "a settle in another building replaces the entry"
    assert out["close"]["log"][2:] == ["close #/city"] and out["close"]["zoom"] < 1 and out["close"]["focus"] is None, "below the building level the route closes to the city"


@needs_node
def test_a_route_the_person_opens_flies_and_writes_nothing_and_an_interrupted_flight_closes_to_the_city(tmp_path):
    """6.3 (m18, m2): a route the person opens flies and writes nothing; a flight the person interrupts and lets go below the building level closes to the city."""
    out = stage(tmp_path, "#/city", r"""
await tick(500);
const out = {};
// the route's own: a link flies and writes nothing
log.length = 0;
current = `#/p/${A}`; await tick(1500);
out.link = { log: log.slice(), zoom: m.camera.stats().zoom, focus: m.camera.stats().focus };
current = `#/p/${B}`; await tick(2000);
out.link2 = { log: log.slice(), zoom: m.camera.stats().zoom, focus: m.camera.stats().focus };
current = "#/city"; await tick(2000);
out.city = { log: log.slice(), zoom: m.camera.stats().zoom, focus: m.camera.stats().focus };
// interrupted: the route flies to A, the person zooms out over the street before it arrives and lets go
log.length = 0;
current = `#/p/${A}`; await tick(300);
await wheel(720, 450, -1, 6); await tick(1200);
out.interrupted = { log: log.slice(), route: current, zoom: m.camera.stats().zoom };
console.log(JSON.stringify(out));
""")
    assert out["link"] == {"log": [], "zoom": out["link"]["zoom"], "focus": PID} and out["link"]["zoom"] >= 1, "a route the person opens flies and writes no route"
    assert out["link2"]["log"] == [] and out["link2"]["focus"] == SECOND and out["city"]["log"] == [] and out["city"]["zoom"] < 1 and out["city"]["focus"] is None
    assert out["interrupted"]["log"] == ["close #/city"] and out["interrupted"]["route"] == "#/city", "an interrupted flight let go below the building level closes to the city (m2)"


@needs_node
def test_the_inbox_keeps_its_form_between_the_city_and_a_building(tmp_path):
    out = stage(tmp_path, "#/inbox", r"""
await tick(500);
await wheelAt(A, 1, 5); await tick(900);
const into = { log: log.slice(), route: current };
await wheel(720, 450, -1, 5); await tick(900);
console.log(JSON.stringify({ into, out: { log: log.slice(), route: current } }));
""")
    assert out["into"]["log"] == [f"go #/p/{PID}/inbox"], "a zoom in from the inbox over the city is the inbox over that building"
    assert out["out"]["log"][1:] == ["close #/inbox"], "and a zoom out is the inbox over the city again"


@needs_node
def test_an_overlay_pins_the_focus_and_a_zoom_out_below_the_building_level_closes_it_in_two_steps(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}/object/archive/sources", r"""
await tick(1500);
const at = { zoom: m.camera.stats().zoom, focus: m.camera.stats().focus };
await panTo(B); await tick(1200);
const pinned = { log: log.slice(), route: current, focus: m.camera.stats().focus };
await wheel(720, 450, -1, 6); await tick(1500);
console.log(JSON.stringify({ at, pinned, out: { log: log.slice(), route: current, focus: m.camera.stats().focus } }));
""")
    assert out["at"]["zoom"] >= 1 and out["at"]["focus"] == PID
    assert out["pinned"] == {"log": [], "route": f"#/p/{PID}/object/archive/sources", "focus": PID}, "an open board of A: a pan to B changes no route and no focus"
    assert out["out"]["log"] == [f"close ", "close #/city"] and out["out"]["route"] == "#/city" and out["out"]["focus"] is None, \
        "a zoom out resting below the building level closes the overlay, then the building, in two steps"


@needs_node
def test_a_deep_link_waits_for_the_plan_then_jumps_and_a_change_of_pixel_ratio_at_rest_writes_no_route(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
globalThis.window = { devicePixelRatio: 2 };
const wait = { zoom: m.camera.stats().zoom, focus: m.camera.stats().focus, tiles: m.camera.stats().tiles };
await tick(500);
const still = { zoom: m.camera.stats().zoom, focus: m.camera.stats().focus, tiles: m.camera.stats().tiles };
globalThis.window.devicePixelRatio = 1;
m.camera.remeasure();
await tick(1500);
console.log(JSON.stringify({ wait, still, after: { zoom: m.camera.stats().zoom, focus: m.camera.stats().focus, log: log.slice() } }));
""")
    assert out["after"]["zoom"] >= 1 and out["after"]["focus"] == PID, "the deep link ends in the building"
    assert out["after"]["log"] == [], "a deep link and a change of the pixel ratio write no route (R2-M5)"


@needs_node
def test_a_deep_link_while_the_reads_are_loading_stays_pending_then_jumps(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(800);
const waiting = { zoom: m.camera.stats().zoom, focus: m.camera.stats().focus, tiles: m.camera.stats().tiles };
STATES[`${A}|agents`] = answered(FIX.agents);
await tick(1500);
console.log(JSON.stringify({ waiting, after: { zoom: m.camera.stats().zoom, focus: m.camera.stats().focus, log: log.slice() } }));
""", pre="delete STATES[`${A}|agents`];")
    assert out["waiting"]["tiles"] == 0 and out["waiting"]["focus"] is None, "no plan yet: the target waits, the camera is not asked to fly anywhere"
    assert out["after"]["zoom"] >= 1 and out["after"]["focus"] == PID and out["after"]["log"] == [], "once the plan holds it the camera is there, and no route was written"


@needs_node
def test_an_unknown_project_fits_the_city_under_its_band(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(1500);
const inside = m.camera.stats().zoom;
opts = { service: { state: "unknown-project", command: null, message: "The service has no such project." } };
current = "#/p/ffffffffffff";
await tick(1500);
console.log(JSON.stringify({ inside, zoom: m.camera.stats().zoom, band: text(m.el, ".wb-scr-03-band"), log: log.slice() }));
""")
    assert out["inside"] >= 1 and out["zoom"] < 1, "an unknown project fits the city"
    assert "no such project" in out["band"] and out["log"] == [], "under the band, and the route is left alone"


@needs_node
def test_the_terminal_toast_is_alone_in_the_city_and_no_band_stands_for_not_accepted_or_unreachable(tmp_path):
    out = stage(tmp_path, "#/city", r"""
const noticed = (extra) => {
  const made = put(current, extra);
  made.chrome = { ...made.chrome, toasts: { ...made.chrome.toasts, notice: terminalNoticeOf(made.service, { project: made.route.project, layout: "desk", address: made.address }) } };
  return made;
};
const toasts = () => all(m.el, ".wb-blk-toast").map((n) => n.cls().includes("wb-blk-toast-term") ? "term" : "item");
await tick(300);
const items = put().chrome.toasts.items.length;
const plain = toasts();
opts = { service: { state: "unreachable", command: null, message: null } };
m.update(noticed({}));
const city = toasts();
current = `#/p/${A}`;
opts = {};
m.update(put());
const building = toasts();
opts = { service: { state: "unreachable", command: null, message: null } };
m.update(noticed({}));
const bandless = () => m.el.querySelector(".wb-scr-03-band") === null || m.el.querySelector(".wb-scr-03-band").hidden;
const lost = { toasts: toasts(), band: bandless(), text: termText(m.el) };
opts = { service: { state: "not-accepted", command: "openhora accept-config --project /x", message: null } };
m.update(noticed({}));
const rejected = { toasts: toasts(), band: bandless(), text: termText(m.el), dim: m.el.querySelector(".wb-scr-02-city").attrs["data-dim"] };
console.log(JSON.stringify({ items, plain, city, building, lost, refused: rejected }));
""")
    assert out["items"] > 0, "the fixtures hold decisions that would toast"
    assert out["plain"] == [] or "item" not in out["plain"]
    assert out["city"] == ["term"], "in the city the toasts place holds the terminal toast alone, never a decision's (R3-M9)"
    assert out["lost"]["band"] and "Try again" in out["lost"]["text"], "unreachable at a building: the terminal toast over the world last read, no band"
    assert out["refused"]["band"] and "openhora accept-config --project /x" in out["refused"]["text"] and out["refused"]["dim"] == PID, \
        "not accepted: the toast with the command, no band, the footprint dimmed"


@needs_node
def test_the_route_of_an_agent_follows_it_and_two_projects_with_the_same_agent_follow_the_routes_project(tmp_path):
    out = stage(tmp_path, f"#/p/{SECOND}/agent/ada", r"""
await tick(6000);
const second = { following: m.camera.stats().following, layers: m.layers(), focus: m.camera.stats().focus };
const gone = m.escape({ step: "follow" });
await tick(100);
const ended = { following: m.camera.stats().following, layers: m.layers() };
// plan v2: the other project is a block away, so its interior is not mounted: the follow waits for the figure (pendingFollow) and starts when it is found
current = `#/p/${A}/agent/ada`;
await tick(6000);
console.log(JSON.stringify({ second, gone, ended, first: { following: m.camera.stats().following, focus: m.camera.stats().focus }, log: log.slice() }));
""")
    assert out["second"]["following"] and SECOND in out["second"]["following"] and PID not in out["second"]["following"], "the agent of the route's project is the one followed (M15)"
    assert out["second"]["layers"] == [{"kind": "follow"}] and out["ended"]["following"] is None and out["ended"]["layers"] == [], "Escape ends the follow"
    assert PID in out["first"]["following"] and SECOND not in out["first"]["following"] and out["first"]["focus"] == PID, "and a route to the same name in the other project follows that one"


@needs_node
def test_the_tours_room_and_agent_are_those_of_the_routes_project_with_two_buildings_mounted(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(1500);
current = `#/p/${SECOND}`;
await tick(3500);
const mounted = m.camera.stats().kept;
// the camera's centre, in the building it is in
const inside = (id) => { const at = screenOf(id); const box = all(m.el, ".wb-scr-02-bld").find((n) => n.attrs["data-project"] === id); const st = m.camera.stats();
  return Math.abs(at.wx - st.x) < px(box.style.props.width) / Number(box.attrs["data-placed"]) / 2 && Math.abs(at.wy - st.y) < px(box.style.props.height) / Number(box.attrs["data-placed"]) / 2; };
// put the camera back in the first building without the route moving: the tour's hooks must still act on the route's project
const away = () => { const at = screenOf(A); const st = m.camera.stats(); return Math.hypot(at.wx - st.x, at.wy - st.y); };
const agent = m.camera.showAgent("ada");
await tick(1500);
const agentIn = { second: inside(B), first: inside(A) };
const room = m.camera.showRoom("place:archive");
await tick(1500);
const roomIn = { second: inside(B), first: inside(A) };
current = "#/city";
await tick(1500);
console.log(JSON.stringify({ mounted, agent, agentIn, room, roomIn, none: [m.camera.showAgent("ada"), m.camera.showRoom("place:archive")], away: away() }));
""")
    assert out["mounted"] >= 2, "both buildings are mounted"
    assert out["agent"] is True and out["agentIn"] == {"second": True, "first": False}, "showAgent frames the agent of the route's project (R3-M8)"
    assert out["room"] is True and out["roomIn"] == {"second": True, "first": False} and out["none"] == [False, False], "showRoom too, and with no project nothing is addressed"


@needs_node
def test_the_reads_of_an_interior_are_held_while_it_is_shown_and_released_when_it_sleeps(tmp_path):
    out = stage(tmp_path, "#/city", r"""
await tick(500);
const atFit = reads.used.filter((k) => k.endsWith("|status"));
current = `#/p/${A}`; await tick(2500);
const inA = reads.used.filter((k) => k.endsWith("|status"));
current = `#/p/${B}`; await tick(3500);
console.log(JSON.stringify({ atFit, inA, released: reads.released.filter((k) => k.endsWith("|status")), used: reads.used.filter((k) => k.endsWith("|status")), writes: writes() }));
""")
    assert out["atFit"] == [] and f"{PID}|status" in out["inA"], "no interior's full reads at the city's fit; they are held while the building is shown"
    assert f"{SECOND}|status" in out["used"] and f"{PID}|status" in out["released"], "and let go once it sleeps, when the camera is in another building (m13)"
    assert out["writes"] == []


@needs_node
def test_the_near_buildings_are_prefetched_once_and_painted_ahead_from_parked_answers_asking_nothing(tmp_path):
    out = stage(tmp_path, "#/city", pre=r"""
// set before the mount: the overview's own first rest prefetches
const prefetched = [];
reads.prefetch = (key) => { prefetched.push(`${key.project}|${key.read}`); };
""", body=r"""
// the overview is at 1/2 on the desk, half the interior level: the near buildings are prefetched and painted ahead there
await tick(2000);
const first = prefetched.slice();
const used = reads.used.length;
const stats = m.camera.stats();
for (let i = 0; i < 8; i++) { advance(200); m.update(put()); await tick(50); }
console.log(JSON.stringify({ first, again: prefetched.length, usedAfter: reads.used.length - used, zoom: stats.zoom, mounted: stats.mounted, models: stats.models, peeks: peeks.length }));
""")
    assert out["zoom"] == 0.5 and out["mounted"] == 0, "at the overview, half the interior level, no interior is shown"
    assert f"{PID}|status" in out["first"] and len(out["first"]) == len(set(out["first"])), "the near buildings' reads are prefetched at the overview, each once"
    assert out["again"] == len(out["first"]), "not once more for each frame after it"
    assert out["models"] >= 1 and out["peeks"] > 0, "its interior is painted ahead from the parked answers"
    assert out["usedAfter"] == 0, "painting ahead registers no read, so a later change of the project's mark asks nothing (R2-m11)"


@needs_node
def test_a_chrome_change_alone_keeps_the_open_popover_and_the_worlds_nodes_and_a_draw_that_changes_nothing_draws_nothing(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(2000);
const settings = m.el.querySelector('.wb-scr-top [aria-label="Settings"]');
settings.click();
const opened = settings.attrs["aria-expanded"];
const figure = all(m.el, "[data-agent]")[0];
const tab = all(m.el, "[data-room]")[0];
const next = put();
next.chrome = { ...next.chrome, top: { ...next.chrome.top, settings: { ...next.chrome.top.settings, mode: "dark" } } };
m.update(next);
const kept = { popover: settings.attrs["aria-expanded"], figure: all(m.el, "[data-agent]")[0] === figure, tab: all(m.el, "[data-room]")[0] === tab };
m.update(put()); m.update(put());
const same = { popover: settings.attrs["aria-expanded"], figure: all(m.el, "[data-agent]")[0] === figure };
console.log(JSON.stringify({ opened, hadFigure: Boolean(figure), kept, same }));
""")
    assert out["opened"] == "true" and out["hadFigure"], "the building is drawn with its figures"
    assert out["kept"] == {"popover": "true", "figure": True, "tab": True}, "a change of the chrome alone neither closes the popover nor rebuilds the world's tabs and figures (B1)"
    assert out["same"] == {"popover": "true", "figure": True}, "a draw that changes nothing draws nothing"


@needs_node
def test_no_area_agent_draws_its_empty_state_for_the_focused_building_and_a_refused_canvas_lists_every_project(tmp_path):
    reception = json.dumps(only_reception(AGENTS))
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(1500);
const empty = { state: text(m.el, ".wb-scr-03-state"), screen: m.el.attrs["data-state"] };
STATES[`${A}|agents`] = answered(FIX.agents);
await tick(500);
const create = document.createElement;
document.createElement = (tag) => { const n = create(tag); if (tag === "canvas") n.getContext = () => null; return n; };
const blank = mount(put(`#/p/${A}`));
blank.update(put(`#/p/${A}`));
const city = mount(put("#/city"));
city.update(put("#/city"));
document.createElement = create;
console.log(JSON.stringify({ empty, blank: { state: blank.el.attrs["data-state"], place: text(blank.el, ".wb-scr-03-state") }, city: text(city.el, ".wb-scr-03-state") }));
""", pre="STATES[`${A}|agents`] = answered(REC);".replace("REC", reception))
    assert out["empty"]["screen"] == "empty" and "This project has only Reception so far. You can already add files and instructions." in out["empty"]["state"], \
        "the focused building with no area agent: its sentence and the next step"
    assert "See how to start" in out["empty"]["state"]
    place = out["blank"]["place"]
    assert out["blank"]["state"] == "no-canvas" and "Every agent is listed below." in place, "the canvas refused at a building route"
    for agent in AGENTS["agents"]:
        assert ("Reception" if agent["name"] == "planning" else agent["name"]) in place, f"the focused building's twin lists {agent['name']}"
    assert "Other projects" in place and place.index("Other projects") > place.index("ada") and "Second shop" in place, "then the other projects under their own heading (7.5)"
    assert out["city"] is not None and "Every project is listed below." in out["city"] and "Other projects" not in out["city"], "at the city route the project list alone"


@needs_node
def test_a_project_with_agents_and_no_request_invites_to_write_to_reception(tmp_path):
    quiet = json.dumps({"requests": [], "pending": [], "held": []})
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(1500);
const seen = () => ({ text: text(m.el, ".wb-scr-03-state"), hidden: m.el.querySelector(".wb-scr-03-state").hidden });
const unread = seen();
STATES[`${A}|status`] = answered(QUIET); STATES[`${A}|pending`] = answered({ pending: [] });
await tick(500);
const invited = seen();
const link = m.el.querySelector(".wb-scr-03-state a");
const href = link && link.attrs.href;
STATES[`${A}|status`] = answered(Object.assign({}, QUIET, { requests: [{ id: 1, title: "x", state: "done", tasks: [] }] }));
await tick(500);
const asked = seen();
STATES[`${A}|status`] = answered(QUIET); STATES[`${A}|pending`] = answered({ pending: [{ id: 4, kind: "question" }] });
await tick(500);
console.log(JSON.stringify({ unread, invited, href, asked, decided: seen() }));
""".replace("QUIET", quiet), pre="STATES[`${A}|status`] = { value: null, error: null, loaded: false };")
    assert out["unread"]["hidden"] is True, "the status not read: nothing said"
    assert out["invited"] == {"text": "Nothing was asked here yet. Write to Reception what you need.Write to Reception", "hidden": False}
    assert out["href"] == f"#/p/{PID}/agent/planning"
    assert out["asked"]["hidden"] is True and out["decided"]["hidden"] is True


@needs_node
def test_the_invitation_is_away_while_receptions_drawer_is_open_and_invites_nobody_to_write_who_may_not(tmp_path):
    quiet = json.dumps({"requests": [], "pending": [], "held": []})
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(1500);
const place = () => m.el.querySelector(".wb-scr-03-state");
const seen = () => ({ text: place().hidden ? null : place().textContent, links: all(place(), "a").length });
const open = seen();
current = `#/p/${A}/agent/planning`; await tick(500);
const reception = seen();
current = `#/p/${A}`; await tick(500);
const closed = seen();
globalThis.SAY = false; await tick(500);
console.log(JSON.stringify({ open, reception, closed, withheld: seen() }));
""", pre=f"STATES[`${{A}}|status`] = answered({quiet}); STATES[`${{A}}|pending`] = answered({{ pending: [] }});")
    assert out["open"]["links"] == 1 and out["closed"] == out["open"]
    assert out["reception"] == {"text": None, "links": 0}, "nothing under or beside Reception's drawer"
    assert out["withheld"] == {"text": "Nothing was asked here yet.", "links": 0}


@needs_node
def test_a_project_with_no_agents_says_so_and_offers_how_to_start(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(1500);
const link = m.el.querySelector(".wb-scr-03-state a");
console.log(JSON.stringify({ text: text(m.el, ".wb-scr-03-state"), href: link && link.attrs.href }));
""", pre="STATES[`${A}|agents`] = answered({ agents: [] });")
    assert out["text"] == "This project has no agents yet. You can already add files and instructions.See how to start" and out["href"] == f"#/p/{PID}/guide"


@needs_node
def test_the_world_reads_the_footprint_of_accepted_projects_and_sends_no_write(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(1500);
console.log(JSON.stringify({ used: [...new Set(reads.used)].sort(), writes: writes(), calls: [...new Set(calls.map((c) => c[0]))].sort() }));
""")
    assert f"{PID}|agents" in out["used"] and f"{SECOND}|agents" in out["used"] and f"{PID}|status" in out["used"], "the footprint of each accepted project and the full reads of the shown one"
    assert not [k for k in out["used"] if k.endswith("|costs")] and out["writes"] == [], "nothing else is read and nothing is written"


@needs_node
def test_a_plus_key_raises_the_zoom_and_the_day_and_night_choice_reaches_the_world(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(1500);
const before = m.camera.stats().zoom;
const plus = m.camera.key({ key: "+", preventDefault() {} }, null);
await tick(1500);
const keyOf = () => { const n = m.el.querySelector("[data-light-key]"); return n ? n.getAttribute("data-light-key") : null; };
prefs.set("daylight", "day"); m.update(put()); await tick(1200);
const day = keyOf();
prefs.set("daylight", "night"); m.update(put()); await tick(1200);
console.log(JSON.stringify({ before, plus, after: m.camera.stats().zoom, drawn: [day, keyOf()] }));
""")
    assert out["plus"] == {"zoom": 1} and out["after"] > out["before"], "+ raises the zoom of the world's camera"
    assert out["drawn"][0] != out["drawn"][1], "the daylight preference reaches the world's light"


@needs_node
def test_a_room_tab_and_a_figure_of_an_interior_open_their_routes_of_that_project(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
import { roomHash } from "@JS@/app/world.js";
await tick(2500);
log.length = 0;
const tab = all(m.el, "[data-room]").find((t) => roomHash(A, t.attrs["data-room"]));
tab.click();
const figure = all(m.el, "[data-agent]").find((n) => !n.cls().includes("wb-blk-wp-owl"));
figure.click();
const room = tab.attrs["data-room"], agent = figure.attrs["data-agent"];
const clicks = log.slice();
const first = put();
first.handlers = { toasts: { onRetry: () => first.reload() } };
const lost = put(current, { service: { state: "unreachable", command: null, message: null } });
lost.chrome = { ...lost.chrome, toasts: { ...lost.chrome.toasts, notice: terminalNoticeOf(lost.service, { project: A, layout: "desk", address: lost.address }) } };
lost.handlers = { toasts: { onRetry: () => lost.reload() } };
m.update(lost);
await settle();
const retry = all(m.el, ".wb-blk-toast-term button").find((b) => b.textContent === "Try again");
if (retry) retry.click();
console.log(JSON.stringify({ clicks, expected: [`go ${roomHash(A, room)}`, `go ${routes.agentHash(A, agent)}`], reloads, hadRetry: Boolean(retry), writes: writes() }));
""")
    assert out["clicks"] == out["expected"], "a room's tab and a figure open that project's routes"
    assert out["hadRetry"] and out["writes"] == []


@needs_node
def test_a_second_clock_answer_with_nothing_else_new_makes_no_interior_again(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(2000);
/* the interior drawn again makes its pieces anew; one left alone keeps every node */
const nodes = () => all(m.el, ".wb-scr-02-int").flatMap((n) => [...n.walk()]).filter((n) => n.tagName !== "CANVAS");   // a figure's frames come and go by themselves
const before = nodes();
const set = async (now) => { STATES["|clock"] = answered({ zone: "UTC", offset_minutes: 0, now }); await tick(1000); return nodes(); };
const later = await set("2026-06-15T12:00:30Z");
const same = later.length === before.length && later.every((n, i) => n === before[i]);
const next = await set("2026-12-24T12:00:00Z");
console.log(JSON.stringify({ had: before.length, same, dressed: next.length !== later.length || next.some((n, i) => n !== later[i]) }));
""", pre='api.clock = async () => ({}); STATES["|clock"] = answered({ zone: "UTC", offset_minutes: 0, now: "2026-06-15T12:00:00Z" });')
    assert out["had"] > 10 and out["same"], "the same day at another second: the interior is left alone"
    assert out["dressed"], "another day with another dress makes it again"


@needs_node
def test_a_reframe_flies_to_the_building_and_writes_no_route(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(2000);
const framed = m.camera.stats();
pressPan("ArrowRight"); pressPan("ArrowRight"); await tick(1000);
const moved = m.camera.stats().x;
m.camera.reframe(PID); await tick(2000);
console.log(JSON.stringify({ framed: framed.x, moved, again: m.camera.stats().x, log }));
""")
    assert out["moved"] != out["framed"] and abs(out["again"] - out["framed"]) < 0.5 and out["log"] == [], out


@needs_node
def test_the_frame_is_measured_again_only_when_what_stands_round_the_world_changes_not_when_an_interior_does(tmp_path):
    """CITY-LOOK Z13: an interior that comes or changes (asked for in the world's own frame) moves no panel, so the mount measures nothing for it."""
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(2000);
let measured = 0;
worldEl.getBoundingClientRect = () => { measured += 1; return { width: 1440, height: 900, top: 0, left: 0, right: 1440, bottom: 900 }; };
const figures = () => all(m.el, "[data-agent]").map((n) => `${n.textContent}:${[...n.walk()].map((x) => (x.attrs && x.attrs.class) || "").join(",")}`).join("|");
const before = figures();
// an interior's own read changes: what its figures say
const names = FIX.agents.agents.map((a) => a.name);
STATES[`${A}|agent-states`] = answered({ agents: names.map((agent) => ({ agent, state: "waiting" })) });
STATES[`${A}|doing-now`] = answered({ events: names.map((agent, i) => ({ agent, kind: "edit", target: "the sign", id: i + 1 })) });
await tick(1000);
const interior = { measured, changed: figures() !== before };
// something round the world changes: the list of the projects
L[0].name = "Renamed shop";
m.update(put());
console.log(JSON.stringify({ interior, panel: measured - interior.measured }));
""", pre="api.agentStates = async () => ({}); api.doingNow = async () => ({});")
    assert out["interior"]["changed"] is True, "the interior was made again from the new read and drawn"
    assert out["interior"]["measured"] == 0, "and nothing was measured for it"
    assert out["panel"] >= 1, "a change round the world is measured"


@needs_node
def test_back_during_the_flight_to_a_building_is_obeyed(tmp_path):
    """The browser's Back changes the route while the camera still flies: what is shown and the route agree when it lands (CW6b review)."""
    out = stage(tmp_path, "#/city", r"""
await tick(500);
const out = {};
const shown = () => ({ route: current, zoom: m.camera.stats().zoom, focus: m.camera.stats().focus, log: log.slice() });
current = `#/p/${A}`; await tick(200); current = "#/city"; await tick(2000);
out.city = shown();
current = `#/p/${A}`; await tick(2000); current = `#/p/${B}`; await tick(200); current = `#/p/${A}`; await tick(2000);
out.first = shown();
console.log(JSON.stringify(out));
""")
    assert out["city"]["zoom"] < 1 and out["city"]["focus"] is None and out["city"]["log"] == [], out["city"]
    assert out["first"]["focus"] == PID and out["first"]["log"] == [], out["first"]


#: an agent opened, "0" in the flight, a click on another building while the drawer is still open; "+" at once after a click; "+" after "-" in a drawer's flight
FOUND = [["drawerB", 144], ["0", 608], ["a", 912], ["b", 0], ["+", 912], ["0", 912], ["drawerA", 144], ["0", 304], ["b", 912]]


@needs_node
@pytest.mark.parametrize("seed", [3, 8, 21, FOUND], ids=["3", "8", "21", "found"])
def test_at_every_rest_the_route_and_what_is_shown_agree_whatever_was_pressed_in_a_move(tmp_path, seed):
    """Presses at random gaps, many of them inside a move: "+", "-", "0", the fit button, a click on a building, an agent opened, the browser's Back and two closes in one moment."""
    out = stage(tmp_path, "#/city", r"""
await tick(500);
let n = SEED;
const rand = (k) => { n = (n * 48271) % 2147483647; return n % k; };
const history = [];
const to = (hash) => { if (hash !== current) { history.push(current); current = hash; m.update(put()); } };
const key = (k) => m.camera.key({ key: k, preventDefault() {} }, null);
const ACTS = { "+": () => key("+"), "-": () => key("-"), "0": () => key("0"), fit: () => button("Fit the world").click(), a: () => to(`#/p/${A}`), b: () => to(`#/p/${B}`),
  back: () => { current = history.pop() || "#/city"; m.update(put()); },
  drawerA: () => to(`#/p/${A}/agent/planning`), drawerB: () => to(`#/p/${B}/agent/planning`),        // an agent opened: the drawer pins the focus
  twice: () => { const made = put(); made.close(); made.close(); m.update(put()); } };          // two closes in one moment (W2-140)
const names = Object.keys(ACTS), trail = [], rows = [];
const script = SCRIPT;          // presses a review found a hole with; none: 24 random ones
for (let i = 0; i < (script ? script.length : 24); i++) {
  const [act, gap] = script ? script[i] : [names[rand(names.length)], [0, 48, 144, 304, 608, 912][rand(6)]];
  ACTS[act](); trail.push(`${act}/${gap}`);
  m.update(put());          // the shell redraws at once when a route is written
  await settle();
  if (gap) { advance(gap); m.update(put()); await settle(); }
  if (script ? gap === 912 : gap >= 608 || i === 23) {
    trail.push("rest");
    await tick(2000);
    const st = m.camera.stats();
    const inside = [A, B].find((id) => { const box = all(m.el, ".wb-scr-02-bld").find((e) => e.attrs["data-project"] === id); if (!box) return false; const p = Number(box.attrs["data-placed"]), at = screenOf(id);
      return Math.abs(st.x - at.wx) < px(box.style.props.width) / p / 2 && Math.abs(st.y - at.wy) < px(box.style.props.height) / p / 2; });
    const clicked = { a: `#/p/${A}`, b: `#/p/${B}` }[act] || null;
    rows.push({ trail: trail.join(" "), clicked, route: current, focus: st.focus, z: st.zoom, inside: inside || null });
  }
}
console.log(JSON.stringify(rows));
""".replace("SEED", "1" if seed == FOUND else str(seed)).replace("SCRIPT;", (json.dumps(FOUND) if seed == FOUND else "null") + ";"))
    for r in out:
        assert r["clicked"] in (None, r["route"]), f"a click is obeyed: {r}"
        assert r["route"].split("/agent/")[0] == (f"#/p/{r['focus']}" if r["focus"] else "#/city"), r
        # 6.2's two exceptions: over a street the page keeps its project, and an open drawer keeps its project wherever the camera goes
        assert r["focus"] is None if r["z"] < 1 else "/agent/" in r["route"] or r["inside"] in (None, r["focus"]), r


@needs_node
def test_the_invitations_link_opens_receptions_chat_and_with_no_reception_there_is_no_such_card(tmp_path):
    quiet = json.dumps({"requests": [], "pending": [], "held": []})
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(1500);
m.el.querySelector(".wb-scr-03-state a").click();
await settle();
const { inviteOf } = await import("@JS@/app/models/building.js");
const without = inviteOf({ status: QUIET, pending: { pending: [] }, agents: { agents: [{ name: "ada" }] } });
console.log(JSON.stringify({ tabs: globalThis.TABS, log: log.slice(-1), without }));
""".replace("QUIET", quiet), pre=f"STATES[`${{A}}|status`] = answered({quiet}); STATES[`${{A}}|pending`] = answered({{ pending: [] }});")
    assert out["tabs"] == [["planning", "Chat", True]] and out["log"] == [f"go #/p/{PID}/agent/planning"], out
    assert out["without"] is None or out["without"].get("to") != "chat", out


@needs_node
def test_a_building_with_reception_alone_says_nothing_of_its_own_while_receptions_drawer_is_open(tmp_path):
    out = stage(tmp_path, f"#/p/{PID}", r"""
await tick(1500);
const seen = () => { const at = m.el.querySelector(".wb-scr-03-state"); return at.hidden ? null : at.textContent; };
const closed = seen();
current = `#/p/${A}/agent/planning`; await tick(500);
console.log(JSON.stringify({ closed, open: seen() }));
""", pre="STATES[`${A}|agents`] = answered(REC);".replace("REC", json.dumps(only_reception(AGENTS))))
    assert "This project has only Reception so far." in out["closed"] and out["open"] == "", "nothing of the building's own under Reception's drawer"


@needs_node
def test_a_project_the_service_cannot_read_is_drawn_with_nothing_read_before(tmp_path):
    # its agents and decisions were read while it was healthy (the fixture's, still held): the city's list of buildings says nothing of them. The entry
    # carries only `problem` here, so that nothing but the mount's own guard stands between those answers and the city
    listing = two_projects()
    listing["projects"][1].update({"problem": "store", "message": "The saved work of this project cannot be read."})
    out = stage(tmp_path, "#/", r"""
document.createElement = ((make) => (tag) => { const n = make(tag); if (tag === "canvas") n.getContext = () => null; return n; })(document.createElement);
const city = mount(put("#/city"));
city.update(put("#/city"));
await settle();
console.log(JSON.stringify({ text: all(city.el, ".wb-scr-03-state")[0].textContent }));
""", listing=listing)
    healthy, marked = out["text"].split("Second shop", 1)
    assert "a decision waits" in healthy and marked == "", out["text"]
