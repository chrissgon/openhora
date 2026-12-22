"""Tests of SCREEN-25 Guided tour (interface/js/screens/guided_tour.js and its demo, interface/demo/screen-guided_tour.js): the building view's chrome
composed by the frames with the tour over it, the owl's bubble (UB-13) at step 2 of 5 under a spotlight on the inbox icon, on a computer (s25-c) and on
the phone (s25-p), in a layer of the tour's own over the frame's overlay; Back, Next, Finish and Close calling the handlers; the tour ended with no step;
the named targets, each found on the real screens that draw it; the bubble's placement; the Escape the tour takes first; and the screen's section of
css/screens.css. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_guided_tour.py
"""
from __future__ import annotations

import json
import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

CSS = INTERFACE / "css" / "screens.css"
STEP_TEXT = "Everything that waits for you is counted here."


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


FRAMES = r"""
import "@FAKE@";
import { frames, STEP } from "@DEMO@/screen-guided_tour.js";
// the fake document splits a selector at its spaces, so a label with spaces is matched by filtering
const labelled = (root, selector, label) => Array.from(root.querySelectorAll(selector)).filter((n) => n.attrs["aria-label"] === label);
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const read = (id) => {
  const el = drawn[id].el;
  const overlay = el.querySelector(".wb-scr-overlay");
  const layer = el.querySelector(".wb-scr-25-layer");
  const spot = layer.children[0];
  const lit = spot.children[0];
  const bubble = lit.querySelector('[role="dialog"]');
  const buttons = bubble.querySelectorAll("button");
  return {
    caption: drawn[id].caption, cls: el.attrs.class, overlay: overlay.attrs.class, hidden: overlay.hidden, spot: spot.attrs.class, layer: layer.attrs.class,
    spotHidden: spot.hidden, layerIn: layer.parent === el,
    lit: [lit.children[0].attrs.class, lit.children[1].attrs.class, lit.children[2] === bubble],
    bubble: bubble.attrs.class, label: bubble.attrs["aria-label"], owl: bubble.querySelector('[role="img"]').attrs["aria-label"],
    text: bubble.querySelector("p").textContent, textCls: bubble.querySelector("p").attrs.class,
    buttons: Array.from(buttons).map((b) => [b.attrs["aria-label"] || b.textContent, "disabled" in b.attrs]),
    count: bubble.textContent.includes("2 of 5"),
    inbox: labelled(el, "button", "Waiting for you, 4 decisions").length,
    ground: el.querySelectorAll(".ground").length,
    toasts: labelled(el, "[role=region]", "Decisions waiting").map((t) => t.children.length),
    words: ["Northwind site", "Add the pricing page", "2 of 5 steps done", "now in Engineering", "Ada", "Bruno", "Clara"].filter((w) => !el.textContent.includes(w)),
  };
};
console.log(JSON.stringify({ ids: Object.keys(drawn), desk: read("s25-c"), phone: read("s25-p"), step: STEP }));
"""


@needs_node
def test_the_demo_draws_both_frames_of_the_board(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["ids"] == ["s25-c", "s25-p"], "SCREEN-25 registers no view and no holiday frame"
    assert out["step"] == {"step": 2, "count": 5, "text": STEP_TEXT, "target": "top.inbox"}
    for key, caption in (("desk", "1440 px, step 2 of 5"), ("phone", "390 px, step 2 of 5")):
        f = out[key]
        assert f["caption"] == caption
        assert "wb-scr-25-on" in f["cls"].split(), "the tour lifts the toasts over its layer"
        assert f["layer"] == "wb-scr-25-layer" and f["layerIn"] is True, "the spotlight and the bubble stand in the tour's own layer, in the frame"
        assert f["overlay"] == "wb-scr-overlay" and f["hidden"] is True, "the frame's overlay slot is left alone"
        assert f["spotHidden"] is False, "the step's element is found, so its spot is shown"
        assert f["lit"] == ["wb-scr-25-hole", "wb-blk-tour-ring", True], "the block's spotlight round the screen's box over the icon, the bubble added to it"
        assert f["label"] == "Tour, step 2 of 5" and f["owl"] == "Reception, idle" and f["text"] == STEP_TEXT and f["count"]
        assert f["buttons"] == [["Close", False], ["Back", False], ["Next", False]], "Close, Back and Next, none disabled at step 2"
        assert f["inbox"] == 1, "the lit element is the real inbox icon with its count of four, never a copy"
        assert f["ground"] == 1, "the world is the backdrop the page passes"
        assert f["words"] == [], "the chrome is the building view's"
    assert out["desk"]["spot"] == "wb-scr-25-spot" and out["phone"]["spot"] == "wb-scr-25-spot", "the spot carries no layout class: it is placed by custom properties"
    assert out["desk"]["bubble"].split() == ["wb-blk", "pui-card", "wb-blk-tour-bubble", "is-below", "wb-scr-25-bb"], "the bubble hangs under the icon"
    assert out["phone"]["bubble"].split() == ["wb-blk", "pui-card", "wb-blk-tour-bubble", "is-below", "is-phone", "wb-scr-25-bb"], "on the phone it takes the column's width"
    assert "is-focus" in out["desk"]["textCls"] and "is-focus" not in out["phone"]["textCls"], "s25-c draws the focus on the text; s25-p does not"
    assert out["desk"]["toasts"] == [1] and out["phone"]["toasts"] == [0], "one decision toast on the computer, none on the phone, as the boards draw"


STEPS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/guided_tour.js";
import { CHROME, agentLook } from "@DEMO@/screens-data.js";
// the fake document splits a selector at its spaces, so a label with spaces is matched by filtering
const labelled = (root, selector, label) => Array.from(root.querySelectorAll(selector)).filter((n) => n.attrs["aria-label"] === label);
const backdrop = () => document.createElement("div");
const calls = [];
const tour = { onBack: () => calls.push("back"), onNext: () => calls.push("next"), onFinish: () => calls.push("finish"), onClose: () => calls.push("close") };
const screen = createScreen({ layout: "desk", backdrop, agentLook, handlers: { tour } });
const bubble = () => screen.tour.el;
const view = () => ({ label: bubble().attrs["aria-label"], next: screen.tour.parts.next.textContent, back: "disabled" in screen.tour.parts.back.attrs,
  count: screen.tour.parts.count.textContent, text: screen.tour.parts.text.textContent, focus: document.activeElement === screen.tour.parts.text,
  layer: screen.layer.parent === screen.el, on: screen.el.classList.contains("wb-scr-25-on") });
screen.set({ ...CHROME, tour: { step: 1, count: 5, text: "Every agent of the project is here.", target: "top.inbox" } });
const first = view();
screen.tour.parts.next.click();
screen.set({ ...CHROME, tour: { step: 2, count: 5, text: "Everything that waits for you is counted here.", target: "top.inbox" } });
const second = view();
screen.tour.parts.back.click();
screen.tour.parts.close.click();
screen.tour.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
screen.set({ ...CHROME, tour: { step: 5, count: 5, text: "Ada works here.", target: "top.inbox" } });
const last = view();
screen.tour.parts.next.click();
screen.set({ ...CHROME, tour: null });
const ended = { layer: screen.layer.parent === screen.el, hidden: screen.frame.overlay.hidden, kids: screen.frame.overlay.children.length,
  on: screen.el.classList.contains("wb-scr-25-on"), inbox: labelled(screen.el, "button", "Waiting for you, 4 decisions").length };
const phone = createScreen({ layout: "phone", backdrop, agentLook });
phone.set({ ...CHROME, tour: null });
const bare = { overlay: phone.frame.overlay.hidden, shell: "shell" in phone.frame, el: phone.el === phone.frame.el };
console.log(JSON.stringify({ first, second, last, ended, calls, bare, frameIsEl: screen.el === screen.frame.el }));
"""


@needs_node
def test_the_bubble_calls_the_handlers_and_the_tour_ends_with_no_step(tmp_path):
    out = node(tmp_path, STEPS)
    assert out["first"] == {"label": "Tour, step 1 of 5", "next": "Next", "back": True, "count": "1 of 5", "text": "Every agent of the project is here.",
                            "focus": True, "layer": True, "on": True}, "the first step: Back disabled, focus on the text"
    assert out["second"]["label"] == "Tour, step 2 of 5" and out["second"]["back"] is False and out["second"]["focus"] is True
    assert out["last"]["next"] == "Finish" and out["last"]["count"] == "5 of 5", "Next reads Finish on the last step"
    assert out["calls"] == ["next", "back", "close", "close", "finish"], "Next, Back, Close, Escape and Finish each call the caller's handler"
    assert out["ended"] == {"layer": False, "hidden": True, "kids": 0, "on": False, "inbox": 1}, "with no step the tour is gone, the chrome stays"
    assert out["bare"] == {"overlay": True, "shell": True, "el": True}
    assert out["frameIsEl"] is True


KEPT = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/guided_tour.js";
import { CHROME, agentLook } from "@DEMO@/screens-data.js";
const backdrop = () => document.createElement("div");
const STEP = { step: 2, count: 5, text: "Everything that waits for you is counted here.", target: "top.inbox" };
const out = {};
for (const layout of ["desk", "phone"]) {
  const screen = createScreen({ layout, backdrop, agentLook });
  screen.set({ ...CHROME, tour: STEP });
  const spot = screen.layer.children[0];
  const placed = spot.dropped || 0;
  screen.tour.parts.next.focus();
  // the chrome changes under the same step: a toast leaves, the inbox count moves
  screen.set({ ...CHROME, toasts: { ...CHROME.toasts, items: [] }, tour: STEP });
  screen.set({ ...CHROME, tour: { ...STEP } });
  const same = { dropped: (spot.dropped || 0) - placed, next: document.activeElement === screen.tour.parts.next, kept: screen.layer.children[0] === spot };
  // the next step keeps the spot in place too, and moves the focus onto the text
  screen.set({ ...CHROME, tour: { ...STEP, step: 3, text: "Your agents stand here." } });
  const next = { dropped: (spot.dropped || 0) - placed, text: document.activeElement === screen.tour.parts.text, hidden: spot.hidden };
  // a tour that ends and starts again puts the spot back
  screen.set({ ...CHROME, tour: null });
  screen.set({ ...CHROME, tour: STEP });
  const again = { kept: screen.layer.children[0] === spot, hidden: spot.hidden, in: screen.layer.parent === screen.el };
  out[layout] = { same, next, again };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_set_under_the_same_step_keeps_the_spot_in_the_page_and_the_focus_on_its_button(tmp_path):
    out = node(tmp_path, KEPT)
    for layout in ("desk", "phone"):
        f = out[layout]
        assert f["same"] == {"dropped": 0, "next": True, "kept": True}, f"{layout}: the spot is never taken out and put back, so Next keeps the focus"
        assert f["next"] == {"dropped": 0, "text": True, "hidden": False}, f"{layout}: the next step changes the bubble in place and focuses its text"
        assert f["again"] == {"kept": True, "hidden": False, "in": True}, f"{layout}: a new tour places the spot again"


# --- the stylesheet ---------------------------------------------------------------------------------------------------------------


def section() -> str:
    text = CSS.read_text(encoding="utf-8")
    start = text.index("/* --- SCREEN-25 Guided tour --- */\n")
    end = text.index("/* --- SCREEN-26 ", start)
    return text[start:end]


def test_the_section_is_present_one_line_rules_in_its_namespace_with_tokens_only():
    body = section()
    assert body.endswith("\n\n\n"), "the section keeps the two blank lines that end it"
    lines = [ln for ln in body.splitlines()[1:] if ln.strip()]
    assert len(lines) >= 5
    for line in lines:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-25-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\bwb-blk", line), f"a colour literal or a block class: {line!r}"


def test_the_spotlight_is_placed_by_custom_properties_in_a_layer_under_the_toasts():
    body = section()
    for rule in (
        ".wb-scr-25-layer { position: absolute; z-index: 6; inset: 0; pointer-events: none; }",
        '.wb-scr-25-on > [aria-label="Decisions waiting"] { z-index: 7; }',
        ".wb-scr-25-spot { position: absolute; left: var(--wb-scr-25-x, 0px); top: var(--wb-scr-25-y, 0px); pointer-events: none; }",
        ".wb-scr-25-hole { display: block; width: var(--wb-scr-25-w, var(--wb-control-h)); height: var(--wb-scr-25-h, var(--wb-control-h)); }",
        '.wb-scr-25-spot [role="dialog"] { pointer-events: auto; }',
        ".wb-scr-25-spot .wb-scr-25-bb { left: var(--wb-scr-25-bx, 0px); right: auto; width: var(--wb-scr-25-bw, 340px); }",
        ".wb-scr-25-spot .wb-scr-25-bb::before { left: var(--wb-scr-25-tx, 24px); right: auto; }",
        ".wb-scr-25-spot .wb-scr-25-bs { top: var(--wb-scr-25-by, 8px); width: var(--wb-scr-25-bw, 340px); }",
        ".wb-scr-25-spot .wb-scr-25-bs::before { top: var(--wb-scr-25-ty, 20px); }",
        ".wb-scr-25-spot .is-focus { outline: 2px solid var(--pui-theme); outline-offset: 2px; }",
    ):
        assert rule in body, f"the section holds {rule!r}"
    for gone in (".wb-scr-overlay", "is-desk", "is-phone", "wb-scr-25-pb"):
        assert gone not in body, f"{gone} is not a rule of the section any more: the layer replaces the overlay slot and the fixed icon places"


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-3) ------------------------------------------

HOSTED = r"""
import "@FAKE@";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/guided_tour.js";
import { STEP } from "@DEMO@/screen-guided_tour.js";
import { dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const nested = (frame) => frame.el.querySelectorAll(".wb-scr-desk").length + frame.el.querySelectorAll(".wb-scr-phone").length;
const out = {};
for (const layout of ["desk", "phone"]) {
  const calls = [];
  const frame = layout === "desk" ? dressDesk(createDesktopFrame({ backdrop, agentLook })) : dressPhone(createPhoneFrame({ backdrop, agentLook }));
  const before = frame.el.attrs.class;
  const s = createScreen({ frame, handlers: { tour: { onClose: () => calls.push("close") } } });
  s.set({ tour: STEP });
  const spot = s.layer.children[0];
  const placed = { spot: spot ? spot.attrs.class : null, place: frame.overlay.attrs.class, bubble: Boolean(spot) && spot.contains(s.tour.el),
    layer: s.layer.parent === frame.el, on: frame.el.classList.contains("wb-scr-25-on") };
  // another screen of the host holds the overlay: neither the start nor the end of the tour takes it
  const other = document.createElement("section");
  frame.setOverlay(other, "dialog");
  s.set({ tour: null });
  const kept = { other: frame.overlay.children[0] === other, on: frame.el.classList.contains("wb-scr-25-on"), layer: s.layer.parent === frame.el };
  frame.setOverlay(null);
  s.set({ tour: STEP });
  const again = s.layer.children[0] === spot && s.layer.parent === frame.el;
  s.set({ tour: null });
  out[layout] = { same: s.frame === frame && s.el === frame.el, nested: nested(frame), placed, kept, again, empty: frame.overlay.hidden,
    restored: frame.el.attrs.class === before, calls };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_given_a_frame_the_tour_stands_in_its_own_layer_and_leaves_the_overlay_alone(tmp_path):
    out = node(tmp_path, HOSTED)
    for layout in ("desk", "phone"):
        o = out[layout]
        assert o["same"] and o["nested"] == 0, f"{layout}: given a frame, the screen builds none and returns the frame it was given"
        assert o["placed"] == {"spot": "wb-scr-25-spot", "place": "wb-scr-overlay", "bubble": True, "layer": True, "on": True}, \
            f"{layout}: the spot and bubble in the layer, the overlay untouched"
        assert o["kept"] == {"other": True, "on": False, "layer": False}, f"{layout}: another screen in the overlay stays there through the start and the end"
        assert o["again"] and o["empty"] and o["restored"] and o["calls"] == [], f"{layout}: started again it stands there again; ended, the frame is as it was"


# --- the named targets, found on the real screens that draw them (M6) ------------------------------------------------------------

NAMES = ["top.inbox", "top.project", "list.card", "world.reception", "world.area", "world.figure", "world.archive", "world.control", "world.marker",
         "channel.details", "channel.senders", "archive.sources", "archive.new", "control.classes", "control.phones", "control.pair", "control.holders",
         "drawer.tab-profile", "drawer.profile", "drawer.tab-settings", "drawer.autonomy", "drawer.chains"]

TARGETS = r"""
import "@FAKE@";
import { TARGETS, scopeOf } from "@JS@/screens/guided_tour.js";
import { createScreen as channelPanel } from "@JS@/screens/channel_panel.js";
import { createScreen as connectionsPanel } from "@JS@/screens/control_connections.js";
import { createScreen as archivePanel } from "@JS@/screens/archive_panel.js";
import { createScreen as agentDrawer } from "@JS@/screens/agent_drawer.js";
import { createScreen as buildingView, buildingBackdrop } from "@JS@/screens/building_view.js";
import { TELEGRAM } from "@DEMO@/screen-channel_panel.js";
import { CONNECTIONS } from "@DEMO@/screen-control_connections.js";
import { ARCHIVE } from "@DEMO@/screen-archive_panel.js";
import { adaDrawer, CHAT_MEMORIES } from "@DEMO@/screen-agent_drawer-data.js";
import { NORTHWIND, EMPTY_WORLD, STATES } from "@DEMO@/screen-building_view-data.js";
import { paintBuilding } from "@DEMO@/screen-building_view.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const names = """ + json.dumps(NAMES) + r""";
const found = (frame, project = null) => { const scope = scopeOf(frame, project); return Object.fromEntries(names.map((n) => { const f = TARGETS[n](scope); return [n, f ? [f.el.tagName, f.world, f.room || null, f.agent || null] : null]; })); };
const only = (map, keys) => Object.fromEntries(keys.map((k) => [k, map[k]]));
const out = {};
for (const layout of ["desk", "phone"]) {
  const dress = (screen) => (layout === "desk" ? dressDesk(screen.frame) : dressPhone(screen.frame));
  const make = (create, model) => { const s = create({ layout, backdrop, agentLook }); dress(s); s.set(model); return s; };
  const channel = make(channelPanel, { channel: TELEGRAM });
  const connections = make(connectionsPanel, { connections: CONNECTIONS });
  const noPhones = make(connectionsPanel, { connections: { ...CONNECTIONS, phones: [] } });
  const archive = make(archivePanel, { archive: ARCHIVE });
  const readOnly = make(archivePanel, { archive: { ...ARCHIVE, canWrite: false } });
  const profile = make(agentDrawer, { drawer: adaDrawer("Profile"), chatMemories: CHAT_MEMORIES });
  const settings = make(agentDrawer, { drawer: adaDrawer("Settings"), chatMemories: CHAT_MEMORIES });
  // the page's own room ids (app/world.js): the Reception, the Archive and the control room beside an area's room and the break room
  const at = (x) => ({ x, y: 0 });
  const world = { ...NORTHWIND.world, rooms: [{ id: "reception", name: "Reception", agents: 1, at: at(10) }, { id: "place:archive", name: "Archive", agents: 0, at: at(100) },
    { id: "place:control", name: "Control room", agents: 0, at: at(200) }, { id: "place:break-room", name: "Break room", agents: 0, opens: false, at: at(300) },
    { id: "marketing", name: "Marketing", agents: 1, at: at(400) }] };
  const building = buildingView({ layout, backdrop: buildingBackdrop({ world, paint: paintBuilding }), agentLook });
  building.set({ ...NORTHWIND, world });
  const empty = buildingView({ layout, backdrop: buildingBackdrop({ world: EMPTY_WORLD, paint: paintBuilding }), agentLook });
  empty.set(STATES.find((s) => s[0] === "s3-c-empty")[2]);
  if (layout === "phone") building.frame.open("list");
  // the world finders look in the container of the route's project (R3-M8): the board's building stands in one
  building.frame.world.setAttribute("data-project", "p1");
  empty.frame.world.setAttribute("data-project", "p1");
  out[layout] = {
    channel: only(found(channel.frame), ["channel.details", "channel.senders", "archive.sources"]),
    connections: only(found(connections.frame), ["control.classes", "control.phones", "control.pair", "control.holders", "channel.details"]),
    noPhones: only(found(noPhones.frame), ["control.phones", "control.pair"]),
    archive: only(found(archive.frame), ["archive.sources", "archive.new"]),
    readOnly: only(found(readOnly.frame), ["archive.sources", "archive.new"]),
    profile: only(found(profile.frame), ["drawer.tab-profile", "drawer.tab-settings", "drawer.profile", "drawer.autonomy", "drawer.chains"]),
    settings: only(found(settings.frame), ["drawer.tab-profile", "drawer.tab-settings", "drawer.profile", "drawer.autonomy", "drawer.chains"]),
    chrome: only(found(building.frame), ["top.inbox", "top.project", "list.card"]),
    building: only(found(building.frame, "p1"), ["world.reception", "world.area", "world.figure", "world.archive", "world.control", "world.marker"]),
    empty: only(found(empty.frame, "p1"), ["world.area", "world.figure", "world.marker"]),
  };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_each_named_target_is_found_on_the_real_screens_that_draw_it(tmp_path):
    out = node(tmp_path, TARGETS)
    sect = ["SECTION", False, None, None]
    button = ["BUTTON", False, None, None]
    for layout in ("desk", "phone"):
        o = out[layout]
        assert o["channel"] == {"channel.details": sect, "channel.senders": sect, "archive.sources": None}, f"{layout}: the channel panel's two sections, and no other panel's"
        assert o["connections"] == {"control.classes": sect, "control.phones": sect, "control.pair": button, "control.holders": sect, "channel.details": None}
        assert o["noPhones"] == {"control.phones": sect, "control.pair": button}, f"{layout}: with no phone paired, Pair a phone is still found"
        assert o["archive"] == {"archive.sources": sect, "archive.new": button}
        assert o["readOnly"] == {"archive.sources": sect, "archive.new": None}, f"{layout}: without the write permission only the section is there"
        assert o["profile"] == {"drawer.tab-profile": button, "drawer.tab-settings": button, "drawer.profile": sect, "drawer.autonomy": None, "drawer.chains": None}
        assert o["settings"] == {"drawer.tab-profile": button, "drawer.tab-settings": button, "drawer.profile": None, "drawer.autonomy": sect, "drawer.chains": ["P", False, None, None]}
        assert o["chrome"] == {"top.inbox": button, "top.project": button, "list.card": sect}
        assert o["building"] == {"world.reception": ["DIV", True, "reception", None], "world.area": ["DIV", True, "marketing", None],
                                 "world.figure": ["DIV", True, None, "bruno"], "world.archive": ["DIV", True, "place:archive", None],
                                 "world.control": ["DIV", True, "place:control", None], "world.marker": None}
        assert o["empty"]["world.marker"] == ["SPAN", True, None, None] and o["empty"]["world.figure"] is None, f"{layout}: with no area agent the marker is lit"


TWO_BUILDINGS = r"""
import "@FAKE@";
import { TARGETS, scopeOf } from "@JS@/screens/guided_tour.js";
import { createScreen as buildingView } from "@JS@/screens/building_view.js";
import { agentLook } from "@DEMO@/screens-data.js";
// two building containers in the frame, B's ahead of A's in the document, each with a Reception, an area's room, the Archive and an agent; a label that carries a project's id too
const container = (id, extra = "") => {
  const box = document.createElement("div");
  box.setAttribute("class", "wb-scr-02-bld"); box.setAttribute("data-project", id);
  for (const room of ["reception", "marketing", "place:archive", "place:control"]) { const r = document.createElement("div"); r.setAttribute("data-room", room); r.setAttribute("data-owner", id); box.append(r); r.roomSize = { w: 100, h: 50 }; }
  const a = document.createElement("div"); a.setAttribute("data-agent", `${id}-agent`); a.setAttribute("data-owner", id); box.append(a);
  return box;
};
const out = {};
for (const layout of ["desk", "phone"]) {
  const holder = document.createElement("div");
  const first = container("B"), second = container("A");
  const label = document.createElement("div"); label.setAttribute("class", "wb-scr-02-blabel"); label.setAttribute("data-project", "A");
  holder.append(first, second, label);
  const screen = buildingView({ layout, backdrop: () => holder, agentLook });
  const frame = screen.frame;
  const of = (project) => { const scope = scopeOf(frame, project); return Object.fromEntries(["world.reception", "world.area", "world.figure", "world.archive", "world.control", "world.marker"].map((n) => {
    const f = TARGETS[n](scope); return [n, f ? [f.room || null, f.agent || null, f.el.getAttribute("data-owner"), f.size ? "size" : null] : null]; })); };
  // A's interior is asleep: its wrapper is hidden, and nothing of it is found
  const wrapper = document.createElement("div"); wrapper.setAttribute("hidden", "");
  const sleeper = container("C"); wrapper.append(...Array.from(sleeper.children)); sleeper.append(wrapper); holder.append(sleeper);
  out[layout] = { a: of("A"), b: of("B"), none: of(null), unknown: of("Z"), asleep: of("C") };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_worlds_finders_look_in_the_focused_buildings_container_only(tmp_path):
    out = node(tmp_path, TWO_BUILDINGS)
    for layout in ("desk", "phone"):
        o = out[layout]
        assert o["a"] == {"world.reception": ["reception", None, "A", "size"], "world.area": ["marketing", None, "A", "size"], "world.figure": [None, "A-agent", "A", None],
                          "world.archive": ["place:archive", None, "A", "size"], "world.control": ["place:control", None, "A", "size"], "world.marker": None}, \
            f"{layout}: with B's container ahead of A's in the document and the project A, every finder finds A's element, never B's (R3-M8); a room carries its own size, so the tour lights the room and not its tab"
        assert o["b"]["world.figure"] == [None, "B-agent", "B", None] and o["b"]["world.reception"][2] == "B", f"{layout}: and the project B finds B's"
        assert all(v is None for v in o["none"].values()), f"{layout}: with no project the world finders find nothing"
        assert all(v is None for v in o["unknown"].values()), f"{layout}: nor for a project no container holds"
        assert all(v is None for v in o["asleep"].values()), f"{layout}: a building whose interior wrapper is hidden shows nothing to light"


HIDDEN = r"""
import "@FAKE@";
import { TARGETS, scopeOf } from "@JS@/screens/guided_tour.js";
import { createDesktopFrame } from "@JS@/screens/frame.js";
import { dressDesk, agentLook } from "@DEMO@/screens-data.js";
const frame = dressDesk(createDesktopFrame({ backdrop: () => document.createElement("div"), agentLook }));
const before = TARGETS["list.card"](scopeOf(frame));
let node = before.el;
while (node.parent && node.parent !== frame.el) node = node.parent;
node.hidden = true;
const hidden = TARGETS["list.card"](scopeOf(frame));
node.hidden = false;
const shown = TARGETS["list.card"](scopeOf(frame));
const names = Object.keys(TARGETS);
console.log(JSON.stringify({ before: Boolean(before), hidden, shown: Boolean(shown), names }));
"""


@needs_node
def test_a_hidden_element_or_ancestor_gives_no_target(tmp_path):
    out = node(tmp_path, HIDDEN)
    assert out["before"] and out["hidden"] is None and out["shown"], "an element with a hidden ancestor is not found"
    assert sorted(out["names"]) == sorted(NAMES), "the screen's closed list has the 22 names"


# --- the bubble's side (M3, M4) --------------------------------------------------------------------------------------------------

PLACEMENT = r"""
import { placement } from "@JS@/screens/guided_tour.js";
const desk = { w: 1440, h: 900 };
const pick = (r) => ({ side: r.side, hole: r.hole, bw: r.bw, bx: r.bx, by: r.by, tx: r.tx, ty: r.ty });
const out = {
  bar: pick(placement({ box: { x: 1300, y: 12, w: 36, h: 36 }, area: desk, desk: true })),
  feed: pick(placement({ box: { x: 200, y: 760, w: 600, h: 100 }, area: desk, desk: true })),
  tall: pick(placement({ box: { x: 1000, y: 80, w: 380, h: 700 }, area: desk, desk: true })),
  cramped: pick(placement({ box: { x: 10, y: 80, w: 1420, h: 700 }, area: desk, desk: true })),
  toasts: pick(placement({ box: { x: 100, y: 100, w: 200, h: 40 }, area: desk, desk: true, obstacles: [{ x: 80, y: 150, w: 200, h: 40 }] })),
  narrow: pick(placement({ box: { x: 20, y: 100, w: 320, h: 100 }, area: { w: 360, h: 640 }, desk: false })),
  wide: pick(placement({ box: { x: 20, y: 100, w: 320, h: 100 }, area: { w: 800, h: 640 }, desk: false })),
  phoneTall: pick(placement({ box: { x: 20, y: 60, w: 320, h: 500 }, area: { w: 360, h: 640 }, desk: false })),
  head: pick(placement({ box: { x: 1000, y: 4, w: 380, h: 700 }, area: desk, desk: true })),
  measured: pick(placement({ box: { x: 100, y: 100, w: 100, h: 40 }, area: desk, desk: true, bubbleH: 300 })),
  nowhere: pick(placement({ box: { x: 400, y: 440, w: 100, h: 40 }, area: { w: 460, h: 520 }, desk: true, bubbleH: 400 })),
};
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_bubble_takes_the_side_with_room(tmp_path):
    out = node(tmp_path, PLACEMENT)
    assert out["bar"]["side"] == "below" and out["bar"]["bx"] == 1084 - 1300, "a top bar icon: below, the bubble held at the right gutter"
    assert out["feed"]["side"] == "above", "an element at the foot has no room under it: above"
    t = out["tall"]
    assert t["side"] == "left" and t["hole"] == {"x": 1000, "y": 80, "w": 380, "h": 700}, "a tall drawer section on a computer: beside it, the whole box lit"
    c = out["cramped"]
    assert c["side"] == "below" and c["hole"]["h"] == 300 and c["hole"]["w"] == 1420, "no room beside: lit at its head, a third of the frame high, the bubble under it"
    assert out["toasts"]["side"] == "right", "the sides that overlap the toast stack's box are passed over for the next"
    for key, width in (("narrow", 328), ("wide", 768)):
        o = out[key]
        assert o["side"] == "below" and o["bw"] == width and o["bx"] == 16 - 20, f"the phone's bubble is the frame's width less the gutters ({width})"
        assert 12 <= o["tx"] <= o["bw"] - 24, "the tail stays inside the bubble"
    assert out["phoneTall"]["side"] in ("below", "above") and out["phoneTall"]["hole"]["h"] == round(640 / 3), "on the phone a tall target is lit at its head, never beside"
    h = out["head"]
    assert h["side"] == "left" and h["by"] == 12 and h["ty"] == 23, "the tail on a side stays level with the element's head while the bubble is held inside the frame"
    assert out["measured"]["side"] in ("below", "above") and out["nowhere"]["side"] in ("below", "above"), "with no side free the one with more room is taken"


# --- scrolling inside the panel, never the world (B3) ----------------------------------------------------------------------------

SCROLL = r"""
import "@FAKE@";
import { createDesktopFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/guided_tour.js";
import { dressDesk, agentLook } from "@DEMO@/screens-data.js";
const box = (top, bottom) => () => ({ left: 0, top, right: 100, bottom, width: 100, height: bottom - top });
globalThis.getComputedStyle = (n) => ({ overflowY: n.overflowY || "visible" });
const frame = dressDesk(createDesktopFrame({ backdrop: () => document.createElement("div"), agentLook }));
const screen = createScreen({ frame });
screen.layer.getBoundingClientRect = () => ({ left: 0, top: 0, right: 1000, bottom: 800, width: 1000, height: 800 });
// a panel whose body scrolls, with a section above its top, or below its foot
const body = (top, bottom, at) => {
  const scroller = document.createElement("div");
  Object.assign(scroller, { overflowY: "auto", scrollHeight: 2000, clientHeight: 500, scrollTop: 300, getBoundingClientRect: box(100, 600) });
  const section = document.createElement("section");
  section.setAttribute("aria-label", "Sources");
  section.getBoundingClientRect = box(top, bottom);
  scroller.append(section);
  const panel = document.createElement("div");
  panel.append(scroller);
  frame.setOverlay(panel, "drawer");
  frame.overlay.getBoundingClientRect = box(0, 800);
  return scroller;
};
const step = (target) => ({ step: 1, count: 1, text: "x", target });
const results = {};
const above = body(50, 120);
screen.set({ tour: step("archive.sources") });
results.above = above.scrollTop;
screen.set({ tour: null });
const below = body(700, 760);
screen.set({ tour: step("archive.sources") });
results.below = below.scrollTop;
screen.set({ tour: null });
// a world element inside a scrolled box, and the top bar's inbox: nothing is scrolled
const world = document.createElement("div");
Object.assign(world, { overflowY: "auto", scrollHeight: 2000, clientHeight: 500, scrollTop: 0, getBoundingClientRect: box(0, 500) });
const room = document.createElement("div");
room.setAttribute("data-room", "reception");
room.getBoundingClientRect = box(900, 940);
world.append(room);
frame.el.append(world);
screen.set({ tour: step("world.reception") });
results.world = world.scrollTop;
screen.set({ tour: step("top.inbox") });
results.bar = [world.scrollTop, above.scrollTop, below.scrollTop];
console.log(JSON.stringify(results));
"""


@needs_node
def test_a_world_target_never_scrolls_its_boxes(tmp_path):
    out = node(tmp_path, SCROLL)
    assert out["above"] == 300 + (50 - 108), "a panel section above the body's top is brought 8 px inside by the body's scrollTop"
    assert out["below"] == 300 + 168, "one below its foot is raised by the overflow and 8 px"
    assert out["world"] == 0 and out["bar"] == [0, 242, 468], "a world target and a top bar target leave every scrollTop as it was"


# --- Escape is the tour's first -----------------------------------------------------------------------------------------------------

ESCAPE = r"""
import "@FAKE@";
import { createDesktopFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/guided_tour.js";
import { dressDesk, agentLook } from "@DEMO@/screens-data.js";
const frame = dressDesk(createDesktopFrame({ backdrop: () => document.createElement("div"), agentLook }));
const calls = [];
const screen = createScreen({ frame, handlers: { tour: { onClose: () => calls.push("close") } } });
const removed = [];
frame.el.removeEventListener = (type, fn, capture) => removed.push([type, capture]);
const press = (target) => { const event = { key: "Escape", target, defaultPrevented: false, stopped: false, preventDefault() { this.defaultPrevented = true; }, stopPropagation() { this.stopped = true; } };
  for (const fn of frame.el.listeners.keydown || []) fn(event); return event; };
const before = press(document.createElement("div"));
const none = calls.length;
screen.set({ tour: { step: 1, count: 2, text: "x", target: "top.inbox" } });
const drawer = document.createElement("section");
const taken = press(drawer);
const field = Object.assign(document.createElement("textarea"), { value: "typed text" });
const kept = press(field);
const empty = Object.assign(document.createElement("input"), { value: "" });
const emptied = press(empty);
screen.set({ tour: null });
const after = press(drawer);
console.log(JSON.stringify({ before: [before.defaultPrevented, none], taken: [taken.defaultPrevented, taken.stopped], kept: kept.defaultPrevented,
  emptied: emptied.defaultPrevented, calls, removed, after: after.defaultPrevented }));
"""


@needs_node
def test_escape_under_a_tour_is_the_tours_first(tmp_path):
    out = node(tmp_path, ESCAPE)
    assert out["before"] == [False, 0], "with no tour, a press is nobody's"
    assert out["taken"] == [True, True], "a press while the tour runs ends it before a focused drawer under it takes it"
    assert out["kept"] is False, "a focused field with typed text keeps its Escape"
    assert out["emptied"] is True and out["calls"] == ["close", "close"], "an empty field does not"
    assert ["keydown", True] in out["removed"] and out["after"] is False, "the capture listener is taken off when the tour ends"


# --- the lit box is the visible part of a panel's section (M2) -----------------------------------------------------------------

CLIP = r"""
import "@FAKE@";
import { createDesktopFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/guided_tour.js";
import { dressDesk, agentLook } from "@DEMO@/screens-data.js";
const box = (top, bottom) => () => ({ left: 0, top, right: 100, bottom, width: 100, height: bottom - top });
globalThis.getComputedStyle = (n) => ({ overflowY: n.overflowY || "visible" });
const frame = dressDesk(createDesktopFrame({ backdrop: () => document.createElement("div"), agentLook }));
const screen = createScreen({ frame });
screen.layer.getBoundingClientRect = () => ({ left: 0, top: 0, right: 1000, bottom: 800, width: 1000, height: 800 });
const props = {};
screen.layer.children[0].style.setProperty = (k, v) => { props[k] = v; };
// the drawer's body shows 100..600 of the layer; the section runs from 300 to 900, past the body's foot
const scroller = document.createElement("div");
Object.assign(scroller, { overflowY: "auto", scrollHeight: 2000, clientHeight: 500, scrollTop: 0, getBoundingClientRect: box(100, 600) });
const section = document.createElement("section");
section.setAttribute("aria-label", "Sources");
section.getBoundingClientRect = box(300, 900);
scroller.append(section);
const panel = document.createElement("div");
panel.append(scroller);
frame.setOverlay(panel, "drawer");
frame.overlay.getBoundingClientRect = box(0, 800);
screen.set({ tour: { step: 1, count: 1, text: "x", target: "archive.sources" } });
console.log(JSON.stringify({ y: props["--wb-scr-25-y"], h: props["--wb-scr-25-h"] }));
"""


@needs_node
def test_a_section_past_its_scroll_boxs_foot_is_lit_only_as_far_as_the_box_shows(tmp_path):
    out = node(tmp_path, CLIP)
    assert out == {"y": "300px", "h": "300px"}, "the lit box ends where the drawer's scrolling body ends (300 to 600), not where the section does"
