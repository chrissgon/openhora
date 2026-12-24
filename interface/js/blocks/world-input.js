// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/input.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; attachInput listens on the world element, not a canvas, takes `now` in place of Date.now and performance.now, and drives the camera control's input face, which writes the page's layer; `pick` is given the event (the page's figures are elements); the pointer is captured when a drag starts, not on press (a capture on press would retarget the figures' clicks); a drag or a pinch swallows the pointer click that follows it, never a keyboard click (the page's figures click by themselves); the source's inline style.touchAction and style.cursor are the classes is-camera and is-dragging (the page writes no inline style); an ignore handler leaves the events of the twin list alone; a dblclick after a touch is ignored (the double tap reported it); modalOpen leaves out hidden and detached aria-modal nodes; the trackpad pinch's settle, timed by setTimeout(180) in the source, is the camera's settleAt; the numbers inline in the source are named; the keyboard is not a window listener here: keyAction returns what a key asks for, and the page's one keydown listener calls it; a key whose target is in a tab list, a menu, a list box, a tool bar or a grid is not the camera's, as the source's radio is not; the wheel calls `release` (the follow and the home target are let go, a running move is not landed) in place of `interact`, normalises its delta to px, takes a notch of 100 px or more as exactly one level step and keeps the remainder of a smaller delta (CITY-LOOK Z8); a pinch ended by a cancel, a lost capture or the window's blur settles as a released one does; when a pinch loses one of three fingers it starts again from the two that remain.
// MIT License
//
// Copyright (c) 2026 Márcio Junior // validate: allow english-only -- the copyright holder's name
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in all
// copies or substantial portions of the Software.
//
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
// AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
// SOFTWARE.

// Input: drag (mouse and touch), wheel and pinch (zoom at the cursor), click and double click, and the keyboard.

/** @typedef {{ type: "agent", id: string } | { type: "room", id: string } | null} Hit */

/**
 * What attachInput calls.
 * - `pick(e, at)`: what is under the event, and its local point (CSS px of the element);
 * - `click(hit, at)`: a click (or tap) without a drag: what was touched and where (CSS px of the element);
 * - `interact()`: the user moved the camera (cancels "follow");
 * - `release()`: the wheel took the camera (cancels "follow" and the home target) without landing the move it is in (optional: a handler without it leaves the wheel with no release);
 * - `ignore(target)`: true for a target the camera leaves alone (our addition: the twin list).
 * @typedef {{ pick(e: any, at: { x: number, y: number }): Hit, click(hit: Hit, at: { x: number, y: number }): void, doubleClick(hit: Hit): void,
 *   hover(sx: number, sy: number, inside: boolean): void, interact(): void, release?(): void, overview(): void, zoomStep(steps: number, sx?: number, sy?: number): void,
 *   ignore(target: unknown): boolean }} InputHandlers
 */

/**
 * The camera face attachInput drives (the camera control's `input`).
 * @typedef {{ zoom: number, panBy(dx: number, dy: number): void, zoomAt(z: number, sx: number, sy: number, now: number, animate: boolean): void,
 *   settle(now: number): void, settleAt(t: number): void }} InputCamera
 */

export const DRAG_THRESHOLD = 5;
export const PAN_KEY_STEP = 90;
/** a double tap (input.ts:120) */
export const DOUBLE_TAP_MS = 320;
export const DOUBLE_TAP_PX = 24;
/** the wheel's travel for one step (input.ts:238) */
export const WHEEL_STEP = 50;
/** A wheel gesture ends after this long without an event, in ms. */
const WHEEL_GESTURE_MS = 250;
/** a wheel event of this many px or more is a notch of a mouse: exactly one level step (CITY-LOOK Z8, W2-61) */
export const WHEEL_NOTCH = 100;
/** a wheel event in lines is this many px a line */
export const WHEEL_LINE_PX = 40;
/** the trackpad pinch settles after this quiet time (input.ts:235) */
export const TRACKPAD_SETTLE_MS = 180;

/**
 * Is a modal dialog or popover open, or is the keyboard focus inside one?
 * @param {any} target
 */
export function modalOpen(target) {
  if (target?.closest?.('dialog, [popover], [role="dialog"], [aria-modal="true"]')) return true;
  if (typeof document === "undefined") return false;
  // a closed <dialog> stays in the DOM (with the attributes it has): only an open one counts.
  // a hidden or detached aria-modal node is no modal (the editor's dialog stays in the page hidden: review minor 12)
  const open = document.querySelectorAll('dialog[open], :not(dialog)[aria-modal="true"]:not([hidden])');
  if ([...open].some((n) => n.isConnected !== false)) return true;
  try {
    return !!document.querySelector(":popover-open");
  } catch {
    // a browser without :popover-open
    return false;
  }
}

/** The roles whose arrows are their own (our addition to the source's radio). */
const OWN_ROLES = new Set(["radio", "tab", "menuitem", "menuitemradio", "menuitemcheckbox", "option", "treeitem", "gridcell", "slider", "spinbutton"]);
const OWN_GROUPS = '[role="tablist"], [role="menu"], [role="listbox"], [role="toolbar"], [role="grid"], [role="tree"]';

/**
 * What a key press asks of the camera (input.ts:155-210): `pan` (CSS pixels), `zoom` (whole steps) or `overview`, or null when the key is not the
 * camera's. `target` is the focused element (the event's own target by default).
 * @param {{ key: string, defaultPrevented?: boolean, ctrlKey?: boolean, metaKey?: boolean, altKey?: boolean, target?: unknown }} e @param {unknown} [target]
 * @returns {{ pan: [number, number] } | { zoom: 1 | -1 } | { overview: true } | null}
 */
export function keyAction(e, target = e.target) {
  if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return null;
  const t = /** @type {any} */ (target);
  if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || OWN_ROLES.has(t.getAttribute?.("role")))) return null;
  if (t && typeof t.closest === "function" && t.closest(OWN_GROUPS)) return null;
  if (modalOpen(t || null)) return null;
  switch (e.key) {
    case "ArrowLeft": case "a": case "A": return { pan: [PAN_KEY_STEP, 0] };
    case "ArrowRight": case "d": case "D": return { pan: [-PAN_KEY_STEP, 0] };
    case "ArrowUp": case "w": case "W": return { pan: [0, PAN_KEY_STEP] };
    case "ArrowDown": case "s": case "S": return { pan: [0, -PAN_KEY_STEP] };
    case "+": case "=": return { zoom: 1 };
    case "-": case "_": return { zoom: -1 };
    case "0": return { overview: true };
    default: return null;
  }
}

/**
 * @param {any} el the world element @param {InputCamera} camera @param {InputHandlers} h @param {{ now: () => number }} deps
 * @returns {() => void} detach
 */
export function attachInput(el, camera, h, { now }) {
  /** @type {Map<number, { x: number, y: number }>} */
  const pointers = new Map();
  let downX = 0;
  let downY = 0;
  let dragging = false;
  /** @type {{ dist: number, zoom: number, cx: number, cy: number } | null} */
  let pinch = null;
  let wheelAcc = 0;
  /** @type {{ left: number, top: number, height: number } | null} the element's box, read at the first wheel event of a gesture */
  let wheelBox = null;
  let wheelAt = 0;
  let lastTap = { t: 0, x: 0, y: 0 };
  let lastDownTouch = false;
  let swallow = false;
  el.classList.add("is-camera");

  /** @param {{ clientX: number, clientY: number }} e */
  const local = (e) => {
    const r = typeof el.getBoundingClientRect === "function" ? el.getBoundingClientRect() : { left: 0, top: 0 };
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  };

  /** the pinch of the first two pointers held, measured from where they and the camera stand now */
  const seedPinch = () => {
    const [a, b] = [...pointers.values()];
    pinch = { dist: Math.hypot(a.x - b.x, a.y - b.y) || 1, zoom: camera.zoom, cx: (a.x + b.x) / 2, cy: (a.y + b.y) / 2 };
  };

  const onDown = (/** @type {PointerEvent} */ e) => {
    swallow = false;   // before the twin list's early return: a pinch's swallow never outlives it (WP-7 review)
    if (h.ignore(e.target)) return;
    if (e.button !== 0 && e.pointerType === "mouse") return;
    lastDownTouch = e.pointerType !== "mouse";
    const p = local(e);
    pointers.set(e.pointerId, p);
    if (pointers.size === 1) {
      downX = p.x;
      downY = p.y;
      dragging = false;
    } else if (pointers.size === 2) {
      seedPinch();
      dragging = true;
      h.interact();
    }
  };

  const onMove = (/** @type {PointerEvent} */ e) => {
    const p = local(e);
    const prev = pointers.get(e.pointerId);
    if (!prev) {
      if (e.pointerType === "mouse") h.hover(p.x, p.y, true);
      return;
    }
    pointers.set(e.pointerId, p);
    if (pinch && pointers.size >= 2) {
      const [a, b] = [...pointers.values()];
      const dist = Math.hypot(a.x - b.x, a.y - b.y) || 1;
      const cx = (a.x + b.x) / 2;
      const cy = (a.y + b.y) / 2;
      camera.panBy(cx - pinch.cx, cy - pinch.cy);
      camera.zoomAt(pinch.zoom * (dist / pinch.dist), cx, cy, now(), false);
      pinch.cx = cx;
      pinch.cy = cy;
      return;
    }
    if (!dragging && Math.hypot(p.x - downX, p.y - downY) > DRAG_THRESHOLD) {
      dragging = true;
      el.classList.add("is-dragging");
      h.interact();
      if (typeof el.setPointerCapture === "function") { try { el.setPointerCapture(e.pointerId); } catch { /* the pointer is gone */ } }
    }
    if (dragging) camera.panBy(p.x - prev.x, p.y - prev.y);
  };

  /**
   * After a pointer left, by any end: a pinch with fewer than two is over (the click that may follow is swallowed and the zoom settles on a level; true); one with two or more
   * starts again from the pair that remains, so that the zoom does not move for the finger that lifted.
   */
  const endPinch = () => {
    if (!pinch) return false;
    if (pointers.size >= 2) { seedPinch(); return false; }
    pinch = null;
    swallow = true;
    camera.settle(now());
    return true;
  };

  /** with no pointer left, no drag is under way */
  const endDrag = () => {
    if (pointers.size) return;
    dragging = false;
    el.classList.remove("is-dragging");
  };

  const onUp = (/** @type {PointerEvent} */ e) => {
    const p = local(e);
    const had = pointers.delete(e.pointerId);
    if (!had) return;
    if (endPinch()) return;
    if (pointers.size > 0) return;
    el.classList.remove("is-dragging");
    if (dragging) {
      dragging = false;
      swallow = true;
      return;
    }
    const hit = h.pick(e, p);
    if (e.pointerType !== "mouse") {
      // double tap
      const t = now();
      if (t - lastTap.t < DOUBLE_TAP_MS && Math.hypot(p.x - lastTap.x, p.y - lastTap.y) < DOUBLE_TAP_PX) {
        h.doubleClick(hit);
        lastTap = { t: 0, x: 0, y: 0 };
        return;
      }
      lastTap = { t, x: p.x, y: p.y };
    }
    h.click(hit, p);
  };

  // the browser takes the pointer (a system gesture, a notification): it ends as a release does, without a click
  const onCancel = (/** @type {PointerEvent} */ e) => {
    if (!pointers.delete(e.pointerId)) return;
    endPinch();
    endDrag();
  };

  // a capture lost with no release is an end too; a child's own capture (a touch's, moved to the element when a drag starts) is not
  const onLost = (/** @type {PointerEvent} */ e) => { if (e.target === el) onCancel(e); };

  // the window lost the focus: no release comes for what is held
  const onBlur = () => {
    if (!pointers.size) return;
    pointers.clear();
    endPinch();
    endDrag();
  };

  const onLeave = () => h.hover(0, 0, false);

  const onDbl = (/** @type {MouseEvent} */ e) => {
    if (h.ignore(e.target) || lastDownTouch) return;
    h.doubleClick(h.pick(e, local(e)));
  };

  const onWheel = (/** @type {WheelEvent} */ e) => {
    if (h.ignore(e.target)) return;
    e.preventDefault();
    // the element's box is read once per gesture (a layout read after every camera write would force a layout for each event of a burst)
    const t = now();
    const box = !wheelBox || t - wheelAt > WHEEL_GESTURE_MS ? (wheelBox = typeof el.getBoundingClientRect === "function" ? el.getBoundingClientRect() : { left: 0, top: 0, height: 0 }) : wheelBox;
    // what is left of a smaller burst goes with its gesture, so that a small touch much later steps nothing
    if (t - wheelAt > WHEEL_GESTURE_MS) wheelAcc = 0;
    wheelAt = t;
    const p = { x: e.clientX - box.left, y: e.clientY - box.top };
    // the wheel does not land the move it finds (that cut every step of a burst short): the follow and the home target go, the next step retargets the move
    if (typeof h.release === "function") h.release();
    else h.interact();
    // the delta in px: a line is 40 px, a page the view's height
    const high = box.height;
    const delta = e.deltaMode === 1 ? e.deltaY * WHEEL_LINE_PX : e.deltaMode === 2 ? e.deltaY * (high || 400) : e.deltaY;
    if (e.ctrlKey) {
      // trackpad pinch: a continuous zoom, snapped to a sharp level when it stops
      camera.zoomAt(camera.zoom * Math.exp(-delta * 0.012), p.x, p.y, now(), false);
      camera.settleAt(now() + TRACKPAD_SETTLE_MS);
      return;
    }
    if (Math.abs(delta) >= WHEEL_NOTCH) {
      // a mouse notch: one level step in its direction, whatever was left of smaller events
      h.zoomStep(delta < 0 ? 1 : -1, p.x, p.y);
      wheelAcc = 0;
      return;
    }
    // a smaller event (a trackpad's burst) adds up; a change of direction starts again; one step is taken for each 50 px crossed and the remainder is kept
    if (wheelAcc * delta < 0) wheelAcc = 0;
    wheelAcc += delta;
    const steps = Math.trunc(Math.abs(wheelAcc) / WHEEL_STEP);
    if (steps > 0) {
      const dir = wheelAcc < 0 ? 1 : -1;
      h.zoomStep(dir * steps, p.x, p.y);
      wheelAcc -= -dir * steps * WHEEL_STEP;
    }
  };

  // a keyboard click (Enter on a focused button: detail 0) is never swallowed, and it clears a swallow left by a pinch (review minor 9)
  const onClick = (/** @type {MouseEvent} */ e) => { if (!swallow) return; swallow = false; if (e.detail === 0) return; e.stopPropagation(); e.preventDefault(); };

  el.addEventListener("pointerdown", onDown);
  el.addEventListener("pointermove", onMove);
  el.addEventListener("pointerup", onUp);
  el.addEventListener("pointercancel", onCancel);
  el.addEventListener("lostpointercapture", onLost);
  const win = el.ownerDocument?.defaultView;
  if (win) win.addEventListener("blur", onBlur);
  el.addEventListener("pointerleave", onLeave);
  el.addEventListener("dblclick", onDbl);
  el.addEventListener("wheel", onWheel, { passive: false });
  el.addEventListener("click", onClick, { capture: true });
  return () => {
    el.removeEventListener("pointerdown", onDown);
    el.removeEventListener("pointermove", onMove);
    el.removeEventListener("pointerup", onUp);
    el.removeEventListener("pointercancel", onCancel);
    el.removeEventListener("lostpointercapture", onLost);
    if (win) win.removeEventListener("blur", onBlur);
    el.removeEventListener("pointerleave", onLeave);
    el.removeEventListener("dblclick", onDbl);
    el.removeEventListener("wheel", onWheel);
    el.removeEventListener("click", onClick, { capture: true });
    el.classList.remove("is-camera");
    el.classList.remove("is-dragging");
  };
}
