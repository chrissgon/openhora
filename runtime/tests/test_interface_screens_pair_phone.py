"""Tests of SCREEN-22, the "Pair a phone" dialog (interface/js/screens/pair_phone.js, its demo module interface/demo/screen-pair_phone.js and its section
of interface/css/screens.css), against its boards s22-c and s22-p: the building's chrome in the frame, the dialog of the forms and dialogs block placed in
the overlay's dialog place with the pairing body (the code, its state and line, the check code, the two statements, the QR and the address, Close), the
toasts kept over the dim on the computer, the dim's hole over the inbox button, what Close, the cross and Escape do, the refusal when no code is made, and
the two frames the screens page draws. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_pair_phone.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

CSS = INTERFACE / "css" / "screens.css"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


SCREEN = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/pair_phone.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
import { CODE } from "@DEMO@/screen-pair_phone.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const closed = [];
const handlers = { pair: { onClose: () => closed.push("close") } };
const kids = (el) => Array.from(el.children).map((c) => c.attrs.class);
const texts = (el, sel) => Array.from(el.querySelectorAll(sel)).map((n) => n.textContent);

const desk = createScreen({ layout: "desk", backdrop, handlers, agentLook });
dressDesk(desk.frame);
desk.set({ code: { ...CODE, qr: [...CODE.qr] } });
const overlay = desk.frame.overlay;
const stage = overlay.children[0];
const dialog = desk.dialog;
const card = dialog.card;
const inboxButton = Array.from(desk.frame.top.el.querySelectorAll("button")).find((b) => (b.getAttribute("aria-label") || "").startsWith("Waiting for you"));
const above = desk.el.children[desk.el.children.length - 1];
const drawn = {
  root: desk.el.attrs.class, order: kids(desk.el), overlay: overlay.attrs.class, hidden: overlay.hidden,
  stage: kids(stage), holds: stage.children[1].children[0] === dialog.el, open: dialog.el.open || "open" in dialog.el.attrs,
  title: card.querySelector("h2").textContent, labelled: dialog.el.attrs["aria-labelledby"] === card.querySelector("h2").attrs.id,
  code: texts(card, ".wb-blk-code-big"), check: texts(card, ".wb-blk-code-mid"), badge: texts(card, ".pui-badge"),
  muted: texts(card, ".wb-blk-t-muted"), lines: texts(card, "li"), address: texts(card, ".wb-blk-pair-addr"),
  qr: card.querySelector("svg").attrs["aria-label"], qrBox: card.querySelector("svg").attrs.viewBox,
  buttons: Array.from(card.querySelectorAll("button")).map((b) => b.attrs["aria-label"] || b.textContent),
  toastsAbove: above.attrs.class, toastsKept: above.children[0] === desk.frame.toasts.el && desk.frame.toasts.el.textContent.includes("Bruno"),
  top: desk.frame.top.el.textContent.includes("Northwind site"), follow: desk.frame.follow.el.textContent.includes("Add the pricing page"),
  list: desk.frame.list.el.textContent.includes("Clara"), rail: desk.frame.rail.el.classList.contains("is-placed"), panel: desk.el.classList.contains("is-panel-open"),
  inbox: inboxButton ? inboxButton.attrs["aria-label"] : null,
  modal: dialog.el.attrs["aria-modal"] || null, focus: document.activeElement === dialog.safe, safe: dialog.safe.textContent,
};

// the hole over the inbox: measured in the frame's own pixels, the frame drawn at half its size
const box = (left, top, width, height) => () => ({ left, top, width, height, right: left + width, bottom: top + height });
desk.el.getBoundingClientRect = box(100, 50, 720, 450);
desk.el.offsetWidth = 1440;
inboxButton.getBoundingClientRect = box(100 + 648, 50 + 13, 18, 18);
const measured = desk.measure();
const hole = { ...desk.frame.overlay.children[0].children[0].style.props };

// Close at the foot, then the cross, then Escape: each takes the dialog away and tells the handler
card.querySelector(".wb-blk-actions button").click();
const afterClose = { overlay: overlay.attrs.class, hidden: overlay.hidden, kids: overlay.children.length, shown: desk.isShown(), closed: [...closed] };
document.activeElement = null;
desk.set({ code: { ...CODE, qr: [...CODE.qr] } });
const again = overlay.attrs.class;
const focusAgain = document.activeElement === dialog.safe;
dialog.close.click();
desk.set({ code: { ...CODE, qr: [...CODE.qr] } });
let prevented = false;
for (const fn of stage.children[1].listeners.keydown || []) fn({ key: "Escape", preventDefault() { prevented = true; } });
const afterEscape = { hidden: overlay.hidden, closed: [...closed] };

// the refusal, when no code is made: the service's sentence and its start line to copy
desk.set({ refusal: { sentence: "Phone access is off.", command: "openhora serve --project northwind-site --lan" } });
const refusal = { alert: texts(card, "[role]").filter(Boolean), command: card.textContent.includes("openhora serve --project northwind-site --lan"), code: texts(card, ".wb-blk-code-big") };

const phone = createScreen({ layout: "phone", backdrop, handlers, agentLook });
dressPhone(phone.frame, { toasts: { ...CHROME.toasts, items: [] } });
phone.set({ code: { ...CODE, qr: [...CODE.qr] } });
const pcard = phone.dialog.card;
const phoneDrawn = {
  root: phone.el.attrs.class, order: kids(phone.el), overlay: phone.frame.overlay.attrs.class, title: pcard.querySelector("h2").textContent,
  code: texts(pcard, ".wb-blk-code-big"), check: texts(pcard, ".wb-blk-code-mid"), lines: texts(pcard, "li"),
  world: phone.frame.shell.el.querySelector(".ground").attrs.class, follow: phone.frame.follow.el.textContent.includes("Add the pricing page"),
  row: phone.frame.rail.rail.classList.contains("is-row"), toasts: phone.frame.toasts.el.textContent.includes("Bruno"),
  inbox: phone.frame.shell.bar.buttons.inbox.attrs["aria-label"],
};
phone.el.getBoundingClientRect = box(0, 0, 390, 760);
phone.el.offsetWidth = 390;
phone.frame.shell.bar.buttons.inbox.getBoundingClientRect = box(339, 16, 36, 36);
phone.measure();
const phoneHole = { ...phone.frame.overlay.children[0].children[0].style.props };
console.log(JSON.stringify({ drawn, measured, hole, afterClose, again, focusAgain, afterEscape, refusal, phoneDrawn, phoneHole }));
"""


@needs_node
def test_the_computer_frame_draws_the_dialog_over_the_chrome_as_the_board_does(tmp_path):
    out = node(tmp_path, SCREEN)
    d = out["drawn"]
    assert d["root"].split()[:1] == ["wb-scr-desk"] and "wb-scr-22-root" in d["root"] and "wb-scr-22-desk" in d["root"]
    assert d["order"][:4] == ["wb-scr-world", "wb-scr-top", "wb-scr-follow", "wb-scr-list"] and d["order"][-2:] == ["wb-scr-overlay is-dialog", "wb-scr-22-above"]
    assert d["top"] and d["follow"] and d["list"] and d["rail"] and not d["panel"], "the building's chrome as s3-c draws it, the feed closed"
    assert d["overlay"] == "wb-scr-overlay is-dialog" and not d["hidden"]
    assert d["stage"] == ["wb-scr-22-dim", "wb-scr-22-dialog"] and d["holds"] and d["open"], "the dim, then the dialog block's element, shown"
    assert d["title"] == "Pair a phone" and d["labelled"]
    assert d["code"] == ["K7M2QX"] and d["check"] == ["YX4 4K2"] and d["badge"] == ["live"]
    assert d["muted"] == ["One-time code", "expires in 4 min", "Check code"], "the board's labels in its order"
    assert d["lines"] == ["Type this code on the phone only if the phone shows the same check code.", "Pair a phone only on a network you trust."]
    assert d["address"] == ["192.0.2.10:8443"] and d["qr"] == "QR code holding the address under it" and d["qrBox"] == "0 0 25 25"
    assert d["buttons"] == ["Close", "Close"], "the cross in the head and Close at the foot, nothing that acts"
    assert d["toastsAbove"] == "wb-scr-22-above" and d["toastsKept"], "the toasts stand over the dim (is-above-dim on the board)"
    assert d["inbox"] == "Waiting for you, 4 decisions"
    assert d["modal"] == "true", "named modal, as the board marks it"
    assert d["focus"] and d["safe"] == "Close", "the focus is on Close, the safe action, never on the head's cross"


@needs_node
def test_the_dim_leaves_the_inbox_open_measured_in_the_frames_pixels(tmp_path):
    out = node(tmp_path, SCREEN)
    assert out["measured"] is True
    assert out["hole"] == {"--wb-x": "1296px", "--wb-y": "26px"}, "the board's hole on s22-c"
    assert out["phoneHole"] == {"--wb-x": "339px", "--wb-y": "16px"}, "the board's hole on s22-p"


@needs_node
def test_close_the_cross_and_escape_take_the_dialog_away_and_tell_the_handler(tmp_path):
    out = node(tmp_path, SCREEN)
    assert out["afterClose"] == {"overlay": "wb-scr-overlay", "hidden": True, "kids": 0, "shown": False, "closed": ["close"]}
    assert out["again"] == "wb-scr-overlay is-dialog" and out["focusAgain"], "set draws the dialog again, the focus on Close"
    assert out["afterEscape"] == {"hidden": True, "closed": ["close", "close", "close"]}


@needs_node
def test_with_no_code_the_dialog_shows_the_services_refusal(tmp_path):
    out = node(tmp_path, SCREEN)
    assert out["refusal"]["code"] == [] and out["refusal"]["command"]
    assert any("Phone access is off." in t for t in out["refusal"]["alert"])


@needs_node
def test_the_phone_frame_draws_the_dialog_over_the_phone_shell(tmp_path):
    p = node(tmp_path, SCREEN)["phoneDrawn"]
    assert p["root"].split()[0] == "wb-scr-phone" and "wb-scr-22-phone" in p["root"]
    assert p["order"][-1] == "wb-scr-overlay is-dialog" and "wb-scr-22-above" not in p["order"]
    assert p["title"] == "Pair a phone" and p["code"] == ["K7M2QX"] and p["check"] == ["YX4 4K2"] and len(p["lines"]) == 2
    assert p["world"] == "ground is-phone" and p["follow"] and p["row"] and not p["toasts"], "the phone's board draws no toast stack"
    assert p["inbox"] == "Waiting for you, 4 decisions"


FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-pair_phone.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
console.log(JSON.stringify(Object.fromEntries(Object.entries(drawn).map(([id, f]) => [id, {
  caption: f.caption, cls: f.el.attrs.class, code: f.el.textContent.includes("K7M2QX"), title: f.el.textContent.includes("Pair a phone"),
  ground: f.el.querySelector(".ground") ? f.el.querySelector(".ground").attrs.class : null,
}]))));
"""


@needs_node
def test_the_demo_draws_both_frames_of_the_board_with_its_captions(tmp_path):
    out = node(tmp_path, FRAMES)
    assert list(out) == ["s22-c", "s22-p"]
    assert out["s22-c"]["caption"] == "1440 px, default (a live code)" and out["s22-p"]["caption"] == "390 px, default (a narrow computer window)"
    assert out["s22-c"]["cls"].startswith("wb-scr-desk") and out["s22-p"]["cls"].startswith("wb-scr-phone")
    assert all(f["code"] and f["title"] for f in out.values())
    assert out["s22-c"]["ground"] == "ground is-desk" and out["s22-p"]["ground"] == "ground is-phone"


def section() -> str:
    text = CSS.read_text(encoding="utf-8")
    return re.search(r"(?ms)^/\* --- SCREEN-22 Pair a phone dialog --- \*/\n(.*?)^/\* --- SCREEN-23", text).group(1)


def test_the_stylesheet_section_is_one_line_rules_in_the_screens_namespace_with_tokens_only():
    body = section()
    rules = [ln for ln in body.splitlines() if ln.strip()]
    assert body.endswith("\n\n\n") and len(rules) >= 5
    for line in rules:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), line
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-22-" in selector, selector
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line
    assert "clip-path: polygon(evenodd" in body and "var(--wb-x) var(--wb-y)" in body and "calc(var(--wb-x) + var(--wb-control-h))" in body, "the dim's hole is cut at the measured corner, the size of the inbox button"
    assert re.search(r"\.wb-scr-22-above \{[^}]*z-index: 8", body), "the toasts stand over the dialog's overlay (z-index 7)"


def test_the_screen_module_composes_the_blocks_and_copies_none():
    text = (INTERFACE / "js" / "screens" / "pair_phone.js").read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert 'from "../blocks/dialog.js"' in text and 'from "../blocks/pairing.js"' in text and 'from "./frame.js"' in text
    assert "wb-blk" not in text and "fetch(" not in text


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-3) ------------------------------------------

HOSTED = r"""
import "@FAKE@";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/pair_phone.js";
import { CODE } from "@DEMO@/screen-pair_phone.js";
import { dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const nested = (frame) => frame.el.querySelectorAll(".wb-scr-desk").length + frame.el.querySelectorAll(".wb-scr-phone").length;
const out = {};
for (const layout of ["desk", "phone"]) {
  const calls = [];
  const frame = layout === "desk" ? dressDesk(createDesktopFrame({ backdrop, agentLook })) : dressPhone(createPhoneFrame({ backdrop, agentLook }));
  const before = { cls: frame.el.attrs.class, kids: frame.el.children.length };
  const s = createScreen({ frame, handlers: { pair: { onClose: () => calls.push("close") } } });
  const idle = frame.el.attrs.class === before.cls;
  s.set({ code: { ...CODE, qr: [...CODE.qr] } });
  const stage = frame.overlay.children[0];
  const placed = { place: frame.overlay.attrs.class, holds: Boolean(stage) && stage.contains(s.dialog.el), cls: frame.el.attrs.class,
    toastsStay: layout === "desk" ? frame.toasts.el.parent === frame.el : null };
  // another screen of the host takes the overlay: taking the dialog away leaves it there, and takes the screen's classes away
  const other = document.createElement("section");
  frame.setOverlay(other, "dialog");
  s.set(null);
  const kept = { other: frame.overlay.children[0] === other, cls: frame.el.attrs.class === before.cls, calls: calls.slice() };
  frame.setOverlay(null);
  // shown again, then closed by the person: the caller hears it once, and the frame is as it was
  s.set({ code: { ...CODE, qr: [...CODE.qr] } });
  const again = frame.overlay.children[0] === stage;
  s.dialog.close.click();
  out[layout] = { same: s.frame === frame && s.el === frame.el, nested: nested(frame), idle, placed, kept, again, calls, empty: frame.overlay.hidden,
    restored: frame.el.attrs.class === before.cls && frame.el.children.length === before.kids, shown: s.isShown() };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_given_a_frame_the_dialog_stands_in_its_overlay_and_leaves_the_frame_as_it_was(tmp_path):
    out = node(tmp_path, HOSTED)
    for layout in ("desk", "phone"):
        o = out[layout]
        assert o["same"] and o["nested"] == 0 and o["idle"], f"{layout}: given a frame, the screen builds none and marks nothing before it is shown"
        assert o["placed"]["place"] == "wb-scr-overlay is-dialog" and o["placed"]["holds"], f"{layout}: the dialog stands in the host's overlay"
        assert o["kept"] == {"other": True, "cls": True, "calls": []}, f"{layout}: set(null) leaves another screen's content and tells nothing"
        assert o["again"] and o["calls"] == ["close"] and o["empty"] and o["restored"] and o["shown"] is False, f"{layout}: closed by the person, told once"
    desk, phone = out["desk"]["placed"], out["phone"]["placed"]
    assert desk["cls"].split()[-3:] == ["wb-scr-22-root", "wb-scr-22-desk", "wb-scr-22-lift"], "on a computer the host's toasts are lifted over the dim"
    assert desk["toastsStay"] is True, "the host's toasts are not moved out of its frame"
    assert phone["cls"].split()[-2:] == ["wb-scr-22-root", "wb-scr-22-phone"]


def test_the_hosts_toasts_are_lifted_over_the_dim_in_place():
    text = CSS.read_text(encoding="utf-8")
    assert '.wb-scr-22-lift > [aria-label="Decisions waiting"] { z-index: 8; }' in text, "above the dialog place (z-index 7) of the frame's overlay"
    assert ".wb-scr-overlay.is-dialog { z-index: 7;" in text
