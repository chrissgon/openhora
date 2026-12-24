"""Tests of the building's model and mount (package C-1 of the new interface): `interface/js/app/models/building.js` and
`interface/js/app/mount/world.js` (its canvasWorks and browserClock; the mount itself is tested in test_interface_app_world_mount.py).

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
  const chrome = chromeOf({ projects: { projects }, reads: own, chosen: route.project, city: !route.project, prefs: prefs.values() });
  return { route, layout, reads, api, prefs, service, chrome, panel: CLOSED, projects, address: "127.0.0.1:8765", frame: null, handlers: {},
    agentLook: undefined, go: (h) => goes.push(h), replace: (h) => goes.push(`replace ${h}`), close() {}, reload: () => { reloads += 1; }, can: () => false };
}
const settle = async () => { for (let i = 0; i < 6; i++) await new Promise((r) => setTimeout(r, 0)); };
const all = (node, sel) => Array.from(node.querySelectorAll(sel));
const text = (node, sel) => { const n = node.querySelector(sel); return n ? n.textContent : null; };
const termText = (node) => { const t = node.querySelector(".wb-blk-toast-term"); if (!t) return null; const c = t.querySelector(".pui-theme"); return t.textContent + (c ? " " + c.attrs.title : ""); };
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
import { canvasWorks } from "@JS@/app/mount/world.js";
const docOf = (getContext) => ({ createElement: () => (getContext === undefined ? {} : { getContext }) });
console.log(JSON.stringify({
  none: canvasWorks(null), noApi: canvasWorks(docOf(undefined)), refused: canvasWorks(docOf(() => null)),
  throws: canvasWorks(docOf(() => { throw new Error("no"); })), works: canvasWorks(docOf(() => ({}))), fake: canvasWorks(),
}));
""")
    assert out == {"none": True, "noApi": True, "refused": False, "throws": False, "works": True, "fake": True}


# --- the mount -------------------------------------------------------------------------------------------------------------------------------------
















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
import { mount } from "@JS@/app/mount/world.js";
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




