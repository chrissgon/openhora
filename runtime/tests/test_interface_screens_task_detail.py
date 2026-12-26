"""Tests of SCREEN-8, Request and task detail (interface/js/screens/task_detail.js and its demo, interface/demo/screen-task_detail.js): the two boards'
frames (s8-c, the computer, and s8-p, the phone) built from the frame and the task detail block (UB-16), with the boards' text and states; what the
detail's controls do (Retry, Copy, Close, Escape, Back, the sheet's handle); the request's half; and the screen's section of css/screens.css. Offline:
Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_task_detail.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"
COMMAND = "openhora retry --task t-0415 --timeout 60m --project northwind-site"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


# --- the boards' frames ----------------------------------------------------------------------------------------------------------

FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-task_detail.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const desk = drawn["s8-c"].el, phone = drawn["s8-p"].el;
const overlay = desk.querySelector(".wb-scr-overlay");
const detail = overlay.children[0];
const text = (el, sel) => { const n = el.querySelector(sel); return n ? n.textContent : null; };
const sheet = phone.querySelector(".wb-blk-psheet");
const inSheet = phone.querySelector(".wb-blk-psheet-body").children[0];
console.log(JSON.stringify({
  ids: Object.keys(drawn), captions: Object.values(drawn).map((f) => f.caption),
  deskClass: desk.attrs.class, world: desk.querySelector(".ground").attrs.class,
  overlay: { cls: overlay.attrs.class, hidden: overlay.hidden, kids: overlay.children.length },
  region: detail.attrs["aria-label"], title: text(detail, ".wb-blk-tk-title"), badge: text(detail, ".wb-blk-tk-state"),
  retry: detail.querySelector(".wb-blk-tk-retry").attrs["aria-label"], retryText: text(detail, ".wb-blk-tk-retry"),
  runs: text(detail, ".wb-blk-tk-sect-h"), run: detail.querySelector(".wb-blk-tk-run").attrs["aria-label"], runHead: text(detail, ".wb-blk-tk-run-head"),
  kv: text(detail, ".wb-blk-tk-kv"), sentence: text(detail, ".wb-blk-tk-sentence"), command: detail.textContent.includes("COMMAND"),
  back: detail.querySelector(".wb-blk-tk-back") !== null,
  chrome: { top: text(desk, ".wb-scr-top", ""), follow: text(desk, ".wb-scr-follow"), list: text(desk, ".wb-scr-list"),
    toasts: desk.querySelector(".wb-blk-toasts").attrs.class, toastCount: desk.querySelector(".wb-blk-toasts").children.length,
    rail: desk.querySelector(".is-placed") !== null, panel: desk.querySelector(".wb-scr-panel") !== null },
  phone: { sheet: sheet.attrs["aria-label"], half: sheet.classList.contains("is-half"), holds: inSheet.attrs["aria-label"],
    title: text(inSheet, ".wb-blk-tk-title"), command: inSheet.textContent.includes("COMMAND"), retry: text(inSheet, ".wb-blk-tk-retry"),
    world: phone.querySelector(".ground").attrs.class, follow: phone.textContent.includes("Add the pricing page"),
    row: phone.querySelector(".is-row") !== null, toasts: phone.querySelector(".wb-blk-toasts").children.length,
    overlay: phone.querySelector(".wb-scr-overlay").hidden },
}));
""".replace("COMMAND", COMMAND)


@needs_node
def test_the_demo_draws_both_boards_with_their_captions(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["ids"] == ["s8-c", "s8-p"]
    assert out["captions"] == ["1440 px, default", "390 px, default"]


@needs_node
def test_the_computer_frame_opens_the_failed_task_in_the_drawer_over_the_default_chrome(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["overlay"] == {"cls": "wb-scr-overlay is-drawer", "hidden": False, "kids": 1}, "the detail stands in the 380 px drawer place"
    assert out["region"] == "Task t-0415, failed"
    assert out["title"] == "Build the preview" and out["badge"] == "failed"
    assert out["retry"] == "Retry task t-0415" and out["retryText"] == "Retry"
    assert out["runs"] == "Runs1", "the section Runs with its count"
    assert out["run"] == "Run #88, failed" and out["runHead"] == "Run #88build-page 1.2.0failed10:05"
    assert out["kv"] == "FailureTimed outDuration30 minCost$0.4200"
    assert out["sentence"] == "The run passed its time limit of 30 minutes." and out["command"]
    assert not out["back"], "opened from the feed's task line: Close only, no Back"
    chrome = out["chrome"]
    assert "Northwind site" in chrome["top"] and "Add the pricing page" in chrome["follow"] and "Ada" in chrome["list"]
    assert "is-beside-panel" in chrome["toasts"] and chrome["toastCount"] == 1, "the toast stands left of the open drawer"
    assert chrome["rail"] and chrome["panel"]
    assert out["deskClass"] == "wb-scr-desk has-follow has-panel", "the feed's closed line at the foot, the follow bar under the top bar"
    assert out["world"] == "ground is-desk"


@needs_node
def test_the_phone_frame_opens_the_same_task_in_the_sheet_at_half(tmp_path):
    out = node(tmp_path, FRAMES)
    phone = out["phone"]
    assert phone["half"] and phone["sheet"] == "Task t-0415, half"
    assert phone["holds"] == "Task t-0415, failed" and phone["title"] == "Build the preview" and phone["command"] and phone["retry"] == "Retry"
    assert phone["world"] == "ground is-phone" and phone["follow"] and phone["row"]
    assert phone["toasts"] == 0, "the phone board draws no toast"
    assert phone["overlay"], "nothing over the whole column"


# --- the controls ----------------------------------------------------------------------------------------------------------------

CONTROLS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/task_detail.js";
import { TASK } from "@DEMO@/screen-task_detail.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const calls = [];
const detail = { onClose: () => calls.push("close"), onBack: () => calls.push("back"), onRetry: (id) => calls.push(`retry ${id}`),
  onCopy: (c) => calls.push(`copy ${c}`), stepHref: (id) => `#/task/${id}`, decisionsHref: "#/decisions", messagesHref: "#/chain" };
const esc = (el) => el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
const view = { kind: "task", state: "ready", task: TASK };

// the computer
const desk = createScreen({ layout: "desk", backdrop, handlers: { detail } });
const overlay = () => desk.el.querySelector(".wb-scr-overlay");
desk.set({ detail: view });
const el = overlay().children[0];
el.querySelector(".wb-blk-tk-retry").click();
el.querySelector(".wb-blk-tk-copy").click();
el.querySelector(".wb-blk-icon-sm").click();
const afterClose = { hidden: overlay().hidden, kids: overlay().children.length };
desk.set({ detail: view });
const reopened = overlay().children[0] === el;
esc(el);
const afterEsc = overlay().hidden;
desk.set({ detail: { ...view, back: "Ada" } });
const backText = el.querySelector(".wb-blk-tk-back").textContent;
esc(el);
const escWithBack = overlay().hidden;
el.querySelector(".wb-blk-tk-back").click();
desk.set({ detail: { ...view, retry: { permitted: true, status: "sending" } } });
const sending = { text: el.querySelector(".wb-blk-tk-retry").textContent, disabled: el.querySelector(".wb-blk-tk-retry").disabled };
desk.set({ detail: { ...view, retry: { permitted: false } } });
const withheld = { retry: el.querySelector(".wb-blk-tk-retry") === null, line: el.textContent.includes("The project's settings do not allow this on the page: retry.") };
desk.set({ detail: null });
const cleared = overlay().hidden;
const deskCalls = calls.splice(0);

// the request's half
const request = { number: 12, title: "Add the pricing page", state: "running", done: 2, total: 5, room: "Engineering", waiting: 1, steps: [
  { n: 1, title: "Write the pricing copy", agent: "Bruno", agentState: "waiting for you", state: "done", taskId: "t-0410" },
  { n: 3, title: "Build the pricing page", agent: "Ada", agentState: "working", state: "running", taskId: "t-0412" },
] };
desk.set({ detail: { kind: "request", state: "ready", request } });
const req = overlay().children[0];
const requestRead = { region: req.attrs["aria-label"], place: overlay().attrs.class, hrefs: [...req.querySelectorAll("a")].map((a) => a.attrs.href),
  text: req.textContent.includes("Decisions of this request") && req.textContent.includes("Messages between agents") };
desk.set({ detail: view });
const swapped = overlay().children[0] === el && overlay().children.length === 1;

// the phone
const phone = createScreen({ layout: "phone", backdrop, handlers: { detail } });
const sheet = phone.frame.shell.sheet;
phone.set({ detail: view });
const pel = sheet.content().el;
const opened = { position: sheet.position(), name: sheet.el.attrs["aria-label"] };
pel.querySelector(".wb-blk-tk-retry").click();
pel.querySelector(".wb-blk-icon-sm").click();
const afterPhoneClose = { position: sheet.position(), content: sheet.content() };
phone.set({ detail: view });
sheet.grip.click();
const tapped = sheet.position();
phone.set({ detail: view });
const kept = sheet.position();
sheet.setPosition("collapsed");
const dragged = sheet.content();
phone.set({ detail: view });
esc(pel);
const phoneEsc = sheet.position();
phone.set({ detail: view });
phone.set({ detail: null });
const phoneCleared = sheet.position();
console.log(JSON.stringify({ deskCalls, afterClose, reopened, afterEsc, backText, escWithBack, sending, withheld, cleared, requestRead, swapped,
  opened, afterPhoneClose, tapped, kept, dragged, phoneEsc, phoneCleared, phoneCalls: calls, frameIsPhone: phone.frame.shell !== undefined, deskFrame: desk.frame.setPanel !== undefined }));
"""


@needs_node
def test_the_detail_controls_do_what_the_board_says(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["deskCalls"] == ["retry t-0415", f"copy {COMMAND}", "close", "close", "back", "back"], \
        "Retry and Copy call the caller; Close and Escape close the drawer; with Back to <opener> Escape and Back go back"
    assert out["afterClose"] == {"hidden": True, "kids": 0}, "Close takes the drawer off the screen"
    assert out["reopened"], "the same block is drawn again, never a copy"
    assert out["afterEsc"]
    assert out["backText"] == "Back to Ada" and not out["escWithBack"], "Escape with an opener goes back and leaves the drawer to the caller"
    assert out["sending"] == {"text": "Retrying...", "disabled": True}
    assert out["withheld"] == {"retry": True, "line": True}
    assert out["cleared"], "no detail: the building alone"
    assert out["swapped"] and out["deskFrame"]


@needs_node
def test_the_request_half_opens_in_the_same_drawer_place(tmp_path):
    out = node(tmp_path, CONTROLS)
    read = out["requestRead"]
    assert read["region"] == "Request #12, running" and read["place"] == "wb-scr-overlay is-drawer"
    assert read["hrefs"] == ["#/task/t-0410", "#/task/t-0412", "#/decisions", "#/chain"], "each step opens its task's detail; then the two links"
    assert read["text"]


@needs_node
def test_on_the_phone_the_detail_lives_in_the_sheet(tmp_path):
    out = node(tmp_path, CONTROLS)
    assert out["frameIsPhone"]
    assert out["opened"] == {"position": "half", "name": "Task t-0415, half"}
    assert out["afterPhoneClose"] == {"position": "collapsed", "content": None}, "Close puts the sheet back on its one line"
    assert out["tapped"] == "full" and out["kept"] == "full", "a tap on the handle opens it to full, and drawing the same detail again keeps it there"
    assert out["dragged"] is None and out["phoneEsc"] == "collapsed" and out["phoneCleared"] == "collapsed"
    assert out["phoneCalls"] == ["retry t-0415", "close", "close", "close"], \
        "Close, the sheet brought down by the handle or a drag, and Escape each tell the caller once; drawing no detail tells nothing"


# --- the screen's rules ----------------------------------------------------------------------------------------------------------


def test_the_screen_module_composes_the_blocks_and_never_names_their_classes():
    text = (INTERFACE / "js" / "screens" / "task_detail.js").read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert 'from "../blocks/task-detail.js"' in text and 'from "../blocks/request-detail.js"' in text and 'from "./frame.js"' in text
    assert "wb-blk" not in text and "querySelectorAll" not in text
    assert "export function createScreen" in text


def test_its_section_of_the_stylesheet_is_present_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^/\* --- SCREEN-08 Request and task detail --- \*/\n(.*?)(?=^/\* --- SCREEN-09 )", text)
    assert match, "the section is present, before SCREEN-09's"
    body = match.group(1)
    assert body.endswith("\n\n\n") or not body.strip(), "the section ends with two blank lines"
    for line in (ln for ln in re.sub(r"/\*.*?\*/", "", body, flags=re.S).splitlines() if ln.strip()):
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        assert all(".wb-scr-08-" in s for s in line.split(" {", 1)[0].split(",")), line
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line


# --- where the focus goes when the detail closes (UB-17: Escape closes it and the focus returns to the feed's line) -----------------

FOCUS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/task_detail.js";
import { TASK } from "@DEMO@/screen-task_detail.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
import { dressDesk } from "@DEMO@/screens-data.js";
const handlers = { detail: {} };
const closeOf = (el) => el.querySelector(".wb-blk-icon-sm");
const esc = (el) => el.listeners.keydown.forEach((fn) => fn({ key: "Escape", target: el, preventDefault() {}, stopPropagation() {} }));

// the computer: Close gives the focus back to what opened the drawer; with nothing to go back to, Escape gives it to the feed's selected tab
const desk = createScreen({ layout: "desk", backdrop, handlers });
const frame = desk.frame;
dressDesk(frame);
const opener = [...frame.top.el.walk()].find((n) => n.tagName === "BUTTON");
opener.focus();
desk.set({ detail: { kind: "task", state: "ready", task: TASK } });
const drawer = () => frame.overlay.children[0];
closeOf(drawer()).focus();
closeOf(drawer()).click();
const toOpener = { opener: document.activeElement === opener, inDrawer: frame.overlay.contains(document.activeElement), hidden: frame.overlay.hidden };
document.activeElement = null;
desk.set({ detail: { kind: "task", state: "ready", task: TASK } });
const shown = drawer();
closeOf(shown).focus();
esc(shown);
const tab = frame.panel.tabs.tabs.find((t) => t.attrs["aria-selected"] === "true") || frame.panel.tabs.tabs[0];
const toFeed = { tab: document.activeElement === tab, tabText: document.activeElement && document.activeElement.textContent, hidden: frame.overlay.hidden };

// the phone: Close and Escape put the sheet down and the focus on its handle, never left on a button in the hidden body
const phone = createScreen({ layout: "phone", backdrop, handlers });
const sheet = phone.frame.shell.sheet;
phone.set({ detail: { kind: "task", state: "ready", task: TASK } });
closeOf(sheet.content().el).focus();
closeOf(sheet.content().el).click();
const phoneClose = { grip: document.activeElement === sheet.grip, position: sheet.position() };
phone.set({ detail: { kind: "task", state: "ready", task: TASK } });
const body = sheet.content().el;
closeOf(body).focus();
esc(body);
const phoneEsc = { grip: document.activeElement === sheet.grip, position: sheet.position() };
console.log(JSON.stringify({ toOpener, toFeed, phoneClose, phoneEsc }));
"""


@needs_node
def test_closing_the_detail_never_leaves_the_focus_on_the_page_body_or_in_a_hidden_sheet(tmp_path):
    out = node(tmp_path, FOCUS)
    assert out["toOpener"] == {"opener": True, "inDrawer": False, "hidden": True}, "Close gives the focus back to what opened the drawer"
    assert out["toFeed"]["tab"] and out["toFeed"]["hidden"], "with no opener, the focus goes to the feed's selected tab"
    assert out["phoneClose"] == {"grip": True, "position": "collapsed"}, "Close puts the sheet down and the focus on its handle"
    assert out["phoneEsc"] == {"grip": True, "position": "collapsed"}, "Escape too"


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-1) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "task_detail", 'import { TASK } from "@DEMO@/screen-task_detail.js";', '{ detail: { kind: "task", state: "ready", task: TASK } }', '{ detail: null }', "s.task.el",
                 '{ detail: { onClose: () => calls.push("close") } }')
    check_hosted(out)
