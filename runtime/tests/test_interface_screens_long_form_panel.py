"""Tests of SCREEN-16, the long-form panel (interface/js/screens/long_form_panel.js), its demo (interface/demo/screen-long_form_panel.js) and its section of
interface/css/screens.css: on a computer the place panel (UB-18) with the instructions view of UB-18c in the frame's right drawer, under the follow bar, left
of the rail, the feed closed and no toast; on the phone the same panel in the phone shell's bottom sheet at full; the words, the count and Save as the boards
s16-c and s16-p draw them; the other long forms of FLOW-26 (held files, routines, videos) in the same panel; Close and Escape closing it; Save, Discard, Add as
a source, Pause, Cancel, Upload and start and Try again calling their handlers; the frames the demo returns with their captions.
Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_long_form_panel.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"
SCREEN = INTERFACE / "js" / "screens" / "long_form_panel.js"

TEXT = "Write in plain English. Every page links back to the pricing page. Never publish a post without Dana's review."
NOTE = "Every model run of this project receives this text. It never replaces a skill's stop rules, a confirmation gate or an approval."


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


COMMON = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/long_form_panel.js";
import { frames, FORM, INSTRUCTIONS } from "@DEMO@/screen-long_form_panel.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const byName = (root, name) => [...root.walk()].find((n) => n !== root && n.attrs && n.attrs["aria-label"] === name) || null;
const buttons = (root) => [...root.walk()].filter((n) => n.tagName === "BUTTON");
const named = (root, word) => buttons(root).filter((b) => b.textContent === word);
const press = (node, key) => (node.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {} }));
const HELD = { kind: "held", model: { state: "ready", decisions: ["10:05 · quote-draft.pdf · discarded"],
  files: [{ id: "h1", name: "price-list.pdf", what: "a PDF, 84 KB", line: "would become the source price-list · expires in 6 days" }] } };
const ROUTINES = { kind: "routines", model: { state: "ready", canWrite: true,
  routines: [{ name: "weekly-report", flow: "flow-weekly-report", schedule: "Mondays at 09:00", state: "active", lastFire: "last fired Monday at 09:00" }] } };
const VIDEOS = { kind: "videos", model: { state: "ready", posts: ["Pricing launch"], videos: [{ title: "Pricing walkthrough", state: "ready", actions: ["Download"] }] } };
"""


DESK = COMMON + r"""
const calls = [];
const handlers = { onClose: () => calls.push("close"), onSave: (t) => calls.push(`save ${t}`), onRetry: () => calls.push("retry"),
  onDiscard: (id) => calls.push(`discard ${id}`), onAdd: (id) => calls.push(`add ${id}`), onPause: (n) => calls.push(`pause ${n}`), onCancel: (n) => calls.push(`cancel ${n}`),
  onStart: (p) => calls.push(`start ${p}`), onVideoAction: (t, a) => calls.push(`${a} ${t}`) };
const s = createScreen({ layout: "desk", backdrop, handlers, agentLook });
dressDesk(s.frame, { toasts: { ...CHROME.toasts, items: [] } });
const before = { overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden };
s.set({ form: FORM });
const drawer = s.frame.overlay.children[0];
const area = drawer.querySelector("textarea");
const opened = {
  overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, holds: drawer === s.panel.el, region: drawer.attrs["aria-label"], role: drawer.attrs.role,
  title: drawer.querySelector("h2").textContent, note: drawer.querySelector("p").textContent, label: drawer.querySelector("label").textContent,
  text: area.textContent, max: area.attrs.maxlength, labelFor: drawer.querySelector("label").attrs.for === area.attrs.id,
  count: drawer.querySelector(".wb-blk-pl-count").textContent, buttons: buttons(drawer).map((b) => b.textContent || b.attrs["aria-label"]),
  grips: buttons(drawer).filter((b) => (b.attrs["aria-label"] || "").startsWith("Panel size")).length,
  hash: /[0-9a-f]{12,}/.test(drawer.textContent), back: drawer.textContent.includes("Back to"),
  order: s.el.children.map((c) => c.attrs.class),
  chrome: { top: s.frame.top.el.textContent.includes("Northwind site"), follow: s.frame.follow.el.textContent.includes("Add the pricing page"),
    list: s.frame.list.el.textContent.includes("Back to the city"), rail: s.frame.rail.el.classList.contains("is-placed"),
    toasts: s.frame.toasts.el.textContent.includes("Bruno"), controls: byName(s.frame.controls.el, "Edit the office") !== null, desk: s.frame.el.attrs.class },
};
area.value = "Write in plain English.";
area.listeners.input.forEach((fn) => fn());
const typed = drawer.querySelector(".wb-blk-pl-count").textContent;
named(drawer, "Save")[0].click();
// Save refused by the service: the sentence under the field, the text kept (EDGE-28)
s.set({ form: { kind: "instructions", model: { state: "ready", text: "Write in plain English.", refused: "The instructions changed since you opened them. Copy your text, reload and save again." } } });
const refused = { same: s.frame.overlay.children[0] === drawer, error: drawer.querySelector(".wb-blk-pl-error").textContent,
  invalid: drawer.querySelector("textarea").attrs["aria-invalid"], text: drawer.querySelector("textarea").textContent };
// the held files, the routines and the videos open in the same drawer
s.set({ form: HELD });
const held = { same: s.frame.overlay.children[0] === drawer, region: drawer.attrs["aria-label"], title: drawer.querySelector("h2").textContent, text: drawer.textContent };
named(drawer, "Discard")[0].click();
named(drawer, "Add as a source")[0].click();
s.set({ form: ROUTINES });
const routines = { region: drawer.attrs["aria-label"], text: drawer.textContent, buttons: buttons(drawer).map((b) => b.textContent) };
named(drawer, "Pause")[0].click();
named(drawer, "Cancel")[0].click();
s.set({ form: VIDEOS });
const videos = { region: drawer.attrs["aria-label"], text: drawer.textContent };
drawer.querySelector("select").value = "Pricing launch";
named(drawer, "Upload and start")[0].click();
named(drawer, "Download")[0].click();
byName(drawer, "Close").click();
const afterClose = { overlay: s.frame.overlay.attrs.class, hidden: s.frame.overlay.hidden, kids: s.frame.overlay.children.length };
s.set({ form: FORM });
press(s.panel.el, "Escape");
const afterEscape = { hidden: s.frame.overlay.hidden };
s.set({ form: { kind: "instructions", model: { state: "error", text: "", error: "The read failed: the service did not answer in time." } } });
const failed = { text: s.panel.el.textContent, area: s.panel.el.querySelector("textarea") };
named(s.panel.el, "Try again")[0].click();
s.set({ form: null });
const nulled = { hidden: s.frame.overlay.hidden };
console.log(JSON.stringify({ before, opened, typed, refused, held, routines, videos, afterClose, afterEscape, failed, nulled, calls }));
"""


@needs_node
def test_on_a_computer_the_instructions_stand_in_the_right_drawer_over_the_chrome(tmp_path):
    o = node(tmp_path, DESK)
    assert o["before"] == {"overlay": "wb-scr-overlay", "hidden": True}, "nothing is open before a form is set"
    d = o["opened"]
    assert d["overlay"] == "wb-scr-overlay is-drawer" and d["hidden"] is False and d["holds"], "the panel stands in the frame's right drawer"
    assert d["region"] == "Instructions" and d["role"] == "region" and d["title"] == "Instructions"
    assert d["note"] == NOTE
    assert d["label"] == "Standing instructions of the project" and d["labelFor"]
    assert d["text"] == TEXT and d["max"] == "4000"
    assert d["count"] == "110 of 4000 characters", "the board's count against 4,000"
    assert d["buttons"] == ["Close", "Save"], "the head's Close and the form's Save, nothing else"
    assert d["grips"] == 0 and not d["back"] and not d["hash"], "no grip, no Back and no hash on the computer"
    assert d["order"][0] == "wb-scr-world" and d["order"][-1] == "wb-scr-overlay is-drawer"
    c = d["chrome"]
    assert c["top"] and c["follow"] and c["list"] and c["rail"] and c["controls"], "the top bar, the follow bar, the list, the rail and the world controls stay"
    assert not c["toasts"], "the board shows no toast"
    assert c["desk"] == "wb-scr-desk has-follow has-panel", "the feed stays closed at the foot, the drawer under the follow bar"
    assert o["typed"] == "23 of 4000 characters", "the count follows the text as it is typed"
    assert o["calls"][0] == "save Write in plain English.", "Save sends the text in the field"
    r = o["refused"]
    assert r["same"] and r["invalid"] == "true" and r["text"] == "Write in plain English."
    assert r["error"] == "The instructions changed since you opened them. Copy your text, reload and save again."


@needs_node
def test_the_other_long_forms_open_in_the_same_drawer_and_close_with_close_or_escape(tmp_path):
    o = node(tmp_path, DESK)
    h = o["held"]
    assert h["same"] and h["region"] == "Held files" and h["title"] == "Held files"
    assert "price-list.pdf" in h["text"] and "would become the source price-list" in h["text"] and "quote-draft.pdf" in h["text"]
    assert o["routines"]["region"] == "Routines" and "weekly-report" in o["routines"]["text"]
    assert "Pause" in o["routines"]["buttons"] and "Cancel" in o["routines"]["buttons"] and "New routine" in o["routines"]["text"]
    assert o["videos"]["region"] == "Videos" and "Pricing walkthrough" in o["videos"]["text"] and "New video" in o["videos"]["text"]
    assert o["calls"][1:7] == ["discard h1", "add h1", "pause weekly-report", "cancel weekly-report", "start Pricing launch", "Download Pricing walkthrough"]
    assert o["afterClose"] == {"overlay": "wb-scr-overlay", "hidden": True, "kids": 0}, "Close goes back to the building"
    assert o["afterEscape"] == {"hidden": True}, "Escape closes the drawer"
    assert o["calls"][7:9] == ["close", "close"], "each close is told once"
    assert "The read failed: the service did not answer in time." in o["failed"]["text"] and o["failed"]["area"] is None
    assert o["calls"][9] == "retry"
    assert o["nulled"] == {"hidden": True} and o["calls"][10:] == ["close"], "a null form closes the panel"


PHONE = COMMON + r"""
const calls = [];
const s = createScreen({ layout: "phone", backdrop, handlers: { onClose: () => calls.push("close"), frame: { phone: { onSheetClose: () => calls.push("sheet") } } }, agentLook });
dressPhone(s.frame, { toasts: { ...CHROME.toasts, items: [] } });
const sheet = s.frame.shell.sheet.el;
const before = { label: sheet.attrs["aria-label"] };
s.set({ form: FORM });
const opened = {
  label: sheet.attrs["aria-label"], full: sheet.classList.contains("is-full"), shellFull: s.frame.shell.el.classList.contains("is-sheet-full"),
  inSheet: [...sheet.walk()].includes(s.panel.el), region: s.panel.el.attrs["aria-label"], title: s.panel.el.querySelector("h2").textContent,
  text: s.panel.el.querySelector("textarea").textContent, count: s.panel.el.querySelector(".wb-blk-pl-count").textContent, save: named(s.panel.el, "Save").length,
  grips: buttons(sheet).filter((b) => (b.attrs["aria-label"] || "").startsWith("Panel size")).map((b) => b.attrs["aria-label"]),
  overlay: s.frame.overlay.hidden, toasts: s.frame.toasts.el.children.length, bar: byName(s.frame.shell.el, "Help") !== null && byName(s.frame.shell.el, "Settings") !== null,
};
s.set({ form: ROUTINES });
const switched = { label: sheet.attrs["aria-label"], region: s.panel.el.attrs["aria-label"], calls: calls.length };
byName(s.panel.el, "Close").click();
const closed = { label: sheet.attrs["aria-label"], shellFull: s.frame.shell.el.classList.contains("is-sheet-full") };
s.set({ form: FORM });
press(s.panel.el, "Escape");
const escaped = { label: sheet.attrs["aria-label"] };
console.log(JSON.stringify({ before, opened, switched, closed, escaped, calls }));
"""


@needs_node
def test_on_the_phone_the_panel_opens_in_the_sheet_at_full(tmp_path):
    o = node(tmp_path, PHONE)
    assert o["before"]["label"] == "Feed, one line", "before a form opens the sheet holds the feed's line"
    p = o["opened"]
    assert p["label"] == "Instructions, full" and p["full"] and p["shellFull"] and p["inSheet"], "a long form opens in the shell's sheet at full"
    assert p["region"] == "Instructions" and p["title"] == "Instructions" and p["text"] == TEXT
    assert p["count"] == "110 of 4000 characters" and p["save"] == 1
    assert p["grips"] == ["Panel size, full"], "one handle, the sheet's"
    assert p["overlay"] is True and p["toasts"] == 0 and p["bar"], "nothing over the column, no toast, the icon bar stays"
    assert o["switched"] == {"label": "Routines, full", "region": "Routines", "calls": 0}, "another form replaces the first without closing the sheet"
    assert o["closed"] == {"label": "Feed, one line", "shellFull": False}, "Close brings the sheet back to the feed's line"
    assert o["escaped"] == {"label": "Feed, one line"}
    assert o["calls"] == ["close", "sheet", "close", "sheet"], "each close is told once, and the page's own sheet handler hears it"



# The review's fixes: a new read of the open instructions keeps the person's unsaved draft, until Save or a close; on the phone a close leaves the focus
# on the sheet's handle, never on a control of the hidden sheet.
DRAFT = COMMON + r"""
const bubble = (node, key) => { let stopped = false; const ev = { key, target: node, preventDefault() {}, stopPropagation() { stopped = true; } };
  for (let at = node; at && !stopped; at = at.parent) (at.listeners.keydown || []).forEach((fn) => fn(ev)); };
const saved = [];
const s = createScreen({ layout: "desk", backdrop, handlers: { onSave: (t) => saved.push(t) }, agentLook });
dressDesk(s.frame, { toasts: { ...CHROME.toasts, items: [] } });
s.set({ form: FORM });
const type = (text) => { const area = s.panel.el.querySelector("textarea"); area.value = text; (area.listeners.input || []).forEach((fn) => fn({})); };
const text = () => s.panel.el.querySelector("textarea").textContent;
type("Draft");
s.set({ form: FORM });
const kept = text();
{ const area = s.panel.el.querySelector("textarea"); area.value = area.textContent; }   // a browser's textarea starts with the value it was drawn with
named(s.panel.el, "Save")[0].click();
s.set({ form: { kind: "instructions", model: { state: "ready", text: "Saved text." } } });
const afterSave = text();
type("Another draft");
byName(s.panel.el, "Close").click();
s.set({ form: FORM });
const afterClose = text();

const p = createScreen({ layout: "phone", backdrop, agentLook });
dressPhone(p.frame, { toasts: { ...CHROME.toasts, items: [] } });
const sheet = p.frame.shell.sheet;
p.set({ form: FORM });
const close = byName(p.panel.el, "Close");
close.focus();
bubble(close, "Escape");
const escaped = { label: sheet.el.attrs["aria-label"], onGrip: document.activeElement === sheet.grip };
console.log(JSON.stringify({ kept, saved, afterSave, afterClose, escaped }));
"""


@needs_node
def test_a_new_read_keeps_the_unsaved_draft_and_a_phone_close_gives_the_focus_to_the_handle(tmp_path):
    o = node(tmp_path, DRAFT)
    assert o["kept"] == "Draft", "a new read of the same form keeps what the person typed"
    assert o["saved"] == ["Draft"]
    assert o["afterSave"] == "Saved text.", "after Save the caller's text is drawn"
    assert o["afterClose"] == "Write in plain English. Every page links back to the pricing page. Never publish a post without Dana's review.", \
        "a close drops the draft"
    assert o["escaped"] == {"label": "Feed, one line", "onGrip": True}, "Escape closes the sheet and the focus stands on its handle"

FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-long_form_panel.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const out = {};
for (const [id, f] of Object.entries(drawn)) {
  const all = [...f.el.walk()];
  out[id] = { caption: f.caption, cls: f.el.attrs.class, ground: all.some((n) => n.attrs && n.attrs.class === `ground is-${id.includes("-p") ? "phone" : "desk"}`),
    panel: all.some((n) => n.attrs && (n.attrs["aria-label"] === "Instructions" || n.attrs["aria-label"] === "Instructions, full")),
    text: f.el.textContent.includes("Never publish a post without Dana's review."), count: f.el.textContent.includes("110 of 4000 characters") };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_demo_draws_every_frame_of_the_board_with_its_caption(tmp_path):
    o = node(tmp_path, FRAMES)
    assert list(o) == ["s16-c", "s16-p"]
    assert o["s16-c"]["caption"] == "1440 px, default" and o["s16-p"]["caption"] == "390 px, default"
    assert o["s16-c"]["cls"].startswith("wb-scr-desk") and o["s16-p"]["cls"] == "wb-scr-phone"
    for frame in o.values():
        assert frame["ground"] and frame["panel"] and frame["text"] and frame["count"], "each frame draws the instructions over the caller's backdrop"


def test_the_screen_module_keeps_the_screens_rules():
    text = SCREEN.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "export function createScreen(" in text
    assert re.findall(r'from "([^"]+)"', text) == ["../blocks/place-panel.js", "../blocks/place-forms.js", "./frame.js"]
    for word in ("wb-blk", "fetch(", "localStorage", "sessionStorage", "querySelectorAll", "api.js", "transport.js", "token.js"):
        assert word not in text, word


def test_its_section_of_the_stylesheet_is_present_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^/\* --- SCREEN-16 Long-form panel \(instructions, held files, routines, videos\) --- \*/\n(.*?)(?=^/\* --- )", text)
    assert match, "the section is present"
    body = match.group(1)
    assert body.endswith("\n\n"), "the section ends with its blank lines"
    for line in (ln for ln in body.splitlines() if ln.strip()):
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-16-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line


@needs_node
def test_a_panel_the_person_opens_takes_the_focus_and_gives_it_back(tmp_path):
    from test_interface_screens import check_panel_focus, panel_focus
    check_panel_focus(panel_focus(tmp_path, "long_form_panel", "form", "FORM"))


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-2) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "long_form_panel", 'import { FORM } from "@DEMO@/screen-long_form_panel.js";', '{ form: FORM }', '{ form: null }', "s.panel.el",
                 '{ onClose: () => calls.push("close") }')
    check_hosted(out, phone_place="full")
