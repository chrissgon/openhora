// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/render/props.ts (`benchSprite`, `parasolSprite`). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: benchSprite and parasolSprite re-expressed on PixelBuf (aliased; the shadow ellipse by rows); one still picture each, so a bench has no facing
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

// The two park pieces the interface's kit does not draw, at Habblaud's sizes (CITY-LOOK 5.1): the bench, 26 by 14 with its foot at (13, 12), and the garden table
// with a striped parasol and two chairs, 32 by 34 with its foot at (16, 29). Pure: no DOM, no clock, no random.
import { SHADOW, make } from '../decor/kit.js';

/** @typedef {import('../core/pixbuf.js').PixelBuf} PixelBuf */

/**
 * A park bench, 26 by 14, foot (13, 12): two slatted boards on dark legs, with a soft shadow under it.
 * @returns {PixelBuf}
 */
export function bench() {
  return make(26, 14, (b) => {
    b.shadow(13, 12, 11, 2, SHADOW, 0.22);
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
 * A garden table with a striped parasol and two chairs, 32 by 34, foot (16, 29); `seed` picks one of three palettes.
 * @param {number} [seed]
 * @returns {PixelBuf}
 */
export function parasol(seed = 0) {
  const palettes = [['#e8574a', '#f6efe2', '#a83a33'], ['#2fb3a3', '#f6efe2', '#1f8579'], ['#f2b33d', '#fbf4e4', '#c88a1f']];
  const [a, w, dk] = palettes[seed % palettes.length];
  return make(32, 34, (b) => {
    b.shadow(16, 29, 12, 3, SHADOW, 0.24);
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
