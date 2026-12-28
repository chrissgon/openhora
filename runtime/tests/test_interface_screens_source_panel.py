"""Tests of SCREEN-14, the source panel (interface/js/screens/source_panel.js, its demo interface/demo/screen-source_panel.js and its section of
interface/css/screens.css): on a computer the place panel (UB-18) in the right drawer over the building view's chrome, "Back to Archive" over the title
brand-guide, the toast beside the drawer (board s14-c); on the phone the same panel in the shell's bottom sheet at half, the world live above it, no toast
(board s14-p); the source view's parts in the boards' order and words; the controls the boards draw (Close, Back to Archive, Escape, the pencil, Upload new
version, Show all 4, Open, the version Opens, Copy, Remove from Archive) reaching the caller's handlers or opening in the page; the demo's frames.
Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_source_panel.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"
HEADING = "/* --- SCREEN-14 Source panel --- */"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


# The parts of the panel read the same way on both frames.
READ = r"""
const all = (root, sel) => [...root.querySelectorAll(sel)];
const text = (n) => (n ? n.textContent.replace(/\s+/g, " ").trim() : null);
const visible = (n) => { for (let x = n; x; x = x.parent) if (x.hidden) return false; return true; };
const buttons = (root) => all(root, "button").filter(visible).map((b) => b.getAttribute("aria-label") || text(b));
function readPanel(panel) {
  const sects = all(panel, "section").filter((s) => s !== panel);
  return {
    region: panel.getAttribute("aria-label"), title: text(panel.querySelector("h2")), back: text(panel.querySelector(".wb-blk-pl-back")),
    grip: panel.querySelector(".wb-blk-pl-grip") !== null,
    sections: sects.map((s) => s.getAttribute("aria-label")),
    summary: all(panel.querySelector(".wb-blk-pl-sumline"), "span").filter((n) => !n.querySelector("span")).map(text), desc: text(panel.querySelector(".wb-blk-pl-desc-t")),
    acts: all(panel.querySelector(".wb-blk-pl-acts"), "button").map(text),
    kv: all(panel, "dl").flatMap((dl) => { const k = [...dl.children]; const out = []; for (let i = 0; i + 1 < k.length; i += 2) out.push([text(k[i]), text(k[i + 1])]); return out; }),
    versions: all(panel, ".wb-blk-pl-ver").map((r) => [text(r.querySelector(".wb-blk-pl-ver-t")), !r.hidden]),
    lists: all(panel, "ul").filter((u) => !u.classList.contains("wb-blk-pl-vers")).map((u) => all(u, "li").map(text)),
    command: text(panel.querySelector("code")),
    buttons: buttons(panel), text: text(panel),
  };
}
"""

DESK = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-source_panel.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
@READ@
const drawn = frames({ backdrop });
const desk = drawn["s14-c"].el;
const overlay = desk.querySelector(".wb-scr-overlay");
const panel = overlay.children[0];
const toasts = desk.querySelector(".wb-blk-toasts");
console.log(JSON.stringify({
  keys: Object.keys(drawn), captions: Object.values(drawn).map((f) => f.caption),
  deskClass: desk.attrs.class, overlay: overlay.attrs.class, overlayHidden: overlay.hidden, held: overlay.children.length,
  panel: readPanel(panel),
  world: desk.querySelector(".ground").attrs.class,
  chrome: {
    top: text(desk.querySelector(".wb-scr-top")).includes("Northwind site"), follow: text(desk.querySelector(".wb-scr-follow")).includes("Add the pricing page"),
    list: text(desk.querySelector(".wb-scr-list")).includes("Back to the city"), rail: desk.children.some((c) => c.classList.contains("is-placed")),
    toastCount: toasts.children.length, toastShifted: toasts.classList.contains("is-beside-panel"), toastText: text(toasts),
    feed: desk.querySelector(".wb-scr-panel") !== null, panelClosed: !desk.classList.contains("is-panel-open"),
    controls: all(desk, "button").some((b) => b.getAttribute("aria-label") === "Edit the office"),
  },
}));
"""


@needs_node
def test_the_computer_frame_is_the_source_panel_in_the_right_drawer_over_the_building_view(tmp_path):
    out = node(tmp_path, DESK.replace("@READ@", READ))
    assert out["keys"] == ["s14-c", "s14-p"] and out["captions"] == ["1440 px, ok", "390 px, ok"], "the demo draws every frame of the board"
    assert out["overlay"] == "wb-scr-overlay is-drawer" and not out["overlayHidden"] and out["held"] == 1, "the panel stands in the drawer place"
    assert out["world"] == "ground is-desk", "the world is the caller's backdrop"
    p = out["panel"]
    assert p["region"] == "Source brand-guide" and p["title"] == "brand-guide" and p["back"] == "Back to Archive"
    assert not p["grip"], "a drawer has no grip"
    assert p["sections"] == ["Summary", "Details", "Versions", "What leaves the platform", "Commands", "Remove from Archive"]
    assert p["summary"] == ["ok", "file · 4 versions · updated 28 Nov"], "the status, then type · versions · the date of the newest"
    assert p["desc"] == "The brand guide: logo, colours and voice."
    assert p["acts"] == ["Download", "Upload new version"]
    assert ["Type", "file"] in p["kv"] and ["Origin", "docs/brand/guide.pdf"] in p["kv"]
    assert [k for k, _ in p["kv"]] == ["Type", "Origin", "Name", "File type", "Size", "Date", "Warnings"]
    assert ["Size", "2.1 MB"] in p["kv"] and ["Date", "28 Nov 2026 10:00"] in p["kv"] and ["Warnings", "none"] in p["kv"]
    assert "Newest version" in p["text"]
    assert p["versions"] == [["v4 · guide.pdf · 28 Nov 10:00", True], ["v3 · guide.pdf · 21 Nov 09:30", True], ["v2 · guide.pdf · 14 Nov 16:45", True],
                             ["v1 · guide.pdf · 7 Nov 11:20", False]], "the versions newest first, three shown"
    assert p["lists"] == [["Passages of this source, in quick conversation turns and in run prompts, to the model provider"],
                          ["The files themselves", "The origin path", "Earlier versions"]]
    assert p["command"] == "openhora source refresh brand-guide --project northwind-site"
    assert "Check for updates" in p["text"]
    for label in ("Back to Archive", "Close", "Edit description", "Download", "Upload new version", "Download v4 guide.pdf", "Download v3 guide.pdf", "Download v2 guide.pdf",
                  "Show all 4", "Copy: Check for updates", "Remove from Archive"):
        assert label in p["buttons"], label
    assert "Download v1 guide.pdf" not in p["buttons"] and "Save" not in p["buttons"] and "Upload" not in p["buttons"], "the editor and the upload start closed"
    assert "Agents stop reading it. Its files stay, and you can bring it back from Removed in the Archive." in p["text"]
    c = out["chrome"]
    assert c["top"] and c["follow"] and c["list"] and c["rail"] and c["feed"] and c["panelClosed"] and c["controls"], "the building view's chrome stands"
    assert c["toastCount"] == 1 and c["toastShifted"] and "Bruno" in c["toastText"], "the toast stands beside the drawer"
    assert "has-follow" in out["deskClass"]


PHONE = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-source_panel.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
@READ@
const phone = frames({ backdrop })["s14-p"].el;
const sheet = phone.querySelector(".wb-blk-psheet");
const body = sheet.querySelector(".wb-blk-psheet-body");
const panel = body.children[0];
const grips = [...all(phone, ".wb-blk-grip"), ...all(phone, ".wb-blk-pl-grip")];
console.log(JSON.stringify({
  phoneClass: phone.attrs.class, sheetClass: sheet.attrs.class, sheetName: sheet.getAttribute("aria-label"), bodyHidden: body.hidden,
  lineHidden: sheet.querySelector(".wb-blk-psheet-line").hidden,
  grip: [grips.length, grips[0].getAttribute("aria-label")],
  panel: readPanel(panel), overlayHidden: phone.querySelector(".wb-scr-overlay").hidden,
  world: phone.querySelector(".ground").attrs.class, follow: text(phone.querySelector(".wb-blk-ptop")).includes("Add the pricing page"),
  row: phone.querySelector(".wb-blk-prail").hidden === false, zoom: all(phone.querySelector(".wb-blk-pzoom"), "button").map((b) => b.getAttribute("aria-label")),
  toasts: phone.querySelectorAll(".wb-blk-toast").length, full: phone.querySelector(".wb-blk-phone").classList.contains("is-sheet-full"),
  bar: ["Help", "Settings", "Go to the next project", "Show the list", "Show the feed"].map((l) => all(phone.querySelector(".wb-blk-pbar"), "button").some((b) => b.getAttribute("aria-label") === l)),
}));
"""


@needs_node
def test_the_phone_frame_is_the_same_panel_in_the_bottom_sheet_at_half(tmp_path):
    out = node(tmp_path, PHONE.replace("@READ@", READ))
    assert out["sheetName"] == "Source brand-guide, half" and "is-half" in out["sheetClass"]
    assert not out["bodyHidden"] and out["lineHidden"], "the sheet shows the panel in place of the feed's line"
    assert out["grip"] == [1, "Panel size, half"], "one grip, the sheet's"
    assert not out["full"], "at half the world stays live"
    p = out["panel"]
    assert p["title"] == "brand-guide" and p["back"] == "Back to Archive" and not p["grip"]
    assert p["sections"] == ["Summary", "Details", "Versions", "What leaves the platform", "Commands", "Remove from Archive"]
    assert p["summary"] == ["ok", "file · 4 versions · updated 28 Nov"] and p["acts"] == ["Download", "Upload new version"]
    assert [v for v, shown in p["versions"] if shown] == ["v4 · guide.pdf · 28 Nov 10:00", "v3 · guide.pdf · 21 Nov 09:30", "v2 · guide.pdf · 14 Nov 16:45"]
    assert out["overlayHidden"], "nothing over the whole column"
    assert out["world"] == "ground is-phone" and out["follow"] and out["row"]
    assert out["zoom"] == ["Zoom out", "Zoom in", "Fit the world"] and all(out["bar"])
    assert out["toasts"] == 0, "the phone board draws no toast"


CONTROLS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/source_panel.js";
import { BRAND_GUIDE } from "@DEMO@/screen-source_panel.js";
@READ@
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const calls = [];
const log = (name) => (...args) => { calls.push([name, ...args]); };
const handlers = {
  onClose: log("close"), onBack: log("back"),
  source: { onOpen: log("open"), onOpenVersion: log("version"), onCopy: log("copy"), onRemove: log("remove"), onSaveDescription: log("save"), onUploadSend: log("upload") },
};
const press = (root, label) => {
  const b = all(root, "button").filter(visible).find((n) => (n.getAttribute("aria-label") || text(n)) === label);
  if (!b) throw new Error(`no button ${label}`);
  b.click();
};
const key = (node, k) => (node.listeners.keydown || []).forEach((fn) => fn({ key: k, preventDefault() {}, stopPropagation() {} }));

const desk = createScreen({ layout: "desk", backdrop, handlers });
desk.set({ source: BRAND_GUIDE });
const panel = desk.frame.overlay.children[0];
for (const label of ["Close", "Back to Archive", "Download", "Download v4 guide.pdf", "Copy: Check for updates", "Remove from Archive"]) press(panel, label);
key(panel, "Escape");
const afterClicks = calls.splice(0);

press(panel, "Edit description");
const editing = { buttons: buttons(panel).filter((b) => b === "Save" || b === "Cancel"), area: panel.querySelector("textarea").value || text(panel.querySelector("textarea")) };
panel.querySelector("textarea").value = "The logo and the voice.";
press(panel, "Save");
press(panel, "Cancel");
const afterCancel = buttons(panel).includes("Save");
press(panel, "Upload new version");
const upload = { open: buttons(panel).includes("Upload"), line: text(panel).includes("The earlier versions stay. Agents read the newest one.") };
press(panel, "Show all 4");
const shown = all(panel, ".wb-blk-pl-ver").filter((r) => !r.hidden).length;
const showAllGone = !buttons(panel).includes("Show all 4");
const after = calls.splice(0);

desk.set({ source: { ...BRAND_GUIDE, description: "The logo and the voice." } });
const sameNode = desk.frame.overlay.children[0] === panel;
const redrawn = text(panel.querySelector(".wb-blk-pl-desc-t"));
desk.set({ source: null });
const closed = { hidden: desk.frame.overlay.hidden, kids: desk.frame.overlay.children.length };

const phone = createScreen({ layout: "phone", backdrop, handlers });
phone.set({ source: BRAND_GUIDE });
const sheet = phone.frame.shell.sheet.el;
const half = sheet.getAttribute("aria-label");
phone.set({ source: BRAND_GUIDE, position: "full" });
const full = [sheet.getAttribute("aria-label"), phone.frame.shell.el.classList.contains("is-sheet-full")];
press(sheet.querySelector(".wb-blk-psheet-body").children[0], "Close");
phone.set({ source: null });
const phoneClosed = [sheet.getAttribute("aria-label"), sheet.querySelector(".wb-blk-psheet-body").hidden];
phone.set({ source: BRAND_GUIDE });
const reopened = sheet.getAttribute("aria-label");
console.log(JSON.stringify({ afterClicks, editing, afterCancel, upload, shown, showAllGone, after, sameNode, redrawn, closed, half, full,
  phoneCalls: calls.splice(0), phoneClosed, reopened }));
"""


@needs_node
def test_the_controls_do_what_the_boards_say(tmp_path):
    out = node(tmp_path, CONTROLS.replace("@READ@", READ))
    assert out["afterClicks"] == [["close"], ["back"], ["open"], ["version", "v4 guide.pdf"],
                                  ["copy", "openhora source refresh brand-guide --project northwind-site"], ["remove"], ["back"]], \
        "Close, Back to Archive, Open, a version's Open, Copy and Remove reach the caller; Escape goes back to the Archive first"
    assert out["editing"] == {"buttons": ["Save", "Cancel"], "area": "The brand guide: logo, colours and voice."}, "the pencil opens the text in place"
    assert out["after"][0] == ["save", "The logo and the voice."], "Save sends the text typed"
    assert not out["afterCancel"], "Cancel closes the editor"
    assert out["upload"] == {"open": True, "line": True}, "Upload new version opens the drop zone in the panel"
    assert out["shown"] == 4 and out["showAllGone"], "Show all 4 shows every version and goes"
    assert out["sameNode"] and out["redrawn"] == "The logo and the voice.", "a new model redraws the same panel in place"
    assert out["closed"] == {"hidden": True, "kids": 0}, "no source: the drawer is empty"
    assert out["half"] == "Source brand-guide, half"
    assert out["full"] == ["Source brand-guide, full", True], "raised to full, the world goes inert"
    assert out["phoneCalls"] == [["close"]]
    assert out["phoneClosed"] == ["Feed, one line", True], "no source: the sheet goes back to the feed's line"
    assert out["reopened"] == "Source brand-guide, half", "a source opens at half again"


# The review's fixes on the phone: Escape, bubbling as in a browser, goes back to the Archive and leaves the sheet open (UB-18: Escape goes back to the
# opener first); a close with the focus in the panel leaves it on the sheet's handle, never on a control of the hidden sheet.
PHONE_ESCAPE = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/source_panel.js";
import { BRAND_GUIDE } from "@DEMO@/screen-source_panel.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const bubble = (node, key) => { let stopped = false; const ev = { key, target: node, preventDefault() {}, stopPropagation() { stopped = true; } };
  for (let at = node; at && !stopped; at = at.parent) (at.listeners.keydown || []).forEach((fn) => fn(ev)); };
const calls = [];
const s = createScreen({ layout: "phone", backdrop, handlers: { onClose: () => calls.push("close"), onBack: () => calls.push("back"),
  frame: { phone: { onSheetClose: () => calls.push("sheetClose") } } } });
const sheet = s.frame.shell.sheet;
s.set({ source: BRAND_GUIDE });
const close = [...s.panel.el.walk()].find((n) => n.tagName === "BUTTON" && n.attrs["aria-label"] === "Close");
close.focus();
bubble(close, "Escape");
const back = { calls: calls.splice(0), label: sheet.el.attrs["aria-label"] };
close.click();
s.set({ source: null });
const closed = { calls: calls.splice(0), label: sheet.el.attrs["aria-label"], onGrip: document.activeElement === sheet.grip };
s.set({ source: { ...BRAND_GUIDE, back: null } });
const lone = [...s.panel.el.walk()].find((n) => n.tagName === "BUTTON" && n.attrs["aria-label"] === "Close");
lone.focus();
bubble(lone, "Escape");
const noBack = { calls: calls.splice(0), label: sheet.el.attrs["aria-label"] };
console.log(JSON.stringify({ back, closed, noBack }));
"""


@needs_node
def test_on_the_phone_escape_goes_back_first_and_a_close_gives_the_focus_to_the_handle(tmp_path):
    out = node(tmp_path, PHONE_ESCAPE)
    assert out["back"] == {"calls": ["back"], "label": "Source brand-guide, half"}, "Escape goes back to the Archive and the sheet stays open"
    assert out["closed"] == {"calls": ["close", "sheetClose"], "label": "Feed, one line", "onGrip": True}, \
        "closed by the caller with the focus on Close, the sheet gives the focus to its handle"
    assert out["noBack"] == {"calls": ["close", "sheetClose"], "label": "Feed, one line"}, "with no opener, Escape closes the panel and the sheet"


def test_the_screen_s_section_of_the_stylesheet_is_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    assert text.count(HEADING) == 1
    body = text.split(HEADING + "\n", 1)[1].split("/* --- ", 1)[0]
    assert body.endswith("\n\n\n") or body == "\n\n", "the section ends with two blank lines"
    for line in (ln for ln in body.splitlines() if ln.strip()):
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-14-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(", line), f"a colour literal: {line!r}"
        assert ".wb-blk" not in line


def test_the_screen_module_names_no_block_class_and_reaches_no_service():
    text = (INTERFACE / "js" / "screens" / "source_panel.js").read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    for word in ("wb-blk", "fetch(", "api.js", "transport.js", "token.js", "localStorage", "sessionStorage"):
        assert word not in text, word
    demo = (DEMO / "screen-source_panel.js").read_text(encoding="utf-8")
    assert demo.startswith("// @ts-check") and "export function frames" in demo


@needs_node
def test_a_panel_the_person_opens_takes_the_focus_and_gives_it_back(tmp_path):
    from test_interface_screens import check_panel_focus, panel_focus
    check_panel_focus(panel_focus(tmp_path, "source_panel", "source", "BRAND_GUIDE"))


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-2) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "source_panel", 'import { BRAND_GUIDE } from "@DEMO@/screen-source_panel.js";', '{ source: BRAND_GUIDE }', '{ source: null }', "s.panel.el",
                 '{ onClose: () => { calls.push("close"); s.set({ source: null }); } }')
    check_hosted(out)


HOSTED_ESCAPE = r"""
import "@FAKE@";
import { createPhoneFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/source_panel.js";
import { BRAND_GUIDE } from "@DEMO@/screen-source_panel.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const bubble = (node, key) => { let stopped = false; const ev = { key, target: node, preventDefault() {}, stopPropagation() { stopped = true; } };
  for (let at = node; at && !stopped; at = at.parent) (at.listeners.keydown || []).forEach((fn) => fn(ev)); };
const host = createPhoneFrame({ backdrop });
const calls = [];
// the caller closes the panel later (a route change), never inside onClose
const s = createScreen({ frame: host, handlers: { onClose: () => calls.push("close"), onBack: () => calls.push("back") } });
const sheet = host.shell.sheet;
const closeButton = () => [...s.panel.el.walk()].find((n) => n.tagName === "BUTTON" && n.attrs["aria-label"] === "Close");
s.set({ source: BRAND_GUIDE });
closeButton().focus();
bubble(closeButton(), "Escape");
const back = { calls: calls.splice(0), label: sheet.el.attrs["aria-label"] };
s.set({ source: { ...BRAND_GUIDE, back: null } });
closeButton().focus();
bubble(closeButton(), "Escape");
const escaped = { calls: calls.splice(0), label: sheet.el.attrs["aria-label"] };
s.set({ source: null });
s.set({ source: BRAND_GUIDE });
sheet.close();
const dragged = { calls: calls.splice(0), label: sheet.el.attrs["aria-label"] };
console.log(JSON.stringify({ back, escaped, dragged }));
"""


@needs_node
def test_hosted_on_the_phone_escape_and_the_sheet_tell_the_caller_once(tmp_path):
    out = node(tmp_path, HOSTED_ESCAPE)
    assert out["back"] == {"calls": ["back"], "label": "Source brand-guide, half"}, "Escape goes back to the Archive first and the host's sheet stays open"
    assert out["escaped"] == {"calls": ["close"], "label": "Feed, one line"}, \
        "with no opener, Escape tells the caller once: the panel's Close told it, so the host's sheet going down after it tells nothing more"
    assert out["dragged"] == {"calls": ["close"], "label": "Feed, one line"}, "the host's sheet brought down with the panel tells the caller once"
