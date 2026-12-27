"""Tests of SCREEN-28, Decisions agents took on a day (interface/js/screens/day_decisions.js and its demo, interface/demo/screen-day_decisions.js): the
two boards' frames (s28-c, the computer, and s28-p, the phone) built from the frame and the day's decisions block (UB-16b), with the boards' text and
order; what the list's controls do (an item, Close, Escape, the sheet's handle); the block's other states drawn through the screen (loading, empty, error);
and the screen's section of css/screens.css. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_day_decisions.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"
LEAD = "Reviews approved between agents, and the decisions taken under a delegation beyond the first 10 shown in the feed."


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


# --- the boards' frames ----------------------------------------------------------------------------------------------------------

FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-day_decisions.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const desk = drawn["s28-c"].el, phone = drawn["s28-p"].el;
const overlay = desk.querySelector(".wb-scr-overlay");
const list = overlay.children[0];
const text = (el, sel) => { const n = el.querySelector(sel); return n ? n.textContent : null; };
const read = (el) => ({
  region: el.attrs["aria-label"], title: text(el, ".wb-blk-tk-title"), lead: text(el, ".wb-blk-tk-lead"),
  sections: Array.from(el.querySelectorAll(".wb-blk-tk-sect-h")).map((n) => n.textContent),
  note: text(el, ".wb-blk-tk-note"),
  rows: Array.from(el.querySelectorAll(".wb-blk-tk-row")).map((r) => r.attrs["aria-label"]),
  metas: Array.from(el.querySelectorAll(".wb-blk-tk-row-meta")).map((r) => r.textContent),
  times: Array.from(el.querySelectorAll(".wb-blk-tk-time")).map((r) => r.textContent),
  close: el.querySelector(".wb-blk-icon-sm") !== null,
});
const sheet = phone.querySelector(".wb-blk-psheet");
const inSheet = phone.querySelector(".wb-blk-psheet-body").children[0];
console.log(JSON.stringify({
  ids: Object.keys(drawn), captions: Object.values(drawn).map((f) => f.caption),
  deskClass: desk.attrs.class, world: desk.querySelector(".ground").attrs.class,
  overlay: { cls: overlay.attrs.class, hidden: overlay.hidden, kids: overlay.children.length },
  desk: read(list),
  chrome: { top: text(desk, ".wb-scr-top"), follow: text(desk, ".wb-scr-follow"), list: text(desk, ".wb-scr-list"),
    toasts: desk.querySelector(".wb-blk-toasts").children.length, rail: desk.querySelector(".is-placed") !== null,
    panel: desk.querySelector(".wb-scr-panel") !== null },
  phone: { sheet: sheet.attrs["aria-label"], half: sheet.classList.contains("is-half"), same: read(inSheet),
    world: phone.querySelector(".ground").attrs.class, follow: phone.textContent.includes("Add the pricing page"),
    row: phone.querySelector(".is-row") !== null, toasts: phone.querySelector(".wb-blk-toasts").children.length,
    overlay: phone.querySelector(".wb-scr-overlay").hidden },
}));
"""

ROWS = [
    "review, Review the pricing page copy, approved between agents, task #12 · Build the pricing page, 11:40",
    "review, Review the launch post, approved between agents, task #13 · Write the launch post, 15:05",
    'question, Which plan is the default on the pricing page?, decided by Ada under delegation "pricing-reviews", 16:20',
    'question, May the annual discount show on the plans table?, decided by Ada under delegation "pricing-reviews", 17:45',
]


def check_list(view: dict) -> None:
    assert view["region"] == "Decisions agents took on 2026-11-29"
    assert view["title"] == "Decisions agents took on 2026-11-29"
    assert view["lead"] == LEAD
    assert view["sections"] == ["Reviews approved between agents2", "Decided under a delegation2"], "each section with its count, in the board's order"
    assert view["note"] == "12 decided under a delegation this day; the first 10 are also in the feed."
    assert view["rows"] == ROWS
    assert view["metas"] == ["#12 · Build the pricing page", "#13 · Write the launch post",
                             'Adaunder delegation "pricing-reviews"', 'Adaunder delegation "pricing-reviews"']
    assert view["times"] == ["11:40", "15:05", "16:20", "17:45"]
    assert view["close"]


@needs_node
def test_the_demo_draws_both_boards_with_their_captions(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["ids"] == ["s28-c", "s28-p"]
    assert out["captions"] == ["1440 px, default", "390 px, default"]


@needs_node
def test_the_computer_frame_opens_the_day_in_the_drawer_over_the_default_chrome(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["overlay"] == {"cls": "wb-scr-overlay is-drawer", "hidden": False, "kids": 1}, "the list stands in the 380 px drawer place"
    check_list(out["desk"])
    chrome = out["chrome"]
    assert "Northwind site" in chrome["top"] and "Add the pricing page" in chrome["follow"] and "Ada" in chrome["list"]
    assert chrome["toasts"] == 0, "the board draws no toast"
    assert chrome["rail"] and chrome["panel"]
    assert out["deskClass"] == "wb-scr-desk has-follow has-panel", "the feed's closed line at the foot, the follow bar under the top bar"
    assert out["world"] == "ground is-desk"


@needs_node
def test_the_phone_frame_opens_the_same_day_in_the_sheet_at_half(tmp_path):
    out = node(tmp_path, FRAMES)
    phone = out["phone"]
    assert phone["half"] and phone["sheet"] == "Decisions agents took on 2026-11-29, half"
    check_list(phone["same"])
    assert phone["world"] == "ground is-phone" and phone["follow"] and phone["row"]
    assert phone["toasts"] == 0, "the phone board draws no toast"
    assert phone["overlay"], "nothing over the whole column"


# --- the controls ----------------------------------------------------------------------------------------------------------------

CONTROLS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/day_decisions.js";
import { MODEL } from "@DEMO@/screen-day_decisions.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const calls = [];
const day = { onClose: () => calls.push("close"), onOpenItem: (id) => calls.push(`open ${id}`) };
const esc = (el) => el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
const rows = (el) => Array.from(el.querySelectorAll(".wb-blk-tk-row"));

// the computer
const desk = createScreen({ layout: "desk", backdrop, handlers: { day } });
const overlay = () => desk.el.querySelector(".wb-scr-overlay");
desk.set(MODEL);
const el = overlay().children[0];
rows(el)[0].click();
rows(el)[3].click();
el.querySelector(".wb-blk-icon-sm").click();
const afterClose = { hidden: overlay().hidden, kids: overlay().children.length };
desk.set(MODEL);
const reopened = overlay().children[0] === el;
esc(el);
const afterEsc = overlay().hidden;
desk.set({ day: { state: "loading", day: "2026-11-29" } });
const loading = { region: el.attrs["aria-label"], busy: el.attrs["aria-busy"], text: el.textContent.includes("Loading the decisions...") };
desk.set({ day: { state: "ready", day: "2026-11-28" } });
const empty = { region: el.attrs["aria-label"], text: el.textContent.includes("Agents took no decision on this day."), rows: rows(el).length };
desk.set({ day: { state: "error", day: "2026-11-29" } });
const error = { region: el.attrs["aria-label"], text: el.textContent.includes("This could not be read.") };
desk.set({ day: null });
const cleared = overlay().hidden;
const deskCalls = calls.splice(0);

// the phone
const phone = createScreen({ layout: "phone", backdrop, handlers: { day } });
const sheet = phone.frame.shell.sheet;
phone.set(MODEL);
const pel = sheet.content().el;
const opened = { position: sheet.position(), name: sheet.el.attrs["aria-label"], same: pel === phone.list.el };
rows(pel)[2].click();
pel.querySelector(".wb-blk-icon-sm").click();
const afterPhoneClose = { position: sheet.position(), content: sheet.content() };
phone.set(MODEL);
sheet.grip.click();
const tapped = sheet.position();
phone.set(MODEL);
const kept = sheet.position();
phone.set({ day: { ...MODEL.day, day: "2026-11-28" } });
const renamed = { name: sheet.el.attrs["aria-label"], position: sheet.position() };
sheet.setPosition("collapsed");
const dragged = sheet.content();
phone.set(MODEL);
esc(pel);
const phoneEsc = sheet.position();
phone.set(MODEL);
phone.set({ day: null });
const phoneCleared = sheet.position();
console.log(JSON.stringify({ deskCalls, afterClose, reopened, afterEsc, loading, empty, error, cleared,
  opened, afterPhoneClose, tapped, kept, renamed, dragged, phoneEsc, phoneCleared, phoneCalls: calls, deskFrame: desk.frame.setPanel !== undefined }));
"""


@needs_node
def test_the_list_controls_do_what_the_board_says(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["deskCalls"] == ["open 41", "open 52", "close", "close"], \
        "an item calls the caller with its id (the card is SCREEN-5's); Close and Escape take the list off and tell the caller"
    assert out["afterClose"] == {"hidden": True, "kids": 0}, "Close takes the drawer off the screen"
    assert out["reopened"], "the same block is drawn again, never a copy"
    assert out["afterEsc"] and out["cleared"] and out["deskFrame"]


@needs_node
def test_the_block_states_reach_the_screen(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["loading"] == {"region": "Decisions agents took on 2026-11-29, loading", "busy": "true", "text": True}
    assert out["empty"]["text"] and out["empty"]["rows"] == 0 and out["empty"]["region"].startswith("Decisions agents took on 2026-11-28")
    assert out["error"] == {"region": "Decisions agents took on 2026-11-29, the read failed", "text": True}


@needs_node
def test_on_the_phone_the_list_lives_in_the_sheet(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["opened"] == {"position": "half", "name": "Decisions agents took on 2026-11-29, half", "same": True}
    assert out["afterPhoneClose"] == {"position": "collapsed", "content": None}, "Close puts the sheet back on its one line"
    assert out["tapped"] == "full" and out["kept"] == "full", "a tap on the handle opens it to full, and drawing the same day again keeps it there"
    assert out["renamed"] == {"name": "Decisions agents took on 2026-11-28, full", "position": "full"}, "another day renames the sheet in place"
    assert out["dragged"] is None and out["phoneEsc"] == "collapsed" and out["phoneCleared"] == "collapsed"
    assert out["phoneCalls"] == ["open 51", "close", "close", "close"], \
        "an item, then Close, the sheet brought down and Escape each tell the caller once; drawing no day tells nothing"


# --- the screen's rules ----------------------------------------------------------------------------------------------------------


def test_the_screen_module_composes_the_blocks_and_never_names_their_classes():
    text = (INTERFACE / "js" / "screens" / "day_decisions.js").read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert 'from "../blocks/day-decisions.js"' in text and 'from "./frame.js"' in text
    assert "wb-blk" not in text and "querySelectorAll" not in text
    assert "export function createScreen" in text
    for name in re.findall(r'from "([^"]+)"', text):
        assert name == "./frame.js" or name.startswith("../blocks/"), name


def test_its_section_of_the_stylesheet_is_present_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^/\* --- SCREEN-28 Decisions agents took on a day --- \*/\n(.*?)(?=^/\* --- SCREEN-29 )", text)
    assert match, "the section is present, before SCREEN-29's"
    body = match.group(1)
    assert body.endswith("\n\n"), "the section ends with two blank lines"
    for line in (ln for ln in re.sub(r"/\*.*?\*/", "", body, flags=re.S).splitlines() if ln.strip()):
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        assert all(".wb-scr-28-" in s for s in line.split(" {", 1)[0].split(",")), line
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line


# --- where the focus goes when the day_list closes (UB-17: Escape closes it and the focus returns to the feed's line) -----------------

FOCUS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/day_decisions.js";
import { MODEL } from "@DEMO@/screen-day_decisions.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
import { dressDesk } from "@DEMO@/screens-data.js";
const handlers = { day: {} };
const closeOf = (el) => el.querySelector(".wb-blk-icon-sm");
const esc = (el) => el.listeners.keydown.forEach((fn) => fn({ key: "Escape", target: el, preventDefault() {}, stopPropagation() {} }));

// the computer: Close gives the focus back to what opened the drawer; with nothing to go back to, Escape gives it to the feed's selected tab
const desk = createScreen({ layout: "desk", backdrop, handlers });
const frame = desk.frame;
dressDesk(frame);
const opener = [...frame.top.el.walk()].find((n) => n.tagName === "BUTTON");
opener.focus();
desk.set(MODEL);
const drawer = () => frame.overlay.children[0];
closeOf(drawer()).focus();
closeOf(drawer()).click();
const toOpener = { opener: document.activeElement === opener, inDrawer: frame.overlay.contains(document.activeElement), hidden: frame.overlay.hidden };
document.activeElement = null;
desk.set(MODEL);
const shown = drawer();
closeOf(shown).focus();
esc(shown);
const tab = frame.panel.tabs.tabs.find((t) => t.attrs["aria-selected"] === "true") || frame.panel.tabs.tabs[0];
const toFeed = { tab: document.activeElement === tab, tabText: document.activeElement && document.activeElement.textContent, hidden: frame.overlay.hidden };

// the phone: Close and Escape put the sheet down and the focus on its handle, never left on a button in the hidden body
const phone = createScreen({ layout: "phone", backdrop, handlers });
const sheet = phone.frame.shell.sheet;
phone.set(MODEL);
closeOf(sheet.content().el).focus();
closeOf(sheet.content().el).click();
const phoneClose = { grip: document.activeElement === sheet.grip, position: sheet.position() };
phone.set(MODEL);
const body = sheet.content().el;
closeOf(body).focus();
esc(body);
const phoneEsc = { grip: document.activeElement === sheet.grip, position: sheet.position() };
console.log(JSON.stringify({ toOpener, toFeed, phoneClose, phoneEsc }));
"""


@needs_node
def test_closing_the_day_list_never_leaves_the_focus_on_the_page_body_or_in_a_hidden_sheet(tmp_path):
    out = node(tmp_path, FOCUS)
    assert out["toOpener"] == {"opener": True, "inDrawer": False, "hidden": True}, "Close gives the focus back to what opened the drawer"
    assert out["toFeed"]["tab"] and out["toFeed"]["hidden"], "with no opener, the focus goes to the feed's selected tab"
    assert out["phoneClose"] == {"grip": True, "position": "collapsed"}, "Close puts the sheet down and the focus on its handle"
    assert out["phoneEsc"] == {"grip": True, "position": "collapsed"}, "Escape too"


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-1) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "day_decisions", 'import { MODEL } from "@DEMO@/screen-day_decisions.js";', 'MODEL', '{ day: null }', "s.list.el",
                 '{ day: { onClose: () => calls.push("close") } }')
    check_hosted(out)
