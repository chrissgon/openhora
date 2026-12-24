"""Tests of the new page's shell (package B-1 of the new interface): `interface/index.html` (built beside the old page as `app.html`, and
renamed at the switch, X-1), `interface/js/app/main.js`, the registry of mounts
(`interface/js/app/mount/index.js`) with the stubs it imports, and the entry gate's mount (`interface/js/app/mount/entry.js`).

The page's document is read as text: its stylesheets in the cascade's order, one module script and nothing inline. The modules of `js/app/` are read
as text for what the policy forbids. Then the shell runs under Node over the kit's fake document (`interface_kit.FAKE_DOM`, through the blocks' runner)
with a fake window and a fake client that answers from the demo fixtures (`interface/js/mocks/fixtures/`, the real operations' answers): it asks the token
while it holds none, draws the city frame with its chrome from the project list, draws the service unreachable, a 401, a project not accepted and an
unknown project as the plan's section 3.5 says, switches to the phone layout at 899 px, and closes one layer per press of Escape. The names and ids a
case checks are read from the fixture files, never typed (the plan's section 6, rule 3b). Last, the real service serves the page at `/` and
`/index.html` with the page's policy, and every module the shell imports.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_shell.py
"""
from __future__ import annotations

import json
import posixpath
import re

import pytest

from test_interface_blocks import INTERFACE, needs_node, run_node

APP = INTERFACE / "index.html"      # the page (X-1 renamed app.html)
JS_APP = INTERFACE / "js" / "app"
MOUNTS = JS_APP / "mount"
FIXTURES = INTERFACE / "js" / "mocks" / "fixtures"
WAVE_FOUR = {"world", "phone", "card", "inbox", "day", "drawer", "feed", "team", "replay", "detail", "board", "chain", "audit", "places",
             "longform", "control", "settings", "guide", "tour", "pair"}


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


PROJECTS = fixture("projects")
ENTRY = PROJECTS["projects"][0]
PID = ENTRY["id"]


# --- the document and the modules, as text -------------------------------------------------------------------------------------------------------


def test_the_page_links_the_four_sheets_in_order_and_loads_one_module():
    html = APP.read_text(encoding="utf-8")
    sheets = re.findall(r'<link rel="stylesheet" href="\./([^"]+)">', html)
    assert sheets == ["vendor/perfectui/perfectui.css", "css/base.css", "css/longform.css", "css/blocks.css", "css/screens.css"], \
        "base, the long-form modules' rules, then the blocks' and the screens', which stay the last two (R3-05)"
    scripts = re.findall(r"<script\b[^>]*>", html)
    assert scripts == ['<script type="module" src="./js/app/main.js">'], "one module script, the shell; the library's script is not needed (Q-9)"
    assert not re.search(r"<script\b[^>]*>[^<]+</script>", html), "no inline script"
    assert not re.search(r"<style\b|\sstyle\s*=|\son[a-z]+\s*=", html), "no inline style and no event attribute"
    assert '<div id="app" class="wb-scr-app">' in html and "<noscript>" in html and 'href="./favicon.svg"' in html and "<title>openhora</title>" in html
    css = (INTERFACE / "css" / "screens.css").read_text(encoding="utf-8")
    assert ".wb-scr-app { height: 100vh; height: 100dvh; }" in css.splitlines(), \
        "the page's root holds the window's height: every base screen is height: 100% of it, and drew nothing in a browser without it"
    for ref in re.findall(r'(?:href|src)="\./([^"]+)"', html):
        assert (INTERFACE / ref).is_file(), ref


FORBIDDEN = ((r"\bdata:", "a data: URL"), (r"\beval\s*\(", "eval("), (r"\bnew\s+Function\b", "new Function"),  # security-scan: allow dynamic-eval -- patterns the test forbids
             (r"""setAttribute\(\s*["']style["']""", "an inline style"), (r"\.cssText\b", "cssText"), (r"\binnerHTML\b", "innerHTML"),
             (r"\blocalStorage\b", "localStorage"), (r"\bsessionStorage\b", "sessionStorage"))


def test_no_module_of_the_new_page_uses_what_the_policy_or_the_storage_rule_forbids():
    for path in sorted(JS_APP.rglob("*.js")):
        text = path.read_text(encoding="utf-8")
        assert text.startswith("// @ts-check\n"), f"{path.name} is type-checked"
        for pattern, name in FORBIDDEN:
            if name == "sessionStorage" and path.name == "prefs.js":
                continue    # the five preferences (A-3, guarded by test_interface_files.py)
            assert not re.search(pattern, text), f"{path.relative_to(INTERFACE)} uses {name}"


def test_the_registry_imports_every_mount_file_and_each_exports_its_mount():
    index = (MOUNTS / "index.js").read_text(encoding="utf-8")
    files = {p.stem for p in MOUNTS.glob("*.js")} - {"index"}
    assert files == WAVE_FOUR | {"entry"}, "one stub per mount file of wave 4, and the entry gate's mount"
    imported = set(re.findall(r'^import \* as \w+ from "\./([a-z]+)\.js";$', index, re.M))
    assert imported == files, "the registry imports every mount file, so that no package of wave 4 edits it"
    for name in files:
        text = (MOUNTS / f"{name}.js").read_text(encoding="utf-8")
        assert re.search(r"^export function mount\(", text, re.M), f"{name}.js exports its mount"
        assert "api.js" not in text or name == "entry", f"{name}.js: a stub reaches no service of its own"


def test_only_the_shell_and_the_mounts_import_the_client_and_only_the_entry_gate_keeps_the_token():
    for path in sorted(JS_APP.rglob("*.js")):
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(JS_APP).as_posix()
        if re.search(r'from "(?:\.\./)+api\.js"', text):
            assert rel in ("main.js", "reads.js") or rel.startswith("mount/"), f"{rel} imports the client"
        if re.search(r"\bsetToken\b", text):
            assert rel == "mount/entry.js", f"{rel} names setToken"


# --- the shell under Node ------------------------------------------------------------------------------------------------------------------------


def prelude(start: str, *, matches: bool = False, failing: dict | None = None, token: bool = True) -> str:
    """The fake window, document and client; `failing` maps a read's name to [status, word, message, next]."""
    answers = {name: fixture(name) for name in ("projects", "versions", "pending", "status", "agents", "costs")}
    return r"""
import "@FAKE@";
import { createApp, layoutOf, routeLayers, serviceStateOf, PHONE_QUERY } from "@JS@/app/main.js";
import * as routes from "@JS@/app/routes.js";
import { REFUSED } from "@JS@/app/mount/entry.js";
const ANSWERS = """ + json.dumps(answers) + r""";
const FAILING = """ + json.dumps(failing or {}) + r""";
const START = """ + json.dumps(start) + r""";
class ApiError extends Error { constructor(status, word, message, next = null) { super(message); this.name = "ApiError"; this.status = status; this.word = word; this.next = next; } }
const calls = [];
let auth = null;
const api = { onAuthFailure(fn) { auth = fn; }, onWrite() {}, tokenFile: async () => ({ token_file: null, commands: {} }), pollJob: async (id) => ({ job: id, state: "done" }) };
for (const name of Object.keys(ANSWERS)) {
  api[name] = async (...args) => {
    calls.push([name, ...args]);
    const f = FAILING[name];
    if (f) { const e = new ApiError(...f); if (e.status === 401 && auth) auth(); throw e; }
    return structuredClone(ANSWERS[name]);
  };
}
const listeners = {};
const fire = (type, event) => (listeners[type] || []).slice().forEach((fn) => fn(event || {}));
const media = { matches: """ + json.dumps(matches) + r""", fns: [], addEventListener(type, fn) { this.fns.push(fn); }, removeEventListener() {} };
const entries = [START];
const states = [null];
let index = 0, goal = null, left = 0, stuck = false, slow = null, backs = 0;
const later = (fn) => Promise.resolve().then(fn);
const win = {
  location: {
    get hash() { return entries[index]; },
    // as a browser: a new hash fires popstate at once and hashchange later
    set hash(v) { entries.splice(index + 1); entries.push(v); states.splice(index + 1); states.push(null); index += 1; fire("popstate"); later(() => fire("hashchange")); },
    host: "127.0.0.1:8765",
    replace(v) { entries[index] = v; states[index] = null; fire("popstate"); later(() => fire("hashchange")); },
  },
  // a Back lands later, one entry before where the history will be; one past the first entry leaves the page
  history: {
    get state() { return states[index]; },
    replaceState(v) { states[index] = v; },
    back() {
      backs += 1;
      if (stuck) return;
      const to = (goal ?? index) - 1;
      goal = to;
      const land = () => { if (goal === to) goal = null; if (to < 0) { left += 1; return; } index = to; fire("popstate"); later(() => fire("hashchange")); };
      if (slow) slow.push(land); else later(land);
    },
  },
  matchMedia: (query) => { media.query = query; return media; },
  addEventListener(type, fn) { (listeners[type] ||= []).push(fn); }, removeEventListener() {},
  setTimeout: (fn, ms) => (waits.push({ fn, ms }), waits.length), clearTimeout(id) { if (waits[id - 1]) waits[id - 1].fn = null; },
};
const waits = [];
const doc = { hidden: false, activeElement: null, addEventListener() {}, removeEventListener() {} };
let held = """ + json.dumps("t" * 40 if token else None) + r""";
const token = { getToken: () => held, clearToken: () => { held = null; } };
const root = document.createElement("div");
const app = createApp({ root, window: win, document: doc, api, token });
const settle = async () => { for (let i = 0; i < 12; i++) await new Promise((r) => setTimeout(r, 0)); };
const all = (node, sel) => Array.from(node.querySelectorAll(sel));
const one = (sel) => root.querySelector(sel);
const text = (sel) => { const n = one(sel); return n ? n.textContent : null; };
const termText = () => { const t = one(".wb-blk-toast-term"); if (!t) return null; const c = t.querySelector(".pui-theme"); return t.textContent + (c ? " " + c.attrs.title : ""); };
"""


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body)


@needs_node
def test_with_no_token_the_page_draws_the_entry_gate_and_a_token_opens_the_city(tmp_path):
    out = node(tmp_path, prelude("#/", token=False) + r"""
app.start();
await settle();
const gate = { state: app.state().gate, base: app.state().base, sheet: Boolean(one(".wb-scr-01")), projectsRead: calls.filter((c) => c[0] === "projects").length,
  title: text(".wb-scr-01-title") };
const field = one(".wb-scr-01 input");
field.value = "not a token";
one(".wb-scr-01-go").click();
await settle();
const refused = { text: one(".wb-scr-01").textContent, gate: app.state().gate };
one(".wb-scr-01 input").value = "x".repeat(40);
one(".wb-scr-01-go").click();
await settle();
console.log(JSON.stringify({ gate, refused, after: { gate: app.state().gate, base: app.state().base, city: Boolean(one(".wb-scr-02-city")),
  projectsRead: calls.filter((c) => c[0] === "projects").length } }));
""")
    assert out["gate"] == {"state": True, "base": None, "sheet": True, "projectsRead": 0, "title": "Paste the openhora service token"}, \
        "no token: the entry gate stands in place of every base, and nothing of the service is read"
    assert "That does not look like the token" in out["refused"]["text"] and out["refused"]["gate"], "text of the wrong shape is refused under the field"
    assert out["after"]["gate"] is False and out["after"]["base"] == "world" and out["after"]["city"] and out["after"]["projectsRead"] >= 1, \
        "a token of the right shape opens the route, the city, and reads the project list"


@needs_node
def test_the_city_frame_draws_its_chrome_from_the_project_list(tmp_path):
    out = node(tmp_path, prelude("#/") + r"""
app.start();
await settle();
const s = app.state();
console.log(JSON.stringify({ base: s.base, overlay: s.overlay, layout: s.layout, query: media.query, state: one(".wb-scr-02-city").attrs["data-state"],
  top: text(".wb-scr-top"), list: text(".wb-scr-list"), buildings: all(root, ".wb-scr-02-twin button").map((b) => b.textContent),
  chromeProjects: s.chrome.top.projects, inbox: s.chrome.top.inbox, read: [...new Set(calls.map((c) => c[0]))].sort(), parts: s.parts }));
""")
    names = [p.get("name") or p["id"] for p in PROJECTS["projects"]]
    assert out["base"] == "world" and out["overlay"] is None and out["layout"] == "desk" and out["query"] == "(max-width: 899px)"
    assert out["state"] == "ready" and out["buildings"] == names[:3], "one building per project of the list (the twin names them), named as the list names it"
    assert out["chromeProjects"] == [{"id": p["id"], "name": p.get("name") or p["id"]} for p in PROJECTS["projects"]], "the switcher holds the list's projects"
    assert all(n in out["top"] for n in names[:1]) and all(n in out["list"] for n in names), "the top bar and the left list show the projects read"
    assert out["inbox"]["state"] == "ready", "the inbox counts once the list is read"
    assert {"projects", "versions", "pending"} <= set(out["read"]) and "status" not in out["read"], \
        "the city reads the list, the signal and each project's pending decisions, and no project's status"
    assert sorted(out["parts"]) == ["feed", "pair", "settings", "tour"], "the parts with no route are built with the app"


@needs_node
def test_the_service_unreachable_draws_the_terminal_toast_over_the_city(tmp_path):
    out = node(tmp_path, prelude("#/", failing={"versions": [0, "network", "The service could not be reached. Is it still running?"],
                                                "projects": [0, "network", "The service could not be reached. Is it still running?"]}) + r"""
app.start();
await settle();
console.log(JSON.stringify({ base: app.state().base, state: one(".wb-scr-02-city").attrs["data-state"], band: one(".wb-scr-02-band") === null ? null : "band",
  toast: termText() }))
""")
    assert out["base"] == "world" and out["state"] == "unreachable" and out["band"] is None, "no band: the service's state is a toast at the bottom right"
    assert "The service could not be reached" in out["toast"] and "Try again" in out["toast"]


def with_reload(source: str) -> str:
    """The prelude with the client's write hook kept (`writeHook()` reloads the reads) and a storage that records every key written, installed before the app is built."""
    storage = ("const stored = [];\nconst keep = { setItem: (k) => stored.push(k), getItem: () => null, removeItem() {}, clear() {} };\n"
               "globalThis.localStorage = keep; globalThis.sessionStorage = keep;\n")
    line = "const app = createApp({ root, window: win, document: doc, api, token });"
    assert line in source
    return (source.replace("onWrite() {}", "onWrite(fn) { writeHook = fn; }").replace("let auth = null;", "let auth = null; let writeHook = null;")
            .replace(line, storage + line))


@needs_node
def test_a_closed_unreachable_toast_stays_closed_until_the_service_is_back_and_lost_again(tmp_path):
    down = [0, "network", "The service could not be reached. Is it still running?"]
    out = node(tmp_path, with_reload(prelude("#/", failing={"versions": down, "projects": down})) + r"""
app.start();
await settle();
const toast = () => termText();
const log = { shown: toast(), tryAgain: all(root, ".wb-blk-toast-term button").map((b) => b.textContent) };
const before = stored.length;
all(root, ".wb-blk-toast-term button").find((b) => b.textContent === "Dismiss").click();
await settle();
log.closed = toast();
log.keys = [...app.state().memory.closedNotices];
writeHook(); await settle();
log.stillDown = toast();                     // the reads fail again: the state has not ended
const DOWN = { ...FAILING };
delete FAILING.projects; delete FAILING.versions;
writeHook(); await settle();
log.back = { toast: toast(), keys: [...app.state().memory.closedNotices], state: one(".wb-scr-02-city").attrs["data-state"] };
Object.assign(FAILING, DOWN);
writeHook(); await settle();
log.lostAgain = toast();
log.writes = stored.length - before;
console.log(JSON.stringify(log));
""")
    assert "Try again" in out["shown"] and out["tryAgain"] == ["Dismiss", "Try again"], "Try again, then Dismiss"
    assert out["closed"] is None and out["keys"] == ["unreachable"], "a close hides the toast and is kept in the page's memory"
    assert out["stillDown"] is None, "a reload that still cannot reach the service does not bring it back"
    assert out["back"] == {"toast": None, "keys": [], "state": "ready"}, "the service reached: the closed key is forgotten"
    assert out["lostAgain"] and "Try again" in out["lostAgain"], "a later outage shows the toast again"
    assert out["writes"] == 0, "a closed notice writes no storage key (decisions NFR-4)"


@needs_node
def test_a_closed_not_accepted_toast_returns_with_a_new_command_or_a_new_412_after_accepting(tmp_path):
    refusal = lambda command: [412, "not_configured", "The project's configuration is not accepted yet.", command]  # noqa: E731
    first, second = "openhora accept-config --project /home/demo/shop", "openhora accept-config --project /home/demo/shop --sha256 aa"
    fail = {name: refusal(first) for name in ("status", "agents", "costs", "pending")}
    out = node(tmp_path, with_reload(prelude(f"#/p/{PID}", failing=fail)) + r"""
const FIRST = FAILING.status, SECOND = SECOND_REFUSAL;
app.start();
await settle();
const toast = () => termText();
const log = { shown: toast() };
all(root, ".wb-blk-toast-term button").find((b) => b.textContent === "Dismiss").click();
await settle();
log.closed = toast();
log.keys = app.state().memory.closedNotices.size;
writeHook(); await settle();
log.sameAgain = toast();                     // the same refusal again: still closed
for (const name of ["status", "agents", "costs", "pending"]) FAILING[name] = SECOND;
writeHook(); await settle();
log.newCommand = toast();                    // a configuration changed again: a new notice
const accepted = {};
for (const name of ["status", "agents", "costs", "pending"]) { accepted[name] = FAILING[name]; delete FAILING[name]; }
writeHook(); await settle();
log.accepted = { toast: toast(), keys: app.state().memory.closedNotices.size, state: one(".wb-scr-03-screen").attrs["data-state"] };
for (const name of ["status", "agents", "costs", "pending"]) FAILING[name] = FIRST;
writeHook(); await settle();
log.refused = toast();
console.log(JSON.stringify(log));
""".replace("SECOND_REFUSAL", json.dumps(refusal(second))))
    assert first in out["shown"], "the toast carries the command"
    assert out["closed"] is None and out["keys"] == 1 and out["sameAgain"] is None, "closed: it stays closed while the same refusal stands"
    assert second in out["newCommand"], "a new command is a new notice"
    assert out["accepted"] == {"toast": None, "keys": 0, "state": "ready"}, "accepted: nothing stands and the closed key is forgotten"
    assert first in out["refused"], "a later 412 shows the toast again"


@needs_node
def test_a_401_takes_the_page_back_to_the_entry_gate_with_the_refusal(tmp_path):
    out = node(tmp_path, prelude("#/", failing={"projects": [401, "token", "The token is not the service's current one."]}) + r"""
app.start();
await settle();
console.log(JSON.stringify({ gate: app.state().gate, base: app.state().base, held, sheet: one(".wb-scr-01") ? one(".wb-scr-01").textContent : "", REFUSED }));
""")
    assert out["gate"] is True and out["base"] is None and out["held"] is None, "the token is forgotten and the gate stands in place of the city"
    assert out["REFUSED"] in out["sheet"], "the refusal sentence is drawn under the field"


@needs_node
def test_a_project_not_accepted_draws_the_dimmed_building_and_the_toast_with_the_accept_command(tmp_path):
    refusal = [412, "not_configured", "The project's configuration is not accepted yet.", "openhora accept-config --project /home/demo/shop"]
    out = node(tmp_path, prelude(f"#/p/{PID}", failing={"status": refusal, "agents": refusal, "costs": refusal, "pending": refusal}) + r"""
app.start();
await settle();
const screen = one(".wb-scr-03-screen");
console.log(JSON.stringify({ base: app.state().base, state: screen.attrs["data-state"], dim: one(".wb-scr-02-city").attrs["data-dim"], band: text(".wb-scr-03-band"),
  toast: termText(), follow: one(".wb-scr-follow") && !one(".wb-scr-follow").cls().includes("wb-scr-03-away") }));
""")
    assert out["base"] == "world" and out["state"] == "not-accepted" and out["dim"] == PID and not out["band"] and out["follow"], \
        "the building's footprint is dimmed, no band stands under the top bar and the follow bar keeps its place"
    assert "openhora accept-config --project /home/demo/shop" in out["toast"], "the terminal toast carries the service's `next` command to copy"


@needs_node
def test_a_project_the_service_does_not_hold_draws_the_unknown_project_band(tmp_path):
    unknown = "f" * 12 if PID != "f" * 12 else "e" * 12
    out = node(tmp_path, prelude(f"#/p/{unknown}") + r"""
app.start();
await settle();
const screen = one(".wb-scr-03-screen");
console.log(JSON.stringify({ base: app.state().base, state: screen.attrs["data-state"], band: text(".wb-scr-03-band") }));
""")
    assert out["base"] == "world" and out["state"] == "unknown-project" and "The service has no such project." in out["band"]


@needs_node
def test_a_building_route_reads_its_projects_chrome_and_draws_it_ready(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}") + r"""
app.start();
await settle();
const s = app.state();
console.log(JSON.stringify({ base: s.base, state: one(".wb-scr-03-screen").attrs["data-state"], chosen: s.chrome.list.chosen, selected: s.chrome.top.selected,
  read: calls.filter((c) => ["status", "agents", "costs"].includes(c[0])).map((c) => c.join(" ")).sort() }));
""")
    assert out["base"] == "world" and out["state"] == "ready" and out["chosen"] == PID and out["selected"] == PID
    assert sorted(set(out["read"])) == sorted(f"{name} {PID}" for name in ("agents", "costs", "status")), "the route's project's status, agents and costs"


@needs_node
def test_the_toasts_stand_beside_the_narrow_drawer_and_the_chrome_draws_the_agents_looks(tmp_path):
    card = fixture("pending")["pending"][0]["id"]
    out = node(tmp_path, prelude(f"#/p/{PID}/audit") + r"""
app.start();
await settle();
// the audit screen has no world of its own: the rail's busts come from the looks the shell gives every mount (a browser drew empty slots without them)
const busts = all(root, ".wb-blk-bust").length;
const seen = {};
const ROUTES = """ + json.dumps({"building": f"#/p/{PID}", "agent": f"#/p/{PID}/agent/design", "card": f"#/p/{PID}/card/{card}",
                                 "inbox": f"#/p/{PID}/inbox", "day": f"#/p/{PID}/agent-decisions/2026-12-01", "control": f"#/p/{PID}/control/costs"}) + r""";
for (const [name, hash] of Object.entries(ROUTES)) {
  win.location.hash = hash;
  await settle();
  seen[name] = [app.state().chrome.toasts.shifted, Boolean(one(".wb-blk-toasts") && one(".wb-blk-toasts").attrs.class.includes("is-beside-panel"))];
}
media.matches = true;
media.fns.forEach((fn) => fn());
win.location.hash = ROUTES.agent;
await settle();
seen.phone = app.state().chrome.toasts.shifted;
const { besideDrawer } = await import("@JS@/app/mount/index.js");
const panel = ["team", "timelapse"].map((tail) => besideDrawer(routes.parse(`${ROUTES.building}/${tail}`), "desk"));
console.log(JSON.stringify({ busts, seen, panel }));
""")
    assert out["busts"] > 0, "the shell gives the mounts the world's agent looks (js/app/world.js), so a rail, a drawer head or a toast draws the figure's bust"
    seen = out["seen"]
    for name in ("agent", "card", "inbox", "day"):
        assert seen[name] == [True, True], f"{name}: a narrow right drawer is open, so the toasts stand left of it"
    for name in ("building", "control"):
        assert seen[name] == [False, False], f"{name}: no narrow drawer (the control room's wide drawer places the stack by its own rule)"
    assert seen["phone"] is False, "on the phone every overlay opens in the sheet"
    assert out["panel"] == [False, False], "the bottom panel's Team and Replay open no drawer"


@needs_node
def test_the_layout_follows_the_width_at_899_px(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}", matches=True) + r"""
app.start();
await settle();
const first = { layout: app.state().layout, base: app.state().base, phone: Boolean(one(".wb-scr-26-phone")) };
media.matches = false;
media.fns.forEach((fn) => fn());
await settle();
const wide = { layout: app.state().layout, base: app.state().base, phone: Boolean(one(".wb-scr-26-phone")), desk: Boolean(one(".wb-scr-03-screen")) };
media.matches = true;
media.fns.forEach((fn) => fn());
await settle();
console.log(JSON.stringify({ first, wide, back: { layout: app.state().layout, base: app.state().base }, pure: [layoutOf({ matches: true }), layoutOf(null)], PHONE_QUERY }));
""")
    assert out["first"] == {"layout": "phone", "base": "phone", "phone": True}, "at 899 px or less the building is the phone layout"
    assert out["wide"] == {"layout": "desk", "base": "world", "phone": False, "desk": True}, "a change of width rebuilds the base"
    assert out["back"] == {"layout": "phone", "base": "phone"} and out["pure"] == ["phone", "desk"] and out["PHONE_QUERY"] == "(max-width: 899px)"


@needs_node
def test_escape_closes_one_layer_per_press_back_or_replace_by_the_trail(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}") + r"""
app.start();
await settle();
const B = routes.buildingHash(START.slice(4));
app.go(routes.agentHash(START.slice(4), "planning"));
await settle();
const opened = { overlay: app.state().overlay, hash: win.location.hash, length: entries.length };
const typed = { tagName: "INPUT", type: "text", value: "a draft" };
doc.activeElement = typed;
const kept = app.onKey({ key: "Escape", preventDefault() {} });
doc.activeElement = null;
const first = app.onKey({ key: "Escape", preventDefault() {} });
await settle();
const closed = { hash: win.location.hash, overlay: app.state().overlay, length: entries.length, index };
const second = app.onKey({ key: "Escape", preventDefault() {} });
await settle();
const city = { hash: win.location.hash, base: app.state().base, index, length: entries.length };
const third = app.onKey({ key: "Escape", preventDefault() {} });
console.log(JSON.stringify({ opened, kept, first, closed, second, city, third, B }));
""")
    assert out["opened"]["overlay"] == "drawer" and out["opened"]["length"] == 2
    assert out["kept"] == {"step": "field"}, "a focused field with typed text keeps Escape"
    assert out["first"]["step"] == "drawer" and out["closed"] == {"hash": out["B"], "overlay": None, "length": 2, "index": 0}, \
        "the drawer closes by Back, since the entry before is its parent: Back never reopens it"
    assert out["second"]["step"] == "city" and out["city"]["base"] == "world" and out["city"]["hash"] == "#/city" and out["city"]["length"] == 2, \
        "the building goes back to the city by a replace, since no entry before is the city"
    assert out["third"]["step"] == "none", "the city has no layer"


@needs_node
def test_a_deep_link_to_an_overlay_closes_by_a_replace_and_the_route_parts_are_pure(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}/card/7") + r"""
app.start();
await settle();
const opened = { base: app.state().base, overlay: app.state().overlay };
const step = app.onKey({ key: "Escape", preventDefault() {} });
await settle();
const P = START.slice(4, 16);
console.log(JSON.stringify({ opened, step, hash: win.location.hash, length: entries.length, P,
  layers: {
    city: routeLayers(routes.parse("#/city")), building: routeLayers(routes.parse(`#/p/${P}`)), team: routeLayers(routes.parse(`#/p/${P}/team`)),
    replay: routeLayers(routes.parse(`#/p/${P}/timelapse`)), audit: routeLayers(routes.parse(`#/p/${P}/audit`)), edit: routeLayers(routes.parse(`#/p/${P}/edit`)),
    inbox: routeLayers(routes.parse("#/inbox")),
  },
  states: {
    loading: serviceStateOf({ route: routes.parse("#/"), list: null, failure: null }).state,
    empty: serviceStateOf({ route: routes.parse("#/"), list: { loaded: true, value: { projects: [] }, error: null }, failure: null }).state,
    lost: serviceStateOf({ route: routes.parse("#/"), list: { loaded: true, value: ANSWERS.projects, error: null }, failure: { status: 0, word: "network", message: "m", next: null } }).state,
    loadingAgents: serviceStateOf({ route: routes.parse(`#/p/${P}`), list: { loaded: true, value: ANSWERS.projects, error: null }, failure: null, agents: false }).state,
    notListedAccepted: serviceStateOf({ route: routes.parse(`#/p/${P}`), list: { loaded: true, value: { projects: [{ id: P, config: { accepted: false } }] }, error: null }, failure: null, agents: true }),
  } }));
""")
    pid = out["P"]
    assert out["opened"] == {"base": "world", "overlay": "card"}
    assert out["step"]["step"] == "drawer" and out["hash"] == f"#/p/{pid}" and out["length"] == 1, "no entry before: the close replaces the route"
    layers = out["layers"]
    assert layers["city"] == [] and layers["building"] == [{"kind": "building", "parent": "#/city"}]
    assert layers["team"][1] == {"kind": "team", "parent": f"#/p/{pid}"} and layers["replay"][1]["kind"] == "replay"
    assert layers["audit"][1]["kind"] == "audit" and layers["edit"][1] == {"kind": "edit", "parent": f"#/p/{pid}", "changed": False}
    assert layers["inbox"] == [{"kind": "drawer", "parent": "#/city"}], "the inbox over the city closes to the city"
    assert out["states"]["loading"] == "loading" and out["states"]["empty"] == "empty" and out["states"]["lost"] == "unreachable"
    assert out["states"]["loadingAgents"] == "loading"
    assert out["states"]["notListedAccepted"] == {"state": "not-accepted", "command": None, "message": None}


@needs_node
def test_the_page_zooms_follows_and_escapes_the_follow_by_its_keys(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}") + r"""
const key = (k, extra = {}) => app.onCameraKey({ key: k, ...extra });
app.start();
await settle();
const plus = key("+");
const equals = key("=");
const typed = key("+", { target: { tagName: "INPUT" } });
const noDrawer = key("f");
app.go(routes.agentHash(START.slice(4), "planning"));
await settle();
const followed = key("f");
const esc = [];
for (let i = 0; i < 3; i++) { const step = app.onKey({ key: "Escape", preventDefault() {} }); await settle(); esc.push([step.step, app.state().base]); }
console.log(JSON.stringify({ plus, equals, typed, noDrawer, followed, esc }));
""")
    assert out["plus"] == {"zoom": 1} and out["equals"] == {"zoom": 1} and out["typed"] is None, "+ and = zoom in; a field keeps its keys"
    assert out["noDrawer"] is None and out["followed"] == {"follow": "planning"}, "F follows the agent whose drawer is open, and nothing with no drawer"
    assert out["esc"] == [["drawer", "world"], ["city", "world"], ["none", "world"]], "Escape: the drawer (its close ends the follow it started, SELECT-FOLLOW), then the city"
    assert "maximum-scale=1, user-scalable=no" in APP.read_text(encoding="utf-8"), "the page's viewport meta stops the browser's own zoom (decision 15)"


@needs_node
def test_a_drawer_opened_by_route_is_measured_once_its_draw_is_done_and_the_camera_frames_the_agent_left_of_it(tmp_path):
    """Review M3 on the world: the drawer's box is read only while computing the insets, so it must be read once the route's draw is done."""
    out = node(tmp_path, prelude(f"#/p/{PID}") + r"""
import { FakeNode } from "@FAKE@";
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, removeEventListener() {} });   // reduced motion: a move lands in its call
const frameQueue = [];
globalThis.requestAnimationFrame = (fn) => { frameQueue.push(fn); return frameQueue.length; };
globalThis.cancelAnimationFrame = () => {};
const pump = async (n = 12) => { for (let i = 0; i < n; i++) { for (const f of frameQueue.splice(0)) f(performance.now()); await new Promise((r) => setTimeout(r, 4)); } };
const boxes = { "wb-scr-top": { bottom: 56 }, "wb-scr-follow": { bottom: 116 }, "wb-scr-list": { right: 308 }, "wb-blk-rail": { left: 1362 }, "wb-scr-panel": { top: 700, bottom: 892, height: 192 } };
const asked = [];
FakeNode.prototype.getBoundingClientRect = function () {
  const cls = ((this.getAttribute && this.getAttribute("class")) || "").split(" ");
  const base = { left: 0, top: 0, right: 10, bottom: 10, width: 10, height: 10 };
  const none = { left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 };
  if (cls.includes("wb-scr-02-world")) return { left: 0, top: 0, right: 1440, bottom: 900, width: 1440, height: 900 };
  for (const [name, box] of Object.entries(boxes)) if (cls.includes(name)) return { ...base, ...box };
  const up = this.parent && this.parent.getAttribute ? (this.parent.getAttribute("class") || "").split(" ") : [];
  if (up.includes("wb-scr-overlay")) { asked.push(this.getAttribute("class")); return { ...base, left: 982 }; }
  return none;
};
app.start();
await settle(); await pump(30);
const cam = () => { const l = root.querySelector(".wb-scr-02-world").querySelector("[style*='--wb-cam-x']"); return l ? `${l.style.props["--wb-cam-x"]}|${l.style.props["--wb-cam-y"]}` : null; };
const before = asked.length;
const closed = cam();
app.go(routes.agentHash(START.slice(4), "planning"));
await settle(); await pump(30);
console.log(JSON.stringify({ before, after: asked.length, closed, opened: cam() }));
""")
    assert out["before"] == 0, "no drawer, no box of it read"
    assert out["after"] >= 1, "the drawer opened by route is measured once its draw is done, so the camera frames the agent left of it"
    assert out["opened"] != out["closed"], "and the camera moved to the agent"


@needs_node
def test_the_chrome_handlers_open_routes_and_keep_the_lists_memory(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}") + r"""
app.start();
await settle();
const tab = all(root, ".wb-scr-list [role=tab]").find((t) => t.textContent.startsWith("Places"));
tab.click();
await settle();
const afterTab = app.state().memory.tab;
const inbox = all(root, ".wb-scr-top button").find((b) => (b.attrs["aria-label"] || "").startsWith("Waiting for you"));
inbox.click();
await settle();
console.log(JSON.stringify({ afterTab, hash: win.location.hash, overlay: app.state().overlay, keptTab: app.state().memory.tab }));
""")
    assert out["afterTab"] == "places" and out["keptTab"] == "places", "the list's tab is kept in the shell's memory across routes"
    assert out["hash"] == f"#/p/{PID}/inbox" and out["overlay"] == "inbox", "the inbox icon opens the inbox over the building"


@needs_node
def test_the_rows_decision_count_opens_that_agents_oldest_decision_as_a_card(tmp_path):
    agents = fixture("agents")["agents"]
    area = next(a["name"] for a in agents if a["name"] != "planning")
    out = node(tmp_path, prelude(f"#/p/{PID}") + r"""
const AREA = """ + json.dumps(area) + r""";
// two decisions of the area agent, the newer with the lower id, and one of the reception's
ANSWERS.pending = { pending: [
  { id: 6, kind: "effect", title: "newer", created_at: "2026-10-02T09:00:00Z", agent: AREA, actions: ["approved", "rejected"] },
  { id: 7, kind: "effect", title: "older", created_at: "2026-10-01T09:00:00Z", agent: AREA, actions: ["approved", "rejected"] },
  { id: 1, kind: "plan", title: "reception's", created_at: "2026-09-30T09:00:00Z", agent: null, actions: ["approved", "rejected"] },
] };
app.start();
await settle();
const badges = all(root, ".wb-scr-list .wb-blk-ll-trail");
const row = badges.map((b) => b.parent).find((r) => (r.attrs["aria-label"] || "").toLowerCase().startsWith(AREA));
const badge = row.querySelector(".pui-badge");
(row.listeners.click || []).forEach((fn) => fn({ target: badge }));
await settle();
const card = win.location.hash;
console.log(JSON.stringify({ count: badge.textContent, card, overlay: app.state().overlay, P: START.slice(4) }));
""")
    assert out["count"] == "2"
    assert out["card"] == routes_card(out["P"], 7) and out["overlay"] == "card", \
        "the count on an agent's row opens the card of that agent's oldest open decision (FLOW-4 step 6), not its drawer (B6)"


def routes_card(project: str, decision: int) -> str:
    return f"#/p/{project}/card/{decision}"


@needs_node
def test_back_to_an_opener_goes_back_by_the_close_rule_so_the_browsers_back_never_reopens_it(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}") + r"""
// the Archive's and the source panel's reads, answered empty (the panels' own tests draw them)
for (const name of ["sources", "sourceVersions", "whatLeaves", "sourceConnections"]) api[name] = async () => (name === "sources" ? { sources: [], removed: [] } : {});
app.start();
await settle();
const P = START.slice(4);
const archive = routes.objectHash(P, "archive", "sources");
app.go(archive);
await settle();
app.go(routes.objectHash(P, "source", "guide"));
await settle();
const before = { index, length: entries.length };
app.close(archive);         // the source panel's "Back to Archive" (mount/places.js)
await settle();
const back = { hash: win.location.hash, index, length: entries.length };
console.log(JSON.stringify({ before, back, archive }));
""")
    assert out["back"] == {"hash": out["archive"], "index": out["before"]["index"] - 1, "length": out["before"]["length"]}, \
        "the entry before is the Archive: Back to Archive is the browser's Back, so its Back never reopens the source (B8)"


@needs_node
def test_a_frame_taken_away_takes_its_document_listeners_with_it(tmp_path):
    out = node(tmp_path, prelude("#/") + r"""
// every listener put on the document, with the signal it was given: a live one is one whose signal is not aborted
const added = [];
const put = document.addEventListener.bind(document);
document.addEventListener = (type, fn, options) => { added.push({ type, signal: options && options.signal }); return put(type, fn, options); };
const live = () => added.filter((a) => a.type === "click" && !(a.signal && a.signal.aborted)).length;
app.start();
await settle();
const P = START === "#/" ? ANSWERS.projects.projects[0].id : null;
const first = live();
const counts = [];
for (let i = 0; i < 4; i++) {
  app.go(routes.buildingHash(P));
  await settle();
  app.go(routes.controlHash(P, "costs"));    // the Costs tab's Dates field puts one more on the document
  await settle();
  app.go(routes.buildingHash(P));
  await settle();
  app.go(routes.cityHash());
  await settle();
  counts.push(live());
}
console.log(JSON.stringify({ first, counts, base: app.state().base }));
""")
    assert out["base"] == "world"
    assert out["counts"] == [out["first"]] * 4, \
        "going between the city, a building and its control room leaves no listener of a frame or a field that was taken away (B3)"


@needs_node
def test_the_city_shows_the_project_last_chosen_and_the_counters_are_empty_before_any(tmp_path):
    out = node(tmp_path, prelude("#/") + r"""
// a second accepted project, so the city holds the agents of more than the one chosen
const second = { ...structuredClone(ANSWERS.projects.projects[0]), id: "1".repeat(12), name: "second" };
ANSWERS.projects.projects.push(second);
const P = ANSWERS.projects.projects[0].id;
const figs = () => all(root, ".wb-scr-list .wb-blk-ll-counter").map((c) => [c.attrs["aria-label"], c.children[1].textContent]);
const look = () => { const list = app.state().chrome.list; return { chosen: list.chosen, counters: list.counters, figs: figs(),
  areas: Object.fromEntries(list.projects.map((p) => [p.id, (p.areas || []).length])) }; };
app.start();
await settle();
const fresh = look();
app.go(routes.buildingHash(P));
await settle();
const building = look();
app.go(routes.cityHash());
await settle();
const back = look();
console.log(JSON.stringify({ fresh, building, back, P, Q: second.id }));
""")
    P, Q = out["P"], out["Q"]
    fresh, building, back = out["fresh"], out["building"], out["back"]
    assert fresh["chosen"] is None and fresh["counters"] is None, "no project chosen yet in this page's life"
    assert [fig for _, fig in fresh["figs"]] == ["-", "-", "-"] and all(label.endswith("no project chosen") for label, _ in fresh["figs"]), \
        "before any project is chosen the counters are empty, never the loading '...' (decisions REQ-45)"
    assert fresh["areas"][P] > 0 and fresh["areas"][Q] > 0, "the city's agents reads of every accepted project reach the list's groups (F1)"
    assert building["chosen"] == P and all(isinstance(v, int) for v in building["counters"].values())
    assert back["chosen"] == P and back["counters"] == building["counters"], \
        "back on the city, the counters and the list's group show the project last chosen (F1)"
    assert [fig for _, fig in back["figs"]] == [str(building["counters"][k]) for k in ("rooms", "agents", "working")]


@needs_node
def test_the_lists_project_headers_are_an_accordion_and_a_row_picks_its_project_in_one_press(tmp_path):
    out = node(tmp_path, prelude("#/") + r"""
const second = { ...structuredClone(ANSWERS.projects.projects[0]), id: "1".repeat(12), name: "second" };
ANSWERS.projects.projects.push(second);
const P = ANSWERS.projects.projects[0].id;
const Q = second.id;
// the Control room route mounts the control room, whose reads the stand-in client does not hold: empty answers stand in for them
for (const name of ["skills", "connections", "importedSkills", "interpreterStatus", "chainHolding", "devices", "runs"]) api[name] = api[name] || (async () => ({}));
const sel = ".wb-scr-list ";
const headers = () => all(root, sel + ".wb-blk-ll-project");
const header = (id) => headers().find((n) => n.attrs["data-key"] === "project:" + id);
const open = () => headers().filter((n) => n.attrs["aria-expanded"] === "true").map((n) => n.attrs["data-key"]);
const out = {};
app.start();
await settle();
out.city = [app.state().chrome.list.group, open()];
// a header press opens its group and does nothing else: no route change, no project chosen
const hash0 = win.location.hash;
header(Q).click(); await settle();
out.openQ = [win.location.hash === hash0, app.state().chrome.list.chosen, app.state().chrome.list.group, open(), header(Q).attrs["aria-controls"] !== undefined,
  all(root, sel + ".wb-blk-ll-group").some((g) => g.attrs.id === header(Q).attrs["aria-controls"])];
header(P).click(); await settle();
out.openP = [win.location.hash === hash0, open()];
header(P).click(); await settle();
out.noneOpen = [open(), all(root, sel + ".wb-blk-ll-row").length];
// a row of another project's group picks that project and opens the agent's drawer, in one press
header(Q).click(); await settle();
all(root, sel + ".wb-blk-ll-row")[0].click(); await settle();
out.row = [win.location.hash.startsWith("#/p/" + Q + "/agent/"), app.state().chrome.list.chosen, open()];
// the shown project changing by the building route opens its group in place of the one open
header(P).click(); await settle();
out.pressed = open();
app.go(routes.buildingHash(P)); await settle();
out.switched = [app.state().chrome.list.chosen, open()];
app.go(routes.buildingHash(Q)); await settle();
out.switchedBack = open();
// a Places row of another project's group picks that project and opens the place's route
all(root, sel + "[role=tab]").find((t) => t.textContent.startsWith("Places")).click(); await settle();
header(P).click(); await settle();
const place = all(root, sel + ".wb-blk-ll-place").find((n) => n.textContent === "Control room");
place.click(); await settle();
out.place = [win.location.hash.startsWith("#/p/" + P + "/"), win.location.hash !== "#/p/" + P, app.state().chrome.list.chosen, open()];
// the search opens every group with a match, and the accordion comes back when it is cleared
const input = one(sel + "input");
input.value = "e"; input.listeners.input.forEach((fn) => fn({})); await settle();
out.search = [open().length, all(root, sel + ".wb-blk-ll-project").length];
input.value = ""; input.listeners.input.forEach((fn) => fn({})); await settle();
out.cleared = open();
console.log(JSON.stringify({ ...out, P, Q }));
""")
    P, Q = out["P"], out["Q"]
    assert out["city"] == [None, []], "on the city no project is shown, so no group is open"
    assert out["openQ"][:3] == [True, None, Q] and out["openQ"][3] == [f"project:{Q}"] and out["openQ"][4:] == [True, True], \
        "a header press opens its group, controls it, and changes neither the route nor the shown project (agents REQ-58)"
    assert out["openP"] == [True, [f"project:{P}"]], "opening a group closes the one open before"
    assert out["noneOpen"] == [[], 0], "the open group can be closed so that none is open"
    assert out["row"] == [True, Q, [f"project:{Q}"]], "an agent row of another group makes its project the shown one and opens the drawer, in one press"
    assert out["pressed"] == [f"project:{P}"], "a header press on the shown project's other group moves the open group only"
    assert out["switched"] == [P, [f"project:{P}"]], "the shown project changing opens its group in place of the open one"
    assert out["switchedBack"] == [f"project:{Q}"]
    assert out["place"][0] and out["place"][2:] == [P, [f"project:{P}"]], "a Places row of another group picks its project and opens its route in one press"
    assert out["search"][0] >= 1, "while the search is on every group with a match shows open"
    assert out["cleared"] == [f"project:{P}"], "the accordion returns when the search is cleared, with the group that was open"


@needs_node
def test_a_group_of_another_project_draws_its_live_rows_and_channels_and_a_search_reads_a_bounded_number(tmp_path):
    agent = next(a["name"] for a in fixture("agents")["agents"] if a["name"] != "planning")
    out = node(tmp_path, prelude(f"#/p/{PID}") + r"""
const AGENT = """ + json.dumps(agent) + r""";
const others = [];
for (let i = 0; i < 6; i++) {
  const clone = { ...structuredClone(ANSWERS.projects.projects[0]), id: String(i + 1).repeat(12), name: "extra " + i };
  ANSWERS.projects.projects.push(clone); others.push(clone.id);
}
const P = ANSWERS.projects.projects[0].id;
const Q = others[0];
// the reads of the list's rows the stand-in client lacks: the live state of the agent and a channel
api.agentStates = async (id) => { calls.push(["agentStates", id]); return { agents: [{ agent: AGENT, state: "working" }] }; };
api.platforms = async (id) => { calls.push(["platforms", id]); return { platforms: [{ platform: "telegram" }] }; };
const timers = [];
win.setTimeout = (fn, ms) => { timers.push([fn, ms]); return timers.length; };
win.clearTimeout = (id) => { if (timers[id - 1]) timers[id - 1] = [() => {}, -1]; };
const sel = ".wb-scr-list ";
const header = (id) => all(root, sel + ".wb-blk-ll-project").find((n) => n.attrs["data-key"] === "project:" + id);
const open = () => all(root, sel + ".wb-blk-ll-project").filter((n) => n.attrs["aria-expanded"] === "true").map((n) => n.attrs["data-key"]);
const readsOf = (name) => calls.filter((c) => c[0] === name && c[1] !== P).map((c) => c[1]);
app.start();
await settle();
header(Q).click(); await settle();
const out = {};
const row = all(root, sel + ".wb-blk-ll-row").find((r) => (r.attrs["aria-label"] || "").toLowerCase().startsWith(AGENT.toLowerCase()));
out.row = row ? row.attrs["aria-label"] : null;
all(root, sel + "[role=tab]").find((t) => t.textContent.startsWith("Places")).click(); await settle();
out.places = all(root, sel + ".wb-blk-ll-place").map((n) => n.textContent);
out.ids = [header(Q).attrs["aria-controls"], all(root, sel + ".wb-blk-ll-group").length];
all(root, sel + "[role=tab]").find((t) => t.textContent.startsWith("Rooms")).click(); await settle();
// a search typed fast: nothing is read for the other projects until it has rested, then at most four projects are
const input = one(sel + "input");
const before = calls.length;
// the agents reads of the other projects wait for the test to answer them, so the reads in flight can be counted
const waiting = [];
let flying = 0, peak = 0;
const answerAgents = api.agents;
api.agents = (id, ...rest) => {
  if (id === P || id === Q) return answerAgents(id, ...rest);
  calls.push(["agents", id]);
  flying += 1; peak = Math.max(peak, flying);
  return new Promise((resolve) => waiting.push(() => { flying -= 1; resolve(structuredClone(ANSWERS.agents)); }));
};
for (const text of ["extra 5"]) { input.value = text; input.listeners.input.forEach((fn) => fn({})); await settle(); }
out.during = calls.slice(before).filter((c) => c[0] === "agents" && c[1] !== P && c[1] !== Q).length;
for (const [fn, ms] of timers) if (ms === 300) fn();
await settle();
out.firstWave = [flying, waiting.length];
// each answered read lets the next project's start, until every project has been read once
for (let i = 0; i < 12 && waiting.length; i++) { waiting.shift()(); await settle(); }
const asked = readsOf("agents");
out.after = [new Set(asked).size, asked.length, peak];
out.last = open().includes("project:" + others[5]);
// a header press while the search is on changes nothing, and the header says it is disabled
const memoryBefore = app.state().chrome.list.group;
const target = all(root, sel + ".wb-blk-ll-project")[1];
out.disabled = target.attrs["aria-disabled"];
target.click(); await settle();
out.pressed = app.state().chrome.list.group === memoryBefore;
console.log(JSON.stringify({ ...out, Q }));
""")
    assert out["row"] and "working" in out["row"], f"a non-chosen project's open group draws the live state of its agents ({out['row']})"
    assert "Telegram" in out["places"], f"and its channel rows, as the shown project's group does ({out['places']})"
    assert out["ids"][0].split("-g-")[1] == out["Q"] and out["ids"][1] >= 1, "a group's id is keyed by its project's id"
    assert out["during"] == 0, "nothing is read for other projects while the search is being typed"
    assert out["firstWave"] == [0, 0], "the world's Footprint holds every accepted project's agents already, so the search asks for none (CW5a)"
    assert out["after"] == [6, 6, 0], "each other project was read once, by the world, and none is in flight"
    assert out["last"] is True, "a match in the last project of the list shows, though it was past the first four"
    assert out["disabled"] == "true" and out["pressed"] is True, "a header press while the search is on changes nothing (agents REQ-58)"


# --- the entry gate's mount ----------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_entry_gate_shows_the_services_command_for_the_system_and_keeps_a_token_of_the_right_shape(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import { mount, systemOf, commandOf, MALFORMED } from "@JS@/app/mount/entry.js";
import * as prefs from "@JS@/app/prefs.js";
const settle = async () => { for (let i = 0; i < 6; i++) await new Promise((r) => setTimeout(r, 0)); };
const answer = { token_file: "/home/demo/.local/state/openhora/token", commands: { macos: "pbcopy < /home/demo/token", linux: "cat /home/demo/token", powershell: "Get-Content t" } };
const kept = [];
let opened = 0;
const gate = mount({ layout: "desk", api: { tokenFile: async () => answer }, prefs, platform: "MacIntel", hints: { touchPoints: 0 },
  setToken: (t) => kept.push(t.length), onToken: () => { opened += 1; }, host: "127.0.0.1:8765" });
await settle();
const code = gate.el.querySelector(".wb-scr-01-cmd").textContent;
const input = gate.el.querySelector("input");
input.value = "short";
gate.el.querySelector(".wb-scr-01-go").click();
const refused = gate.el.textContent.includes(MALFORMED);
gate.el.querySelector("input").value = "  " + "k".repeat(48) + "  ";
gate.el.querySelector(".wb-scr-01-go").click();
const unknown = mount({ layout: "phone", api: { tokenFile: async () => answer }, prefs, platform: "Linux armv8l", hints: { userAgent: "Mozilla/5.0 (Android 14)" },
  setToken() {}, onToken() {}, error: "The token was not accepted." });
await settle();
const mode = gate.el.querySelector(".wb-scr-01-mode");
const before = mode.attrs["aria-label"];
mode.click();
console.log(JSON.stringify({ code, refused, kept, opened, meta: gate.el.querySelector(".wb-scr-01-meta").textContent,
  unknown: { code: unknown.el.querySelector(".wb-scr-01-cmd").textContent, error: unknown.el.textContent.includes("The token was not accepted.") },
  systems: [systemOf("Win32"), systemOf("MacIntel"), systemOf("MacIntel", { touchPoints: 5 }), systemOf("Linux x86_64"), systemOf("Linux", { userAgent: "Android" }), systemOf(7)],
  commands: [commandOf(answer, "windows"), commandOf(answer, null), commandOf({}, "linux")],
  modes: [before, mode.attrs["aria-label"], gate.el.querySelector(".wb-scr-01-mode").attrs["aria-label"]] }));
""")
    assert "pbcopy < /home/demo/token" in out["code"] and "macOS" in out["code"], "the service's own command for the browser's system, with its name"
    assert out["refused"] and out["kept"] == [48] and out["opened"] == 1, "text of the wrong shape is refused; a token is kept trimmed, then the shell is told"
    assert out["meta"] == "local service · 127.0.0.1:8765"
    assert out["unknown"]["error"] and "cat /home/demo/token" not in out["unknown"]["code"] and "Linux" not in out["unknown"]["code"], \
        "a system the gate cannot tell apart gets no command and no system name, never a guess"
    assert out["systems"] == ["windows", "macos", None, "linux", None, None]
    assert out["commands"] == ["Get-Content t", "", ""]
    assert out["modes"][0] != out["modes"][2], "the colour-mode button cycles the mode"


# --- the service serves the page -----------------------------------------------------------------------------------------------------------------


IMPORT = re.compile(r"""^\s*(?:import|export)\s[^;]*?\bfrom\s*["']([^"']+)["']|^\s*import\s*["']([^"']+)["']""", re.M)


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    from test_service import Standin, run_serve, service
    import standin_tree as st
    base = tmp_path_factory.mktemp("app-service")
    project = base / "alpha"
    project.mkdir()
    holder = run_serve(Standin(base / "data"), [str(project)], service.Server, interface_dir=str(INTERFACE))
    yield holder
    assert holder.finish() == 0


def test_the_service_serves_the_new_page_with_the_policy_and_every_module_it_imports(served):
    from test_service_office_page import POLICY, get
    for page in ("/", "/index.html"):
        status, headers, body = get(served, page)
        assert status == 200 and headers["content-security-policy"] == POLICY and headers["content-type"].startswith("text/html"), page
        assert body == APP.read_bytes(), f"{page} is the new page"
    assert get(served, "/app.html")[0] == 404, "the page was renamed at the switch: no second copy of it is served"
    seen, todo = set(), ["js/app/main.js"]
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        got_status, got_headers, got_body = get(served, "/" + path)
        if path.endswith(".json"):      # the mock world's fixtures (js/mocks/fixtures/), JSON modules imported `with { type: "json" }`
            assert got_status == 200 and got_headers["content-type"].startswith("application/json"), path
            continue
        assert got_status == 200 and got_headers["content-type"].startswith("text/javascript"), path
        for first, second in IMPORT.findall(got_body.decode("utf-8")):
            ref = first or second
            assert ref.startswith(("./", "../")), f"{path} imports {ref}"
            todo.append(posixpath.normpath(posixpath.join(posixpath.dirname(path), ref)))
    assert {"js/app/mount/index.js", "js/app/mount/entry.js", "js/screens/city_view-world.js", "js/api.js"} <= seen
    assert not any(path.startswith("demo/") for path in seen), "the page imports nothing of the demo, which the service never serves"


@needs_node
def test_the_watchers_clock_pulses_the_world(tmp_path):
    """The page has one clock, the watcher's: each of its timers, once run, tells the base that shows the time; a throwing view never stops the reads."""
    script = prelude(f"#/p/{PID}").replace("const app = createApp({ root, window: win, document: doc, api, token });", r"""
const pulses = [];
let boom = false;
const seen = [];
const stub = () => ({ el: document.createElement("div"), frame: null, update() {}, dispose() {}, pulse() { seen.push(calls.length); pulses.push(1); if (boom) throw new Error("boom"); } });
const logged = [];
console.error = (e) => { logged.push(String(e && e.message)); };
const docListeners = {};
doc.addEventListener = (type, fn) => { (docListeners[type] ||= []).push(fn); };
const timers = [];
win.setTimeout = (fn, ms) => { timers.push([fn, ms]); return timers.length; };
win.clearTimeout = (id) => { if (timers[id - 1]) timers[id - 1] = [() => {}, -1]; };
const app = createApp({ root, window: win, document: doc, api, token, mounts: { bases: { world: stub } } });
""") + r"""
app.start();
await settle();
const out = {};
const watcherTimers = () => timers.filter(([, ms]) => ms > 0 && ms !== 300);
const before = [pulses.length, timers.length];
const callsBefore = calls.length;
const pending = watcherTimers().at(-1);
out.armed = Boolean(pending);
pending[0]();
await settle();
out.fired = [pulses.length - before[0], timers.length - before[1]];
out.readBeforePulse = seen[0] > callsBefore;
// a tab that comes back is a tick of the clock too
for (const fn of docListeners.visibilitychange || []) fn({});
await settle();
out.visible = pulses.length - before[0];
// a view that throws is reported and the reads go on
boom = true;
const next = watcherTimers().at(-1);
const count = timers.length;
next[0]();
await settle();
out.thrown = [logged, timers.length > count, app.state().base];
console.log(JSON.stringify(out));
"""
    out = node(tmp_path, script)
    assert out["armed"] is True, "the watcher armed a timer"
    assert out["fired"][0] == 1, "a watcher's timer, once run, pulses the base once"
    assert out["readBeforePulse"] is True, "the watcher's function ran (its read was made) before the pulse (N3)"
    assert out["fired"][1] == 1, "the watcher's own timer is the only one set: the page keeps one clock and no timer of its own"
    assert out["visible"] >= 2, "the return of a hidden tab pulses once more"
    assert out["thrown"][0] == ["boom"] and out["thrown"][1] is True and out["thrown"][2] == "world", "a throwing pulse is reported to the console and never stops the page's reads"


# --- the guided tour over the real shell (TOUR-STEPS) ----------------------------------------------------------------------------------------

TOUR_SHELL = r"""
import * as tourPart from "@JS@/app/mount/tour.js";
import { FakeNode } from "@FAKE@";
// the world draws on animation frames over a measured box: the stand-in frames run by timer, and the world's box is 1440 by 900
const baseRect = FakeNode.prototype.getBoundingClientRect;
FakeNode.prototype.getBoundingClientRect = function () {
  if (((this.getAttribute && this.getAttribute("class")) || "").split(" ").includes("wb-scr-02-world")) return { left: 0, top: 0, right: 1440, bottom: 900, width: 1440, height: 900 };
  return baseRect ? baseRect.call(this) : { left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 };
};
const pump = async (n = 12) => { for (let i = 0; i < n; i++) { for (const f of (globalThis.frameQueue || []).splice(0)) f(performance.now()); await new Promise((r) => setTimeout(r, 4)); } };
const SOURCES = """ + json.dumps(fixture("sources")) + r""";
api.sources = async () => structuredClone(SOURCES);
app.start();
await settle();
const btn = (w) => all(root, "button").find((n) => n.textContent === w);
const bubble = () => all(root, ".wb-blk-tour-bubble")[0];
const words = () => (bubble() ? bubble().querySelector(".wb-blk-tour-text").textContent : null);
const next = async () => { btn("Next").click(); await settle(); };
"""


@needs_node
def test_a_tour_walks_its_steps_on_the_computer_with_replace_only(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}") + TOUR_SHELL + r"""
const ended = [];
const steps = [{ text: "One.", target: "top.inbox" }, { text: "Two.", target: "archive.sources" }, { text: "Three.", target: "top.project" }];
const started = tourPart.startTour({ part: "sources", steps, onEnd: (p) => ended.push(p) });
await settle();
const seen = [{ text: words(), at: entries[index] }];
await next();
seen.push({ text: words(), at: entries[index] });
await next();
seen.push({ text: words(), at: entries[index] });
btn("Finish").click();
await settle();
console.log(JSON.stringify({ started, seen, end: entries[index], length: entries.length, ended, layers: routeLayers(routes.parse(entries[index]), "desk") }));
""")
    assert out["started"] is True
    assert out["seen"] == [{"text": "One.", "at": f"#/p/{PID}"}, {"text": "Two.", "at": f"#/p/{PID}/object/archive/sources"}, {"text": "Three.", "at": f"#/p/{PID}"}], \
        "each step opens its place and is lit once the page has drawn it"
    assert out["end"] == f"#/p/{PID}/guide" and out["length"] == 1 and out["ended"] == ["sources"], "the tour only replaces: the history holds one entry, and the end lands on the guide"


@needs_node
def test_a_list_step_keeps_the_phone_list_open_across_the_draw(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}", matches=True) + TOUR_SHELL + r"""
const steps = [{ text: "One.", target: "top.inbox" }, { text: "List.", target: "list.card" }, { text: "Three.", target: "top.inbox" }];
tourPart.startTour({ part: "agents", steps });
await settle();
const region = () => all(root, "section").find((n) => n.attrs["aria-label"] === "Agents and places");
const out = { one: [words(), Boolean(region())] };
await next();
out.two = [words(), Boolean(region())];
win.location.replace(entries[index]);          // a draw of the page under the step: the list stays open
await settle();
out.drawn = [words(), Boolean(region())];
await next();
out.three = [words(), Boolean(region())];
console.log(JSON.stringify(out));
""")
    assert out["one"] == ["One.", False], "the phone's list is shut until a step asks for it"
    assert out["two"] == ["List.", True] and out["drawn"] == ["List.", True], "the step opens it, and a draw of the page does not shut it"
    assert out["three"] == ["Three.", False], "the next step that needs no list closes it"


@needs_node
def test_the_context_gives_the_tour_its_hooks(tmp_path):
    for matches in (False, True):
        out = node(tmp_path, prelude(f"#/p/{PID}", matches=matches) + r"""
globalThis.frameQueue = [];
globalThis.requestAnimationFrame = (fn) => { frameQueue.push(fn); return frameQueue.length; };
globalThis.cancelAnimationFrame = () => {};
""" + TOUR_SHELL + r"""
const steps = [{ text: "Fig.", target: "world.figure" }, { text: "Rec.", target: "world.reception" }, { text: "Tab.", target: "drawer.tab-settings" }];
await pump();
tourPart.startTour({ part: "autonomous-mode", steps, agent: "design" });
await settle();
await pump();
const out = { one: [words(), entries[index]] };
await next();
await pump();
out.two = [words(), entries[index]];
await next();
await pump();
out.three = [words(), entries[index]];
console.log(JSON.stringify(out));
""")
        at = f"#/p/{PID}"
        assert out["one"] == ["Fig.", at] and out["two"] == ["Rec.", at], f"matches={matches}: showAgent and showRoom move the camera, and the step is lit"
        assert out["three"] == ["Tab.", f"{at}/agent/design"], f"matches={matches}: a drawer step opens the agent's drawer by replace, and its tab is lit"


# The page and its world with a camera that moves: frames and the clock are the test's, so a press lands at a chosen moment of a flight (CW6b review).
MOVING = r"""
import { FakeNode } from "@FAKE@";
let T = 1000;
performance.now = () => T;
globalThis.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
const frameQueue = [];
globalThis.requestAnimationFrame = (fn) => { frameQueue.push(fn); return frameQueue.length; };
globalThis.cancelAnimationFrame = () => {};
FakeNode.prototype.getBoundingClientRect = function () {
  const cls = ((this.getAttribute && this.getAttribute("class")) || "").split(" ");
  const box = cls.includes("wb-scr-02-world") ? { right: 1440, bottom: 900, width: 1440, height: 900 } : {};
  return { left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0, ...box };
};
const [A, B, C] = ["000000000000", "bbbbbbbbbbbb", "cccccccccccc"];
ANSWERS.projects.projects = [A, B, C].map((id, i) => ({ ...ANSWERS.projects.projects[0], id, name: `project ${i}` }));
// the conversation and `say`: with them the feed's panel says whether the person may write, which the route of the draw decides
api.threadsOpen = () => true;
api.conversation = async () => ({ messages: [] });
api.say = async () => ({ job: "j" });
const pass = async (ms) => { for (const end = T + ms; T < end;) { T += 16; for (const f of frameQueue.splice(0)) f(T); await new Promise((r) => setTimeout(r, 0)); } await settle(); };
const layer = () => root.querySelector(".wb-scr-02-world").querySelector("[style*='--wb-cam-x']");
/** where the camera stands and what is shown there */
const shown = () => ({ hash: win.location.hash, cam: [layer().style.props["--wb-cam-x"], layer().style.props["--wb-cam-y"]], drawer: app.state().overlay !== null,
  zoom: all(root, ".wb-scr-02-bld").map((n) => n.attrs["data-placed"]) });
const key = (k) => app.onCameraKey({ key: k, preventDefault() {} });
const agent = routes.agentHash(C, "planning");
app.start();
await settle(); await pass(2000);
"""


@needs_node
def test_a_click_after_the_whole_city_ended_a_flight_to_an_agent_is_not_lost(tmp_path):
    """G1: the drawer has not closed yet when the person clicks another building; the page goes there, not back to the city."""
    out = node(tmp_path, prelude("#/city") + MOVING + r"""
app.go(routes.buildingHash(A)); await pass(2500);
const straight = shown();
app.go("#/city"); await pass(2500);
const rows = [];
for (const after of [300, 600, 900]) {
  app.go(agent); await pass(150);
  key("0"); await pass(after);
  app.go(routes.buildingHash(A)); await pass(3000);
  rows.push({ after, ...shown() });
  app.go("#/city"); await pass(2500);
}
console.log(JSON.stringify({ straight, rows }));
""")
    for row in out["rows"]:
        after = row.pop("after")
        assert row == out["straight"], f"{after} ms after `0`, the click opens its building: {row}"


@needs_node
def test_the_whole_city_with_another_projects_drawer_open_stays_the_whole_city(tmp_path):
    """G2: the route the camera's focus writes while the world is drawn is not undone by the rest of the same draw."""
    out = node(tmp_path, prelude("#/city") + MOVING + r"""
const city = shown();
const rows = [];
for (const [how, wait] of [["0", 100], ["0", 2500], ["fit", 2500]]) {
  app.go(routes.buildingHash(A)); await pass(2500);
  app.go(agent); await pass(wait);
  if (how === "0") key("0"); else all(root, "button").find((b) => b.attrs["aria-label"] === "Fit the world").click();
  await pass(3000);
  rows.push({ how, wait, ...shown() });
  app.go("#/city"); await pass(2500);
}
console.log(JSON.stringify({ city, rows }));
""")
    for row in out["rows"]:
        assert row["hash"] == "#/city" and not row["drawer"], f"the whole city, with its route: {row}"


def test_two_closes_in_one_moment_ask_for_one_back_and_never_leave_the_page(tmp_path):
    out = node(tmp_path, prelude("#/city") + r"""
    const press = () => app.onKey({ key: "Escape", preventDefault() {} });
    app.start(); await settle();
    const out = {};
    const at = () => ({ hash: win.location.hash, left, backs });
    // the two ways the city says it: the zoom out passed the whole city, and the focus left the building
    app.go("#/p/000000000000"); await settle();
    app.close(); app.close("#/city"); await settle();
    out.twoWays = at(); backs = 0;
    app.go("#/p/000000000000"); await settle();
    press(); press(); await settle();
    out.twice = at(); backs = 0;
    app.go("#/p/000000000000"); await settle();
    press(); app.close(); await settle();
    out.escapeAndZoom = at(); backs = 0;
    // two layers open: both presses name the building, so the second finds itself there; the next one goes on
    app.go("#/p/000000000000"); await settle(); app.go("#/p/000000000000/agent/ada"); await settle();
    press(); press(); await settle();
    out.layers = at(); backs = 0;
    press(); await settle();
    out.after = at();
    console.log(JSON.stringify(out));
    """)
    for name in ("twoWays", "twice", "escapeAndZoom"):
        assert out[name] == {"hash": "#/city", "left": 0, "backs": 1}, name
    assert out["layers"] == {"hash": "#/p/000000000000", "left": 0, "backs": 1}
    assert out["after"] == {"hash": "#/city", "left": 0, "backs": 1}


def test_a_close_asked_while_a_back_is_on_its_way_waits_for_it_and_the_wait_ends(tmp_path):
    out = node(tmp_path, prelude("#/city") + r"""
    app.start(); await settle();
    const out = {};
    const A = "#/p/000000000000";
    // asked for another target: asked again once the Back has landed
    app.go(A); await settle(); app.go(A + "/agent/ada"); await settle();
    app.close(); app.close("#/city"); await settle();
    out.another = { hash: win.location.hash, left, backs };
    // a go after it is the newer ask: the Back still lands, as before, and the waiting close is gone
    app.go(A); await settle(); backs = 0;
    app.close(); app.close(); app.go(A + "/agent/ada"); await settle();
    out.go = { hash: win.location.hash, left, backs };
    // no event ever comes: a press in the wait asks nothing; when it ends, that press and every later one replace
    app.replace("#/city"); await settle(); app.go(A); await settle();
    stuck = true; backs = 0;
    app.close(); app.close(); out.waiting = backs;
    for (const t of waits) if (t.fn && t.ms === 1000) t.fn();
    stuck = false;
    app.close(); await settle();
    out.again = { hash: win.location.hash, left, backs };
    console.log(JSON.stringify(out));
    """)
    assert out["another"] == {"hash": "#/city", "left": 0, "backs": 2}
    assert out["go"] == {"hash": "#/city", "left": 0, "backs": 1}
    assert out["waiting"] == 1
    assert out["again"] == {"hash": "#/city", "left": 0, "backs": 1}


def test_a_close_on_the_pages_first_entry_replaces_it_whatever_the_trail_says(tmp_path):
    out = node(tmp_path, prelude("#/p/000000000000") + r"""
    app.start(); await settle();
    const A = "#/p/000000000000";
    app.replace(A + "/agent/ada"); app.replace(A); await settle();          // a replace keeps the entry the first one
    app.go(A + "/agent/ada"); await settle(); app.go("#/city"); await settle();
    // the browser's Back menu: two entries at once, so the app's trail takes it for a new route and claims a city behind
    index = 0; fire("popstate"); fire("hashchange"); await settle();
    const claimed = app.state().trail;
    app.close(); await settle();
    console.log(JSON.stringify({ claimed: claimed.entries[claimed.index - 1], hash: win.location.hash, left, backs }));
    """)
    assert out == {"claimed": "#/city", "hash": "#/city", "left": 0, "backs": 0}


def test_a_back_slower_than_the_wait_is_never_asked_twice_and_the_kept_close_is_done(tmp_path):
    out = node(tmp_path, prelude("#/city") + r"""
    app.start(); await settle();
    app.go("#/p/000000000000"); await settle();
    // a loaded machine: the Back asked at 0 ms lands at 1500 ms, after the one second the app waits for it
    slow = [];
    app.close(); await settle();                                              // 0 ms
    app.close(); await settle();                                              // 200 ms
    for (const t of waits) if (t.fn && t.ms === 1000) t.fn();                 // 1000 ms: the wait ends
    await settle();
    const kept = win.location.hash;
    app.close(); await settle();                                              // 1200 ms
    for (const land of slow.splice(0)) land();                                // 1500 ms
    await settle();
    const rest = { hash: win.location.hash, left, backs };
    // the Back has landed: the next close may go Back again
    slow = null;
    app.go("#/p/000000000000"); await settle(); app.close(); await settle();
    console.log(JSON.stringify({ kept, rest, next: { hash: win.location.hash, left, backs } }));
    """)
    assert out == {"kept": "#/city", "rest": {"hash": "#/city", "left": 0, "backs": 1}, "next": {"hash": "#/city", "left": 0, "backs": 2}}


@needs_node
def test_the_arrow_in_the_city_goes_to_the_project_after_the_one_the_bar_shows(tmp_path):
    out = node(tmp_path, prelude("#/city") + MOVING + r"""
app.go(routes.buildingHash(A)); await pass(2500);
app.go(routes.cityHash()); await pass(2500);
const before = { bar: app.state().memory.last };
all(root, ".wb-scr-top button").find((b) => b.attrs["aria-label"] === "Go to the next project").click();
await pass(2500);
console.log(JSON.stringify({ ...before, hash: win.location.hash, want: routes.buildingHash(B) }));
""")
    assert out["bar"] == "000000000000" and out["hash"] == out["want"], out


@needs_node
def test_the_arrow_with_one_project_left_does_nothing_on_it_and_opens_it_from_an_unknown_one(tmp_path):
    """No bar draws the arrow with one project: the button kept from when there were two stands for a press that raced the read."""
    out = node(tmp_path, prelude("#/city") + MOVING + r"""
app.go(routes.buildingHash(A)); await pass(2500);
const arrow = all(root, ".wb-scr-top button").find((b) => b.attrs["aria-label"] === "Go to the next project");
/* the watcher's timer: each run reads `/versions`; its first one only takes the baseline */
const tick = async () => { for (const t of waits.slice()) if (t.fn) { const fn = t.fn; t.fn = null; fn(); } await settle(); await pass(1000); };
await tick();
const [, ...gone] = ANSWERS.projects.projects.splice(0, ANSWERS.projects.projects.length, ANSWERS.projects.projects[0]);
for (const [i, p] of gone.entries()) ANSWERS.versions.versions[p.id] = { version: i + 1 };   // they moved: the list is read again
await tick(); await pass(2000);
/* the camera is moved by hand: choosing the project again would frame it again, and this press chooses nothing */
key("ArrowRight"); key("ArrowDown"); await pass(1500);
const alone = { drawn: all(root, ".wb-scr-top button").includes(arrow), hash: win.location.hash, cam: shown().cam };
arrow.click(); await pass(2500);
const still = { hash: win.location.hash, cam: shown().cam };
app.go("#/p/ffffffffffff"); await pass(2500);
arrow.click(); await pass(2500);
console.log(JSON.stringify({ alone, still, from: win.location.hash, only: routes.buildingHash(A) }));
""")
    assert not out["alone"]["drawn"], out
    assert out["still"] == {"hash": out["alone"]["hash"], "cam": out["alone"]["cam"]} and out["still"]["hash"] == out["only"], out
    assert out["from"] == out["only"], out


@needs_node
def test_the_project_already_shown_chosen_again_is_framed_again_and_a_refresh_moves_nothing(tmp_path):
    out = node(tmp_path, prelude("#/city") + MOVING + r"""
app.go(routes.buildingHash(A)); await pass(2500);
const framed = shown().cam;
key("ArrowRight"); key("ArrowRight"); key("ArrowDown"); await pass(1500);
const moved = shown().cam;
ANSWERS.projects.projects[0].name = "renamed"; await pass(3000);
const refreshed = shown().cam;
await app.switchTo(A); await pass(2500);
const again = shown();
/* with an agent's drawer open, choosing the project is choosing its building */
app.go(routes.agentHash(A, "planning")); await pass(2500);
await app.switchTo(A); await pass(2500);
console.log(JSON.stringify({ framed, moved, refreshed, again: again.cam, hash: again.hash, drawer: shown().hash, building: routes.buildingHash(A) }));
""")
    assert out["moved"] != out["framed"] and out["refreshed"] == out["moved"], f"a refresh leaves the camera: {out}"
    assert out["again"] == out["framed"] and out["hash"] == out["building"], out
    assert out["drawer"] == out["building"], out
