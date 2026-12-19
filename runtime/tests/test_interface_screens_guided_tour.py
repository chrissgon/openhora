"""Tests of SCREEN-25 Guided tour (interface/js/screens/guided_tour.js and its demo, interface/demo/screen-guided_tour.js): the building view's chrome
composed by the frames with the tour over it, the owl's bubble (UB-13) at step 2 of 5 under a spotlight on the inbox icon, on a computer (s25-c) and on
the phone (s25-p); Back, Next, Finish and Close calling the handlers; the tour ended with no step; and the screen's section of css/screens.css.
Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_guided_tour.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

CSS = INTERFACE / "css" / "screens.css"
STEP_TEXT = "Everything that waits for you is counted here."


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


FRAMES = r"""
import "@FAKE@";
import { frames, STEP } from "@DEMO@/screen-guided_tour.js";
// the fake document splits a selector at its spaces, so a label with spaces is matched by filtering
const labelled = (root, selector, label) => Array.from(root.querySelectorAll(selector)).filter((n) => n.attrs["aria-label"] === label);
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const read = (id) => {
  const el = drawn[id].el;
  const overlay = el.querySelector(".wb-scr-overlay");
  const spot = overlay.children[0];
  const lit = spot.children[0];
  const bubble = lit.querySelector('[role="dialog"]');
  const buttons = bubble.querySelectorAll("button");
  return {
    caption: drawn[id].caption, cls: el.attrs.class, overlay: overlay.attrs.class, hidden: overlay.hidden, spot: spot.attrs.class,
    lit: [lit.children[0].attrs.class, lit.children[1].attrs.class, lit.children[2] === bubble],
    bubble: bubble.attrs.class, label: bubble.attrs["aria-label"], owl: bubble.querySelector('[role="img"]').attrs["aria-label"],
    text: bubble.querySelector("p").textContent, textCls: bubble.querySelector("p").attrs.class,
    buttons: Array.from(buttons).map((b) => [b.attrs["aria-label"] || b.textContent, "disabled" in b.attrs]),
    count: bubble.textContent.includes("2 of 5"),
    inbox: labelled(el, "button", "Waiting for you, 4 decisions").length,
    ground: el.querySelectorAll(".ground").length,
    toasts: labelled(el, "[role=region]", "Decisions waiting").map((t) => t.children.length),
    words: ["Northwind site", "Add the pricing page", "2 of 5 steps done", "now in Engineering", "Ada", "Bruno", "Clara"].filter((w) => !el.textContent.includes(w)),
  };
};
console.log(JSON.stringify({ ids: Object.keys(drawn), desk: read("s25-c"), phone: read("s25-p"), step: STEP }));
"""


@needs_node
def test_the_demo_draws_both_frames_of_the_board(tmp_path):
    out = node(tmp_path, FRAMES)
    assert out["ids"] == ["s25-c", "s25-p"], "SCREEN-25 registers no view and no holiday frame"
    assert out["step"] == {"step": 2, "count": 5, "text": STEP_TEXT, "target": "inbox"}
    for key, caption in (("desk", "1440 px, step 2 of 5"), ("phone", "390 px, step 2 of 5")):
        f = out[key]
        assert f["caption"] == caption
        assert "wb-scr-25-on" in f["cls"].split(), "the tour raises the overlay over the bars"
        assert f["overlay"] == "wb-scr-overlay is-free" and f["hidden"] is False, "the spotlight and the bubble stand in the overlay, placed by the screen"
        assert f["lit"] == ["wb-scr-25-hole", "wb-blk-tour-ring", True], "the block's spotlight round the screen's box over the icon, the bubble added to it"
        assert f["label"] == "Tour, step 2 of 5" and f["owl"] == "Reception, idle" and f["text"] == STEP_TEXT and f["count"]
        assert f["buttons"] == [["Close", False], ["Back", False], ["Next", False]], "Close, Back and Next, none disabled at step 2"
        assert f["inbox"] == 1, "the lit element is the real inbox icon with its count of four, never a copy"
        assert f["ground"] == 1, "the world is the backdrop the page passes"
        assert f["words"] == [], "the chrome is the building view's"
    assert out["desk"]["spot"] == "wb-scr-25-spot is-desk" and out["phone"]["spot"] == "wb-scr-25-spot is-phone"
    assert out["desk"]["bubble"] == "wb-blk pui-card wb-blk-tour-bubble is-below is-end", "on a computer the bubble hangs under the icon from its right end"
    assert out["phone"]["bubble"] == "wb-blk pui-card wb-blk-tour-bubble wb-scr-25-pb is-below is-phone", "on the phone it takes the column's width"
    assert "is-focus" in out["desk"]["textCls"] and "is-focus" not in out["phone"]["textCls"], "s25-c draws the focus on the text; s25-p does not"
    assert out["desk"]["toasts"] == [1] and out["phone"]["toasts"] == [0], "one decision toast on the computer, none on the phone, as the boards draw"


STEPS = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/guided_tour.js";
import { CHROME, agentLook } from "@DEMO@/screens-data.js";
// the fake document splits a selector at its spaces, so a label with spaces is matched by filtering
const labelled = (root, selector, label) => Array.from(root.querySelectorAll(selector)).filter((n) => n.attrs["aria-label"] === label);
const backdrop = () => document.createElement("div");
const calls = [];
const tour = { onBack: () => calls.push("back"), onNext: () => calls.push("next"), onFinish: () => calls.push("finish"), onClose: () => calls.push("close") };
const screen = createScreen({ layout: "desk", backdrop, agentLook, handlers: { tour } });
const bubble = () => screen.tour.el;
const view = () => ({ label: bubble().attrs["aria-label"], next: screen.tour.parts.next.textContent, back: "disabled" in screen.tour.parts.back.attrs,
  count: screen.tour.parts.count.textContent, text: screen.tour.parts.text.textContent, focus: document.activeElement === screen.tour.parts.text,
  overlay: screen.frame.overlay.attrs.class, on: screen.el.classList.contains("wb-scr-25-on") });
screen.set({ ...CHROME, tour: { step: 1, count: 5, text: "Every agent of the project is here.", target: "inbox" } });
const first = view();
screen.tour.parts.next.click();
screen.set({ ...CHROME, tour: { step: 2, count: 5, text: "Everything that waits for you is counted here.", target: "inbox" } });
const second = view();
screen.tour.parts.back.click();
screen.tour.parts.close.click();
screen.tour.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", preventDefault() {}, stopPropagation() {} }));
screen.set({ ...CHROME, tour: { step: 5, count: 5, text: "Ada works here.", target: "inbox" } });
const last = view();
screen.tour.parts.next.click();
screen.set({ ...CHROME, tour: null });
const ended = { overlay: screen.frame.overlay.attrs.class, hidden: screen.frame.overlay.hidden, kids: screen.frame.overlay.children.length,
  on: screen.el.classList.contains("wb-scr-25-on"), inbox: labelled(screen.el, "button", "Waiting for you, 4 decisions").length };
const phone = createScreen({ layout: "phone", backdrop, agentLook });
phone.set({ ...CHROME, tour: null });
const bare = { overlay: phone.frame.overlay.hidden, shell: "shell" in phone.frame, el: phone.el === phone.frame.el };
console.log(JSON.stringify({ first, second, last, ended, calls, bare, frameIsEl: screen.el === screen.frame.el }));
"""


@needs_node
def test_the_bubble_calls_the_handlers_and_the_tour_ends_with_no_step(tmp_path):
    out = node(tmp_path, STEPS)
    assert out["first"] == {"label": "Tour, step 1 of 5", "next": "Next", "back": True, "count": "1 of 5", "text": "Every agent of the project is here.",
                            "focus": True, "overlay": "wb-scr-overlay is-free", "on": True}, "the first step: Back disabled, focus on the text"
    assert out["second"]["label"] == "Tour, step 2 of 5" and out["second"]["back"] is False and out["second"]["focus"] is True
    assert out["last"]["next"] == "Finish" and out["last"]["count"] == "5 of 5", "Next reads Finish on the last step"
    assert out["calls"] == ["next", "back", "close", "close", "finish"], "Next, Back, Close, Escape and Finish each call the caller's handler"
    assert out["ended"] == {"overlay": "wb-scr-overlay", "hidden": True, "kids": 0, "on": False, "inbox": 1}, "with no step the tour is gone, the chrome stays"
    assert out["bare"] == {"overlay": True, "shell": True, "el": True}
    assert out["frameIsEl"] is True


KEPT = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/guided_tour.js";
import { CHROME, agentLook } from "@DEMO@/screens-data.js";
const backdrop = () => document.createElement("div");
const STEP = { step: 2, count: 5, text: "Everything that waits for you is counted here.", target: "inbox" };
const out = {};
for (const layout of ["desk", "phone"]) {
  const screen = createScreen({ layout, backdrop, agentLook });
  screen.set({ ...CHROME, tour: STEP });
  const spot = screen.frame.overlay.children[0];
  const placed = spot.dropped || 0;
  screen.tour.parts.next.focus();
  // the chrome changes under the same step: a toast leaves, the inbox count moves
  screen.set({ ...CHROME, toasts: { ...CHROME.toasts, items: [] }, tour: STEP });
  screen.set({ ...CHROME, tour: { ...STEP } });
  const same = { dropped: (spot.dropped || 0) - placed, next: document.activeElement === screen.tour.parts.next, kept: screen.frame.overlay.children[0] === spot };
  // the next step keeps the spot in place too, and moves the focus onto the text
  screen.set({ ...CHROME, tour: { ...STEP, step: 3, text: "Your agents stand here." } });
  const next = { dropped: (spot.dropped || 0) - placed, text: document.activeElement === screen.tour.parts.text, hidden: screen.frame.overlay.hidden };
  // a tour that ends and starts again puts the spot back
  screen.set({ ...CHROME, tour: null });
  screen.set({ ...CHROME, tour: STEP });
  const again = { kept: screen.frame.overlay.children[0] === spot, hidden: screen.frame.overlay.hidden, overlay: screen.frame.overlay.attrs.class };
  out[layout] = { same, next, again };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_set_under_the_same_step_keeps_the_spot_in_the_page_and_the_focus_on_its_button(tmp_path):
    out = node(tmp_path, KEPT)
    for layout in ("desk", "phone"):
        f = out[layout]
        assert f["same"] == {"dropped": 0, "next": True, "kept": True}, f"{layout}: the spot is never taken out and put back, so Next keeps the focus"
        assert f["next"] == {"dropped": 0, "text": True, "hidden": False}, f"{layout}: the next step changes the bubble in place and focuses its text"
        assert f["again"] == {"kept": True, "hidden": False, "overlay": "wb-scr-overlay is-free"}, f"{layout}: a new tour places the spot again"


# --- the stylesheet ---------------------------------------------------------------------------------------------------------------


def section() -> str:
    text = CSS.read_text(encoding="utf-8")
    start = text.index("/* --- SCREEN-25 Guided tour --- */\n")
    end = text.index("/* --- SCREEN-26 ", start)
    return text[start:end]


def test_the_section_is_present_one_line_rules_in_its_namespace_with_tokens_only():
    body = section()
    assert body.endswith("\n\n\n"), "the section keeps the two blank lines that end it"
    lines = [ln for ln in body.splitlines()[1:] if ln.strip()]
    assert len(lines) >= 5
    for line in lines:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), f"one rule per line: {line!r}"
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-25-" in selector, f"{selector.strip()!r} is not in the screen's namespace"
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\bwb-blk", line), f"a colour literal or a block class: {line!r}"


def test_the_spotlight_stands_on_the_inbox_icon_and_dims_everything_but_the_toasts():
    body = section()
    assert ".wb-scr-25-on > .wb-scr-overlay { z-index: 6; }" in body, "over the top bar (5), under a dialog (7)"
    assert '.wb-scr-25-on > [aria-label="Decisions waiting"] { z-index: 7; }' in body, "the toasts stay above the dimming"
    assert "right: calc(var(--wb-edge) + 10px + 2 * var(--wb-control-h) + 8px)" in body, "left of settings and help (their shared border and the bar's own cancel out), past the bar's gap"
    assert ".wb-scr-25-hole { display: block; width: var(--wb-control-h); height: var(--wb-control-h); }" in body, "the box is the icon's size"
    assert ".wb-scr-25-spot .is-focus { outline: 2px solid var(--pui-theme); outline-offset: 2px; }" in body, \
        "the still focus ring s25-c draws on the bubble's text, which the screens page shows (the gallery's own rule is scoped to its cells)"


# --- hosted in the live page's frame (decision D-2 of the interface plan, package H-3) ------------------------------------------

HOSTED = r"""
import "@FAKE@";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import { createScreen } from "@JS@/screens/guided_tour.js";
import { STEP } from "@DEMO@/screen-guided_tour.js";
import { dressDesk, dressPhone, agentLook } from "@DEMO@/screens-data.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const nested = (frame) => frame.el.querySelectorAll(".wb-scr-desk").length + frame.el.querySelectorAll(".wb-scr-phone").length;
const out = {};
for (const layout of ["desk", "phone"]) {
  const calls = [];
  const frame = layout === "desk" ? dressDesk(createDesktopFrame({ backdrop, agentLook })) : dressPhone(createPhoneFrame({ backdrop, agentLook }));
  const before = frame.el.attrs.class;
  const s = createScreen({ frame, handlers: { tour: { onClose: () => calls.push("close") } } });
  s.set({ tour: STEP });
  const spot = frame.overlay.children[0];
  const placed = { spot: spot ? spot.attrs.class : null, place: frame.overlay.attrs.class, bubble: Boolean(spot) && spot.contains(s.tour.el),
    on: frame.el.classList.contains("wb-scr-25-on") };
  // another screen of the host takes the overlay: ending the tour leaves it there, and takes the tour's class away
  const other = document.createElement("section");
  frame.setOverlay(other, "dialog");
  s.set({ tour: null });
  const kept = { other: frame.overlay.children[0] === other, on: frame.el.classList.contains("wb-scr-25-on") };
  frame.setOverlay(null);
  s.set({ tour: STEP });
  const again = frame.overlay.children[0] === spot;
  s.set({ tour: null });
  out[layout] = { same: s.frame === frame && s.el === frame.el, nested: nested(frame), placed, kept, again, empty: frame.overlay.hidden,
    restored: frame.el.attrs.class === before, calls };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_given_a_frame_the_tour_stands_in_its_overlay_and_ends_without_taking_another_screens(tmp_path):
    out = node(tmp_path, HOSTED)
    for layout, spot in (("desk", "wb-scr-25-spot is-desk"), ("phone", "wb-scr-25-spot is-phone")):
        o = out[layout]
        assert o["same"] and o["nested"] == 0, f"{layout}: given a frame, the screen builds none and returns the frame it was given"
        assert o["placed"] == {"spot": spot, "place": "wb-scr-overlay is-free", "bubble": True, "on": True}, f"{layout}: the spot and bubble in the overlay"
        assert o["kept"] == {"other": True, "on": False}, f"{layout}: ending the tour leaves another screen's content in the overlay"
        assert o["again"] and o["empty"] and o["restored"] and o["calls"] == [], f"{layout}: started again it stands there again; ended, the frame is as it was"
