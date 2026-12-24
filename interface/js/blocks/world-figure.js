// @ts-check
// An agent's figure in the world (UB-11): the renderer's figure in its state's pose (js/office/poses.js: working types, queued waits, off and idle sit at the
// seat, idle stands away from it, waiting raises its hand at the board, any state walks on its way, held waits), with, over its head, the bubble and the
// name label the bubble setting draws (world-labels.js), the corner brackets while it is under the pointer, focused through the twin list or followed, and
// half its opacity while the project is not accepted. The figure is one target: a click opens the agent's drawer, a double-click follows it (its first
// click opens the drawer once, its second click nothing); the label is part of it. The keyboard reaches the figure through the twin list, never here. The
// art's own icons over the head (the waiting stage, the decision mark, the rain cloud, the lock) are not in the port yet: a screen captions them with
// `missingArt`.

import { fillAfter, h } from "../dom.js";
import { artCanvas, figurePixels, hairRow, repaintArt, rescaleArt } from "./pixel-art.js";
import { bubbleKind, bubbleOf, emoteOf, isImportant, nameLabel, showsLabel } from "./world-labels.js";
import { brackets } from "./world-marks.js";

/**
 * @typedef {import("./world-labels.js").WorldFigure} WorldFigure
 * @typedef {import("./world-labels.js").BubbleSetting} BubbleSetting
 * @typedef {import("./pixel-art.js").FigureFrame} FigureFrame
 * @typedef {import("./pixel-art.js").Paint} Paint
 * @typedef {WorldFigure & FigureFrame & { look: import("../office/art/character/appearance.js").Appearance, scale?: number, setting?: BubbleSetting, marked?: boolean, dim?: boolean, costume?: string | null }} FigureModel
 */

/** The figure's foot, in art pixels from the top of its picture (`FIGURE_FOOT` of world-marks.js). */
const FOOT = 34;

/** @typedef {{ w: number, h: number }} Size */

/**
 * The sizes of the heads' parts, told by the page after its own layout and before it paints (a ResizeObserver), so that no frame has to ask for one (CITY-LOOK Z13): `onSized` is
 * called once per batch in which a size is new. Null where the page has no ResizeObserver: the figure then reads the size itself.
 * @param {() => void} onSized
 */
export function createSizes(onSized) {
  if (typeof ResizeObserver !== "function") return null;
  /** @type {WeakMap<Element, Size>} */
  const sizes = new WeakMap();
  const watch = new ResizeObserver((entries) => {
    let fresh = false;
    for (const e of entries) {
      const box = e.borderBoxSize && e.borderBoxSize[0];
      // a chip is 28 by 20 and a hidden part is 0 by 0: neither is the part's own size, and the first real one is kept
      if (!box || !(box.inlineSize > 0) || !(box.blockSize > 0) || e.target.classList.contains("is-chip") || sizes.has(e.target)) continue;
      sizes.set(e.target, { w: Math.round(box.inlineSize), h: Math.round(box.blockSize) });
      watch.unobserve(e.target);
      fresh = true;
    }
    if (fresh) onSized();
  });
  return { of: (/** @type {Element} */ el) => sizes.get(el) || null, watch: (/** @type {Element} */ el) => watch.observe(el), dispose: () => watch.disconnect() };
}

/**
 * @param {{ onOpen?: () => void, onFollow?: () => void, onPoint?: (over: boolean) => void, paint?: Paint, sizes?: ReturnType<typeof createSizes> }} [handlers]
 */
export function createFigure({ onOpen = () => {}, onFollow = () => {}, onPoint = () => {}, paint, sizes = null } = {}) {
  const el = h("div", { class: "wb-blk wb-blk-wp-fig" });
  // a double-click fires click twice before dblclick: only its first click opens
  el.addEventListener("click", (/** @type {MouseEvent} */ event) => { if (!(event && event.detail > 1)) onOpen(); });
  el.addEventListener("dblclick", () => onFollow());
  el.addEventListener("mouseenter", () => onPoint(true));
  el.addEventListener("mouseleave", () => onPoint(false));

  /** @type {FigureModel | null} */
  let current = null;
  /** The one canvas of the figure's picture, from its first model on: every frame is painted on it. @type {HTMLCanvasElement | null} */
  let art = null;
  /** @type {HTMLElement | null} */
  let head = null;
  /** @type {HTMLElement | null} */
  let ring = null;
  /** @type {HTMLElement | null} */
  let emote = null;
  /** @type {HTMLElement | null} */
  let labelEl = null;
  /** @type {HTMLElement | null} */
  let bubbleEl = null;
  /** The sizes read from the page, kept per element: only a measure is kept, never an estimate. @type {WeakMap<HTMLElement, Size>} */
  const measured = new WeakMap();
  /** What `arrange` last wrote, so that it writes only what differs. */
  const wrote = { below: false, lifted: false, lift: 0, chip: false, hidden: false, left: false, emoteHidden: false };
  const forget = () => { wrote.below = false; wrote.lifted = false; wrote.lift = 0; wrote.chip = false; wrote.hidden = false; wrote.left = false; wrote.emoteHidden = false; };
  /** under the pointer or focused through the twin list: the brackets, with no redraw of the art (`mark`) */
  let hot = false;
  /** The frames drawn for the current model, by frame number (a frame is drawn once per model). @type {Map<number, ReturnType<typeof figurePixels>>} */
  const frames = new Map();

  /** Paint a frame of the current model on the figure's canvas. @param {number} frame */
  function picture(frame) {
    const { look, pose, dir, held, seated, scale = 3, dim = false, costume } = /** @type {FigureModel} */ (current);
    let buf = frames.get(frame);
    if (!buf) {
      buf = figurePixels(look, { pose, dir, frame, held, seated, costume });
      frames.set(frame, buf);
    }
    const deps = paint ? { paint } : {};
    if (art) repaintArt(art, buf, scale, deps);
    else art = artCanvas(buf, scale, deps);
    if (dim) art.classList.add("is-dim");
    return art;
  }

  /** Put the head, the label and the emote where the current pose and scale have them. */
  function offsets() {
    const { pose, seated, scale = 3 } = /** @type {FigureModel} */ (current);
    const hair = hairRow(pose, seated);
    // the label's foot (or the bubble's, with no label) stands 4 px above the hair: the stack ends at the hair's top row, and its padding is the 4 px
    if (head) head.style.setProperty("--wb-y", `${hair * scale}px`);
    // under the feet the label stands 4 px below them: from the head's bottom (the hair row) down to the foot row
    if (labelEl) labelEl.style.setProperty("--wb-y", `${(FOOT - hair) * scale + 4}px`);
    if (emote) {
      emote.style.setProperty("--wb-y", `${hair * scale - 2}px`);
      emote.style.setProperty("--wb-x", `${4 * scale + 6}px`);
    }
  }

  /**
   * Draw the figure. `setting` is the bubble setting (all by default here; the page's default is important); `marked` draws the brackets; `dim` is the
   * not-accepted look (the idle figure at half opacity).
   * @param {FigureModel} model
   */
  function set(model) {
    const { frame = 0, setting = "all", marked = false } = model;
    current = model;
    frames.clear();
    const canvas = picture(frame);
    const label = showsLabel(setting, model) ? nameLabel(model) : null;
    const bubble = bubbleOf(setting, model);
    labelEl = label;
    bubbleEl = bubble;
    if (sizes) for (const part of [label, bubble]) if (part) sizes.watch(part);
    head = label || bubble ? h("div", { class: "wb-blk-wp-head" }, bubble, label) : null;
    // a new head and a new emote carry none of the layout's classes: they are measured at their full size, and the layout (run in the same frame) puts them back
    emote = emoteOf(setting, model);
    offsets();
    forget();
    const on = marked || hot;
    el.classList.toggle("is-marked", on);
    ring = on ? brackets() : null;
    fillAfter(el, canvas, head, ring, emote);
  }

  /**
   * Draw another frame of the same figure: only the picture changes, on the same canvas.
   * @param {number} frame
   */
  function setFrame(frame) {
    if (current) picture(frame);
  }
  /**
   * The brackets while the pointer is over the figure or its twin entry holds the focus (the followed figure keeps its own, through `marked`); the art is
   * not made again.
   * @param {boolean} on
   */
  function mark(on) {
    if (hot === on) return;
    hot = on;
    if (!current) return;
    el.classList.toggle("is-marked", Boolean(current.marked) || hot);
    ring = current.marked || hot ? brackets() : null;
    fillAfter(el, /** @type {HTMLCanvasElement} */ (art), head, ring, emote);
  }

  /**
   * The size of a part of the head: read from the page the first time it is seen with a size (before `arrange` touches it) and kept; else null.
   * @param {HTMLElement} node @returns {Size | null}
   */
  function sizeOf(node) {
    if (sizes) return sizes.of(node);
    const hit = measured.get(node);
    if (hit) return hit;
    if (node.classList.contains("is-chip")) return null;   // a chip is 28 by 20: never taken for the line's size
    const w = node.offsetWidth;
    const hh = node.offsetHeight;
    if (typeof w === "number" && typeof hh === "number" && w > 0 && hh > 0) {
      const size = { w, h: hh };
      measured.set(node, size);
      return size;
    }
    return null;
  }

  /**
   * What the layout needs of the head: its offsets from the figure's top left corner and the sizes of its label, bubble and emote (measured, else estimated:
   * a say bubble 7 px a character at most 220 px wide and 20 or 35 high, a step bubble 7 px a character at most 240, a label 7 px a letter of the name and 52
   * of avatar and padding at most 160, and 40 high). Null with no head and no emote.
   * @returns {import("../office/overlay.js").HeadSlots | null}
   */
  function slots() {
    if (!current || (!head && !emote)) return null;
    const { pose, dir, seated, scale = 3 } = current;
    const label = labelEl ? sizeOf(labelEl) ?? { w: Math.min(160, 7 * current.name.length + 52), h: 40 } : null;
    const kind = bubbleEl ? bubbleKind(current.setting ?? "all", current) : null;
    /** @type {import("../office/overlay.js").HeadSlots["bubble"]} */
    let bubble = null;
    if (bubbleEl && kind) {
      let size = sizeOf(bubbleEl);
      if (!size) {
        if (kind === "say") {
          const n = [...String(current.say ?? "")].length;
          size = { w: Math.min(220, 7 * n + 14), h: 7 * n + 14 > 220 ? 35 : 20 };
        } else {
          const n = kind === "step" ? (current.step?.kind.length ?? 0) + (current.step?.target?.length ?? 0) : kind === "held" ? 6 : 19;
          size = { w: Math.min(240, 7 * n + 30), h: 20 };
        }
      }
      bubble = { ...size, kind, chipW: 28, chipH: 20 };
    }
    return { cx: 12 * scale, hairY: hairRow(pose, seated) * scale, footY: FOOT * scale, side: dir === "left" ? -1 : 1, emoteDx: 4 * scale + 6, important: isImportant(current),
      label, bubble, emote: emote ? { w: 24, h: 24 } : null };
  }

  /**
   * Apply the layout's place for this head (`HeadPlace` of office/overlay.js): the label under the feet, a lifted bubble (its head over the brackets and under the
   * other heads), the chip, a hidden bubble, the emote on its left. Only a class that differs from what was last written is written.
   * @param {import("../office/overlay.js").HeadPlace | undefined} place
   */
  function arrange(place) {
    if (!place) return;
    const lift = place.bubble && !place.bubble.chip ? place.bubble.lift : 0;
    const chip = Boolean(place.bubble && place.bubble.chip);
    const hidden = place.bubble === null;
    const below = place.label === "below";
    if (head) {
      if (below !== wrote.below) { head.classList.toggle("is-label-below", below); wrote.below = below; }
      if ((lift > 0) !== wrote.lifted) { head.classList.toggle("is-lifted", lift > 0); wrote.lifted = lift > 0; }
    }
    if (bubbleEl) {
      if (lift !== wrote.lift) {
        bubbleEl.classList.toggle("is-lift-1", lift === 1);
        bubbleEl.classList.toggle("is-lift-2", lift === 2);
        wrote.lift = lift;
      }
      if (chip !== wrote.chip) { bubbleEl.classList.toggle("is-chip", chip); wrote.chip = chip; }
      if (hidden !== wrote.hidden) { bubbleEl.classList.toggle("is-hidden", hidden); wrote.hidden = hidden; }
    }
    if (emote) {
      const left = place.emote === -1;
      const emoteHidden = place.emote === null;
      if (left !== wrote.left) { emote.classList.toggle("is-left", left); wrote.left = left; }
      if (emoteHidden !== wrote.emoteHidden) { emote.classList.toggle("is-hidden", emoteHidden); wrote.emoteHidden = emoteHidden; }
    }
  }

  /**
   * The same figure at another scale, in place: its canvas changes its class, the head and the emote their offsets; nothing is drawn, made or read.
   * @param {number} scale
   */
  function rescale(scale) {
    if (!current) return;
    current = { ...current, scale };
    if (art) { const dim = art.classList.contains("is-dim"); rescaleArt(art, scale); if (dim) art.classList.add("is-dim"); }
    offsets();
  }
  return { el, set, setFrame, mark, slots, arrange, rescale };
}
