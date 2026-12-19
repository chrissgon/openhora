// @ts-check
// The bottom sheet of the phone shell (UB-19): three positions, collapsed (the handle on top of the sheet's one line), half and full, and the handle, a button
// named "Panel size, <position>" in every position. A tap on the handle goes from collapsed to half, from half to full and from full back to half; Enter or
// Space does what a tap does, and the arrow keys move one position (up opens, down closes). A drag that starts on the handle or on the line follows the finger
// and ends at the nearest position, and a drag of 24 px or more always moves at least one. Escape closes what the sheet holds before the page goes up a level.
// The sheet draws and calls its handlers: what it holds is another block's element, put in as it is.

import { h } from "../dom.js";

/** @typedef {"collapsed" | "half" | "full"} SheetPosition */
/** @typedef {"conversation" | "list" | "form" | "card" | "feed" | "panel"} SheetKind */
/** @typedef {{ el: HTMLElement, name: string, kind: SheetKind, view?: string }} SheetContent */

/** The positions, from the lowest to the highest. */
export const POSITIONS = Object.freeze(/** @type {SheetPosition[]} */ (["collapsed", "half", "full"]));

/** A drag of this many pixels or more always moves the sheet at least one position (phone REQ-13). */
export const DRAG_MIN = 24;

/** The word the sheet's region name ends with, for each position. */
const REGION_WORD = { collapsed: "one line", half: "half", full: "full" };

// The position each view had, in the module's memory only, for as long as the page lives; written to no storage (phone REQ-15).
/** @type {Map<string, SheetPosition>} */
const memory = new Map();

/**
 * The position a content opens at, by its kind (phone REQ-57): a conversation, a long list, a form and a card at full, the feed and every other panel at half.
 * @param {SheetKind} kind
 * @returns {SheetPosition}
 */
export function openPosition(kind) {
  return kind === "conversation" || kind === "list" || kind === "form" || kind === "card" ? "full" : "half";
}

/**
 * Where a tap on the handle takes the sheet: collapsed to half, half to full, full to half.
 * @param {SheetPosition} position
 * @returns {SheetPosition}
 */
export function afterTap(position) {
  return position === "half" ? "full" : "half";
}

/**
 * Where a key pressed on the handle takes the sheet: Enter and Space as a tap, the up arrow one position up, the down arrow one position down; null for any
 * other key, which the handle leaves to the page.
 * @param {SheetPosition} position
 * @param {string} key
 * @returns {SheetPosition | null}
 */
export function afterKey(position, key) {
  const at = POSITIONS.indexOf(position);
  if (key === "Enter" || key === " ") return afterTap(position);
  if (key === "ArrowUp") return POSITIONS[Math.min(POSITIONS.length - 1, at + 1)];
  if (key === "ArrowDown") return POSITIONS[Math.max(0, at - 1)];
  return null;
}

/**
 * Where a drag ends: the position whose height is nearest the height the finger left the sheet at, and at least one position in the drag's direction when it
 * moved 24 px or more. Without the heights (nothing measured) a drag of 24 px or more moves one position and a shorter one moves none.
 * @param {SheetPosition} position the position the drag started at
 * @param {number} dy the finger's movement in pixels, negative upwards
 * @param {Record<SheetPosition, number> | null} heights the sheet's height at each position
 * @returns {SheetPosition}
 */
export function afterDrag(position, dy, heights) {
  const at = POSITIONS.indexOf(position);
  let best = position;
  if (heights) {
    const height = heights[position] - dy;
    let gap = Infinity;
    for (const p of POSITIONS) {
      const d = Math.abs(heights[p] - height);
      if (d < gap) { gap = d; best = p; }
    }
  }
  if (Math.abs(dy) >= DRAG_MIN && best === position) best = POSITIONS[Math.max(0, Math.min(POSITIONS.length - 1, at + (dy < 0 ? 1 : -1)))];
  return best;
}

/**
 * The sheet. `line` is the collapsed line (the feed's closed line, or the mini player while a replay is on) and `panel` what the sheet shows above collapsed
 * when nothing else was opened in it (the feed with its history); `open` puts another block's content in it at the position its kind asks for, or at the one
 * its view had last.
 * @param {{ onPosition?: (position: SheetPosition) => void, onDrag?: (dragging: boolean) => void, onClose?: () => void, measure?: () => Record<SheetPosition, number> | null }} handlers
 */
export function createPhoneSheet({ onPosition, onDrag, onClose, measure } = {}) {
  /** @type {SheetPosition} */
  let position = "collapsed";
  /** @type {{ el: HTMLElement, name: string } | null} */
  let line = null;
  /** @type {{ el: HTMLElement, name: string } | null} */
  let panel = null;
  /** @type {SheetContent | null} */
  let content = null;
  let dragging = false;

  const bar = h("span", { class: "wb-blk-grip-bar" });
  const grip = h("button", { class: "pui-btn pui-link pui-surface wb-blk-grip wb-blk-inset-focus", type: "button" }, bar);
  const lineBox = h("div", { class: "wb-blk-psheet-line" });
  const body = h("div", { class: "wb-blk-psheet-body", hidden: true });
  const el = h("section", { class: "wb-blk-psheet", role: "region" }, grip, lineBox, body);

  /** The content the sheet shows now above collapsed. */
  const shown = () => content || panel;

  function draw() {
    const words = `Panel size, ${position}`;
    grip.setAttribute("aria-label", words);
    grip.setAttribute("title", words);
    el.classList.toggle("is-half", position === "half");
    el.classList.toggle("is-full", position === "full");
    const open = position !== "collapsed" || dragging ? shown() : null;
    lineBox.hidden = Boolean(open);
    body.hidden = !open;
    if (open) {
      if (body.children[0] !== open.el || body.children.length !== 1) body.replaceChildren(open.el);
    } else if (line && lineBox.children[0] !== line.el) {
      lineBox.replaceChildren(line.el);
    }
    const name = open ? open.name : line ? line.name : "";
    const word = dragging ? "dragging" : REGION_WORD[position];
    el.setAttribute("aria-label", name ? `${name}, ${word}` : word);
  }

  /**
   * Move the sheet to `next`. Collapsed drops what was opened in it, however the sheet got there (Escape, the down arrow, a drag), and onClose tells the
   * screen so. Returns whether it dropped something.
   * @param {SheetPosition} next
   */
  function moveTo(next) {
    if (!POSITIONS.includes(next)) throw new Error(`a sheet position is collapsed, half or full, not ${next}`);
    const changed = next !== position;
    const dropped = next === "collapsed" && content !== null;
    position = next;
    if (next === "collapsed") content = null;
    if (content && content.view) memory.set(content.view, next);
    draw();
    if (changed && onPosition) onPosition(next);
    if (dropped && onClose) onClose();
    return dropped;
  }
  /** @param {SheetPosition} next */
  function setPosition(next) { moveTo(next); }

  /** @param {SheetContent} next */
  function open(next) {
    content = next;
    const kept = next.view ? memory.get(next.view) : undefined;
    setPosition(kept && kept !== "collapsed" ? kept : openPosition(next.kind));
  }

  /** Close what the sheet holds: the sheet goes back to its one line. Nothing happens when it is collapsed already. */
  function close() {
    if (position === "collapsed") return;
    if (!moveTo("collapsed") && onClose) onClose();
  }

  // a tap, or Enter or Space (the button's own click), on the handle; a drag that moved swallows the click that follows it
  let swallow = false;
  grip.addEventListener("click", () => {
    if (swallow) { swallow = false; return; }
    setPosition(afterTap(position));
  });
  grip.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;   // Enter and Space reach the button's click
    event.preventDefault();
    setPosition(/** @type {SheetPosition} */ (afterKey(position, event.key)));
  });
  el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "Escape" || position === "collapsed") return;
    event.stopPropagation();
    close();
    grip.focus({ preventScroll: true });
  });

  // the drag: from the handle or from the line, the sheet follows the finger and ends at the nearest position
  /**
   * The sheet follows the finger: it stands at `height` pixels, showing what it opens as it rises, its region named "<name>, dragging"; the zoom buttons and
   * the agents' row are put away (onDrag).
   * @param {number} height
   */
  function dragTo(height) {
    if (!dragging) {
      dragging = true;
      el.classList.add("is-drag");
      if (onDrag) onDrag(true);
      draw();
    }
    el.style.setProperty("--wb-drawer-drag", `${Math.max(24, Math.round(height))}px`);
  }
  /**
   * The finger is lifted after moving `dy` pixels (negative upwards): the sheet ends at the nearest position, at least one away for 24 px or more.
   * @param {number} dy
   */
  function release(dy) {
    if (!dragging) return;
    dragging = false;
    el.classList.remove("is-drag");
    el.style.setProperty("--wb-drawer-drag", "");   // an empty value removes the property
    if (onDrag) onDrag(false);
    const next = afterDrag(position, dy, measure ? measure() : null);
    if (next === position) draw(); else setPosition(next);
  }

  /** @type {{ y: number, height: number, moved: boolean } | null} */
  let drag = null;
  /** @param {PointerEvent} event */
  function down(event) {
    if (event.button !== undefined && event.button !== 0) return;
    swallow = false;
    const box = typeof el.getBoundingClientRect === "function" ? el.getBoundingClientRect() : null;
    drag = { y: event.clientY, height: box ? box.height : 0, moved: false };
  }
  /** @param {PointerEvent} event */
  function move(event) {
    if (!drag) return;
    const dy = event.clientY - drag.y;
    if (!drag.moved && Math.abs(dy) < 4) return;
    if (!drag.moved) {
      drag.moved = true;
      if (typeof grip.setPointerCapture === "function" && event.pointerId !== undefined) try { grip.setPointerCapture(event.pointerId); } catch { /* the pointer is gone */ }
    }
    dragTo(drag.height - dy);
  }
  /** @param {PointerEvent} event */
  function up(event) {
    if (!drag) return;
    const was = drag;
    drag = null;
    if (!was.moved) return;
    swallow = true;
    release(event.clientY - was.y);
  }
  for (const target of [grip, lineBox]) target.addEventListener("pointerdown", down);
  el.addEventListener("pointermove", move);
  el.addEventListener("pointerup", up);
  el.addEventListener("pointercancel", () => {
    if (drag && drag.moved) release(0);
    drag = null;
  });
  // a touch drag may end with no click at all: the next press anywhere in the sheet starts afresh, so a drag never swallows a later tap or key
  for (const type of ["pointerdown", "keydown"]) el.addEventListener(type, () => { swallow = false; }, true);
  // a click that ends a drag started on the line is the drag's, not the line's
  el.addEventListener("click", (/** @type {Event} */ event) => {
    if (swallow && event.target !== grip) { swallow = false; event.stopPropagation(); event.preventDefault(); }
  }, true);

  /**
   * The collapsed line and the panel the sheet shows above collapsed when nothing else was opened in it.
   * @param {{ el: HTMLElement, name: string }} nextLine
   * @param {{ el: HTMLElement, name: string } | null} [nextPanel]
   */
  function setLine(nextLine, nextPanel = null) {
    line = nextLine;
    panel = nextPanel;
    draw();
  }

  draw();
  return { el, grip, setLine, open, close, setPosition, dragTo, release, position: () => position, content: () => content };
}
