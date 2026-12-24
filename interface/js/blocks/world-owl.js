// @ts-check
// The Reception's owl in the world (WP-6): the maintainer's canvas owl on the Reception desk or, while the Reception works, at its keyboard behind it; its raised
// wing while a decision of the Reception waits (the wing is a button of its own and opens the oldest one), the hop of its walk and the envelope it carries
// (office/carried.js draws all of them). The
// owl is one target: a click on its body opens the Reception's drawer; its label is the twin list's, so nothing is drawn over it.

import { fill, h } from "../dom.js";
import { artCanvas, rescaleArt } from "./pixel-art.js";
import { brackets } from "./world-marks.js";
import { paintOwl, paintOwlAtWork, workLook } from "../office/carried.js";

/**
 * @typedef {{ frame: "idle" | "raise" | "type", pose?: string, dir?: string, carrying?: "envelope" | "box" | null, scale: number, decisions?: number, marked?: boolean }} OwlModel
 * @typedef {import("./pixel-art.js").Paint} Paint
 */

/** The raised wing's place in the owl's frame, in art pixels: columns 0 to 4, rows 2 to 12 (where the raised frame differs from the idle one), before the hop's row. */
const WING = Object.freeze({ x: 0, y: 2, w: 5, h: 11 });

/**
 * @param {{ onOpen?: () => void, onWing?: () => void, onFocusLost?: () => void, paint?: Paint }} [handlers]
 * @returns {{ el: HTMLElement, set: (model: object) => void, setFrame: (frame: number) => void, mark: (on: boolean) => void, rescale: (scale: number) => void }}
 */
export function createOwl({ onOpen = () => {}, onWing = () => {}, onFocusLost = () => {}, paint } = {}) {
  const el = h("div", { class: "wb-blk wb-blk-wp-fig wb-blk-wp-owl", "data-agent": "planning", "aria-label": "Reception" });
  el.addEventListener("click", () => onOpen());

  /** @type {OwlModel | null} */
  let current = null;
  /** The canvases drawn for the current model, by what they show: the hop's frame, or the look of a beat of typing (each is drawn once per model). @type {Map<string, HTMLCanvasElement>} */
  const frames = new Map();

  /** The wing's button for the current model, or null: it opens the oldest decision while the owl sits with the wing raised; a walking owl has none. @type {HTMLElement | null} */
  let wing = null;
  /** under the pointer or focused through the twin list: the brackets, with no redraw of the art (`mark`) */
  let hot = false;
  let shown = 0;
  /** the beats typed since the owl sat down: one per frame of the pose `type` the stage shows (no clock of its own); a read or another scale keeps the count */
  let beat = 0;

  /** The wing's button for a model: the one already there while it stays (its focus is kept), a new one, or none. @param {OwlModel} model @returns {HTMLElement | null} */
  function wingOf(model) {
    if (model.frame !== "raise" || model.pose === "walk") return null;
    const button = wing || h("button", { class: "wb-blk-wp-owl-wing", type: "button", "aria-label": "Open the Reception's oldest decision" });
    if (!wing) {
      button.addEventListener("click", (/** @type {Event} */ event) => {
        event.stopPropagation();
        onWing();
      });
    }
    button.style.setProperty("--wb-x", `${WING.x * model.scale}px`);
    button.style.setProperty("--wb-y", `${(WING.y + 1) * model.scale}px`);
    button.style.setProperty("--wb-w", `${WING.w * model.scale}px`);
    button.style.setProperty("--wb-h", `${WING.h * model.scale}px`);
    return button;
  }

  /** @param {OwlModel} model @param {number} frame */
  function draw(model, frame) {
    const walking = model.pose === "walk";
    const types = model.frame === "type" && !walking;
    const hop = walking ? frame % 2 : 0;
    const look = types ? workLook(beat) : null;
    const key = look ? `${look.left ? "left" : "right"}-${look.nod}-${look.eyes}` : String(hop);
    let art = frames.get(key);
    if (!art) {
      const buf = types ? paintOwlAtWork(beat) : paintOwl({ raise: model.frame === "raise", walking, frame: hop, flip: model.dir === "left", carrying: model.carrying || null });
      art = artCanvas(buf, model.scale, paint ? { paint } : {});
      frames.set(key, art);
    }
    shown = frame;
    const on = Boolean(model.marked) || hot;   // followed, pointed at or focused: the brackets, as a figure's (WP-7 review)
    el.classList.toggle("is-marked", on);
    fill(el, art, wing, on ? brackets() : null);
  }

  /** @param {object} model */
  function set(model) {
    current = /** @type {OwlModel} */ (model);
    if (current.frame !== "type" || current.pose === "walk") beat = 0;
    frames.clear();
    const had = wing;
    const focused = Boolean(had && /** @type {any} */ (document).activeElement === had);
    wing = wingOf(current);
    draw(current, 0);
    // the wing went while it held the focus: the focus goes to the caller's place, never to the page's body
    if (focused && !wing) onFocusLost();
  }

  /** @param {number} frame */
  function setFrame(frame) {
    if (!current) return;
    if (current.frame === "type" && current.pose !== "walk") beat += 1;
    draw(current, frame);
  }

  /** The brackets while the pointer is over the owl or its twin entry holds the focus; the picture is not drawn again. @param {boolean} on */
  function mark(on) {
    if (hot === on) return;
    hot = on;
    if (current) draw(current, shown);
  }

  /** The same owl at another scale, in place: its frames' class and the wing's box change; nothing is drawn or made. @param {number} scale */
  function rescale(scale) {
    if (!current) return;
    current = { ...current, scale };
    for (const canvas of frames.values()) rescaleArt(canvas, scale);
    if (wing) wingOf(current);
  }

  return { el, set, setFrame, mark, rescale };
}
