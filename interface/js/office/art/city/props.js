// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/render/props.ts (`benchSprite`, `parasolSprite`, `bushSprite`, `rockSprite`, `canopy`, `shadowEllipse`). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: benchSprite, parasolSprite (as `cafeTable`), bushSprite and rockSprite re-expressed on PixelBuf (aliased; the shadow ellipse by rows; the canopy's `Painter` is the PixelBuf itself); one still picture each, so a bench has no facing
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

// The park pieces that neither the wireframes nor the interface's kit draw, Habblaud's pictures at his sizes (CITY-LOOK 5.1): the bench, 26 by 14 with its foot at
// (13, 12), the garden table with a striped parasol and two chairs, 32 by 34 with its foot at (16, 29), the low bush, 22 by 16 with its foot at (11, 14), and the rock,
// 16 by 12 with its foot at (8, 11). Pure: no DOM, no clock, no random.
import { make } from '../decor/kit.js';
import { mulberry32 } from '../core/rng.js';

/** @typedef {import('../core/pixbuf.js').PixelBuf} PixelBuf */

/**
 * Habblaud's shadowEllipse (props.ts): one row per y, half-width round(rx * sqrt(1 - y^2 / ry^2)), one alpha, the colour rgba(28,36,52).
 * @param {PixelBuf} b
 * @param {number} cx
 * @param {number} cy
 * @param {number} rx
 * @param {number} ry
 * @param {number} a
 */
function shadowEllipse(b, cx, cy, rx, ry, a) {
  const c = `rgba(28,36,52,${a})`;
  for (let y = -ry; y <= ry; y++) {
    const half = Math.round(rx * Math.sqrt(Math.max(0, 1 - (y * y) / (ry * ry))));
    b.rect(cx - half, cy + y, half * 2, 1, c);
  }
}

/**
 * A park bench, 26 by 14, foot (13, 12): two slatted boards on dark legs, with a soft shadow under it.
 * @returns {PixelBuf}
 */
export function bench() {
  return make(26, 14, (b) => {
    shadowEllipse(b, 13, 12, 11, 2, 0.22);
    b.rect(3, 8, 2, 4, '#2e3648');
    b.rect(21, 8, 2, 4, '#2e3648');
    b.rect(1, 1, 24, 3, '#7a5232');
    b.rect(1, 6, 24, 3, '#7a5232');
    b.rect(1, 1, 24, 1, '#a0703f');
    b.rect(1, 6, 24, 1, '#a0703f');
    b.rect(1, 8, 24, 1, '#5b3c25');
    b.rect(1, 3, 24, 1, '#5b3c25');
  });
}

/**
 * A garden table with a striped parasol and two chairs (Habblaud's `parasolSprite`), 32 by 34, foot (16, 29); `seed` picks one of three palettes. The wireframes
 * have no such piece (their patio umbrella is `street.js` `umbrella()`).
 * @param {number} [seed]
 * @returns {PixelBuf}
 */
export function cafeTable(seed = 0) {
  const palettes = [['#e8574a', '#f6efe2', '#a83a33'], ['#2fb3a3', '#f6efe2', '#1f8579'], ['#f2b33d', '#fbf4e4', '#c88a1f']];
  const [a, w, dk] = palettes[seed % palettes.length];
  return make(32, 34, (b) => {
    shadowEllipse(b, 16, 29, 12, 3, 0.24);
    b.rect(2, 24, 6, 5, '#5b3c25');
    b.rect(24, 24, 6, 5, '#5b3c25');
    b.rect(2, 24, 6, 2, '#a0703f');
    b.rect(24, 24, 6, 2, '#a0703f');
    b.rect(10, 24, 12, 5, '#d8dde3');
    b.rect(10, 24, 12, 2, '#f4f6f8');
    b.rect(10, 28, 12, 1, '#8d96a3');
    b.rect(15, 11, 2, 14, '#4a5468');
    for (let y = 0; y <= 15; y++) for (let x = 0; x < 32; x++) {
      const dx = (x - 15.5) / 14.5;
      const dy = (y - 8) / 7.5;
      const d = Math.abs(dx) + Math.abs(dy) * 0.55 + Math.hypot(dx, dy) * 0.45;
      if (d > 1) continue;
      const gore = Math.floor(((Math.atan2(y - 8, x - 15.5) + Math.PI) / (Math.PI * 2)) * 8) % 2;
      b.set(x, y, d > 0.86 ? dk : gore ? (y < 7 ? '#ffffff' : w) : y < 7 ? a : dk);
    }
    b.set(15, 8, '#2e3648');
    b.set(16, 8, '#2e3648');
  });
}

/**
 * Habblaud's `canopy`: a round crown of overlapping circles shaded from the top left, with an outline pixel on every edge.
 * @param {PixelBuf} b @param {() => number} rng @param {number} cx @param {number} cy @param {number} r @param {string[]} tones @param {string} outline
 */
function canopy(b, rng, cx, cy, r, tones, outline) {
  /** @type {[number, number, number][]} */
  const blobs = [[cx, cy, r]];
  for (let i = 0; i < 4; i++) {
    const a = rng() * Math.PI * 2;
    const d = r * (0.35 + rng() * 0.35);
    blobs.push([cx + Math.cos(a) * d, cy + Math.sin(a) * d * 0.8, r * (0.55 + rng() * 0.25)]);
  }
  const inside = (/** @type {number} */ x, /** @type {number} */ y) => blobs.some(([bx, by, br]) => (x - bx) ** 2 + (y - by) ** 2 <= br * br);
  const x0 = Math.floor(cx - r * 1.8);
  const x1 = Math.ceil(cx + r * 1.8);
  const y0 = Math.floor(cy - r * 1.6);
  const y1 = Math.ceil(cy + r * 1.6);
  for (let y = y0; y <= y1; y++) {
    for (let x = x0; x <= x1; x++) {
      if (!inside(x + 0.5, y + 0.5)) continue;
      const edge = !inside(x - 0.5, y + 0.5) || !inside(x + 1.5, y + 0.5) || !inside(x + 0.5, y - 0.5) || !inside(x + 0.5, y + 1.5);
      if (edge) {
        b.set(x, y, outline);
        continue;
      }
      const nx = (x - cx) / r;
      const ny = (y - cy) / r;
      const light = -nx * 0.45 - ny * 0.75 + (rng() - 0.5) * 0.55;
      const k = light > 0.55 ? 3 : light > 0.05 ? 2 : light > -0.5 ? 1 : 0;
      b.set(x, y, tones[k]);
    }
  }
}

/**
 * A low bush (Habblaud's `bushSprite`), 22 by 16, foot (11, 14); `seed` shapes the crown and may add a few small flowers.
 * @param {number} [seed]
 * @returns {PixelBuf}
 */
export function bush(seed = 0) {
  const rng = mulberry32(seed);
  return make(22, 16, (b) => {
    shadowEllipse(b, 11, 14, 9, 2, 0.22);
    canopy(b, rng, 11, 9, 6, ['#34663f', '#47864c', '#62a45a', '#8cc66f'], '#264a36');
    if (rng() < 0.6) {
      const col = ['#f2d14b', '#f28aa5', '#ffffff'][Math.floor(rng() * 3)];
      for (let i = 0; i < 4; i++) b.set(6 + Math.floor(rng() * 10), 5 + Math.floor(rng() * 6), col);
    }
  });
}

/**
 * A grey rock (Habblaud's `rockSprite`), 16 by 12, foot (8, 11); `seed` shapes it.
 * @param {number} [seed]
 * @returns {PixelBuf}
 */
export function rock(seed = 0) {
  const rng = mulberry32(seed);
  return make(16, 12, (b) => canopy(b, rng, 8, 7, 4, ['#7d8590', '#959da8', '#b3bac4', '#d3d8de'], '#4d5562'));
}
