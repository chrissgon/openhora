"""Tests of the bottom panel's feed (package C-4 of the new interface): `interface/js/app/models/feed.js` and the feed part
`interface/js/app/mount/feed.js` (SCREEN-6), which owns the panel every base draws and its handlers.

The model is pure and is checked under Node: the panel's memory as the routes and the tabs move it, the Feed column while the service has no feed
read (G-15: the read-failed state, or the not-accepted band with the service's command, never an invented line, D-4), the panel on a phone, and the
route each kind of line opens. Then the shell runs under Node over the kit's fake document with a fake client that answers from the demo fixtures
(`interface/demo/fixtures/`, the real operations' answers), the way `test_interface_app_shell.py` runs it: the handle opens and closes the panel, the
open panel reads the project's conversation for its Team column, the tabs open the team route and close it, and on a phone the Feed column stands in
the sheet. Every handler calls only the client functions its row of the plan's section 4 names. Names and ids come from the fixture files (rule 3b).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_feed.py
"""
from __future__ import annotations

import json

from test_interface_blocks import INTERFACE, needs_node, run_node

FIXTURES = INTERFACE / "demo" / "fixtures"
READS = ("projects", "versions", "pending", "status", "agents", "costs", "conversation")


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


PROJECTS = fixture("projects")
PID = PROJECTS["projects"][0]["id"]
AGENTS = [a["name"] for a in fixture("agents")["agents"]]
MESSAGES = fixture("conversation")["messages"]


def prelude(start: str, *, matches: bool = False, failing: dict | None = None, say_fails: list | None = None, job_state: str = "done",
            job_error: dict | None = None) -> str:
    """The shell over a fake window, document and client. `failing` maps a read's name to [status, word, message, next]; `say_fails` makes `say`
    throw that refusal; `job_state` and `job_error` are what following the send's job ends with. `calls` records every client call."""
    answers = {name: fixture(name) for name in READS}
    return r"""
import "@FAKE@";
import { createApp } from "@JS@/app/main.js";
import * as routes from "@JS@/app/routes.js";
const ANSWERS = """ + json.dumps(answers) + r""";
const JOB = """ + json.dumps(fixture("job")) + r""";
const FAILING = """ + json.dumps(failing or {}) + r""";
const SAY_FAILS = """ + json.dumps(say_fails) + r""";
const JOB_STATE = """ + json.dumps(job_state) + r""";
const JOB_ERROR = """ + json.dumps(job_error) + r""";
const START = """ + json.dumps(start) + r""";
class ApiError extends Error { constructor(status, word, message, next = null) { super(message); this.name = "ApiError"; this.status = status; this.word = word; this.next = next; } }
const calls = [];
const api = { onAuthFailure() {}, onWrite() {}, tokenFile: async () => ({ token_file: null, commands: {} }) };
for (const name of Object.keys(ANSWERS)) {
  api[name] = async (...args) => {
    calls.push([name, ...args]);
    const f = FAILING[name];
    if (f) throw new ApiError(...f);
    return structuredClone(ANSWERS[name]);
  };
}
api.say = async (project, text) => {
  calls.push(["say", project, text]);
  if (SAY_FAILS) throw new ApiError(...SAY_FAILS);
  return { ...JOB, op: "say", project, state: "running", result: null, error: null, ended_at: null };
};
api.pollJob = async (id) => {
  calls.push(["pollJob", id]);
  return { ...JOB, job: Number(id), op: "say", state: JOB_STATE, result: JOB_STATE === "done" ? JOB.result : null, error: JOB_ERROR };
};
const listeners = {};
const fire = (type, event) => (listeners[type] || []).slice().forEach((fn) => fn(event || {}));
const media = { matches: """ + json.dumps(matches) + r""", fns: [], addEventListener(type, fn) { this.fns.push(fn); }, removeEventListener() {} };
const entries = [START];
let index = 0;
const later = (fn) => Promise.resolve().then(fn);
const win = {
  location: {
    get hash() { return entries[index]; },
    set hash(v) { entries.splice(index + 1); entries.push(v); index += 1; later(() => fire("hashchange")); },
    host: "127.0.0.1:8765",
    replace(v) { entries[index] = v; later(() => fire("hashchange")); },
  },
  history: { back() { if (index > 0) { index -= 1; later(() => fire("hashchange")); } } },
  matchMedia: () => media,
  addEventListener(type, fn) { (listeners[type] ||= []).push(fn); }, removeEventListener() {},
  setTimeout: () => 0, clearTimeout() {},
};
const doc = { hidden: false, activeElement: null, addEventListener() {}, removeEventListener() {} };
const token = { getToken: () => "t".repeat(40), clearToken() {} };
const root = document.createElement("div");
const app = createApp({ root, window: win, document: doc, api, token });
const settle = async () => { for (let i = 0; i < 16; i++) await new Promise((r) => setTimeout(r, 0)); };
const all = (node, sel) => Array.from(node.querySelectorAll(sel));
const one = (sel) => root.querySelector(sel);
const text = (sel) => { const n = one(sel); return n ? n.textContent : null; };
const named = (name) => calls.filter((c) => c[0] === name);
const writes = () => calls.filter((c) => !["projects", "versions", "pending", "status", "agents", "costs", "conversation", "pollJob"].includes(c[0]));
const P = START.slice(4, 16);
"""


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body)


# --- the model, pure ------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_panels_memory_follows_the_team_route_and_the_tabs(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import * as f from "@JS@/app/models/feed.js";
import * as routes from "@JS@/app/routes.js";
const P = """ + json.dumps(PID) + r""";
const R = (h) => routes.parse(h);
const building = R(`#/p/${P}`), team = R(`#/p/${P}/team`), replay = R(`#/p/${P}/timelapse`), city = R("#/");
const open = { ...f.START, view: "open" };
console.log(JSON.stringify({
  start: f.START,
  enter: f.followRoute(f.START, null, "team"), enterLater: f.followRoute(f.START, "building", "team"),
  leave: f.followRoute({ ...f.START, view: "open", tab: "team" }, "team", "building"),
  leaveByFeed: f.followRoute({ ...f.START, view: "open", tab: "feed" }, "team", "building"),
  other: f.followRoute(open, "building", "agent"),
  feedOnTeam: f.chooseTab({ ...f.START, view: "open", tab: "team" }, "feed", team), feedOnReplay: f.chooseTab(f.START, "feed", replay),
  feedOnBuilding: f.chooseTab(f.START, "feed", building), teamOnBuilding: f.chooseTab(f.START, "team", building), teamOnCity: f.chooseTab(f.START, "team", city),
  teamOnTeam: f.chooseTab(open, "team", team), replayOnBuilding: f.chooseTab(open, "replay", building), replayOnCity: f.chooseTab(open, "replay", city),
  toggleClosed: f.toggleView(f.START, building), toggleOpen: f.toggleView(open, building), toggleOnTeam: f.toggleView({ ...open, tab: "team" }, team),
  teamHash: routes.teamHash(P), replayHash: routes.timelapseHash(P),
}));
""")
    assert out["start"] == {"view": "closed", "tab": "feed", "day": "", "search": ""}, "the page opens with the panel closed on its line, on Feed"
    assert out["enter"]["view"] == "open" and out["enter"]["tab"] == "team" and out["enterLater"] == out["enter"], \
        "the team route opens the panel on Team, on a deep link as from the building"
    assert out["leave"]["view"] == "closed" and out["leave"]["tab"] == "feed", "leaving the team route (Escape, Back) closes the Team tab"
    assert out["leaveByFeed"] == {"view": "open", "tab": "feed", "day": "", "search": ""}, "leaving it by the Feed tab keeps the panel open on Feed"
    assert out["other"] == {"view": "open", "tab": "feed", "day": "", "search": ""}, "any other move keeps the memory"
    assert out["feedOnTeam"] == {"memory": {"view": "open", "tab": "feed", "day": "", "search": ""}, "move": {"kind": "close"}}
    assert out["feedOnReplay"]["move"] == {"kind": "close"}, "Feed ends the replay"
    assert out["feedOnBuilding"]["move"] is None and out["feedOnBuilding"]["memory"]["view"] == "open"
    assert out["teamOnBuilding"]["move"] == {"kind": "go", "hash": out["teamHash"]} and out["teamOnBuilding"]["memory"]["tab"] == "team"
    assert out["teamOnCity"]["move"] is None and out["teamOnCity"]["memory"]["tab"] == "team", "the city has no team route: the memory alone moves"
    assert out["teamOnTeam"]["move"] is None
    assert out["replayOnBuilding"] == {"memory": {"view": "open", "tab": "feed", "day": "", "search": ""}, "move": {"kind": "go", "hash": out["replayHash"]}}
    assert out["replayOnCity"]["move"] is None
    assert out["toggleClosed"]["memory"]["view"] == "open" and out["toggleClosed"]["move"] is None
    assert out["toggleOpen"]["memory"]["view"] == "closed" and out["toggleOpen"]["move"] is None
    assert out["toggleOnTeam"]["move"] == {"kind": "close"}, "closing the panel on the team route closes the route too"


@needs_node
def test_the_feed_column_draws_its_missing_read_or_the_not_accepted_band_never_a_line(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import * as f from "@JS@/app/models/feed.js";
import * as routes from "@JS@/app/routes.js";
const P = """ + json.dumps(PID) + r""";
const team = { items: [], canSend: false };
const states = ["loading", "ready", "empty", "unreachable", "unknown-project"].map((state) => f.feedModel({ state, search: "a word" }));
console.log(JSON.stringify({
  states, notAccepted: f.feedModel({ state: "not-accepted", command: "openhora accept-config" }), noCommand: f.feedModel({ state: "not-accepted", command: null }),
  desk: f.panelOf({ memory: { ...f.START, view: "open" }, layout: "desk", feed: states[0], team }),
  phone: f.panelOf({ memory: { ...f.START, view: "open", tab: "team" }, layout: "phone", feed: states[0], team }),
  open: [["desk", `#/p/${P}`], ["desk", `#/p/${P}/team`], ["desk", `#/p/${P}/agent/x`], ["phone", `#/p/${P}`], ["phone", `#/p/${P}/agent/x`], ["phone", "#/"]]
    .map(([layout, hash]) => f.feedOpen({ ...f.START, view: "open" }, layout, routes.parse(hash))),
  closedOpen: f.feedOpen(f.START, "desk", routes.parse(`#/p/${P}`)),
  seen: [["desk", `#/p/${P}`, "open"], ["desk", `#/p/${P}`, "closed"], ["phone", `#/p/${P}`, "open"], ["phone", `#/p/${P}/team`, "closed"], ["desk", "#/", "open"],
    ["desk", `#/p/${P}/timelapse`, "open"]].map(([layout, hash, view]) => f.teamSeen({ ...f.START, view }, layout, routes.parse(hash))),
}));
""")
    for state in out["states"]:
        assert state == {"state": "error", "days": [], "day": "", "search": "a word", "lines": []}, \
            "no feed read yet (G-15): the read-failed state, no day and no line, the search kept"
    assert out["notAccepted"] == {"state": "ready", "days": [], "day": "", "search": "", "lines": [], "notAccepted": {"command": "openhora accept-config"}}
    assert out["noCommand"]["state"] == "error", "a band with no command to copy is not drawn"
    assert out["desk"]["view"] == "open" and out["phone"]["view"] == "closed" and out["phone"]["tab"] == "team", \
        "on a phone the panel is the sheet's closed line; the sheet holds the open column"
    assert out["open"] == [True, False, True, True, False, True], "the Feed column stands open by itself only where no route holds the panel or the sheet"
    assert out["closedOpen"] is False
    assert out["seen"] == [True, False, False, True, False, False], "the conversation is read only while the Team column is seen, in a project"


@needs_node
def test_each_kind_of_line_opens_its_route_and_a_line_naming_nothing_opens_none(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import * as f from "@JS@/app/models/feed.js";
import * as routes from "@JS@/app/routes.js";
import { LINE_TARGETS } from "@JS@/screens/activity_feed.js";
const P = """ + json.dumps(PID) + r""";
console.log(JSON.stringify({
  got: [f.lineHash(P, "decision", { decision: 52 }), f.lineHash(P, "task", { task: 41, request: 7 }), f.lineHash(P, "task", { request: 7 }),
    f.lineHash(P, "chain", { chain: 3 }), f.lineHash(P, "day-decisions", { day: "2026-11-27" })],
  want: [routes.cardHash(P, 52), routes.taskHash(P, 41), routes.requestHash(P, 7), routes.chainHash(P, 3), routes.dayHash(P, "2026-11-27")],
  none: [f.lineHash(P, "decision", {}), f.lineHash(P, "chain", { chain: null }), f.lineHash(P, "task", null), f.lineHash(P, "day-decisions", { day: "" })],
  targets: LINE_TARGETS,
}));
""")
    assert out["got"] == out["want"]
    assert out["none"] == [None, None, None, None]
    assert set(out["targets"].values()) <= {"task", "decision", "chain", "day-decisions"}, "every target the screen gives a line is one lineHash knows"


# --- the part, in the shell -----------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_handle_opens_the_panel_whose_feed_draws_its_missing_read_and_whose_team_reads_the_conversation(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}") + r"""
import { FEED_WORDS } from "@JS@/blocks/feed.js";
app.start();
await settle();
const screen = one(".wb-scr-03-screen");
const closed = { open: screen.cls().includes("is-panel-open"), conversation: named("conversation").length, card: one(".wb-blk-feed").cls() };
one(".wb-blk-feed-handle").click();
await settle();
const opened = { open: screen.cls().includes("is-panel-open"), card: one(".wb-blk-feed").cls(), feed: text(".wb-blk-feedcol"),
  conversation: named("conversation").map((c) => [c[1], c[2]]), rows: all(root, ".wb-blk-team-chat li").length, composer: Boolean(one(".wb-blk-tcomp-text")) };
const retried = calls.length;
all(root, ".wb-blk-feed-btn").find((b) => b.textContent === FEED_WORDS.tryAgain).click();
await settle();
const afterRetry = calls.length > retried;
one(".wb-blk-feed-handle").click();
await settle();
console.log(JSON.stringify({ closed, opened, afterRetry, back: { open: screen.cls().includes("is-panel-open") }, hash: win.location.hash, P, readFailed: FEED_WORDS.readFailed,
  writes: writes() }));
""")
    assert out["closed"]["open"] is False and out["closed"]["conversation"] == 0, "closed, the panel reads no conversation"
    assert out["opened"]["open"] is True and "is-open" in out["opened"]["card"]
    assert out["readFailed"] in out["opened"]["feed"], "the Feed column draws the block's read-failed state: the feed read is missing (G-15)"
    assert out["opened"]["conversation"] == [[out["P"], {"conversation": "project"}]], "the open panel's Team column reads the project's conversation (D-10)"
    assert out["opened"]["rows"] == len(MESSAGES) and out["opened"]["composer"], "one row per message of the conversation, and the composer"
    assert out["afterRetry"], "Try again reloads the reads"
    assert out["back"]["open"] is False and out["hash"] == f"#/p/{PID}", "the handle closes the panel again; no route moved"
    assert out["writes"] == [], "opening, closing and retrying send nothing"


@needs_node
def test_the_team_tab_opens_the_team_route_and_escape_or_the_feed_tab_closes_it(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}") + r"""
app.start();
await settle();
const screen = one(".wb-scr-03-screen");
const tab = (key) => all(root, ".wb-blk-feed-tab").find((t) => t.attrs["data-tab"] === key);
tab("team").click();
await settle();
const team = { hash: win.location.hash, overlay: app.state().overlay, open: screen.cls().includes("is-panel-open"), card: one(".wb-blk-feed").cls(),
  selected: tab("team").attrs["aria-selected"] };
const step = app.onKey({ key: "Escape", preventDefault() {} });
await settle();
const escaped = { hash: win.location.hash, overlay: app.state().overlay, open: screen.cls().includes("is-panel-open"), selected: tab("feed").attrs["aria-selected"],
  index };
tab("team").click();
await settle();
tab("feed").click();
await settle();
const byFeed = { hash: win.location.hash, open: screen.cls().includes("is-panel-open"), selected: tab("feed").attrs["aria-selected"], card: one(".wb-blk-feed").cls() };
console.log(JSON.stringify({ team, step, escaped, byFeed, teamHash: routes.teamHash(P), building: routes.buildingHash(P), writes: writes() }));
""")
    assert out["team"]["hash"] == out["teamHash"] and out["team"]["overlay"] == "team"
    assert out["team"]["open"] is True and "is-team-first" in out["team"]["card"] and out["team"]["selected"] == "true", "the panel stands open on Team"
    assert out["step"]["step"] == "drawer" and out["step"]["kind"] == "team"
    assert out["escaped"]["hash"] == out["building"] and out["escaped"]["overlay"] is None and out["escaped"]["open"] is False, \
        "Escape closes the Team tab and goes back to the building"
    assert out["escaped"]["selected"] == "true" and out["escaped"]["index"] == 0, "by Back: the entry before was the building"
    assert out["byFeed"]["hash"] == out["building"] and out["byFeed"]["open"] is True and out["byFeed"]["selected"] == "true", \
        "the Feed tab closes the team route and keeps the panel open on Feed"
    assert "is-team-first" not in out["byFeed"]["card"]
    assert out["writes"] == []


@needs_node
def test_a_project_not_accepted_draws_the_feeds_band_with_the_accept_command(tmp_path):
    refusal = [412, "not_configured", "The project's configuration is not accepted yet.", "openhora accept-config --project /home/demo/shop"]
    out = node(tmp_path, prelude(f"#/p/{PID}", failing={"status": refusal, "agents": refusal, "costs": refusal, "pending": refusal}) + r"""
import { FEED_WORDS } from "@JS@/blocks/feed.js";
app.start();
await settle();
one(".wb-blk-feed-handle").click();
await settle();
console.log(JSON.stringify({ feed: text(".wb-blk-feedcol"), command: text(".wb-blk-feed-cmd-code"), words: FEED_WORDS.notAccepted }));
""")
    assert out["words"] in out["feed"] and out["command"] == "openhora accept-config --project /home/demo/shop"


@needs_node
def test_on_a_phone_the_feed_column_stands_in_the_sheet_and_closing_the_sheet_closes_it(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}", matches=True) + r"""
app.start();
await settle();
const before = { base: app.state().base, column: Boolean(one(".wb-scr-06-pfeed")) };
one(".wb-blk-feed-handle").click();
await settle();
const sheet = one(".wb-blk-psheet");
const inSheet = () => { const body = sheet.querySelector(".wb-blk-psheet-body"); return !body.hidden && Boolean(body.querySelector(".wb-scr-06-pfeed")); };
const opened = { column: inSheet(), conversation: named("conversation").length };
app.go(routes.agentHash(P, "planning"));
await settle();
const underDrawer = inSheet();
app.close();
await settle();
const backAgain = inSheet();
(sheet.listeners.keydown || []).forEach((fn) => fn({ key: "Escape", stopPropagation() {}, preventDefault() {} }));
await settle();
app.drawNow();
await settle();
const ownClose = { column: inSheet(), hash: win.location.hash };
console.log(JSON.stringify({ before, opened, underDrawer, backAgain, ownClose, writes: writes() }));
""")
    assert out["before"] == {"base": "phone", "column": False}
    assert out["opened"]["column"] is True, "the handle puts the Feed column in the sheet"
    assert out["opened"]["conversation"] == 0, "the phone's Feed column has no Team column beside it: no conversation is read"
    assert out["underDrawer"] is False and out["backAgain"] is True, "a drawer content takes the sheet; closing it gives the sheet back to the feed"
    assert out["ownClose"] == {"column": False, "hash": f"#/p/{PID}"}, "the sheet closed by the person stays closed on the next draws"
    assert out["writes"] == []
