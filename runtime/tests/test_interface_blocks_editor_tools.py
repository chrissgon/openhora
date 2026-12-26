"""Tests of the editor tools block (UB-14): the left list while the editor is open (the header, the Edit tab's bar, status and notice lines, the
sections Selected, Catalog and Room), the discard dialog, the marks over the room, their rules and icons, the boards' copy, the keyboard and the
focus, and the block's section of the gallery. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_editor_tools.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, DEMO, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

MODULES = ["editor-model.js", "editor-fields.js", "editor-bar.js", "editor-head.js", "editor-catalog.js", "editor-selected.js", "editor-room.js",
           "editor-notice.js", "editor-dialog.js", "editor-marks.js", "editor-tab.js"]


def ub14_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-14 editor tools --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules -------------------------------------------------------------------------------------------------------------------

# The canvas's rules (openhora-bridge.css, the line each stands for), written in the block's namespace. The positions that only place a drawing on its
# board are left out; the static focus stand-in `.is-focus` is the gallery's.
RULES = {
    ".wb-blk-ed-list": "box-sizing: border-box; width: var(--wb-list-w); display: flex; flex-direction: column; background-color: var(--wb-raised); box-shadow: var(--wb-elev); color: var(--pui-text);",  # 227
    ".wb-blk-ed-list.is-placed": "position: absolute; z-index: 3; left: var(--wb-edge); top: calc(var(--wb-bar-h) + 2 * var(--wb-edge)); bottom: var(--wb-edge);",  # 1132, 1150
    ".wb-blk-ed-back": "width: 100%; min-height: var(--wb-control-h); justify-content: flex-start; padding: 0 8px;",  # 224
    ".wb-blk-ed-tab[aria-selected=\"true\"]": "border-bottom-color: var(--pui-theme); color: var(--pui-text); font-weight: 600;",  # 292
    ".wb-blk-ed-body": "display: flex; flex-direction: column; gap: 0; padding: 0; min-height: 0; flex: 1 1 auto; overflow: hidden;",  # 1104
    ".wb-blk-ed-bar": "display: flex; align-items: center; gap: 8px; padding: 8px 12px;",  # 1102
    ".wb-blk-ed-status": "display: flex; align-items: center; gap: 8px; min-height: 24px; padding: 0 12px 8px; border-bottom: 1px solid var(--pui-border);",  # 1103
    ".wb-blk-ed-scroll": "flex: 1 1 auto; min-height: 0; overflow-y: auto; scrollbar-width: thin; scrollbar-color: var(--pui-text-muted) transparent;",  # 1106, 1620, 1687
    ".wb-blk-ed-sec": "display: flex; flex-direction: column; gap: 10px; padding: 12px; border-top: 1px solid var(--pui-border); min-width: 0;",  # 1110
    ".wb-blk-ed-row2": "display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px;",  # 1114
    ".wb-blk-ed-reason": "margin: 0; font-size: 12px; line-height: 1.5; color: var(--pui-text-muted);",  # 1116
    ".wb-blk-ed-reason.is-error": "color: var(--pui-error-ink, var(--wb-ink-error));",  # 1117 (the vendored library has no ink token yet: OPEN-4; the fallback is the error ink of every block)
    ".wb-blk-ed-fld > small.is-error": "color: var(--pui-error-ink, var(--wb-ink-error));",
    ".wb-blk-ed-items": "display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px;",  # 1123
    ".wb-blk-ed-item": "box-sizing: border-box; height: auto; min-height: 112px; min-width: 0; padding: 8px 6px; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 6px; white-space: normal; text-align: center;",  # 1124
    ".wb-blk-ed-item-miss": "box-sizing: border-box; height: 84px; width: 100%; display: flex; align-items: center; justify-content: center; padding: 4px; border: 1px dashed var(--pui-border); border-radius: var(--pui-radius); color: var(--pui-text-muted); font-size: 11px; line-height: 1.3; text-align: center;",  # 1127
    ".wb-blk-ed-rot-cell.is-current": "border-color: var(--pui-theme); color: var(--pui-text); background-color: color-mix(in oklab, var(--pui-theme) 15%, transparent);",  # 1131
    ".wb-blk-ed-lines": "background-image: linear-gradient(to right, color-mix(in srgb, var(--wb-shadow-ink) 24%, transparent) 1px, transparent 1px), linear-gradient(to bottom, color-mix(in srgb, var(--wb-shadow-ink) 24%, transparent) 1px, transparent 1px); background-size: 32px 32px;",  # 1139
    ".wb-blk-ed-tile.is-ok": "background-color: color-mix(in srgb, var(--pui-success) 38%, transparent); outline: 2px solid var(--pui-success); outline-offset: -2px;",  # 1141
    ".wb-blk-ed-tile.is-bad": "background-color: color-mix(in srgb, var(--pui-error) 40%, transparent); outline: 2px solid var(--pui-error); outline-offset: -2px;",  # 1142
    ".wb-blk-ed-tile.is-sel": "background-color: color-mix(in srgb, var(--pui-theme) 22%, transparent); outline: 2px solid var(--pui-theme); outline-offset: -2px;",  # 1143
    ".wb-blk-ed-tile.is-brush": "outline: 2px solid var(--pui-theme); outline-offset: -2px;",  # 1144
    ".wb-blk-ed-ghost": "opacity: 0.6; image-rendering: pixelated;",  # 1145
    ".wb-blk-ed-br": "position: absolute; box-sizing: border-box; width: 12px; height: 12px; border: 0 solid var(--wb-select); filter: drop-shadow(1px 0 0 var(--wb-select-halo)) drop-shadow(-1px 0 0 var(--wb-select-halo)) drop-shadow(0 1px 0 var(--wb-select-halo)) drop-shadow(0 -1px 0 var(--wb-select-halo));",  # 785
    ".wb-blk-ed-dim": "position: absolute; z-index: 2; box-sizing: border-box; border-radius: var(--pui-radius); background-color: color-mix(in srgb, var(--wb-shadow-ink) 45%, transparent); pointer-events: none;",  # 1147
    ".wb-blk-ed-dialog": "box-sizing: border-box; width: var(--wb-panel-narrow); max-width: 100%; background-color: var(--wb-raised); box-shadow: var(--wb-elev); color: var(--pui-text);",  # 556
    ".wb-blk-ed-command": "box-sizing: border-box; display: flex; align-items: flex-start; gap: 8px; min-width: 0; padding: 6px 6px 6px 10px; border-radius: var(--pui-radius); background: var(--wb-sunken);",  # 452
}


def test_the_editor_rules_are_the_canvas_values():
    for selector, text in RULES.items():
        assert rule(selector) == declarations(text), selector


def test_the_section_is_one_line_rules_in_the_namespace_with_no_colour_literal():
    section = strip_comments(ub14_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert len(lines) >= len(RULES)
    for line in lines:
        assert re.fullmatch(r"\S.* \{ .*; \}", line), f"one rule on one line: {line!r}"
        for part in line.split(" {", 1)[0].split(","):
            assert part.strip().startswith(".wb-blk-ed-"), part
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", section)
    # the ink tokens are the library's (--pui-*-ink); the page's ink is only their fallback, as in every other block
    assert section.count("--wb-ink-") == len(re.findall(r"var\(--pui-[a-z]+-ink, var\(--wb-ink-[a-z]+\)\)", section))
    selectors = [ln.split(" {", 1)[0] for ln in lines]
    assert len(selectors) == len(set(selectors)), "each selector once"


def test_the_marks_are_placed_by_the_pages_position_properties_and_take_no_pointer():
    room = rule(".wb-blk-ed-room")
    assert room["pointer-events"] == "none" and room["left"] == "var(--wb-x)" and room["width"] == "var(--wb-c)"
    kids = rule(".wb-blk-ed-room > *")
    assert kids["position"] == "absolute" and kids["top"] == "var(--wb-y)" and kids["height"] == "var(--wb-d)"


# --- the icons ---------------------------------------------------------------------------------------------------------------------

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the boards' own drawings of the seven new icons, as files of icons/
ICONS = {
    "arrow-left": '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/></svg>',
    "undo-2": '<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5a5.5 5.5 0 0 1-5.5 5.5H11"/></svg>',
    "redo-2": '<path d="m15 14 5-5-5-5"/><path d="M20 9H9.5A5.5 5.5 0 0 0 4 14.5A5.5 5.5 0 0 0 9.5 20H13"/></svg>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>',   # the file UB-11 added first
    "rotate-cw": '<path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/></svg>',
    "trash-2": '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/></svg>',
    "grid-3x3": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/><path d="M9 3v18"/><path d="M15 3v18"/></svg>',
}


def test_the_seven_new_icons_are_files_classes_and_names():
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name, shape in ICONS.items():
        assert (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8") == WRAPPER + shape + "\n", name
    for name in (*ICONS, "pencil", "check", "circle-alert", "x"):
        assert f'"{name}"' in listed
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base


def test_the_modules_are_typed_draw_with_icon_files_and_reach_nothing():
    for name in MODULES:
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), name
        assert "<svg" not in text and "innerHTML" not in text and "location" not in text, name
        for target in re.findall(r"""from\s+["']([^"']+)["']""", text):
            assert target in ("../dom.js", "../frame/icons.js") or re.fullmatch(r"\./[a-z-]+\.js", target), f"{name} imports {target}"
    assert not re.findall(r"^import ", (BLOCKS / "editor-model.js").read_text(encoding="utf-8"), re.M), "the model is pure: it imports nothing"


# --- the model ---------------------------------------------------------------------------------------------------------------------

MODEL = r"""
import * as m from "@JS@/blocks/editor-model.js";
const pieces = [{ id: "a", name: "Desk", category: "Desks and seats", w: 2, h: 1 }, { id: "b", name: "Bookshelf", category: "Storage", w: 2, h: 1 },
  { id: "c", name: "Sofa", category: "Break room", w: 3, h: 1 }];
console.log(JSON.stringify({
  categories: m.CATEGORIES, floors: m.FLOOR_KINDS, facings: m.FACINGS, max: m.ROOM_MAX, undo: m.UNDO_MAX, width: m.EDITOR_MIN_WIDTH, saved: m.SAVED_MS,
  steps: [m.stepsLine(1), m.stepsLine(2), m.stepsLine(3)],
  facing: m.FACINGS.map(m.facingWord), next: m.FACINGS.map(m.nextFacing),
  size: m.sizeLine("Engineering", 2, 1),
  refusals: [m.refusalText({ kind: "taken", piece: "Desk" }), m.refusalText({ kind: "taken", piece: "Armchair" }), m.refusalText({ kind: "outside" }),
    m.refusalText({ kind: "seat", agent: "Ada" }), m.refusalText({ kind: "object", object: "Board" })],
  notices: [m.noticeOf({ kind: "changed" }), m.noticeOf({ kind: "base" }), m.noticeOf({ kind: "check", problem: "two items stand on one tile in Engineering" }),
    m.noticeOf({ kind: "config", command: "accept-config" }), m.noticeOf({ kind: "unreadable" })],
  blocks: [m.blocksSave({ kind: "changed" }), m.blocksSave({ kind: "base" }), m.blocksSave({ kind: "check", problem: "x" }), m.blocksSave(null)],
  match: [m.matchPieces(pieces, "", "All categories").map((p) => p.id), m.matchPieces(pieces, " SOF ", "All categories").map((p) => p.id),
    m.matchPieces(pieces, "", "Storage").map((p) => p.id), m.matchPieces(pieces, "desk", "Storage").map((p) => p.id)],
  noMatch: m.noMatchText("rocket"),
  sizeErr: [m.sizeError(64), m.sizeError(65)],
  leave: ["clean", "dirty", "saving", "saved"].map(m.leaveAction),
  offered: [m.editorOffered(899), m.editorOffered(900)],
  hex: [m.hexOf("#b9895a"), m.hexOf(" #C9D1DC "), m.hexOf("b9895a"), m.hexOf("#b989")],
}));
"""


@needs_node
def test_the_model_holds_the_boards_words_and_rules(tmp_path):
    o = run_node(tmp_path, MODEL)
    assert o["categories"] == ["All categories", "Desks and seats", "Storage", "Plants", "Wall", "Break room", "Owl"]
    assert o["floors"] == ["Carpet", "Wood", "Checked tile", "White tile", "Concrete", "Marble"]
    assert o["facings"] == ["up", "right", "down", "left"] and o["max"] == 64 and o["undo"] == 50 and o["width"] == 900 and o["saved"] == 2000
    assert o["steps"] == ["1 step to undo", "2 steps to undo", "3 steps to undo"]
    assert o["facing"] == ["Facing up", "Facing right", "Facing down", "Facing left"] and o["next"] == ["right", "down", "left", "up"]
    assert o["size"] == "Engineering · 2 × 1 tiles"
    assert o["refusals"] == ["A desk is already on that tile.", "An armchair is already on that tile.", "Outside the room.",
                             "Ada's seat would have no path to the door.", "The board would have no path to the door."]
    assert o["notices"] == [
        {"tone": "warn", "text": "The layout changed since you opened the editor.", "action": "load"},
        {"tone": "error", "text": "The layout changed since you opened the editor. Nothing was written.", "action": "load"},
        {"tone": "error", "text": "Not saved: two items stand on one tile in Engineering.", "action": None},
        {"tone": "error", "text": "Not saved: this project's settings wait to be accepted. Until then its agents do not work.", "action": "copy"},
        {"tone": "warn", "text": "The stored layout could not be read; the default layout is shown. Saving replaces it.", "action": None},
    ]
    assert o["blocks"] == [True, True, False, False]
    assert o["match"] == [["a", "b", "c"], ["c"], ["b"], []]
    assert o["noMatch"] == "No piece matches “rocket”."
    assert o["sizeErr"] == [None, "At most 64 tiles."]
    assert o["leave"] == ["leave", "ask", "none", "leave"]
    assert o["offered"] == [False, True]
    assert o["hex"] == ["#B9895A", "#C9D1DC", None, None]


# --- the header and the bar ------------------------------------------------------------------------------------------------------

HEAD = r"""
import "@FAKE@";
import { createEditorHead } from "@JS@/blocks/editor-head.js";
const calls = [];
const hd = createEditorHead({ onBack: () => calls.push("back"), onTab: (k) => calls.push(k), panelId: "p1" });
const d = (n) => ({ text: n.textContent, sel: n.attrs["aria-selected"], tab: n.attrs.tabindex, role: n.attrs.role, icon: n.children[0].attrs ? n.children[0].attrs.class : null, controls: n.attrs["aria-controls"] || null });
const list = hd.el.children[1];
const first = hd.tabs.map(d);
hd.back.click();
const key = (k) => list.listeners.keydown.forEach((fn) => fn({ key: k, preventDefault() {} }));
key("ArrowRight"); const afterRight = { tabs: hd.tabs.map((t) => t.attrs["aria-selected"]), focus: document.activeElement.textContent };
key("ArrowLeft"); key("ArrowLeft"); const afterLeft = document.activeElement.textContent;
key("End"); key("Home"); const home = document.activeElement.textContent;
key("a");
hd.tabs[1].click();
console.log(JSON.stringify({ cls: hd.el.attrs.class, back: [hd.back.textContent, hd.back.children[0].attrs.class], list: [list.attrs.role, list.attrs["aria-label"]],
  first, afterRight, afterLeft, home, calls }));
"""


@needs_node
def test_the_header_holds_back_and_three_tabs_with_the_arrow_keys(tmp_path):
    o = run_node(tmp_path, HEAD)
    assert o["cls"] == "pui-card-header wb-blk-ed-head"
    assert o["back"] == ["Back to the city", "wb-icon wb-icon-arrow-left wb-i16"]
    assert o["list"] == ["tablist", "Rooms, places and the editor"]
    assert [t["text"] for t in o["first"]] == ["Rooms", "Places", "Edit"] and all(t["role"] == "tab" for t in o["first"])
    assert [t["sel"] for t in o["first"]] == ["false", "false", "true"] and [t["tab"] for t in o["first"]] == ["-1", "-1", "0"], "the editor opens on Edit"
    assert o["first"][2]["icon"] == "wb-icon wb-icon-pencil wb-i16" and o["first"][2]["controls"] == "p1"
    assert o["afterRight"] == {"tabs": ["true", "false", "false"], "focus": "Rooms"}, "the arrows wrap round"
    assert o["afterLeft"] == "Places" and o["home"] == "Rooms"
    assert o["calls"] == ["back", "rooms", "edit", "places", "edit", "rooms", "places"]


BAR = r"""
import "@FAKE@";
import { createEditorBar } from "@JS@/blocks/editor-bar.js";
const calls = [];
const b = createEditorBar({ onUndo: () => calls.push("undo"), onRedo: () => calls.push("redo"), onCancel: () => calls.push("cancel"), onSave: () => calls.push("save") });
const snap = () => ({
  disabled: ["undo", "redo", "cancel", "save"].map((k) => b.buttons[k].disabled),
  save: b.buttons.save.textContent, saveSpin: b.buttons.save.children.filter((c) => c.attrs && c.attrs.class).map((c) => c.attrs.class),
  status: b.el.children[1].children.map((c) => [c.attrs.class || "", c.textContent]),
});
const out = {};
b.set({ phase: "clean", undo: 0, redo: 0 }); out.clean = snap();
b.set({ phase: "dirty", undo: 1, redo: 0 }); out.one = snap();
b.set({ phase: "dirty", undo: 2, redo: 1 }); out.undone = snap();
b.set({ phase: "saving", undo: 3, redo: 0 }); out.saving = snap();
b.set({ phase: "saved", undo: 3, redo: 0 }); out.saved = snap();
for (const k of ["undo", "redo", "cancel", "save"]) b.buttons[k].click();
const bar = b.el.children[0];
out.bar = { role: bar.attrs.role, label: bar.attrs["aria-label"], group: [bar.children[0].attrs.role, bar.children[0].attrs["aria-label"]],
  names: ["undo", "redo"].map((k) => [b.buttons[k].attrs["aria-label"], b.buttons[k].attrs.title, b.buttons[k].children[0].attrs.class]),
  order: bar.children.map((c) => c.attrs["aria-label"] || c.textContent || c.attrs.class), statusRole: b.el.children[1].attrs.role };
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_bar_in_each_phase(tmp_path):
    o = run_node(tmp_path, BAR)
    assert o["bar"]["role"] == "toolbar" and o["bar"]["label"] == "Editor" and o["bar"]["group"] == ["group", "History"]
    assert o["bar"]["names"] == [["Undo", "Undo", "wb-icon wb-icon-undo-2 wb-i16"], ["Redo", "Redo", "wb-icon wb-icon-redo-2 wb-i16"]]
    assert o["bar"]["order"] == ["History", "wb-blk-grow", "Cancel", "Save"] and o["bar"]["statusRole"] == "status"
    assert o["clean"]["disabled"] == [True, True, False, True] and o["clean"]["status"] == [["wb-blk-t-small wb-blk-t-muted", "No changes yet"]]
    assert o["one"]["disabled"] == [False, True, False, False]
    assert o["one"]["status"] == [["pui-badge pui-soft pui-theme", "Unsaved changes"], ["wb-blk-t-small wb-blk-t-muted", "1 step to undo"]]
    assert o["undone"]["disabled"] == [False, False, False, False] and o["undone"]["status"][1][1] == "2 steps to undo"
    assert o["saving"]["disabled"] == [True, True, True, True], "while saving every control is disabled"
    assert o["saving"]["save"] == "Saving..." and o["saving"]["saveSpin"] == ["wb-blk-spin wb-blk-spin-12"]
    assert o["saving"]["status"] == [["wb-blk-spin wb-blk-spin-12", ""], ["wb-blk-t-small", "Saving the layout"]]
    assert o["saved"]["save"] == "Save" and o["saved"]["disabled"] == [False, True, False, True]
    assert o["saved"]["status"] == [["pui-badge pui-soft pui-success wb-blk-ed-badge", "Layout saved"]]
    assert o["calls"] == ["undo", "redo", "cancel", "save"], "each control calls its own handler"


# --- the sections ----------------------------------------------------------------------------------------------------------------

CATALOG = r"""
import "@FAKE@";
import { createEditorCatalog } from "@JS@/blocks/editor-catalog.js";
const pieces = [{ id: "desk", name: "Desk", category: "Desks and seats", w: 2, h: 1 }, { id: "sofa", name: "Sofa", category: "Break room", w: 3, h: 1 },
  { id: "plant", name: "Plant", category: "Plants", w: 1, h: 1 }, { id: "owl-clock", name: "Owl clock", category: "Owl", w: 1, h: 1, exported: false },
  { id: "window", name: "Window", category: "Wall", w: 1, h: 1, art: "blob:art-window" }];
const calls = [];
const c = createEditorCatalog({ onSearch: (t) => calls.push(["search", t]), onCategory: (v) => calls.push(["category", v]), onPick: (id) => calls.push(["pick", id]) });
const items = () => c.parts.items.children.map((b) => ({ cls: b.attrs.class, pressed: b.attrs["aria-pressed"], disabled: b.disabled, kids: b.children.map((k) => [k.attrs.class, k.textContent]),
  img: b.querySelector("img") ? b.querySelector("img").attrs.src : null }));
const view = () => ({ kids: c.el.children.map((n) => n.attrs.class || n.tagName), count: c.parts.head.children[1].textContent, title: c.parts.head.children[0].textContent, items: items(),
  empty: c.parts.empty.textContent, select: c.parts.select.value, options: c.parts.select.children.map((o) => o.textContent) });
const out = {};
c.set({ pieces, query: "", category: "All categories", placingId: null }); out.all = view();
const keepDesk = c.parts.items.children[0];
c.set({ pieces, query: "", category: "All categories", placingId: "desk" }); out.placing = view(); out.sameNode = c.parts.items.children[0] === keepDesk;
c.set({ pieces, query: "rocket", category: "All categories" }); out.none = view();
c.set({ pieces, query: "", category: "Plants" }); out.plants = view();
const input = c.parts.input;
out.search = { tag: input.tagName, type: input.attrs.type, placeholder: input.attrs.placeholder, label: input.attrs["aria-label"], addon: c.parts.search.children[0].attrs["aria-hidden"],
  icon: c.parts.search.children[0].children[0].attrs.class, emptyRole: c.parts.empty.attrs.role, group: [c.parts.items.attrs.role, c.parts.items.attrs["aria-label"]] };
input.value = "sofa"; input.listeners.input.forEach((fn) => fn({}));
c.parts.select.value = "Owl"; c.parts.select.listeners.change.forEach((fn) => fn({}));
c.set({ pieces, query: "", category: "All categories" });
c.parts.items.children.forEach((b) => b.click());
input.value = "sofa"; input.focus(); c.set({ pieces, query: "", category: "All categories" }); out.typing = input.value;
c.set({ pieces, query: "", category: "All categories", disabled: true }); out.disabled = [input.disabled, c.parts.select.disabled, ...c.parts.items.children.map((b) => b.disabled)];
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_catalog_its_search_its_count_and_its_pieces(tmp_path):
    o = run_node(tmp_path, CATALOG)
    assert o["all"]["title"] == "Catalog" and o["all"]["count"] == "5"
    assert o["all"]["options"] == ["All categories", "Desks and seats", "Storage", "Plants", "Wall", "Break room", "Owl"] and o["all"]["select"] == "All categories"
    assert o["search"] == {"tag": "INPUT", "type": "search", "placeholder": "Search the catalog", "label": "Search the catalog", "addon": "true",
                           "icon": "wb-icon wb-icon-search wb-i16", "emptyRole": "status", "group": ["group", "Pieces"]}
    desk, sofa, plant, owl, window = o["all"]["items"]
    assert desk["cls"] == "pui-btn pui-outline pui-surface wb-blk-ed-item" and desk["pressed"] == "false" and desk["disabled"] is False
    assert desk["kids"] == [["wb-blk-ed-item-art", ""], ["wb-blk-ed-item-name", "Desk"]] and desk["img"] is None, "no art given: the slot stays empty, never drawn by hand"
    assert window["img"] == "blob:art-window"
    assert owl["kids"] == [["wb-blk-ed-item-miss", "No picture yet"], ["wb-blk-ed-item-name", "Owl clock"]] and owl["disabled"] is True
    pressed = o["placing"]["items"][0]
    assert pressed["cls"] == "pui-btn pui-soft pui-theme wb-blk-ed-item" and pressed["pressed"] == "true" and o["sameNode"] is True
    assert o["none"]["count"] == "0" and o["none"]["empty"] == "No piece matches “rocket”." and o["none"]["items"] == []
    assert o["none"]["kids"] == ["wb-blk-ed-h", "pui-input-group wb-blk-ed-search", "pui-field-group wb-blk-fld wb-blk-ed-fld", "wb-blk-ed-empty"]
    assert o["plants"]["count"] == "1" and [i["kids"][1][1] for i in o["plants"]["items"]] == ["Plant"] and o["plants"]["kids"][-1] == "wb-blk-ed-items", "no skeleton, no empty line"
    assert o["typing"] == "sofa", "a set never overwrites what the person is typing"
    assert o["disabled"] == [True, True, True, True, True, True, True]
    assert o["calls"] == [["search", "sofa"], ["category", "Owl"], ["pick", "desk"], ["pick", "sofa"], ["pick", "plant"], ["pick", "owl-clock"], ["pick", "window"]]


SELECTED = r"""
import "@FAKE@";
import { createEditorSelected, FUNCTIONAL_REASON, NOTHING_SELECTED } from "@JS@/blocks/editor-selected.js";
const calls = [];
const s = createEditorSelected({ onMove: (c, r) => calls.push(["move", c, r]), onRotate: () => calls.push(["rotate"]), onColour: (x) => calls.push(["colour", x]),
  onRemove: () => calls.push(["remove"]), onPlace: () => calls.push(["place"]) });
const flat = (n) => {
  if (!n.attrs) return [];
  const own = [n.tagName, n.attrs.class || "", n.attrs.role || "", n.attrs["aria-label"] || "", n.disabled ? "disabled" : "", n.attrs.type || "", n.value || ""];
  return [own, ...n.children.flatMap(flat)];
};
const view = () => ({ text: s.el.children.map((c) => c.textContent), parts: s.el.children.map((c) => c.attrs.class), all: flat(s.el) });
const book = { name: "Bookshelf", room: "Engineering", w: 2, h: 1, col: 13, row: 2, facing: "down", colour: "#B9895A" };
const out = { reasons: [FUNCTIONAL_REASON, NOTHING_SELECTED] };
out.none = view();
s.set({ mode: "selected", piece: book }); out.selected = view();
s.set({ mode: "selected", piece: { ...book, name: "Reception desk", w: 3, col: 2, row: 4, functional: true } }); out.functional = view();
s.set({ mode: "selected", piece: { ...book, name: "Armchair", w: 1, facing: "left", colour: "#5B7FBD", facingArt: [null, "blob:r", null, null] } }); out.rotated = view();
out.rot = s.el.querySelector(".wb-blk-ed-rot");
out.rot = { role: out.rot.attrs.role, label: out.rot.attrs["aria-label"], cells: out.rot.children.map((c) => [c.attrs.class, c.textContent, c.querySelector("img") ? c.querySelector("img").attrs.src : null]) };
s.set({ mode: "placing", piece: { ...book, name: "Desk", col: 2, row: 8 }, refusal: null }); out.placing = view();
s.set({ mode: "placing", piece: { ...book, name: "Desk", col: 9, row: 6 }, refusal: { kind: "taken", piece: "Desk" } }); out.taken = view();
s.set({ mode: "placing", piece: { ...book, col: 7, row: 10 }, refusal: { kind: "seat", agent: "Ada" } }); out.cut = view();
s.set({ mode: "selected", piece: book });
const [col, row] = s.el.querySelectorAll("input").filter((i) => i.attrs.type === "number");
col.value = "11"; col.listeners.change.forEach((fn) => fn({}));
row.value = "3"; row.listeners.change.forEach((fn) => fn({}));
const text = s.el.querySelectorAll("input").find((i) => i.attrs.type === "text");
text.value = "#123abc"; text.listeners.change.forEach((fn) => fn({}));
text.value = "red"; text.listeners.change.forEach((fn) => fn({}));
const picker = s.el.querySelectorAll("input").find((i) => i.attrs.type === "color");
picker.value = "#00ff00"; picker.listeners.input.forEach((fn) => fn({})); out.synced = text.value;
s.el.querySelectorAll("button").forEach((b) => b.click());
s.set({ mode: "placing", piece: book, refusal: null }); s.el.querySelectorAll("button").forEach((b) => b.click());
s.set({ mode: "selected", piece: book, disabled: true }); out.disabled = s.el.querySelectorAll("input").concat(s.el.querySelectorAll("button")).map((n) => n.disabled);
out.calls = calls;
out.labels = [col, row].map((i) => [i.attrs.id, s.el.querySelector(`label`) ? true : false]);
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_selected_section_in_each_mode(tmp_path):
    o = run_node(tmp_path, SELECTED)
    assert o["reasons"] == ["This object opens a panel; it can be moved, not removed.", "Select a piece in the room to move, rotate, recolour or remove it."]
    assert o["none"]["text"] == ["Selected", "Select a piece in the room to move, rotate, recolour or remove it."]
    sel = o["selected"]
    assert sel["text"][:2] == ["Selected: Bookshelf", "Engineering · 2 × 1 tiles"]
    assert sel["parts"] == ["wb-blk-ed-h", "wb-blk-ed-reason", "wb-blk-ed-row2", "wb-blk-ed-actions", "pui-field-group wb-blk-fld wb-blk-ed-fld", "wb-blk-ed-actions"]
    assert sel["text"][2] == "ColumnRow" and sel["text"][3] == "RotateFacing down" and sel["text"][4] == "Colour" and sel["text"][5] == "Remove"
    labels = [n[3] for n in sel["all"] if n[3]]
    assert "Colour, colour picker" in labels and "Colour, hex value" in labels
    values = [n[6] for n in sel["all"] if n[0] == "INPUT"]
    assert values == ["13", "2", "#b9895a", "#B9895A"]
    icons = [n[1] for n in sel["all"] if n[1].startswith("wb-icon ")]
    assert icons == ["wb-icon wb-icon-rotate-cw wb-i16", "wb-icon wb-icon-trash-2 wb-i16"]
    fn = o["functional"]
    assert fn["text"][0] == "Selected: Reception desk" and fn["text"][1] == "Engineering · 3 × 1 tiles" and fn["text"][-1] == "This object opens a panel; it can be moved, not removed."
    assert [n for n in fn["all"] if n[0] == "BUTTON"][-1][4] == "disabled", "Remove is disabled for a functional object"
    assert o["rotated"]["text"][3] == "uprightdownleft" and o["rotated"]["text"][4] == "RotateFacing left"
    assert o["rot"]["role"] == "img" and o["rot"]["label"] == "Facing left of four"
    assert [c[0] for c in o["rot"]["cells"]] == ["wb-blk-ed-rot-cell", "wb-blk-ed-rot-cell", "wb-blk-ed-rot-cell", "wb-blk-ed-rot-cell is-current"]
    assert [c[2] for c in o["rot"]["cells"]] == [None, "blob:r", None, None]
    assert o["placing"]["text"] == ["Place: Desk", "Engineering · 2 × 1 tiles", "ColumnRow", "PlacePress Esc to stop placing"]
    assert [n for n in o["placing"]["all"] if n[0] == "BUTTON"][0][4] == "", "Place is enabled on a valid spot"
    assert o["taken"]["text"][3] == "A desk is already on that tile." and o["taken"]["parts"][3] == "wb-blk-ed-reason is-error"
    assert [n for n in o["taken"]["all"] if n[1] == "wb-blk-ed-reason is-error"][0][2] == "alert"
    assert [n for n in o["taken"]["all"] if n[0] == "BUTTON"][0][4] == "disabled", "Place is disabled on a refused spot"
    assert o["cut"]["text"][0] == "Place: Bookshelf" and o["cut"]["text"][3] == "Ada's seat would have no path to the door."
    assert o["synced"] == "#00FF00"
    assert o["calls"] == [["move", 11, 2], ["move", 11, 3], ["colour", "#123ABC"], ["colour", "#00FF00"], ["rotate"], ["remove"], ["place"]]
    assert all(o["disabled"])


ROOM = r"""
import "@FAKE@";
import { createEditorRoom } from "@JS@/blocks/editor-room.js";
const calls = [];
const r = createEditorRoom({ onFloorKind: (v) => calls.push(["kind", v]), onFloorColour: (v) => calls.push(["floor", v]), onPaint: (v) => calls.push(["paint", v]),
  onWallColour: (v) => calls.push(["wall", v]), onSize: (w, d) => calls.push(["size", w, d]), onSlot: (v) => calls.push(["slot", v]) });
const model = { name: "Engineering", floorKind: "Marble", floorColour: "#C9D1DC", paint: false, wallColour: "#EEF1F4", width: 16, depth: 12, slot: "4",
  slots: [{ value: "4", label: "Slot 4 (Engineering)" }, { value: "5", label: "Slot 5, free" }, { value: "6", label: "Slot 6, free" }] };
r.set(model);
const labels = r.el.querySelectorAll("label").map((l) => l.textContent);
const selects = r.el.querySelectorAll("select").map((s) => ({ value: s.value, options: s.children.map((o) => o.textContent) }));
const paint = r.el.querySelector("button");
const p0 = [paint.attrs.class, paint.attrs["aria-pressed"], paint.textContent, paint.children[0].attrs.class];
paint.click();
r.set({ ...model, paint: true });
const p1 = [paint.attrs.class, paint.attrs["aria-pressed"]];
paint.click();
r.set({ ...model, width: 65 });
const [w, d] = r.el.querySelectorAll("input").filter((i) => i.attrs.type === "number");
const error = w.parent.children[2];
const bad = { invalid: w.attrs["aria-invalid"], described: w.attrs["aria-describedby"], errorId: error.attrs.id, error: error.textContent, hidden: error.hidden, cls: error.attrs.class, depth: d.attrs["aria-invalid"] || null };
r.set(model);
const fixed = { invalid: w.attrs["aria-invalid"] || null, hidden: error.hidden };
d.value = "10"; d.listeners.change.forEach((fn) => fn({}));
const [kind, slot] = r.el.querySelectorAll("select");
kind.value = "Wood"; kind.listeners.change.forEach((fn) => fn({}));
slot.value = "5"; slot.listeners.change.forEach((fn) => fn({}));
console.log(JSON.stringify({ title: r.el.children[0].textContent, labels, selects, p0, p1, bad, fixed, calls, reason: r.el.children[3].textContent }));
"""


@needs_node
def test_the_room_section_its_toggle_and_the_size_error(tmp_path):
    o = run_node(tmp_path, ROOM)
    assert o["title"] == "Room: Engineering"
    assert o["labels"] == ["Floor kind", "Floor colour", "Wall colour", "Width", "Depth", "Slot"]
    assert o["selects"] == [{"value": "Marble", "options": ["Carpet", "Wood", "Checked tile", "White tile", "Concrete", "Marble"]},
                            {"value": "4", "options": ["Slot 4 (Engineering)", "Slot 5, free", "Slot 6, free"]}]
    assert o["p0"] == ["pui-btn pui-outline pui-surface wb-blk-ed-btn", "false", "Paint floor", "wb-icon wb-icon-grid-3x3 wb-i16"]
    assert o["p1"] == ["pui-btn pui-soft pui-theme wb-blk-ed-btn", "true"], "pressed: the soft theme style and aria-pressed"
    assert o["reason"] == "Paint floorOne tile at a time"
    assert o["bad"] == {"invalid": "true", "described": o["bad"]["errorId"], "errorId": o["bad"]["errorId"], "error": "At most 64 tiles.", "hidden": False, "cls": "is-error", "depth": None}
    assert o["fixed"] == {"invalid": None, "hidden": True}
    assert o["calls"] == [["paint", True], ["paint", False], ["size", 16, 10], ["kind", "Wood"], ["slot", "5"]]


NOTICE = r"""
import "@FAKE@";
import { createEditorNotice } from "@JS@/blocks/editor-notice.js";
const calls = [];
const n = createEditorNotice({ onLoad: () => calls.push("load"), onCopy: (c) => calls.push(["copy", c]) });
const view = () => ({ hidden: n.el.hidden, kids: n.el.children.map((c) => [c.attrs.class, c.attrs.role || null, c.textContent]),
  icon: n.el.children[0] ? n.el.children[0].children[0].attrs.class : null });
const out = { start: view() };
for (const model of [{ kind: "changed" }, { kind: "base" }, { kind: "check", problem: "two items stand on one tile in Engineering" }, { kind: "config", command: "accept-config" }, { kind: "unreadable" }]) {
  n.set(model);
  out[model.kind] = view();
  n.el.querySelectorAll("button").forEach((b) => b.click());
}
n.set(null); out.cleared = view();
out.calls = calls;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_notices_keep_the_boards_words_and_actions(tmp_path):
    o = run_node(tmp_path, NOTICE)
    assert o["start"]["hidden"] is True and o["cleared"] == {"hidden": True, "kids": [], "icon": None}
    assert o["changed"]["kids"] == [["wb-blk-note pui-soft pui-warn", "alert", "The layout changed since you opened the editor."], ["wb-blk-ed-notice-actions", None, "Load the stored layout"]]
    assert o["base"]["kids"] == [["wb-blk-note pui-soft pui-error", "alert", "The layout changed since you opened the editor. Nothing was written."], ["wb-blk-ed-notice-actions", None, "Load the stored layout"]]
    assert o["check"]["kids"] == [["wb-blk-note pui-soft pui-error", "alert", "Not saved: two items stand on one tile in Engineering."]]
    assert o["config"]["kids"] == [["wb-blk-note pui-soft pui-error", "alert", "Not saved: this project's settings wait to be accepted. Until then its agents do not work."], ["wb-blk-ed-command", None, "accept-configCopy"]]
    assert o["unreadable"]["kids"] == [["wb-blk-note pui-soft pui-warn", "alert", "The stored layout could not be read; the default layout is shown. Saving replaces it."]]
    assert all(o[k]["icon"] == "wb-icon wb-icon-circle-alert wb-i16" and o[k]["hidden"] is False for k in ("changed", "base", "check", "config", "unreadable"))
    assert o["calls"] == ["load", "load", ["copy", "accept-config"]]


# --- the dialog, the tab, the marks ------------------------------------------------------------------------------------------------

DIALOG = r"""
import "@FAKE@";
import { createDiscardDialog } from "@JS@/blocks/editor-dialog.js";
const calls = [];
const d = createDiscardDialog({ onKeep: () => calls.push("keep"), onDiscard: () => calls.push("discard") });
const before = d.el.hidden;
d.open();
const opened = { hidden: d.el.hidden, focus: document.activeElement.textContent };
const key = (k, shift = false) => { let stopped = false; d.el.listeners.keydown.forEach((fn) => fn({ key: k, shiftKey: shift, preventDefault() {}, stopPropagation() { stopped = true; } })); return stopped; };
const ring = [];
key("Tab"); ring.push(document.activeElement.textContent);
key("Tab"); ring.push(document.activeElement.attrs["aria-label"]);
key("Tab"); ring.push(document.activeElement.textContent);
key("Tab", true); ring.push(document.activeElement.attrs["aria-label"]);
const stopped = key("Escape");
d.buttons.close.click(); d.buttons.keep.click(); d.buttons.discard.click();
d.close();
const title = d.el.querySelector("h2");
const actions = d.el.querySelector(".wb-blk-actions");
console.log(JSON.stringify({ before, opened, ring, stopped, calls, closed: d.el.hidden,
  root: [d.el.tagName, d.el.attrs.class, d.el.attrs.role, d.el.attrs["aria-modal"], d.el.attrs["aria-labelledby"] === title.attrs.id],
  title: [title.attrs.class, title.textContent], close: [d.buttons.close.attrs["aria-label"], d.buttons.close.attrs.title, d.buttons.close.children[0].attrs.class],
  actions: actions.children.map((b) => [b.attrs.class, b.textContent]) }));
"""


@needs_node
def test_the_discard_dialog_keep_editing_first_and_focused(tmp_path):
    o = run_node(tmp_path, DIALOG)
    assert o["root"] == ["SECTION", "wb-blk pui-card wb-blk-ed-dialog", "dialog", "true", True]
    assert o["title"] == ["wb-blk-t-title", "Discard the changes to the layout?"]
    assert o["close"] == ["Close", "Close", "wb-icon wb-icon-x wb-i16"]
    assert o["actions"] == [["pui-btn pui-solid pui-theme wb-blk-ed-btn", "Keep editing"], ["pui-btn pui-outline pui-surface wb-blk-ed-btn", "Discard"]]
    assert o["before"] is True and o["opened"] == {"hidden": False, "focus": "Keep editing"}
    assert o["ring"] == ["Discard", "Close", "Keep editing", "Close"], "Tab and Shift+Tab go round the dialog"
    assert o["stopped"] is True and o["calls"] == ["keep", "keep", "keep", "discard"], "Escape and Close keep editing"
    assert o["closed"] is True


TAB = r"""
import "@FAKE@";
import { createEditorTab, editorDim } from "@JS@/blocks/editor-tab.js";
const calls = [];
const names = ["onLeave", "onAskDiscard", "onTab", "onUndo", "onRedo", "onSave", "onLoad", "onCopy", "onStopPlacing", "onMove", "onRotate", "onColour", "onRemove", "onPlace",
  "onSearch", "onCategory", "onPick", "onFloorKind", "onFloorColour", "onPaint", "onWallColour", "onSize", "onSlot"];
const handlers = Object.fromEntries(names.map((n) => [n, (...a) => calls.push([n, ...a])]));
const t = createEditorTab(handlers);
const room = { name: "Engineering", floorKind: "Marble", floorColour: "#C9D1DC", paint: false, wallColour: "#EEF1F4", width: 16, depth: 12, slot: "4", slots: [{ value: "4", label: "Slot 4 (Engineering)" }] };
const pieces = [{ id: "desk", name: "Desk", category: "Desks and seats", w: 2, h: 1 }];
const piece = { name: "Desk", room: "Engineering", w: 2, h: 1, col: 2, row: 8, facing: "down", colour: "#B9895A" };
const base = { phase: "clean", undo: 0, redo: 0, notice: null, selected: { mode: "none" }, catalog: { pieces, query: "", category: "All categories" }, room };
const esc = () => t.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
const log = (label) => { calls.push(["--", label]); };
t.set(base); log("clean"); esc(); t.parts.bar.buttons.cancel.click(); t.parts.head.back.click();
t.set({ ...base, phase: "dirty", undo: 3 }); log("dirty"); esc(); t.parts.bar.buttons.cancel.click(); t.parts.head.back.click();
t.set({ ...base, phase: "dirty", undo: 3, selected: { mode: "placing", piece, refusal: null } }); log("placing"); esc();
t.set({ ...base, phase: "saving", undo: 3, selected: { mode: "selected", piece } }); log("saving"); esc(); t.parts.head.back.click();
const savingDisabled = t.parts.body.querySelectorAll("input").concat(t.parts.body.querySelectorAll("select"), t.parts.body.querySelectorAll("button")).map((n) => n.disabled);
t.set({ ...base, phase: "dirty", undo: 3, notice: { kind: "base" } });
const fixed = t.parts.body.children[0];
const dim = editorDim();
console.log(JSON.stringify({ calls,
  root: [t.el.tagName, t.el.attrs.class, t.el.attrs["aria-label"]],
  body: [t.parts.body.attrs.class, t.parts.body.attrs.role, t.parts.body.attrs["aria-label"], t.parts.body.attrs.id === t.parts.head.tabs[2].attrs["aria-controls"]],
  order: t.parts.body.children.map((c) => c.attrs.class), fixed: fixed.children.map((c) => c.attrs.class),
  scroll: t.parts.scroll.children.map((c) => c.children[0].textContent),
  savingDisabled, saveAfterRefusal: t.parts.bar.buttons.save.disabled,
  dim: [dim.tagName, dim.attrs.class, dim.attrs["aria-hidden"]] }));
"""


@needs_node
def test_the_tab_composes_the_parts_and_leaves_or_asks(tmp_path):
    o = run_node(tmp_path, TAB)
    assert o["root"] == ["SECTION", "wb-blk pui-card wb-blk-ed-list", "Rooms, places and the editor"]
    assert o["body"] == ["pui-card-content wb-blk-ed-body", "tabpanel", "Edit", True]
    assert o["order"] == ["wb-blk-ed-fixed", "wb-blk-ed-scroll"], "the bar is fixed at the top; the sections scroll under it"
    assert o["fixed"] == ["wb-blk-ed-bar", "wb-blk-ed-status", "wb-blk-ed-notice"], "the notice line is under the bar, in the fixed part"
    assert [s[:7] for s in o["scroll"]] == ["Selecte", "Catalog", "Room: E"], "Selected, Catalog, Room, in that order"
    seq = [c for c in o["calls"] if c[0] in ("--", "onLeave", "onAskDiscard", "onStopPlacing")]
    assert seq == [["--", "clean"], ["onLeave"], ["onLeave"], ["onLeave"],
                   ["--", "dirty"], ["onAskDiscard"], ["onAskDiscard"], ["onAskDiscard"],
                   ["--", "placing"], ["onStopPlacing"],
                   ["--", "saving"]], "nothing changed: leave at once; changed: ask; placing: Escape stops placing; saving: nothing leaves"
    assert all(o["savingDisabled"]), "while saving every control of the tab is disabled"
    assert o["saveAfterRefusal"] is False, "the board draws Save enabled under the refusal; the screen refuses it (blocksSave)"
    assert o["dim"] == ["SPAN", "wb-blk wb-blk-ed-dim", "true"]


MARKS = r"""
import "@FAKE@";
import { createEditorMarks } from "@JS@/blocks/editor-marks.js";
const m = createEditorMarks();
m.set({ box: { x: 336, y: 240, w: 512, h: 384 }, grid: { x: 32, y: 64, cols: 14, rows: 9, tile: 32 },
  tiles: [{ kind: "sel", col: 12, row: 0, w: 2 }, { kind: "brush", col: 5, row: 0 }], ring: { x: 412, y: 16, w: 72, h: 84 }, ghost: { src: "blob:desk", box: { x: 64, y: 218, w: 64, h: 70 } } });
const d = (n) => [n.tagName, n.attrs.class, n.style.props, n.attrs.src || null];
console.log(JSON.stringify({ root: [m.el.attrs.class, m.el.attrs["aria-hidden"], m.el.style.props], kids: m.el.children.map(d),
  brackets: m.el.children[4].children.map((c) => c.attrs.class) }));
"""


@needs_node
def test_the_marks_grid_footprints_brush_brackets_and_ghost(tmp_path):
    o = run_node(tmp_path, MARKS)
    px = lambda x, y, w, h: {"--wb-x": f"{x}px", "--wb-y": f"{y}px", "--wb-c": f"{w}px", "--wb-d": f"{h}px"}  # noqa: E731
    assert o["root"] == ["wb-blk wb-blk-ed-room", "true", px(336, 240, 512, 384)]
    assert o["kids"] == [
        ["SPAN", "wb-blk-ed-lines", px(32, 64, 448, 288), None],          # one cell a tile: 14 x 9 tiles of 32 px
        ["IMG", "wb-blk-ed-ghost", px(64, 218, 64, 70), "blob:desk"],
        ["SPAN", "wb-blk-ed-tile is-sel", px(416, 64, 64, 32), None],
        ["SPAN", "wb-blk-ed-tile is-brush", px(192, 64, 32, 32), None],
        ["SPAN", "wb-blk-ed-ring", px(412, 16, 72, 84), None],
    ]
    assert o["brackets"] == ["wb-blk-ed-br is-tl", "wb-blk-ed-br is-tr", "wb-blk-ed-br is-bl", "wb-blk-ed-br is-br"]


# --- the gallery -------------------------------------------------------------------------------------------------------------------

CAPTIONS = {
    "tab-focus": "The Edit tab with keyboard focus",
    "bar-clean": "The editor's bar, nothing changed: Undo and Redo disabled, Cancel leaves at once, Save disabled",
    "bar-saved": 'Saved: the line "Layout saved" for 2 seconds, then the editor closes and the building shows the saved layout',
    "entry": 'Entry: "Edit the office", the pencil icon at the foot of the floating world group\'s vertical stack, drawn only with layout-write and a readable layout (UB-03 draws the group in place and without the button)',
    "bar-edited": "The bar after an edit: Undo enabled, Save enabled, the badge and the count of steps",
    "bar-saving": 'Saving: Save shows the scale\'s spinner and "Saving...", every control disabled; under reduced motion the spinner holds still',
    "head": 'Exit and tabs: the list\'s header while editing: "Back to the city" and the three tabs, the third, "Edit", only while the editor is open',
    "bar-undone": "The bar after an undo: Redo enabled too",
    "save-focus": "Save with keyboard focus",
    "search": "Search, default",
    "item-placing": "Item, pressed: placing (the soft theme style)",
    "category": 'Category select, "All categories" (Desks and seats, Storage, Plants, Wall, Break room, Owl)',
    "item-wall": "A wall piece",
    "search-none": "Search with no match: the field keeps its text and the sentence stands",
    "catalog": "The catalog whole, the first two rows of eight, the tab scrolls inside the panel",
    "item": "Item, default: the piece's exported art at 2x and its name",
    "item-focus": "Item, keyboard focus",
    "item-wide": "A wide piece, 3 tiles",
    "search-focus": "Search, keyboard focus",
    "search-text": "Search, with text",
    "category-focus": "Category select with keyboard focus",
    "item-tall": "A tall piece",
    "item-missing": "Art not exported yet: captioned as missing, never drawn by hand",
    "catalog-filtered": "The catalog filtered to Plants and Wall is the same grid with fewer items; the grid never draws a skeleton",
    "selected-none": "Nothing selected",
    "selected-functional": "A functional object (the Reception desk): Remove disabled, with its reason",
    "placing-cut-off": "Placing where a seat would be cut off from the door",
    "selected": "A piece selected: its position as two number fields (the form twin of dragging), Rotate, Colour (any colour) and Remove",
    "placing": "Placing the desk: Column and Row are the form twin of the pointer; Place is enabled on a valid spot",
    "selected-rotated": "An armchair rotated once: the four facings and the current one marked",
    "placing-taken": "Placing on a spot that is taken: Place disabled, the reason beside it",
    "room": "The room's section: floor kind and colour, Paint floor (off), wall colour, size, slot",
    "room-paint": "Paint floor on (the soft theme style, aria-pressed): each press in the room paints one tile",
    "room-size-error": "Size over the limit: the field's error",
    "world": "The editor open on the Engineering room, nothing changed: the tile grid over the floor; the rest of the building is shown as it is",
    "world-taken": "Placing on a tile that is taken (the desks): the footprint in the error colour; a press places nothing",
    "world-selected": "A piece selected (the bookshelf): the footprint in the theme colour and the brackets; it can be dragged, or moved from the tab's fields",
    "world-rotated": "Rotated once: the armchair now faces left, still selected",
    "world-painting": "Painting the floor: six tiles of wood (three by two) painted, the tile under the pointer outlined",
    "world-valid": "Placing a desk on a valid spot: the piece follows the pointer at 60% opacity, snapped to the tiles, its footprint in the success colour",
    "world-cut-off": "Placing where Ada's seat would be cut off from the door: the footprint in the error colour, the reason in the tab",
    "world-moving": "Moving the desk two tiles: dragged, it follows the pointer on the tiles, the valid footprint under it; the tile it left is empty again (the motion is described here, never drawn)",
    "world-removed": 'Removed: the desk added before is gone from the room and the tab reads "Select a piece"; Undo brings it back (the room is drawn as the building shows it)',
    "notice-changed": "The stored layout changed since the editor opened (another tab or the terminal); the draft is kept and Save is refused until it is loaded",
    "notice-config": "Save refused, the project's configuration is not accepted (412): the accept command to copy, the draft kept",
    "notice-base": "Save refused, the base changed: nothing was written, the draft kept",
    "notice-check": "Save refused by a check: the first problem, named",
    "notice-unreadable": "The stored layout could not be read (a hand-edited file, a newer schema): the default layout is drawn, the editor opens on it and Save would replace the stored file (EDGE-1)",
    "mark-grid": "The tile grid: thin lines on the floor of the room being edited, one tile a cell (16 art px, 32 px at 2x); every piece snaps to it",
    "mark-refused": "A spot that is refused: the footprint in the error colour",
    "dialog": 'Leaving with unsaved changes (Cancel, Escape, "Back to the city" or a link): the safe answer, Keep editing, is first, solid and holds the focus',
    "mark-brush": "The brush while Paint floor is on: the tile under the pointer, outlined in the theme colour",
    "mark-valid": "A valid spot: the footprint in the success colour",
    "mark-selected": "The selection: the footprint in the theme colour and the four corner brackets round the piece (REQ-84)",
    "in-place": "The editor open on a computer at 900 px, nothing changed: the Edit tab in the list's place with Back to the city, the grid over the room, the top bar and the feed dimmed, the inbox icon live",
    "in-place-placing": "Placing a desk on a valid spot: the Desk tile is pressed, the ghost sits on the tiles with its success footprint, Place is enabled; Escape stops placing",
    "in-place-taken": "Placing on a taken tile: the footprint in the error colour, Place disabled, the reason under the fields; a press in the room places nothing",
    "in-place-selected": "A piece selected after earlier edits: the brackets and the theme footprint, the tab's Selected section with the piece's fields, Undo and Save enabled",
    "in-place-painting": "Painting the floor: the tab shown scrolled to its Room section (a live scroll, scrolling up reaches Selected and the catalog) with Paint floor on, six tiles of wood painted and the brush tile outlined (the bar stays at the top)",
    "in-place-leave": "Leaving with unsaved changes (Escape, Cancel or Back to the city): the dialog over a dimmed page, Keep editing first and holding the focus; the inbox icon and the toast stay live above the dimming",
    "in-place-saving": 'Saving: Save shows the spinner and "Saving...", every control of the tab is disabled and the room cannot be edited',
    "in-place-refused": 'Save refused, the base changed: the notice and "Load the stored layout" under the bar, the draft kept; Save is refused until the stored layout is loaded',
    "in-place-card": "A card opened from the toast while editing: the drawer opens over the editor, 8 px left of the column that holds the group of controls, which does not move, the draft stays; the inbox icon and the toast stay live",
    "phone": "At 899 px or less the editor is not offered: no edit control in the phone building (only its zoom buttons), and the route #/p/<id>/edit opens the building with no draft",
}

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-14"]);
const section = main.querySelector("#ub-14");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => {
    const q = (s) => cell.querySelector(s);
    return {
      state: cell.attrs["data-state"], caption: cell.querySelector("figcaption").textContent,
      focus: cell.querySelectorAll(".is-focus").map((n) => n.textContent || n.attrs["aria-label"] || n.attrs.placeholder || n.tagName),
      tab: !!q(".wb-blk-ed-list.is-placed"), dims: cell.querySelectorAll(".wb-blk-ed-dim").length, marks: !!q(".wb-blk-ed-room"),
      tiles: cell.querySelectorAll(".wb-blk-ed-tile").map((t) => t.attrs.class.split(" ")[1]),
      ring: !!q(".wb-blk-ed-ring"), dialog: q(".wb-blk-ed-dialog") ? !q(".wb-blk-ed-dialog").hidden : null,
      edit: cell.querySelectorAll(".wb-blk-wtools").map((g) => g.children.filter((b) => b.tagName === "BUTTON").map((b) => b.attrs["aria-label"])),
      inbox: q(".wb-gal-ed-inbox") ? q(".wb-gal-ed-inbox").children[0].attrs["aria-label"] : null,
      inert: cell.querySelectorAll("[inert]").length,
      text: cell.children[0].textContent,
    };
  });
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_gallery_draws_every_state_of_the_three_boards(tmp_path):
    states = [s for s in EXPECTED_STATES if s.startswith("ub-14/")]
    assert states == [f"ub-14/{k}" for k in CAPTIONS]
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", DEMO.as_uri()))
    assert o["title"] == "UB-14 · Editor tools"
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = {c["state"].split("/", 1)[1]: c for c in o["cells"][mode]}
        assert list(cells) == list(CAPTIONS)
        for key, c in cells.items():
            assert c["caption"] == CAPTIONS[key], key
        assert cells["tab-focus"]["focus"] == ["Edit"] and cells["bar-undone"]["focus"] == ["Undo"] and cells["save-focus"]["focus"] == ["Save"]
        assert cells["item-focus"]["focus"] == ["Desk"] and cells["search-focus"]["focus"] == ["Search the catalog"] and cells["category-focus"]["focus"]
        assert cells["entry"]["edit"] == [["Zoom out", "Zoom in", "Fit the world", "Edit the office"]]
        assert "No piece matches “rocket”." in cells["search-none"]["text"] and "No picture yet" in cells["item-missing"]["text"]
        assert "Ada's seat would have no path to the door." in cells["placing-cut-off"]["text"] and "At most 64 tiles." in cells["room-size-error"]["text"]
        assert cells["world"]["tiles"] == [] and cells["world-removed"]["tiles"] == [] and cells["world-taken"]["tiles"] == ["is-bad"]
        assert cells["world-selected"]["tiles"] == ["is-sel"] and cells["world-selected"]["ring"] and cells["world-painting"]["tiles"] == ["is-brush"]
        assert cells["world-valid"]["tiles"] == ["is-ok"] and cells["world-cut-off"]["tiles"] == ["is-bad"] and cells["world-moving"]["ring"]
        assert cells["mark-selected"]["ring"] and cells["mark-brush"]["tiles"] == ["is-brush"]
        assert cells["dialog"]["dialog"] is True and cells["dialog"]["focus"] == ["Keep editing"]
        for key in ("in-place", "in-place-placing", "in-place-taken", "in-place-selected", "in-place-painting", "in-place-leave", "in-place-saving", "in-place-refused", "in-place-card"):
            c = cells[key]
            assert c["tab"] and c["marks"] and c["dims"] >= 2 and c["inert"] == 2, key
            assert c["edit"] == [["Zoom out", "Zoom in", "Fit the world"]], "while the editor is open the group holds no edit control"
            assert c["inbox"] == "Waiting for you, 4 decisions", "the inbox icon stays live"
        assert cells["in-place-leave"]["dialog"] is True and cells["in-place-leave"]["dims"] == 3 and cells["in-place-leave"]["focus"] == ["Keep editing"]
        assert "Saving the layout" in cells["in-place-saving"]["text"] and "Load the stored layout" in cells["in-place-refused"]["text"]
        assert "Place: Desk" in cells["in-place-placing"]["text"] and "A desk is already on that tile." in cells["in-place-taken"]["text"]
        assert cells["phone"]["edit"] == [] and cells["phone"]["tab"] is False


def test_the_gallery_module_is_fictional_and_wired_by_one_import_and_one_call():
    text = (DEMO / "gallery-editor_tools.js").read_text(encoding="utf-8")
    assert "https://" not in text and "http://" not in text and "@" not in text
    gallery = (DEMO / "gallery.js").read_text(encoding="utf-8")
    assert gallery.count("gallery-editor_tools.js") == 1 and gallery.count("EDITOR_TOOLS") == 2 and "  EDITOR_TOOLS,\n" in gallery
    people = set(re.findall(r"\b(Ada|Bruno|Clara|Dana|Northwind)\b", text))
    assert people <= {"Ada", "Bruno", "Northwind"}


# --- the review's findings (group D) ---------------------------------------------------------------------------------------------

REVIEW = r"""
import "@FAKE@";
import { createDiscardDialog } from "@JS@/blocks/editor-dialog.js";
import { createEditorTab } from "@JS@/blocks/editor-tab.js";
import { createEditorNotice } from "@JS@/blocks/editor-notice.js";
import { numberField } from "@JS@/blocks/editor-fields.js";
import { createEditorCatalog } from "@JS@/blocks/editor-catalog.js";
const out = {};
// the discard dialog gives the focus back to the control that opened it, once it closes
const opener = document.createElement("button");
opener.focus();
const d = createDiscardDialog({ onKeep: () => d.close(), onDiscard: () => {} });
d.open();
out.inside = document.activeElement === d.buttons.keep;
d.buttons.keep.click();
out.back = [d.el.hidden, document.activeElement === opener];
d.open();
d.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
out.escBack = document.activeElement === opener;
// while saving, a tab chosen by a click or an arrow key is not passed on; the header stays drawn enabled, as the board draws it
const calls = [];
const names = ["onLeave", "onAskDiscard", "onTab", "onUndo", "onRedo", "onSave", "onLoad", "onCopy", "onStopPlacing", "onMove", "onRotate", "onColour", "onRemove", "onPlace",
  "onSearch", "onCategory", "onPick", "onFloorKind", "onFloorColour", "onPaint", "onWallColour", "onSize", "onSlot"];
const t = createEditorTab(Object.fromEntries(names.map((n) => [n, (...a) => calls.push([n, ...a])])));
const room = { name: "Engineering", floorKind: "Marble", floorColour: "#C9D1DC", paint: false, wallColour: "#EEF1F4", width: 16, depth: 12, slot: "4", slots: [{ value: "4", label: "Slot 4 (Engineering)" }] };
const base = { phase: "saving", undo: 1, redo: 0, notice: null, selected: { mode: "none" }, catalog: { pieces: [], query: "", category: "All categories" }, room };
const arrow = () => t.parts.head.el.querySelector(".wb-blk-ed-tabs").listeners.keydown.forEach((fn) => fn({ key: "ArrowLeft", preventDefault() {} }));
t.set(base);
t.parts.head.tabs[0].click(); arrow();
out.savingTabs = [calls.filter((c) => c[0] === "onTab").length, t.parts.head.tabs[0].disabled];
t.set({ ...base, phase: "dirty" });
t.parts.head.tabs[0].click();
out.dirtyTabs = calls.filter((c) => c[0] === "onTab");
// the same notice set again keeps its alert node: it is not announced again; another notice is
const n = createEditorNotice({ onLoad: () => {}, onCopy: () => {} });
n.set({ kind: "changed" });
const alert = n.el.children[0];
n.set({ kind: "changed" });
out.sameAlert = [n.el.children[0] === alert, alert.dropped || 0];
n.set({ kind: "base" });
out.otherAlert = n.el.children[0] !== alert && n.el.children[0].attrs.role === "alert";
n.set(null); n.set({ kind: "changed" });
out.again = n.el.children[0] !== alert && !n.el.hidden;
// an emptied number field sends nothing and shows the value it was given again; a number is sent rounded
const sent = [];
const f = numberField("Width", (v) => sent.push(v));
f.set({ value: 16 });
for (const typed of ["", "  ", "12.6"]) { f.input.value = typed; f.input.listeners.change.forEach((fn) => fn({})); }
out.field = [sent, f.input.value];
f.input.value = ""; f.input.listeners.change.forEach((fn) => fn({}));
out.restored = f.input.value;
// a tile is drawn again when the piece's art, its exported flag or its name changes under the same id
const c = createEditorCatalog({ onSearch: () => {}, onCategory: () => {}, onPick: () => {} });
const desk = { id: "desk", name: "Desk", category: "Desks and seats", w: 2, h: 1, exported: false };
c.set({ pieces: [desk], query: "", category: "All categories" });
const first = c.parts.items.children[0];
out.missing = [first.textContent, first.disabled];
c.set({ pieces: [desk], query: "", category: "All categories", placingId: "desk" });
out.kept = c.parts.items.children[0] === first;
c.set({ pieces: [{ ...desk, exported: true, art: "blob:desk" }], query: "", category: "All categories" });
const drawn = c.parts.items.children[0];
out.art = [drawn !== first, drawn.querySelector("img") ? drawn.querySelector("img").attrs.src : null, drawn.disabled];
c.set({ pieces: [{ ...desk, exported: true, art: "blob:desk", name: "Standing desk" }], query: "", category: "All categories" });
out.renamed = c.parts.items.children[0].textContent;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_findings_of_the_review_focus_saving_notices_fields_and_tiles(tmp_path):
    o = run_node(tmp_path, REVIEW)
    assert o["inside"] is True and o["back"] == [True, True], "Keep editing closes the dialog and gives the focus back to its opener"
    assert o["escBack"] is True, "Escape too"
    assert o["savingTabs"] == [0, False], "while saving no tab is passed on; the header stays drawn enabled, as the board draws it"
    assert o["dirtyTabs"] == [["onTab", "rooms"]]
    assert o["sameAlert"] == [True, 0], "the same notice is not inserted again (a new alert node is announced again)"
    assert o["otherAlert"] is True and o["again"] is True
    assert o["field"] == [[13], "12.6"] and o["restored"] == "16", "an emptied field sends nothing (Number('') is 0) and shows the given value again"
    assert o["missing"] == ["No picture yetDesk", True] and o["kept"] is True
    assert o["art"] == [True, "blob:desk", False], "art that arrives on a later read is drawn"
    assert o["renamed"] == "Standing desk"
