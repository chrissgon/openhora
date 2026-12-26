"""Tests of SCREEN-3, the building view (interface/js/screens/building_view.js, its demo interface/demo/screen-building_view.js and its data, and its
section of interface/css/screens.css): the frame composed with the blocks as the boards s3-c and s3-p draw it, the building drawn as the backdrop (the
outside of the building painted by the art's code, the rooms' tabs, Bruno at the Marketing board with his label, the twin list), the six states on a
computer (loading, no area agent, not accepted, the service unreachable, the canvas not available, an unknown project: flows.md SCREEN-3 "States"), the
four views (the list of projects open, the next project, the spend popover open, the list on its Places tab) and the eight holiday frames, the controls
the boards wire on this screen, and the stylesheet section. Offline: Node and the shared fake document, and the files' text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_building_view.py
"""
from __future__ import annotations

import json
import re

from test_interface_app_world import ENTRY, reads
from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

CSS = INTERFACE / "css" / "screens.css"
SCREEN = INTERFACE / "js" / "screens" / "building_view.js"
INTERIOR = INTERFACE / "js" / "screens" / "building_view-interior.js"

STATE_IDS = ["s3-c-loading", "s3-c-empty", "s3-c-not-accepted", "s3-c-unreachable", "s3-c-no-canvas", "s3-c-unknown"]
FRAME_IDS = ["s3-c", "s3-p", *STATE_IDS[:3], "s3-c-not-accepted-drawer", *STATE_IDS[3:], "s3-c-projects", "s3-c-next", "s3-c-spend", "s3-c-places", "s3-c-christmas", "s3-c-halloween", "s3-c-carnival", "s3-c-junina",
             "s3-c-spring", "s3-c-summer", "s3-c-autumn", "s3-c-winter"]
CAPTIONS = {
    "s3-c": "1440 px, default", "s3-p": "390 px, default", "s3-c-loading": "1440 px, loading", "s3-c-empty": "1440 px, empty: no area agent",
    "s3-c-not-accepted": "1440 px, not accepted", "s3-c-not-accepted-drawer": "1440 px, not accepted with Ada's drawer open", "s3-c-unreachable": "1440 px, error: the service unreachable",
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
    terminal: (() => { const t = q(".wb-blk-toast-term"); return t ? { text: t.textContent, label: t.getAttribute("aria-label"), code: t.querySelector(".pui-theme") ? t.querySelector(".pui-theme").getAttribute("title") : null,
      buttons: Array.from(t.querySelectorAll("button")).map((n) => [n.textContent, n.getAttribute("aria-label")]), inStack: Boolean(t.parent && t.parent.getAttribute("class").includes("wb-blk-toasts")),
      last: Boolean(t.parent && t.parent.children[t.parent.children.length - 1] === t) } : null; })(),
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
const at = (el, sel) => { const cam = el.querySelector(".wb-scr-03-cam"); const n = el.querySelector(sel);
  const px = (v) => parseInt(v, 10); return [`${px(cam.style.props["--wb-cam-x"]) + px(n.style.props["--wb-x"])}px`, `${px(cam.style.props["--wb-cam-y"]) + px(n.style.props["--wb-y"])}px`]; };
console.log(JSON.stringify({ fresh: a !== b, cls: [a.getAttribute("class"), p.getAttribute("class")],
  desk: { art: at(a, ".wb-scr-03-art"), marketing: at(a, '[data-room="marketing"]'), breakRoom: at(a, '[data-room="break-room"]'), bruno: at(a, '[data-agent="bruno"]') },
  phone: { marketing: at(p, '[data-room="marketing"]'), bruno: at(p, '[data-agent="bruno"]') } }));
"""


@needs_node
def test_the_building_is_a_backdrop_every_screen_can_take(tmp_path):
    out = node(tmp_path, BACKDROP)
    assert out["fresh"], "each call returns a new element"
    assert out["cls"] == ["wb-scr-03-world is-desk is-camera", "wb-scr-03-world is-phone is-camera"]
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
// what each canvas was last given: a figure's picture changes on its one canvas, so it is read at the context
const painted = new Map();
globalThis.ImageData = class { constructor(data) { this.data = data; } };
const make = document.createElement.bind(document);
document.createElement = (tag) => { const n = make(tag); if (tag === "canvas") n.getContext = () => new Proxy({ putImageData: (image) => painted.set(n, Buffer.from(image.data).toString("base64")) }, { get: (c, k) => c[k] || (() => ({ addColorStop: () => {} })) }); return n; };
w.set(NORTHWIND_WORLD);
const bruno = w.el.querySelector('[data-agent="bruno"]');
const pos = at(bruno);
const art = w.el.querySelector(".wb-scr-03-art");
const other = clone(NORTHWIND_WORLD);
other.figures.find((f) => f.id === "ada").state = "idle";
const nodes = () => Array.from(w.el.querySelectorAll("[data-agent]"));
const left = () => nodes().map((n) => n.dropped || 0);
const stood = left();
w.set(other);
const stayed = JSON.stringify(left()) === JSON.stringify(stood);
const out = { stayed, same: w.el.querySelector('[data-agent="bruno"]') === bruno, samePos: JSON.stringify(at(bruno)) === JSON.stringify(pos), sameArt: w.el.querySelector(".wb-scr-03-art") === art };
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
let changed = false, moved = false;
const first = painted.get(canvas0);
for (let i = 0; i < 40; i++) { tick(16); if (canvasOf() !== canvas0) moved = true; if (painted.get(canvas0) !== first) changed = true; }
out.pictureChanged = changed; out.canvasKept = !moved; out.headKept = head() === head0; out.hadHead = head0 !== null;
const before = painted.get(canvas0), el0 = fig();
const next = clone(typing);
const nb = next.figures.find((f) => f.id === "bruno"); nb.state = nb.state === "idle" ? "working" : "idle"; nb.drawn.pose = "stand"; nb.drawn.dir = "down";
t.set(next);
out.modelSameEl = fig() === el0; out.modelRedrawn = canvasOf() === canvas0 && painted.get(canvas0) !== before;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_building_keeps_its_figure_elements_across_sets_and_a_typing_figure_changes_frame(tmp_path):
    out = node(tmp_path, PERSIST)
    assert out["same"] and out["samePos"], "a figure's element survives a change of another agent, at the same place"
    assert out["sameArt"], "the art element is kept while its dress, scale and camera stay"
    assert out["removed"], "a figure whose agent left leaves"
    assert out["stayed"], "no figure is taken out of the page in a redraw: a press that starts on one gets its click, and it keeps the focus"
    assert out["pictureChanged"], "a typing figure paints another frame"
    assert out["canvasKept"], "on the same canvas, so that a press on it gets its click"
    assert out["hadHead"], "the fixture's figure has a head, so the kept-head check is not vacuous"
    assert out["headKept"], "the label and the bubble are kept, not rebuilt"
    assert out["modelSameEl"] and out["modelRedrawn"], "a kept figure whose model changes keeps its element and is drawn again"


def test_the_screen_module_composes_blocks_and_names_none_of_their_classes():
    # the building's world (its picture, figures, tabs and twin list) is the interior's (CW3); the screen module composes the frame and the camera over it
    text = SCREEN.read_text(encoding="utf-8") + INTERIOR.read_text(encoding="utf-8")
    assert SCREEN.read_text(encoding="utf-8").startswith("// @ts-check") and INTERIOR.read_text(encoding="utf-8").startswith("// @ts-check")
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
    # a one-line comment and the registered properties of the camera (WP-7: `@property --wb-cam-*`) and of the interior (CITY-LOOK Z9: `@property --wb-int-*`), which sit beside the layer's rule, are not rules of a selector
    rules = [ln for ln in section.splitlines() if ln.strip() and not (ln.startswith("/*") and ln.endswith("*/")) and not ln.startswith(("@property --wb-cam-", "@property --wb-int-"))]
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

NOT_ACCEPTED = "The person who looks after the platform accepts them. Copy gives the command."
NOT_ACCEPTED_TITLE = "Settings not accepted yet"
UNREACHABLE_TITLE = "Service unreachable"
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
def test_not_accepted_dims_the_world_last_read_and_draws_the_toast_with_the_command_and_copy(tmp_path):
    f = node(tmp_path, FRAMES)["out"]["s3-c-not-accepted"]
    assert f["state"] == "not-accepted" and "wb-scr-03-dim" in f["cls"] and "wb-scr-03-banded" not in f["cls"], "dimmed, and nothing stands under the top bar"
    assert f["away"] == [], "the follow bar keeps its place: the notice is no band"
    assert f["worldLabel"] == "Northwind site, the building" and f["art"] >= 2
    assert f["band"]["hidden"] and f["band"]["text"] == "", "no band"
    t = f["terminal"]
    assert t["text"].startswith(NOT_ACCEPTED_TITLE + NOT_ACCEPTED) and t["code"] == ACCEPT and t["label"] == NOT_ACCEPTED_TITLE and t["inStack"] and t["last"], "the toast, the last of the stack, the corner's"
    assert t["buttons"] == [["Dismiss", None], ["Copy", None]], "Dismiss then Copy: no accept control"
    assert not any("accept" in (text or "").lower() for text, _ in t["buttons"])
    assert f["place"]["hidden"]


@needs_node
def test_not_accepted_with_a_drawer_open_stands_the_toast_beside_it(tmp_path):
    f = node(tmp_path, FRAMES)["out"]["s3-c-not-accepted-drawer"]
    assert f["state"] == "not-accepted" and "wb-scr-03-dim" in f["cls"] and f["band"]["hidden"]
    assert f["terminal"]["code"].startswith("python3 /home/demo/openhora/runtime/cli.py accept-config") and f["terminal"]["last"]
    assert "Ada" in f["text"], "Ada's drawer is open in the frame"


@needs_node
def test_unreachable_draws_the_toast_with_try_again_over_the_world_last_read(tmp_path):
    f = node(tmp_path, FRAMES)["out"]["s3-c-unreachable"]
    assert f["state"] == "unreachable" and "wb-scr-03-banded" not in f["cls"] and "wb-scr-03-dim" not in f["cls"]
    assert f["away"] == [] and f["worldLabel"] == "Northwind site, the building" and [a for a, _ in f["figures"]] == ["bruno"]
    assert f["band"]["hidden"] and f["band"]["text"] == ""
    t = f["terminal"]
    assert t["text"] == UNREACHABLE_TITLE + UNREACHABLE + "DismissTry again" and t["buttons"] == [["Dismiss", None], ["Try again", None]] and t["last"]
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
  toasts: { onRetry: () => calls.push(["retry"]), onCloseNotice: (n) => calls.push(["close", n.key]), copy: async (text) => { calls.push(["copy", text]); return true; }, later: () => 0 },
  world: { onRoom: (id) => calls.push(["room", id]), onAgent: (id) => calls.push(["agent", id]) },
};
const gone = { key: "unreachable", kind: "unreachable", address: null, retry: true };
const refused = { key: "not-accepted\nnorthwind-site\n" + ACCEPT_COMMAND, kind: "not-accepted", command: ACCEPT_COMMAND };
const withNotice = (state, notice) => ({ ...NORTHWIND, state, toasts: { ...NORTHWIND.toasts, items: [], notice } });
const screen = createScreen({ layout: "desk", backdrop: buildingBackdrop({ world: NORTHWIND.world, paint }), handlers, agentLook });
const el = screen.el;
const toast = () => el.querySelector(".wb-blk-toast-term");
const press = (word) => Array.from(toast().querySelectorAll("button")).find((b) => b.textContent === word);
screen.set(withNotice("unreachable", gone));
const retry = press("Try again");
retry.click();
screen.set(withNotice("unreachable", gone));
const kept = press("Try again") === retry;
const noBand = el.querySelector(".wb-scr-03-band").hidden;
press("Dismiss").click();
screen.set(withNotice("not-accepted", refused));
press("Copy").click();
await new Promise((r) => setTimeout(r, 0));
screen.set({ ...NORTHWIND, state: "no-canvas" });
const place = el.querySelector(".wb-scr-03-state");
Array.from(place.querySelectorAll("button")).find((b) => (b.getAttribute("aria-label") || "").startsWith("Bruno,")).click();
Array.from(place.querySelectorAll("button")).find((b) => (b.getAttribute("aria-label") || "").startsWith("Marketing,")).click();
screen.set({ ...NORTHWIND, state: "unknown-project" });
const unknown = read(el);
screen.set(NORTHWIND);
const back = read(el);
console.log(JSON.stringify({ calls, kept, noBand, unknown, back, backToast: toast() === null }));
"""


@needs_node
def test_the_states_controls_reach_the_handlers_and_ready_clears_every_state(tmp_path):
    out = node(tmp_path, STATE_CONTROLS)
    assert ["retry"] in out["calls"], "the toast's Try again asks the caller to read the service again"
    assert ["close", "unreachable"] in out["calls"], "× tells the caller which notice was closed"
    assert out["kept"] and out["noBand"], "a redraw with the same notice keeps Try again, so the focus stays on it; no band"
    assert ["copy", "openhora accept-config --project northwind-site"] in out["calls"], "Copy copies the service's command verbatim"
    assert ["agent", "bruno"] in out["calls"] and ["room", "marketing"] in out["calls"], "the twin list in full opens a drawer and a board"
    assert len(out["unknown"]["away"]) == 6
    back = out["back"]
    assert back["state"] == "ready" and back["away"] == [] and back["band"]["hidden"] and back["place"]["hidden"] and out["backToast"]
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


# ---- WP-7: the camera in the building view

CAMERA_WORLD = r"""
import "@FAKE@";
import { createBuildingWorld } from "@JS@/screens/building_view.js";
import { Camera, overviewFrame } from "@JS@/office/camera.js";
import * as W from "@JS@/app/world.js";
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (n = 1, ms = 16) => { for (let i = 0; i < n; i++) { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); } };
const paint = () => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) });
const VIEW = { w: 1200, h: 800, insets: { top: 0, right: 0, bottom: 0, left: 0 } };
const calls = [];
const make = (extra = {}) => {
  const w = createBuildingWorld({ layout: "desk", paint, clock: { raf, caf, now: () => T, reduced: () => false },
    handlers: { onFollow: (id) => calls.push(["follow", id]), onRoom: (id) => calls.push(["room", id]), onAgent: (id) => calls.push(["agent", id]), ...extra } });
  w.setMeasure(() => ({ ...VIEW, insets: { ...VIEW.insets } }));
  return w;
};
const world = W.worldOf({ entry: E, reads: READS });
const overviewOf = (b) => {
  const c = new Camera(); c.setView(VIEW.w, VIEW.h, 1);
  c.bounds = { x: b.x - 112, y: b.y - 96, w: b.w + 224, h: b.h + 288 };
  const f = overviewFrame(b, VIEW.w, VIEW.h, VIEW.insets);
  const z = Math.min(c.snapZoom(Math.max(1, f.zoom), "down"), 4);
  const cc = c.centerFor(f.cx, f.cy, z);
  c.x = cc.x; c.y = cc.y - f.dy / z; c.zoom = z; c.clamp();
  return { level: z, x: c.x, y: c.y, tr: c.transform() };
};
const agentActor = (w) => [...w.stage.actors.values()].find((a) => a.kind === "agent");
"""

CAMERA_OPENS = CAMERA_WORLD + r"""
const out = {};
const w = make();
w.set(world);
tick(3);
const cam = w.el.children[0];
out.children = w.el.children.map((c) => c.cls()[0]);
out.layer = { art: cam.children[0].cls()[0], rest: cam.children.slice(1).filter((n) => !n.attrs["data-light"]).map((n) => (n.attrs["data-room"] ? "room" : n.attrs["data-agent"] ? "agent" : "other")) };
const want = overviewOf(world.building);
out.overview = { level: w.control.level(), want: want.level, x: cam.style.props["--wb-cam-x"], y: cam.style.props["--wb-cam-y"], wantX: `${want.tr.ox}px`, wantY: `${want.tr.oy}px` };
const art = cam.children[0];
const canvas = art.children[0];
const l0 = w.control.level();
const first = agentActor(w);
w.zoomBy(1);
const cam2 = w.el.children[0];
out.zoom = {
  sameCanvas: cam2.children[0].children[0] === canvas, cls: canvas.getAttribute("class"), want: `wb-blk-art is-x${l0 + 1}`,
  figureX: first.figure.el.style.props["--wb-x"], wantX: `${first.at.x * (l0 + 1)}px`, scale: Number(cam2.style.props["--wb-cam-s"]),
  canvases: cam2.children[0].querySelectorAll("canvas").length,
};
tick(12);
out.zoomAfter = cam.style.props["--wb-cam-s"];
for (let i = 0; i < 6; i++) { w.zoomBy(1); tick(12); }
out.top = w.control.camera.zoom;
for (let i = 0; i < 7; i++) { w.zoomBy(-1); tick(12); }
out.bottom = w.control.camera.zoom;
// fit returns to the overview
w.zoomBy(1); tick(12); w.fit(); tick(30, 16);
out.fit = { zoom: w.control.camera.zoom, x: w.control.camera.x, y: w.control.camera.y, want };
// the same project, another plan: the person's view is kept; another project starts over
const w2 = make();
w2.set(world); tick(3);
w2.control.interact(); w2.control.input.panBy(40, 0); tick(2);
const kept = { x: w2.control.camera.x, y: w2.control.camera.y, zoom: w2.control.camera.zoom };
w2.set({ ...world, plan: { ...world.plan, key: world.plan.key + "+desk" }, building: { ...world.building, w: world.building.w + 160 } });
tick(40);
out.replan = { kept, after: { x: w2.control.camera.x, y: w2.control.camera.y, zoom: w2.control.camera.zoom }, animating: w2.control.camera.animating };
w2.set({ ...world, seed: "another-project", project: "Another" });
tick(40);
const over = overviewOf(world.building);
out.fresh = { x: w2.control.camera.x, y: w2.control.camera.y, zoom: w2.control.camera.zoom, want: over };
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_building_opens_at_the_overview_and_zooms_by_whole_steps_without_a_new_canvas(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    o = node(tmp_path, consts + CAMERA_OPENS)
    assert o["children"] == ["wb-scr-03-cam", "wb-scr-03-twin"], "the camera's layer, then the twin list outside it"
    assert o["layer"]["art"] == "wb-scr-03-art" and set(o["layer"]["rest"]) == {"room", "agent"} and o["layer"]["rest"].count("agent") >= 1, "the layer holds the art, the tabs and the figures (and the two light layers)"
    ov = o["overview"]
    assert ov["level"] == ov["want"] and ov["x"] == ov["wantX"] and ov["y"] == ov["wantY"], "the building opens at the overview of world.building"
    z = o["zoom"]
    assert z["sameCanvas"] and z["cls"] == z["want"], "a zoom changes the art's class; the canvas stays"
    assert z["figureX"] == z["wantX"] and z["canvases"] == 1, "the pieces stand at the new whole zoom, and one canvas remains"
    assert 0 < z["scale"] < 1 and o["zoomAfter"] == "1", "the layer is scaled while the step moves, and is back at 1 after it"
    assert o["top"] == 6 and o["bottom"] == 1, "six steps in stop at 6, and seven out stop at 1"
    f = o["fit"]
    assert f["zoom"] == f["want"]["level"] and abs(f["x"] - f["want"]["x"]) < 1e-6 and abs(f["y"] - f["want"]["y"]) < 1e-6, "fit returns to the overview"
    r = o["replan"]
    assert r["animating"] is False and r["after"]["zoom"] == r["kept"]["zoom"] and abs(r["after"]["x"] - r["kept"]["x"]) < 1e-6 and abs(r["after"]["y"] - r["kept"]["y"]) < 1e-6, \
        "the same project with another plan keeps the person's view (review M5)"
    s = o["fresh"]
    assert s["zoom"] == s["want"]["level"] and abs(s["x"] - s["want"]["x"]) < 1e-6 and abs(s["y"] - s["want"]["y"]) < 1e-6, "another project starts over at its overview"


CAMERA_FOLLOWS = CAMERA_WORLD + r"""
const out = {};
const w = make();
w.set(world);
tick(3);
const fig = agentActor(w);
const dbl = (target) => { for (const fn of w.el.listeners.dblclick || []) fn({ target, clientX: 0, clientY: 0 }); };
const down = (target, x, y) => { for (const fn of w.el.listeners.pointerdown || []) fn({ target, pointerId: 1, clientX: x, clientY: y, pointerType: "mouse", button: 0 }); };
const move = (target, x, y) => { for (const fn of w.el.listeners.pointermove || []) fn({ target, pointerId: 1, clientX: x, clientY: y, pointerType: "mouse", button: 0 }); };
const up = (target, x, y) => { for (const fn of w.el.listeners.pointerup || []) fn({ target, pointerId: 1, clientX: x, clientY: y, pointerType: "mouse", button: 0 }); };
dbl(fig.figure.el);
tick(40);
out.follow = { following: w.following(), id: fig.id, calls: calls.filter((c) => c[0] === "follow"), marked: fig.cast.marked };
// a drag ends it
down(w.el, 100, 100); move(w.el, 120, 100); up(w.el, 120, 100);
tick(3);
out.drag = { following: w.following(), marked: fig.cast.marked };
// the twin list leaves it alone
dbl(fig.figure.el); tick(3);
const twin = w.el.children[1];
down(twin, 100, 100); move(twin, 120, 100); up(twin, 120, 100);
out.twin = w.following();
// the keys
out.keyArrow = w.key({ key: "ArrowLeft" }, null);
out.keyEnds = w.following();
out.keyOther = w.key({ key: "q" }, null);
w.zoomBy(1); tick(12);
out.keyFit = w.key({ key: "0" }, null); tick(40);
const want = overviewOf(world.building);
out.fitted = { zoom: w.control.camera.zoom, want: want.level };
// the arrows are the camera's only with the focus on the world or nowhere (review): never on a button of the twin list or of a drawer or panel
const twinBtn = document.createElement("button"); w.el.children[1].append(twinBtn);
const outside = document.createElement("button");
const pan = (target) => { const r = w.key({ key: "ArrowLeft" }, target); return r === null ? null : r.pan; };
out.scope = { body: pan({ tagName: "BODY" }), nowhere: pan(null), world: pan(w.el), figure: pan(fig.figure.el), twin: pan(twinBtn), outside: pan(outside), zoomOutside: w.key({ key: "+" }, outside) };
// the guard
const w3 = make();
w3.set(world); tick(3);
const [a, b] = [...w3.stage.actors.values()].filter((x) => x.kind === "agent");
w3.select(null);
a.figure.el.click();
out.guard = w3.control.guarding();
tick(40, 16);
w3.select(a.id);
b.figure.el.click();
out.guardWithDrawer = w3.control.guarding();
out.opened = calls.filter((c) => c[0] === "agent").map((c) => c[1]);
// a room tab: a double click opens no board (a view of its own: ensureVisibleSoon of the guard above may still move the first)
const w4 = make();
w4.set(world); tick(3);
const room = world.rooms.find((r) => r.at && r.size && r.opens !== false);
const tab = w4.el.children[0].children.find((n) => n.attrs["data-room"] === room.id);
const before = calls.filter((c) => c[0] === "room").length;
for (const fn of tab.listeners.click) fn({ detail: 2 });
const afterDouble = calls.filter((c) => c[0] === "room").length;
for (const fn of tab.listeners.click) fn({ detail: 1 });
out.tab = { double: afterDouble - before, single: calls.filter((c) => c[0] === "room").length - afterDouble };
// showRoom
const probe = () => {
  const c = new Camera(); c.setView(VIEW.w, VIEW.h, 1); c.bounds = { ...w4.control.camera.bounds };
  const rect = { x: room.at.x, y: room.at.y - 8, w: room.size.w, h: room.size.h + 16 };
  const z = Math.min(4, Math.max(1, c.snapZoom(c.fitZoom(rect, 40), "down")));
  const cc = c.centerFor(rect.x + rect.w / 2, rect.y + rect.h / 2, z);
  c.x = cc.x; c.y = cc.y; c.zoom = z; c.clamp();
  return { x: c.x, y: c.y, zoom: z };
};
const framed = () => ({ x: w4.control.camera.x, y: w4.control.camera.y, zoom: w4.control.camera.zoom });
out.byId = w4.showRoom(room.id); tick(30, 16); out.byIdFrame = framed();
w4.fit(); tick(40, 16);
out.byName = w4.showRoom(room.name); tick(30, 16); out.byNameFrame = framed();
out.nowhere = w4.showRoom("Nowhere");
out.want = probe();
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_world_follows_on_a_double_click_guards_its_drawer_and_frames_a_room(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    o = node(tmp_path, consts + CAMERA_FOLLOWS)
    f = o["follow"]
    assert f["following"] == f["id"] and f["calls"] == [["follow", f["id"]]] and f["marked"] is True, "a double-click follows, tells the page, and the figure wears its brackets"
    assert o["drag"] == {"following": None, "marked": False}, "a drag ends the follow"
    assert o["twin"] is not None, "a drag that starts in the twin list is not the camera's"
    assert o["keyArrow"] == {"pan": [90, 0]} and o["keyEnds"] is None and o["keyOther"] is None, "an arrow pans and ends a follow; another key is not the camera's"
    assert o["scope"] == {"body": [90, 0], "nowhere": [90, 0], "world": [90, 0], "figure": [90, 0], "twin": None, "outside": None, "zoomOutside": {"zoom": 1}}, \
        "the arrows pan only from the world or nowhere, never from a button of the twin list, a drawer or a panel; + and - are not held to it"
    assert o["keyFit"] == {"overview": True} and o["fitted"]["zoom"] == o["fitted"]["want"], "0 fits"
    assert o["guard"] is True and o["guardWithDrawer"] is False, "a press with no drawer open begins the double-click guard; with a drawer open it does not"
    assert len(o["opened"]) == 2, "both presses opened their drawers"
    assert o["tab"] == {"double": 0, "single": 1}, "a double click on a room's tab opens no board (review minor 10)"
    assert o["byId"] is True and o["byName"] is True and o["nowhere"] is False
    for key in ("byIdFrame", "byNameFrame"):
        got = o[key]
        assert got["zoom"] == o["want"]["zoom"] and abs(got["x"] - o["want"]["x"]) < 1e-6 and abs(got["y"] - o["want"]["y"]) < 1e-6, f"{key}: the room is framed"


CAMERA_HALF = CAMERA_WORLD + r"""
const out = {};
const build = (layout, w, h, insets) => {
  const v = createBuildingWorld({ layout, paint, clock: { raf, caf, now: () => T, reduced: () => false }, handlers: {} });
  v.setMeasure(() => ({ w, h, insets }));
  v.set(world);
  tick(3);
  return v;
};
const free = { top: 92, right: 0, bottom: 92, left: 0 };
const phone = build("phone", 375, 700, { ...free });
const canvas = () => phone.el.querySelector("canvas");
out.phone = { level: phone.control.level(), cls: canvas().getAttribute("class"), buildingW: world.building.w, free: 375 };
out.out = [];
phone.zoomBy(1); tick(40); out.up = [phone.control.level(), canvas().getAttribute("class")];
phone.zoomBy(-1); tick(40); out.back = [phone.control.level(), canvas().getAttribute("class")];
phone.zoomBy(-1); tick(40); out.floor = phone.control.level();
phone.zoomBy(1); tick(40); phone.zoomBy(1); tick(40);
phone.fit(); tick(60); out.fit = phone.control.level();
// a free zoom below the floor and a follow keep whole-or-half levels
phone.control.interact(); phone.control.input.zoomAt(0.3, 100, 100, T, false);
out.free = phone.control.camera.zoom;
const fig = agentActor(phone);
phone.follow(fig.id); tick(60); out.follow = phone.control.level();
const desk = build("desk", 375, 700, { ...free });
out.desk = [desk.control.level()];
for (let i = 0; i < 4; i++) { desk.zoomBy(-1); tick(40); out.desk.push(desk.control.level()); }
desk.fit(); tick(60); out.desk.push(desk.control.level());
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_phone_camera_has_a_half_level_below_one_and_the_computer_stops_at_one(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    o = node(tmp_path, consts + CAMERA_HALF)
    p = o["phone"]
    assert p["level"] == 0.5 and p["cls"].endswith("is-xhalf"), "on a 375 px phone the fit lands at 1/2, and the art is the half-size class"
    # the fixtures' building is 1024 art pixels wide: at 1/2 it is 512 px, wider than the 375 px free area, so the fit is the floor and the camera pans the rest
    assert p["buildingW"] * 0.5 > p["free"], "the building is wider than a 375 px phone even at 1/2 (the floor of the fit)"
    assert o["up"] == [1, "wb-blk-art is-x1"] and o["back"] == [0.5, "wb-blk-art is-xhalf"] and o["floor"] == 0.5, "zoom in goes 1/2 to 1, zoom out back, and no lower"
    assert o["fit"] == 0.5, "fit returns to 1/2"
    assert o["free"] >= 0.5 and o["follow"] >= 3 and float(o["follow"]).is_integer(), "a free zoom floors at 1/2, and a follow lands on a whole step"
    assert min(o["desk"]) == 1 and o["desk"][-1] == 1, "the computer never goes below 1"


SELECT_FOLLOW = CAMERA_WORLD + r"""
const out = {};
const reducedWorld = (layout, reduced) => {
  const w = createBuildingWorld({ layout, paint, clock: { raf, caf, now: () => T, reduced: () => reduced }, handlers: {} });
  w.setMeasure(() => ({ w: layout === "phone" ? 375 : 1200, h: layout === "phone" ? 700 : 800, insets: layout === "phone" ? { top: 92, right: 0, bottom: 92, left: 0 } : { top: 60, right: 380, bottom: 0, left: 260 } }));
  w.set(world); tick(3);
  return w;
};
const centred = (w, a) => {
  const c = w.control.camera; const p = c.worldToScreen(a.at.x + 12, a.at.y + 34 - 12);
  const i = c.insets; return { dx: Math.abs(p.x - (i.left + (c.viewW - i.left - i.right) / 2)), dy: Math.abs(p.y - (i.top + (c.viewH - i.top - i.bottom) / 2)) };
};
const w = reducedWorld("desk", false);
const [a, b] = [...w.stage.actors.values()].filter((x) => x.kind === "agent");
out.before = w.following();
w.select(a.id); tick(60);
out.opened = { following: w.following(), level: w.control.level(), marked: a.cast.marked, off: centred(w, a) };
// a poll names the same agent again: no new follow after a drag ends it
w.control.interact(); w.select(a.id); w.select(a.id); tick(3);
out.afterDrag = w.following();
// another agent's drawer moves the follow
w.select(b.id); tick(60);
out.other = { following: w.following(), ok: w.following() === b.id, off: centred(w, b), marked: [a.cast.marked, b.cast.marked] };
// closing ends it and leaves the camera where it was
const at = { x: w.control.camera.x, y: w.control.camera.y, zoom: w.control.camera.zoom };
w.select(null); tick(30);
out.closed = { following: w.following(), same: w.control.camera.x === at.x && w.control.camera.y === at.y && w.control.camera.zoom === at.zoom };
// fit ends it while the drawer stays open
w.select(a.id); tick(60); w.fit(); tick(60);
out.fit = w.following();
// no figure for it: nothing starts, nothing throws, and nothing runs on
w.select(null); w.select("nobody"); tick(10);
out.absent = w.following();
// reduced motion: the camera lands at once
const r = reducedWorld("desk", true);
const [ra] = [...r.stage.actors.values()].filter((x) => x.kind === "agent");
r.select(ra.id);
out.reduced = { following: r.following(), level: r.control.level(), off: centred(r, ra), animating: r.control.camera.animating };
// the phone
const ph = reducedWorld("phone", false);
const [pa] = [...ph.stage.actors.values()].filter((x) => x.kind === "agent");
ph.select(pa.id); tick(60);
out.phone = { following: ph.following(), level: ph.control.level(), off: centred(ph, pa) };
// the owl is followed too
const owl = [...w.stage.actors.values()].find((x) => x.kind === "owl");
if (owl) { w.select(null); w.select(owl.id); tick(60); out.owl = w.following() === owl.id; } else out.owl = null;
console.log(JSON.stringify(out));
"""


@needs_node
def test_opening_an_agents_drawer_follows_it_and_closing_it_ends_the_follow(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    o = node(tmp_path, consts + SELECT_FOLLOW)
    assert o["before"] is None
    op = o["opened"]
    assert op["following"] and op["marked"] is True and op["level"] >= 3 and float(op["level"]).is_integer(), "a drawer opening follows at a whole step of at least 3"
    assert op["off"]["dx"] < 1 and op["off"]["dy"] < 1, "the figure is centred in the area no panel covers"
    assert o["afterDrag"] is None, "a drag ends it, and the drawer staying open starts none again"
    assert o["other"]["ok"] and o["other"]["off"]["dx"] < 1 and o["other"]["marked"] == [False, True], "another agent's drawer moves the follow"
    assert o["closed"] == {"following": None, "same": True}, "closing ends the follow and the camera stays"
    assert o["fit"] is None, "fit ends it"
    assert o["absent"] is None, "no figure drawn: no follow (EDGE-18)"
    rd = o["reduced"]
    assert rd["following"] and rd["level"] >= 3 and rd["off"]["dx"] < 1 and rd["off"]["dy"] < 1 and rd["animating"] is False, "reduced motion jumps"
    ph = o["phone"]
    assert ph["following"] and ph["level"] >= 3 and float(ph["level"]).is_integer() and ph["off"]["dx"] < 1 and ph["off"]["dy"] < 1, "the phone follows at a whole step in its free area"
    assert o["owl"] in (True, None)


HOVER_MARKS = CAMERA_WORLD + r"""
const out = {};
const w = make();
w.set(world); tick(3);
const cam = w.el.children[0];
const ringOf = (el) => el.children.filter((n) => n.attrs.class === "wb-blk-wp-ring").length;
const fire = (el, type, e) => (el.listeners[type] || []).forEach((fn) => fn(e || {}));
const actors = [...w.stage.actors.values()];
const fig = actors.find((a) => a.kind === "agent");
const owl = actors.find((a) => a.kind === "owl");
out.idle = { fig: ringOf(fig.figure.el), room: cam.querySelectorAll(".wb-scr-03-roommark").length };
// the pointer over a figure: the brackets; away from it: none
fire(fig.figure.el, "pointerenter", { pointerType: "touch" });
out.touch = ringOf(fig.figure.el);
fire(fig.figure.el, "pointerenter", { pointerType: "mouse" });
out.over = { fig: ringOf(fig.figure.el), cls: fig.figure.el.attrs.class };
fire(fig.figure.el, "pointerleave", { pointerType: "mouse" });
out.left = ringOf(fig.figure.el);
if (owl) { fire(owl.figure.el, "pointerenter", { pointerType: "mouse" }); out.owl = ringOf(owl.figure.el); fire(owl.figure.el, "pointerleave", {}); out.owlLeft = ringOf(owl.figure.el); }
// the followed figure keeps its brackets whatever the pointer does
fire(w.el, "dblclick", { target: fig.figure.el, clientX: 0, clientY: 0 }); tick(40);
fire(fig.figure.el, "pointerenter", { pointerType: "mouse" }); fire(fig.figure.el, "pointerleave", {});
out.followed = ringOf(fig.figure.el);
w.unfollow(); tick(3);
// a room's tab under the pointer: the fill and the brackets round the room
const tabs = cam.children.filter((n) => n.attrs["data-room"]);
const room = world.rooms.find((r) => r.at && r.size && r.opens !== false);
const tab = tabs.find((n) => n.attrs["data-room"] === room.id);
fire(tab, "pointerenter", { pointerType: "touch" });
out.tabTouch = cam.querySelectorAll(".wb-scr-03-roommark").length;
fire(tab, "pointerenter", { pointerType: "mouse" });
const mark = cam.querySelectorAll(".wb-scr-03-roommark");
out.tab = { marks: mark.length, hover: tab.attrs.class.includes("is-hover"), rings: mark.length ? mark[0].children.map((n) => n.attrs.class) : [], at: mark.length ? [mark[0].style.props["--wb-x"], mark[0].style.props["--wb-w"]] : null };
fire(tab, "pointerleave", {});
out.tabLeft = { marks: cam.querySelectorAll(".wb-scr-03-roommark").length, hover: tab.attrs.class.includes("is-hover") };
// the break room's tab opens nothing: no hover, no listener
const rest = world.rooms.find((r) => r.opens === false && r.at);
const restTab = rest ? tabs.find((n) => n.attrs["data-room"] === rest.id) : null;
out.rest = restTab ? { listeners: Object.keys(restTab.listeners || {}), marks: cam.querySelectorAll(".wb-scr-03-roommark").length } : null;
// the twin list's focus: a figure's entry marks its figure, a room's entry its room, the break room's nothing
const buttons = () => w.el.children[1].querySelectorAll("button");
const entryOf = (text) => buttons().find((b) => b.textContent.startsWith(text));
const focus = (b) => { fire(b, "focus"); };
const blur = (b) => { fire(b, "blur"); };
const fb = entryOf(world.figures.find((f) => f.id === fig.id).name);
focus(fb); out.focusFigure = ringOf(fig.figure.el); blur(fb); out.blurFigure = ringOf(fig.figure.el);
const rb = entryOf(room.name);
focus(rb); out.focusRoom = cam.querySelectorAll(".wb-scr-03-roommark").length; blur(rb); out.blurRoom = cam.querySelectorAll(".wb-scr-03-roommark").length;
if (rest) { const bb = entryOf(rest.name); focus(bb); out.focusRest = cam.querySelectorAll(".wb-scr-03-roommark").length; blur(bb); }
// a zoom keeps the room's brackets on the room
focus(rb); w.zoomBy(1); tick(40);
const z = w.control.level();
const again = cam.querySelectorAll(".wb-scr-03-roommark");
out.zoomed = again.length ? [again[0].style.props["--wb-x"], `${Math.round(room.at.x * z)}px`] : null;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_pointer_and_the_twin_list_mark_a_figure_and_a_room_with_the_brackets(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    o = node(tmp_path, consts + HOVER_MARKS)
    assert o["idle"] == {"fig": 0, "room": 0}, "nothing is marked while nobody points or focuses"
    assert o["touch"] == 0 and o["over"]["fig"] == 1 and "is-marked" in o["over"]["cls"], "a mouse over the figure draws its brackets; a touch never does"
    assert o["left"] == 0, "the pointer leaving takes them away"
    assert o.get("owl", 1) == 1 and o.get("owlLeft", 0) == 0, "the owl wears them too"
    assert o["followed"] == 1, "the followed figure keeps its brackets"
    assert o["tabTouch"] == 0
    t = o["tab"]
    assert t["marks"] == 1 and t["hover"] is True and t["rings"] == ["wb-blk-wp-ring"], "a room's tab under the pointer: the fill and the brackets round the room"
    assert o["tabLeft"] == {"marks": 0, "hover": False}
    if o["rest"] is not None:
        assert "pointerenter" not in o["rest"]["listeners"] and o["rest"]["marks"] == 0, "the break room's tab opens nothing: no hover"
        assert o["focusRest"] == 0, "nor does its twin entry mark anything"
    assert o["focusFigure"] == 1 and o["blurFigure"] == 0, "a figure's twin entry in focus marks the figure"
    assert o["focusRoom"] == 1 and o["blurRoom"] == 0, "a room's twin entry in focus marks the room"
    assert o["zoomed"] is not None and o["zoomed"][0] == o["zoomed"][1], "under a zoom the brackets stay on their room"


DEPTH_WIRING = CAMERA_WORLD + r"""
import { zOf } from "@JS@/blocks/world-marks.js";
const out = {};
const piece = (id, ay, x, y) => ({ id, ay, x, y, buf: { w: 3, h: 3, data: new Uint8ClampedArray(36) } });
paint.occluders = () => [piece("a", 40, 7, 30), piece("b", 90, 20, 70)];
const w = make();
w.set(world); tick(3);
const cam = w.el.children[0];
const occ = () => cam.querySelectorAll(".wb-scr-03-occ");
out.count = occ().length;
out.order = cam.children.map((n) => (n.attrs.class || "").split(" ")[0]).filter((c) => c === "wb-scr-03-occ" || c === "wb-scr-03-art");
const ORIGIN = W.ORIGIN;
out.z = occ().map((n) => n.style.props["--wb-z"]);
out.zWant = [zOf(ORIGIN.y + 40, false), zOf(ORIGIN.y + 90, false)].map(String);
// a figure standing at its seat carries the seat's sort line, the owl its desk's
const drawn = new Map(world.figures.filter((f) => f.drawn && f.drawn.depth !== undefined).map((f) => [f.id, f.drawn.depth]));
out.figs = [...w.stage.actors.values()].filter((a) => drawn.has(a.id)).map((a) => [a.figure.el.style.props["--wb-z"], String(zOf(drawn.get(a.id), true))]);
out.figCount = out.figs.length;
// a zoom rescales every copy at the art's scale and moves it unrounded
w.zoomBy(1); tick(40);
const zoom = w.control.level();
out.zoom = zoom;
out.rescaled = occ().map((n) => n.children[0].attrs.class);
out.at = occ().map((n) => [n.style.props["--wb-x"], n.style.props["--wb-y"]]);
out.atWant = [[7, 30], [20, 70]].map(([x, y]) => [`${(ORIGIN.x + x) * zoom}px`, `${(ORIGIN.y + y) * zoom}px`]);
// the brackets, the label and the bubble are children of the figure beside its picture, not of the picture
const fig = [...w.stage.actors.values()].find((a) => a.kind === "agent");
out.kids = fig.figure.el.children.map((n) => n.attrs.class);
// a room's tab carries the class that stands it over the pieces
out.tabs = cam.children.filter((n) => n.attrs["data-room"]).map((n) => n.attrs.class.includes("wb-scr-03-tab"));
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_building_lays_each_piece_over_the_figures_that_stand_higher_and_keeps_the_marks_over_all(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    o = node(tmp_path, consts + DEPTH_WIRING)
    assert o["count"] == 2 and o["z"] == o["zWant"], "one copy per piece, its z the foot line (building pixels plus the origin) doubled"
    assert o["order"][0] == "wb-scr-03-art" and o["order"].count("wb-scr-03-occ") == 2, "the art lies under the pieces"
    assert o["figCount"] >= 1 and all(a == b for a, b in o["figs"]), "a figure at its spot is sorted by the spot's line"
    assert all(f"is-x{o['zoom']}" in c for c in o["rescaled"]), "a zoom rescales each copy as it rescales the art"
    assert o["at"] == o["atWant"], "and moves it unrounded"
    assert any(k.startswith("wb-blk-art") for k in o["kids"]), "the figure's picture is a direct child, beside its marks"
    assert all(o["tabs"]) and o["tabs"], "every room's tab has its own class"
    css = (INTERFACE / "css" / "blocks.css").read_text(encoding="utf-8") + (INTERFACE / "css" / "screens.css").read_text(encoding="utf-8")
    # the figure has no stacking context: its picture carries the sort line, its marks sit above every piece, the tabs between, the brackets under the heads
    assert ".wb-blk-wp-fig.wb-blk-wp-at { position: absolute; }" in css
    assert ".wb-blk-wp-fig.wb-blk-wp-at > .wb-blk-art { position: relative; z-index: var(--wb-z, auto); }" in css
    assert ".wb-blk-wp-fig > .wb-blk-wp-ring { z-index: 9500; }" in css
    assert ".wb-blk-wp-fig > .wb-blk-wp-head, .wb-blk-wp-fig > .wb-blk-wp-emote, .wb-blk-wp-fig > .wb-blk-wp-owl-wing { z-index: 10000; }" in css
    assert ".wb-blk-wp-fig > .wb-blk-wp-head.is-lifted { z-index: 9999; }" in css
    assert ".wb-scr-03-roommark { z-index: 9500; }" in css and ".wb-scr-03-gap, .wb-scr-03-note, .wb-scr-03-marker { z-index: 10000; }" in css
    assert ".wb-scr-03-tab { z-index: 9000; }" in css
    assert ".wb-scr-03-occ { line-height: 0; pointer-events: none; z-index: var(--wb-z, auto); }" in css


STACK = r"""
import "@FAKE@";
import { createBuildingWorld } from "@JS@/screens/building_view.js";
import { NORTHWIND_WORLD } from "@DEMO@/screen-building_view-data.js";
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
const paint = () => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) });
const world = JSON.parse(JSON.stringify(NORTHWIND_WORLD));
world.bubbles = "important";
const clara = world.figures.find((f) => f.id === "clara");
clara.drawn = { pose: "stand", dir: "down", at: { x: 200, y: 200 } };
const dora = JSON.parse(JSON.stringify(clara));
dora.id = "dora"; dora.name = "Dora"; dora.drawn.at = { x: 264, y: 200 };
for (const f of [clara, dora]) { f.drawn.wander = true; f.roomId = "design"; }
world.figures.push(dora);
const spot = (id, x, dir) => ({ id, kind: "talk", group: "g", areaId: "break", tx: 0, ty: 0, dir, seated: false, x, y: clara.drawn.at.y + 40, depth: clara.drawn.at.y + 40 });
world.idleSpots = [spot("t1", clara.drawn.at.x + 20, "right"), spot("t2", clara.drawn.at.x + 40, "left")];
const w = createBuildingWorld({ layout: "desk", paint, clock: { raf, caf, now: () => T, reduced: () => false } });   // a clock with no hour: no greeting
Object.defineProperty(w.el, "isConnected", { get: () => true });
w.set(world);
for (let i = 0; i < 3; i++) tick(100);
// the layout runs once after a draw, with no frame: count the arrangements the figures receive when the world is drawn again
let arranged = 0;
for (const a of w.stage.actors.values()) { const f = a.figure.arrange; a.figure.arrange = (p) => { arranged += 1; return f(p); }; }
w.set(world);
const afterDraw = arranged;
const forced = w.forceIdle("talk", ["clara", "dora"]);
const walk = (n, f) => { if (!n) return null; if (f(n)) return n; for (const c of (n.children || [])) { const r = walk(c, f); if (r) return r; } return null; };
const part = (id, name) => walk(w.stage.actors.get(id).figure.el, (n) => n.attrs && (n.attrs.class || "").split(/\s+/).includes(name));
const first = {};
const rows = [];
for (let i = 0; i < 2500; i++) {
  tick(16);
  const seen = {};
  for (const id of ["clara", "dora"]) {
    const a = w.stage.actors.get(id);
    if (a.say) first[id + "|" + a.say] ??= T;
    const b = part(id, "wb-blk-wp-bubble");
    seen[id] = a.say && b ? { at: first[id + "|" + a.say], lifted: b.attrs.class.includes("is-lift-1"), hidden: b.attrs.class.includes("is-hidden"), head: part(id, "wb-blk-wp-head").attrs.class.includes("is-lifted") } : null;
  }
  if (seen.clara && seen.dora) rows.push({ T, c: seen.clara, d: seen.dora });
}
console.log(JSON.stringify({ afterDraw, forced, rows }));
"""


@needs_node
def test_a_talk_pair_is_stacked_in_the_building(tmp_path):
    from test_interface_blocks import DEMO, run_node as run_blocks_node
    out = run_blocks_node(tmp_path, STACK.replace("@DEMO@", DEMO.as_uri()))
    assert out["forced"] is True
    assert out["afterDraw"] >= 1, "the heads are laid out once after a draw, with no frame run"
    assert len(out["rows"]) >= 20, "both lines are on screen together for many frames"
    for row in out["rows"]:
        c, d = row["c"], row["d"]
        assert not c["hidden"] and not d["hidden"], row
        assert c["lifted"] != d["lifted"], f"exactly one of the two bubbles is lifted a step: {row}"
        older, newer = (c, d) if c["at"] < d["at"] else (d, c)
        assert older["lifted"] and older["head"] and not newer["lifted"] and not newer["head"], f"the older line is the lifted one: {row}"


# ---- the day and night light (WP-9)

LIGHT = r"""
import "@FAKE@";
import { createBuildingWorld } from "@JS@/screens/building_view.js";
import * as W from "@JS@/app/world.js";
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (n = 1, ms = 16) => { for (let i = 0; i < n; i++) { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); } };
// the frames run until the light is steady, at most 300 of 16 ms
const settle = (w) => { let i = 0; while (w.light().busy && i < 300) { tick(1); i++; } return i; };
let WALL = Date.UTC(2026, 11, 21, 12, 0, 0);
const clock = { raf, caf, now: () => T, reduced: () => false, wall: () => WALL };
const GLASS = [{ id: "win-1", room: "design", x: 10, y: 20, w: 24, h: 15, seed: 5 }, { id: "win-2", room: "marketing", x: 100, y: 20, w: 24, h: 15, seed: 6 }];
const paint = Object.assign(() => ({ w: 4, h: 4, data: new Uint8ClampedArray(64) }), { glass: () => GLASS });
const VIEW = { w: 1200, h: 800, insets: { top: 0, right: 0, bottom: 0, left: 0 } };
const make = () => { const w = createBuildingWorld({ layout: "desk", paint, clock }); w.setMeasure(() => ({ ...VIEW, insets: { ...VIEW.insets } })); return w; };
const world = W.worldOf({ entry: E, reads: READS });
const lit = (mode, offset = 0) => ({ ...world, light: { mode, offset } });
const map = (w) => w.el.querySelector('[data-light="map"]');
const sky = (w) => w.el.querySelector('[data-light="sky"]');
const panes = (w) => sky(w).children.filter((n) => n.cls().includes("wb-blk-wl-pane"));
const out = {};
"""

LIGHT_TINT = LIGHT + r"""
const w = make();
w.set(lit("auto"));
tick(3);
out.noon = [w.light().ambient.night, w.light().hour];
out.ground0 = w.el.style.props["--wb-light-outside"];
out.hiddenAtNoon = map(w).hidden;
const key0 = map(w).getAttribute("data-light-key");
w.set(lit("night"));
out.frames = settle(w);
out.night = w.light().ambient.night;
out.mapShown = !map(w).hidden;
out.keyChanged = map(w).getAttribute("data-light-key") !== key0;
out.ground = w.el.style.props["--wb-light-outside"];
w.set(lit("day"));
settle(w);
out.day = [w.light().ambient.night, w.light().hour];
out.groundDay = w.el.style.props["--wb-light-outside"];
// the panes: one for each glass, inside the sky layer, placed at the camera's whole zoom, unrounded
const z = w.control.level();
const at = (g, k) => `${(world.origin.x + g.x) * k}px`;
out.panes = panes(w).length;
out.paneX = panes(w).map((p) => p.style.props["--wb-x"]);
out.wantX = GLASS.map((g) => at(g, z));
out.paneY = panes(w).map((p) => p.style.props["--wb-y"]);
out.wantY = GLASS.map((g) => `${(world.origin.y + g.y) * z}px`);
w.zoomBy(1); tick(12);
out.zoomed = [w.control.level() === z + 1, panes(w).map((p) => p.style.props["--wb-x"]), GLASS.map((g) => at(g, z + 1))];
out.kids = [sky(w).children.length, panes(w).map((p) => p.getAttribute("data-glass"))];
out.ids = GLASS.map((g) => g.id);
console.log(JSON.stringify(out));
"""


@needs_node
def test_night_tints_the_world_and_day_clears_it(tmp_path):
    """AC-43: the Night setting darkens the outside, shows a night sky in the windows and lights the map; Day clears it."""
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    o = node(tmp_path, consts + LIGHT_TINT)
    assert o["noon"] == [0, 12], "Automatic at noon UTC with the zone's offset 0 is a full day"
    assert o["hiddenAtNoon"] is False, "the map is shown by day too: the world's empty area rooms are dark at noon"
    assert o["ground0"] == "rgb(255,255,255)" or o["ground0"] == "transparent"
    assert o["frames"] < 300, "the fade settles within the bound"
    assert o["night"] == 1 and o["mapShown"] is True and o["keyChanged"] is True, "Night: the map is shown and its key changed"
    assert o["ground"] not in (None, "transparent") and o["ground"] != "rgb(255,255,255)", "the ground past the picture takes the outside colour"
    assert o["day"] == [0, 13.5], "Day clears it"
    assert o["groundDay"] in ("transparent", "rgb(255,255,255)"), "never removed: set to a colour that changes nothing"
    assert o["panes"] == 2 and o["kids"][0] == 2 and o["kids"][1] == o["ids"], "one pane for each glass, inside the sky layer"
    assert o["paneX"] == o["wantX"] and o["paneY"] == o["wantY"], "each pane stands at the glass, at the camera's whole zoom"
    assert o["zoomed"][0] is True and o["zoomed"][1] == o["zoomed"][2], "after a zoom step the panes stand at the new zoom"


LIGHT_PULSE = LIGHT + r"""
const w = make();
w.set(lit("auto"));
tick(3);
const s0 = w.lightStats();
WALL += 30000; w.pulse();
tick(2);
out.sameMinute = [w.light().hour, JSON.stringify(w.lightStats()) === JSON.stringify(s0)];
WALL = Date.UTC(2026, 11, 21, 20, 30, 0); w.pulse();
out.frames = settle(w);
out.late = [w.light().hour, w.light().ambient.night > 0.9, w.lightStats().panes > s0.panes];
// after a clear: a pulse with a new minute and the light loop's frames throw nothing and paint nothing
const skyEl = sky(w), mapEl = map(w);
w.clear();
const s1 = JSON.stringify(w.lightStats());
WALL += 60000; w.pulse(); tick(10);
out.afterClear = [JSON.stringify(w.lightStats()) === s1, skyEl.children.length, mapEl.hidden, w.el.style.props["--wb-light-outside"]];
// the same world set again brings the light back
w.set(lit("auto"));
tick(3);
out.back = [panes(w).length, map(w).hidden, w.el.style.props["--wb-light-outside"] !== "transparent"];
// a pulse is quiet without a wall clock
const bare = createBuildingWorld({ layout: "desk", paint, clock: { raf, caf, now: () => T, reduced: () => false } });
bare.set(lit("auto")); bare.pulse();
out.noWall = bare.light().hour;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_pulse_rechecks_the_hour_only_when_the_minute_changes(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    o = node(tmp_path, consts + LIGHT_PULSE)
    assert o["sameMinute"] == [12, True], "a pulse in the same minute changes nothing"
    assert o["frames"] < 300 and o["late"][0] == 20.5 and o["late"][1] is True and o["late"][2] is True, "a new minute reads the hour again: it is dusk, the sky is repainted"
    assert o["afterClear"][0] is True and o["afterClear"][1] == 0 and o["afterClear"][2] is True and o["afterClear"][3] == "transparent", "after a clear nothing is painted"
    assert o["back"][0] == 2 and o["back"][1] is False and o["back"][2] is True, "the same world set again after a clear brings the panes, the map and the ground tint back"
    assert o["noWall"] == 12, "with no wall clock Automatic reads a full day"


LIGHT_STEADY = LIGHT + r"""
const w = make();
w.set(lit("night"));
settle(w);
tick(3);
const s0 = JSON.stringify(w.lightStats());
tick(200);
out.steady = [s0 === JSON.stringify(w.lightStats()), w.lightStats(), w.light().busy];
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_steady_world_repaints_no_light(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    o = node(tmp_path, consts + LIGHT_STEADY)
    assert o["steady"][0] is True and o["steady"][2] is False, f"200 frames with nobody moving repaint no map and no pane: {o['steady']}"
    assert o["steady"][1]["maps"] >= 1 and o["steady"][1]["panes"] >= 1


LIGHT_ORDER = LIGHT + r"""
import { planBuilding } from "@JS@/office/building/plan.js";
import { outsideGeo } from "@JS@/office/art/decor/scenes.js";
const w = make();
w.set(lit("night"));
tick(3);
const cam = w.el.children[0];
const last = cam.children.slice(-2).map((n) => n.attrs["data-light"] || null);
const plan = planBuilding(Array.from({ length: 12 }, (_, i) => ({ key: `a${i}`, desks: 1 })));
out.last = last;
out.H = outsideGeo(plan.w, plan.h).H;
console.log(JSON.stringify(out));
"""


def _rule(css: str, selector: str) -> str:
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert m, selector
    return m.group(1)


@needs_node
def test_the_light_layer_sits_over_the_figures_and_under_the_labels(tmp_path):
    consts = "".join(f"const {k} = {json.dumps(v)};\n" for k, v in {"E": ENTRY, "READS": reads()}.items())
    o = node(tmp_path, consts + LIGHT_ORDER)
    blocks = (INTERFACE / "css" / "blocks.css").read_text(encoding="utf-8")
    screens = CSS.read_text(encoding="utf-8")
    zmap = _rule(blocks, ".wb-blk-wl-map")
    assert "z-index: 8000" in zmap and "mix-blend-mode: multiply" in zmap and "pointer-events: none" in zmap
    assert "z-index: -1" in _rule(blocks, ".wb-blk-wl-sky")
    assert "display: none" in _rule(blocks, ".wb-blk-wl-map[hidden]")
    assert "z-index: 9000" in _rule(screens, ".wb-scr-03-tab") and "z-index: 9500" in _rule(screens, ".wb-scr-03-roommark")
    assert "z-index: 9500" in _rule(blocks, ".wb-blk-wp-fig > .wb-blk-wp-ring") and "z-index: 10000" in blocks.split(".wb-blk-wp-fig > .wb-blk-wp-head, ")[1].split("}")[0]
    assert 2 * o["H"] + 1 < 8000, "every piece and figure picture sorts under the map"
    assert o["last"] == ["sky", "map"], "with nothing pointed or focused, the sky and the map are the last two children of the camera layer"
    ground = _rule(screens, ".wb-scr-03-world")
    assert "var(--wb-light-outside, transparent)" in ground and "background-blend-mode: multiply" in ground, "the ground past the picture is multiplied by the outside colour"


# --- the interior is the building view's world less the camera and the input (CW3, M17) --------------------------------------------------------------


IDENTITY = r"""
import "@FAKE@";
import { createBuildingWorld } from "@JS@/screens/building_view.js";
import * as W from "@JS@/app/world.js";
import { paintPlan } from "@JS@/app/dress.js";
const fnv = (text, seed = 2166136261) => { let h = seed >>> 0; for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; } return h; };
const hashBuf = (buf) => { let h = 2166136261; for (let i = 0; i < buf.data.length; i++) { h ^= buf.data[i]; h = Math.imul(h, 16777619) >>> 0; } return `${buf.w}x${buf.h}:${h}`; };
const KEEP = ["--wb-x", "--wb-y", "--wb-z", "--wb-w", "--wb-h", "--wb-cam-x", "--wb-cam-y", "--wb-cam-s", "--wb-light-outside"];
const dump = (n) => {
  if (n.isText) return `"${n.data}"`;
  const style = KEEP.filter((k) => k in n.style.props).map((k) => `${k}:${n.style.props[k]}`).join(";");
  const attrs = Object.keys(n.attrs).sort().map((k) => `${k}=${n.attrs[k]}`).join(",");
  return `<${n.tagName} ${attrs} {${style}}>${n.children.map(dump).join("")}</>`;
};
const shape = (n) => [...n.walk()].map((x) => `${x.tagName}.${x.cls().join(".")}@${x.style.props["--wb-z"] ?? ""}/${x.children.length}`);
const boards = [
  ["plain-desk", E, READS, null, "desk"],
  ["christmas-phone", E, READS, "christmas", "phone"],
  ["halloween-crowd", E, CROWD, "halloween", "desk"],
];
const out = {};
for (const [name, entry, reads, dress, layout] of boards) {
  const painted = [];
  const paint = (d, p) => { const b = paintPlan(d, p); painted.push(hashBuf(b)); return b; };
  paint.occluders = (d, p) => { const list = paintPlan.occluders(d, p); for (const o of list) painted.push(`${o.id}:${hashBuf(o.buf)}`); return list; };
  paint.glass = paintPlan.glass;
  const w = createBuildingWorld({ layout, paint, clock: { raf: () => 0, caf: () => {}, now: () => 0, reduced: () => true, wall: () => Date.UTC(2026, 0, 15, 23, 0), hour: () => 23 } });
  w.setMeasure(() => ({ w: 1280, h: 720, insets: { top: 0, right: 0, bottom: 0, left: 0 } }));
  const world = W.worldOf({ entry, reads, dress });
  world.light = { mode: "night", offset: 0 };
  w.set(world);
  out[name] = { painted: fnv(painted.join("|")), count: painted.length, dom: fnv(dump(w.el)), shape: fnv(shape(w.el).join("|")), nodes: shape(w.el).length };
}
console.log(JSON.stringify(out));
"""


def identity_body() -> str:
    from test_interface_app_world import crowd

    consts = {"E": ENTRY, "READS": reads(), "CROWD": reads(agents=crowd())}
    return "".join(f"const {k} = {json.dumps(v)};\n" for k, v in consts.items()) + IDENTITY


TWO_DIFFERENCES = r"""
import "@FAKE@";
import * as W from "@JS@/app/world.js";
import { paintPlan } from "@JS@/app/dress.js";
import { outsideGeo } from "@JS@/office/art/decor/scenes.js";
import { glassOf } from "@JS@/office/building/paint.js";
import { ROWS } from "@JS@/office/dress/calendar.js";
import { interiorPainter } from "@JS@/app/dress.js";
const UNDER = [0x8c, 0x85, 0x78];
const out = {};
for (const dress of [null, ...ROWS.map((r) => r.id)]) {
  const plan = W.worldOf({ entry: E, reads: READS, dress }).plan;
  const whole = paintPlan(dress, plan);
  const alone = paintPlan.interior(dress, plan);
  const at = outsideGeo(plan.w, plan.h).BUILDING;
  const glass = glassOf(plan);
  const inGlass = (x, y) => glass.some((g) => x >= g.x && x < g.x + g.w && y >= g.y && y < g.y + g.h);
  // the dusk grade skips the inside of the building, never its 8 px side walls and its 12 px south row (`office/art/decor/dresses.js`)
  const ring = (x, y) => !(x >= 8 && x < plan.w - 8 && y >= 0 && y < plan.h - 12);
  const n = { size: [alone.w, alone.h], plan: [plan.w, plan.h], opaque: 0, opaqueDiffer: 0, clear: 0, underFill: 0, underOther: 0, duskedRing: 0, duskedInside: 0, glassDiffer: 0, again: paintPlan.interior(dress, plan) === alone && interiorPainter(dress, plan) === alone && interiorPainter.occluders === paintPlan.occluders && interiorPainter.glass === paintPlan.glass };
  for (let y = 0; y < alone.h; y++) {
    for (let x = 0; x < alone.w; x++) {
      const i = (y * alone.w + x) * 4;
      const j = ((y + at.y) * whole.w + (x + at.x)) * 4;
      const a = alone.data[i + 3];
      const same = [0, 1, 2, 3].every((c) => alone.data[i + c] === whole.data[j + c]);
      if (inGlass(x, y)) { if (!same) n.glassDiffer += 1; continue; }
      if (a === 255) { n.opaque += 1; if (!same) n.opaqueDiffer += 1; continue; }
      if (a !== 0) continue;
      n.clear += 1;
      if (whole.data[j] === UNDER[0] && whole.data[j + 1] === UNDER[1] && whole.data[j + 2] === UNDER[2] && whole.data[j + 3] === 255) n.underFill += 1;
      else if (ring(x, y)) n.duskedRing += 1;
      else n.duskedInside += 1;
    }
  }
  out[dress || "plain"] = n;
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_interior_alone_differs_from_the_buildings_picture_in_exactly_two_ways_and_neither_shows_in_its_pixels(tmp_path):
    """The spec (M17) names two differences: the picture lays the interior over the outside's `#8c8578` fill, and the Halloween dusk grade reaches the 8 px side walls
    and the 12 px south row beneath it. Both are the outside's, drawn before the interior goes over them; the interior is opaque outside its glass, so neither shows in
    a pixel. The test asserts that: every pixel of the interior is the picture's, for the plain day and every dress of the calendar."""
    out = node(tmp_path, f"const E = {json.dumps(ENTRY)};\nconst READS = {json.dumps(reads())};\n" + TWO_DIFFERENCES)
    assert "plain" in out and {"christmas", "halloween"} <= set(out) and len(out) >= 9, "every dress of the calendar is checked"
    for name, n in out.items():
        assert n["size"] == n["plan"], "the interior alone is footprint-sized: no outside around it"
        assert n["again"], "it is kept like the other pictures"
        assert n["opaque"] > 400000, "the check is not vacuous"
        assert n["opaqueDiffer"] == 0 and n["glassDiffer"] == 0, (name, "every pixel of the interior alone is the building picture's own, the glass clear in both")
        assert n["clear"] == 0, (name, "no pixel of the interior is clear outside its glass, so the under-fill and the dusk beneath it never show")
    dress = (INTERFACE / "js" / "app" / "dress.js").read_text(encoding="utf-8")
    interior = dress.split("function interiorOf(", 1)[1].split("paintPlan.interior", 1)[0]
    assert "outsideWith" not in interior and "outsideGeo" not in interior, "the interior alone has no outside"


# The pictures and the DOM of the wrapper, made before the extraction (the commit the sub-package was cut from) and after, for three boards on the file's harness (M17): the digests are
# FNV-1a hashes of what the painter returned (the building, the pieces) and of the element tree (tag, attributes, the camera's and the pieces' custom properties, children).
IDENTITY_GOLDEN = {
    "plain-desk": {"painted": 119306266, "count": 144, "dom": 2853441785, "shape": 4184282514, "nodes": 401},
    "christmas-phone": {"painted": 968510662, "count": 152, "dom": 2170211009, "shape": 1664607053, "nodes": 417},
    "halloween-crowd": {"painted": 2986085478, "count": 374, "dom": 1849809249, "shape": 3189965647, "nodes": 1186},
}


@needs_node
def test_the_wrapper_paints_and_builds_exactly_what_it_did_before_the_extraction(tmp_path):
    out = run_node(tmp_path, identity_body())
    assert out == IDENTITY_GOLDEN
    # the golden is not an empty tree: a board holds many nodes, and the crowd more than the plain one
    assert out["halloween-crowd"]["nodes"] > out["plain-desk"]["nodes"] > 300


INTERIOR_API = r"""
import "@FAKE@";
import { createInterior, twinEntries } from "@JS@/screens/building_view-interior.js";
import { createBuildingWorld } from "@JS@/screens/building_view.js";
import * as W from "@JS@/app/world.js";
import { paintPlan, interiorPainter } from "@JS@/app/dress.js";
let T = 0; let asked = 0; const frames = [];
const raf = (fn) => { asked++; frames.push(fn); return asked; }; const caf = () => {};
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
const clock = { raf, caf, now: () => T, reduced: () => false, wall: () => Date.UTC(2026, 0, 15, 23, 0), hour: () => 23 };
const paint = (d, p) => paintPlan(d, p);
paint.occluders = paintPlan.occluders; paint.glass = paintPlan.glass;
const out = {};
// --- with no hooks the interior draws at the model's scale and moves nothing
{
  const world = W.worldOf({ entry: E, reads: READS });
  const i = createInterior({ layout: "desk", paint, clock });
  i.set(world);
  out.bare = { cls: i.el.getAttribute("class"), layer: i.cam.getAttribute("class"), inEl: i.el.contains(i.cam), figures: i.stage.actors.size, drawn: world.figures.filter((f) => f.drawn && (f.look || f.kind === "owl")).length,
    twin: JSON.stringify(i.twinEntries()) === JSON.stringify(twinEntries(world)), entries: i.twinEntries().length > 5, noCamVars: i.cam.style.props["--wb-cam-x"] === undefined,
    showRoom: [i.showRoom(world.rooms[1].id), i.showRoom("nowhere")], showAgent: [i.showAgent("nobody")], pointIsNull: i.figurePoint("nobody") };
}
// --- the hooks: what the interior asks of the camera, and what it tells it
{
  const calls = [];
  const world = W.worldOf({ entry: E, reads: READS });
  let level = 2;
  const i = createInterior({ layout: "desk", paint, clock, handlers: { onAgent: (id) => calls.push(["onAgent", id]) },
    hooks: { camera: { level: () => level, following: () => null, focusAgent: (id, how) => calls.push(["focusAgent", id, how.follow]), focusRoom: (r) => calls.push(["focusRoom", r]),
      unfollow: () => calls.push(["unfollow"]), sync: (c) => calls.push(["sync", c.fresh, c.replanned, c.scale, c.building.w > 0]) }, frames: { tick: () => { calls.push(["tick"]); return false; } },
      figures: { opened: (id) => calls.push(["opened", id]) } } });
  i.set(world);
  const room = world.rooms.find((r) => r.id !== "reception" && r.at);
  const agent = world.figures.find((f) => f.drawn && f.look).id;
  i.showRoom(room.id); i.showAgent(agent);
  i.select(agent); i.select(agent); i.select(null);
  const again = { ...world, plan: { ...world.plan, key: "another" } };
  i.set(again);
  i.set(world);
  const node = i.el.querySelector(`[data-agent="${agent}"]`);
  const frame = i.roomFrame(room.id);
  out.hooks = { sync: calls.filter((c) => c[0] === "sync"), room: calls.find((c) => c[0] === "focusRoom")[1], roomIsFrame: JSON.stringify(calls.find((c) => c[0] === "focusRoom")[1]) === JSON.stringify(frame),
    focus: calls.filter((c) => c[0] === "focusAgent"), unfollow: calls.filter((c) => c[0] === "unfollow").length, selected: i.selected(), zoomPlaced: node.style.props["--wb-x"] !== undefined };
  tick(16); out.hooks.ticked = calls.some((c) => c[0] === "tick");
}
// --- place: the zoom the pieces are drawn at, and the box, for any p, on the desk and on the phone
out.place = {};
for (const layout of ["desk", "phone"]) {
  const world = W.worldOf({ entry: E, reads: READS });
  const i = createInterior({ layout, paint, clock, hooks: { camera: { level: () => 1 } } });
  i.set(world);
  const agent = world.figures.find((f) => f.drawn && f.look).id;
  const room = world.rooms.find((r) => r.id !== "reception" && r.at);
  const art = i.figurePoint(agent), box = i.roomFrame(room.id);
  const mid = { x: box.x + box.w / 2, y: box.y + box.h / 2 };
  const steps = [];
  for (const p of [2, 1, 0.5, 0.4, 0.25]) {
    i.place(p, 0.6);
    const fp = i.figurePoint(agent, true), rf = i.roomFrame(room.id, true);
    const k = Math.max(p, 0.5) * (p < 0.5 ? p / 0.5 : 1);
    // the tour lights the box under the room's tab (CW5b): the tab starts at the room's corner and carries the room's size, in the interior's pixels, so the room
    // is the tab's own box times the scale below the half zoom; the interior's own room frame must say the same
    const tab = i.el.querySelector(`[data-room="${room.id}"]`), f = p < 0.5 ? p / 0.5 : 1;
    const tabBox = { x: Number(String(tab.style.props["--wb-x"]).replace("px", "")) * f, y: Number(String(tab.style.props["--wb-y"]).replace("px", "")) * f, w: tab.roomSize.w * f, h: tab.roomSize.h * f };
    steps.push({ p, tabBox, frame: rf, cls: i.el.querySelector(".wb-scr-03-art").children[0].getAttribute("class"), a: i.el.style.props["--wb-int-a"], s: i.el.style.props["--wb-int-s"], inline: [i.el.style.props.opacity, i.el.style.props.scale],
      boxW: rf.w / box.w, boxP: fp.x / i.figurePoint(agent).x, k, pick: i.pick(i.el, { x: mid.x * p, y: mid.y * p }, true) });
  }
  const el = i.stage.actors.get(agent).figure.el;
  out.place[layout] = { art, steps, isInterior: i.el.getAttribute("class").includes("is-interior"), pickAgent: i.pick(el, { x: 0, y: 0 }), pickPlain: i.pick(i.el, mid), pickTwin: i.pick(i.el.querySelector(".wb-scr-03-twin"), mid),
    twinIn: i.inTwin(i.el.querySelector(".wb-scr-03-twin")), pickNothing: i.pick(i.el, { x: -5, y: -5 }) };
}
// --- twin: false leaves the list out; a ready painter hands the same pictures
{
  const world = W.worldOf({ entry: E, reads: READS });
  const i = createInterior({ layout: "desk", paint: interiorPainter, clock, twin: false });
  i.set(world);
  const plan = world.plan;
  out.many = { twin: i.el.querySelector(".wb-scr-03-twin"), cls: i.el.getAttribute("class"), inTwin: i.inTwin(i.el), art: i.el.querySelector(".wb-scr-03-art").children[0].getAttribute("width"), planW: plan.w, entries: i.twinEntries().length > 5 };
}
// --- shown and sleep: no frame while the interior is out of sight
{
  const world = W.worldOf({ entry: E, reads: READS });
  let on = true;
  const i = createInterior({ layout: "desk", paint, clock, shown: () => on });
  i.set(world);
  const running = () => i.stage.stats().running;
  const shownAtFirst = running();
  on = false; tick(2000); tick(2000); tick(2000);
  const hidden = running();
  on = true; i.wake();
  const woken = running();
  i.sleep(); tick(2000); tick(2000); tick(2000);
  const slept = running();
  i.wake();
  const wokenAgain = running();
  i.dispose();
  out.sleep = { shownAtFirst, hidden, woken, slept, wokenAgain };
}
// --- a sleeping interior does not fade its light either (the light's loop is hidden with the stage)
{
  const world = W.worldOf({ entry: E, reads: READS });
  world.light = { mode: "night", offset: 0 };
  const day = (await import("@JS@/office/daylight.js")).ambientAt(12);
  let on = true;
  const i = createInterior({ layout: "desk", paint, clock: { ...clock, reduced: () => false }, shown: () => on, start: day });
  i.set(world);
  const first = i.light().ambient.night;
  on = false; i.sleep();
  for (let k = 0; k < 6; k++) tick(400);
  const asleep = i.light().ambient.night;
  on = true; i.wake();
  for (let k = 0; k < 8; k++) tick(400);
  out.fade = { first, asleep, awake: i.light().ambient.night };
}
// --- the wrapper hands the same interior the camera: following, level and the guard reach the camera control
{
  const world = W.worldOf({ entry: E, reads: READS });
  const w = createBuildingWorld({ layout: "desk", paint, clock });
  w.setMeasure(() => ({ w: 1200, h: 800, insets: { top: 0, right: 0, bottom: 0, left: 0 } }));
  w.set(world);
  const agent = world.figures.find((f) => f.drawn && f.look).id;
  w.select(agent);
  out.wrapper = { following: w.following(), shows: [w.showAgent(agent), w.showAgent("nobody"), w.showRoom(world.rooms[2].id), w.showRoom("nowhere")], camVar: w.el.querySelector(".wb-scr-03-cam").style.props["--wb-cam-s"] !== undefined };
  w.select(null);
  out.wrapper.after = w.following();
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_createinterior_draws_alone_with_no_hooks_and_asks_the_camera_through_its_hooks(tmp_path):
    from test_interface_app_world import crowd  # noqa: F401

    out = run_node(tmp_path, f"const E = {json.dumps(ENTRY)};\nconst READS = {json.dumps(reads())};\n" + INTERIOR_API)
    bare = out["bare"]
    assert bare["cls"] == "wb-scr-03-world is-desk" and bare["layer"] == "wb-scr-03-cam" and bare["inEl"] and bare["noCamVars"], "no camera is its own: the layer is there, untransformed"
    assert bare["figures"] == bare["drawn"] > 0 and bare["twin"] and bare["entries"]
    assert bare["showRoom"] == [True, False] and bare["showAgent"] == [False] and bare["pointIsNull"] is None
    hooks = out["hooks"]
    assert hooks["sync"][0][:4] == ["sync", True, False, 2], "the first set tells the camera it is a new building"
    assert ["sync", False, True, 2, True] in hooks["sync"] and ["sync", False, True, 2, True] != hooks["sync"][0], "another plan of the same project is a replan"
    assert hooks["roomIsFrame"] and hooks["room"]["w"] > 0, "showRoom hands the camera the room's frame in art pixels"
    assert hooks["focus"] == [["focusAgent", hooks["focus"][0][1], False], ["focusAgent", hooks["focus"][0][1], True]], "showAgent does not follow, the drawer's opening does (once)"
    assert hooks["unfollow"] == 1 and hooks["selected"] is None, "closing the drawer ends the follow, once"
    assert hooks["zoomPlaced"] and hooks["ticked"], "the pieces are placed at the camera's level and the stage's frame calls the camera's step"
    for layout, placed in out["place"].items():
        assert placed["isInterior"], "an interior that is placed wears the modifier class its rule reads"
        for step in placed["steps"]:
            p = step["p"]
            assert step["a"] == "0.6" and step["s"] == str(1 if p >= 0.5 else p / 0.5) and step["inline"] == [None, None], (layout, p, "custom properties only, no inline opacity or scale")
            assert step["cls"] == {2: "wb-blk-art is-x2", 1: "wb-blk-art is-x1"}.get(p, "wb-blk-art is-xhalf"), (layout, p, "the pieces are drawn at the placed zoom, never below the half zoom, whatever the camera's level says")
            assert abs(step["boxW"] - p) < 1e-9 and abs(step["boxP"] - p) < 1e-9, (layout, p, "the box is footprint times p, in the container's pixels")
            assert all(abs(step["tabBox"][k] - step["frame"][k]) <= 1.5 for k in "xywh"), (layout, p, "the room's tab starts at the room's corner and carries its size: the box the tour lights is the room's rectangle", step["tabBox"], step["frame"])
            assert step["pick"]["type"] == "room", (layout, p, "a pick in the container's pixels finds the room")
        assert placed["pickAgent"]["type"] == "agent" and placed["pickTwin"] is None and placed["twinIn"] and placed["pickNothing"] is None
    many = out["many"]
    assert many["twin"] is None and "is-interior" in many["cls"] and many["inTwin"] is False and many["entries"], "twin: false leaves the list out; the entries are still there"
    assert int(many["art"]) == many["planW"], "the ready painter draws the interior alone, footprint-sized"
    assert out["sleep"] == {"shownAtFirst": True, "hidden": False, "woken": True, "slept": False, "wokenAgain": True}, "an interior that is not shown, or asleep, draws no frame until it is woken"
    fade = out["fade"]
    assert fade["asleep"] == fade["first"] and fade["awake"] > fade["first"], "the light fades only while the interior is awake"
    wrapper = out["wrapper"]
    assert wrapper["following"] is not None and wrapper["shows"] == [True, False, True, False] and wrapper["camVar"] and wrapper["after"] is None
