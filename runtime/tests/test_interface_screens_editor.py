"""Tests of SCREEN-23, the editor (interface/js/screens/editor.js, its demo interface/demo/screen-editor.js with its data screen-editor-data.js, and its
section of interface/css/screens.css), against the boards s23-c and s23-p: on a computer the Edit tab in the left list's place, the tile grid over the room,
the top bar and the feed dimmed and inert, the inbox icon and the toast live, the world controls without "Edit the office", no follow bar and no rail; on the
phone the building with no edit control. The controls: Cancel, "Back to the city" and Escape leave at once over a clean draft and open the discard dialog
over a changed one ("Keep editing" first, holding the focus; "Discard"), Escape while placing stops placing, nothing leaves while saving, and Save is refused
while the stored layout changed under the draft. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_editor.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

CSS = INTERFACE / "css" / "screens.css"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


# --- the demo's frames: what the boards draw -------------------------------------------------------------------------------------

FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-editor.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const desk = drawn["s23-c"].el, phone = drawn["s23-p"].el;
const cls = (n) => n ? n.attrs.class : null;
const kids = (n) => Array.from(n.children).map(cls);
const one = (root, sel) => root.querySelector(sel);
const labels = (root) => Array.from(root.querySelectorAll("button")).map((b) => b.attrs["aria-label"] || b.textContent);
const top = one(desk, ".wb-scr-top"), panel = one(desk, ".wb-scr-panel"), list = one(desk, ".wb-scr-23-list"), live = one(desk, ".wb-scr-23-live");
const room = one(desk, ".wb-scr-23-room");
const tab = list.children[0];
const tabs = Array.from(tab.querySelectorAll("[role=tab]")).map((t) => [t.textContent, t.attrs["aria-selected"]]);
const bar = Array.from(tab.querySelectorAll("button")).slice(4, 8).map((b) => [b.attrs["aria-label"] || b.textContent, "disabled" in b.attrs]);
const items = Array.from(tab.querySelectorAll("[role=group]")).find((g) => g.attrs["aria-label"] === "Pieces");
const controls = Array.from(desk.querySelectorAll("[role=group]")).find((g) => g.attrs["aria-label"] === "World controls");
const marks = room.children[0];
const overlay = Array.from(desk.children).find((n) => (n.attrs.class || "").startsWith("wb-scr-overlay"));
console.log(JSON.stringify({
  ids: Object.keys(drawn), captions: Object.values(drawn).map((f) => f.caption),
  desk: {
    cls: cls(desk), kids: kids(desk), world: kids(desk.children[0]),
    top: { inert: "inert" in top.attrs, dim: cls(top.children[top.children.length - 1]), text: top.textContent },
    panel: { inert: "inert" in panel.attrs, dim: cls(panel.children[panel.children.length - 1]), text: panel.textContent },
    tab: { label: tab.attrs["aria-label"], tabs, bar, text: tab.textContent, items: Array.from(items.children).map((b) => b.textContent),
      selects: Array.from(tab.querySelectorAll("select")).map((s) => s.attrs["aria-label"] || null) },
    marks: { box: marks.style.props, lines: marks.children.map((c) => [cls(c), c.style.props]) },
    controls: labels(controls),
    live: { kids: kids(live), inbox: one(live, ".wb-scr-23-inbox").children[0].attrs["aria-label"], text: live.textContent },
    overlayHidden: overlay.hidden, buttons: labels(desk), text: desk.textContent,
  },
  phone: { kids: kids(phone), buttons: labels(phone), text: phone.textContent },
}));
"""


@needs_node
def test_the_demo_draws_both_boards_with_their_captions(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["ids"] == ["s23-c", "s23-p"] and out["captions"][1] == "390 px, default"
    desk = out["captions"][0]
    assert desk.startswith("1440 px, default; ") and "where the board puts Engineering" in desk and "Break room" in desk, \
        "the caption says that the grid falls on the Break room, Engineering's art not being exported"


@needs_node
def test_s23_c_the_chrome_the_editor_keeps_and_the_parts_it_drops(tmp_path):
    d = node(tmp_path, FRAMES)["desk"]
    assert "has-follow" not in d["cls"] and "wb-scr-23-desk" in d["cls"] and "has-panel" in d["cls"]
    # no follow bar, no left list, no rail: the Edit tab stands in the list's place; the toasts are the screen's own, live above the dimming
    assert d["kids"][:2] == ["wb-scr-world", "wb-scr-top"] and not any(k and k.startswith(("wb-scr-follow", "wb-scr-list")) for k in d["kids"])
    assert d["kids"][-2:] == ["wb-scr-23-list", "wb-scr-23-live"]
    assert d["world"] == ["ground is-desk", "wb-scr-23-room"], "the caller's backdrop, the grid over it"
    assert not {"Ada, working", "Clara, idle", "Request 12, 5 steps. Show the steps"} & set(d["buttons"]), "no agent rail and no follow bar"
    assert d["kids"][2:5] == ["wb-blk pui-group-row wb-blk-wtools", "wb-scr-panel", "wb-scr-overlay"], "the world controls, the feed, the overlay slot"
    # the top bar and the feed's closed line are dimmed and inert
    assert d["top"]["inert"] and d["top"]["dim"] == "wb-scr-23-dim" and "Northwind site" in d["top"]["text"]
    assert d["panel"]["inert"] and d["panel"]["dim"] == "wb-scr-23-dim"
    assert "writing site/pricing.html" in d["panel"]["text"] and "3 new" not in d["panel"]["text"], "the feed's line, no pill"
    assert d["overlayHidden"], "no dialog while nothing changed"


@needs_node
def test_s23_c_the_edit_tab_as_the_board_draws_it(tmp_path):
    t = node(tmp_path, FRAMES)["desk"]["tab"]
    assert t["label"] == "Rooms, places and the editor"
    assert "Back to the city" in t["text"]
    assert t["tabs"] == [["Rooms", "false"], ["Places", "false"], ["Edit", "true"]]
    assert t["bar"] == [["Undo", True], ["Redo", True], ["Cancel", False], ["Save", True]], "nothing changed: Undo, Redo and Save disabled"
    for words in ("No changes yet", "Selected", "Select a piece in the room to move, rotate, recolour or remove it.", "Catalog19", "Room: Engineering",
                  "One tile at a time", "Paint floor"):
        assert words in t["text"], words
    assert t["items"][:4] == ["Desk", "Office chair", "Bookshelf", "Filing cabinet"] and len(t["items"]) == 19
    for words in ("All categories", "Marble", "Slot 4 (Engineering)"):
        assert words in t["text"], words


@needs_node
def test_s23_c_the_grid_stands_where_the_board_puts_the_engineering_room(tmp_path):
    m = node(tmp_path, FRAMES)["desk"]["marks"]
    assert m["box"] == {"--wb-x": "622px", "--wb-y": "248px", "--wb-c": "512px", "--wb-d": "384px"}
    assert len(m["lines"]) == 1, "the grid alone: nothing selected, nothing placed"
    assert m["lines"][0][1] == {"--wb-x": "32px", "--wb-y": "64px", "--wb-c": "448px", "--wb-d": "288px"}, "14 by 9 tiles of 32 px"


@needs_node
def test_s23_c_the_inbox_and_the_toast_stay_live_and_the_controls_lose_the_edit_control(tmp_path):
    d = node(tmp_path, FRAMES)["desk"]
    assert d["live"]["kids"][0] == "wb-scr-23-inbox" and d["live"]["inbox"] == "Waiting for you, 4 decisions"
    assert "Bruno needs you in Northwind site: effect" in d["live"]["text"] and "Answer" in d["live"]["text"]
    assert d["controls"] == ["Zoom out", "Zoom in", "Fit the world"], "the stack without \"Edit the office\""


@needs_node
def test_s23_p_the_editor_is_not_offered_on_the_phone(tmp_path):
    p = node(tmp_path, FRAMES)["phone"]
    assert p["kids"] == ["wb-blk wb-blk-phone", "wb-scr-overlay"], "the phone shell and the overlay slot, nothing of the editor"
    assert {"Ada, working", "Bruno, waiting for you", "Request 12, 5 steps. Show the steps"} <= set(p["buttons"]), "the building view's phone chrome"
    assert "Edit the office" not in p["buttons"] and "Back to the city" not in p["text"] and "No changes yet" not in p["text"]
    assert "Zoom out" in p["buttons"] and "Zoom in" in p["buttons"]
    for words in ("Add the pricing page", "2 of 5 steps done", "3 new", "writing site/pricing.html"):
        assert words in p["text"], words
    assert "needs you" not in p["text"], "the board draws no toast"


# --- the controls -------------------------------------------------------------------------------------------------------------------

CONTROLS = r"""
import "@FAKE@";
import { createScreen, offered } from "@JS@/screens/editor.js";
import { CLEAN, MARKS, BOOKSHELF } from "@DEMO@/screen-editor-data.js";
const calls = [];
const log = (name) => (...args) => calls.push([name, ...args]);
const editor = {};
for (const k of ["onLeave", "onAskDiscard", "onStopPlacing", "onSave", "onUndo", "onPick", "onTab"]) editor[k] = log(k);
const screen = createScreen({ layout: "desk", backdrop: () => document.createElement("div"),
  handlers: { editor, onKeep: log("onKeep"), onDiscard: log("onDiscard"), onInbox: log("onInbox") } });
const desk = screen.el;
const overlay = () => Array.from(desk.children).find((n) => (n.attrs.class || "").startsWith("wb-scr-overlay"));
const button = (words) => Array.from(desk.querySelectorAll("button")).find((b) => (b.attrs["aria-label"] || b.textContent) === words);
const tab = desk.querySelector(".wb-scr-23-list").children[0];
const escape = () => (tab.listeners.keydown || []).forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
const state = () => ({ cls: overlay().attrs.class, hidden: overlay().hidden, dialog: overlay().children.length ? overlay().children[0].attrs["aria-labelledby"] ? overlay().children[0].textContent : null : null,
  focus: document.activeElement ? document.activeElement.textContent : null });
const dirty = { ...CLEAN, phase: "dirty", undo: 3, redo: 0, selected: { mode: "selected", piece: BOOKSHELF } };
const out = {};
const step = (name, fn) => { calls.length = 0; fn(); out[name] = { calls: calls.map((c) => c[0]), ...state() }; };

screen.set({ editor: CLEAN, marks: MARKS });
step("cancelClean", () => button("Cancel").click());
step("backClean", () => button("Back to the city").click());
step("escapeClean", () => escape());
screen.set({ editor: dirty, marks: MARKS });
step("cancelDirty", () => button("Cancel").click());
step("keep", () => button("Keep editing").click());
step("backDirty", () => button("Back to the city").click());
step("discard", () => button("Discard").click());
step("escapeDirty", () => escape());
step("closeX", () => overlay().children[0].querySelector("button").click());
screen.set({ editor: { ...dirty, selected: { mode: "placing", piece: BOOKSHELF, refusal: null } }, marks: MARKS });
step("escapePlacing", () => escape());
screen.set({ editor: { ...dirty, phase: "saving" }, marks: MARKS });
step("cancelSaving", () => button("Cancel").click());
step("escapeSaving", () => escape());
screen.set({ editor: dirty, marks: MARKS });
step("save", () => button("Save").click());
screen.set({ editor: { ...dirty, notice: { kind: "base" } }, marks: MARKS });
step("saveRefused", () => button("Save").click());
step("loadOffered", () => {});
out.notice = tab.textContent.includes("The layout changed since you opened the editor. Nothing was written.");
step("inbox", () => desk.querySelector(".wb-scr-23-inbox").children[0].click());
step("pick", () => button("Desk").click());
// the model drives the dialog too: leaving opens it over a changed draft, false closes it, a clean draft never asks
step("modelOpen", () => screen.set({ editor: dirty, marks: MARKS, leaving: true }));
step("modelKeep", () => screen.set({ editor: dirty, marks: MARKS }));
step("modelClose", () => screen.set({ editor: dirty, marks: MARKS, leaving: false }));
step("modelClean", () => screen.set({ editor: CLEAN, marks: MARKS, leaving: true }));
screen.set({ editor: dirty, marks: { ...MARKS, tiles: [{ kind: "sel", col: 12, row: 0, w: 2 }], ring: { x: 412, y: 16, w: 72, h: 84 } } });
out.selectedMarks = desk.querySelector(".wb-scr-23-room").children[0].children.map((c) => c.attrs.class);
out.offered = [offered(899), offered(900), offered(1440)];
console.log(JSON.stringify(out));
"""


@needs_node
def test_leaving_a_clean_draft_leaves_at_once(tmp_path):
    out = node(tmp_path, CONTROLS)
    for step in ("cancelClean", "backClean", "escapeClean"):
        assert out[step]["calls"] == ["onLeave"] and out[step]["hidden"], step


@needs_node
def test_leaving_a_changed_draft_asks_with_keep_editing_first(tmp_path):
    out = node(tmp_path, CONTROLS)
    for step in ("cancelDirty", "backDirty", "escapeDirty"):
        s = out[step]
        assert s["calls"] == ["onAskDiscard"] and not s["hidden"] and s["cls"] == "wb-scr-overlay is-dialog", step
        assert s["dialog"].startswith("Discard the changes to the layout?") and s["dialog"].endswith("Keep editingDiscard"), step
        assert s["focus"] == "Keep editing", "the safe answer holds the focus"
    assert out["keep"]["calls"] == ["onKeep"] and out["keep"]["hidden"]
    assert out["discard"]["calls"] == ["onDiscard"] and out["discard"]["hidden"]
    assert out["closeX"]["calls"] == ["onKeep"] and out["closeX"]["hidden"], "Close keeps editing"


@needs_node
def test_escape_while_placing_stops_placing_and_nothing_leaves_while_saving(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["escapePlacing"]["calls"] == ["onStopPlacing"] and out["escapePlacing"]["hidden"]
    assert out["cancelSaving"]["calls"] == [] and out["escapeSaving"]["calls"] == [] and out["escapeSaving"]["hidden"]


@needs_node
def test_save_is_refused_while_the_stored_layout_changed(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["save"]["calls"] == ["onSave"]
    assert out["saveRefused"]["calls"] == [] and out["notice"]


@needs_node
def test_the_inbox_and_the_catalog_call_their_handlers(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["inbox"]["calls"] == ["onInbox"]
    assert out["pick"]["calls"] == ["onPick"]


@needs_node
def test_the_model_opens_and_closes_the_dialog(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert not out["modelOpen"]["hidden"] and out["modelOpen"]["focus"] == "Keep editing"
    assert not out["modelKeep"]["hidden"], "left out, the dialog stays as it stands"
    assert out["modelClose"]["hidden"] and out["modelClose"]["calls"] == []
    assert out["modelClean"]["hidden"], "a clean draft never asks"


@needs_node
def test_a_selected_piece_shows_its_footprint_and_brackets(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["selectedMarks"] == ["wb-blk-ed-lines", "wb-blk-ed-tile is-sel", "wb-blk-ed-ring"]


@needs_node
def test_the_editor_is_offered_from_900_px(tmp_path):
    assert node(tmp_path, CONTROLS)["offered"] == [False, True, True]


# --- its stylesheet section ----------------------------------------------------------------------------------------------------------


def section() -> str:
    text = CSS.read_text(encoding="utf-8")
    return re.search(r"(?ms)^/\* --- SCREEN-23 Editor --- \*/\n(.*?)(?=^/\* --- )", text).group(1)


def test_its_css_section_is_present_one_line_rules_in_its_namespace_tokens_only():
    body = section()
    rules = [line for line in body.splitlines() if line.strip()]
    assert len(rules) >= 5 and body.endswith("\n\n\n")
    for line in rules:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), line
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-23-" in selector, selector
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(", line), line
    assert "wb-blk" not in body
    for name in (".wb-scr-23-list", ".wb-scr-23-live", ".wb-scr-23-dim", ".wb-scr-23-room", ".wb-scr-23-inbox"):
        assert name + " {" in body, name
