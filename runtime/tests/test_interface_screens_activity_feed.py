"""Tests of SCREEN-6 Activity feed, the bottom panel's Feed tab opened (interface/js/screens/activity_feed.js, its demo interface/demo/screen-activity_feed.js
and its section of interface/css/screens.css): the two frames of its boards (s6-c, the computer's frame with the bottom panel open at half on the Feed tab and
the Team column beside it; s6-p, the phone shell with its sheet at half holding the Feed column alone), the blocks each composes, the board's text, and that
the screen's controls do what the board says (each line opens what it names, the summary the day's decisions of FLOW-34; the tabs, the pill, the day picker
and the handle call their handlers). Offline: Node and the shared fake document, and the files' text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_activity_feed.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

SCREEN = INTERFACE / "js" / "screens" / "activity_feed.js"
CSS = INTERFACE / "css" / "screens.css"
HEADING = "/* --- SCREEN-06 Activity feed, the bottom panel's Feed tab opened --- */"

LINE_IDS = [f"l{n}" for n in range(1, 10)]
TARGETS = {"l1": "task", "l2": "decision", "l3": "chain", "l4": "chain", "l5": "chain", "l6": "chain", "l7": "task", "l8": "task", "l9": "day-decisions"}


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


FRAMES = r"""
import "@FAKE@";
import { frames, CAPTIONS } from "@DEMO@/screen-activity_feed.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); n.textContent = `world ${layout}`; return n; };
const drawn = frames({ backdrop });
const desk = drawn["s6-c"].el, phone = drawn["s6-p"].el;
const tabs = (root) => root.querySelectorAll(".wb-blk-feed-tabs [role=tab]").map((t) => [t.textContent, t.attrs["aria-selected"]]);
const lines = (root) => root.querySelectorAll("button[data-line]").map((b) => b.attrs["data-line"]);
const regions = (root) => root.querySelectorAll("[role=region]").map((r) => r.attrs["aria-label"]);
const sheet = phone.querySelector(".wb-blk-psheet");
const column = phone.querySelector(".wb-scr-06-pfeed");
console.log(JSON.stringify({
  ids: Object.keys(drawn), captions: Object.fromEntries(Object.entries(drawn).map(([k, v]) => [k, v.caption])), CAPTIONS,
  desk: {
    cls: desk.attrs.class, world: desk.querySelector(".ground").attrs.class, regions: regions(desk), tabs: tabs(desk), lines: lines(desk),
    names: desk.querySelectorAll("button[data-line]").map((b) => b.attrs["aria-label"]),
    pill: desk.querySelectorAll("button").filter((b) => (b.attrs["aria-label"] || "").endsWith("jump to the newest")).map((b) => b.textContent),
    days: desk.querySelectorAll("select option").map((o) => o.textContent), text: desk.textContent,
    handle: desk.querySelector(".wb-blk-feed-handle").attrs["aria-label"], overlayHidden: desk.querySelector(".wb-scr-overlay").hidden,
    toasts: desk.querySelectorAll("article").length,
  },
  phone: {
    cls: phone.attrs.class, sheet: sheet.attrs.class, sheetName: sheet.attrs["aria-label"], grip: sheet.querySelector("button").attrs["aria-label"],
    columnIn: sheet.contains(column), columnName: column.attrs["aria-label"] || null, regions: regions(column), tabs: tabs(column), lines: lines(column),
    twoRows: column.querySelectorAll("[role=region]").map((r) => r.attrs.class), linesIn: column.querySelector("[role=region]").querySelectorAll("button[data-line]").length,
    lineHidden: sheet.querySelector(".wb-blk-psheet-line").hidden, bodyHidden: sheet.querySelector(".wb-blk-psheet-body").hidden,
    pill: column.querySelectorAll("button").filter((b) => (b.attrs["aria-label"] || "").endsWith("jump to the newest")).map((b) => b.textContent),
    days: column.querySelectorAll("select option").map((o) => o.textContent), heading: column.querySelector("[role=heading]").textContent,
    search: column.querySelector("input").attrs.placeholder, text: phone.textContent, rowAgents: phone.querySelectorAll("[role=toolbar]").length,
  },
}));
"""


@needs_node
def test_the_demo_draws_both_frames_of_the_board_with_their_captions(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["ids"] == ["s6-c", "s6-p"]
    assert out["captions"] == {"s6-c": "1440 px, the bottom panel open at half", "s6-p": "390 px, the sheet at half"} == out["CAPTIONS"]


@needs_node
def test_the_computer_frame_opens_the_bottom_panel_on_the_feed_with_the_team_beside_it(tmp_path):
    desk = node(tmp_path, FRAMES)["desk"]
    assert "wb-scr-desk" in desk["cls"] and "is-panel-open" in desk["cls"] and "has-follow" in desk["cls"] and "wb-scr-06-desk" in desk["cls"]
    assert desk["world"] == "ground is-desk", "the world is the backdrop the page passes"
    for region in ("Follow bar", "Agents and places", "Decisions waiting", "Feed and Team", "Feed", "Team"):
        assert any(region == r or (r or "").startswith(region) for r in desk["regions"]), region
    assert desk["tabs"] == [["Feed", "true"], ["Team", "false"], ["Replay", "false"]], "the bottom panel's tabs, the Feed selected"
    assert desk["pill"] == ["3 new"]
    assert desk["days"] == ["Today", "Yesterday"]
    assert desk["lines"] == LINE_IDS, "the day's nine lines, newest first, the summary last"
    assert desk["names"][0] == "10:42, Ada, Engineering: writing site/pricing.html"
    assert desk["names"][2] == "10:38, Ada, Engineering → Clara, question: Which grid does the pricing page use?"
    assert desk["names"][8] == "Decisions agents took today: 2 reviews approved, 12 decided under a delegation"
    for words in ("opened · effect · Post the pricing launch on Telegram", "Pricing cards in three sizes", "Add the launch date to the pricing page",
                  "The pricing page is staged on the preview", "Write the pricing copy · done", "×3", "#12 Add the pricing page · created", "Today",
                  "add the Pro plan to the pricing page, and ask ", "for the cards in three sizes.", "10:05 · plan approved",
                  "10:12 · task done · Write the pricing copy", "keep the price list to one line per plan.", "queued",
                  "Add the pricing page", "2 of 5 steps done", "Northwind site", "Back to the city", "needs you in Northwind site"):
        assert words in desk["text"], words
    assert desk["handle"] == "Hide the feed"
    assert desk["overlayHidden"], "nothing opens over the world"
    assert desk["toasts"] == 1, "the one decision toast of the default chrome stands above the panel"


@needs_node
def test_the_phone_frame_holds_the_feed_column_alone_in_the_sheet_at_half(tmp_path):
    phone = node(tmp_path, FRAMES)["phone"]
    assert "wb-scr-phone" in phone["cls"] and "wb-scr-06-phone" in phone["cls"]
    assert "is-half" in phone["sheet"] and phone["sheetName"] == "Feed, half" and phone["grip"] == "Panel size, half"
    assert phone["columnIn"] and phone["columnName"] is None and phone["regions"] == ["Feed"], "the one region is the feed block's own column"
    assert phone["twoRows"] == ["wb-blk-feed-col wb-blk-feedcol"] and phone["linesIn"] == 9, \
        "the lines stand in the block's column, whose container query lays each line on two rows at the phone's width (R2-1)"
    assert phone["lineHidden"] and not phone["bodyHidden"], "at half the sheet shows the column, not its one line"
    assert phone["tabs"] == [["Feed", "true"], ["Team", "false"], ["Replay", "false"]]
    assert phone["pill"] == ["3 new"] and phone["days"] == ["Today", "Yesterday"] and phone["heading"] == "Today"
    assert phone["search"] == "Search the feed"
    assert phone["lines"] == LINE_IDS
    assert "Write to the team" not in phone["text"] and "keep the price list" not in phone["text"], "the phone's sheet shows the Feed alone"
    assert "needs you in Northwind site" not in phone["text"], "the board draws no toast on the phone"
    assert "Add the pricing page" in phone["text"] and "2 of 5 steps done" in phone["text"], "the follow bar stays under the spend row"
    assert phone["rowAgents"] >= 1, "the agents' row stays above the sheet"


CONTROLS = r"""
import "@FAKE@";
import { createDeskScreen, createPhoneScreen, createScreen, lineTarget, LINE_TARGETS } from "@JS@/screens/activity_feed.js";
import { MODEL } from "@DEMO@/screen-activity_feed.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const calls = [];
const handlers = {
  onOpen: (target, line) => calls.push(["open", target, line.id]),
  panel: {
    onOpenLine: (id) => calls.push(["line", id]), onTab: (tab) => calls.push(["tab", tab]), onJumpNew: () => calls.push(["jump"]),
    onHandle: () => calls.push(["handle"]), onDay: (day) => calls.push(["day", day]), onSearch: (text) => calls.push(["search", text]),
  },
};
const press = (root) => {
  for (const b of root.querySelectorAll("button[data-line]")) b.click();
  for (const t of root.querySelectorAll(".wb-blk-feed-tabs [role=tab]")) t.click();
  root.querySelectorAll("button").filter((b) => (b.attrs["aria-label"] || "").endsWith("jump to the newest"))[0].click();
  const day = root.querySelector("select");
  day.value = "yesterday";
  for (const fn of day.listeners.change) fn({});
  const input = root.querySelector("input");
  input.value = "pricing";
  for (const fn of input.listeners.input) fn({});
};
const desk = createDeskScreen({ backdrop, handlers });
desk.set(MODEL);
press(desk.el);
desk.el.querySelector(".wb-blk-feed-handle").click();
const deskCalls = calls.splice(0);
const phone = createPhoneScreen({ backdrop, handlers });
phone.set(MODEL);
press(phone.column.el);
const phoneCalls = calls.splice(0);
const picked = [createScreen({ layout: "desk", backdrop }).frame.el.attrs.class, createScreen({ layout: "phone", backdrop }).frame.el.attrs.class];
const states = {};
for (const [name, feed] of Object.entries({
  loading: { ...MODEL.feed, state: "loading", lines: [] }, error: { ...MODEL.feed, state: "error", lines: [] }, empty: { ...MODEL.feed, lines: [] },
  noMatch: { ...MODEL.feed, search: "grid", lines: [] }, older: { ...MODEL.feed, older: true, heading: "Mon 24 Nov", lines: MODEL.feed.lines.slice(6, 8) },
})) {
  phone.set({ ...MODEL, newCount: 0, feed });
  const body = phone.column.column.el.children[1];
  states[name] = { text: body.textContent, busy: body.attrs["aria-busy"] || null, lines: body.querySelectorAll("button[data-line]").length,
    pill: phone.column.el.querySelectorAll("button").filter((b) => (b.attrs["aria-label"] || "").endsWith("jump to the newest")).length };
}
console.log(JSON.stringify({ deskCalls, phoneCalls, picked, states, targets: LINE_TARGETS, summary: lineTarget(MODEL.feed.lines[8]) }));
"""


@needs_node
def test_the_controls_do_what_the_board_says(tmp_path):
    out = node(tmp_path, CONTROLS)
    opened = [c for c in out["deskCalls"] if c[0] == "open"]
    assert opened == [["open", TARGETS[i], i] for i in LINE_IDS], "each line opens what it names: detail, card, chain, the day's decisions"
    assert [c for c in out["deskCalls"] if c[0] == "line"] == [["line", i] for i in LINE_IDS], "the panel's own handler hears the line's id too"
    rest = [c for c in out["deskCalls"] if c[0] not in ("open", "line")]
    assert rest == [["tab", "feed"], ["tab", "team"], ["tab", "replay"], ["jump"], ["day", "yesterday"], ["search", "pricing"], ["handle"]]
    assert [c for c in out["phoneCalls"] if c[0] == "open"] == opened, "the phone's column opens the same targets"
    assert [c for c in out["phoneCalls"] if c[0] not in ("open", "line")] == rest[:-1]
    assert out["summary"] == "day-decisions", "FLOW-34 starts here: the summary opens the day's decisions"
    assert out["targets"] == {"doing": "task", "task": "task", "request": "task", "decision": "decision", "message": "chain", "summary": "day-decisions"}
    assert "wb-scr-desk" in out["picked"][0] and "wb-scr-phone" in out["picked"][1], "createScreen picks the frame by its layout"


@needs_node
def test_the_phone_column_draws_the_feed_states_in_its_one_column(tmp_path):
    states = node(tmp_path, CONTROLS)["states"]
    assert states["loading"]["text"] == "Loading the feed..." and states["loading"]["busy"] == "true"
    assert states["error"]["text"].startswith("The feed could not be read.") and states["error"]["busy"] is None
    assert states["empty"]["text"] == "Nothing happened on this day."
    assert states["noMatch"]["text"] == "No line matches."
    assert states["older"]["text"].startswith("Mon 24 Nov" + "Doing-now lines are kept for today and yesterday.") and states["older"]["lines"] == 2
    assert all(s["pill"] == 0 for s in states.values()), "no pill when nothing new arrived"


LINKS = r"""
import "@FAKE@";
import { frames, TEAM } from "@DEMO@/screen-activity_feed.js";
import { MESSAGES } from "@DEMO@/screen-team_channel.js";
const backdrop = () => document.createElement("div");
const desk = frames({ backdrop })["s6-c"].el;
const hrefs = (items) => items.flatMap((m) => [...(m.href ? [[m.text, m.href]] : []), ...(m.parts || []).filter((p) => typeof p === "object" && p.link).map((p) => [p.link, p.href])]);
const drawn = ["one plan", "10:05 · plan approved", "10:12 · task done · Write the pricing copy"]
  .map((words) => [words, (desk.querySelectorAll("a").filter((a) => a.textContent.includes(words))[0] || { attrs: {} }).attrs.href || null]);
console.log(JSON.stringify({ feed: hrefs(TEAM), team: hrefs(MESSAGES), drawn }));
"""


@needs_node
def test_the_team_column_links_the_plan_to_its_card_and_the_system_lines_to_the_chain(tmp_path):
    out = node(tmp_path, LINKS)
    want = [["one plan", "#/p/northwind-site/decision/40"], ["10:05 · plan approved", "#/p/northwind-site/chain/12"],
            ["10:12 · task done · Write the pricing copy", "#/p/northwind-site/chain/12"]]
    assert out["feed"] == want, "s6-c links the plan to the decision card (s5-c) and the two system lines to the chain (s9-c)"
    assert out["feed"] == out["team"], "the same channel links the same way on SCREEN-6 and SCREEN-7"
    assert out["drawn"] == want


BLOCK_COLUMN = r"""
import "@FAKE@";
import { createPhoneScreen } from "@JS@/screens/activity_feed.js";
import { MODEL } from "@DEMO@/screen-activity_feed.js";
const backdrop = () => document.createElement("div");
const said = [];
const phone = createPhoneScreen({ backdrop, handlers: { panel: { onRetry: () => said.push("retry"), onBackToToday: () => said.push("today"),
  onCopy: (command) => said.push(["copy", command]) } } });
const press = (words) => { const b = phone.column.el.querySelectorAll("button").filter((x) => x.textContent === words)[0]; if (b) b.click(); return Boolean(b); };
const error = { ...MODEL, feed: { ...MODEL.feed, state: "error", lines: [] } };
phone.set(error);
const alert = () => phone.el.querySelectorAll("[role=alert]")[0] || null;
const first = alert();
phone.set(error);
const kept = first !== null && first === alert();
const retry = press("Try again");
phone.set({ ...MODEL, feed: { ...MODEL.feed, day: MODEL.feed.days[1].value, lines: [] } });
const back = press("Back to today");
phone.set({ ...MODEL, feed: { ...MODEL.feed, filter: "waiting" } });
const filtered = phone.column.el.textContent;
phone.set({ ...MODEL, feed: { ...MODEL.feed, notAccepted: { command: "openhora accept --project northwind-site" } } });
const copied = press("Copy");
console.log(JSON.stringify({ kept, retry, back, copied, said, filtered: filtered.includes("waiting") }));
"""


@needs_node
def test_the_phone_column_is_the_blocks_own_with_every_state(tmp_path):
    out = node(tmp_path, BLOCK_COLUMN)
    assert out["kept"] and out["retry"], "the block's error state: one kept alert note, and Try again"
    assert out["back"] and out["copied"], "an empty earlier day has Back to today, and the not-accepted band its Copy"
    assert out["said"] == ["retry", "today", ["copy", "openhora accept --project northwind-site"]]
    assert out["filtered"], "the filter note names the state the side list's filter keeps"


# --- the module's text and its stylesheet section ----------------------------------------------------------------------------------


def test_the_screen_composes_the_blocks_and_names_none_of_their_classes():
    text = SCREEN.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "wb-blk" not in text
    for name in ('from "../blocks/feed.js"', 'from "./frame.js"'):
        assert name in text, name
    assert "createFeed(" not in text, "the bottom panel is the frame's: the screen gives it its data and never makes a second one"
    assert "createFeedColumn(" in text and "feedLine(" not in text, "the phone's column is the block's own, never a copy of its lines (R2-1, R2-2)"


def section() -> str:
    text = CSS.read_text(encoding="utf-8")
    start = text.index(HEADING) + len(HEADING) + 1
    end = text.index("/* --- SCREEN-07 ", start)
    return text[start:end]


def test_its_stylesheet_section_is_one_line_rules_in_its_namespace_with_tokens_only():
    body = section()
    assert body.endswith("\n\n\n") and body.strip(), "the section holds rules and ends with two blank lines"
    for line in (ln for ln in body.splitlines() if ln.strip()):
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-06-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(", line), f"a colour literal: {line!r}"
        assert ".wb-blk" not in line
        for colour in re.findall(r"(?:color|background-color|border[a-z-]*):\s*([^;]+);", line):
            assert "var(--" in colour or colour.strip() in ("transparent", "none", "0"), f"a colour that is not a token: {line!r}"


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-3) ------------------------------------------

HOSTED = r"""
import "@FAKE@";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/activity_feed.js";
import { MODEL, LINES } from "@DEMO@/screen-activity_feed.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const nested = (frame) => frame.el.querySelectorAll(".wb-scr-desk").length + frame.el.querySelectorAll(".wb-scr-phone").length;
const selected = (frame) => frame.panel.tabs.tabs.filter((t) => t.attrs["aria-selected"] === "true").map((t) => t.attrs["data-tab"]);
const decision = LINES.find((l) => l.kind === "decision");

// a computer: the host's own bottom panel, opened on its Feed tab; a line the host's panel hears is routed through openLine
const calls = [];
let s = null;
const desk = createDesktopFrame({ backdrop, agentLook, handlers: { panel: { onOpenLine: (id) => s.openLine(id) } } });
dressDesk(desk);
s = createScreen({ frame: desk, handlers: { onOpen: (target, line) => calls.push([target, line.id]), onClose: () => calls.push("close") } });
const before = desk.el.classList.contains("is-panel-open");
s.set(MODEL);
const placed = { same: s.frame === desk && s.el === desk.el, nested: nested(desk), open: desk.el.classList.contains("is-panel-open"), tab: selected(desk),
  lines: desk.panel.el.textContent.includes(LINES[0].text) };
s.openLine(decision.id);
const routed = calls.slice();
// another screen of the host opens the panel on Team: taking the feed away leaves it so
desk.panel.set({ ...CHROME.panel, view: "open", tab: "team" });
s.set(null);
const kept = { open: desk.el.classList.contains("is-panel-open"), tab: selected(desk) };
s.set(MODEL);
s.set(null);
const closed = { open: desk.el.classList.contains("is-panel-open"), tab: selected(desk), calls: calls.slice() };

// a phone: the Feed column in the host's sheet at half
const pcalls = [];
const phone = createPhoneFrame({ backdrop, agentLook });
dressPhone(phone);
const p = createScreen({ frame: phone, handlers: { onClose: () => pcalls.push("close") } });
const sheet = phone.shell.sheet;
const holding = () => (sheet.content() || { el: null }).el;
p.set(MODEL);
const pplaced = { same: p.frame === phone && p.el === phone.el, nested: nested(phone), holds: holding() === p.column.el, position: sheet.position(),
  calls: pcalls.slice() };
const other = document.createElement("section");
sheet.open({ el: other, name: "Other", kind: "panel" });
sheet.close();
const othersClose = pcalls.slice();
sheet.open({ el: other, name: "Other", kind: "panel" });
p.set(null);
const pkept = holding() === other;
p.set(MODEL);
const again = holding() === p.column.el;
sheet.close();
const byPerson = { calls: pcalls.slice(), empty: holding() === null };
p.set(MODEL);
p.set(null);
const quiet = { calls: pcalls.slice(), empty: holding() === null };
console.log(JSON.stringify({ before, placed, routed, kept, closed, pplaced, othersClose, pkept, again, byPerson, quiet, decision: decision.id }));
"""


@needs_node
def test_given_a_frame_the_feed_opens_the_frames_own_panel_or_stands_in_its_sheet(tmp_path):
    out = node(tmp_path, HOSTED)
    assert out["before"] is False
    assert out["placed"] == {"same": True, "nested": 0, "open": True, "tab": ["feed"], "lines": True}, "the host's panel, open on Feed, no frame of its own"
    assert out["routed"] == [["decision", out["decision"]]], "a line the host's panel hears is routed to what it opens"
    assert out["kept"] == {"open": True, "tab": ["team"]}, "taking the feed away leaves the panel another screen opened on Team"
    assert out["closed"]["open"] is False and out["closed"]["tab"] == ["feed"], "taking the feed away puts the panel back to its line"
    assert "close" not in out["closed"]["calls"], "on a computer the panel's handle is the host's: set(null) tells nothing"
    assert out["pplaced"] == {"same": True, "nested": 0, "holds": True, "position": "half", "calls": []}, "on the phone the column stands in the sheet at half"
    assert out["othersClose"] == [] and out["pkept"], "another screen's content in the sheet is never this screen's to close or take away"
    assert out["again"] and out["byPerson"] == {"calls": ["close"], "empty": True}, "the sheet going down with the column tells the caller once"
    assert out["quiet"] == {"calls": ["close"], "empty": True}, "set(null) takes the column away and tells nothing"
