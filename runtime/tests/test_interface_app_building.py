"""Tests of the building's model and mount (package C-1 of the new interface): `interface/js/app/models/building.js` and
`interface/js/app/mount/building.js`, SCREEN-3 on a computer, fed from the service's answers.

The model is pure, so it runs under Node over the demo fixtures (`interface/js/mocks/fixtures/`, the real operations' answers): the building's state for each
state of the service and of the browser (the plan's section 3.5; flows.md SCREEN-3 "States"), and its world (`js/app/world.js`) over the project's agents.
The mount runs under Node over the kit's fake document with a fake context: a fake read cache that records what the mount holds and lets go, and a fake
client that records every call, so that a case sees the mount read the project's status and agents and nothing else, and send no write. Its handlers are
pressed in the drawn screen: a room's tab and a figure open their routes, Try again asks one reload. Last, the shell (`js/app/main.js`) draws a building
route through this mount. Every name, id and count a case checks is read from the fixture files, never typed (the plan's section 6, rule 3b).

The fake context (`MOUNT_KIT`) is shared with the city's and the phone's tests (`test_interface_app_city.py`, `test_interface_app_phone.py`).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_building.py
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from test_interface_blocks import INTERFACE, needs_node, run_node

JS_APP = INTERFACE / "js" / "app"
FIXTURES = INTERFACE / "js" / "mocks" / "fixtures"
PLANNING = "planning"
# the client functions a mount may call: the reads of the plan's section 4 rows 2, 3 and 26; nothing else, and no write
READS = ("projects", "versions", "status", "agents", "pending", "costs")


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


PROJECTS = fixture("projects")
STATUS = fixture("status")
AGENTS = fixture("agents")
PENDING = fixture("pending")
COSTS = fixture("costs")
ENTRY = PROJECTS["projects"][0]
PID = ENTRY["id"]
NAME = ENTRY.get("name") or PID


def other_id(*taken: str) -> str:
    """A 12-hex project id no fixture holds."""
    for digit in "fedcba987654321":
        candidate = digit * 12
        if candidate not in taken and candidate not in {p["id"] for p in PROJECTS["projects"]}:
            return candidate
    raise AssertionError("no free id")


def area_agents(agents: dict) -> list:
    return [a for a in agents["agents"] if a["name"] != PLANNING]


def only_reception(agents: dict) -> dict:
    """A copy of the agents answer with the planning agent alone (no area agent)."""
    return {**agents, "agents": [copy.deepcopy(a) for a in agents["agents"] if a["name"] == PLANNING]}


# The fake context of a mount. `STATES` maps "<project>|<read>" to the read's state the cache would hold; by default every read of every project of the
# fixtures' list has answered with its fixture. `ctxOf(hash, options)` builds a context of that route; the cache records `used` and `released`, the
# client `calls`, the context `goes` and `reloads`.
MOUNT_KIT = r"""
import "@FAKE@";
import * as routes from "@JS@/app/routes.js";
import * as prefs from "@JS@/app/prefs.js";
import { chromeOf, terminalNoticeOf } from "@JS@/app/models/chrome.js";
// the closed panel B-1's feed stub gave the bases; C-4's feed mount no longer exports it, so the kit carries it
const CLOSED = Object.freeze({ view: "closed", tab: "feed", newCount: 0, feed: { state: "error", days: [], day: "", lines: [] }, team: { items: [], canSend: false } });
const FIX = __FIX__;
const READ_NAMES = __READS__;
const calls = [];
const api = {};
for (const name of READ_NAMES) api[name] = async (...args) => { calls.push([name, ...args]); return structuredClone(FIX[name] || {}); };
const STATES = {};
const answered = (value) => ({ value: structuredClone(value), error: null, loaded: true });
const refused = (status, next = null, value = undefined) => ({ value, error: { status, word: "w", message: "m", next }, loaded: true });
const fill = (projects) => { for (const p of projects) for (const read of ["status", "agents", "pending", "costs"]) STATES[`${p.id}|${read}`] = answered(FIX[read]); };
fill(FIX.projects.projects);
const reads = {
  used: [], released: [],
  use(key, fn, ...args) {
    const id = `${key.project || ""}|${key.read}`;
    this.used.push(id);
    fn(...args);
    const self = this;
    let gone = false;
    return { id, project: key.project || null, read: key.read, get value() { return self.state(id).value; }, state: () => self.state(id),
      ready: Promise.resolve(true), reload: async () => true, release() { if (!gone) { gone = true; self.released.push(id); } } };
  },
  state(id) { return STATES[id] || { value: undefined, error: null, loaded: false }; },
  pending(id) { return STATES[`${id}|pending`] || null; },
  projects() { return FIX.projects.projects; },
};
const goes = [];
let reloads = 0;
const READY = { state: "ready", command: null, message: null };
function ctxOf(hash, { service = READY, projects = FIX.projects.projects, layout = "desk" } = {}) {
  const route = routes.parse(hash);
  const own = {};
  for (const p of projects) {
    const r = {};
    for (const read of ["status", "agents", "pending", "costs"]) { const s = STATES[`${p.id}|${read}`]; if (s && s.loaded && s.value) r[read] = s.value; if (s && s.error && s.error.status === 412) r.notAccepted = true; }
    own[p.id] = r;
  }
  const chrome = chromeOf({ projects: { projects }, reads: own, chosen: route.project, prefs: prefs.values() });
  return { route, layout, reads, api, prefs, service, chrome, panel: CLOSED, projects, address: "127.0.0.1:8765", frame: null, handlers: {},
    agentLook: undefined, go: (h) => goes.push(h), replace: (h) => goes.push(`replace ${h}`), close() {}, reload: () => { reloads += 1; }, can: () => false };
}
const settle = async () => { for (let i = 0; i < 6; i++) await new Promise((r) => setTimeout(r, 0)); };
const all = (node, sel) => Array.from(node.querySelectorAll(sel));
const text = (node, sel) => { const n = node.querySelector(sel); return n ? n.textContent : null; };
const termText = (node) => { const t = node.querySelector(".wb-blk-toast-term"); if (!t) return null; const c = t.querySelector(".wb-blk-copy"); return t.textContent + (c ? " " + c.attrs.title : ""); };
const writes = () => calls.filter((c) => !READ_NAMES.includes(c[0]));
"""


def kit(**extra) -> str:
    """The fake context, with `extra` fixtures (a name to its answer) beside the demo's."""
    fixtures = {"projects": PROJECTS, "status": STATUS, "agents": AGENTS, "pending": PENDING, "costs": COSTS}
    fixtures.update(extra)
    return MOUNT_KIT.replace("__FIX__", json.dumps(fixtures)).replace("__READS__", json.dumps(list(READS)))


def node(tmp_path: Path, body: str, **extra) -> dict:
    return run_node(tmp_path, kit(**extra) + body)


def pure_module(path: Path, allowed: list[str]) -> None:
    """A model of js/app: type-checked, importing only `allowed`, touching no document, window, storage, timer or client."""
    text = path.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check\n"), f"{path.name} carries the pragma"
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(("//", "*", "/**")))
    imports = re.findall(r'^\s*import\b.*?from\s+"([^"]+)"', code, re.M)
    assert imports == allowed, f"{path.name} imports {imports}"
    for word in ("document", "window", "location", "history", "localStorage", "sessionStorage", "fetch(", "setTimeout", "addEventListener", "api."):
        assert word not in code, f"{path.name} is pure: `{word}` is the shell's or a mount's"


# --- the model -------------------------------------------------------------------------------------------------------------------------------------


def test_the_model_is_type_checked_and_pure():
    pure_module(JS_APP / "models" / "building.js", ["./chrome.js", "../world.js", "../dress.js"])


def test_the_fixtures_hold_what_the_cases_need():
    assert PROJECTS["projects"] and ENTRY["config"]["accepted"], "an accepted project"
    assert area_agents(AGENTS), "at least one area agent"
    assert any(a["name"] == PLANNING for a in AGENTS["agents"]), "the planning agent, the reception's"


@needs_node
def test_the_state_follows_the_service_first_then_the_world_the_canvas_and_the_areas(tmp_path):
    out = node(tmp_path, r"""
import { buildingStateOf } from "@JS@/app/models/building.js";
const W = { rooms: [] };
const s = (state, command = null) => ({ state, command, message: null });
const out = {};
for (const state of ["loading", "unreachable", "not-accepted", "unknown-project"]) out[state] = buildingStateOf({ service: s(state), world: W, canvas: true, areas: true });
out.noWorld = buildingStateOf({ service: s("ready"), world: null, canvas: true, areas: true });
out.noCanvas = buildingStateOf({ service: s("ready"), world: W, canvas: false, areas: false });
out.empty = buildingStateOf({ service: s("ready"), world: W, canvas: true, areas: false });
out.ready = buildingStateOf({ service: s("ready"), world: W, canvas: true, areas: true });
out.serviceEmpty = buildingStateOf({ service: s("empty"), world: W, canvas: true, areas: true });
console.log(JSON.stringify(out));
""")
    assert {k: out[k] for k in ("loading", "unreachable", "not-accepted", "unknown-project")} == \
        {"loading": "loading", "unreachable": "unreachable", "not-accepted": "not-accepted", "unknown-project": "unknown-project"}, \
        "the service's state decides first: its band stands over whatever the world holds"
    assert out["noWorld"] == "loading", "no world until the project's agents answered: the loading state"
    assert out["noCanvas"] == "no-canvas" and out["empty"] == "empty" and out["ready"] == "ready" and out["serviceEmpty"] == "ready"


@needs_node
def test_the_model_carries_the_chrome_and_the_world_of_the_fixtures_and_no_command(tmp_path):
    out = node(tmp_path, r"""
import { buildingOf, hasAreaAgent } from "@JS@/app/models/building.js";
const entry = FIX.projects.projects[0];
const own = { status: FIX.status, agents: FIX.agents, pending: FIX.pending };
const ctx = ctxOf(`#/p/${entry.id}`);
const ready = buildingOf({ entry, reads: own, service: READY, canvas: true, chrome: ctx.chrome, panel: ctx.panel });
const refusedModel = buildingOf({ entry, reads: { ...own, notAccepted: true }, service: { state: "not-accepted", command: "accept it", message: null }, canvas: true,
  chrome: ctx.chrome, panel: ctx.panel });
const lost = buildingOf({ entry, reads: own, service: { state: "unreachable", command: "ignored", message: null }, canvas: true, chrome: ctx.chrome, panel: ctx.panel });
const none = buildingOf({ entry: null, reads: null, service: { state: "unknown-project", command: null, message: null }, canvas: true, chrome: ctx.chrome, panel: ctx.panel });
const empty = buildingOf({ entry, reads: { ...own, agents: EMPTY }, service: READY, canvas: true, chrome: ctx.chrome, panel: ctx.panel });
console.log(JSON.stringify({
  ready: { state: ready.state, hasCommand: "command" in ready, project: ready.world.project, figures: ready.world.figures.map((f) => f.id), same: ready.top === ctx.chrome.top && ready.list === ctx.chrome.list && ready.follow === ctx.chrome.follow && ready.rail === ctx.chrome.rail && ready.panel === ctx.panel },
  refused: { state: refusedModel.state, hasCommand: "command" in refusedModel, states: [...new Set(refusedModel.world.figures.map((f) => f.state))] },
  lost: { state: lost.state, hasCommand: "command" in lost, world: Boolean(lost.world) },
  none: { state: none.state, world: "world" in none },
  empty: { state: empty.state, markers: (empty.world.markers || []).length, areas: hasAreaAgent({ agents: EMPTY }), full: hasAreaAgent(own) },
}));
""".replace("EMPTY", json.dumps(only_reception(AGENTS))))
    names = [a["name"] for a in AGENTS["agents"]]
    assert {k: v for k, v in out["ready"].items() if k != "figures"} == {"state": "ready", "hasCommand": False, "project": NAME, "same": True}, \
        "the chrome is the shell's, the world is the project's, and the model carries no command (the terminal toast's)"
    assert sorted(out["ready"]["figures"]) == sorted(names), "one figure per agent of the fixtures"
    assert out["refused"] == {"state": "not-accepted", "hasCommand": False, "states": ["not-accepted"]}, \
        "a project not accepted: the world last read draws every figure not accepted; the 412's `next` is the terminal toast's"
    assert out["lost"] == {"state": "unreachable", "hasCommand": False, "world": True}, "the service unreachable: the world last read stays"
    assert out["none"] == {"state": "unknown-project", "world": False}, "an unknown project has no world"
    assert out["empty"]["state"] == "empty" and out["empty"]["markers"] > 0 and out["empty"]["areas"] is False and out["empty"]["full"] is True


# --- canvasWorks ---------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_canvas_check_refuses_only_a_refused_2d_context(tmp_path):
    out = node(tmp_path, r"""
import { canvasWorks } from "@JS@/app/mount/building.js";
const docOf = (getContext) => ({ createElement: () => (getContext === undefined ? {} : { getContext }) });
console.log(JSON.stringify({
  none: canvasWorks(null), noApi: canvasWorks(docOf(undefined)), refused: canvasWorks(docOf(() => null)),
  throws: canvasWorks(docOf(() => { throw new Error("no"); })), works: canvasWorks(docOf(() => ({}))), fake: canvasWorks(),
}));
""")
    assert out == {"none": True, "noApi": True, "refused": False, "throws": False, "works": True, "fake": True}


# --- the mount -------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_mount_draws_the_fixtures_world_and_reads_the_projects_status_and_agents_only(tmp_path):
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/building.js";
import { worldOf } from "@JS@/app/world.js";
const P = FIX.projects.projects[0].id;
const m = mount(ctxOf(`#/p/${P}`));
m.update(ctxOf(`#/p/${P}`));
await settle();
const el = m.el;
const world = worldOf({ entry: FIX.projects.projects[0], reads: { status: FIX.status, agents: FIX.agents, pending: FIX.pending } });
console.log(JSON.stringify({
  placed: world.rooms.filter((r) => r.at).map((r) => r.id), drawn: world.figures.filter((f) => f.drawn && (f.look || f.kind === "owl")).map((f) => f.id),
  state: el.attrs["data-state"], frame: Boolean(m.frame), figures: all(el, "[data-agent]").map((n) => n.attrs["data-agent"]),
  tabs: all(el, "[data-room]").map((n) => n.attrs["data-room"]), twin: text(el, ".wb-scr-03-twin"), label: el.querySelector(".wb-scr-03-world").attrs["aria-label"],
  used: reads.used, calls: calls.map((c) => c.join(" ")), writes: writes(),
}));
""")
    assert out["state"] == "ready" and out["frame"], "the building of an accepted project the service has read is ready"
    assert out["figures"] and sorted(out["figures"]) == sorted(out["drawn"]), "the figures the world places are drawn, each an agent of the fixtures"
    assert out["tabs"] == out["placed"] and out["tabs"], "the rooms the art holds have their tab"
    assert out["label"] == f"{NAME}, the building"
    for agent in AGENTS["agents"]:
        shown = "Reception" if agent["name"] == PLANNING else agent["name"]
        assert shown in out["twin"], f"the twin list names {shown}"
    assert sorted(out["used"]) == sorted([f"{PID}|status", f"{PID}|agents"]), "the mount holds the route's project's status and agents"
    assert sorted(out["calls"]) == sorted([f"status {PID}", f"agents {PID}"]) and out["writes"] == [], "it reads them and sends no write"


@needs_node
def test_a_room_tab_a_figure_and_the_toasts_try_again_open_their_routes_and_the_reload(tmp_path):
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/building.js";
import { roomHash } from "@JS@/app/world.js";
const P = FIX.projects.projects[0].id;
const first = ctxOf(`#/p/${P}`);
first.handlers = { toasts: { onRetry: () => first.reload() } };
const m = mount(first);
m.update(ctxOf(`#/p/${P}`));
const tabs = all(m.el, "[data-room]");
const opening = tabs.filter((t) => roomHash(P, t.attrs["data-room"]));
opening[0].click();
const figure = all(m.el, "[data-agent]").find((n) => !n.cls().includes("wb-blk-wp-owl"));   // the owl has no double-click: its wing and body are tested with it
figure.click();
// the double-click is the camera's (WP-7): the world's own listener, with the figure as its target, follows and opens the drawer
const worldEl = m.el.querySelector(".wb-scr-03-world");
for (const fn of worldEl.listeners.dblclick || []) fn({ target: figure, clientX: 0, clientY: 0 });
const room = opening[0].attrs["data-room"];
const agent = figure.attrs["data-agent"];
const before = goes.length;
const twinRooms = all(m.el, ".wb-scr-03-twin .wb-blk-wp-twin-btn");
twinRooms.forEach((b) => b.click());
const fromTwin = goes.slice(before);
const lostCtx = ctxOf(`#/p/${P}`, { service: { state: "unreachable", command: null, message: null } });
lostCtx.chrome = { ...lostCtx.chrome, toasts: { ...lostCtx.chrome.toasts, notice: terminalNoticeOf(lostCtx.service, { project: P, layout: "desk", address: lostCtx.address }) } };
m.update(lostCtx);
const retry = all(m.el, ".wb-blk-toast-term button").find((b) => b.textContent === "Try again");
const noBand = m.el.querySelector(".wb-scr-03-retry") === null;
retry.click();
console.log(JSON.stringify({ room, agent, goes: goes.slice(0, before), fromTwin, reloads, expected: { room: roomHash(P, room), agent: routes.agentHash(P, agent),
  breakRoom: roomHash(P, "place:break-room") }, noBand, writes: writes() }));
""")
    exp = out["expected"]
    assert out["goes"] == [exp["room"], exp["agent"], exp["agent"]], "a tab opens its room's route; a figure, and a double-click on it, the agent's drawer"
    assert exp["breakRoom"] is None and None not in out["fromTwin"] and exp["room"] in out["fromTwin"], \
        "the twin list's entries open the same routes, and the break room none"
    assert out["noBand"] and out["reloads"] == 1 and out["writes"] == [], "Try again is the toast's, it asks one reload, no band stands and the mount sends no write"


@needs_node
def test_the_states_the_service_gives_are_drawn_over_the_world_last_read(tmp_path):
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/building.js";
const P = FIX.projects.projects[0].id;
const m = mount(ctxOf(`#/p/${P}`));
const withNotice = (made) => {
  made.chrome = { ...made.chrome, toasts: { ...made.chrome.toasts, notice: terminalNoticeOf(made.service, { project: made.route.project, layout: "desk", address: made.address }) } };
  return made;
};
const look = () => ({ state: m.el.attrs["data-state"], dim: m.el.cls().includes("wb-scr-03-dim"), band: text(m.el, ".wb-scr-03-band"), bandShown: m.el.querySelector(".wb-scr-03-band") ? !m.el.querySelector(".wb-scr-03-band").hidden : false,
  toast: termText(m.el), follow: !m.el.querySelector(".wb-scr-follow").cls().includes("wb-scr-03-away"),
  figures: all(m.el, "[data-agent]").length, worldAway: m.el.querySelector(".wb-scr-world").cls().includes("wb-scr-03-away") });
const out = {};
m.update(ctxOf(`#/p/${P}`, { service: { state: "loading", command: null, message: null } }));
out.loading = look();
m.update(ctxOf(`#/p/${P}`));
out.ready = look();
m.update(withNotice(ctxOf(`#/p/${P}`, { service: { state: "unreachable", command: null, message: null } })));
out.unreachable = look();
STATES[`${P}|agents`] = refused(412, "openhora accept-config --project /x", FIX.agents);
m.update(withNotice(ctxOf(`#/p/${P}`, { service: { state: "not-accepted", command: "openhora accept-config --project /x", message: null } })));
out.notAccepted = look();
m.update(withNotice(ctxOf(`#/p/${P}`, { service: { state: "not-accepted", command: null, message: null } })));
out.waiting = look();
const U = "f".repeat(12) === P ? "e".repeat(12) : "f".repeat(12);
m.update(ctxOf(`#/p/${U}`, { service: { state: "unknown-project", command: null, message: null } }));
out.unknown = look();
out.released = reads.released;
console.log(JSON.stringify(out));
""")
    assert out["loading"]["state"] == "loading" and out["loading"]["worldAway"], "loading: no world until the read answers"
    assert out["ready"]["state"] == "ready" and out["ready"]["figures"] > 0 and not out["ready"]["worldAway"]
    assert out["unreachable"]["state"] == "unreachable" and not out["unreachable"]["bandShown"] and "Try again" in out["unreachable"]["toast"] \
        and out["unreachable"]["figures"] == out["ready"]["figures"] and out["unreachable"]["follow"], \
        "the terminal toast with Try again over the world last read: no band, and the follow bar keeps its place"
    assert out["notAccepted"]["state"] == "not-accepted" and out["notAccepted"]["dim"] and not out["notAccepted"]["bandShown"] \
        and "openhora accept-config --project /x" in out["notAccepted"]["toast"] and out["notAccepted"]["follow"]
    assert out["waiting"]["toast"] is None and out["waiting"]["dim"], "no command yet: the world is dimmed and no toast is drawn (never an empty Copy field)"
    assert out["notAccepted"]["figures"] > 0, "the world last read stays, dimmed, its figures drawn not accepted (seated, so none stands in the break room)"
    assert out["unknown"]["state"] == "unknown-project" and out["unknown"]["worldAway"] and "no such project" in out["unknown"]["band"] and out["unknown"]["bandShown"] and not out["unknown"]["follow"], \
        "an unknown project keeps its band"
    assert sorted(out["released"]) == sorted([f"{PID}|status", f"{PID}|agents"]), "a move to another project lets the earlier project's reads go"


@needs_node
def test_no_area_agent_draws_the_empty_state_and_a_refused_canvas_the_twin_list_in_full(tmp_path):
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/building.js";
const P = FIX.projects.projects[0].id;
STATES[`${P}|agents`] = answered(EMPTY);
const empty = mount(ctxOf(`#/p/${P}`));
empty.update(ctxOf(`#/p/${P}`));
const emptyOut = { state: empty.el.attrs["data-state"], place: text(empty.el, ".wb-scr-03-state"), markers: all(empty.el, ".wb-scr-03-world .wb-blk-wp-marker").length };
STATES[`${P}|agents`] = answered(FIX.agents);
const create = document.createElement;
document.createElement = (tag) => { const n = create(tag); if (tag === "canvas") n.getContext = () => null; return n; };
const blank = mount(ctxOf(`#/p/${P}`));
blank.update(ctxOf(`#/p/${P}`));
document.createElement = create;
console.log(JSON.stringify({ empty: emptyOut, blank: { state: blank.el.attrs["data-state"], place: text(blank.el, ".wb-scr-03-state") } }));
""".replace("EMPTY", json.dumps(only_reception(AGENTS))))
    assert out["empty"]["state"] == "empty" and "This project has no area agents in its configuration." in out["empty"]["place"], \
        "no area agent: the sentence, and no command"
    assert out["empty"]["markers"] > 0, "the dashed markers stand where the area rooms would"
    assert out["blank"]["state"] == "no-canvas"
    for agent in AGENTS["agents"]:
        shown = "Reception" if agent["name"] == PLANNING else agent["name"]
        assert shown in out["blank"]["place"], f"the canvas refused: the twin list in full names {shown}"


@needs_node
def test_a_draw_that_changes_nothing_draws_nothing_again(tmp_path):
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/building.js";
const P = FIX.projects.projects[0].id;
const m = mount(ctxOf(`#/p/${P}`));
m.update(ctxOf(`#/p/${P}`));
const art = m.el.querySelector(".wb-scr-03-art");
const tab = all(m.el, "[data-room]")[0];
m.update(ctxOf(`#/p/${P}`));
const same = m.el.querySelector(".wb-scr-03-art") === art && all(m.el, "[data-room]")[0] === tab;
STATES[`${P}|pending`] = answered({ pending: [] });
m.update(ctxOf(`#/p/${P}`));
console.log(JSON.stringify({ same, redrawn: all(m.el, "[data-room]")[0] !== tab }));
""")
    assert out == {"same": True, "redrawn": True}, "the world is painted again only when what it draws changed"


@needs_node
def test_a_change_of_the_chrome_alone_keeps_the_open_popover_and_the_worlds_nodes(tmp_path):
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/building.js";
const P = FIX.projects.projects[0].id;
const m = mount(ctxOf(`#/p/${P}`));
m.update(ctxOf(`#/p/${P}`));
const settings = m.el.querySelector('.wb-scr-top [aria-label="Settings"]');
settings.click();
const opened = settings.attrs["aria-expanded"];
const figure = all(m.el, "[data-agent]")[0];
const tab = all(m.el, "[data-room]")[0];
// a choice in the settings popover: the shell draws again with the chrome's top bar changed, and nothing else
const next = ctxOf(`#/p/${P}`);
next.chrome = { ...next.chrome, top: { ...next.chrome.top, settings: { ...next.chrome.top.settings, mode: "dark" } } };
m.update(next);
const kept = { popover: settings.attrs["aria-expanded"], figure: all(m.el, "[data-agent]")[0] === figure, tab: all(m.el, "[data-room]")[0] === tab };
// the world changed: it is drawn again, and the popover still stands open
STATES[`${P}|pending`] = answered({ pending: [] });
m.update(next);
const world = { popover: settings.attrs["aria-expanded"], figure: all(m.el, "[data-agent]")[0] === figure, tab: all(m.el, "[data-room]")[0] !== tab };
console.log(JSON.stringify({ opened, kept, world }));
""")
    assert out["opened"] == "true"
    assert out["kept"] == {"popover": "true", "figure": True, "tab": True}, \
        "a change of the chrome alone neither closes the popover the person opened nor rebuilds the world's tabs and figures under the focus (B1)"
    assert out["world"] == {"popover": "true", "figure": True, "tab": True}, \
        "a change of the world redraws the world's tabs alone and keeps each figure's element (WP-2: the scene is persistent)"


@needs_node
def test_the_shell_draws_a_building_route_through_the_mount(tmp_path):
    out = run_node(tmp_path, SHELL.replace("__FIX__", json.dumps({n: fixture(n) for n in ("projects", "versions", "status", "agents", "pending", "costs")}))
                   .replace("__START__", json.dumps(f"#/p/{PID}")) + r"""
app.start();
await settle();
console.log(JSON.stringify({ base: app.state().base, state: root.querySelector(".wb-scr-03-screen").attrs["data-state"],
  figures: all(root, "[data-agent]").map((n) => n.attrs["data-agent"]), writes: calls.filter((c) => !["projects", "versions", "status", "agents", "pending", "costs"].includes(c[0])) }));
""")
    assert out["base"] == "building" and out["state"] == "ready"
    assert out["figures"] and set(out["figures"]) <= {a["name"] for a in AGENTS["agents"]} and out["writes"] == []


# The shell over a fake window and client, for the cases that draw a route through the whole page (the city's and the phone's tests use it too).
SHELL = r"""
import "@FAKE@";
import { createApp } from "@JS@/app/main.js";
const ANSWERS = __FIX__;
const START = __START__;
const MATCHES = typeof PHONE === "undefined" ? false : PHONE;
const calls = [];
const api = { onAuthFailure() {}, onWrite() {}, tokenFile: async () => ({ token_file: null, commands: {} }), pollJob: async (id) => ({ job: id, state: "done" }) };
for (const name of Object.keys(ANSWERS)) api[name] = async (...args) => { calls.push([name, ...args]); return structuredClone(ANSWERS[name]); };
const listeners = {};
let hash = START;
const win = {
  location: { get hash() { return hash; }, set hash(v) { hash = v; (listeners.hashchange || []).forEach((fn) => fn({})); }, host: "127.0.0.1:8765", replace(v) { hash = v; } },
  history: { back() {} }, matchMedia: () => ({ matches: MATCHES, addEventListener() {}, removeEventListener() {} }),
  addEventListener(type, fn) { (listeners[type] ||= []).push(fn); }, removeEventListener() {}, setTimeout: () => 0, clearTimeout() {},
};
const doc = { hidden: false, activeElement: null, addEventListener() {}, removeEventListener() {} };
const root = document.createElement("div");
const app = createApp({ root, window: win, document: doc, api, token: { getToken: () => "t".repeat(40), clearToken() {} } });
const settle = async () => { for (let i = 0; i < 12; i++) await new Promise((r) => setTimeout(r, 0)); };
const all = (node, sel) => Array.from(node.querySelectorAll(sel));
"""


@needs_node
def test_f_follows_the_drawers_agent_and_does_nothing_behind_a_dialog_building(tmp_path):
    out = node(tmp_path, r"""
import { mount } from "@JS@/app/mount/building.js";
const P = FIX.projects.projects[0].id;
const ctx = () => ctxOf(`#/p/${P}/agent/planning`, { layout: "desk" });
const m = mount(ctx());
m.update(ctx());
await settle();
const dialog = { tagName: "DIV", closest: (sel) => (sel.includes("dialog") ? {} : null) };
console.log(JSON.stringify({ plain: m.camera.key({ key: "f" }, null), upper: m.camera.key({ key: "F" }, null), dialog: m.camera.key({ key: "f" }, dialog),
  typing: m.camera.key({ key: "f" }, { tagName: "INPUT" }) }));
""")
    assert out["plain"] == {"follow": "planning"} and out["upper"] == {"follow": "planning"}, "F follows the agent whose drawer is open"
    assert out["dialog"] is None and out["typing"] is None, "F does nothing behind a dialog, or in a field"


@needs_node
def test_the_day_and_night_choice_reaches_the_world(tmp_path):
    """AC-42, AC-43, EDGE-31: the setting and the runtime's zone reach the world's `light` (the view reads nothing else)."""
    out = node(tmp_path, r"""
process.env.TZ = "Asia/Tokyo";
const { buildingOf } = await import("@JS@/app/models/building.js");
const { browserClock } = await import("@JS@/app/mount/building.js");
const entry = FIX.projects.projects[0];
const own = { status: FIX.status, agents: FIX.agents, pending: FIX.pending };
const ctx = ctxOf(`#/p/${entry.id}`);
const fallback = browserClock();
const lightOf = (daylight, clock) => buildingOf({ entry, reads: { ...own, ...(clock ? { clock } : {}) }, service: READY, canvas: true, chrome: ctx.chrome, panel: ctx.panel, ...(daylight === undefined ? {} : { daylight }), fallbackClock: fallback }).world.light;
const saoPaulo = { zone: "America/Sao_Paulo", offset_minutes: -180, now: "2026-12-21T15:00:00Z" };
globalThis.matchMedia = () => ({ matches: true });   // reduced motion: the light jumps to its target, so no frame is needed
const { mount } = await import("@JS@/app/mount/building.js");
const keyOf = (m) => { const n = m.el.querySelector('[data-light="map"]'); return n ? n.getAttribute("data-light-key") : null; };
prefs.set("daylight", "day");
const mounted = mount(ctxOf(`#/p/${entry.id}`));
mounted.update(ctxOf(`#/p/${entry.id}`));
await settle();
const dayKey = keyOf(mounted);
prefs.set("daylight", "night");
mounted.update(ctxOf(`#/p/${entry.id}`));
await settle();
const drawn = [dayKey, keyOf(mounted)];
console.log(JSON.stringify({
  browser: fallback.offset_minutes,
  night: lightOf("night", saoPaulo), day: lightOf("day", saoPaulo), automatic: lightOf("automatic", saoPaulo), auto: lightOf("auto", saoPaulo), unset: lightOf(undefined, saoPaulo),
  noRead: lightOf("night", null), noOffset: lightOf("night", { zone: "America/Sao_Paulo", now: "2026-12-21T15:00:00Z" }),
  keys: [JSON.stringify(lightOf("night", saoPaulo)) !== JSON.stringify(lightOf("day", saoPaulo))],
  drawn,
}));
""")

    assert out["browser"] == 540, "the test's browser is in Tokyo"
    assert out["night"] == {"mode": "night", "offset": -180}, "the choice and the runtime's zone, not the browser's"
    assert out["day"] == {"mode": "day", "offset": -180}
    assert out["automatic"] == {"mode": "auto", "offset": -180} and out["auto"] == {"mode": "auto", "offset": -180} and out["unset"] == {"mode": "auto", "offset": -180}
    assert out["noRead"] == {"mode": "night", "offset": 540}, "with no clock read, the browser's offset"
    assert out["noOffset"] == {"mode": "night", "offset": 540}, "a read that answered with no offset falls back to the browser's, field by field"
    assert out["keys"] == [True], "a change of the preference changes what the mount draws"
    assert out["drawn"][0] != out["drawn"][1] and out["drawn"][0] is not None and out["drawn"][1] is not None, "the mount sets the screen again with the new light after a preference change"
