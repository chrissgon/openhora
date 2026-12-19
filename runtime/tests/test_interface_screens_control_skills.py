"""Tests of SCREEN-18, the Control room's Skills tab (interface/js/screens/control_skills.js, its demo interface/demo/screen-control_skills.js and its section
of interface/css/screens.css): the two frames of its boards (s18-c, s18-p) drawn from the blocks, the panel in the overlay's wide place on a computer and in the
phone's sheet at full, the tabs, the three sections and their content, and what the controls do (the chevron opens and closes a skill's model rows, the
filters keep the skills they match, a tab and Close call their handlers, Copy copies). Offline: Node and the shared fake document, and the files' text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_control_skills.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


DRAW = r"""
import "@FAKE@";
import { createScreen, visibleSkills, ALL_AREAS, ALL_BANDS } from "@JS@/screens/control_skills.js";
import { frames, SKILLS } from "@DEMO@/screen-control_skills.js";
import { agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const all = (root, sel) => Array.from(root.querySelectorAll(sel));
// what a cell shows: its text without the tooltips of its cut values (their bubbles hold the same words, hidden until hovered)
const shown = (n) => n.isText ? n.data : n.attrs.role === "tooltip" ? "" : n.children.map(shown).join("");
const texts = (root, sel) => all(root, sel).map(shown);
const calls = [];
const handlers = { onClose: () => calls.push(["close"]), onTab: (t) => calls.push(["tab", t]), onToggle: (s, o) => calls.push(["toggle", s, o]),
  onFilter: (f) => calls.push(["filter", f]), onCopy: (t) => { calls.push(["copy", t]); return true; } };

const desk = createScreen({ layout: "desk", backdrop, handlers, agentLook });
desk.set(SKILLS);
const panel = desk.panel.el;
const placed = { overlay: desk.frame.overlay.attrs.class, holds: desk.frame.overlay.children[0] === panel, room: desk.el.classList.contains("wb-scr-18-room") };
const tabpanel = all(panel, '[role="tabpanel"]')[0];
const tabAria = all(panel, '[role="tab"]').map((t) => [t.attrs.id, t.attrs["aria-controls"] || null, t.attrs["aria-current"] || null]);
const rows = () => all(panel, "tbody")[0].children.map((r) => [r.attrs.class || "", shown(r.children[0])]);
const sections = all(panel, "section").filter((s) => s !== panel).map((s) => s.attrs["aria-label"]);
const tabs = all(panel, '[role="tab"]').map((t) => [t.textContent, t.attrs["aria-selected"], t.attrs.tabindex]);
const heads = all(panel, "table").map((t) => all(t, "th").map((th) => th.textContent));
const firstRows = rows();
const modelCells = all(panel, "tbody")[0].children[1].children.map(shown);
const unmeasured = all(panel, "tbody")[0].children[3].children.map(shown);
const imported = all(panel, "tbody")[1].children[0].children.map(shown);
const interp = all(panel, "tbody")[2].children.map((r) => r.children.map(shown));
const kv = all(panel, "dt").map((d) => d.textContent);
const copies = all(panel, "button").filter((b) => b.textContent === "Copy").map((b) => b.attrs["aria-label"]);
const codes = texts(panel, "code");

// the chevron closes build-page, then opens check-links
all(panel, "button").find((b) => b.attrs["aria-label"] === "Hide the models of build-page").click();
const closed = rows();
all(panel, "button").find((b) => b.attrs["aria-label"] === "Show the models of check-links").click();
const reopenedRows = rows();

// the filters: Band keeps the skills of that band; the search keeps the names that hold its words; none left shows the empty block
const selects = all(panel, "select");
selects[1].value = "needs a test"; selects[1].listeners.change[0]();
const byBand = rows();
const count = all(panel, "h3")[0].textContent;
selects[1].value = ALL_BANDS; selects[1].listeners.change[0]();
const input = all(panel, 'input[type="search"]')[0];
input.value = "LINKS"; input.listeners.input[0]();
const bySearch = rows();
const keptInput = all(panel, 'input[type="search"]')[0] === input;
input.value = "nothing-like-this"; input.listeners.input[0]();
const none = { tables: all(panel, "table").length, empty: texts(panel, '[role="status"]').includes("No skill matches the filters."), head: all(panel, "h3")[0].textContent };
input.value = ""; input.listeners.input[0]();

// the tabs, the arrow keys, Close and Copy
all(panel, '[role="tab"]')[0].click();
all(panel, '[role="tab"]')[1].click();
all(panel, '[role="tablist"]')[0].listeners.keydown[0]({ key: "End", preventDefault() {} });
all(panel, "button").find((b) => b.attrs["aria-label"] === "Copy the next command for summarize-notes").click();
await new Promise((r) => setTimeout(r, 0));
all(panel, "button").find((b) => b.attrs["aria-label"] === "Close").click();
const afterClose = { overlay: desk.frame.overlay.attrs.class, kids: desk.frame.overlay.children.length, room: desk.el.classList.contains("wb-scr-18-room") };
panel.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
const closes = calls.filter((c) => c[0] === "close").length;
desk.set(SKILLS);
const reopened = { overlay: desk.frame.overlay.attrs.class, holds: desk.frame.overlay.children[0] === panel, room: desk.el.classList.contains("wb-scr-18-room") };

const phone = createScreen({ layout: "phone", backdrop, handlers, agentLook });
phone.set(SKILLS);
const sheet = phone.frame.shell.sheet;

const drawn = frames({ backdrop });
console.log(JSON.stringify({
  ...placed, afterClose, closes, reopened, tabAria, tabpanel: tabpanel ? [tabpanel.attrs.id, tabpanel.attrs["aria-labelledby"]] : null,
  panelName: panel.attrs["aria-label"],
  title: all(panel, "h2")[0].textContent, tabs, tablist: all(panel, '[role="tablist"]')[0].attrs["aria-label"], sections, heads,
  firstRows, modelCells, unmeasured, imported, interp, kv, copies, codes,
  note: all(panel, "p").map((p) => p.textContent).find((t) => t.startsWith("For build-page")),
  legend: texts(panel, '[role="group"] .pui-badge'), proof: texts(panel, '[role="status"]').find((t) => t.startsWith("Proof checks")),
  closed, reopenedRows, byBand, count, bySearch, keptInput, none, calls,
  filterFn: visibleSkills(SKILLS.skills, { area: "marketing", band: ALL_BANDS, query: "" }).map((s) => s.name),
  phone: { position: sheet.position(), sheetName: sheet.el.attrs["aria-label"], inSheet: sheet.content().el === phone.panel.el, name: phone.panel.el.attrs["aria-label"],
    tabs: all(phone.panel.el, '[role="tab"]').map((t) => t.textContent), sections: all(phone.panel.el, "section").filter((s) => s !== phone.panel.el).length },
  frames: Object.fromEntries(Object.entries(drawn).map(([id, f]) => [id, f.caption])),
  deskFrame: { cls: drawn["s18-c"].el.attrs.class, shifted: drawn["s18-c"].el.querySelector(".is-beside-panel") !== null,
    top: drawn["s18-c"].el.textContent.includes("Northwind site"), follow: drawn["s18-c"].el.textContent.includes("Add the pricing page"),
    panel: drawn["s18-c"].el.textContent.includes("Proof checks. Measurement: ok. Image: ok.") },
  phoneFrame: drawn["s18-p"].el.textContent.includes("summarize-notes"),
}));
"""


@needs_node
def test_the_desk_frame_puts_the_control_room_in_the_wide_place_with_its_tabs(tmp_path):
    out = node(tmp_path, DRAW)
    assert out["overlay"] == "wb-scr-overlay is-wide" and out["holds"]
    assert out["room"], "the frame carries the room's mark while the room is in the wide drawer: the toasts stand left of it"
    assert out["panelName"] == "Control room, Skills" and out["title"] == "Control room"
    assert out["tablist"] == "Control room"
    assert out["tabs"] == [["Skills", "true", "0"], ["Costs", "false", "-1"], ["Connections", "false", "-1"]]
    ids = [a[0] for a in out["tabAria"]]
    assert all(ids) and len(set(ids)) == 3
    assert out["tabpanel"] == [out["tabAria"][0][1], ids[0]], "the open tab controls the tab panel, which its tab labels"
    assert [a[1] is None for a in out["tabAria"]] == [False, True, True], "only the open tab names a panel: the others' bodies are other screens"
    assert [a[2] for a in out["tabAria"]] == [None, None, None], "a tab is selected, never the current page"
    assert out["sections"] == ["Skills", "Imported", "Interpreter"]


@needs_node
def test_the_skills_section_draws_the_board(tmp_path):
    out = node(tmp_path, DRAW)
    assert out["note"] == "For build-page, auto would choose example-model-a; recommended: example-model-a."
    assert out["heads"][0] == ["Skill or model", "Version", "Area", "Band", "Cause", "Score", "Mean", "Runs", "Evidence", "Price", "Expected cost"]
    assert [r[1] for r in out["firstRows"]] == ["build-page", "example-model-arecommendedauto", "example-model-b", "example-model-c", "check-links", "write-post"]
    assert [r[0] for r in out["firstRows"]][:2] == ["wb-blk-trow-skill", "wb-blk-trow-model"]
    assert out["modelCells"][3:] == ["reliable", "full test passed", "0.86", "0.91", "9", "lab", "3 / 15 per M", "$0.04"]
    assert out["unmeasured"][5:] == ["-", "-", "0", "community", "no price known", "-"], "an unmeasured model shows dashes, never zeros"
    assert out["legend"] == ["reliable", "watch", "needs a test"]
    assert out["proof"] == "Proof checks. Measurement: ok. Image: ok."


@needs_node
def test_the_imported_and_interpreter_sections_draw_the_board(tmp_path):
    out = node(tmp_path, DRAW)
    assert out["heads"][1] == ["Skill", "Origin", "Commit", "Step", "Audit", "Keys", "Area", "Owner", "Band"]
    assert out["imported"] == ["summarize-notes", "notes-tools.example", "e4f1a7c", "vetted", "no concern", "1 assumed", "marketing", "Clara",
                               "example-model-aneeds a testpreliminaryyour machine only"]
    assert out["heads"][2] == ["Model", "Route", "Language", "Band"]
    assert out["interp"] == [["example-model-a", "daily", "English", "reliable"], ["example-model-b", "fallback", "English", "below the gate"],
                             ["example-model-a", "daily", "Spanish", "needs a run"]]
    assert out["kv"] == ["Status", "Daily", "Retention", "Fallback", "Retention"]
    assert out["copies"] == ["Copy the command for summarize-notes", "Copy the next command for summarize-notes", "Copy the command for the interpreter"]
    assert "openhora skill-test summarize-notes --model example-model-a --project northwind-site" in out["codes"]
    assert "openhora skill-audit summarize-notes --project northwind-site" in out["codes"]
    assert "openhora accept-config --widen --project northwind-site" in out["codes"]
    assert "interpret" in out["codes"]


@needs_node
def test_the_controls_do_what_the_board_says(tmp_path):
    out = node(tmp_path, DRAW)
    assert [r[1] for r in out["closed"]] == ["build-page", "check-links", "write-post"], "the chevron hides the model rows"
    assert [r[1] for r in out["reopenedRows"]] == ["build-page", "check-links", "example-model-a", "write-post"]
    assert [r[1] for r in out["byBand"]] == ["write-post"] and out["count"] == "Skills1"
    assert [r[1] for r in out["bySearch"]] == ["check-links", "example-model-a"] and out["keptInput"], "the search keeps its field across redraws"
    assert out["none"] == {"tables": 2, "empty": True, "head": "Skills0"}
    assert out["filterFn"] == ["check-links", "write-post"]
    calls = out["calls"]
    assert ["toggle", "build-page", False] in calls and ["toggle", "check-links", True] in calls
    assert ["filter", {"area": "All areas", "band": "needs a test", "query": ""}] in calls
    assert ["tab", "costs"] in calls and ["tab", "connections"] in calls, "a click and the End key open a tab"
    assert ["tab", "skills"] not in calls, "the open tab calls nothing"
    assert ["copy", "openhora skill-audit summarize-notes --project northwind-site"] in calls
    assert out["afterClose"] == {"overlay": "wb-scr-overlay", "kids": 0, "room": False}, "Close takes the room away, and the frame's mark with it"
    assert out["closes"] == 1, "Close tells the caller once; Escape on a closed room tells nothing"
    assert out["reopened"] == {"overlay": "wb-scr-overlay is-wide", "holds": True, "room": True}, "set opens the room again"


@needs_node
def test_the_phone_puts_the_control_room_in_the_sheet_at_full(tmp_path):
    out = node(tmp_path, DRAW)
    assert out["phone"] == {"position": "full", "sheetName": "Control room, full", "inSheet": True, "name": "Control room, Skills",
                            "tabs": ["Skills", "Costs", "Connections"], "sections": 3}


@needs_node
def test_the_demo_draws_both_frames_with_the_boards_captions(tmp_path):
    out = node(tmp_path, DRAW)
    assert out["frames"] == {"s18-c": "1440 px, default", "s18-p": "390 px, default"}
    assert out["deskFrame"] == {"cls": "wb-scr-desk has-follow has-panel wb-scr-18-room", "shifted": True, "top": True, "follow": True, "panel": True}
    assert out["phoneFrame"]


def test_the_toasts_stand_left_of_the_wide_drawer_not_of_a_narrow_one():
    # The toasts block's `shifted` offsets the stack by the narrow drawer (380 px); the Control room is the 700 px drawer, so the room's mark on the frame
    # puts the stack 16 px left of it, as the boards s18-c, s19-c and s20-c draw it (the toast at x 332-714, the drawer from x 730). Open question of the
    # toasts block (UB-06): an offset beside the wide drawer, so that no screen places the stack itself; until then the three tabs share this one rule.
    from test_interface_blocks import rule
    css = CSS.read_text(encoding="utf-8")
    assert rule('.wb-scr-18-room:has(> .wb-scr-overlay.is-wide) > [role="region"][aria-live]', css) == \
        {"right": "calc(var(--wb-scr-right) + var(--wb-panel-wide) + var(--wb-edge))"}, \
        "right of the stack: the rail's column, the wide drawer and one edge; no left bound, so the 380 px toast keeps its width; and only while the wide " \
        "drawer stands, so that a mark left on a hosting frame whose drawer place another screen took moves nothing (H-2)"
    frame = (INTERFACE / "css" / "screens.css").read_text(encoding="utf-8")
    assert re.search(r"--wb-scr-right: calc\(var\(--wb-edge\) \+ var\(--wb-rail-w\) \+ var\(--wb-rail-gap\)\)", frame), "the drawer's right edge is the rail's column"
    assert "is-20-open" not in css, "one rule for the three tabs, none of a tab's own"


PHONE = r"""
import "@FAKE@";
import { FakeNode } from "@FAKE@";
import { createScreen } from "@JS@/screens/control_skills.js";
import { SKILLS } from "@DEMO@/screen-control_skills.js";
import { agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const calls = [];
const s = createScreen({ layout: "phone", backdrop, agentLook, handlers: { onClose: () => calls.push("close"), frame: { phone: { onSheetClose: () => calls.push("sheet") } } } });
s.set(SKILLS);
const sheet = s.frame.shell.sheet;
const opened = { position: sheet.position(), view: sheet.content() && sheet.content().view };
sheet.setPosition("collapsed");   // a drag down, the handle or the down arrow
const dragged = calls.splice(0);
s.set(SKILLS);
const again = sheet.position();
s.panel.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
sheet.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
const escaped = calls.splice(0);

// the focus: a browser drops it from a node taken out of the page, so the fake document does the same
const leaves = (n) => { const a = document.activeElement; if (a && n && n.contains && n.parent && n.contains(a)) document.activeElement = null; };
const proto = FakeNode.prototype;
for (const name of ["append", "replaceChildren"]) {
  const was = proto[name];
  proto[name] = function (...items) { if (name === "replaceChildren") this.children.forEach(leaves); items.forEach(leaves); return was.apply(this, items); };
}
{ const was = proto.insertBefore; proto.insertBefore = function (node, ref) { leaves(node); return was.call(this, node, ref); }; }
{ const was = proto.remove; proto.remove = function () { leaves(this); return was.call(this); }; }
const desk = createScreen({ layout: "desk", backdrop, agentLook, handlers: { onFilter: () => {} } });
desk.set(SKILLS);
const band = Array.from(desk.panel.el.querySelectorAll("select"))[1];
band.focus();
band.value = "watch"; band.listeners.change[0]();
const bandKept = document.activeElement === band;
const search = Array.from(desk.panel.el.querySelectorAll('input[type="search"]'))[0];
search.focus();
search.value = "b"; search.listeners.input[0]();
const searchKept = document.activeElement === search;
desk.set(SKILLS);
const redrawKept = document.activeElement === search;
console.log(JSON.stringify({ opened, dragged, again, escaped, bandKept, searchKept, redrawKept }));
"""


@needs_node
def test_on_the_phone_the_sheet_brought_down_tells_the_caller_once(tmp_path):
    out = node(tmp_path, PHONE)
    assert out["opened"] == {"position": "full", "view": "control-room"}, "the room's position is kept under the name the three tabs share"
    assert out["dragged"] == ["close", "sheet"], "a drag down tells the screen's onClose, then the caller's own sheet handler"
    assert out["again"] == "full", "set opens the room again"
    assert out["escaped"] == ["close", "sheet"], "Escape reaches the panel and the sheet: the caller hears it once"


@needs_node
def test_a_filter_keeps_the_focus_across_the_redraw_it_causes(tmp_path):
    out = node(tmp_path, PHONE)
    assert out["bandKept"], "the Band filter keeps the focus after its change redraws the tab"
    assert out["searchKept"], "the search keeps the focus while the person types"
    assert out["redrawKept"], "a redraw by the caller keeps it too"


def section_text() -> str:
    text = CSS.read_text(encoding="utf-8")
    start = text.index("/* --- SCREEN-18 Control room, Skills tab --- */\n")
    end = text.index("/* --- SCREEN-19 ", start)
    return text[start:end]


def test_the_stylesheet_section_is_one_line_rules_in_its_namespace_with_tokens_only():
    body = section_text()
    assert body.endswith("\n\n\n")
    rules = [ln for ln in re.sub(r"/\*.*?\*/", "", body, flags=re.S).splitlines() if ln.strip()]
    assert rules, "the section holds the screen's rules"
    for line in rules:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), line
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-18-" in selector, selector
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(", line), line
    assert "wb-blk" not in body


def test_the_screen_module_names_no_block_class_and_wraps_node_lists():
    text = (INTERFACE / "js" / "screens" / "control_skills.js").read_text(encoding="utf-8")
    assert text.startswith("// @ts-check") and "wb-blk" not in text
    assert "querySelectorAll" not in text or "Array.from" in text


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-2) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "control_skills", 'import { SKILLS } from "@DEMO@/screen-control_skills.js";', 'SKILLS', 'null', "s.panel.el",
                 '{ onClose: () => calls.push("close") }')
    check_hosted(out, desk_place="wb-scr-overlay is-wide", phone_place="full")


HOSTED_MARK = r"""
import "@FAKE@";
import { createDesktopFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/control_skills.js";
import { SKILLS } from "@DEMO@/screen-control_skills.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const host = createDesktopFrame({ backdrop });
const calls = [];
const s = createScreen({ frame: host, handlers: { onClose: () => calls.push("close") } });
const mark = () => host.el.classList.contains("wb-scr-18-room");
s.set(SKILLS);
const shown = { mark: mark(), place: host.overlay.attrs.class };
const other = document.createElement("section");
host.setOverlay(other, "drawer");
s.set(null);
const taken = { mark: mark(), kept: host.overlay.children[0] === other, calls: calls.slice() };
s.set(SKILLS);
const again = { mark: mark(), holds: host.overlay.children[0] === s.panel.el, place: host.overlay.attrs.class };
s.panel.el.querySelectorAll("button").find((b) => b.attrs["aria-label"] === "Close").click();
const closed = { mark: mark(), empty: host.overlay.children.length === 0, calls: calls.slice() };
console.log(JSON.stringify({ shown, taken, again, closed }));
"""


@needs_node
def test_hosted_on_a_computer_the_rooms_mark_follows_the_room_on_the_hosting_frame(tmp_path):
    out = node(tmp_path, HOSTED_MARK)
    assert out["shown"] == {"mark": True, "place": "wb-scr-overlay is-wide"}, "the room stands in the host's wide drawer and marks the host's frame"
    assert out["taken"] == {"mark": False, "kept": True, "calls": []}, \
        "another screen took the drawer place: closing the room leaves that screen's content, takes the mark off and tells nobody"
    assert out["again"] == {"mark": True, "holds": True, "place": "wb-scr-overlay is-wide"}, "set again, the room stands in the wide drawer again"
    assert out["closed"] == {"mark": False, "empty": True, "calls": ["close"]}, "Close takes the room and its mark away and tells the caller once"
