// @ts-check
// Pixel art in the page (UB-11, shared with the other world blocks): an art buffer painted once on a canvas of its own size in art pixels and shown at a
// whole-number scale with crisp pixels (1 to 6 times; the stylesheet zooms the canvas, `image-rendering: pixelated`). Nothing is drawn by hand here:
// the figure is the renderer's own (js/office/art/character/render.js), as the office's sprites and UB-01's bust draw it. A piece the port does not hold
// yet is not drawn at all: its place is captioned as missing (world-marks.js `missingArt`).

import { CHAR_H, CHAR_TOP, CHAR_W, POSE_DURATION, POSE_FRAMES, SEAT_DROP, isSeated, renderCharacter } from "../office/art/character/render.js";

/**
 * @typedef {import("../office/art/character/appearance.js").Appearance} Appearance
 * @typedef {import("../office/art/character/render.js").Pose} Pose
 * @typedef {import("../office/art/character/render.js").CharacterFrameRequest["dir"]} Dir
 * @typedef {import("../office/art/core/pixbuf.js").PixelBuf} PixelBuf
 * @typedef {(canvas: HTMLCanvasElement, buf: { data: Uint8ClampedArray<ArrayBuffer>, w: number, h: number }) => void} Paint
 * @typedef {{ pose: Pose, dir: Dir, frame?: number, held?: string, seated?: boolean, costume?: string | null }} FigureFrame
 */

/** The whole-number scales a piece is shown at: 3 by default in the world, 4 for a small piece alone, 2 for a large one; the camera's zoom (WP-7) uses 1 to 6. */
export const SCALES = Object.freeze([0.5, 1, 2, 3, 4, 5, 6]);

/** The costumes the renderer draws on a figure (render.js drawCostume); any other word is ignored. */
const COSTUMES = ["santa", "witch", "pumpkin", "vampire"];

/** The figure's size in art pixels (the renderer's sheet). */
export const FIGURE_W = CHAR_W;
export const FIGURE_H = CHAR_H;

/** The row of the figure's sheet where the hair starts when it stands (the office scene's HAIR_ROW); seated, the body drops SEAT_DROP rows. */
export const HAIR_ROW = 5 + CHAR_TOP;

/**
 * The row where the hair starts for a pose: a label or a bubble stands over the head, never over the empty rows above it.
 * @param {Pose} pose
 * @param {boolean} [seated]
 * @returns {number}
 */
export function hairRow(pose, seated) {
  return isSeated(pose, seated) ? HAIR_ROW + SEAT_DROP : HAIR_ROW;
}

/**
 * The key frames of a pose, from the renderer's POSE_FRAMES and POSE_DURATION: each frame and the time it starts, and the time the cycle comes back to frame 0.
 * @param {Pose} pose
 * @returns {{ frames: { frame: number, ms: number }[], cycleMs: number }}
 */
export function keyFrames(pose) {
  const n = POSE_FRAMES[pose];
  const each = POSE_DURATION[pose];
  return { frames: Array.from({ length: n }, (_, frame) => ({ frame, ms: frame * each })), cycleMs: n * each };
}

/**
 * A canvas holding `buf` at one canvas pixel per art pixel, shown at `scale`. Decorative: the twin list names what it shows.
 * `paint` puts the buffer on the canvas and is the one thing a test replaces.
 * @param {{ data: Uint8ClampedArray<ArrayBuffer>, w: number, h: number }} buf
 * @param {number} scale
 * @param {{ paint?: Paint }} [deps]
 * @returns {HTMLCanvasElement}
 */
export function artCanvas(buf, scale, { paint = paintOnCanvas } = {}) {
  if (!SCALES.includes(scale)) throw new Error("a piece is shown at 1 to 6 times its size");
  const canvas = document.createElement("canvas");
  canvas.setAttribute("class", `wb-blk-art is-x${scale === 0.5 ? "half" : scale}`);
  canvas.setAttribute("width", String(buf.w));
  canvas.setAttribute("height", String(buf.h));
  canvas.setAttribute("aria-hidden", "true");
  paint(canvas, buf);
  return canvas;
}

/**
 * Paint another picture on a canvas made by `artCanvas`: the node stays, in the page too. A press that starts on it then ends on it and the browser sends the click,
 * which it does not for a node taken out of the page in between (a figure's picture changes several times a second).
 * @param {HTMLCanvasElement} canvas @param {Parameters<Paint>[1]} buf @param {number} scale @param {{ paint?: Paint }} [deps]
 */
export function repaintArt(canvas, buf, scale, { paint = paintOnCanvas } = {}) {
  rescaleArt(canvas, scale);
  // a canvas empties itself when its size is written, so only a new size is
  if (canvas.getAttribute("width") !== String(buf.w)) canvas.setAttribute("width", String(buf.w));
  if (canvas.getAttribute("height") !== String(buf.h)) canvas.setAttribute("height", String(buf.h));
  paint(canvas, buf);
}

/** Show a canvas made by `artCanvas` at another scale (the camera's zoom, WP-7): its class changes, its pixels and its node stay. @param {HTMLCanvasElement} canvas @param {number} scale */
export function rescaleArt(canvas, scale) {
  if (!SCALES.includes(scale)) throw new Error("a piece is shown at 1 to 6 times its size");
  canvas.setAttribute("class", `wb-blk-art is-x${scale === 0.5 ? "half" : scale}`);
}

/**
 * One frame of the renderer's figure for a look, as a canvas at `scale`. A frame past the pose's last wraps round, as in the renderer.
 * @param {Appearance} look
 * @param {FigureFrame} request
 * @param {number} scale
 * @param {{ paint?: Paint }} [deps]
 * @returns {HTMLCanvasElement}
 */
export function figureCanvas(look, request, scale, deps = {}) {
  return artCanvas(figurePixels(look, request), scale, deps);
}

/**
 * The pixels of the frame `figureCanvas` shows.
 * @param {Appearance} look
 * @param {FigureFrame} request
 */
export function figurePixels(look, { pose, dir, frame = 0, held, seated, costume }) {
  const n = POSE_FRAMES[pose];
  const f = ((Math.floor(frame) % n) + n) % n;
  // `held` and `seated` are the renderer's own optional fields (render.js reads req.held and req.seated); the contract's typedef names the four others only
  const request = /** @type {import("../office/art/character/render.js").CharacterFrameRequest} */ (/** @type {unknown} */ ({ appearance: look, dir, pose, frame: f, held, seated,
    ...(costume && COSTUMES.includes(costume) ? { costume } : {}) }));
  return renderCharacter(request).buf;
}

/** Each canvas's context, asked once however often it is painted. @type {WeakMap<HTMLCanvasElement, CanvasRenderingContext2D | null>} */
const contexts = new WeakMap();

/** @type {Paint} */
function paintOnCanvas(canvas, buf) {
  let ctx = contexts.get(canvas);
  if (ctx === undefined) {
    ctx = canvas.getContext ? canvas.getContext("2d") : null;
    contexts.set(canvas, ctx);
  }
  if (ctx) ctx.putImageData(new ImageData(buf.data, buf.w, buf.h), 0, 0);
}
