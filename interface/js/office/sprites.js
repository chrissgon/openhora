// @ts-check
// The cache of figures: each look, pose, frame and direction is painted once onto its own small surface. The art's renderer is the one source of
// truth for the figure (it draws the left view and the right view is that one flipped), so there is no mirroring when a figure is drawn. The surface
// and the way a buffer becomes image data are given, so a test counts the paints and no browser is needed.

import { appearanceKey } from "./art/character/appearance.js";
import { CHAR_AX, CHAR_AY, CHAR_H, CHAR_W, POSE_FRAMES, renderCharacter } from "./art/character/render.js";

/**
 * @typedef {import("./art/api.js").Appearance} Appearance
 * @typedef {import("./art/api.js").Pose} Pose
 * @typedef {import("./art/api.js").Dir} Dir
 * @typedef {import("./art/core/sprite.js").BufSprite} BufSprite
 * @typedef {{putImageData(data: ImageData, x: number, y: number): void}} PaintContext
 * @typedef {{canvas: any, ctx: PaintContext | null}} Surface
 */

/** The figure's size in art pixels and the anchor, the point on the ground at the centre of its feet (the painter's own numbers). */
export const SPRITE_W = CHAR_W;
export const SPRITE_H = CHAR_H;
export const ANCHOR_X = CHAR_AX;
export const ANCHOR_Y = CHAR_AY;

/**
 * `surface(w, h)` returns {canvas, ctx}; `render` draws one figure into a buffer (the art's renderer by default); `imageData(buf)` makes the image data
 * that goes onto the surface (a browser's ImageData by default).
 * @param {{surface: (w: number, h: number) => Surface, render?: (request: import("./art/api.js").CharacterFrameRequest) => BufSprite,
 *   imageData?: (buf: {data: Uint8ClampedArray<ArrayBuffer>, w: number, h: number}) => ImageData}} deps
 */
export function createSprites({ surface, render = renderCharacter, imageData = (buf) => new ImageData(buf.data, buf.w, buf.h) }) {
  /** @type {Map<string, any>} */
  const cache = new Map();
  let paints = 0;
  return {
    /**
     * The painted surface of a figure. A frame past the pose's last one wraps round, as in the renderer.
     * @param {Appearance} look
     * @param {Pose} pose
     * @param {number} frame
     * @param {Dir} dir
     * @returns {{image: any, w: number, h: number}}
     */
    get(look, pose, frame, dir) {
      const n = POSE_FRAMES[pose];
      const f = ((Math.floor(frame) % n) + n) % n;
      const key = `${appearanceKey(look)}|${pose}|${f}|${dir}`;
      let image = cache.get(key);
      if (!image) {
        const made = surface(SPRITE_W, SPRITE_H);
        const drawn = render({ appearance: look, dir, pose, frame: f });
        if (made.ctx) made.ctx.putImageData(imageData(drawn.buf), 0, 0);
        paints += 1;
        image = made.canvas;
        cache.set(key, image);
      }
      return { image, w: SPRITE_W, h: SPRITE_H };
    },
    /** The size of a figure and its anchor, in art pixels. */
    size() {
      return { w: SPRITE_W, h: SPRITE_H, ax: ANCHOR_X, ay: ANCHOR_Y };
    },
    /** How many figures were painted (a cache hit paints nothing). */
    paints() {
      return paints;
    },
  };
}
