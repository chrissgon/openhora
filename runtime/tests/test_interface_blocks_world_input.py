"""Tests of the camera's input (interface/js/blocks/world-input.js, WP-7, ported from Habblaud's client/src/world/input.ts, commit faa1a01): the cases of
`input.test.ts` (the keys on a radio, a plain button and the world; `modalOpen`), the key map (`keyAction`), and `attachInput`: a drag, a pinch, a double tap,
the wheel, the trackpad pinch, the mouse double-click, the classes that stand for the source's inline style, a keyboard click and `ignore`.
Offline: Node, a fake element and a fake clock.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_world_input.py
"""
from __future__ import annotations

from interface_kit import needs_node, run_lobby_node as run_node

KEYS = r"""
import { keyAction } from "@JS@/blocks/world-input.js";
const out = {};
const radio = { tagName: "BUTTON", isContentEditable: false, getAttribute: (n) => (n === "role" ? "radio" : null) };
const button = { tagName: "BUTTON", isContentEditable: false, getAttribute: () => null };
const body = { tagName: "BODY", isContentEditable: false };
const k = (key, target = body, extra = {}) => keyAction({ key, defaultPrevented: false, ctrlKey: false, metaKey: false, altKey: false, ...extra }, target);
out.radio = k("ArrowRight", radio);
out.button = k("ArrowRight", button);
out.body = k("ArrowRight", body);
out.wasd = ["w", "a", "s", "d", "W", "A", "S", "D"].map((key) => k(key));
out.arrows = ["ArrowUp", "ArrowLeft", "ArrowDown", "ArrowRight"].map((key) => k(key));
out.zoom = ["+", "=", "-", "_"].map((key) => k(key));
out.zero = k("0");
out.other = [k("x"), k("Enter"), k("f")];
out.field = [k("a", { tagName: "INPUT" }), k("a", { tagName: "TEXTAREA" }), k("a", { tagName: "SELECT" }), k("a", { tagName: "DIV", isContentEditable: true })];
out.ctrl = [k("+", body, { ctrlKey: true }), k("+", body, { metaKey: true }), k("+", body, { altKey: true }), k("+", body, { defaultPrevented: true })];
out.tab = k("ArrowRight", { tagName: "BUTTON", getAttribute: (n) => (n === "role" ? "tab" : null) });
const grouped = { tagName: "BUTTON", getAttribute: () => null, closest: (sel) => (sel.includes('[role="toolbar"]') ? {} : null) };
out.grouped = k("ArrowRight", grouped);
out.plainClosest = k("ArrowRight", { tagName: "BUTTON", getAttribute: () => null, closest: () => null });
console.log(JSON.stringify(out));
"""

MODAL = r"""
import { modalOpen } from "@JS@/blocks/world-input.js";
// a minimal document: the elements and the two queries modalOpen makes (the fake one would match every node for :popover-open)
function install(els) {
  const prev = globalThis.document;
  const matches = (sel, e) => {
    if (sel === "dialog[open]") return e.tag === "dialog" && Boolean(e.open);
    if (sel === ':not(dialog)[aria-modal="true"]:not([hidden])') return e.tag !== "dialog" && Boolean(e.ariaModal) && !e.hidden;
    throw new Error("an unexpected selector in the test: " + sel);
  };
  globalThis.document = {
    querySelectorAll: (sel) => els.filter((e) => sel.split(", ").some((s) => matches(s, e))),
    querySelector: (sel) => { if (sel === ":popover-open") return null; throw new Error("an unexpected selector in the test: " + sel); },
  };
  return () => { globalThis.document = prev; };
}
const run = (els) => { const restore = install(els); try { return modalOpen(null); } finally { restore(); } };
const out = {
  closedDialog: run([{ tag: "dialog", open: false, ariaModal: true }]),
  openDialog: run([{ tag: "dialog", open: true }]),
  ariaModalDiv: run([{ tag: "div", ariaModal: true }]),
  hiddenDiv: run([{ tag: "div", ariaModal: true, hidden: true }]),
  detached: run([{ tag: "div", ariaModal: true, isConnected: false }]),
  nothing: run([]),
  inside: modalOpen({ closest: (sel) => ({}) }),
  noDocument: modalOpen(null),
};
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_input_port_passes_the_cases_of_its_source(tmp_path):
    o = run_node(tmp_path, KEYS)
    assert o["radio"] is None, "ArrowRight with the focus on a radio does not move the camera (the speed group's arrow is the control's)"
    assert o["button"] == {"pan": [-90, 0]}, "with a plain button focused, the arrows are still the camera's"
    assert o["body"] == {"pan": [-90, 0]}, "with the focus on the world, the arrow moves the camera"
    # ours, added
    assert o["wasd"] == [{"pan": [0, 90]}, {"pan": [90, 0]}, {"pan": [0, -90]}, {"pan": [-90, 0]}] * 2, "W, A, S and D pan like the arrows"
    assert o["arrows"] == [{"pan": [0, 90]}, {"pan": [90, 0]}, {"pan": [0, -90]}, {"pan": [-90, 0]}]
    assert o["zoom"] == [{"zoom": 1}, {"zoom": 1}, {"zoom": -1}, {"zoom": -1}], "+ and = zoom in, - and _ zoom out"
    assert o["zero"] == {"overview": True}
    assert o["other"] == [None, None, None], "F is the mount's, not the map's"
    assert o["field"] == [None] * 4, "a field keeps its keys"
    assert o["ctrl"] == [None] * 4, "Control, Meta, Alt or an event already handled leave the key to the browser"
    assert o["tab"] is None, "a tab's arrows are the tab list's"
    assert o["grouped"] is None, "a button inside a tool bar, a menu, a list box, a tab list or a grid keeps the arrows"
    assert o["plainClosest"] == {"pan": [-90, 0]}
    m = run_node(tmp_path, MODAL)
    assert m["closedDialog"] is False, "a closed <dialog> (even with aria-modal) does not block the keyboard"
    assert m["openDialog"] is True and m["ariaModalDiv"] is True, "an open <dialog>, or another element with aria-modal, blocks"
    assert m["hiddenDiv"] is False and m["detached"] is False, "a hidden or a detached aria-modal node is no modal (review minor 12)"
    assert m["nothing"] is False and m["inside"] is True and m["noDocument"] is False


ATTACH = r"""
import { attachInput } from "@JS@/blocks/world-input.js";
let T = 0;
function rig(over = {}) {
  const listeners = {};
  const classes = new Set();
  const el = {
    style: {}, classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c), contains: (c) => classes.has(c) },
    addEventListener: (t, fn) => { (listeners[t] ||= []).push(fn); }, removeEventListener: (t, fn) => { listeners[t] = (listeners[t] || []).filter((f) => f !== fn); },
    getBoundingClientRect: () => ({ left: 0, top: 0 }), capture: 0, setPointerCapture() { el.capture += 1; },
  };
  const rec = { pan: [], zoomAt: [], settle: [], settleAt: [], interact: 0, click: [], dbl: [], step: [], hover: 0 };
  const camera = { zoom: 2, panBy: (dx, dy) => rec.pan.push([dx, dy]), zoomAt: (...a) => rec.zoomAt.push(a), settle: (n) => rec.settle.push(n), settleAt: (t) => rec.settleAt.push(t) };
  const h = {
    pick: (e, at) => ({ type: "agent", id: "ada", at }), click: (hit, at) => rec.click.push([hit && hit.id, at]), doubleClick: (hit) => rec.dbl.push(hit && hit.id),
    hover: () => { rec.hover += 1; }, interact: () => { rec.interact += 1; }, overview: () => {}, zoomStep: (s, x, y) => rec.step.push([s, x, y]),
    ignore: () => false, ...over,
  };
  const detach = attachInput(el, camera, h, { now: () => T });
  const fire = (type, e = {}) => { const ev = { target: el, defaultPrevented: false, prevented: 0, stopped: 0, preventDefault() { this.prevented += 1; }, stopPropagation() { this.stopped += 1; }, ...e }; for (const fn of [...(listeners[type] || [])]) fn(ev); return ev; };
  const ptr = (type, id, x, y, pointerType = "mouse") => fire(type, { pointerId: id, clientX: x, clientY: y, pointerType, button: 0 });
  return { el, rec, fire, ptr, detach, classes, listeners };
}
const out = {};
{ // a drag
  const r = rig();
  r.ptr("pointerdown", 1, 100, 100);
  r.ptr("pointermove", 1, 105, 100);
  const small = { interact: r.rec.interact, capture: r.el.capture, pan: r.rec.pan.length };
  r.ptr("pointermove", 1, 120, 100);
  out.drag = { small, interact: r.rec.interact, capture: r.el.capture, pan: r.rec.pan, dragging: r.classes.has("is-dragging") };
  r.ptr("pointerup", 1, 120, 100);
  out.dragUp = { clicks: r.rec.click.length, dragging: r.classes.has("is-dragging") };
  const c1 = r.fire("click", { detail: 1 });
  const c2 = r.fire("click", { detail: 1 });
  out.swallow = { first: [c1.stopped, c1.prevented], second: [c2.stopped, c2.prevented] };
  out.style = Object.keys(r.el.style);
  out.classes = [...r.classes];
}
{ // a pinch
  const r = rig();
  r.ptr("pointerdown", 1, 100, 100, "touch");
  r.ptr("pointerdown", 2, 200, 100, "touch");
  const afterSecond = r.rec.interact;
  r.ptr("pointermove", 2, 250, 100, "touch");
  out.pinch = { afterSecond, pan: r.rec.pan, zoomAt: r.rec.zoomAt, interact: r.rec.interact };
  r.ptr("pointerup", 2, 250, 100, "touch");
  out.pinchSettle = r.rec.settle.length;
  // a keyboard click after a pinch is not swallowed, and clears the swallow
  const k = r.fire("click", { detail: 0 });
  const p = r.fire("click", { detail: 1 });
  out.keyboardClick = { keyboard: [k.stopped, k.prevented], pointer: [p.stopped, p.prevented] };
}
{ // a pinch's swallow does not outlive it: the next press in the twin list (ignored) clears it (review minor 6)
  const r = rig({ ignore: (t) => Boolean(t && t.twin) });
  r.ptr("pointerdown", 1, 100, 100, "touch");
  r.ptr("pointerdown", 2, 200, 100, "touch");
  r.ptr("pointermove", 2, 250, 100, "touch");
  r.ptr("pointerup", 2, 250, 100, "touch");
  r.ptr("pointerup", 1, 250, 100, "touch");
  r.fire("pointerdown", { target: { twin: true }, pointerId: 9, clientX: 5, clientY: 5, pointerType: "touch", button: 0 });
  const c = r.fire("click", { detail: 1, target: { twin: true } });
  out.twinTap = [c.stopped, c.prevented];
}
{ // taps
  const r = rig();
  const tap = (x) => { r.ptr("pointerdown", 1, x, 50, "touch"); r.ptr("pointerup", 1, x, 50, "touch"); };
  T = 1000; tap(50); T = 1200; tap(60);
  out.double = { click: r.rec.click.length, dbl: r.rec.dbl };
  const late = rig();
  const tap2 = (x) => { late.ptr("pointerdown", 1, x, 50, "touch"); late.ptr("pointerup", 1, x, 50, "touch"); };
  T = 5000; tap2(50); T = 5400; tap2(60);
  out.slow = { click: late.rec.click.length, dbl: late.rec.dbl };
  // the dblclick the browser sends after a touch double tap is skipped
  r.fire("dblclick", { clientX: 60, clientY: 50 });
  out.afterTouch = r.rec.dbl.length;
}
{ // the mouse double-click
  const r = rig();
  r.ptr("pointerdown", 1, 10, 10);
  r.ptr("pointerup", 1, 10, 10);
  r.fire("dblclick", { clientX: 10, clientY: 10 });
  out.mouseDbl = r.rec.dbl;
}
{ // the wheel
  const r = rig();
  const w = (e) => r.fire("wheel", { clientX: 30, clientY: 40, deltaMode: 0, ctrlKey: false, ...e });
  w({ deltaY: -30 }); const half = r.rec.step.length; w({ deltaY: -30 });
  out.wheel = { half, step: r.rec.step, interact: r.rec.interact };
  const lines = rig(); lines.fire("wheel", { clientX: 1, clientY: 2, deltaY: 2, deltaMode: 1, ctrlKey: false });
  out.lines = lines.rec.step;
  const t = rig(); T = 7000;
  const ev = t.fire("wheel", { clientX: 30, clientY: 40, deltaY: 10, deltaMode: 0, ctrlKey: true });
  out.trackpad = { zoomAt: t.rec.zoomAt, settleAt: t.rec.settleAt, step: t.rec.step.length, prevented: ev.prevented, want: 2 * Math.exp(-0.12) };
}
{ // Z8: the wheel's notches, accumulation, sign change, the page's delta, the release
  const steps = (events, over) => { const r = rig(over); for (const e of events) r.fire("wheel", { clientX: 5, clientY: 6, deltaMode: 0, ctrlKey: false, ...e }); return r; };
  out.z8 = {
    notches: steps([{ deltaY: -100 }, { deltaY: -100 }, { deltaY: -100 }, { deltaY: -100 }]).rec.step.map((x) => x[0]),
    burst: steps(Array.from({ length: 24 }, () => ({ deltaY: -12 }))).rec.step.map((x) => x[0]),
    bigOne: steps([{ deltaY: -250 }]).rec.step.map((x) => x[0]),
    flip: steps([{ deltaY: -30 }, { deltaY: 30 }, { deltaY: 30 }]).rec.step.map((x) => x[0]),
    remainder: steps([{ deltaY: -70 }, { deltaY: -70 }, { deltaY: -70 }]).rec.step.map((x) => x[0]),
    afterNotch: steps([{ deltaY: -40 }, { deltaY: -100 }, { deltaY: -40 }]).rec.step.map((x) => x[0]),
    page: steps([{ deltaY: 1, deltaMode: 2 }]).rec.step.map((x) => x[0]),
  };
  // what is left of a smaller burst is dropped once the gesture is over, so that a touch much later steps nothing
  const later = (gap) => { const r = rig(); T = 9000; r.fire("wheel", { clientX: 5, clientY: 6, deltaMode: 0, ctrlKey: false, deltaY: -40 }); T += gap; r.fire("wheel", { clientX: 5, clientY: 6, deltaMode: 0, ctrlKey: false, deltaY: -20 }); return r.rec.step.map((x) => x[0]); };
  out.z8.left = [later(300), later(50)];
  let released = 0, taken = 0;
  steps([{ deltaY: -100 }], { release: () => { released += 1; }, interact: () => { taken += 1; } });
  out.z8.release = [released, taken];
}
{ // ignore
  const r = rig({ ignore: () => true });
  r.ptr("pointerdown", 1, 100, 100); r.ptr("pointermove", 1, 150, 100); r.ptr("pointerup", 1, 150, 100);
  r.fire("wheel", { clientX: 1, clientY: 1, deltaY: -100, deltaMode: 0 });
  r.fire("dblclick", { clientX: 1, clientY: 1 });
  out.ignored = { interact: r.rec.interact, pan: r.rec.pan.length, step: r.rec.step.length, dbl: r.rec.dbl.length, click: r.rec.click.length, zoomAt: r.rec.zoomAt.length };
}
{ // detach
  const r = rig();
  r.detach();
  out.detached = { classes: [...r.classes], listeners: Object.values(r.listeners).map((l) => l.length).reduce((a, b) => a + b, 0) };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_attach_input_drags_pinches_wheels_and_double_taps_like_its_source(tmp_path):
    o = run_node(tmp_path, ATTACH)
    d = o["drag"]
    assert d["small"] == {"interact": 0, "capture": 0, "pan": 0}, "a move of 5 px is not a drag"
    assert d["interact"] == 1 and d["capture"] == 1 and d["pan"] == [[15, 0]], "past 5 px: the camera is taken once, the pointer captured once, the pan is the movement since the last event"
    assert d["dragging"] is True and o["dragUp"] == {"clicks": 0, "dragging": False}, "a release after a drag clicks nothing and ends the grab cursor"
    assert o["swallow"] == {"first": [1, 1], "second": [0, 0]}, "the click that follows a drag is swallowed once"
    assert o["style"] == [], "no inline style (the page writes none): touch-action and the cursor are classes"
    assert o["classes"] == ["is-camera"]
    p = o["pinch"]
    assert p["afterSecond"] == 1, "the second touch takes the camera, once"
    assert p["pan"] == [[25, 0]] and p["interact"] == 1, "the midpoint moved from 150 to 175"
    assert p["zoomAt"] == [[3, 175, 100, 0, False]], "the zoom follows the fingers' distance (x1.5), at their midpoint"
    assert o["pinchSettle"] == 1, "lifting one finger settles the zoom"
    assert o["keyboardClick"] == {"keyboard": [0, 0], "pointer": [0, 0]}, "a keyboard click is never swallowed, and it clears a swallow left by a pinch (review minor 9)"
    assert o["double"] == {"click": 1, "dbl": ["ada"]}, "two taps 200 ms and 10 px apart: one double tap and no click for the second"
    assert o["slow"] == {"click": 2, "dbl": []}, "400 ms apart: each is a click"
    assert o["twinTap"] == [0, 0], "a pinch leaves no swallow behind for the twin list's next tap"
    assert o["afterTouch"] == 1, "the dblclick that follows a touch double tap reports nothing more (review minor 8)"
    assert o["mouseDbl"] == ["ada"]
    z = o["z8"]
    assert z["notches"] == [1, 1, 1, 1], "Z8: four events of 100 px are four steps, whatever the browser's accumulation"
    assert z["bigOne"] == [1], "a notch (100 px or more) is exactly one step, never more"
    assert z["burst"] == [1, 1, 1, 1, 1], "small events accumulate and step per 50 px crossed: 24 x 12 = 288 px is five steps"
    assert z["flip"] == [-1], "a change of sign resets the accumulation: 30 one way, then 30 and 30 the other is a step the other way"
    assert z["remainder"] == [1, 1, 2], "70 is a step with 20 left, 90 a step with 40 left, 110 two steps"
    assert z["afterNotch"] == [1], "a notch resets the accumulation: the 40 before it and the 40 after it do not add up"
    assert z["page"] == [-1], "a page delta is the view's height in px, which is a notch: one step"
    assert z["left"] == [[], [1]], "40 px, 300 ms, 20 px: no step; 40 px, 50 ms, 20 px: one"
    assert z["release"] == [1, 0], "the wheel releases the camera (the move it was on goes on), it does not take it"
    w = o["wheel"]
    assert w["half"] == 0 and w["step"] == [[1, 30, 40]] and w["interact"] == 2, "two wheel events of 30 make one step, and each takes the camera"
    assert o["lines"] == [[-1, 1, 2]], "a delta of 2 lines is 80 px (a line is 40): one step out"
    t = o["trackpad"]
    assert t["step"] == 0 and t["prevented"] == 1
    assert len(t["zoomAt"]) == 1 and abs(t["zoomAt"][0][0] - t["want"]) < 1e-9 and t["zoomAt"][0][1:3] == [30, 40] and t["zoomAt"][0][4] is False, "a trackpad pinch zooms freely"
    assert t["settleAt"] == [7000 + 180], "and settles 180 ms after the last event"
    assert o["ignored"] == {"interact": 0, "pan": 0, "step": 0, "dbl": 0, "click": 0, "zoomAt": 0}, "the twin list's events are left alone"
    assert o["detached"] == {"classes": [], "listeners": 0}


CANCEL = ATTACH[:ATTACH.index("const out = {};")] + r"""
const out = {};
/** a rig whose element lives in a window that can lose focus; `two` presses two fingers and spreads them */
function held(fingers) {
  const win = { l: {}, addEventListener(t, fn) { (this.l[t] ||= []).push(fn); }, removeEventListener(t, fn) { this.l[t] = (this.l[t] || []).filter((f) => f !== fn); } };
  const r = rig();
  r.detach();
  r.el.ownerDocument = { defaultView: win };
  const detach = attachInput(r.el, { zoom: 2, panBy: (dx, dy) => r.rec.pan.push([dx, dy]), zoomAt: (...a) => r.rec.zoomAt.push(a), settle: (n) => r.rec.settle.push(n), settleAt: () => {} },
    { pick: () => null, click: () => r.rec.click.push(1), doubleClick: () => {}, hover: () => {}, interact: () => {}, overview: () => {}, zoomStep: () => {}, ignore: () => false }, { now: () => T });
  for (let i = 0; i < fingers; i++) r.ptr("pointerdown", i + 1, 100 + 100 * i, 100, "touch");
  r.ptr("pointermove", 2, 260, 100, "touch");
  const blur = () => { for (const fn of [...(win.l.blur || [])]) fn({}); };
  return { ...r, win, blur, detach };
}
/** after the gesture's end, a move of a finger that is gone does nothing */
const after = (r, id) => { const n = r.rec.zoomAt.length + r.rec.pan.length; r.ptr("pointermove", id, 400, 300, "touch"); return r.rec.zoomAt.length + r.rec.pan.length - n; };
{ const r = held(2); r.ptr("pointercancel", 2, 260, 100, "touch"); out.one = [r.rec.settle.length]; r.ptr("pointercancel", 1, 100, 100, "touch"); out.one.push(r.rec.settle.length, after(r, 1)); }
{ const r = held(2); r.ptr("pointercancel", 1, 100, 100, "touch"); r.ptr("pointercancel", 2, 260, 100, "touch"); out.both = [r.rec.settle.length, after(r, 1), r.classes.has("is-dragging")]; }
{ const r = held(3); r.ptr("pointercancel", 3, 300, 100, "touch"); out.third = [r.rec.settle.length]; r.ptr("pointercancel", 2, 260, 100, "touch"); out.third.push(r.rec.settle.length); }
{ const r = held(2); r.fire("lostpointercapture", { pointerId: 2, target: { a: "child" } }); out.child = [r.rec.settle.length]; r.fire("lostpointercapture", { pointerId: 2 }); out.child.push(r.rec.settle.length); }
{ const r = held(2); r.blur(); out.blur = [r.rec.settle.length, after(r, 1), after(r, 2)]; r.blur(); out.blur.push(r.rec.settle.length); r.detach(); out.blur.push((r.win.l.blur || []).length); }
{ // a drag that the window's blur ends: the next press starts a new one, and nothing is clicked by the old release
  const r = held(1); r.ptr("pointermove", 1, 160, 100, "touch"); r.blur(); r.ptr("pointerup", 1, 160, 100, "touch"); out.drag = [r.classes.has("is-dragging"), r.rec.click.length, r.rec.settle.length]; }
{ // three fingers: when one of the pair lifts, the pinch starts again from the two that remain, so the zoom does not move
  for (const end of ["pointerup", "pointercancel"]) {
    const r = rig();
    r.detach();
    const camera = { zoom: 2, panBy: () => {}, zoomAt: (z) => { camera.zoom = z; }, settle: () => {}, settleAt: () => {} };
    attachInput(r.el, camera, { pick: () => null, click: () => {}, doubleClick: () => {}, hover: () => {}, interact: () => {}, overview: () => {}, zoomStep: () => {}, ignore: () => false }, { now: () => T });
    r.ptr("pointerdown", 1, 100, 100, "touch"); r.ptr("pointerdown", 2, 200, 100, "touch"); r.ptr("pointerdown", 3, 400, 100, "touch");
    r.ptr("pointermove", 2, 260, 100, "touch");
    const before = camera.zoom;
    r.ptr(end, 1, 100, 100, "touch");
    r.ptr("pointermove", 3, 400, 100, "touch");
    (out.lift ||= []).push([before, camera.zoom]);
  }
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_pinch_that_is_cancelled_or_loses_its_pointers_settles_as_a_release_does(tmp_path):
    o = run_node(tmp_path, CANCEL)
    assert o["one"] == [1, 1, 0], "the cancel of one of the two fingers settles, once"
    assert o["both"] == [1, 0, False], "the cancel of both settles once and leaves no pointer behind"
    assert o["third"] == [0, 1], "a third finger's cancel leaves the pinch running"
    assert o["child"] == [0, 1], "a capture lost by a child (the touch's own, moved to the world) ends nothing; the world's own does"
    assert o["blur"] == [1, 0, 0, 1, 0], "the window losing focus ends the gesture once, and detach lets the window go"
    assert o["drag"] == [False, 0, 0], "a drag the blur ended clicks nothing and leaves no grab cursor"
    assert all(abs(before - after) < 1e-9 and before > 2 for before, after in o["lift"]), f"a lifted finger of three moves no zoom: {o['lift']}"
