"""Tests of SCREEN-5, the decision card (interface/js/screens/decision_card.js, its demo interface/demo/screen-decision_card.js and its section of
interface/css/screens.css), against the boards s5-c and s5-p: the building view's chrome with Bruno's effect open by its exact content, in the right drawer on
a computer and in the bottom sheet at full on the phone; the card's controls (Close, Escape, Reject with its note, Approve) and a model with no card. Offline:
Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_decision_card.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO, check_hosted, hosted

CSS = INTERFACE / "css" / "screens.css"
PUBLISH = "Telegram · Northwind channel\nThe pricing page is live: three plans, one clear price list. northwind.example/pricing"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


# --- the demo's frames: what the boards draw -------------------------------------------------------------------------------------

FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-decision_card.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const desk = drawn["s5-c"].el, phone = drawn["s5-p"].el;
const cls = (n) => n ? n.attrs.class : null;
const kids = (n) => Array.from(n.children).map(cls);
const card = (root) => Array.from(root.querySelectorAll("section")).find((s) => "data-hash" in s.attrs);
const read = (c) => ({
  label: c.attrs["aria-label"], phone: c.classList.contains("is-phone"), text: c.textContent,
  buttons: Array.from(c.querySelectorAll("button")).map((b) => b.textContent).filter(Boolean),
  links: Array.from(c.querySelectorAll("a")).map((a) => [a.textContent, a.attrs.href]),
  exact: Array.from(c.querySelectorAll("pre")).map((p) => [p.attrs["aria-label"], p.attrs.tabindex, p.textContent]),
  labels: Array.from(c.querySelectorAll("label")).map((l) => l.textContent),
  avatar: Array.from(c.querySelectorAll("[role=img]")).map((a) => a.attrs["aria-label"]),
});
const overlay = desk.children[desk.children.length - 1];
const deskCard = card(desk), phoneCard = card(phone);
const sheet = Array.from(phone.querySelectorAll("section")).find((s) => s !== phoneCard && s.contains(phoneCard));
console.log(JSON.stringify({
  ids: Object.keys(drawn), captions: Object.values(drawn).map((f) => f.caption),
  desk: { cls: cls(desk), kids: kids(desk), world: cls(desk.children[0].children[0]), overlay: cls(overlay), hidden: overlay.hidden,
    holds: overlay.children[0] === deskCard, card: read(deskCard), text: desk.textContent },
  phone: { kids: kids(phone), shell: cls(phone.children[0]), sheet: sheet.attrs["aria-label"], inSheet: sheet.contains(phoneCard), card: read(phoneCard),
    overlayHidden: phone.children[1].hidden, text: phone.textContent },
}));
"""


@needs_node
def test_the_demo_draws_both_boards_with_their_captions(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["ids"] == ["s5-c", "s5-p"] and out["captions"] == ["1440 px, default", "390 px, default"]


@needs_node
def test_s5_c_the_card_stands_in_the_right_drawer_over_the_building(tmp_path):
    d = node(tmp_path, FRAMES)["desk"]
    # the building view's chrome stays: the world, the top bar, the follow bar, the list, the rail, the controls and the feed's closed line
    assert d["cls"] == "wb-scr-desk has-follow has-panel", "the follow bar is drawn and the feed is closed"
    assert d["kids"][:4] == ["wb-scr-world", "wb-scr-top", "wb-scr-follow", "wb-scr-list"] and d["kids"][-2:] == ["wb-scr-panel", "wb-scr-overlay is-drawer"]
    assert d["world"] == "ground is-desk", "the world is the caller's backdrop"
    for words in ("Northwind site", "Add the pricing page", "2 of 5 steps done", "Back to the city", "Ada", "Clara", "3 new"):
        assert words in d["text"], words
    # the card: Bruno's effect, by its exact content, in the drawer
    assert d["overlay"] == "wb-scr-overlay is-drawer" and not d["hidden"] and d["holds"]
    c = d["card"]
    assert c["label"] == "Effect from Bruno, Northwind site" and not c["phone"]
    assert c["avatar"][0] == "Bruno, waiting for you" and ["Bruno", "#/p/northwind-site/agent/bruno"] in c["links"]
    for words in ("effect", "· Northwind site", "1 h", "Post the pricing launch on Telegram", "Exact content of the publish (what will be sent):",
                  "Nothing is sent before you approve this content."):
        assert words in c["text"], words
    assert c["exact"] == [["Exact content of the publish", "0", PUBLISH]]
    assert c["labels"] == ["Note (optional, used when you reject)"]
    assert c["buttons"][-2:] == ["Reject", "Approve this content"], "Reject, then the approval solid at the right end"
    assert "fictional-hash-of-the-content" not in c["text"], "the hash is bound to the card, never shown"


@needs_node
def test_s5_c_the_toast_of_the_open_decision_is_gone(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-decision_card.js";
const desk = frames({ backdrop: () => document.createElement("div") })["s5-c"].el;
const stack = Array.from(desk.querySelectorAll("div")).find((n) => n.attrs["aria-label"] === "Decisions waiting") || null;
console.log(JSON.stringify({ stack: stack !== null, toasts: stack ? stack.querySelectorAll("article").length : null }));
""")
    assert out == {"stack": True, "toasts": 0}, "the toasts' stack is drawn empty: the decision whose card is open has no toast"


@needs_node
def test_s5_p_the_card_opens_in_the_sheet_at_full(tmp_path):
    p = node(tmp_path, FRAMES)["phone"]
    assert "wb-blk-phone" in p["shell"] and "is-sheet-full" in p["shell"], "the sheet at full: the world under it is inert"
    assert p["sheet"] == "Effect from Bruno, Northwind site, full" and p["inSheet"]
    assert p["overlayHidden"], "nothing over the whole column"
    c = p["card"]
    assert c["phone"] and c["label"] == "Effect from Bruno, Northwind site"
    assert c["exact"] == [["Exact content of the publish", "0", PUBLISH]] and c["buttons"][-2:] == ["Reject", "Approve this content"]
    for words in ("Northwind site", "Add the pricing page", "Nothing is sent before you approve this content."):
        assert words in p["text"], words


# --- the screen's controls -------------------------------------------------------------------------------------------------------

CONTROLS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/decision_card.js";
import { EFFECT } from "@DEMO@/screen-decision_card.js";
const backdrop = () => document.createElement("div");
const said = [];
const handlers = { card: { onClose: () => said.push("close"), onAnswer: (id, word, payload) => said.push([id, word, payload]), agentHref: (a) => `#agent/${a}` } };
const press = (screen, words) => Array.from(screen.card.el.querySelectorAll("button")).find((b) => b.textContent === words).click();
const key = (node, k) => (node.listeners.keydown || []).forEach((fn) => fn({ key: k, target: node, stopPropagation() {}, preventDefault() {} }));
const note = (screen, text) => { const input = screen.card.el.querySelector("input"); input.value = text; (input.listeners.input || []).forEach((fn) => fn({ target: input })); };

// a computer
const desk = createScreen({ layout: "desk", backdrop, handlers });
desk.set({ card: EFFECT });
press(desk, "Approve this content");
note(desk, "Wait for the launch day");
press(desk, "Reject");
const answered = said.splice(0);
const closeButton = desk.card.el.querySelector("button[aria-label=Close]");
closeButton.click();
const afterClose = { said: said.splice(0), overlay: desk.frame.overlay.attrs.class, hidden: desk.frame.overlay.hidden };
desk.set({ card: EFFECT });
const reopened = desk.frame.overlay.attrs.class;
key(desk.card.el, "Escape");
const afterEscape = { said: said.splice(0), hidden: desk.frame.overlay.hidden };
desk.set({ card: EFFECT });
desk.set({ card: null });
const afterNull = { said: said.splice(0), hidden: desk.frame.overlay.hidden };
desk.set({ card: { ...EFFECT, resolved: { outcome: "approved", left: 1 } } });
const resolved = desk.card.el.textContent;

// the phone
const phone = createScreen({ layout: "phone", backdrop, handlers });
phone.set({ card: EFFECT });
const opened = { full: phone.frame.shell.el.classList.contains("is-sheet-full"), position: phone.frame.shell.sheet.position() };
phone.card.el.querySelector("button[aria-label=Close]").click();
const phoneClosed = { said: said.splice(0), position: phone.frame.shell.sheet.position(), full: phone.frame.shell.el.classList.contains("is-sheet-full"),
  content: phone.frame.shell.sheet.content() };
phone.set({ card: EFFECT });
phone.frame.shell.sheet.setPosition("collapsed");
const dragged = { said: said.splice(0), position: phone.frame.shell.sheet.position() };
phone.set({ card: EFFECT });
phone.set({ card: null });
const phoneNull = { said: said.splice(0), position: phone.frame.shell.sheet.position() };
console.log(JSON.stringify({ answered, afterClose, reopened, afterEscape, afterNull, resolved, opened, phoneClosed, dragged, phoneNull }));
"""


@needs_node
def test_the_card_answers_by_its_exact_content_and_closes(tmp_path):
    o = node(tmp_path, CONTROLS)
    hash_ = "fictional-hash-of-the-content"
    assert o["answered"] == [[41, "approved", {"hash": hash_}], [41, "rejected", {"hash": hash_, "note": "Wait for the launch day"}]], (
        "Approve sends the hash bound to the card; Reject carries the note")
    assert o["afterClose"] == {"said": ["close"], "overlay": "wb-scr-overlay", "hidden": True}, "Close empties the drawer and is told once"
    assert o["reopened"] == "wb-scr-overlay is-drawer"
    assert o["afterEscape"] == {"said": ["close"], "hidden": True}, "Escape closes the card the same way"
    assert o["afterNull"] == {"said": [], "hidden": True}, "a model with no card takes the card away without telling the caller of its own act"
    assert "Effect approved" in o["resolved"] and "Next decision (1 left)" in o["resolved"]


@needs_node
def test_on_the_phone_the_card_closes_with_the_sheet(tmp_path):
    o = node(tmp_path, CONTROLS)
    assert o["opened"] == {"full": True, "position": "full"}, "a card opens the sheet at full"
    assert o["phoneClosed"] == {"said": ["close"], "position": "collapsed", "full": False, "content": None}, "Close brings the sheet down to the feed's line"
    assert o["dragged"] == {"said": ["close"], "position": "collapsed"}, "the sheet brought down by its handle closes the card"
    assert o["phoneNull"] == {"said": [], "position": "collapsed"}


FOCUS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/decision_card.js";
import { EFFECT } from "@DEMO@/screen-decision_card.js";
const backdrop = () => document.createElement("div");
const said = [];
const handlers = { card: { onClose: () => said.push("close") } };
const key = (node, k) => (node.listeners.keydown || []).forEach((fn) => fn({ key: k, target: node, stopPropagation() {}, preventDefault() {} }));

// a computer: the toast's Answer opened the card; Close and Escape give the focus back to it, never to the page's body
const desk = createScreen({ layout: "desk", backdrop, handlers });
const answer = document.createElement("button");
const asked = [];
const plain = answer.focus.bind(answer);
answer.focus = (opts) => { asked.push(opts || null); plain(); };
answer.focus();
desk.set({ card: EFFECT });
const close = desk.card.el.querySelector("button[aria-label=Close]");
close.focus();
close.click();
const byClose = document.activeElement === answer;
const how = asked[asked.length - 1];
answer.focus();
desk.set({ card: EFFECT });
desk.card.el.querySelector("button[aria-label=Close]").focus();
key(desk.card.el, "Escape");
const byEscape = document.activeElement === answer;
// the focus was elsewhere when the card went: it stays there
answer.focus();
desk.set({ card: EFFECT });
const elsewhere = document.createElement("button");
elsewhere.focus();
desk.set({ card: null });
const kept = document.activeElement === elsewhere;
const deskSaid = said.splice(0);

// the phone: the sheet's name follows the decision drawn in the open card, and keeps where the person left the sheet
const phone = createScreen({ layout: "phone", backdrop, handlers });
const sheet = phone.frame.shell.sheet;
phone.set({ card: EFFECT });
const first = sheet.el.attrs["aria-label"];
sheet.setPosition("half");
phone.set({ card: { ...EFFECT, id: 42, kind: "question", agent: { key: "ada", name: "Ada", state: "working" } } });
const next = { name: sheet.el.attrs["aria-label"], position: sheet.position(), said: said.splice(0) };
phone.card.el.querySelector("button[aria-label=Close]").click();
phone.set({ card: EFFECT });
const again = { name: sheet.el.attrs["aria-label"], position: sheet.position() };
console.log(JSON.stringify({ how, byClose, byEscape, kept, deskSaid, first, next, again }));
"""


@needs_node
def test_closing_the_card_gives_the_focus_back_and_the_phone_sheet_is_named_for_the_card_it_holds(tmp_path):
    o = node(tmp_path, FOCUS)
    assert o["byClose"] and o["byEscape"], "Close and Escape give the focus back to what opened the card"
    assert o["kept"], "a card taken away while the focus is elsewhere leaves the focus where it is"
    assert o["how"] == {"preventScroll": True}, "the focus given back scrolls nothing: the opener can be the world's own element"
    assert o["deskSaid"] == ["close", "close"]
    assert o["first"] == "Effect from Bruno, Northwind site, full"
    assert o["next"] == {"name": "Question from Ada, Northwind site, half", "position": "half", "said": []}, (
        "another decision in the open card renames the sheet, keeps its position and is not a close")
    assert o["again"] == {"name": "Effect from Bruno, Northwind site, full", "position": "full"}, "after a close the next card opens the sheet again"


# --- the stylesheet --------------------------------------------------------------------------------------------------------------


def section() -> str:
    text = CSS.read_text(encoding="utf-8")
    start = text.index("/* --- SCREEN-05 Decision card --- */\n")
    end = text.index("/* --- SCREEN-06 ", start)
    return text[start:end]


def test_its_css_section_is_present_and_keeps_the_rules():
    body = section()
    assert body.endswith("\n\n\n"), "the section ends with two blank lines"
    rules = [ln for ln in body.splitlines()[1:] if ln.strip()]
    for line in rules:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-05-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(", line), f"a colour literal: {line!r}"
    assert ".wb-blk" not in body


def test_the_screen_module_keeps_the_screens_rules():
    text = (INTERFACE / "js" / "screens" / "decision_card.js").read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert "export function createScreen(" in text
    assert "createDecisionCard" in text and "createDesktopFrame" in text and "createPhoneFrame" in text, "it composes the card and the frames"
    for word in ("wb-blk", "fetch(", "api.js", "transport.js", "token.js", "localStorage"):
        assert word not in text, word


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-1) ------------------------------------------


@needs_node
def test_given_a_frame_the_screen_builds_none_and_stands_in_its_overlay_or_sheet(tmp_path):
    out = hosted(tmp_path, "decision_card", 'import { EFFECT } from "@DEMO@/screen-decision_card.js";', '{ card: EFFECT }', '{ card: null }', "s.card.el",
                 '{ card: { onClose: () => calls.push("close") } }')
    check_hosted(out, phone_place="full")
