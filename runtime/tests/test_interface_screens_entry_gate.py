"""Tests of SCREEN-1, the entry gate (interface/js/screens/entry_gate.js, its demo interface/demo/screen-entry_gate.js and its section of
interface/css/screens.css): the loopback page of board s1-c (the sheet's bar, the eyebrow and the title, the token command of UB-09 with its Copy, the token
field with Continue beside it, the owl at the right, the corner crosses and the two foot steps) and the LAN page of board s1-p (the bar with the LAN address,
the pairing sheet of UB-09b, "Open on the phone" with its Copy); the states the blocks carry (a refused token, a refused code, a session that ended); that
Continue, Enter, "Pair this phone" and the colour-mode button hand what was typed to the caller and nothing else; that the demo draws both frames with the
boards' captions; and that the section of the stylesheet is one-line rules in the screen's namespace, with tokens only. Offline: Node and the shared fake
document, and the files' text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_entry_gate.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

SCREEN = INTERFACE / "js" / "screens" / "entry_gate.js"
CSS = INTERFACE / "css" / "screens.css"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


DRAW = r"""
import "@FAKE@";
import { createScreen, WORDS } from "@JS@/screens/entry_gate.js";
import { markImage } from "@JS@/brand.js";
import { frames, LOOPBACK, LAN } from "@DEMO@/screen-entry_gate.js";
const q = (root, sel) => root.querySelector(sel);
const qa = (root, sel) => Array.from(root.querySelectorAll(sel));
const texts = (root, sel) => qa(root, sel).map((n) => n.textContent).filter((t) => t !== "");
const mark = (size) => markImage(size, "");   // the brand module's mark, as the page gives it
const heard = [];
const copied = [];
const handlers = {
  continue: (token) => heard.push(["continue", token]), pair: (code, label) => heard.push(["pair", code, label]), mode: () => heard.push(["mode"]),
  copy: async (text) => { copied.push(text); return true; }, later: () => {},
};

// s1-c, the loopback page at 1440 px
const desk = createScreen({ layout: "desk", handlers, mark });
desk.set(LOOPBACK);
const d = desk.el;
const field = desk.parts.field;
const copyName = desk.parts.command.button.attrs["aria-label"];
field.control.value = "  pasted-token-value  ";
desk.parts.go.click();
field.control.listeners.keydown[0]({ key: "Enter", preventDefault() {} });
q(d, ".wb-scr-01-mode").click();
desk.parts.command.button.click();
await new Promise((r) => setTimeout(r, 0));
const deskOut = {
  cls: d.attrs.class, page: d.attrs["data-page"], frame: desk.frame,
  wordmark: q(d, ".wb-scr-01-wordmark").textContent, meta: q(d, ".wb-scr-01-meta").textContent,
  mode: q(d, ".wb-scr-01-mode").attrs["aria-label"], modeIcon: q(d, ".wb-scr-01-mode").children[0].attrs.class,
  eyebrow: q(d, ".wb-scr-01-eyebrow").textContent, title: q(d, ".wb-scr-01-title").textContent,
  heading: [q(d, ".wb-scr-01-title").attrs.role, q(d, ".wb-scr-01-title").attrs["aria-level"]],
  order: q(d, ".wb-scr-01-main").children.map((c) => c.attrs.class),
  cmdHead: texts(q(d, ".wb-scr-01-cmd"), "span"), code: q(d, "code").textContent, copyName,
  label: q(d, ".wb-scr-01-label").textContent, fieldLabel: q(field.el, "label").textContent, fieldType: field.control.attrs.type,
  help: q(field.el, "small").textContent, go: desk.parts.go.textContent,
  entry: q(d, ".wb-scr-01-entry").children.map((c) => c === field.el ? "field" : c === desk.parts.go ? "go" : "other"),
  crosses: qa(d, ".wb-scr-01-cross").map((c) => c.attrs.class), owl: q(d, ".wb-scr-01-side img").attrs.width,
  marks: qa(d, "img").map((i) => [i.attrs.src.endsWith("/brand/openhora-mark.svg"), i.attrs.alt]),
  steps: texts(d, "footer span"), footInFrame: q(d, ".wb-scr-01-frame").children.map((c) => c.attrs.class),
  tokenShown: d.textContent.includes("pasted-token-value"), copied,
  copyDone: desk.parts.command.button.attrs["aria-label"],
};

// the refused token: the field's error replaces its help, the typed text is kept in the field and never drawn
desk.set({ ...LOOPBACK, value: "not-a-token", error: "That does not look like the token: it is one line of 32 or more characters, with no spaces." });
const refused = { message: q(desk.parts.field.el, "small").textContent, invalid: desk.parts.field.control.attrs["aria-invalid"], shown: desk.el.textContent.includes("not-a-token") };
desk.set({ ...LOOPBACK, mode: "dark" });
const dark = q(desk.el, ".wb-scr-01-mode").attrs["aria-label"];

// s1-p, the LAN page at 390 px
const phone = createScreen({ layout: "phone", handlers, mark });
phone.set(LAN);
const p = phone.el;
const sheet = phone.parts.sheet;
const openName = phone.parts.open.button.attrs["aria-label"];
sheet.code.control.value = " K7M2QX ";
sheet.name.control.value = " Dana's phone ";
sheet.button.click();
phone.parts.open.button.click();
await new Promise((r) => setTimeout(r, 0));
const phoneOut = {
  cls: p.attrs.class, page: p.attrs["data-page"], meta: q(p, ".wb-scr-01-meta").textContent, eyebrow: q(p, ".wb-scr-01-eyebrow").textContent,
  titlerow: q(p, ".wb-scr-01-titlerow").children.map((c) => c.tagName), owl: q(p, ".wb-scr-01-titlerow img").attrs.width,
  title: q(p, ".wb-scr-01-title").textContent, heading: [q(p, ".wb-scr-01-title").attrs.role, q(p, ".wb-scr-01-title").attrs["aria-level"]],
  order: q(p, ".wb-scr-01-main").children.map((c) => c.attrs.class),
  sheetText: q(p, ".wb-scr-01-pair").textContent, labels: texts(q(p, ".wb-scr-01-pair"), "label"), button: sheet.button.textContent,
  open: texts(q(p, ".wb-scr-01-cmd"), "span"), address: q(q(p, ".wb-scr-01-cmd"), "code").textContent, openName,
  crosses: qa(p, ".wb-scr-01-cross").length, side: qa(p, ".wb-scr-01-side").length, foot: qa(p, "footer").length, lanSteps: texts(p, "footer span"),
  lanFoot: q(p, ".wb-scr-01-frame").children.map((c) => c.attrs.class),
  noToken: !p.textContent.includes("Paste the token"),
};
phone.set({ ...LAN, codeValue: "K7M2QY", codeError: "Wrong code. 3 tries left.", label: "Dana's phone", sessionEnded: true });
const lanRefused = { text: q(phone.el, ".wb-scr-01-pair").textContent, label: phone.parts.sheet.name.control.value };

// the demo's frames
const drawn = frames({ backdrop: () => { throw new Error("the entry gate draws no world"); } });
const demo = Object.fromEntries(Object.entries(drawn).map(([id, f]) => [id, { caption: f.caption, cls: f.el.attrs.class, page: f.el.attrs["data-page"] }]));
console.log(JSON.stringify({ desk: deskOut, refused, dark, phone: phoneOut, lanRefused, heard, demo, words: WORDS }));
"""


@needs_node
def test_the_loopback_page_draws_board_s1_c(tmp_path):
    out = node(tmp_path, DRAW)
    d = out["desk"]
    assert d["cls"] == "wb-scr-01 is-desk" and d["page"] == "loopback" and d["frame"] is None, "the entry gate uses no frame"
    assert d["wordmark"] == "openhora" and d["meta"] == "local service · 127.0.0.1:8765"
    assert d["mode"] == "Colour mode: System" and "wb-icon-monitor" in d["modeIcon"]
    assert d["eyebrow"] == "01 · service token" and d["title"] == "Paste the openhora service token" and d["heading"] == ["heading", "1"]
    assert d["order"] == ["wb-scr-01-eyebrow", "wb-scr-01-title", "wb-scr-01-cmd", "wb-scr-01-form"], "eyebrow, title, step 1, step 2, as the board"
    assert d["cmdHead"] == ["1 · Run this in a terminal", "macOS"]
    assert d["code"] == "pbcopy < /Users/ada/.local/share/openhora/northwind-site/service.token" and d["copyName"] == "Copy the command"
    assert d["label"] == "2 · Paste the token" and d["fieldLabel"] == "Access token" and d["fieldType"] == "password"
    assert d["help"] == "It is kept in this browser tab until you close it, and sent only to this service." and d["go"] == "Continue"
    assert d["entry"] == ["field", "go"], "Continue stands beside the field"
    assert d["crosses"] == ["wb-scr-01-cross is-tl", "wb-scr-01-cross is-tr", "wb-scr-01-cross is-bl", "wb-scr-01-cross is-br"]
    assert d["owl"] == "160" and d["marks"] == [[True, ""], [True, ""]], "the mark in the bar and the owl at the right, both decorative"
    assert d["steps"] == ["01", "copy the command, run it in a terminal", "02", "paste the token here"]
    assert d["footInFrame"] == ["wb-scr-01-bar", "wb-scr-01-body", "wb-scr-01-foot"]
    assert not d["tokenShown"], "the token is never drawn"
    assert d["copied"][0] == d["code"] and d["copyDone"] == "Copied", "Copy puts the service's command on the clipboard and reads Copied"


@needs_node
def test_the_lan_page_draws_board_s1_p(tmp_path):
    out = node(tmp_path, DRAW)
    p = out["phone"]
    assert p["cls"] == "wb-scr-01 is-phone" and p["page"] == "lan"
    assert p["meta"] == "local service · 192.0.2.10:8443" and p["eyebrow"] == "01 · pair this phone"
    assert p["titlerow"] == ["P", "IMG"] and p["owl"] == "60", "the title with the owl beside it"
    assert p["title"] == "Pair this phone" and p["heading"] == ["heading", "1"], "the LAN page's title is its level-1 heading, as the loopback page's"
    assert p["order"] == ["wb-scr-01-eyebrow", "wb-scr-01-titlerow", "wb-scr-01-pair", "wb-scr-01-cmd"], "the eyebrow, the title, the pairing sheet, then Open on the phone, as the board"
    for words in ("Pair this phone", "Check code", "YX4 4K2", "Type the code only if this check code matches the one on the computer.", "Pair a phone only on a network you trust."):
        assert words in p["sheetText"], words
    assert p["labels"] == ["One-time code", "Label for this phone"] and p["button"] == "Pair this phone"
    assert p["open"] == ["Open on the phone"] and p["address"] == "192.0.2.10:8443/" and p["openName"] == "Copy the address"
    assert p["crosses"] == 0 and p["side"] == 0, "one column on the phone: no crosses, the owl beside the eyebrow"
    assert p["foot"] == 1 and p["lanFoot"] == ["wb-scr-01-bar", "wb-scr-01-body", "wb-scr-01-foot"], "the LAN page's foot, under the body (R1-7)"
    assert p["lanSteps"] == ["01", "compare the check code", "02", "type the one\u2011time code", "03", "open on the phone"]
    assert p["noToken"]


@needs_node
def test_the_controls_hand_what_was_typed_to_the_caller(tmp_path):
    out = node(tmp_path, DRAW)
    assert out["heard"] == [
        ["continue", "  pasted-token-value  "], ["continue", "  pasted-token-value  "], ["mode"], ["pair", "K7M2QX", "Dana's phone"],
    ], "Continue and Enter send the field as typed, the colour-mode button asks the caller, Pair this phone sends the code and the label"
    assert out["desk"]["copied"] == [out["desk"]["code"], "192.0.2.10:8443/"]


@needs_node
def test_the_refusals_the_blocks_carry(tmp_path):
    out = node(tmp_path, DRAW)
    assert out["refused"] == {"message": "That does not look like the token: it is one line of 32 or more characters, with no spaces.", "invalid": "true", "shown": False}
    assert out["dark"] == "Colour mode: Dark"
    assert "Wrong code. 3 tries left." in out["lanRefused"]["text"] and "This phone's session ended." in out["lanRefused"]["text"]
    assert out["lanRefused"]["label"] == "Dana's phone", "the typed label is kept"


@needs_node
def test_the_demo_draws_both_frames_with_the_boards_captions(tmp_path):
    out = node(tmp_path, DRAW)
    assert out["demo"] == {
        "s1-c": {"caption": "1440 px, default (the loopback page)", "cls": "wb-scr-01 is-desk", "page": "loopback"},
        "s1-p": {"caption": "390 px, default (the LAN page)", "cls": "wb-scr-01 is-phone", "page": "lan"},
    }


FOCUS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/entry_gate.js";
import { LOOPBACK, LAN } from "@DEMO@/screen-entry_gate.js";
const handlers = { copy: async () => true, later: () => {} };
const out = {};
// the first draw takes no focus: the screens page draws many frames at once
const desk = createScreen({ layout: "desk", handlers });
document.activeElement = null;
desk.set(LOOPBACK);
out.first = document.activeElement === null;
// Continue pressed, then the caller answers with the refusal: the focus goes to the new field
desk.parts.go.focus();
desk.set({ ...LOOPBACK, error: "That does not look like the token." });
out.refused = document.activeElement === desk.parts.field.control;
// the colour mode pressed: the bar is drawn again, the focus stays in the sheet, on the field
desk.el.querySelector(".wb-scr-01-mode").focus();
desk.set({ ...LOOPBACK, mode: "dark" });
out.mode = document.activeElement === desk.parts.field.control;
// Copy pressed, then a redraw: the command block is kept, with its Copy state and the focus
desk.parts.command.button.click();
await new Promise((r) => setTimeout(r, 0));
const command = desk.parts.command;
command.button.focus();
desk.set({ ...LOOPBACK, mode: "light" });
out.copy = { kept: desk.parts.command === command, label: command.button.attrs["aria-label"], focused: document.activeElement === command.button };
// a refusal drawn while the focus is elsewhere on the page still goes to the field (it answers a press)
document.activeElement = null;
desk.set({ ...LOOPBACK, error: "Refused again." });
out.refusedAgain = document.activeElement === desk.parts.field.control;
// the LAN page: a refused code focuses the code field
const phone = createScreen({ layout: "phone", handlers });
phone.set(LAN);
phone.parts.sheet.button.focus();
phone.set({ ...LAN, codeError: "Wrong code. 3 tries left." });
out.code = document.activeElement === phone.parts.sheet.code.control;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_redraw_keeps_the_focus_in_the_sheet(tmp_path):
    out = node(tmp_path, FOCUS)
    assert out["first"], "the first draw takes no focus"
    assert out["refused"], "a refused token puts the focus on the field, not on the body"
    assert out["mode"], "a colour-mode change keeps the focus in the sheet"
    assert out["copy"] == {"kept": True, "label": "Copied", "focused": True}, "the command and its Copy are kept across a redraw"
    assert out["refusedAgain"]
    assert out["code"], "a refused code puts the focus on the code field"


def test_the_screen_composes_the_blocks_and_copies_none():
    text = SCREEN.read_text(encoding="utf-8")
    for block in ('from "../blocks/forms.js"', 'from "../blocks/copy.js"', 'from "../blocks/pairing.js"'):
        assert block in text, block
    assert "wb-blk" not in text and "createScreen" in text and text.startswith("// @ts-check")


def section() -> str:
    text = CSS.read_text(encoding="utf-8")
    found = re.search(r"(?ms)^/\* --- SCREEN-01 Entry gate --- \*/\n(.*?)^/\* --- SCREEN-02 ", text)
    assert found, "the section of SCREEN-01"
    return found.group(1)


def test_the_section_is_one_line_rules_in_the_namespace_with_tokens_only():
    body = section()
    assert body.endswith("\n\n\n"), "the section ends with two blank lines"
    lines = [ln for ln in body.splitlines() if ln.strip()]
    assert len(lines) >= 20
    for line in lines:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-01" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(", line), f"a colour literal: {line!r}"
        assert ".wb-blk" not in line
    assert ".wb-scr-01-frame { box-sizing: border-box; display: grid; grid-template-rows: auto minmax(0, 1fr) auto; width: 1040px;" in body, "the sheet is 1040 px wide"
    assert ".wb-scr-01.is-phone .wb-scr-01-frame { width: 100%; border-inline: 0; }" in body
