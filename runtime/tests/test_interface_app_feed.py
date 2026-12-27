"""Tests of the bottom panel's feed (package C-4 of the new interface): `interface/js/app/models/feed.js` and the feed part
`interface/js/app/mount/feed.js` (SCREEN-6), which owns the panel every base draws and its handlers.

The model is pure and is checked under Node: the panel's memory as the routes and the tabs move it, the Feed column while the service has no feed
read (G-15: the read-failed state, or the not-accepted band with the service's command, never an invented line, D-4), the panel on a phone, and the
route each kind of line opens. Then the shell runs under Node over the kit's fake document with a fake client that answers from the demo fixtures
(`interface/js/mocks/fixtures/`, the real operations' answers), the way `test_interface_app_shell.py` runs it: the handle opens and closes the panel, the
open panel reads the project's conversation for its Team column, the tabs open the team route and close it, and on a phone the Feed column stands in
the sheet. Every handler calls only the client functions its row of the plan's section 4 names. Names and ids come from the fixture files (rule 3b).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_feed.py
"""
from __future__ import annotations

import json

from test_interface_blocks import INTERFACE, needs_node, run_node

FIXTURES = INTERFACE / "js" / "mocks" / "fixtures"
READS = ("projects", "versions", "pending", "status", "agents", "costs", "conversation")


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


PROJECTS = fixture("projects")
PID = PROJECTS["projects"][0]["id"]
AGENTS = [a["name"] for a in fixture("agents")["agents"]]
MESSAGES = fixture("conversation")["messages"]

# The answers of the reads the service does not have yet (G-6, G-15, G-16, G-23, G-25), in the shapes their designs name
# (runtime/tests/fixtures/interface_gap_shapes.json), over the fixture's project and agents.
DAY = "2026-11-02"
A1, A2 = AGENTS[1], AGENTS[2]


def feed_line(at: str, kind: str, event: str, agent, id_: int, title, **more) -> dict:
    line = {"at": f"{DAY}T{at}:00.000Z", "kind": kind, "event": event, "agent": agent, "id": id_, "title": title, "decision_kind": None, "resolved_by": None,
            "resolving_agent": None, "step": None, "target": None, "receiver": None, "message_kind": None, "chain_id": None, "pending_id": None}
    line.update(more)
    return line


CLOCK = {"zone": "UTC", "approximate": False, "offset_minutes": 0, "now": f"{DAY}T12:00:00.000Z", "day": DAY, "day_start": f"{DAY}T00:00:00.000000Z", "day_end": f"{DAY}T23:59:59.999999Z"}
FEED_LINES = [
    feed_line("09:00", "request", "created", AGENTS[0], 7, "Add the pricing page"),
    feed_line("09:05", "task", "running", A1, 41, "Write the pricing copy"),
    feed_line("09:06", "doing-now", "step", A1, 1, None, step="writing", target="site/pricing.html"),
    feed_line("09:07", "doing-now", "step", A1, 2, None, step="writing", target="site/pricing.html"),
    feed_line("09:10", "message", "sent", A1, 5, "Which grid does the pricing page use?", receiver=A2, message_kind="question", chain_id=3),
    feed_line("09:20", "decision", "opened", A1, 41, "Post the pricing launch", decision_kind="effect", pending_id=52),
]
FEED_DAY = {"day": DAY, "lines": FEED_LINES, "cursor": None, "tail": None}
SUMMARY = {"schema": 1, "project": PID, "day": DAY, "reviews_approved": [{"review": 1, "task": 41, "decision": 52, "at": f"{DAY}T09:30:00.000Z"}],
           "delegated_total": 2, "delegated_lines": 2, "delegated_beyond": []}
SEARCH = {"days": [{"day": DAY, "lines": [FEED_LINES[1]]}, {"day": "2026-11-01", "lines": [{**FEED_LINES[0], "at": "2026-11-01T08:00:00.000Z"}]}], "cursor": None}
TIMELINE = {"schema": 1, "project": PID, "day": DAY, "opening": [{"agent": A1, "state": "idle", "room": "area:engineering", "since": f"{DAY}T00:00:00.000000Z"}],
            "entries": [{"id": 1, "agent": A1, "state": "working", "at": f"{DAY}T09:00:00.000Z", "step_kind": "writing", "step_target": "site/pricing.html",
                         "room": "area:engineering"},
                        {"id": 2, "agent": A1, "state": "idle", "at": f"{DAY}T10:00:00.000Z", "step_kind": None, "step_target": None, "room": "area:engineering"},
                        {"id": 3, "agent": A2, "state": "waiting", "at": f"{DAY}T10:30:00.000Z", "step_kind": None, "step_target": None, "room": "area:content"}],
            "next_after": None}
GAP_ANSWERS = {"clock": CLOCK, "feedDay": FEED_DAY, "activitySummary": SUMMARY, "feedSearch": SEARCH, "timeline": TIMELINE}


def prelude(start: str, *, matches: bool = False, failing: dict | None = None, say_fails: list | None = None, job_state: str = "done",
            job_error: dict | None = None) -> str:
    """The shell over a fake window, document and client. `failing` maps a read's name to [status, word, message, next]; `say_fails` makes `say`
    throw that refusal; `job_state` and `job_error` are what following the send's job ends with. `calls` records every client call."""
    answers = {name: fixture(name) for name in READS}
    answers.update(GAP_ANSWERS)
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
// a client function this kit does not answer is a route the fake service does not have: a 404 with no sentence of its own, noted in `missing`
const missing = [];
const known = { threadsOpen: () => true, onAuthFailure() {}, onWrite() {}, tokenFile: async () => ({ token_file: null, commands: {} }) };
const api = new Proxy(known, { get(target, key) {
  if (key in target || typeof key !== "string" || key === "then" || !/^[a-z]/.test(key)) return target[key];
  return async (...args) => { missing.push([key, ...args]); throw new ApiError(404, "not_found", ""); };
} });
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
  history: { back() { if (index > 0) { index -= 1; later(() => { fire("popstate"); fire("hashchange"); }); } } },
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
const writes = () => calls.filter((c) => !["projects", "versions", "pending", "status", "agents", "costs", "conversation", "pollJob", "clock", "feedDay", "activitySummary",
  "feedSearch", "timeline"].includes(c[0]));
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


def test_the_kits_answers_of_the_gap_reads_are_in_the_shapes_their_designs_name():
    from test_interface_mocks import SHAPES, check_shape
    for name, answer in GAP_ANSWERS.items():
        check_shape(answer, SHAPES[name]["answer"], name)


@needs_node
def test_the_feed_column_draws_the_days_lines_from_the_feed_read_newest_first_with_the_summary_line_last(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import * as f from "@JS@/app/models/feed.js";
const ok = (value) => ({ value, error: null, loaded: true });
const rail = [{ id: """ + json.dumps(A1) + r""", room: "r", area: "Engineering", state: "working" }, { id: """ + json.dumps(A2) + r""", room: "r", area: "Content", state: "idle" }];
const view = f.feedView({ state: "ready", read: ok(""" + json.dumps(FEED_DAY) + r"""), summary: ok(""" + json.dumps(SUMMARY) + r"""), clock: """ + json.dumps(CLOCK) + r""",
  agents: rail });
console.log(JSON.stringify({ view, older: f.feedView({ state: "ready", day: "2026-10-01", read: ok(""" + json.dumps(FEED_DAY) + r"""), clock: """ + json.dumps(CLOCK) + r""" }).feed }));
""")
    feed, refs = out["view"]["feed"], out["view"]["refs"]
    assert feed["state"] == "ready" and feed["heading"] == "Today" and feed["day"] == ""
    assert [d["label"] for d in feed["days"][:3]] == ["Today", "Yesterday", "2026-10-31"] and feed["days"][1]["value"] == "2026-11-01", \
        "the picker's days come from the runtime's clock: today is the read with no day"
    lines = feed["lines"]
    assert [(l["time"], l["kind"], l["text"]) for l in lines] == [
        ("09:20", "decision", "opened · effect · Post the pricing launch"),
        ("09:10", "message", "Which grid does the pricing page use?"),
        ("09:07", "doing", "writing site/pricing.html"),
        ("09:05", "task", "Write the pricing copy · running"),
        ("09:00", "request", "#7 Add the pricing page · created"),
        ("Today", "summary", "Decisions agents took today: 1 review approved, 2 decided under a delegation"),
    ], "newest first, every word from the read; two identical step lines in a row are one line"
    assert lines[2]["repeat"] == 2 and lines[0]["area"] == "Engineering" and lines[0]["state"] == "working"
    assert lines[1]["to"] == {"agent": A2, "id": A2, "state": "idle"} and lines[1]["word"] == "question"
    assert [refs[l["id"]] for l in lines] == [
        {"decision": 52, "task": 41, "day": DAY}, {"chain": 3, "day": DAY}, {"day": DAY}, {"task": 41, "day": DAY}, {"request": 7, "day": DAY}, {"day": DAY}]
    assert out["older"]["older"] is True and out["older"]["heading"] == "2026-10-01" and out["older"]["days"][-1] == {"value": "2026-10-01", "label": "2026-10-01"}


@needs_node
def test_a_line_names_the_planning_agent_the_reception_and_keeps_its_id(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import * as f from "@JS@/app/models/feed.js";
const agents = new Map([["planning", { id: "planning", area: "Reception", state: "idle" }]]);
const context = { offset: 0, agents, day: """ + json.dumps(DAY) + r""" };
console.log(JSON.stringify({
  from: f.lineOf(""" + json.dumps(feed_line("09:00", "request", "created", "planning", 7, "Add the pricing page")) + r""", context).line,
  to: f.lineOf(""" + json.dumps(feed_line("09:10", "message", "sent", A1, 5, "Sizes", receiver="planning", message_kind="notice", chain_id=3)) + r""", context).line,
  resolved: f.lineOf(""" + json.dumps(feed_line("09:20", "decision", "resolved", A1, 41, "pricing", decision_kind="question", resolving_agent="planning")) + r""", context).line,
}));
""")
    # agents REQ-85: the planning agent is shown as the Reception everywhere the page names it; its id still keys its route and its look
    assert out["from"]["agent"] == "Reception" and out["from"]["agentId"] == "planning"
    assert out["to"]["to"]["agent"] == "Reception" and out["to"]["to"]["id"] == "planning"
    assert out["resolved"]["text"] == "resolved by Reception · question · pricing"


@needs_node
def test_the_feed_column_draws_loading_a_missing_read_a_failed_read_the_band_and_a_search_by_day(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import * as f from "@JS@/app/models/feed.js";
const ok = (value) => ({ value, error: null, loaded: true });
const err = (status, word, message) => ({ value: undefined, error: { status, word, message, next: null }, loaded: true });
const read = ok(""" + json.dumps(FEED_DAY) + r""");
console.log(JSON.stringify({
  loading: f.feedModel({ state: "ready", read: null }), asked: f.feedModel({ state: "ready", read: { value: undefined, error: null, loaded: false } }),
  missing: f.feedModel({ state: "ready", read: err(404, "not_found", "") }), failed: f.feedModel({ state: "ready", read: err(500, "internal", "it broke") }),
  notAccepted: f.feedModel({ state: "not-accepted", command: "openhora accept-config", read: null }),
  noCommand: f.feedModel({ state: "not-accepted", command: null, read: err(412, "not_configured", "no") }),
  searching: f.feedModel({ state: "ready", read, search: "pricing", found: null }),
  found: f.feedModel({ state: "ready", read, search: "pricing", found: ok(""" + json.dumps(SEARCH) + r"""), clock: """ + json.dumps(CLOCK) + r""" }),
  none: f.feedModel({ state: "ready", read, search: "zzz", found: ok({ days: [], cursor: null }) }),
}));
""")
    assert out["loading"]["state"] == "loading" and out["asked"]["state"] == "loading"
    assert out["missing"]["state"] == "error" and out["missing"]["error"] == "This needs a newer openhora service.", \
        "a service without the feed read (404, no sentence of its own) draws the sentence of decision Q-1"
    assert out["failed"]["state"] == "error" and "error" not in out["failed"], "any other failure draws the block's own sentence"
    assert out["notAccepted"]["state"] == "ready" and out["notAccepted"]["notAccepted"] == {"command": "openhora accept-config"}
    assert out["noCommand"]["state"] == "error", "a band with no command to copy is not drawn"
    assert out["searching"]["state"] == "loading" and out["searching"]["search"] == "pricing", "the search's read not answered yet"
    groups = out["found"]["groups"]
    assert [(g["heading"], [l["text"] for l in g["lines"]]) for g in groups] == [
        ("Today", ["Write the pricing copy · running"]), ("Yesterday", ["#7 Add the pricing page · created"])], "results grouped by day, newest day first"
    assert len(out["found"]["lines"]) == 2
    assert out["none"]["state"] == "ready" and out["none"]["lines"] == [] and out["none"]["search"] == "zzz", "no match: the block's no-match state"


@needs_node
def test_the_panel_and_where_the_feed_column_stands(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import * as f from "@JS@/app/models/feed.js";
import * as routes from "@JS@/app/routes.js";
const P = """ + json.dumps(PID) + r""";
const team = { items: [], canSend: false };
const feed = f.feedModel({ state: "ready", read: null });
console.log(JSON.stringify({
  desk: f.panelOf({ memory: { ...f.START, view: "open" }, layout: "desk", feed, team }),
  phone: f.panelOf({ memory: { ...f.START, view: "open", tab: "team" }, layout: "phone", feed, team }),
  open: [["desk", `#/p/${P}`], ["desk", `#/p/${P}/team`], ["desk", `#/p/${P}/agent/x`], ["phone", `#/p/${P}`], ["phone", `#/p/${P}/agent/x`], ["phone", "#/"]]
    .map(([layout, hash]) => f.feedOpen({ ...f.START, view: "open" }, layout, routes.parse(hash))),
  closedOpen: f.feedOpen(f.START, "desk", routes.parse(`#/p/${P}`)),
  seen: [["desk", `#/p/${P}`, "open"], ["desk", `#/p/${P}`, "closed"], ["phone", `#/p/${P}`, "open"], ["phone", `#/p/${P}/team`, "closed"], ["desk", "#/", "open"],
    ["desk", `#/p/${P}/timelapse`, "open"]].map(([layout, hash, view]) => f.teamSeen({ ...f.START, view }, layout, routes.parse(hash))),
}));
""")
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
def test_the_handle_opens_the_panel_whose_feed_draws_the_days_lines_and_whose_team_reads_the_conversation(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}") + r"""
app.start();
await settle();
const screen = one(".wb-scr-03-screen");
const closed = { open: screen.cls().includes("is-panel-open"), conversation: named("conversation").length, card: one(".wb-blk-feed").cls(),
  marquee: text(".wb-blk-marquee") };
one(".wb-blk-feed-handle").click();
await settle();
const opened = { open: screen.cls().includes("is-panel-open"), card: one(".wb-blk-feed").cls(), feed: text(".wb-blk-feedcol"),
  conversation: named("conversation").map((c) => [c[1], c[2]]), rows: all(root, ".wb-blk-team-chat li").length, composer: Boolean(one(".wb-blk-tcomp-text")),
  lines: all(root, ".wb-blk-feedcol .wb-blk-feed-line").length };
const reads = { feedDay: named("feedDay").map((c) => c.slice(1)), clock: named("clock").length, summary: named("activitySummary").map((c) => c.slice(1)) };
const decision = all(root, ".wb-blk-feedcol .wb-blk-feed-line").find((b) => b.textContent.includes("Post the pricing launch"));
const before = entries.length;
decision.click();
const card = entries[before];    // the card's route was opened (the fake service has no such decision, so the card closes again)
console.log(JSON.stringify({ closed, opened, reads, card, cardHash: routes.cardHash(P, 52), P, writes: writes() }));
""")
    assert out["closed"]["open"] is False and out["closed"]["conversation"] == 0, "closed, the panel reads no conversation"
    assert "Post the pricing launch" in (out["closed"]["marquee"] or ""), "the closed line shows the newest line as its marquee"
    assert out["opened"]["open"] is True and "is-open" in out["opened"]["card"]
    assert out["opened"]["lines"] == 6 and "Write the pricing copy · running" in out["opened"]["feed"] and "Decisions agents took today" in out["opened"]["feed"]
    assert out["reads"] == {"feedDay": [[out["P"]]], "clock": 1, "summary": [[out["P"], DAY]]}, "each read once: today's feed, the clock and the day's summary"
    assert len(out["opened"]["conversation"]) == 1 and out["opened"]["conversation"][0][0] == out["P"], "the open panel's Team column reads its conversation once"
    assert out["opened"]["composer"], "the composer"
    assert out["card"] == out["cardHash"], "a decision line opens its card"
    assert out["writes"] == [], "opening, closing and opening a line send nothing"


@needs_node
def test_a_service_without_the_feed_read_draws_the_sentence_of_q1_and_try_again_reads_again(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}", failing={"feedDay": [404, "not_found", ""]}) + r"""
import { FEED_WORDS } from "@JS@/blocks/feed.js";
app.start();
await settle();
one(".wb-blk-feed-handle").click();
await settle();
const feed = text(".wb-blk-feedcol");
const before = named("feedDay").length;
all(root, ".wb-blk-feed-btn").find((b) => b.textContent === FEED_WORDS.tryAgain).click();
await settle();
console.log(JSON.stringify({ feed, again: named("feedDay").length > before, readFailed: FEED_WORDS.readFailed, writes: writes() }));
""")
    assert "This needs a newer openhora service." in out["feed"] and out["readFailed"] not in out["feed"]
    assert out["again"] and out["writes"] == []


@needs_node
def test_a_day_picked_reads_that_day_once_and_a_search_reads_its_words_once_the_typing_paused(tmp_path):
    out = node(tmp_path, prelude(f"#/p/{PID}") + r"""
import { SEARCH_PAUSE_MS } from "@JS@/app/mount/feed.js";
app.start();
await settle();
one(".wb-blk-feed-handle").click();
await settle();
const select = one(".wb-blk-feedcol .wb-blk-feed-day");
const options = all(select, "option").map((o) => o.textContent);
select.value = "2026-11-01";
(select.listeners.change || []).forEach((fn) => fn({}));
await settle();
app.drawNow();
await settle();
const picked = { feedDay: named("feedDay").map((c) => c.slice(1)), summary: named("activitySummary").map((c) => c.slice(1)), heading: text(".wb-blk-feedcol .wb-blk-group-label") };
const input = one(".wb-blk-feedcol input");
for (const typed of ["pr", "pric", "pricing"]) { input.value = typed; (input.listeners.input || []).forEach((fn) => fn({})); }
await new Promise((r) => setTimeout(r, SEARCH_PAUSE_MS + 50));
await settle();
const searched = { calls: named("feedSearch").map((c) => c.slice(1)), headings: all(root, ".wb-blk-feedcol .wb-blk-group-label").map((n) => n.textContent) };
app.drawNow();
await settle();
console.log(JSON.stringify({ options, picked, searched, again: named("feedSearch").length, writes: writes() }));
""")
    assert out["options"][:2] == ["Today", "Yesterday"]
    assert out["picked"]["feedDay"] == [[PID], [PID, {"day": "2026-11-01"}]] and out["picked"]["summary"] == [[PID, DAY], [PID, "2026-11-01"]]
    assert out["searched"]["calls"] == [[PID, "pricing"]], "one search for the words typed, once the typing paused"
    assert out["searched"]["headings"] == ["Today", "Yesterday"] and out["again"] == 1, "a draw again asks the search nothing more"
    assert out["writes"] == []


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


@needs_node
def test_today_is_the_day_the_runtime_said_and_not_one_worked_out_from_its_moment(tmp_path):
    got = node(tmp_path, r"""
const f = await import("@JS@/app/models/feed.js");
console.log(JSON.stringify(f.clockOf({ now: "2026-12-26T23:30:00Z", offset_minutes: 0, day: "2026-12-27" })));
""")
    assert got == {"today": "2026-12-27", "offset": 0}
