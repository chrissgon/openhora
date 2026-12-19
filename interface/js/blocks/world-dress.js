// @ts-check
// The world's dress (wireframe canvas UB-22 to UB-31): the holiday, season and outdoor pieces, each board drawn as the canvas draws it (the kicker, the
// title, the credit and the note, then each group with its heading, its note and its pictures, each picture with its caption). The pictures are the
// art's own (js/office/art/decor/, painted by code), shown on a canvas at a whole-number scale with crisp pixels; the art is the same in dark and light,
// and only the ground behind it changes. The painter comes from the caller, so this module draws no art itself and reads and sends nothing. A picture
// is an image with its accessible name; it has no control, so it takes no focus.

import { h } from "../dom.js";
import { DRESS_BOARDS } from "./world-dress-copy.js";

/**
 * @typedef {import("./world-dress-copy.js").DressBoard} DressBoard
 * @typedef {import("./world-dress-copy.js").DressCell} DressCell
 * @typedef {{w: number, h: number, data: Uint8ClampedArray}} Pixels
 * @typedef {(piece: string, frame: number, look: string | undefined) => Pixels} Painter
 */

export { DRESS_BOARDS };

/**
 * A picture's pixels enlarged `scale` times, each art pixel a square of `scale` by `scale` (nearest pixel, never smoothed).
 * @param {Pixels} src
 * @param {number} scale
 * @returns {Uint8ClampedArray}
 */
export function scalePixels(src, scale) {
  if (!Number.isInteger(scale) || scale < 1) throw new Error("a picture is shown at a whole-number scale");
  const w = src.w * scale;
  const out = new Uint8ClampedArray(w * src.h * scale * 4);
  for (let y = 0; y < src.h * scale; y++) {
    const sy = Math.floor(y / scale);
    for (let x = 0; x < w; x++) {
      const i = (sy * src.w + Math.floor(x / scale)) * 4;
      const o = (y * w + x) * 4;
      out[o] = src.data[i];
      out[o + 1] = src.data[i + 1];
      out[o + 2] = src.data[i + 2];
      out[o + 3] = src.data[i + 3];
    }
  }
  return out;
}

/**
 * One picture: a canvas of the piece's size times its scale, an image named by the board's words, with its caption under it.
 * @param {DressCell} cell
 * @param {Painter} paint
 */
export function dressCell(cell, paint) {
  const src = paint(cell.piece, cell.frame ?? 0, cell.look);
  const canvas = h("canvas", {
    class: "wb-blk-dress-art", role: "img", "aria-label": cell.alt, width: src.w * cell.scale, height: src.h * cell.scale, "data-piece": cell.piece,
  });
  const ctx = typeof canvas.getContext === "function" ? /** @type {HTMLCanvasElement} */ (canvas).getContext("2d") : null;
  if (ctx) {
    const image = ctx.createImageData(src.w * cell.scale, src.h * cell.scale);
    image.data.set(scalePixels(src, cell.scale));
    ctx.putImageData(image, 0, 0);
  }
  return h("div", { class: "wb-blk-dress-cell" }, canvas, h("p", { class: "wb-blk-dress-cap", text: cell.cap }));
}

/**
 * One board of the world's dress, whole.
 * @param {{board: DressBoard, paint: Painter}} opts
 * @returns {{el: HTMLElement}}
 */
export function createWorldDress({ board, paint }) {
  const el = h("div", { class: "wb-blk wb-blk-dress", "data-board": board.id },
    h("p", { class: "wb-blk-dress-kicker", text: board.kicker }),
    h("h3", { class: "wb-blk-dress-title", text: board.title }),
    h("p", { class: "wb-blk-dress-credit", text: board.credit }),
    h("p", { class: "wb-blk-dress-meta", text: board.meta }),
    ...board.groups.map((group) => h("section", { class: "wb-blk-dress-grp" },
      h("h4", { class: "wb-blk-dress-h", text: group.title }),
      h("p", { class: "wb-blk-dress-note", text: group.note }),
      h("div", { class: "wb-blk-dress-row" }, ...group.cells.map((cell) => dressCell(cell, paint))))),
  );
  return { el };
}
