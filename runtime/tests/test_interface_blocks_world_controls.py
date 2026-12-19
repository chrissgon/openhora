"""Tests of the world controls block (UB-03): the floating vertical stack of the computer's world (zoom out, zoom in, fit, "Edit the office" last, only
with `canEdit`), its tooltip, the + and - keys, its rules and icons, and its section of the gallery. Offline: Node and the shared fake document, and the
stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_world_controls.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

# Every rule of the UB-03 section, in order: (selector, declarations). The canvas's rule each stands for: openhora-bridge.css 164-165, 1896-1902, 2350.
RULES = [
    ('.wb-blk-wtools', 'position: absolute; right: var(--wb-edge); bottom: var(--wb-blk-wtools-bottom, var(--wb-edge)); z-index: 2; display: flex; flex-direction: column; gap: 4px;'),
    ('.wb-blk-wtools > *', 'border-radius: var(--pui-radius); margin: 0;'),
    ('.wb-blk-wtools .pui-btn', 'height: var(--wb-control-h); box-sizing: border-box; background-color: var(--wb-raised); box-shadow: var(--wb-elev);'),
    ('.wb-blk-wtools > .wb-blk-wtip', 'position: absolute; position-area: none; inset: auto; margin: 0; z-index: 4; right: calc(100% + 8px); bottom: calc(var(--wb-control-h) / 2); translate: 0 50%; box-sizing: border-box; width: max-content; max-width: min(20rem, 90vw); white-space: nowrap; background-color: var(--pui-bg); box-shadow: var(--wb-elev); font-size: 12px; line-height: 1.4; border-radius: var(--pui-radius);'),
    ('.wb-blk-wtools > .wb-blk-wtip::after', 'content: ""; position: absolute; right: -5px; top: 50%; translate: 0 -50%; width: 8px; height: 8px; box-sizing: border-box; background-color: var(--pui-bg); rotate: 45deg; border-right: 1px solid var(--pui-border); border-top: 1px solid var(--pui-border);'),
]

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the canvas's own drawings of the three new icons (UB-03 board), as files of icons/
ICONS = {
    "zoom-out": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/><path d="M8 11h6"/></svg>',
    "zoom-in": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/><path d="M11 8v6"/><path d="M8 11h6"/></svg>',
    "pencil": '<path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"/><path d="m15 5 4 4"/></svg>',
}

# The boards' words, verbatim: the accessible names in order (equal to the titles; the edit control has no title, its tooltip is the library's), the group's
# name and the tooltip.
LABELS = ["Zoom out", "Zoom in", "Fit", "Edit the office"]
GLYPHS = ["zoom-out", "zoom-in", "maximize", "pencil"]

STATES = ["ub-03/default", "ub-03/focus-zoom-in", "ub-03/no-layout-write", "ub-03/drawer-open", "ub-03/drawer-focus", "ub-03/drawer-edit-tip"]
CAPTIONS = {
    "ub-03/default": 'Default: the vertical stack in the column at the right edge: zoom out, zoom in, fit, then "Edit the office" as a pencil icon, last',
    "ub-03/focus-zoom-in": 'Focus-visible on "Zoom in" (keyboard)',
    "ub-03/no-layout-write": "Without layout-write: the edit button is not drawn, nothing says so",
    "ub-03/drawer-open": "A 380 px drawer open: the drawer opens 8 px left of the column and never under it; the stack stays in its column and does not move",
    "ub-03/drawer-focus": 'The stack in its column beside the drawer: focus-visible on "Zoom in" (keyboard)',
    "ub-03/drawer-edit-tip": 'The stack in its column beside the drawer: "Edit the office", focused by keyboard or hovered, shows the library\'s tooltip to its left',
}


def ub03_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-03 world controls --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules and the icons ---------------------------------------------------------------------------------------------------


def test_the_world_controls_rules():
    section = strip_comments(ub03_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert [ln.split(" {", 1)[0] for ln in lines] == [s for s, _ in RULES], "the section holds exactly the rules of the table, in order"
    for selector, text in RULES:
        assert rule(selector) == declarations(text), selector
    # the stack never moves when a panel opens: there is no shifted place, and the group stands at the edge's distance from the right
    css = CSS.read_text(encoding="utf-8")
    assert "is-shifted" not in css and "380px" not in section
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", section)


def test_the_three_new_icons_are_files_and_names():
    for name, shape in ICONS.items():
        assert (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8") == WRAPPER + shape + "\n", name
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name in (*ICONS, "maximize"):
        assert f'"{name}"' in listed
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base


def test_the_module_draws_with_icon_files_and_reaches_nothing():
    text = (BLOCKS / "world-controls.js").read_text(encoding="utf-8")
    assert "<svg" not in text and "innerHTML" not in text
    assert re.findall(r"""from\s+["']([^"']+)["']""", text) == ["../dom.js", "../frame/icons.js"]
    assert "location" not in text and "href" not in text, "the edit control calls its handler; the screen opens the route"


# --- the stack -----------------------------------------------------------------------------------------------------------------

STACK = r"""
import "@FAKE@";
import { createWorldControls, WORLD_CONTROLS } from "@JS@/blocks/world-controls.js";
const calls = [];
const c = createWorldControls({ onZoomOut: () => calls.push("out"), onZoomIn: () => calls.push("in"), onFit: () => calls.push("fit"), onEdit: () => calls.push("edit") });
const d = (n) => ({ tag: n.tagName, cls: n.attrs.class, type: n.attrs.type || null, label: n.attrs["aria-label"] || null, title: n.attrs.title || null,
  icon: n.children[0] && n.children[0].attrs ? n.children[0].attrs.class : null, iconHidden: n.children[0] && n.children[0].attrs ? n.children[0].attrs["aria-hidden"] : null,
  described: n.attrs["aria-describedby"] || null, tabindex: n.attrs.tabindex || null, role: n.attrs.role || null, id: n.attrs.id || null, hidden: n.hidden, text: n.textContent });
const kids = () => c.el.children.map(d);
const before = kids();
c.set({ canEdit: true });
const withEdit = kids();
c.set({ canEdit: true });
const again = c.el.children.length;
for (const b of c.el.children) if (b.tagName === "BUTTON") b.click();
c.set({ canEdit: false });
const without = kids();
const withoutText = c.el.textContent;
c.set({ canEdit: true });
const back = kids();
console.log(JSON.stringify({ root: { cls: c.el.attrs.class, role: c.el.attrs.role, label: c.el.attrs["aria-label"] }, before, withEdit, again, calls, without, withoutText, back,
  table: WORLD_CONTROLS.map((w) => [w.key, w.label, w.icon]) }));
"""


@needs_node
def test_the_stack_its_order_names_and_the_edit_control_only_with_can_edit(tmp_path):
    o = run_node(tmp_path, STACK)
    assert o["root"] == {"cls": "wb-blk pui-group-row wb-blk-wtools", "role": "group", "label": "World controls"}
    assert o["table"] == [["zoomOut", "Zoom out", "zoom-out"], ["zoomIn", "Zoom in", "zoom-in"], ["fit", "Fit", "maximize"], ["edit", "Edit the office", "pencil"]]
    # before any `set`, and with canEdit false: the three camera buttons only, and nothing says the edit control is missing
    for state in (o["before"], o["without"]):
        assert [b["label"] for b in state] == LABELS[:3]
    assert o["withoutText"] == ""
    buttons = o["withEdit"][:4]
    assert [b["label"] for b in buttons] == LABELS
    assert [b["title"] for b in buttons] == LABELS[:3] + [None], "the edit control carries no title: the browser's tooltip would stand beside the library's"
    for b, glyph in zip(buttons, GLYPHS):
        assert b["tag"] == "BUTTON" and b["type"] == "button" and b["cls"] == "pui-btn pui-outline pui-surface wb-blk-icon-btn"
        assert b["icon"] == f"wb-icon wb-icon-{glyph} wb-i16" and b["iconHidden"] == "true"
        assert b["tabindex"] is None, "the Tab order is the stack's order: zoom out, zoom in, fit, edit"
    tip = o["withEdit"][4]
    assert len(o["withEdit"]) == 5 and tip["tag"] == "SPAN" and tip["cls"] == "pui-tooltip wb-blk-wtip" and tip["role"] == "tooltip"
    assert tip["text"] == "Edit the office" and tip["hidden"] is True and tip["id"].startswith("wb-blk-wtip-")
    assert buttons[3]["described"] == tip["id"] and all(b["described"] is None for b in buttons[:3])
    assert o["again"] == 5, "a second set with canEdit adds nothing"
    assert o["calls"] == ["out", "in", "fit", "edit"]
    assert [b["label"] for b in o["back"][:4]] == LABELS and len(o["back"]) == 5


TIP = r"""
import "@FAKE@";
import { createWorldControls } from "@JS@/blocks/world-controls.js";
const c = createWorldControls({ onZoomOut() {}, onZoomIn() {}, onFit() {}, onEdit() {} });
c.set({ canEdit: true });
const edit = c.el.children[3], tip = c.el.children[4];
const fire = (type, ev = {}) => (edit.listeners[type] || []).forEach((fn) => fn(ev));
const seen = [];
fire("mouseenter"); seen.push(tip.hidden);
fire("mouseleave"); seen.push(tip.hidden);
edit.matches = (s) => s === ":focus-visible";      // focus from the keyboard
edit.focus(); fire("focus"); seen.push(tip.hidden);
fire("mouseenter"); fire("mouseleave"); seen.push(tip.hidden);   // a pointer passing over keeps the keyboard's tooltip
let stopped = false;
fire("keydown", { key: "Escape", stopPropagation() { stopped = true; }, preventDefault() {} }); seen.push(tip.hidden);
let stoppedAgain = false;
fire("keydown", { key: "Escape", stopPropagation() { stoppedAgain = true; }, preventDefault() {} });
fire("blur"); seen.push(tip.hidden);
edit.matches = () => false;                          // focus from a pointer press: no tooltip
fire("focus"); seen.push(tip.hidden);
fire("mouseenter"); c.set({ canEdit: false }); seen.push(tip.hidden);
console.log(JSON.stringify({ seen, stopped, stoppedAgain, others: c.el.children.map((b) => Object.keys(b.listeners)) }));
"""


@needs_node
def test_the_tooltip_shows_on_hover_and_keyboard_focus_and_escape_hides_it(tmp_path):
    o = run_node(tmp_path, TIP)
    assert o["seen"] == [False, True, False, False, True, True, True, True]
    assert o["stopped"] is True, "Escape that hides the tooltip stops there"
    assert o["stoppedAgain"] is False, "Escape with no tooltip shown goes on to the page (it closes the next layer)"
    assert o["others"] == [["click"]] * 3, "the camera buttons listen for their press only"


KEYS = r"""
import "@FAKE@";
import { zoomKeyOf } from "@JS@/blocks/world-controls.js";
const field = (tag, extra = {}) => ({ tagName: tag, ...extra });
const k = (key, extra = {}) => zoomKeyOf({ key, target: field("DIV"), ...extra });
console.log(JSON.stringify([
  k("+"), k("-"), k("="), k("0"), k("Enter"), k("+", { ctrlKey: true }), k("-", { metaKey: true }), k("+", { altKey: true }),
  k("+", { target: field("INPUT") }), k("-", { target: field("textarea") }), k("+", { target: field("SELECT") }), k("-", { target: field("DIV", { isContentEditable: true }) }),
  zoomKeyOf({ key: "+" }), zoomKeyOf({ key: "-", target: null }),
]));
"""


@needs_node
def test_plus_and_minus_zoom_outside_a_text_field(tmp_path):
    assert run_node(tmp_path, KEYS) == ["zoomIn", "zoomOut", None, None, None, None, None, None, None, None, None, None, "zoomIn", "zoomOut"]


# --- the gallery ---------------------------------------------------------------------------------------------------------------

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main);
const section = main.querySelector("#ub-03");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => {
    const group = cell.querySelector(".wb-blk-wtools");
    const world = cell.querySelector(".wb-gal-world");
    const drawer = cell.querySelector(".wb-gal-wdrawer");
    const tip = cell.querySelector(".wb-blk-wtip");
    return {
      state: cell.attrs["data-state"], caption: cell.querySelector("figcaption").textContent,
      inWorld: world.children.includes(group), worldLast: world.children[world.children.length - 1] === group,
      labels: group.children.filter((b) => b.tagName === "BUTTON").map((b) => b.attrs["aria-label"]),
      focus: group.children.filter((b) => b.cls().includes("is-focus")).map((b) => b.attrs["aria-label"]),
      drawer: drawer ? drawer.textContent : null, tip: tip ? !tip.hidden : null,
    };
  });
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_gallery_draws_every_state_of_the_boards(tmp_path):
    assert [s for s in EXPECTED_STATES if s.startswith("ub-03/")] == STATES
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["title"] == "UB-03 · World controls"
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = {c["state"]: c for c in o["cells"][mode]}
        assert list(cells) == STATES
        for state, c in cells.items():
            assert c["caption"] == CAPTIONS[state], state
            assert c["inWorld"] and c["worldLast"], "the stack is drawn over the world, after it"
        assert cells["ub-03/default"]["labels"] == LABELS and cells["ub-03/default"]["focus"] == [] and cells["ub-03/default"]["drawer"] is None
        assert cells["ub-03/focus-zoom-in"]["focus"] == ["Zoom in"]
        assert cells["ub-03/no-layout-write"]["labels"] == LABELS[:3] and cells["ub-03/no-layout-write"]["tip"] is None
        for state in ("ub-03/drawer-open", "ub-03/drawer-focus", "ub-03/drawer-edit-tip"):
            assert cells[state]["drawer"] == "drawer, 380 px" and cells[state]["labels"] == LABELS, state
        assert cells["ub-03/drawer-focus"]["focus"] == ["Zoom in"]
        assert cells["ub-03/drawer-edit-tip"]["focus"] == ["Edit the office"] and cells["ub-03/drawer-edit-tip"]["tip"] is True
        assert all(cells[s]["tip"] is False for s in STATES if s not in ("ub-03/drawer-edit-tip", "ub-03/no-layout-write"))


def test_the_gallery_places_the_drawer_left_of_the_column():
    css = (INTERFACE / "demo" / "gallery.css").read_text(encoding="utf-8")
    drawer = re.search(r"^\.wb-gal-wdrawer \{ (.*) \}$", css, re.M).group(1)
    assert "right: calc(var(--wb-edge) + var(--wb-rail-w) + var(--wb-rail-gap));" in drawer and "width: 380px;" in drawer, \
        "the drawer opens the rail's gap (8 px) left of the 46 px column, 70 px from the edge, by the page's tokens"
    world = re.search(r"^\.wb-gal-world \{ (.*) \}$", css, re.M).group(1)
    assert "position: relative;" in world and "width: 784px;" in world and "height: 416px;" in world and "overflow: hidden;" in world
