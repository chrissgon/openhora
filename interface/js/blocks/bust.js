// @ts-check
// An agent's bust (OPEN-3, design-system.md:84): the renderer's own figure, pose "stand", facing down, frame 0, cropped to 20 x 20 art pixels (crop(2, 2, 20, 20), as Habblaud's
// avatarCanvas crops it), its bottom rounded in the art pixels (from the bottom the rows kept are 6, 12, 16 and 18 wide, the new edge closed in the renderer's outline colour),
// and shown whole at 30 px (1.5x). Nothing is drawn, cropped or clipped by hand: the shape is in the art. The look comes from the caller; this module reads and sends nothing.

import { CHAR_TOP, renderCharacter } from "../office/art/character/render.js";
import { parseColor, OUTLINE } from "../office/art/core/color.js";
import { paintOwl } from "../office/carried.js";

/** The bust's size in art pixels, and the size it is shown at, in CSS pixels. */
export const BUST_ART = 20;
export const BUST_SHOWN = 30;

/** The widths of the rows kept at the bottom, from the bottom row up. */
const KEPT = [6, 12, 16, 18];

/**
 * The Reception's look: the owl has no character look, so the lookup of the avatars hands this marker, and `bust` draws the owl in the bust's own frame.
 * It is never given to the character renderer.
 * @type {import("../office/art/character/appearance.js").Appearance}
 */
export const OWL_LOOK = /** @type {any} */ (Object.freeze({ owl: true }));

/**
 * The owl's 20 x 20 frame in art pixels, at the same crop and size as a bust: the maintainer's canvas owl, idle, from column 3 and row 1 (the head and the
 * body, its feet left out), shown at the bust's 30 px (1.5x, pixelated).
 * @returns {import("../office/art/core/pixbuf.js").PixelBuf}
 */
export function owlBuf() {
  return paintOwl({}).crop(3, 2, BUST_ART, BUST_ART);
}

/**
 * The 20 x 20 bust of a look, as a pixel buffer: the crop, then the rounded bottom.
 * @param {import("../office/art/character/appearance.js").Appearance} look
 * @returns {import("../office/art/core/pixbuf.js").PixelBuf}
 */
export function bustBuf(look) {
  const buf = renderCharacter({ appearance: look, dir: "down", pose: "stand", frame: 0 }).buf.crop(2, 2 + CHAR_TOP, BUST_ART, BUST_ART);
  const edge = parseColor(OUTLINE);
  // 1) keep a centred run in each of the bottom rows, and remember which opaque pixels went
  /** @type {Set<number>} */
  const removed = new Set();
  KEPT.forEach((kept, up) => {
    const y = BUST_ART - 1 - up;
    const from = (BUST_ART - kept) / 2;
    for (let x = 0; x < BUST_ART; x++) {
      if (x >= from && x < from + kept) continue;
      const i = (y * BUST_ART + x) * 4;
      if (buf.data[i + 3] > 0) removed.add(y * BUST_ART + x);
      buf.data[i + 3] = 0;
    }
  });
  // 2) close the new edge: a kept pixel that borders a removed one, or the bottom edge, takes the outline colour
  /** @type {number[]} */
  const closing = [];
  for (let y = BUST_ART - KEPT.length - 1; y < BUST_ART; y++) {
    for (let x = 0; x < BUST_ART; x++) {
      if (buf.data[(y * BUST_ART + x) * 4 + 3] === 0) continue;
      const bordersRemoved = [[x - 1, y], [x + 1, y], [x, y - 1], [x, y + 1]].some(([nx, ny]) => nx >= 0 && nx < BUST_ART && ny >= 0 && ny < BUST_ART && removed.has(ny * BUST_ART + nx));
      if (bordersRemoved || y === BUST_ART - 1) closing.push(y * BUST_ART + x);
    }
  }
  for (const at of closing) {
    const i = at * 4;
    buf.data[i] = edge[0]; buf.data[i + 1] = edge[1]; buf.data[i + 2] = edge[2]; buf.data[i + 3] = 255;
  }
  return buf;
}

/**
 * The bust as a canvas of 20 x 20 art pixels, which its stylesheet shows at 30 px with pixelated rendering. `paint` puts a buffer on a canvas and is the one thing a test replaces.
 * @param {import("../office/art/character/appearance.js").Appearance} look
 * @param {{ paint?: (canvas: HTMLCanvasElement, buf: import("../office/art/core/pixbuf.js").PixelBuf) => void }} [deps]
 * @returns {HTMLCanvasElement}
 */
export function bust(look, { paint = paintOnCanvas } = {}) {
  const canvas = document.createElement("canvas");
  canvas.setAttribute("class", "wb-blk-avatar-art wb-blk-bust");
  canvas.setAttribute("width", String(BUST_ART));
  canvas.setAttribute("height", String(BUST_ART));
  canvas.setAttribute("aria-hidden", "true");
  paint(canvas, look === OWL_LOOK ? owlBuf() : bustBuf(look));
  return canvas;
}

/** @param {HTMLCanvasElement} canvas @param {import("../office/art/core/pixbuf.js").PixelBuf} buf */
function paintOnCanvas(canvas, buf) {
  const ctx = canvas.getContext ? canvas.getContext("2d") : null;
  if (ctx) ctx.putImageData(new ImageData(buf.data, buf.w, buf.h), 0, 0);
}
