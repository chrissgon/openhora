"""Tests of SCREEN-15, the room board (interface/js/screens/room_board.js), its demo (interface/demo/screen-room_board.js) and its section of
interface/css/screens.css: on a computer the place panel (UB-18) with the board view in the frame's right drawer over the building's chrome, the toast
shifted left of it; on the phone the same panel in the phone shell's bottom sheet at half; the board's sections, counts, rows and held command as the
boards s15-c and s15-p draw them; a waiting row opening its decision's card and any other row the task's detail (FLOW-25); the arrow keys moving through
the rows; Close and Escape closing it; Copy and Try again calling their handlers; the frames the demo returns with their captions.
Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_room_board.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"
SCREEN = INTERFACE / "js" / "screens" / "room_board.js"

SECTIONS = ["Waiting for you", "To do", "In progress", "Done"]
ROWS = [
    "Which plans go on the pricing page?, Ada, working",
    "Check the links of the pricing page, Ada, ready",
    "Write the plan cards, Ada, planned",
    "Build the pricing table, Ada, running",
    "Set up the page skeleton, Ada, done",
]


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


COMMON = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/room_board.js";
import { frames, ENGINEERING } from "@DEMO@/screen-room_board.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const SECTION_NAMES = ["Waiting for you", "To do", "In progress", "Done"];
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
const sections = (root) => [...root.walk()].filter((n) => n.tagName === "SECTION" && SECTION_NAMES.includes(n.attrs["aria-label"]));
const counts = (root) => sections(root).map((s) => [s.attrs["aria-label"], s.querySelector("h3 .pui-badge").textContent]);
const notes = (root) => sections(root).map((s) => { const p = s.querySelector("p"); return p ? p.textContent : null; });
const buttons = (root) => [...root.walk()].filter((n) => n.tagName === "BUTTON");
const rows = (root) => buttons(root).filter((b) => b.attrs["data-id"]);
const named = (root, word) => buttons(root).find((b) => b.textContent === word);
const press = (node, key) => (node.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {} }));
"""


DESK = COMMON + r"""
const calls = [];
const handlers = { onClose: () => calls.push("close"), onOpenCard: (id) => calls.push(`card ${id}`), onOpenTask: (id) => calls.push(`task ${id}`),
  onCopy: (t) => { calls.push(`copy ${t}`); return true; }, onRetry: () => calls.push("retry") };
const s = createScreen({ layout: "desk", backdrop, handlers, agentLook });
dressDesk(s.frame, { toasts: { ...CHROME.toasts, shifted: true } });
const before = { overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden };
s.set({ board: ENGINEERING });
const drawer = s.frame.overlay.children[0];
const held = rows(drawer)[1];
const opened = {
  overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, holds: drawer === s.panel.el, region: drawer.attrs["aria-label"], role: drawer.attrs.role,
  title: drawer.querySelector("h2").textContent, sections: sections(drawer).map((x) => x.attrs["aria-label"]), counts: counts(drawer), notes: notes(drawer),
  rows: rows(drawer).map((b) => b.attrs["aria-label"]), waitingAccent: rows(drawer).map((b) => b.classList.contains("is-waiting")),
  waitingWord: rows(drawer)[0].querySelector(".wb-blk-pl-sw").textContent,
  extra: rows(drawer)[0].textContent.includes("waits for you: question"),
  held: held.textContent.includes("held: slots full"), code: drawer.querySelector("code").textContent, copyName: byName(drawer, "Copy: the held task") !== null,
  close: byName(drawer, "Close") !== null, back: drawer.textContent.includes("Back to"), grip: buttons(drawer).some((b) => (b.attrs["aria-label"] || "").startsWith("Panel size")),
  order: s.el.children.map((c) => c.attrs.class),
  chrome: { top: s.frame.top.el.textContent.includes("Northwind site"), follow: s.frame.follow.el.textContent.includes("Add the pricing page"),
    list: s.frame.list.el.textContent.includes("Back to the city"), rail: s.frame.rail.el.classList.contains("is-placed"),
    toasts: s.frame.toasts.el.classList.contains("is-beside-panel"), toastText: s.frame.toasts.el.textContent, panel: s.frame.el.attrs.class },
};
// FLOW-25: a waiting row opens its decision's card, any other row the task's detail
for (const b of rows(drawer)) b.click();
named(drawer, "Copy").click();
await new Promise((r) => setTimeout(r, 0));
const copied = byName(drawer, "Copied") !== null;
// the arrow keys move through every row of the board
const list = drawer.querySelector(".pui-card-content").children[0];
rows(drawer)[0].focus();
press(list, "ArrowDown");
const afterDown = document.activeElement.attrs["data-id"];
press(list, "End");
const afterEnd = document.activeElement.attrs["data-id"];
// a second set while open keeps the drawer and redraws its body
s.set({ board: { ...ENGINEERING, waiting: [] } });
const redrawn = { same: s.frame.overlay.children[0] === drawer, sections: sections(drawer).map((x) => x.attrs["aria-label"]), counts: counts(drawer), notes: notes(drawer) };
rows(drawer)[0].click();
byName(drawer, "Close").click();
const afterClose = { overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, kids: s.frame.overlay.children.length };
// opened again, then Escape closes it
s.set({ board: ENGINEERING });
press(s.panel.el, "Escape");
const afterEscape = { hidden: s.frame.overlay.hidden };
// a failed read, an empty room and the Reception's task with no agent: the block's own states, in the same drawer
s.set({ board: { state: "error", room: "Engineering", error: "The board could not be read." } });
const failed = { text: s.panel.el.textContent, sections: sections(s.panel.el).length };
named(s.panel.el, "Try again").click();
s.set({ board: { state: "ready", room: "Design" } });
const empty = { region: s.panel.el.attrs["aria-label"], text: s.panel.el.textContent.includes("No task in this room yet.") };
s.set({ board: { state: "ready", room: "Reception", todo: [{ id: "r1", title: "Plan the Harbor app release", agent: null, state: "requested" }] } });
const reception = rows(s.panel.el).map((b) => b.attrs["aria-label"]);
s.set({ board: null });
const nulled = { hidden: s.frame.overlay.hidden };
console.log(JSON.stringify({ before, opened, calls, copied, afterDown, afterEnd, redrawn, afterClose, afterEscape, failed, empty, reception, nulled }));
"""


@needs_node
def test_on_a_computer_the_board_stands_in_the_right_drawer_over_the_chrome(tmp_path):
    o = node(tmp_path, DESK)
    assert o["before"] == {"overlay": "wb-scr-overlay", "hidden": True}, "nothing is open before the board is set"
    d = o["opened"]
    assert d["overlay"] == "wb-scr-overlay is-drawer" and d["hidden"] is False and d["holds"], "the panel stands in the frame's right drawer"
    assert d["region"] == "Engineering board" and d["role"] == "region" and d["title"] == "Engineering"
    assert d["sections"] == SECTIONS, "the waiting rows first, then To do, In progress and Done"
    assert d["counts"] == [["Waiting for you", "1"], ["To do", "2"], ["In progress", "2"], ["Done", "1"]], "In progress counts the waiting task too"
    assert d["notes"] == [None, None, "The waiting task above is in progress too.", "Today only, by the runtime's clock."]
    assert d["rows"] == ROWS
    assert d["waitingWord"] == "working", "the waiting row says its agent is working, as both boards draw it"
    assert d["waitingAccent"] == [False, False, False, False, False], "the boards draw no row in the waiting accent: Ada is working on it"
    assert d["extra"], "the waiting row says what it waits for"
    assert d["held"] and d["code"] == "openhora tasks --held --project northwind-site" and d["copyName"], "the held row carries its reason and its command"
    assert d["close"] and not d["back"] and not d["grip"], "the board's drawer has Close, no Back and no handle"
    assert d["order"][0] == "wb-scr-world" and d["order"][-1] == "wb-scr-overlay is-drawer"
    c = d["chrome"]
    assert c["top"] and c["follow"] and c["list"] and c["rail"], "the top bar, the follow bar, the list and the rail stay"
    assert c["toasts"] and "Bruno" in c["toastText"], "the toast stands left of the open drawer"
    assert c["panel"] == "wb-scr-desk has-follow has-panel", "the feed stays closed at the foot"
    assert o["calls"][:6] == ["card t31", "task t32", "task t33", "task t34", "task t30", "copy openhora tasks --held --project northwind-site"]
    assert o["copied"], "Copy turns to Copied"
    assert o["afterDown"] == "t32" and o["afterEnd"] == "t30", "the arrow keys move through the rows of every section"
    r = o["redrawn"]
    assert r["same"] and r["sections"] == SECTIONS[1:] and r["counts"][1] == ["In progress", "1"] and r["notes"][1] is None, \
        "with no waiting row, the section is not drawn and In progress says nothing of it"
    assert o["calls"][6] == "task t32", "once nothing waits, the row opens the task's detail"
    assert o["afterClose"] == {"overlay": "wb-scr-overlay", "hidden": True, "kids": 0}, "Close goes back to the building"
    assert o["afterEscape"] == {"hidden": True}, "Escape closes the drawer"
    assert o["calls"][7:9] == ["close", "close"], "each close is told once"
    assert "The board could not be read." in o["failed"]["text"] and o["failed"]["sections"] == 0
    assert o["calls"][9] == "retry"
    assert o["empty"] == {"region": "Design board, empty", "text": True}
    assert o["reception"] == ["Plan the Harbor app release, no agent, requested"]
    assert o["nulled"] == {"hidden": True} and o["calls"][10:] == ["close"], "a null board closes the panel"


PHONE = COMMON + r"""
const calls = [];
const s = createScreen({ layout: "phone", backdrop, handlers: { onClose: () => calls.push("close"), onOpenCard: (id) => calls.push(`card ${id}`),
  onOpenTask: (id) => calls.push(`task ${id}`), frame: { phone: { onSheetClose: () => calls.push("sheet") } } }, agentLook });
dressPhone(s.frame, { toasts: { ...CHROME.toasts, items: [] } });
const sheet = s.frame.shell.sheet.el;
const before = { label: sheet.attrs["aria-label"] };
s.set({ board: ENGINEERING });
const opened = {
  label: sheet.attrs["aria-label"], half: sheet.classList.contains("is-half"), inSheet: [...sheet.walk()].includes(s.panel.el), region: s.panel.el.attrs["aria-label"],
  title: s.panel.el.querySelector("h2").textContent, sections: sections(s.panel.el).map((x) => x.attrs["aria-label"]), counts: counts(s.panel.el),
  rows: rows(s.panel.el).map((b) => b.attrs["aria-label"]), code: s.panel.el.querySelector("code").textContent,
  grips: buttons(sheet).filter((b) => (b.attrs["aria-label"] || "").startsWith("Panel size")).map((b) => b.attrs["aria-label"]),
  overlay: s.frame.overlay.hidden, toasts: s.frame.toasts.el.children.length, rail: s.frame.rail.rail.classList.contains("is-row"),
  zoom: buttons(s.frame.shell.el).filter((b) => b.attrs["aria-label"] === "Zoom out" || b.attrs["aria-label"] === "Zoom in").length,
  follow: s.frame.shell.el.textContent.includes("Add the pricing page"), spend: s.frame.shell.el.textContent.includes("$2.41 today"),
};
rows(s.panel.el)[0].click();
rows(s.panel.el)[3].click();
byName(s.panel.el, "Close").click();
const closed = { label: sheet.attrs["aria-label"], shown: !s.panel.el.parent.hidden };
s.set({ board: ENGINEERING });
press(s.panel.el, "Escape");
const escaped = { label: sheet.attrs["aria-label"] };
console.log(JSON.stringify({ before, opened, closed, escaped, calls }));
"""


@needs_node
def test_on_the_phone_the_board_opens_in_the_sheet_at_half(tmp_path):
    o = node(tmp_path, PHONE)
    assert o["before"]["label"] == "Feed, one line", "before the board opens the sheet holds the feed's line"
    p = o["opened"]
    assert p["label"] == "Engineering board, half" and p["half"] and p["inSheet"], "the panel is in the shell's sheet at half"
    assert p["region"] == "Engineering board" and p["title"] == "Engineering" and p["sections"] == SECTIONS
    assert p["counts"] == [["Waiting for you", "1"], ["To do", "2"], ["In progress", "2"], ["Done", "1"]]
    assert p["rows"] == ROWS and p["code"] == "openhora tasks --held --project northwind-site"
    assert p["grips"] == ["Panel size, half"], "one handle, the sheet's"
    assert p["overlay"] is True, "nothing stands over the column"
    assert p["toasts"] == 0, "the phone board shows no toast"
    assert p["rail"] and p["zoom"] == 2 and p["follow"] and p["spend"], "the spend row, the follow bar, the agents' row and the two zoom buttons stay"
    assert o["closed"] == {"label": "Feed, one line", "shown": False}, "Close brings the sheet back to the feed's line"
    assert o["escaped"] == {"label": "Feed, one line"}
    assert o["calls"] == ["card t31", "task t34", "close", "sheet", "close", "sheet"], "rows open their card or detail; each close is told once"



# The review's fixes on the phone: a close leaves the focus on the sheet's handle, never on a control of the hidden sheet; another room shown in the open
# sheet takes the sheet's name and its own position key.
PHONE_FOCUS = COMMON + r"""
const bubble = (node, key) => { let stopped = false; const ev = { key, target: node, preventDefault() {}, stopPropagation() { stopped = true; } };
  for (let at = node; at && !stopped; at = at.parent) (at.listeners.keydown || []).forEach((fn) => fn(ev)); };
const s = createScreen({ layout: "phone", backdrop, agentLook });
dressPhone(s.frame, { toasts: { ...CHROME.toasts, items: [] } });
const sheet = s.frame.shell.sheet;
s.set({ board: ENGINEERING });
s.set({ board: { ...ENGINEERING, room: "Design" } });
const swapped = { label: sheet.el.attrs["aria-label"], view: sheet.content().view, title: s.panel.el.querySelector("h2").textContent };
const close = byName(s.panel.el, "Close");
close.focus();
bubble(close, "Escape");
const escaped = { label: sheet.el.attrs["aria-label"], onGrip: document.activeElement === sheet.grip };
s.set({ board: ENGINEERING });
byName(s.panel.el, "Close").focus();
byName(s.panel.el, "Close").click();
const clicked = { label: sheet.el.attrs["aria-label"], onGrip: document.activeElement === sheet.grip };
console.log(JSON.stringify({ swapped, escaped, clicked }));
"""


@needs_node
def test_on_the_phone_a_close_gives_the_focus_to_the_handle_and_another_room_takes_the_sheet(tmp_path):
    o = node(tmp_path, PHONE_FOCUS)
    assert o["swapped"] == {"label": "Design board, half", "view": "board/design", "title": "Design"}, "the sheet names the room shown"
    assert o["escaped"] == {"label": "Feed, one line", "onGrip": True}, "Escape closes the sheet and the focus stands on its handle"
    assert o["clicked"] == {"label": "Feed, one line", "onGrip": True}, "Close too"

FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-room_board.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const out = {};
for (const [id, f] of Object.entries(drawn)) {
  out[id] = { caption: f.caption, cls: f.el.attrs.class, ground: [...f.el.walk()].some((n) => n.attrs && n.attrs.class === `ground is-${id.includes("-p") ? "phone" : "desk"}`),
    board: [...f.el.walk()].some((n) => n.attrs && n.attrs["aria-label"] === "Engineering board"), text: f.el.textContent.includes("Which plans go on the pricing page?") };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_demo_draws_every_frame_of_the_board_with_its_caption(tmp_path):
    o = node(tmp_path, FRAMES)
    assert list(o) == ["s15-c", "s15-p"]
    assert o["s15-c"]["caption"] == "1440 px, default" and o["s15-p"]["caption"] == "390 px, default"
    assert o["s15-c"]["cls"].startswith("wb-scr-desk") and o["s15-p"]["cls"] == "wb-scr-phone"
    for frame in o.values():
        assert frame["ground"] and frame["board"] and frame["text"], "each frame draws the board over the caller's backdrop"


def test_the_screen_module_keeps_the_screens_rules():
    text = SCREEN.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "export function createScreen(" in text
    assert re.findall(r'from "([^"]+)"', text) == ["../blocks/place-panel.js", "../blocks/place-board.js", "./frame.js"]
    for word in ("wb-blk", "fetch(", "localStorage", "sessionStorage", "querySelectorAll"):
        assert word not in text, word


def test_its_section_of_the_stylesheet_is_present_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^/\* --- SCREEN-15 Room board --- \*/\n(.*?)(?=^/\* --- )", text)
    assert match, "the section is present"
    body = match.group(1)
    assert body.endswith("\n\n"), "the section ends with its blank lines"
    for line in (ln for ln in body.splitlines() if ln.strip()):
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-15-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line


@needs_node
def test_a_panel_the_person_opens_takes_the_focus_and_gives_it_back(tmp_path):
    from test_interface_screens import check_panel_focus, panel_focus
    check_panel_focus(panel_focus(tmp_path, "room_board", "board", "ENGINEERING"))


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-2) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "room_board", 'import { ENGINEERING } from "@DEMO@/screen-room_board.js";', '{ board: ENGINEERING }', '{ board: null }', "s.panel.el",
                 '{ onClose: () => calls.push("close") }')
    check_hosted(out)
