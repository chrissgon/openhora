"""Tests of SCREEN-3, the building view (interface/js/screens/building_view.js, its demo interface/demo/screen-building_view.js and its data, and its
section of interface/css/screens.css): the frame composed with the blocks as the boards s3-c and s3-p draw it, the building drawn as the backdrop (the
outside of the building painted by the art's code, the rooms' tabs, Bruno at the Marketing board with his label, the twin list), the six states on a
computer (loading, no area agent, not accepted, the service unreachable, the canvas not available, an unknown project: flows.md SCREEN-3 "States"), the
four views (the list of projects open, the next project, the spend popover open, the list on its Places tab) and the eight holiday frames, the controls
the boards wire on this screen, and the stylesheet section. Offline: Node and the shared fake document, and the files' text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_building_view.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

CSS = INTERFACE / "css" / "screens.css"
SCREEN = INTERFACE / "js" / "screens" / "building_view.js"

STATE_IDS = ["s3-c-loading", "s3-c-empty", "s3-c-not-accepted", "s3-c-unreachable", "s3-c-no-canvas", "s3-c-unknown"]
FRAME_IDS = ["s3-c", "s3-p", *STATE_IDS, "s3-c-projects", "s3-c-next", "s3-c-spend", "s3-c-places", "s3-c-christmas", "s3-c-halloween", "s3-c-carnival", "s3-c-junina",
             "s3-c-spring", "s3-c-summer", "s3-c-autumn", "s3-c-winter"]
CAPTIONS = {
    "s3-c": "1440 px, default", "s3-p": "390 px, default", "s3-c-loading": "1440 px, loading", "s3-c-empty": "1440 px, empty: no area agent",
    "s3-c-not-accepted": "1440 px, not accepted", "s3-c-unreachable": "1440 px, error: the service unreachable",
    "s3-c-no-canvas": "1440 px, error: canvas not available", "s3-c-unknown": "1440 px, unknown project", "s3-c-projects": "1440 px, the list of projects open",
    "s3-c-next": "1440 px, the next project (Harbor app)", "s3-c-spend": "1440 px, the spend popover open", "s3-c-places": "1440 px, the list on its Places tab",
    "s3-c-christmas": "1440 px · Christmas", "s3-c-halloween": "1440 px · Halloween", "s3-c-carnival": "1440 px · Carnival", "s3-c-junina": "1440 px · Festa Junina",
    "s3-c-spring": "1440 px · Spring", "s3-c-summer": "1440 px · Summer", "s3-c-autumn": "1440 px · Autumn", "s3-c-winter": "1440 px · Winter",
}
DRESS = {"s3-c-christmas": "christmas", "s3-c-halloween": "halloween", "s3-c-carnival": "carnival", "s3-c-junina": "june", "s3-c-spring": "spring",
         "s3-c-summer": "summer", "s3-c-autumn": "autumn", "s3-c-winter": "winter"}


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


# What one frame shows, read from its element: the parts of the chrome and the building.
READ = r"""
const words = (n) => (n ? n.textContent : null);
// the fake document splits a selector at its spaces: an element is found by its accessible name by hand
const named = (root, sel, label) => Array.from(root.querySelectorAll(sel)).find((n) => n.getAttribute("aria-label") === label) || null;
const attr = (n, a) => (n ? n.getAttribute(a) : null);
function read(el) {
  const world = el.querySelector(".wb-scr-03-world");
  const q = (s) => el.querySelector(s);
  const listbox = el.querySelector('[role="listbox"]');
  const spendPop = named(el, '[role="dialog"]', "Spend today by credential");
  const spendBtn = Array.from(el.querySelectorAll('[aria-haspopup="dialog"]')).find((b) => (b.getAttribute("aria-label") || "").startsWith("Spend"));
  const tabs = Array.from(el.querySelectorAll('[role="tab"]')).map((t) => [t.textContent, t.getAttribute("aria-selected")]);
  return {
    cls: el.getAttribute("class"),
    worldLayout: world ? world.getAttribute("data-layout") : null,
    worldLabel: attr(world, "aria-label"),
    dress: world ? attr(world.querySelector(".wb-scr-03-art"), "data-dress") : null,
    art: world ? world.querySelectorAll("canvas").length : 0,
    rooms: world ? Array.from(world.querySelectorAll("[data-room]")).map((t) => [t.getAttribute("data-room"), t.textContent, t.getAttribute("title")]) : [],
    figures: world ? Array.from(world.querySelectorAll("[data-agent]")).map((f) => [f.getAttribute("data-agent"), f.textContent]) : [],
    notes: world ? Array.from(world.querySelectorAll(".wb-scr-03-note")).map((n) => n.textContent) : [],
    twin: world ? Array.from(world.querySelectorAll("[aria-label]")).map((b) => b.getAttribute("aria-label")).filter((l) => /, (\d+ agents?|working|waiting|idle)/.test(l)) : [],
    projectsOpen: listbox ? attr(el.querySelector('[aria-haspopup="listbox"]'), "aria-expanded") : null,
    projects: listbox ? Array.from(listbox.querySelectorAll('[role="option"]')).map((o) => [o.textContent, o.getAttribute("aria-selected")]) : [],
    spendLabel: attr(spendBtn, "aria-label"), spendOpen: attr(spendBtn, "aria-expanded"), spendHidden: spendPop ? spendPop.hidden : null,
    spendText: words(spendPop),
    tabs,
    text: el.textContent,
    state: attr(el, "data-state"),
    band: (() => { const b = q(".wb-scr-03-band"); return b ? { hidden: b.hidden, text: b.textContent,
      buttons: Array.from(b.querySelectorAll("button")).map((n) => [n.textContent, n.getAttribute("aria-label")]), code: b.querySelector("code") ? b.querySelector("code").textContent : null } : null; })(),
    place: (() => { const s = q(".wb-scr-03-state"); return s ? { hidden: s.hidden, text: s.textContent, code: s.querySelectorAll("code").length,
      twin: Array.from(s.querySelectorAll("button")).map((n) => n.getAttribute("aria-label")), twinCls: s.querySelector("section") ? s.querySelector("section").getAttribute("class") : null } : null; })(),
    away: Array.from(el.children).filter((c) => c.classList.contains("wb-scr-03-away")).map((c) => c.getAttribute("class").split(" ")[0]),
    markers: world ? world.querySelectorAll(".wb-blk-wp-marker").length : 0,
    controls: Boolean(named(el, "button", "Zoom in")) && !Array.from(el.children).some((c) => c.classList.contains("wb-scr-03-away") && c.contains(named(el, "button", "Zoom in"))),
  };
}
"""


FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-building_view.js";
""" + READ + r"""
const drawn = frames({ backdrop: () => { throw new Error("the building view draws its own building"); } });
const out = {};
for (const [id, frame] of Object.entries(drawn)) out[id] = { caption: frame.caption, ...read(frame.el) };
console.log(JSON.stringify({ ids: Object.keys(drawn), out }));
"""


@needs_node
def test_frames_returns_every_registered_frame_with_the_boards_caption(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["ids"] == FRAME_IDS
    for frame_id, caption in CAPTIONS.items():
        assert out["out"][frame_id]["caption"] == caption, frame_id


@needs_node
def test_the_default_frame_composes_the_chrome_over_the_building(tmp_path):
    f = node(tmp_path, FRAMES)["out"]["s3-c"]
    assert "wb-scr-desk" in f["cls"] and "has-follow" in f["cls"] and "wb-scr-03-screen" in f["cls"] and "is-panel-open" not in f["cls"]
    text = f["text"]
    for words in ("openhora", "Northwind site", "$2.41 today", "#12", "Add the pricing page", "2 of 5 steps done", "now in Engineering", "Back to the city",
                  "Waiting for you", "writing site/pricing.html", "waiting for a reply", "Harbor app", "Atlas docs", "needs you in Northwind site: effect",
                  "Close", "Answer", "Feed", "Team", "Replay", "3 new"):
        assert words in text, words
    assert f["spendLabel"] == "Spend today $2.41; main-key at 47%" and f["spendOpen"] == "false" and f["spendHidden"] is True
    assert f["projectsOpen"] == "false"
    assert ["Rooms", "true"] in f["tabs"] and ["Places", "false"] in f["tabs"]
    # the building: the default picture, the break room's and Marketing's tabs, Bruno at the board with his label, the twin list naming every room and figure
    assert f["worldLayout"] == "desk" and f["worldLabel"] == "Northwind site, the building" and f["dress"] == "plain" and f["art"] >= 2
    assert f["rooms"] == [["marketing", "Marketing1", "Open the Marketing board"], ["break-room", "Break room0", None]]
    assert len(f["figures"]) == 1 and f["figures"][0][0] == "bruno" and "Bruno" in f["figures"][0][1] and "waiting for you" in f["figures"][0][1]
    assert f["notes"] == []
    assert "Marketing, 1 agent, a decision waits" in f["twin"] and "Bruno, waiting for you, in Marketing, 1 decision" in f["twin"]
    assert "Ada, working, in Engineering, 1 decision" in f["twin"] and "Break room, 0 agents" in f["twin"]


@needs_node
def test_the_phone_frame_is_the_shell_over_the_building_with_no_toast(tmp_path):
    f = node(tmp_path, FRAMES)["out"]["s3-p"]
    assert "wb-scr-phone" in f["cls"] and f["worldLayout"] == "phone" and f["dress"] == "plain"
    assert f["rooms"] == [["marketing", "Marketing1", "Open the Marketing board"], ["break-room", "Break room0", None]]
    assert [a for a, _ in f["figures"]] == ["bruno"]
    for words in ("Northwind site", "$2.41 today", "main-key", "47%", "#12", "Add the pricing page", "now in Engineering", "Feed", "3 new"):
        assert words in f["text"], words
    assert "needs you in" not in f["text"], "the phone board draws no toast"


@needs_node
def test_the_views_draw_what_their_boards_change(tmp_path):
    out = node(tmp_path, FRAMES)["out"]
    projects = out["s3-c-projects"]
    assert projects["projectsOpen"] == "true"
    assert projects["projects"] == [["Northwind site", "true"], ["Harbor app", "false"], ["Atlas docs", "false"]]
    assert "Add" in projects["text"] and "Leave" in projects["text"]
    spend = out["s3-c-spend"]
    assert spend["spendOpen"] == "true" and spend["spendHidden"] is False
    for words in ("Spend today", "main-key", "$1.87 of $4.00", "$1.87 recorded", "47%", "team-plan", "5 of 12 runs", "42%", "$0.04/min", "18k tok/min",
                  "2 running runs not counted live"):
        assert words in spend["spendText"], words
    places = out["s3-c-places"]
    assert ["Places", "true"] in places["tabs"] and ["Rooms", "false"] in places["tabs"]
    for words in ("Instructions", "Held files", "Routines", "Videos", "Reminders", "Reception board", "Engineering board", "Marketing board", "Design board",
                  "Archive", "Control room", "Telegram", "WhatsApp"):
        assert words in places["text"], words
    nxt = out["s3-c-next"]
    assert "has-follow" not in nxt["cls"], "Harbor app tracks no request: the follow bar is hidden and the list and rail move up"
    assert nxt["spendLabel"] == "Spend today $0.64; main-key at 47%" and "$0.64 today" in nxt["text"]
    for words in ("Harbor app", "writing app/signin.html", "needs you in Harbor app: review", "2 new"):
        assert words in nxt["text"], words
    assert "Add the pricing page" not in nxt["text"] and "Bruno" not in nxt["text"]
    assert nxt["worldLabel"] == "Harbor app, the building"
    assert nxt["rooms"] == [["marketing", "Marketing0", "Open the Marketing board"], ["break-room", "Break room0", None]] and nxt["figures"] == []
    assert "Clara, waiting for you, in Design, 1 decision" in nxt["twin"]


@needs_node
def test_each_holiday_frame_dresses_the_building_and_captions_what_the_art_lacks(tmp_path):
    out = node(tmp_path, FRAMES)["out"]
    names = {"s3-c-christmas": "Christmas", "s3-c-halloween": "Halloween", "s3-c-carnival": "Carnival", "s3-c-junina": "Festa Junina", "s3-c-spring": "Spring",
             "s3-c-summer": "Summer", "s3-c-autumn": "Autumn", "s3-c-winter": "Winter"}
    for frame_id, dress in DRESS.items():
        f = out[frame_id]
        assert f["dress"] == dress, frame_id
        assert f["rooms"] == out["s3-c"]["rooms"] and [a for a, _ in f["figures"]] == ["bruno"], frame_id
        assert len(f["notes"]) == 1 and f["notes"][0].startswith(f"The rooms' {names[frame_id]} dress and the figures' ") and f["notes"][0].endswith(
            ": not drawn in the building yet"), frame_id
        assert "needs you in Northwind site: effect" in f["text"] and "#12" in f["text"], frame_id


CONTROLS = r"""
import "@FAKE@";
import { createScreen, buildingBackdrop } from "@JS@/screens/building_view.js";
import { NORTHWIND, HARBOR } from "@DEMO@/screen-building_view-data.js";
import { agentLook } from "@DEMO@/screens-data.js";
""" + READ + r"""
const calls = [];
const paint = (dress) => { calls.push(["paint", dress]); return { w: 4, h: 4, data: new Uint8ClampedArray(64) }; };
const world = { onRoom: (id) => calls.push(["room", id]), onAgent: (id) => calls.push(["agent", id]), onFollow: (id) => calls.push(["follow", id]) };
const handlers = {
  top: { onSwap: () => calls.push(["swap"]), onChoose: (id) => calls.push(["choose", id]) },
  list: { onTab: (tab) => calls.push(["tab", tab]), onProject: (id) => calls.push(["project", id]), onToggleList: () => calls.push(["toggle"]) },
};
const screen = createScreen({ layout: "desk", backdrop: buildingBackdrop({ world: NORTHWIND.world, paint, handlers: world }), handlers, agentLook });
screen.set(NORTHWIND);
const el = screen.el;
const before = read(el);
// the switcher's name opens the list of projects, an option chooses, the swap button asks for the next project
el.querySelector('[aria-haspopup="listbox"]').click();
const opened = read(el).projectsOpen;
Array.from(el.querySelectorAll('[role="option"]'))[1].click();
named(el, "button", "Go to the next project").click();
// the spend button opens its popover
const spendBtn = Array.from(el.querySelectorAll('[aria-haspopup="dialog"]')).find((b) => (b.getAttribute("aria-label") || "").startsWith("Spend"));
spendBtn.click();
const spendOpen = read(el).spendOpen;
// the Places tab switches the list in place and tells the caller
Array.from(el.querySelectorAll('[role="tab"]')).find((t) => t.textContent === "Places").click();
const places = read(el);
// the world: Marketing's tab opens its board, the break room's opens nothing, Bruno's figure opens his drawer, its twin entry too
const worldEl = el.querySelector(".wb-scr-03-world");
worldEl.querySelector('[data-room="marketing"]').click();
worldEl.querySelector('[data-room="break-room"]').click();
worldEl.querySelector('[data-agent="bruno"]').click();
Array.from(worldEl.querySelectorAll("button")).find((b) => (b.getAttribute("aria-label") || "").startsWith("Ada,")).click();
// the caller draws the next project: the screen redraws the chrome and the building, and the follow bar leaves
screen.set(HARBOR);
const harbor = read(el);
// set again: the list's tab comes back to the model's, a popover asked for is drawn open
screen.set({ ...NORTHWIND, open: "spend" });
const again = read(el);
console.log(JSON.stringify({ calls, before, opened, spendOpen, places, harbor, again, frame: screen.frame !== null }));
"""


@needs_node
def test_the_screens_controls_do_what_the_boards_link_them_to(tmp_path):
    out = node(tmp_path, CONTROLS)
    calls = out["calls"]
    assert ["paint", None] in calls and out["frame"]
    assert out["opened"] == "true", "the project switcher opens the list of projects (s3-c-projects)"
    assert ["choose", "harbor-app"] in calls and ["swap"] in calls, "a project chosen or the next one is the caller's to draw (s3-c-next)"
    assert out["spendOpen"] == "true", "the spend button opens its popover (s3-c-spend)"
    assert ["tab", "places"] in calls and ["Places", "true"] in out["places"]["tabs"] and "Reception board" in out["places"]["text"], "the Places tab (s3-c-places)"
    assert ["room", "marketing"] in calls and ["room", "break-room"] not in calls, "Marketing's tab opens its board; the break room opens nothing"
    assert ["agent", "bruno"] in calls and ["agent", "ada"] in calls, "a figure and its twin entry open the agent's drawer"
    assert out["harbor"]["worldLabel"] == "Harbor app, the building" and out["harbor"]["figures"] == []
    assert "has-follow" not in out["harbor"]["cls"] and "has-follow" in out["before"]["cls"]
    assert ["Rooms", "true"] in out["again"]["tabs"] and out["again"]["spendOpen"] == "true" and out["again"]["worldLabel"] == "Northwind site, the building"


BACKDROP = r"""
import "@FAKE@";
import { buildingBackdrop } from "@JS@/screens/building_view.js";
import { NORTHWIND_WORLD } from "@DEMO@/screen-building_view-data.js";
const paint = () => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) });
const backdrop = buildingBackdrop({ world: NORTHWIND_WORLD, paint });
const a = backdrop("desk"), b = backdrop("desk"), p = backdrop("phone");
const at = (el, sel) => { const n = el.querySelector(sel); return [n.style.props["--wb-x"], n.style.props["--wb-y"]]; };
console.log(JSON.stringify({ fresh: a !== b, cls: [a.getAttribute("class"), p.getAttribute("class")],
  desk: { art: at(a, ".wb-scr-03-art"), marketing: at(a, '[data-room="marketing"]'), breakRoom: at(a, '[data-room="break-room"]'), bruno: at(a, '[data-agent="bruno"]') },
  phone: { marketing: at(p, '[data-room="marketing"]'), bruno: at(p, '[data-agent="bruno"]') } }));
"""


@needs_node
def test_the_building_is_a_backdrop_every_screen_can_take(tmp_path):
    out = node(tmp_path, BACKDROP)
    assert out["fresh"], "each call returns a new element"
    assert out["cls"] == ["wb-scr-03-world is-desk", "wb-scr-03-world is-phone"]
    # the boards' camera places the break room's tab at 386, 338 on the computer (s3-c); Marketing's tab and Bruno follow the ported art's geometry
    # (Marketing from art x 670 at 2 times), not the boards' mock-up rooms (s3-c draws them at 777 and 897 px); Marketing stands in the phone's column
    assert out["desk"]["breakRoom"] == ["386px", "338px"] and out["desk"]["art"] == ["-234px", "338px"]
    assert out["desk"]["marketing"] == ["1106px", "338px"] and out["desk"]["bruno"] == ["1110px", "410px"]
    assert out["phone"]["marketing"] == ["230px", "324px"] and 0 < int(out["phone"]["bruno"][0][:-2]) < 390


PERSIST = r"""
import "@FAKE@";
import { createBuildingWorld } from "@JS@/screens/building_view.js";
import { NORTHWIND_WORLD } from "@DEMO@/screen-building_view-data.js";
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
const paint = () => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) });
const w = createBuildingWorld({ layout: "desk", paint, clock: { raf, caf, now: () => T, reduced: () => false } });
const at = (n) => [n.style.props["--wb-x"], n.style.props["--wb-y"]];
const clone = (o) => JSON.parse(JSON.stringify(o));
w.set(NORTHWIND_WORLD);
const bruno = w.el.querySelector('[data-agent="bruno"]');
const pos = at(bruno);
const art = w.el.querySelector(".wb-scr-03-art");
const other = clone(NORTHWIND_WORLD);
other.figures.find((f) => f.id === "ada").state = "idle";
w.set(other);
const out = { same: w.el.querySelector('[data-agent="bruno"]') === bruno, samePos: JSON.stringify(at(bruno)) === JSON.stringify(pos), sameArt: w.el.querySelector(".wb-scr-03-art") === art };
const without = clone(NORTHWIND_WORLD);
without.figures = without.figures.filter((f) => f.id !== "bruno");
w.set(without);
out.removed = w.el.querySelector('[data-agent="bruno"]') === null;
// a typing Bruno changes frame while the head stays
const typing = clone(NORTHWIND_WORLD);
typing.figures.find((f) => f.id === "bruno").drawn.pose = "type";
const t = createBuildingWorld({ layout: "desk", paint, clock: { raf, caf, now: () => T, reduced: () => false } });
t.set(typing);
const fig = () => t.el.querySelector('[data-agent="bruno"]');
const canvasOf = () => Array.from(fig().children).find((c) => c.tagName === "CANVAS" || c.tagName === "canvas");
const head = () => Array.from(fig().children).find((c) => (c.getAttribute("class") || "").includes("wb-blk-wp-head")) || null;
const canvas0 = canvasOf(), head0 = head();
let changed = false;
for (let i = 0; i < 40; i++) { tick(16); if (canvasOf() !== canvas0) changed = true; }
out.canvasChanged = changed; out.headKept = head() === head0; out.hadHead = head0 !== null;
const before = canvasOf(), el0 = fig();
const next = clone(typing);
const nb = next.figures.find((f) => f.id === "bruno"); nb.state = nb.state === "idle" ? "working" : "idle";
t.set(next);
out.modelSameEl = fig() === el0; out.modelRedrawn = canvasOf() !== before;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_building_keeps_its_figure_elements_across_sets_and_a_typing_figure_changes_frame(tmp_path):
    out = node(tmp_path, PERSIST)
    assert out["same"] and out["samePos"], "a figure's element survives a change of another agent, at the same place"
    assert out["sameArt"], "the art element is kept while its dress, scale and camera stay"
    assert out["removed"], "a figure whose agent left leaves"
    assert out["canvasChanged"], "a typing figure paints another frame"
    assert out["hadHead"], "the fixture's figure has a head, so the kept-head check is not vacuous"
    assert out["headKept"], "the label and the bubble are kept, not rebuilt"
    assert out["modelSameEl"] and out["modelRedrawn"], "a kept figure whose model changes keeps its element and is drawn again"


def test_the_screen_module_composes_blocks_and_names_none_of_their_classes():
    text = SCREEN.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "wb-blk" not in text
    for block in ("../blocks/pixel-art.js", "../blocks/world-figure.js", "../blocks/world-labels.js", "../blocks/world-marks.js", "../blocks/world-twin.js", "./frame.js"):
        assert f'from "{block}"' in text, block
    assert "export function createScreen(" in text and "export function buildingBackdrop(" in text
    code = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    assert not re.search(r"querySelectorAll\([^)]*\)\s*\.(find|map|filter|forEach)", code), "a NodeList is wrapped in Array.from first"


def test_the_stylesheet_section_is_one_line_rules_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    section = text.split("/* --- SCREEN-03 Building view, the main screen --- */\n", 1)[1].split("/* --- SCREEN-04", 1)[0]
    assert section.endswith("\n\n\n")
    rules = [ln for ln in section.splitlines() if ln.strip()]
    assert rules, "the section holds the building's rules"
    for line in rules:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), line
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-03-" in selector, selector
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(", line), line
        assert ".wb-blk" not in line
    assert ".wb-scr-03-world " in section and ".wb-scr-03-note " in section


PHONE_CONTROLS = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-building_view.js";
const el = frames({ backdrop: () => { throw new Error("the building view draws its own building"); } })["s3-p"].el;
const byLabel = (word) => Array.from(el.querySelectorAll("[aria-label]")).find((n) => n.getAttribute("aria-label") === word) || null;
const q = (s) => el.querySelector(s);
const state = () => ({ name: q(".wb-blk-pname").textContent, spend: q(".wb-blk-pspend-btn").getAttribute("aria-label"),
  drawer: q(".wb-blk-pdrawer").hidden ? null : q(".wb-blk-pdrawer").textContent, follow: !q(".wb-blk-ptop").hidden,
  listButton: byLabel("Show the list").getAttribute("aria-expanded"), sheet: q(".wb-blk-psheet").getAttribute("aria-label"),
  world: q(".wb-scr-03-world").getAttribute("aria-label") });
const out = { first: state() };
byLabel("Show the list").click(); out.list = state();
out.noHandle = byLabel("Hide the list") === null;
byLabel("Show the list").click(); out.again = state();
q(".wb-blk-pspend-btn").click(); out.spend = { ...state(), body: q(".wb-blk-psheet-body").textContent };
q(".wb-blk-psheet-body [aria-label=Close]").click(); out.spendClosed = state();
// the next project: the shell names Harbor app and its spend, as the world, the rail and the feed do
byLabel("Go to the next project").click(); out.next = state();
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_phones_list_and_spend_buttons_open_the_drawer_and_the_meters(tmp_path):
    out = node(tmp_path, PHONE_CONTROLS)
    assert out["first"]["drawer"] is None and out["first"]["listButton"] == "false" and out["first"]["follow"]
    assert out["list"]["drawer"] is not None and "Ada" in out["list"]["drawer"] and out["list"]["listButton"] == "true", "List opens the drawer (FLOW-7)"
    assert not out["list"]["follow"], "the follow bar is put away while the drawer is open"
    assert "Back to the city" not in out["list"]["drawer"] and out["noHandle"], "the drawer spans the column with no handle and no way back (s26-p-list)"
    assert out["again"]["drawer"] is None and out["again"]["follow"], "the List button toggles the drawer, and the follow bar comes back"
    assert out["spend"]["sheet"] == "Spend today, half" and "main-key" in out["spend"]["body"], "the spend row opens every meter in the sheet"
    assert out["spendClosed"]["sheet"] == "Feed, one line"


@needs_node
def test_the_phones_next_project_draws_its_shell_too(tmp_path):
    nxt = node(tmp_path, PHONE_CONTROLS)["next"]
    assert nxt["world"] == "Harbor app, the building"
    assert nxt["name"] == "Harbor app", "the shell names the project drawn"
    assert nxt["spend"] == "Spend today $0.64; main-key at 47%. Show every meter", "Harbor app's spend, not Northwind site's"


# --- the building's states (flows.md SCREEN-3 "States"; world-layout REQ-14, EDGE-14, EDGE-22, EDGE-37) ---------------------------------------------

NOT_ACCEPTED = "The project's configuration is not accepted yet. Accept it in the terminal."
UNREACHABLE = "The service could not be reached. Is it still running?"
UNKNOWN = "The service has no such project."
NO_AREA_AGENT = "This project has no area agents in its configuration."
NO_CANVAS = "This browser cannot draw the office. Every agent is listed below."
ACCEPT = "openhora accept-config --project northwind-site"
STATE_CLASSES = ("wb-scr-03-dim", "wb-scr-03-banded")


@needs_node
def test_a_model_with_no_state_draws_as_before(tmp_path):
    out = node(tmp_path, FRAMES)["out"]
    for frame_id in ("s3-c", "s3-c-projects", "s3-c-next", "s3-c-spend", "s3-c-places", "s3-c-christmas"):
        f = out[frame_id]
        assert f["state"] == "ready" and f["away"] == [] and f["band"]["hidden"] and f["band"]["text"] == "" and f["place"]["hidden"], frame_id
        assert not any(c in f["cls"] for c in STATE_CLASSES), frame_id
        assert f["controls"], frame_id


@needs_node
def test_loading_draws_no_world_until_the_read_answers(tmp_path):
    f = node(tmp_path, FRAMES)["out"]["s3-c-loading"]
    assert f["state"] == "loading" and f["away"] == ["wb-scr-world"], "the world is taken away while the read is pending"
    assert f["band"]["hidden"] and f["place"]["hidden"] and not any(c in f["cls"] for c in STATE_CLASSES)
    assert "Loading the agents..." in f["text"] and f["controls"]


@needs_node
def test_empty_draws_the_rooms_alone_with_dashed_markers_and_the_sentence_and_no_command(tmp_path):
    f = node(tmp_path, FRAMES)["out"]["s3-c-empty"]
    assert f["state"] == "empty" and f["away"] == [] and f["band"]["hidden"]
    assert not f["place"]["hidden"] and f["place"]["text"] == NO_AREA_AGENT, "the sentence alone"
    assert f["place"]["code"] == 0 and f["place"]["twin"] == [], "no command, no control"
    assert f["markers"] == 3, "a dashed marker where each area room would stand"
    assert f["rooms"] == [["break-room", "Break room0", None]] and [a for a, _ in f["figures"]] == []
    for words in ("Reception, 1 agent", "Archive, 0 agents", "Control room, 0 agents", "Break room, 0 agents", "Reception, idle, in Reception"):
        assert words in f["twin"], words
    assert not any(label.startswith(("Engineering", "Marketing", "Design", "Ada", "Bruno", "Clara")) for label in f["twin"])


@needs_node
def test_not_accepted_dims_the_world_last_read_and_draws_the_band_with_the_command_and_copy(tmp_path):
    f = node(tmp_path, FRAMES)["out"]["s3-c-not-accepted"]
    assert f["state"] == "not-accepted" and "wb-scr-03-dim" in f["cls"] and "wb-scr-03-banded" in f["cls"]
    assert f["away"] == ["wb-scr-follow"], "the band stands in the follow bar's place; the world last read stays, dimmed"
    assert f["worldLabel"] == "Northwind site, the building" and f["art"] >= 2
    assert not f["band"]["hidden"] and f["band"]["text"].startswith(NOT_ACCEPTED) and f["band"]["code"] == ACCEPT
    assert f["band"]["buttons"] == [["Copy", "Copy: accept the configuration"]], "Copy alone: no accept control"
    assert not any("accept" in (text or "").lower() for text, _ in f["band"]["buttons"])
    assert f["place"]["hidden"]


@needs_node
def test_unreachable_draws_the_band_with_try_again_over_the_world_last_read(tmp_path):
    f = node(tmp_path, FRAMES)["out"]["s3-c-unreachable"]
    assert f["state"] == "unreachable" and "wb-scr-03-banded" in f["cls"] and "wb-scr-03-dim" not in f["cls"]
    assert f["away"] == ["wb-scr-follow"] and f["worldLabel"] == "Northwind site, the building" and [a for a, _ in f["figures"]] == ["bruno"]
    assert not f["band"]["hidden"] and f["band"]["text"] == UNREACHABLE + "Try again" and f["band"]["buttons"] == [["Try again", None]]
    assert f["place"]["hidden"]


@needs_node
def test_no_canvas_draws_the_line_and_the_twin_list_in_full(tmp_path):
    f = node(tmp_path, FRAMES)["out"]["s3-c-no-canvas"]
    assert f["state"] == "no-canvas" and f["away"] == ["wb-scr-world"] and f["band"]["hidden"]
    assert not f["place"]["hidden"] and f["place"]["text"].startswith(NO_CANVAS)
    assert "is-clipped" not in f["place"]["twinCls"], "the twin list is shown whole"
    for words in ("Reception, 1 agent", "Engineering, 1 agent, a decision waits", "Ada, working, in Engineering, 1 decision",
                  "Bruno, waiting for you, in Marketing, 1 decision", "Clara, idle, in Design", "Break room, 0 agents"):
        assert words in f["place"]["twin"], words


@needs_node
def test_unknown_project_draws_the_band_and_the_camera_controls_alone(tmp_path):
    f = node(tmp_path, FRAMES)["out"]["s3-c-unknown"]
    assert f["state"] == "unknown-project" and "wb-scr-03-banded" in f["cls"] and "wb-scr-03-dim" not in f["cls"]
    assert not f["band"]["hidden"] and f["band"]["text"] == UNKNOWN and f["band"]["buttons"] == []
    away = f["away"]
    assert away[:4] == ["wb-scr-world", "wb-scr-follow", "wb-scr-list", away[3]] and away[-1] == "wb-scr-panel" and len(away) == 6, away
    assert f["controls"], "the camera controls stay"
    assert f["place"]["hidden"]


STATE_CONTROLS = r"""
import "@FAKE@";
import { createScreen, buildingBackdrop } from "@JS@/screens/building_view.js";
import { NORTHWIND, ACCEPT_COMMAND } from "@DEMO@/screen-building_view-data.js";
import { agentLook } from "@DEMO@/screens-data.js";
""" + READ + r"""
const calls = [];
const paint = () => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) });
const handlers = {
  onRetry: () => calls.push(["retry"]),
  world: { onRoom: (id) => calls.push(["room", id]), onAgent: (id) => calls.push(["agent", id]) },
  copy: async (text) => { calls.push(["copy", text]); return true; }, later: () => 0,
};
const screen = createScreen({ layout: "desk", backdrop: buildingBackdrop({ world: NORTHWIND.world, paint }), handlers, agentLook });
const el = screen.el;
const band = () => el.querySelector(".wb-scr-03-band");
screen.set({ ...NORTHWIND, state: "unreachable" });
const retry = Array.from(band().querySelectorAll("button"))[0];
retry.click();
screen.set({ ...NORTHWIND, state: "unreachable" });
const kept = Array.from(band().querySelectorAll("button"))[0] === retry;
screen.set({ ...NORTHWIND, state: "not-accepted", command: ACCEPT_COMMAND });
Array.from(band().querySelectorAll("button"))[0].click();
await new Promise((r) => setTimeout(r, 0));
screen.set({ ...NORTHWIND, state: "no-canvas" });
const place = el.querySelector(".wb-scr-03-state");
Array.from(place.querySelectorAll("button")).find((b) => (b.getAttribute("aria-label") || "").startsWith("Bruno,")).click();
Array.from(place.querySelectorAll("button")).find((b) => (b.getAttribute("aria-label") || "").startsWith("Marketing,")).click();
screen.set({ ...NORTHWIND, state: "unknown-project" });
const unknown = read(el);
screen.set(NORTHWIND);
const back = read(el);
console.log(JSON.stringify({ calls, kept, unknown, back }));
"""


@needs_node
def test_the_states_controls_reach_the_handlers_and_ready_clears_every_state(tmp_path):
    out = node(tmp_path, STATE_CONTROLS)
    assert ["retry"] in out["calls"], "Try again asks the caller to read the service again"
    assert out["kept"], "a redraw with the same band keeps Try again, so the focus stays on it"
    assert ["copy", "openhora accept-config --project northwind-site"] in out["calls"], "Copy copies the service's command verbatim"
    assert ["agent", "bruno"] in out["calls"] and ["room", "marketing"] in out["calls"], "the twin list in full opens a drawer and a board"
    assert len(out["unknown"]["away"]) == 6
    back = out["back"]
    assert back["state"] == "ready" and back["away"] == [] and back["band"]["hidden"] and back["place"]["hidden"]
    assert not any(c in back["cls"] for c in STATE_CLASSES) and "has-follow" in back["cls"]
    assert back["worldLabel"] == "Northwind site, the building" and [a for a, _ in back["figures"]] == ["bruno"]


def test_the_states_classes_are_in_the_screens_namespace_and_have_their_rules():
    text = SCREEN.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8").split("/* --- SCREEN-03 Building view, the main screen --- */\n", 1)[1].split("/* --- SCREEN-04", 1)[0]
    added = set(re.findall(r'classList\.toggle\("(wb-[a-z0-9-]+)"', text))
    assert {"wb-scr-03-dim", "wb-scr-03-banded", "wb-scr-03-away"} <= added
    for cls in added:
        assert cls.startswith("wb-scr-03-"), cls
        assert f".{cls} " in css, f"no rule of the SCREEN-03 section reads {cls}"
    assert ".wb-scr-desk.wb-scr-03-dim > .wb-scr-world { opacity: 0.5; }" in css, "not accepted: the world last read dimmed by one class"
    assert ".wb-scr-desk.wb-scr-03-screen > .wb-scr-03-away { display: none; }" in css


@needs_node
def test_the_view_keeps_the_pictures_of_the_current_key_and_the_one_before_only(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import { createBuildingWorld } from "@JS@/screens/building_view.js";
import { NORTHWIND_WORLD } from "@DEMO@/screen-building_view-data.js";
let painted = 0;
const paint = () => { painted++; return { w: 4, h: 4, data: new Uint8ClampedArray(64) }; };
const w = createBuildingWorld({ layout: "desk", paint });
const at = (i) => { w.set({ ...JSON.parse(JSON.stringify(NORTHWIND_WORLD)), plan: { key: "k" + i } }); return painted; };
for (let i = 0; i < 10; i++) at(i);
const afterTen = painted;
at(8);
const back = painted;
at(0);
console.log(JSON.stringify({ afterTen, back, again: painted }));
""")
    assert out["afterTen"] == 10
    assert out["back"] == 10, "the key before the current one is kept"
    assert out["again"] == 11, "an older key was dropped, so it is painted again"
