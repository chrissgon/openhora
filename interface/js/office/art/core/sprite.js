// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/art/core/sprite.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; the entries of the regions are held in a constant before their loop.
//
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

// Buffer sprites (pure) and drawing sheets whose origin is the furniture's footprint.
import { TILE } from '../api.js';
/** @typedef {import('../api.js').Rect} Rect */
/** @typedef {import('../api.js').SpriteRectName} SpriteRectName */
import { PixelBuf } from './pixbuf.js';

/** @typedef {Partial<Record<SpriteRectName, Rect>>} Rects */

/**
 * The pure equivalent of a Sprite: a buffer + an anchor + dynamic regions.
 * @typedef {object} BufSprite
 * @property {PixelBuf} buf
 * @property {number} ax
 * @property {number} ay
 * @property {Rects} [rects]
 */

/**
 * @typedef {object} BufFurniture
 * @property {BufSprite} base
 * @property {BufSprite} [front]
 */

/**
 * Sheet for floor furniture: the drawing uses footprint coordinates; (0, 0) is the top
 * left corner of the footprint and (w*TILE, h*TILE) the bottom right. The anchor is the bottom centre.
 * @returns {BufSprite}
 */
export function floorSheet(/** @type {number} */ wTiles, /** @type {number} */ hTiles, /** @type {number} */ up, side = 4, down = 3) {
  const buf = new PixelBuf(wTiles * TILE + side * 2, up + hTiles * TILE + down);
  buf.ox = side;
  buf.oy = up;
  return { buf, ax: side + (wTiles * TILE) / 2, ay: up + hTiles * TILE };
}

/**
 * Sheet for wall items: x = 0 is the left edge of the wall stretch and y = 0 is the baseboard
 * line (the wall face runs from y = -2*TILE to 0). The anchor is the bottom centre of the stretch.
 * @returns {BufSprite}
 */
export function wallSheet(/** @type {number} */ wTiles, side = 2) {
  const up = TILE * 2 + 4;
  const buf = new PixelBuf(wTiles * TILE + side * 2, up + 2);
  buf.ox = side;
  buf.oy = up;
  return { buf, ax: side + (wTiles * TILE) / 2, ay: up };
}

/**
 * Converts a rectangle in drawing coordinates (with the origin) to sprite px.
 * @returns {Rect}
 */
export function rectAt(/** @type {BufSprite} */ s, /** @type {number} */ x, /** @type {number} */ y, /** @type {number} */ w, /** @type {number} */ h) {
  return { x: x + s.buf.ox, y: y + s.buf.oy, w, h };
}

/**
 * Trims the sprite to the visible content, keeping the anchor and the regions.
 * @returns {BufSprite}
 */
export function trim(/** @type {BufSprite} */ s) {
  const b = s.buf.bounds();
  if (!b) return s;
  const buf = s.buf.crop(b.x, b.y, b.w, b.h);
  /**
   * @type {Rects | undefined}
   */
  let rects;
  if (s.rects) {
    rects = {};
    const entries = /** @type {[SpriteRectName, Rect][]} */ (Object.entries(s.rects));
    for (const [k, r] of entries) {
      rects[k] = { x: r.x - b.x, y: r.y - b.y, w: r.w, h: r.h };
    }
  }
  return { buf, ax: s.ax - b.x, ay: s.ay - b.y, rects };
}
