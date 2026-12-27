"""Tests of SCREEN-9, the chain audit view (interface/js/screens/chain_audit.js), its demo module (interface/demo/screen-chain_audit.js) and its section of
interface/css/screens.css, against the boards s9-c and s9-p: on the computer the chain view (UB-17) is the right drawer of the building's chrome, with the
list open, the follow bar, the rail, the toasts beside the drawer, the world controls and the closed feed; on the phone it fills the bottom sheet at full,
with no toast. Close closes the view where it stands and tells the caller once; the way back, Try again and the links are the block's. Offline: Node and the
shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_chain_audit.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


COMMON = r"""
import "@FAKE@";
import { createScreen, SHEET_NAME } from "@JS@/screens/chain_audit.js";
import { frames, CHAIN } from "@DEMO@/screen-chain_audit.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const byLabel = (root, label) => [...root.walk()].find((n) => n.attrs && n.attrs["aria-label"] === label) || null;
const texts = (root, cls) => Array.from(root.querySelectorAll(cls)).map((n) => n.textContent);
const calls = [];
const handlers = { chain: { onClose: () => calls.push("close"), onBack: () => calls.push("back"), onRetry: () => calls.push("retry"),
  agentHref: (a) => `#agent/${a}`, pathHref: (p) => `#view/${p}` }, phone: { onSheetClose: () => calls.push("sheet") } };
const escape = (el) => { for (const fn of el.listeners.keydown || []) fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }); };
"""

FRAMES = COMMON + r"""
const drawn = frames({ backdrop });
const desk = drawn["s9-c"].el, phone = drawn["s9-p"].el;
const view = desk.querySelector(".wb-scr-overlay").children[0];
const sheet = phone.querySelector(".wb-blk-psheet");
console.log(JSON.stringify({
  ids: Object.keys(drawn), captions: Object.values(drawn).map((f) => f.caption),
  deskCls: desk.attrs.class, overlay: desk.querySelector(".wb-scr-overlay").attrs.class, viewLabel: view.attrs["aria-label"],
  title: texts(view, "h2"), audit: view.querySelector(".wb-blk-cv-audit").attrs.href, auditText: view.querySelector(".wb-blk-cv-audit").textContent,
  figs: texts(view, ".wb-blk-cv-fig"), lines: texts(view, ".wb-blk-cv-text"), metas: texts(view, ".wb-blk-cv-meta"), times: texts(view, ".wb-blk-cv-time"),
  path: [view.querySelector(".wb-blk-cv-path").attrs.href, view.querySelector(".wb-blk-cv-path").textContent],
  names: Array.from(view.querySelectorAll(".wb-blk-cv-line a")).map((a) => [a.textContent, a.attrs.href]),
  back: view.querySelector(".wb-blk-cv-back") !== null, stop: view.querySelector(".wb-blk-cv-stop") !== null,
  chrome: { top: desk.querySelector(".wb-scr-top").textContent.includes("Northwind site"), follow: desk.querySelector(".wb-scr-follow").textContent.includes("Add the pricing page"),
    list: desk.querySelector(".wb-scr-list").textContent.includes("Back to the city"), rail: desk.querySelector(".is-placed") !== null,
    toast: desk.textContent.includes("needs you in Northwind site"), beside: desk.querySelector(".is-beside-panel") !== null,
    controls: byLabel(desk, "Edit the office") !== null, feed: desk.querySelector(".wb-scr-panel").textContent.includes("writing site/pricing.html") },
  phoneCls: phone.attrs.class, sheetLabel: sheet.attrs["aria-label"], sheetFull: sheet.classList.contains("is-full"),
  inSheet: phone.querySelector(".wb-blk-psheet-body").children[0] === phone.querySelector(".wb-blk-cv"),
  phoneLines: texts(phone, ".wb-blk-cv-text"), phoneToast: phone.textContent.includes("needs you in"), phoneFollow: phone.textContent.includes("Add the pricing page"),
  phoneRow: phone.querySelector(".is-row") !== null, phoneWorld: phone.querySelector(".ground").attrs.class, phoneOverlay: phone.querySelector(".wb-scr-overlay").hidden,
}));
"""


@needs_node
def test_the_frames_draw_the_boards_chain_in_the_drawer_and_the_full_sheet(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["ids"] == ["s9-c", "s9-p"] and out["captions"] == ["1440 px, default", "390 px, default"]
    assert "wb-scr-desk" in out["deskCls"] and "wb-scr-09" in out["deskCls"] and "is-panel-open" not in out["deskCls"], "the feed stays closed"
    assert out["overlay"] == "wb-scr-overlay is-drawer" and out["viewLabel"] == "Messages of this chain"
    assert out["title"] == ["Messages of this chain"] and out["auditText"] == "Messages between agents"
    assert out["audit"] == "#/p/northwind-site/audit?chain=page-1036", "the drawer link opens the audit screen with this chain as its filter"
    assert out["figs"] == ["pagestarted", "3 of 5hops", "$0.42 of $2.00budget"]
    assert out["lines"] == ["Which grid does the pricing page use?", "Pricing cards in three sizes", "May the launch post name the new prices?"], "oldest first"
    assert out["times"] == ["10:38", "10:41", "10:44"]
    assert out["metas"] == ["from an agentanswered by agent Clara", "from an agent", 'Level N3from an agentdecided by Bruno under delegation "weekly posts"']
    assert out["path"] == ["#/p/northwind-site/viewer?path=design%2Fpricing-cards.png", "design/pricing-cards.png"]
    assert out["names"] == [["Ada", "#/p/northwind-site/agent/ada"], ["Clara", "#/p/northwind-site/agent/clara"], ["Clara", "#/p/northwind-site/agent/clara"],
                            ["Ada", "#/p/northwind-site/agent/ada"], ["Ada", "#/p/northwind-site/agent/ada"], ["Bruno", "#/p/northwind-site/agent/bruno"]]
    assert not out["back"] and not out["stop"], "opened from the feed: no way back; the chain did not stop"
    assert all(out["chrome"].values()), out["chrome"]
    assert "wb-scr-phone" in out["phoneCls"] and "wb-scr-09" in out["phoneCls"]
    assert out["sheetLabel"] == "Messages of this chain, full" and out["sheetFull"] and out["inSheet"], "the view fills the sheet at full"
    assert out["phoneLines"] == out["lines"]
    assert not out["phoneToast"], "the phone board draws no toast"
    assert out["phoneFollow"] and out["phoneRow"] and out["phoneWorld"] == "ground is-phone" and out["phoneOverlay"]


DESK = COMMON + r"""
const screen = createScreen({ layout: "desk", backdrop, handlers, agentLook });
dressDesk(screen.frame, { toasts: { ...CHROME.toasts, shifted: true } });
screen.set(CHAIN);
const overlay = screen.frame.overlay;
const opened = { cls: overlay.attrs.class, holds: overlay.children[0] === screen.view.el };
byLabel(screen.view.el, "Close").click();
const closed = { cls: overlay.attrs.class, hidden: overlay.hidden, calls: [...calls] };
screen.set(CHAIN);
escape(screen.view.el);
const escaped = { hidden: overlay.hidden, calls: [...calls] };
calls.length = 0;
screen.set({ ...CHAIN, back: "#12 · Add the pricing page" });
const back = Array.from(screen.view.el.querySelectorAll("button")).find((b) => b.textContent.startsWith("Back to"));
back.click();
escape(screen.view.el);
const backed = { text: back.textContent, calls: [...calls], open: !overlay.hidden };
calls.length = 0;
screen.set({ state: "error", auditHref: CHAIN.auditHref });
Array.from(screen.view.el.querySelectorAll("button")).find((b) => b.textContent === "Try again").click();
const failed = { alert: screen.view.el.querySelector("[role]") && screen.view.el.textContent.includes("This could not be read."), label: screen.view.el.attrs["aria-label"],
  lines: texts(screen.view.el, ".wb-blk-cv-text").length, calls: [...calls] };
calls.length = 0;
screen.set({ ...CHAIN, open: false });
const shut = { hidden: overlay.hidden, calls: [...calls] };
console.log(JSON.stringify({ opened, closed, escaped, backed, failed, shut }));
"""


@needs_node
def test_on_the_computer_close_escape_back_and_try_again_do_what_the_board_says(tmp_path):
    out = node(tmp_path, DESK)
    assert out["opened"] == {"cls": "wb-scr-overlay is-drawer", "holds": True}
    assert out["closed"] == {"cls": "wb-scr-overlay", "hidden": True, "calls": ["close"]}, "Close takes the drawer away and tells the caller once"
    assert out["escaped"] == {"hidden": True, "calls": ["close", "close"]}, "Escape closes like Close when there is no way back"
    assert out["backed"] == {"text": "Back to #12 · Add the pricing page", "calls": ["back", "back"], "open": True}, "the way back and Escape go back"
    assert out["failed"] == {"alert": True, "label": "Messages of this chain, the read failed", "lines": 0, "calls": ["retry"]}
    assert out["shut"] == {"hidden": True, "calls": []}, "a closed model closes the view without calling onClose"


PHONE = COMMON + r"""
const screen = createScreen({ layout: "phone", backdrop, handlers, agentLook });
dressPhone(screen.frame);
screen.set(CHAIN);
const sheet = screen.frame.shell.sheet;
const opened = { position: sheet.position(), name: SHEET_NAME, label: sheet.el.attrs["aria-label"], toasts: screen.frame.toasts, inert: screen.frame.shell.el.classList.contains("is-sheet-full") };
screen.set({ ...CHAIN, messages: CHAIN.messages.slice(0, 2) });
const redrawn = { position: sheet.position(), lines: texts(screen.view.el, ".wb-blk-cv-text").length };
byLabel(screen.view.el, "Close").click();
const closed = { position: sheet.position(), calls: [...calls] };
calls.length = 0;
screen.set(CHAIN);
sheet.setPosition("collapsed");
const dragged = { position: sheet.position(), calls: [...calls] };
calls.length = 0;
screen.set(CHAIN);
escape(screen.view.el);
const escaped = { position: sheet.position(), calls: [...calls] };
calls.length = 0;
screen.set(CHAIN);
screen.set({ ...CHAIN, open: false });
const shut = { position: sheet.position(), calls: [...calls] };
console.log(JSON.stringify({ opened, redrawn, closed, dragged, escaped, shut }));
"""


@needs_node
def test_on_the_phone_the_view_opens_the_sheet_at_full_and_closing_it_tells_the_caller_once(tmp_path):
    out = node(tmp_path, PHONE)
    assert out["opened"] == {"position": "full", "name": "Messages of this chain", "label": "Messages of this chain, full", "toasts": None, "inert": True}
    assert out["redrawn"] == {"position": "full", "lines": 2}, "a later set redraws the view where it stands"
    assert out["closed"] == {"position": "collapsed", "calls": ["sheet", "close"]}, "Close brings the sheet down to its line"
    assert out["dragged"] == {"position": "collapsed", "calls": ["sheet", "close"]}, "the sheet brought down closes the view too"
    assert out["escaped"] == {"position": "collapsed", "calls": ["sheet", "close"]}
    assert out["shut"] == {"position": "collapsed", "calls": ["sheet"]}, "a closed model closes the sheet without calling onClose"


def test_the_screen_composes_the_block_and_the_frame_and_copies_neither():
    text = (INTERFACE / "js" / "screens" / "chain_audit.js").read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert 'from "../blocks/chain-view.js"' in text and 'from "./frame.js"' in text
    assert "wb-blk" not in text and "fetch(" not in text and "querySelector" not in text
    assert re.search(r"export function createScreen\(", text)


def section() -> str:
    text = CSS.read_text(encoding="utf-8")
    found = re.search(r"(?ms)^/\* --- SCREEN-09 Chain audit view --- \*/\n(.*?)(?=^/\* --- )", text)
    assert found, "the section of SCREEN-9 is present"
    return found.group(1)


def test_the_css_section_holds_one_line_rules_in_its_namespace_with_tokens_only():
    body = section()
    assert body.endswith("\n\n"), "the section keeps the two blank lines that end it"
    for line in (ln for ln in body.splitlines() if ln.strip()):
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-09" in selector, selector
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line


# --- where the focus goes when the chain_view closes (UB-17: Escape closes it and the focus returns to the feed's line) -----------------

FOCUS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/chain_audit.js";
import { CHAIN } from "@DEMO@/screen-chain_audit.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
import { dressDesk } from "@DEMO@/screens-data.js";
const handlers = { chain: {} };
const closeOf = (el) => el.querySelector(".wb-blk-icon-sm");
const esc = (el) => el.listeners.keydown.forEach((fn) => fn({ key: "Escape", target: el, preventDefault() {}, stopPropagation() {} }));

// the computer: Close gives the focus back to what opened the drawer; with nothing to go back to, Escape gives it to the feed's selected tab
const desk = createScreen({ layout: "desk", backdrop, handlers });
const frame = desk.frame;
dressDesk(frame);
const opener = [...frame.top.el.walk()].find((n) => n.tagName === "BUTTON");
opener.focus();
desk.set(CHAIN);
const drawer = () => frame.overlay.children[0];
closeOf(drawer()).focus();
closeOf(drawer()).click();
const toOpener = { opener: document.activeElement === opener, inDrawer: frame.overlay.contains(document.activeElement), hidden: frame.overlay.hidden };
document.activeElement = null;
desk.set(CHAIN);
const shown = drawer();
closeOf(shown).focus();
esc(shown);
const tab = frame.panel.tabs.tabs.find((t) => t.attrs["aria-selected"] === "true") || frame.panel.tabs.tabs[0];
const toFeed = { tab: document.activeElement === tab, tabText: document.activeElement && document.activeElement.textContent, hidden: frame.overlay.hidden };

// the phone: Close and Escape put the sheet down and the focus on its handle, never left on a button in the hidden body
const phone = createScreen({ layout: "phone", backdrop, handlers });
const sheet = phone.frame.shell.sheet;
phone.set(CHAIN);
closeOf(sheet.content().el).focus();
closeOf(sheet.content().el).click();
const phoneClose = { grip: document.activeElement === sheet.grip, position: sheet.position() };
phone.set(CHAIN);
const body = sheet.content().el;
closeOf(body).focus();
esc(body);
const phoneEsc = { grip: document.activeElement === sheet.grip, position: sheet.position() };
console.log(JSON.stringify({ toOpener, toFeed, phoneClose, phoneEsc }));
"""


@needs_node
def test_closing_the_chain_view_never_leaves_the_focus_on_the_page_body_or_in_a_hidden_sheet(tmp_path):
    out = node(tmp_path, FOCUS)
    assert out["toOpener"] == {"opener": True, "inDrawer": False, "hidden": True}, "Close gives the focus back to what opened the drawer"
    assert out["toFeed"]["tab"] and out["toFeed"]["hidden"], "with no opener, the focus goes to the feed's selected tab"
    assert out["phoneClose"] == {"grip": True, "position": "collapsed"}, "Close puts the sheet down and the focus on its handle"
    assert out["phoneEsc"] == {"grip": True, "position": "collapsed"}, "Escape too"


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-1) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "chain_audit", 'import { CHAIN } from "@DEMO@/screen-chain_audit.js";', 'CHAIN', '{ ...CHAIN, open: false }', "s.view.el",
                 '{ chain: { onClose: () => calls.push("close") } }')
    check_hosted(out, phone_place="full")
