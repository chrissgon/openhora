// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/city/facade.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: drawn at 108 by 15 + 14n + 24 art px instead of 192 by 26 + 11n + 30, every measure re-derived (ART-CITY fix1 section 1); one PixelBuf instead of a canvas and a glow canvas; the glow layer, the "+N" sign, the closed sign, the online and away state, the fire escape, the AC units on the wall, the bikes, the antenna, the back's roof sign and the pixel text are not ported; the wall is clipped to the facade; lit windows come from `lit` (0..8), not from agents; the theme moved to city/dresses.js; the style names translated; Habblaud's linear shade kept as the private `tone`, since color.js's shade shifts hue.; (CITY-WORLD, CW2a) generalised to a front elevation of any width over the interior's footprint: the 108 px coordinates are rewritten to the footprint's metrics (`paintBuildingFacade`), and it returns the mip `m`; (CITY-LOOK, CL3) the top of the facade (a thin roof band over a painted back yard, A4), the units' own contrast, the snow without a veil, the cornice kinds, the window recess, the plinth, the canopy and wall lamps, the ground-storey kinds, the side depth and the sign's outline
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

// The facade of one project's building in the city: a procedural pixel-art front or back, 108 art px wide plus a 4 px shadow in the alley, 1 to 4 floors high,
// in one of ten wall styles chosen by the project's id. Painted once into a PixelBuf (no DOM, no clock, no random but the seeded mulberry32), so a facade
// is the same every time. `lit` (0 to 8 eighths) is the night hook: this package always paints day.
import { make } from '../decor/kit.js';
import { hash32, mulberry32 } from '../core/rng.js';
import { ramp } from '../core/color.js';
import { PixelBuf } from '../core/pixbuf.js';
import { spriteMip } from './mip.js';
import { dressOfId } from './dresses.js';
import { paintOps } from './surface.js';
import { yardRows } from '../../city/sizes.js';

/**
 * What a dress hook is given: the old facade's spec, and for a facade over a footprint (`paintBuildingFacade`) also its width `w` and its metrics `g`.
 * `units` are the rooftop units of a facade over a footprint (`roofUnits`), which a dress hook must not paint over.
 * @typedef {{ side: 'front' | 'back', variant: number, style: number, drawn: number, height: number, litLevel: number, lit: number[], w?: number, g?: FacadeMetrics, units?: RoofUnit[] }} FacadeSpec
 */
/**
 * The rows of a facade over a footprint, in world px from its top: the roof (band and yard) `[0, cornice)`, the cornice `[cornice, cornice + CORNICE)`, the upper storeys
 * (`storeys`, the top of each, from the lowest up) and the ground storey `[ground, 464)`; `doorX` is the door's left edge. Above the cornice (CITY-LOOK, 8.2):
 * `yard` rows of back yard, then the roof band from `roof` (40 rows, or none for four storeys); `coping` is the first row of the
 * roof's coping, where snow lies, and `membrane` the rows `[from, to)` of the roof's membrane, which the units stand on, or null when there is none.
 * @typedef {{ w: number, n: number, cornice: number, storeys: number[], ground: number, doorX: number, doorY: number, bays: number, yard: number,
 *   roof: number, coping: number, membrane: [number, number] | null }} FacadeMetrics
 */
/**
 * A rooftop unit: its kind (0 air-conditioning box, 1 stair bulkhead, 2 water tank, 3 skylight row), its box, the rows of its front face, its top colour, the rect of its
 * front face (what F2 measures) and the rect a snow cap lies on.
 * @typedef {{ kind: number, x: number, y: number, w: number, h: number, front: number, top: string, face: { x: number, y: number, w: number, h: number }, cap: { x: number, y: number, w: number, h: number, round?: boolean } }} RoofUnit
 */
/** @typedef {{ name: string, wall: [string, string, string, string], pattern: 'brick' | 'panel' | 'stucco' | 'glass' | 'stone', trim: [string, string], roof: [string, string], accent: [string, string], frame: string }} FacadeStyle */

export const FACADE = Object.freeze({ w: 108, shadow: 4, roof: 15, floor: 14, ground: 24, maxFloors: 4, cols: 4, winX: 12, winPitch: 24, winW: 12, winH: 6 });
export const FACADE_VARIANTS = 40;
export const LIT_LEVELS = 8;
export const OUTLINE = '#2e3648';
export const WARM = Object.freeze(['#c98f3c', '#f2c66b', '#ffe3a0', '#fff4d2']);
export const GLASS = Object.freeze(['#1f3550', '#2b4868', '#3c5f84', '#7fa6cc']);

/** @type {readonly FacadeStyle[]} */
export const FACADE_STYLES = Object.freeze([
  { name: 'brick', wall: ['#7c3a2c', '#9c4935', '#b45a42', '#c87256'], pattern: 'brick', trim: ['#cfc3b0', '#ece4d6'], roof: ['#5d6470', '#7a828e'], accent: ['#2f6fa8', '#4f93cf'], frame: '#3a2a26' },
  { name: 'light brick', wall: ['#9a7656', '#b48c66', '#c9a27a', '#dcb990'], pattern: 'brick', trim: ['#e6ddd0', '#f6f1e8'], roof: ['#646a74', '#848a94'], accent: ['#1f7f75', '#2fa597'], frame: '#4a3a2c' },
  { name: 'concrete', wall: ['#6f7884', '#87909c', '#9ea7b2', '#b9c1ca'], pattern: 'panel', trim: ['#d6dce3', '#eef1f4'], roof: ['#4b525c', '#666d78'], accent: ['#d98a2b', '#f2a33a'], frame: '#2e3648' },
  { name: 'stucco', wall: ['#c9c0b0', '#ddd5c6', '#ece6da', '#f8f4ec'], pattern: 'stucco', trim: ['#a8977c', '#c4b49a'], roof: ['#6f665e', '#8e857b'], accent: ['#a8322a', '#cf4a3c'], frame: '#4a4038' },
  { name: 'glass', wall: ['#3f6f96', '#5587b0', '#6fa3c9', '#9cc6e4'], pattern: 'glass', trim: ['#cdd8e2', '#eef3f7'], roof: ['#353d48', '#4c5562'], accent: ['#7451b8', '#9a78dc'], frame: '#e8eef4' },
  { name: 'dark brick', wall: ['#3e3433', '#4f4241', '#5f5150', '#73625f'], pattern: 'brick', trim: ['#bdae98', '#d8ccb8'], roof: ['#383b42', '#50545c'], accent: ['#c8902a', '#e8b04a'], frame: '#1f1a1a' },
  { name: 'green panel', wall: ['#3a6e6a', '#467f7b', '#559491', '#6caba7'], pattern: 'panel', trim: ['#dfe9e7', '#f3f8f7'], roof: ['#3f4a53', '#58646e'], accent: ['#d8603f', '#f07c5a'], frame: '#24403e' },
  { name: 'sandstone', wall: ['#b39b74', '#c6ae86', '#d8c39d', '#e8d6b4'], pattern: 'stone', trim: ['#7f6a4c', '#9c8562'], roof: ['#675e52', '#83796b'], accent: ['#2f66b8', '#3f7fd8'], frame: '#4a3d2c' },
  { name: 'navy', wall: ['#1f2c4a', '#283a5e', '#314870', '#3d5884'], pattern: 'panel', trim: ['#d58a24', '#f2a33a'], roof: ['#262b36', '#3a404c'], accent: ['#d58a24', '#f2a33a'], frame: '#141b30' },
  { name: 'mint', wall: ['#7fae96', '#93bea8', '#a9cdb8', '#c3dfcd'], pattern: 'stucco', trim: ['#f0ece2', '#fbf9f4'], roof: ['#5f6871', '#7b848d'], accent: ['#c95e8e', '#e47aa8'], frame: '#3d5a4c' },
]);

/** @param {string} c @returns {[number, number, number]} */
function hexRgb(c) {
  const n = parseInt(c.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

/** @param {number} r @param {number} g @param {number} b */
function toHex(r, g, b) {
  const v = (/** @type {number} */ x) => Math.max(0, Math.min(255, Math.round(x))).toString(16).padStart(2, '0');
  return `#${v(r)}${v(g)}${v(b)}`;
}

/**
 * Darkens (k < 0) or lightens (k > 0) a hex colour in a straight line, as the source does. (color.js's `shade` shifts the hue, so it is not used here.)
 * @param {string} c @param {number} k
 */
function tone(c, k) {
  const [r, g, b] = hexRgb(c);
  if (k < 0) return toHex(r * (1 + k), g * (1 + k), b * (1 + k));
  return toHex(r + (255 - r) * k, g + (255 - g) * k, b + (255 - b) * k);
}

/** @param {string} c @param {number} k */
function lighten(c, k) {
  return tone(c, Math.abs(k));
}

/** The floors drawn for a project's count: 1 to 4 (a value that is not a finite number counts as 1). @param {number} floors */
export function drawnOf(floors) {
  const n = Number.isFinite(floors) ? Math.floor(floors) : 1;
  return Math.max(1, Math.min(FACADE.maxFloors, n));
}

/** The sprite's height in art px for `floors` floors: 35, 44, 53 or 62. @param {number} floors */
export function facadeHeight(floors) {
  return FACADE.roof + drawnOf(floors) * FACADE.floor + FACADE.ground;
}

/**
 * The order in which the windows light, shuffled by the variant (a seeded Fisher-Yates).
 * @param {number} variant @param {number} count
 */
export function windowOrder(variant, count) {
  const order = Array.from({ length: count }, (_, i) => i);
  const rng = mulberry32((variant * 2654435761) >>> 0);
  for (let i = count - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1));
    [order[i], order[j]] = [order[j], order[i]];
  }
  return order;
}

/**
 * What the facade shows of a building: its look from the seed, its floors, and the windows lit at `lit` eighths.
 * @param {{ floors: number, lit?: number }} b @param {'front' | 'back'} side @param {number} seed
 * @returns {FacadeSpec}
 */
export function facadeSpec({ floors, lit = 0 }, side, seed) {
  const drawn = drawnOf(floors);
  const variant = (seed >>> 0) % FACADE_VARIANTS;
  const style = variant % FACADE_STYLES.length;
  const height = facadeHeight(drawn);
  const litLevel = Math.max(0, Math.min(LIT_LEVELS, Math.round(lit)));
  const count = drawn * FACADE.cols;
  const lights = windowOrder(variant, count).slice(0, Math.round((count * litLevel) / LIT_LEVELS));
  return { side, variant, style, drawn, height, litLevel, lit: lights };
}

/** The window i of a building with `drawn` floors, i counting from the ground floor's west window. @param {number} drawn @param {number} i */
export function windowRect(drawn, i) {
  const col = i % FACADE.cols;
  const fromBottom = Math.floor(i / FACADE.cols);
  const k = drawn - 1 - fromBottom;
  return { x: FACADE.winX + col * FACADE.winPitch, y: FACADE.roof + k * FACADE.floor + 3, w: FACADE.winW, h: FACADE.winH };
}

/** The key of a painted facade. @param {FacadeSpec} m */
export function facadeKey(m) {
  return `${m.side}|${m.variant}|${m.drawn}|${m.litLevel}`;
}

/**
 * @param {PixelBuf} b @param {FacadeStyle} st @param {number} x @param {number} y @param {number} w @param {number} h @param {() => number} rng
 */
function paintWall(b, st, x, y, w, h, rng) {
  const [d, base, l, hl] = st.wall;
  b.rect(x, y, w, h, base);
  switch (st.pattern) {
    case 'brick':
      for (let yy = y; yy < y + h; yy += 3) {
        const off = ((yy - y) / 3) % 2 === 0 ? 0 : 3;
        b.rect(x, yy + 2, w, 1, d);
        for (let xx = x + off; xx < x + w; xx += 6) {
          b.rect(xx, yy, 1, 2, d);
          const r = rng();
          if (r < 0.18) b.rect(xx + 1, yy, 5, 2, l);
          else if (r < 0.26) b.rect(xx + 1, yy, 5, 2, tone(base, -0.06));
        }
      }
      break;
    case 'panel':
      for (let xx = x; xx < x + w; xx += 24) b.rect(xx, y, 1, h, d);
      for (let yy = y + 6; yy < y + h; yy += 14) b.rect(x, yy, w, 1, tone(base, -0.05));
      b.rect(x, y, w, 1, l);
      break;
    case 'stucco':
      for (let i = 0; i < (w * h) / 40; i++) {
        const px = x + Math.floor(rng() * w);
        const py = y + Math.floor(rng() * h);
        b.rect(px, py, 1, 1, rng() < 0.5 ? l : tone(base, -0.04));
      }
      break;
    case 'stone':
      for (let yy = y; yy < y + h; yy += 5) {
        b.rect(x, yy + 4, w, 1, d);
        const off = ((yy - y) / 5) % 2 === 0 ? 0 : 7;
        for (let xx = x + off; xx < x + w; xx += 14) {
          b.rect(xx, yy, 1, 4, d);
          if (rng() < 0.3) b.rect(xx + 1, yy, 13, 1, hl);
        }
      }
      break;
    case 'glass':
      // a curtain wall: the glass is the wall, with light bands and a mullion at every window
      b.rect(x, y, w, h, st.wall[1]);
      for (let yy = y; yy < y + h; yy++) if ((yy - y) % 14 < 3) b.rect(x, yy, w, 1, st.wall[2]);
      for (let xx = x + 5; xx < x + w; xx += 24) b.rect(xx, y, 1, h, st.frame);
      // the sky's diagonal reflection
      for (let i = 0; i < h; i++) b.rect(x + ((i * 2 + 36) % (w + 36)) - 18, y + i, 9, 1, 'rgba(255,255,255,0.12)');
      break;
  }
}

/** @param {PixelBuf} b @param {FacadeStyle} st @param {number} x @param {number} y @param {boolean} lit @param {number} v */
function paintWindow(b, st, x, y, lit, v) {
  const glass = st.pattern === 'glass';
  if (!glass) {
    b.rect(x - 1, y - 1, 14, 8, st.frame);
    b.rect(x - 1, y + 7, 14, 1, st.trim[1]);
  }
  if (lit) {
    b.rect(x, y, 12, 6, WARM[2]);
    b.rect(x, y, 12, 1, WARM[3]);
    b.rect(x, y + 5, 12, 1, WARM[1]);
    b.rect(x + 1 + (v % 4), y + 3, 3, 1, '#5fb8f0');
  } else {
    b.rect(x, y, 12, 6, GLASS[1]);
    b.rect(x, y, 12, 1, GLASS[0]);
    b.rect(x, y + 5, 12, 1, GLASS[2]);
    b.rect(x + 1 + (v % 3), y + 1, 1, 3, GLASS[3]);
    if (v === 4) b.rect(x + 1, y, 10, 3, '#c9cfd9');
  }
  b.rect(x + 6, y, 1, 6, glass ? st.frame : tone(st.frame, 0.1));
}

/** The ground floor of a front: the shop band, its sign, two shop windows with awnings, the door, lamps, step and pots. @param {PixelBuf} b @param {FacadeStyle} st @param {number} H @param {boolean} on */
function paintStorefront(b, st, H, on) {
  const gt = H - 24;
  b.rect(0, gt, 108, 24, st.trim[0]);
  b.rect(0, gt, 108, 1, st.trim[1]);
  b.rect(0, gt + 1, 108, 1, tone(st.trim[0], -0.2));
  // the sign: no text, the label names the building
  b.rect(34, gt + 2, 40, 6, OUTLINE);
  b.rect(35, gt + 3, 38, 4, st.accent[0]);
  b.rect(35, gt + 3, 38, 1, st.accent[1]);
  const vy = gt + 12;
  const vh = 8;
  for (const [x0, x1] of [[6, 38], [70, 102]]) {
    b.rect(x0 - 1, vy - 1, x1 - x0 + 2, vh + 2, OUTLINE);
    if (on) {
      b.rect(x0, vy, x1 - x0, vh, WARM[2]);
      b.rect(x0, vy, x1 - x0, 1, WARM[3]);
      b.rect(x0, vy + vh - 1, x1 - x0, 1, WARM[1]);
    } else {
      b.rect(x0, vy, x1 - x0, vh, GLASS[1]);
      b.rect(x0, vy, x1 - x0, 1, GLASS[0]);
      for (let x = x0 + 3; x < x1; x += 13) b.rect(x, vy + 1, 1, vh - 2, GLASS[2]);
    }
    for (let x = x0 + 11; x < x1 - 1; x += 11) b.rect(x, vy, 1, vh, st.frame === '#e8eef4' ? '#cdd8e2' : OUTLINE);
    // the awning
    b.rect(x0 - 1, vy - 4, x1 - x0 + 2, 3, st.accent[0]);
    for (let x = x0; x < x1; x += 4) b.rect(x, vy - 4, 2, 3, st.accent[1]);
  }
  // the door, two leaves in an outline
  b.rect(44, gt + 9, 20, 14, OUTLINE);
  for (const x of [45, 55]) {
    b.rect(x, gt + 10, 8, 12, on ? '#f6dd9a' : GLASS[1]);
    b.rect(x, gt + 10, 8, 1, on ? WARM[3] : GLASS[0]);
    b.rect(x + 1, gt + 11, 1, 10, on ? '#fff6dc' : GLASS[3]);
    b.rect(x === 45 ? 51 : 56, gt + 15, 1, 3, '#c9cfd9');
  }
  b.rect(41, gt + 12, 1, 3, on ? '#fff1b8' : '#8b95a3');
  b.rect(66, gt + 12, 1, 3, on ? '#fff1b8' : '#8b95a3');
  // the step and the plinth
  b.rect(41, gt + 22, 26, 1, '#c9cdd3');
  b.rect(0, gt + 23, 108, 1, tone(st.trim[0], -0.25));
  // the plant pots by the door
  for (const x of [34, 70]) {
    b.rect(x, H - 5, 4, 4, '#c97a4a');
    b.rect(x - 1, H - 9, 6, 4, '#3f8550');
    b.rect(x, H - 10, 4, 1, '#5aa45d');
  }
}

/** The ground floor of a back: high windows, the service door, two bins. @param {PixelBuf} b @param {FacadeStyle} st @param {number} H @param {boolean} on */
function paintServiceGround(b, st, H, on) {
  const gt = H - 24;
  b.rect(0, gt, 108, 1, tone(st.wall[0], -0.1));
  for (const x of [12, 84]) {
    b.rect(x - 1, gt + 4, 14, 6, st.frame);
    b.rect(x, gt + 5, 12, 4, on ? WARM[2] : GLASS[1]);
    b.rect(x, gt + 5, 12, 1, on ? WARM[3] : GLASS[0]);
  }
  b.rect(45, gt + 8, 18, 16, OUTLINE);
  b.rect(46, gt + 9, 16, 14, '#7d8794');
  b.rect(46, gt + 9, 16, 1, '#a9b2bd');
  b.rect(49, gt + 12, 10, 1, '#5f6875');
  b.rect(58, gt + 15, 1, 3, '#d9dee4');
  b.rect(51, gt + 5, 6, 1, on ? '#fff1b8' : '#8b95a3');
  /** @type {[number, string][]} */
  const bins = [[22, '#3f7f4f'], [31, '#2f5f9e']];
  for (const [x, c] of bins) {
    b.rect(x - 1, gt + 14, 9, 9, OUTLINE);
    b.rect(x, gt + 15, 7, 8, c);
    b.rect(x, gt + 15, 7, 1, lighten(c, 0.2));
  }
  b.rect(0, gt + 23, 108, 1, tone(st.trim[0], -0.25));
}

/** The roof: its slab and gravel, the eave, and two pieces of equipment. @param {PixelBuf} b @param {FacadeStyle} st @param {'front' | 'back'} side @param {boolean} on @param {() => number} rng */
function paintRoof(b, st, side, on, rng) {
  b.rect(0, 0, 108, 8, OUTLINE);
  b.rect(1, 1, 106, 7, st.roof[1]);
  b.rect(2, 2, 104, 5, st.roof[0]);
  for (let i = 0; i < 80; i++) {
    const x = 2 + Math.floor(rng() * 104);
    const y = 2 + Math.floor(rng() * 5);
    b.rect(x, y, 1, 1, rng() < 0.5 ? st.roof[1] : tone(st.roof[0], -0.12));
  }
  b.rect(0, 8, 108, 6, st.trim[0]);
  b.rect(0, 8, 108, 1, st.trim[1]);
  b.rect(0, 13, 108, 1, tone(st.trim[0], -0.3));
  b.rect(0, 14, 108, 1, 'rgba(28,36,52,0.35)');
  for (const sx of side === 'front' ? [9, 60] : [6, 78]) {
    const r = rng();
    const x = sx + Math.floor(rng() * 9);
    if (r < 0.35) {
      b.rect(x, 0, 7, 8, OUTLINE);
      b.rect(x + 1, 1, 5, 6, '#9aa6b4');
      b.rect(x + 1, 1, 5, 1, '#c3ccd6');
    } else if (r < 0.7) {
      b.rect(x, 2, 9, 6, OUTLINE);
      b.rect(x + 1, 3, 7, 4, '#d4dae1');
      b.rect(x + 3, 4, 3, 2, '#8b95a3');
    } else {
      b.rect(x, 2, 10, 6, OUTLINE);
      b.rect(x + 1, 3, 8, 4, on ? '#9cc6e4' : '#3c5f84');
      b.rect(x + 1, 3, 8, 1, '#c8e2f4');
      b.rect(x + 4, 3, 1, 4, OUTLINE);
    }
  }
}

/** The striped awning of the entrance, seen from above on a back's roof edge. @param {PixelBuf} b @param {FacadeStyle} st @param {boolean} on */
function paintEntranceFromAbove(b, st, on) {
  b.rect(39, 0, 30, 6, OUTLINE);
  for (let x = 0; x < 28; x++) b.rect(40 + x, 0, 1, 5, Math.floor(x / 3) % 2 === 0 ? st.accent[1] : '#f6efe2');
  b.rect(40, 0, 28, 1, 'rgba(255,255,255,0.35)');
  b.set(42, 2, on ? '#fff1b8' : '#8b95a3');
  b.set(65, 2, on ? '#fff1b8' : '#8b95a3');
}

/**
 * The facade's pixels: 112 wide (the building and its shadow in the alley) and `m.height` high. `decor` is the city dress's facade hook, drawn last.
 * @param {FacadeSpec} m
 * @param {((b: PixelBuf, m: FacadeSpec) => void) | null} [decor]
 * @returns {PixelBuf}
 */
export function paintFacade(m, decor = null) {
  const H = m.height;
  const st = FACADE_STYLES[m.style];
  const on = m.litLevel > 0;
  const rng = mulberry32(((m.variant + 1) * 0x9e3779b1) >>> 0);
  return make(FACADE.w + FACADE.shadow, H, (b) => {
    paintWall(b, st, 0, 15, 108, H - 15, rng);
    // the wall's highlights never paint into the alley
    b.clearRect(108, 15, 4, H - 15);
    b.rect(108, 4, 4, H - 4, 'rgba(28,36,52,0.22)');
    b.rect(108, 7, 1, H - 7, 'rgba(28,36,52,0.12)');
    for (let k = 0; k <= m.drawn; k++) b.rect(0, 15 + k * 14 - 1, 108, 1, st.pattern === 'glass' ? st.trim[0] : tone(st.wall[0], -0.08));
    b.rect(0, 15, 3, H - 15, st.trim[0]);
    b.rect(105, 15, 3, H - 15, st.trim[0]);
    b.rect(0, 15, 1, H - 15, st.trim[1]);
    for (let i = 0; i < m.drawn * FACADE.cols; i++) {
      const r = windowRect(m.drawn, i);
      paintWindow(b, st, r.x, r.y, m.lit.includes(i), (m.variant * 31 + i) % 7);
    }
    if (m.side === 'front') paintStorefront(b, st, H, on);
    else paintServiceGround(b, st, H, on);
    paintRoof(b, st, m.side, on, rng);
    if (m.side === 'back') paintEntranceFromAbove(b, st, on);
    if (decor) decor(b, m);
  });
}

// ------------------------------------------------------------------ the facade over a footprint (CITY-WORLD, 3.6; CITY-LOOK, 8)

/** The metrics of a facade over a footprint, in world px: the picture is always `w` by 464, the footprint's size (3.6). The height is the project's floors (decision A3 of 2026-12-22): `n = floors` storeys, 1 to 4, with the roof band and the yard above it. */
export const BUILDING = Object.freeze({ h: 464, ground: 112, storey: 84, cornice: 16, bay: 64, winW: 28, winH: 40, doorW: 36, doorH: 40, doorX: 238, maxStoreys: 4 });

/** The rows of the roof band (8.2): the coping, the membrane, the parapet's shadow on it and the parapet's face; 40 in all. */
export const ROOF_BAND = Object.freeze({ coping: 3, membrane: 26, shadow: 3, face: 8, total: 40 });

/**
 * The rows of a facade of `w` px and `floors` floors, with the roof band and the yard above the cornice.
 * @param {number} w @param {number} floors @param {number} [entranceX]
 * @returns {FacadeMetrics}
 */
export function facadeMetrics(w, floors, entranceX = BUILDING.doorX) {
  const n = drawnOf(floors);
  const ground = BUILDING.h - BUILDING.ground;
  const cornice = ground - n * BUILDING.storey - BUILDING.cornice;
  const storeys = Array.from({ length: n }, (_, k) => ground - (k + 1) * BUILDING.storey);
  let roof = cornice;
  let coping = cornice;
  /** @type {[number, number] | null} */
  let membrane = null;
  if (cornice > 0) {
    roof = cornice - ROOF_BAND.total;
    coping = roof;
    membrane = [roof + ROOF_BAND.coping, roof + ROOF_BAND.coping + ROOF_BAND.membrane];
  }
  return { w, n, cornice, storeys, ground, doorX: entranceX, doorY: BUILDING.h - BUILDING.doorH, bays: Math.floor(w / BUILDING.bay), yard: yardRows(floors), roof, coping, membrane };
}

/**
 * The bays that are lit at night for a building that is not ready: the first `min(bays, 2 * agents)` in the seeded window order (`windowOrder`), sorted. A bay lights
 * its window on every storey.
 * @param {number} seed @param {number} bays @param {number} agents
 * @returns {number[]}
 */
export function litBaysOf(seed, bays, agents) {
  const variant = (seed >>> 0) % FACADE_VARIANTS;
  return windowOrder(variant, bays).slice(0, Math.max(0, Math.min(bays, 2 * Math.floor(agents)))).sort((a, b) => a - b);
}

/** Whether the style's wall is dark enough that its windows need a light surround. @param {FacadeStyle} st */
const darkWall = (st) => lumOf(st.wall[1]) < 90;

/** The luminance of a hex colour, 0 to 255. @param {string} c */
export function lumOf(c) {
  const [r, g, b] = hexRgb(c);
  return r * 0.3 + g * 0.59 + b * 0.11;
}

/**
 * One 28 by 40 window of a bay: a frame, the glass (dark, or warm when lit) with a reflection, a mullion and a sill. The glass is recessed: its top three rows and its
 * left two columns are in shade (F4).
 * @param {PixelBuf} b @param {FacadeStyle} st @param {number} x @param {number} y @param {boolean} lit @param {number} v
 */
function paintBayWindow(b, st, x, y, lit, v) {
  const glass = st.pattern === 'glass';
  if (!glass) {
    // a dark wall gets a light surround, so that the window rows read at the low mips
    b.rect(x - 2, y - 2, BUILDING.winW + 4, BUILDING.winH + 4, darkWall(st) ? st.trim[0] : st.frame);
    b.rect(x - 3, y + BUILDING.winH + 2, BUILDING.winW + 6, 3, tone(st.trim[1], 0.15));
    b.rect(x - 3, y + BUILDING.winH + 4, BUILDING.winW + 6, 1, tone(st.trim[0], -0.2));
  }
  if (lit) {
    b.rect(x, y, BUILDING.winW, BUILDING.winH, WARM[2]);
    b.rect(x, y, BUILDING.winW, 2, WARM[3]);
    b.rect(x, y + BUILDING.winH - 3, BUILDING.winW, 3, WARM[1]);
    b.rect(x + 3 + (v % 4) * 2, y + 22, 8, 2, '#5fb8f0');
  } else {
    b.rect(x, y, BUILDING.winW, BUILDING.winH, GLASS[1]);
    b.rect(x, y, BUILDING.winW, 3, GLASS[0]);
    b.rect(x, y + BUILDING.winH - 3, BUILDING.winW, 3, GLASS[2]);
    b.rect(x + 3 + (v % 3) * 3, y + 5, 2, 18, GLASS[3]);
    b.rect(x + 7 + (v % 3) * 3, y + 5, 1, 12, GLASS[3]);
    if (v === 4) b.rect(x + 3, y, BUILDING.winW - 6, 14, '#c9cfd9');
  }
  const recess = tone(lit ? WARM[2] : GLASS[1], -0.35);
  b.rect(x, y, BUILDING.winW, 3, recess);
  b.rect(x, y + 3, 2, BUILDING.winH - 3, recess);
  b.rect(x + BUILDING.winW / 2 - 1, y, 2, BUILDING.winH, glass ? st.frame : tone(st.frame, 0.1));
  b.rect(x, y + 15, BUILDING.winW, 2, glass ? st.frame : tone(st.frame, 0.1));
}

/** The kinds of the ground storey (F7) and of the cornice (F3) that a facade's look number gives, over the 40 variants. @param {number} variant */
export const kindsOf = (variant) => ({ ground: (variant >> 4) % 3, cornice: (variant >> 2) % 3 });

/**
 * The ground storey of a front: the trim band with the sign over the door, in every bay that is clear of the door a shopfront (a shop window under a striped awning), a
 * lobby (glass between two columns) or an arcade (an opening with a round top), the door (36 by 40, at `g.doorX`, on the bottom row) under its canopy, between two
 * wall lamps, its step, the plinth and two plant pots.
 * @param {PixelBuf} b @param {FacadeStyle} st @param {FacadeMetrics} g @param {ReadonlySet<number>} lit @param {number} kind 0 shopfront, 1 lobby, 2 arcade
 */
function paintGroundStorey(b, st, g, lit, kind) {
  const y0 = g.ground;
  const w = g.w;
  const on = lit.size > 0;
  const foot = BUILDING.h - 10;
  b.rect(0, y0, w, BUILDING.ground, st.trim[0]);
  b.rect(0, y0, w, 2, st.trim[1]);
  b.rect(0, y0 + 2, w, 2, tone(st.trim[0], -0.2));
  // the plinth: the bottom ten rows darker, with a light edge on top (F5)
  b.rect(0, foot, w, 10, tone(st.trim[0], -0.25));
  b.rect(0, foot, w, 1, st.trim[1]);
  // the sign over the door: no text, the label names the building; a one pixel outline, a light band and three rows of dashes (F9)
  b.rect(g.doorX - 22, y0 + 8, 80, 18, OUTLINE);
  b.rect(g.doorX - 21, y0 + 9, 78, 16, st.accent[0]);
  b.rect(g.doorX - 21, y0 + 9, 78, 3, st.accent[1]);
  for (let y = y0 + 15; y < y0 + 18; y++) for (let x = g.doorX - 15; x < g.doorX + 52; x += 5) b.rect(x, y, 2, 1, st.accent[1]);
  for (let bay = 0; bay < g.bays; bay++) {
    const bx = bay * BUILDING.bay;
    const x = bx + 6;
    if (x + 52 > g.doorX - 14 && x < g.doorX + BUILDING.doorW + 14) continue;
    if (kind === 1) paintLobbyBay(b, st, bx, foot, lit.has(bay), y0);
    else if (kind === 2) paintArcadeBay(b, st, bx, foot, lit.has(bay));
    else paintShopBay(b, st, x, y0 + 44, lit.has(bay));
  }
  // the door, two leaves in an outline, with its step
  b.rect(g.doorX, g.doorY, BUILDING.doorW, BUILDING.doorH, OUTLINE);
  for (const dx of [2, 19]) {
    b.rect(g.doorX + dx, g.doorY + 3, 15, BUILDING.doorH - 3, on ? '#f6dd9a' : GLASS[1]);
    b.rect(g.doorX + dx, g.doorY + 3, 15, 2, on ? WARM[3] : GLASS[0]);
    b.rect(g.doorX + dx + 2, g.doorY + 7, 2, BUILDING.doorH - 12, on ? '#fff6dc' : GLASS[3]);
  }
  b.rect(g.doorX + 16, g.doorY + 20, 1, 6, '#c9cfd9');
  b.rect(g.doorX + 19, g.doorY + 20, 1, 6, '#c9cfd9');
  b.rect(g.doorX - 4, BUILDING.h - 3, BUILDING.doorW + 8, 3, '#c9cdd3');
  // the canopy over the door, striped, with its shadow, and the two wall lamps (F6)
  const cy = g.doorY - 14;
  b.rect(g.doorX - 14, cy, 64, 10, OUTLINE);
  b.rect(g.doorX - 13, cy + 1, 62, 8, st.accent[0]);
  for (let x = g.doorX - 13; x < g.doorX + 49; x += 8) b.rect(x, cy + 1, 4, 8, st.accent[1]);
  b.rect(g.doorX - 14, cy + 10, 64, 3, 'rgba(28,36,52,0.3)');
  for (const lx of [g.doorX - 10, g.doorX + 40]) {
    b.rect(lx - 1, g.doorY + 5, 6, 8, OUTLINE);
    b.rect(lx, g.doorY + 6, 4, 6, on ? '#fff1b8' : '#8b95a3');
  }
  for (const x of [g.doorX - 22, g.doorX + BUILDING.doorW + 14]) {
    b.rect(x, BUILDING.h - 14, 8, 8, '#c97a4a');
    b.rect(x - 2, BUILDING.h - 24, 12, 10, '#3f8550');
    b.rect(x, BUILDING.h - 26, 8, 2, '#5aa45d');
  }
}

/** A shopfront bay: the shop window under its striped awning and a scalloped valance. @param {PixelBuf} b @param {FacadeStyle} st @param {number} x @param {number} vy @param {boolean} lit */
function paintShopBay(b, st, x, vy, lit) {
  b.rect(x - 2, vy - 2, 56, 52, OUTLINE);
  if (lit) {
    b.rect(x, vy, 52, 48, WARM[2]);
    b.rect(x, vy, 52, 3, WARM[3]);
    b.rect(x, vy + 45, 52, 3, WARM[1]);
  } else {
    b.rect(x, vy, 52, 48, GLASS[1]);
    b.rect(x, vy, 52, 3, GLASS[0]);
    for (let xx = x + 8; xx < x + 52; xx += 26) b.rect(xx, vy + 4, 2, 40, GLASS[2]);
  }
  b.rect(x + 25, vy, 2, 48, st.frame === '#e8eef4' ? '#cdd8e2' : OUTLINE);
  b.rect(x - 2, vy - 14, 56, 11, st.accent[0]);
  for (let xx = x; xx < x + 52; xx += 8) b.rect(xx, vy - 14, 4, 11, st.accent[1]);
  // the valance: a six row striped band under the awning, scalloped
  for (let xx = x - 2, i = 0; xx < x + 54; xx += 4, i++) b.rect(xx, vy - 3, 4, i % 2 ? 4 : 6, i % 2 ? '#f6efe2' : st.accent[1]);
  b.rect(x - 3, vy + 50, 58, 2, '#c9cdd3');
}

/** A lobby bay: full height glass between two 12 px columns. @param {PixelBuf} b @param {FacadeStyle} st @param {number} bx @param {number} foot @param {boolean} lit @param {number} y0 */
function paintLobbyBay(b, st, bx, foot, lit, y0) {
  const top = y0 + 36;
  for (const cx of [bx, bx + 52]) {
    b.rect(cx, top, 12, foot - top, tone(st.trim[0], -0.12));
    b.rect(cx, top, 12, 1, st.trim[1]);
    b.rect(cx + 11, top, 1, foot - top, tone(st.trim[0], -0.3));
  }
  b.rect(bx + 12, top, 40, foot - top, OUTLINE);
  b.rect(bx + 13, top + 1, 38, foot - top - 2, lit ? WARM[2] : GLASS[1]);
  b.rect(bx + 13, top + 1, 38, 3, lit ? WARM[3] : GLASS[0]);
  if (!lit) b.rect(bx + 20, top + 6, 2, foot - top - 14, GLASS[3]);
  b.rect(bx + 31, top + 1, 2, foot - top - 2, OUTLINE);
}

/** An arcade bay: a 44 by 72 opening with a round top of radius 22, in the pier's colour. @param {PixelBuf} b @param {FacadeStyle} st @param {number} bx @param {number} foot @param {boolean} lit */
function paintArcadeBay(b, st, bx, foot, lit) {
  const x = bx + 10;
  const top = foot - 72;
  const glassAt = (/** @type {number} */ i) => (lit ? [WARM[2], WARM[3]][i] : [GLASS[1], GLASS[0]][i]);
  b.ellipse(x + 22, top + 22, 24, 24, OUTLINE);
  b.rect(x - 2, top + 22, 48, 72 - 22, OUTLINE);
  b.ellipse(x + 22, top + 22, 22, 22, glassAt(0));
  b.rect(x, top + 22, 44, 72 - 22, glassAt(0));
  b.rect(x, top + 22, 44, 3, glassAt(1));
  b.rect(x + 21, top, 2, 72, OUTLINE);
  b.rect(x - 4, foot - 2, 52, 2, '#c9cdd3');
}

/**
 * The cornice seen from the front: the roof edge's light, the trim band and the shadow it casts on the top storey (four rows of the wall below it). Its kind
 * (F3): 0 flat, 1 dentil (dashes of one by two every 4 px on row 10), 2 stepped (the top six rows lighter, the rest set in with a shadow row between).
 * @param {PixelBuf} b @param {FacadeStyle} st @param {number} y @param {number} w @param {number} kind
 */
function paintCornice(b, st, y, w, kind) {
  if (kind === 2) {
    b.rect(0, y, w, 6, tone(st.trim[1], 0.1));
    b.rect(0, y + 6, w, 7, tone(st.trim[0], -0.3));
    b.rect(2, y + 6, w - 4, 7, st.trim[0]);
    b.rect(2, y + 6, w - 4, 1, 'rgba(28,36,52,0.3)');
  } else {
    b.rect(0, y, w, 2, st.trim[1]);
    b.rect(0, y + 2, w, 11, st.trim[0]);
    if (kind === 1) for (let x = 2; x < w - 2; x += 4) b.rect(x, y + 10, 1, 2, tone(st.trim[0], -0.3));
  }
  b.rect(0, y + 13, w, 1, tone(st.trim[0], -0.3));
  b.rect(0, y + 14, w, 2, tone(st.trim[0], -0.45));
}

/**
 * The cornice's shadow on the wall under it: four rows, `rgba(28,36,52,0.28)` as F3 says, a little darker where the wall is dark, so that it always reads (at least 15 of 255).
 * @param {PixelBuf} b @param {FacadeStyle} st @param {number} y the cornice's first row @param {number} w
 */
function paintCorniceShadow(b, st, y, w) {
  const l = lumOf(st.wall[1]);
  const a = Math.max(0.28, Math.min(0.6, 25 / Math.max(1, l - 8)));
  b.rect(0, y + BUILDING.cornice, w, 4, `rgba(8,12,24,${a.toFixed(2)})`);
}

/** Mixes two hex colours, `t` of the second. @param {string} a @param {string} b @param {number} t */
function mixHex(a, b, t) {
  const [r1, g1, b1] = hexRgb(a);
  const [r2, g2, b2] = hexRgb(b);
  return toHex(r1 + (r2 - r1) * t, g1 + (g2 - g1) * t, b1 + (b2 - b1) * t);
}

/** The base colour of a roof's membrane, from the style's roof colour, a quarter of the way to a pale grey. @param {FacadeStyle} st */
const membraneOf = (st) => mixHex(st.roof[1], '#c8c6bf', 0.25);

/**
 * A rooftop unit in the street pieces' three quarter view: a lighter top face, a darker front face (F2: `tone(top, -0.35)`) and a one pixel outline.
 * @param {PixelBuf} b @param {number} x @param {number} y @param {number} w @param {number} h @param {number} front the rows of the front face @param {string} top
 */
function roofBox(b, x, y, w, h, front, top) {
  b.rect(x, y, w, h, OUTLINE);
  b.rect(x + 1, y + 1, w - 2, h - front - 1, top);
  b.rect(x + 1, y + 1, w - 2, 2, tone(top, 0.3));
  b.rect(x + 1, y + h - front, w - 2, front - 1, tone(top, -0.35));
}

/** The sizes of the units, `[w, h, front rows]`, for the kinds 0 air-conditioning box, 1 stair bulkhead, 2 water tank, 3 skylight row. */
const UNIT_DIMS = Object.freeze([[40, 18, 8], [36, 30, 20], [24, 30, 0], [64, 10, 4]]);
/** The tops a unit takes: pale ones on a dark membrane and dark ones on a light one, so that its front face always stands out of the membrane by at least 40 (F2). */
const UNIT_TOPS = Object.freeze({ light: ['#f6f8fa', '#f4efe2', '#e9f2f8'], dark: ['#3e4652', '#47424f', '#38504f'] });

/**
 * The units of a roof (8.2, F2): seeded slots along the membrane, one stair bulkhead first, then air-conditioning boxes, water tanks and skylight rows. At most 3
 * per 256 px, standing on the membrane and rising at most 28 rows above the roof's first row. A pure function of the width, the
 * metrics, the style and the variant, so the dress hooks and the tests read the same list the picture was painted from.
 * @param {number} w @param {FacadeMetrics} g @param {FacadeStyle} st @param {number} variant
 * @returns {RoofUnit[]}
 */
export function roofUnits(w, g, st, variant) {
  if (!g.membrane) return [];
  const dims = UNIT_DIMS;
  const [m0] = g.membrane;
  const rng = mulberry32(hash32(`units|${variant}|${w}|roof-band`) >>> 0);
  const count = Math.max(1, Math.round(w / 128));
  const slot = (w - 24) / count;
  const pool = st.pattern === 'glass' || st.pattern === 'panel' ? [0, 0, 2, 3] : [0, 0, 2];
  const bulk = Math.floor(rng() * count);
  const tops = lumOf(membraneOf(st)) <= 94 ? UNIT_TOPS.light : UNIT_TOPS.dark;
  /** @type {RoofUnit[]} */
  const out = [];
  for (let k = 0; k < count; k++) {
    const kind = k === bulk ? 1 : pool[Math.floor(rng() * pool.length)];
    const [uw, uh, front] = dims[kind];
    const top = tops[Math.floor(rng() * tops.length)];
    const dx = rng();
    const dy = rng();
    if (slot < uw + 4) continue;
    const x = 12 + Math.floor(k * slot + dx * (slot - uw - 2));
    // the base stands on the membrane's lower two thirds; a skylight row stays inside it
    const base = m0 + (kind === 3 ? 10 : 8) + Math.floor(dy * (kind === 3 ? 15 : 17));
    const y = base - uh;
    const faceRows = kind === 2 ? uh - 18 : front - 1;
    const face = kind === 2 ? { x: x + 1, y: y + 8, w: uw - 2, h: faceRows } : { x: x + 1, y: y + uh - front, w: uw - 2, h: faceRows };
    const capRows = Math.max(2, Math.min(3, uh - front - 1));
    const cap = kind === 2 ? { x: x + 3, y: y + 3, w: uw - 6, h: 3, round: true } : { x: x + 1, y: y + 1, w: uw - 2, h: capRows };
    out.push({ kind, x, y, w: uw, h: uh, front, top, face, cap });
  }
  return out.sort((a, b) => a.y + a.h - (b.y + b.h));
}

/**
 * One unit, painted over the roof.
 * @param {PixelBuf} b @param {RoofUnit} u
 */
function paintUnit(b, u) {
  const { x, y, w, h, front, top } = u;
  b.rect(x + 2, y + h, w, 3, 'rgba(28,36,52,0.22)');
  const faceTone = tone(top, -0.35);
  const dark = tone(top, -0.55);
  if (u.kind === 0) {
    roofBox(b, x, y, w, h, front, top);
    const rows = h - front - 1;
    b.ellipse(x + w / 2, y + 1 + rows / 2, Math.min(11, (w - 8) / 2), Math.max(2, rows / 2 - 1), tone(top, -0.2));
    b.ellipse(x + w / 2, y + 1 + rows / 2, Math.min(8, (w - 12) / 2), Math.max(1, rows / 2 - 2), dark);
    for (let i = 0; x + 5 + i * 8 < x + w - 5; i++) b.rect(x + 5 + i * 8, y + h - front + 2, 2, Math.max(1, front - 4), dark);
  } else if (u.kind === 1) {
    roofBox(b, x, y, w, h, front, top);
    b.rect(x + Math.floor(w / 2) - 5, y + h - front + 2, 10, front - 3, dark);
    b.rect(x + Math.floor(w / 2) + 3, y + h - Math.floor(front / 2), 2, 2, '#e6c15a');
  } else if (u.kind === 2) {
    b.rect(x + 4, y + h - 10, 2, 10, OUTLINE);
    b.rect(x + w - 6, y + h - 10, 2, 10, OUTLINE);
    b.rect(x, y + 6, w, h - 16, OUTLINE);
    b.rect(x + 1, y + 7, w - 2, h - 18, faceTone);
    b.rect(x + 1, y + 7, 3, h - 18, tone(top, -0.25));
    for (const yy of [y + 12, y + h - 14]) b.rect(x + 1, yy, w - 2, 1, dark);
    b.ellipse(x + w / 2, y + 6, w / 2, 4, OUTLINE);
    b.ellipse(x + w / 2, y + 6, w / 2 - 1, 3, top);
  } else {
    roofBox(b, x, y, w, h, front, top);
    for (let px = x + 3; px + 18 <= x + w - 2; px += 22) {
      b.rect(px, y + 3, 18, Math.max(1, h - front - 5), '#9cc6e4');
      b.rect(px + 8, y + 3, 2, Math.max(1, h - front - 5), OUTLINE);
    }
  }
}

/**
 * The membrane of a roof, rows `[m0, m1)`: a raised edge, three steps of shade from the back to the front, roll seams and gravel in its own two tones.
 * @param {PixelBuf} b @param {FacadeStyle} st @param {number} w @param {number} m0 @param {number} m1 @param {() => number} rng @param {number} gravel the squared px per speckle
 */
function paintMembrane(b, st, w, m0, m1, rng, gravel) {
  const base = membraneOf(st);
  const lt = tone(base, 0.05);
  const dk = tone(base, -0.07);
  const seam = tone(base, -0.12);
  const h = m1 - m0;
  b.rect(0, m0, w, h, tone(base, -0.18));
  const third = Math.floor(h / 3);
  b.rect(3, m0, w - 6, third, lt);
  b.rect(3, m0 + third, w - 6, third, base);
  b.rect(3, m0 + 2 * third, w - 6, h - 2 * third, dk);
  for (let y = m0 + 16; y < m1; y += 32) b.rect(3, y, w - 6, 1, seam);
  for (let i = 0; i < ((w - 6) * h) / gravel; i++) {
    const x = 3 + Math.floor(rng() * (w - 7));
    const y = m0 + Math.floor(rng() * (h - 1));
    b.set(x, y, rng() < 0.5 ? lt : seam);
  }
}

/**
 * The roof band (8.2): the coping (3 rows), the membrane (26), the parapet's shadow on it (3) and the parapet's face (8), 40 rows from `g.roof`.
 * @param {PixelBuf} b @param {FacadeStyle} st @param {FacadeMetrics} g @param {() => number} rng
 */
function paintRoofBand(b, st, g, rng) {
  const y0 = g.roof;
  const w = g.w;
  b.rect(0, y0, w, 1, st.trim[1]);
  b.rect(0, y0 + 1, w, ROOF_BAND.coping - 1, st.trim[0]);
  const [m0, m1] = /** @type {[number, number]} */ (g.membrane);
  // the membrane's rows and the three rows of the parapet's shadow on it are one slab; the shadow is laid over its last three rows
  paintMembrane(b, st, w, m0, m1 + ROOF_BAND.shadow, rng, 70);
  b.rect(3, m1, w - 6, ROOF_BAND.shadow, 'rgba(28,36,52,0.25)');
  const face = m1 + ROOF_BAND.shadow;
  b.rect(0, face, w, ROOF_BAND.face, st.trim[0]);
  b.rect(0, face, w, 1, st.trim[1]);
  b.rect(0, face + ROOF_BAND.face - 1, w, 1, tone(st.trim[0], -0.2));
}

/**
 * The back yard: the lawn of the block's lots, painted with the ground's own operation (the `grass` floor of `cellOps`, seed 11, desaturated by 0.16) at the
 * footprint's world origin `(x, y)`, so that its texture continues the ground's across the seam, a two row hedge line at the top and 0 to 2 bushes by seed.
 * @param {PixelBuf} b @param {number} w @param {number} yard @param {number} x @param {number} y @param {{ lawn?: string, snowBanks?: boolean } | null} outside the dress's outside art (its hedge's tone) @param {number} variant
 */
function paintYard(b, w, yard, x, y, outside, variant) {
  const word = (outside && outside.lawn) || 'plain';
  paintOps(b, [{ t: 'floor', kind: 'grass', x, y, w, h: yard, seed: 11, desat: 0.16 }], { x, y, s: 1 });
  // the hedge and the bushes stay green in every dress; where snow lies (a snow lawn or snow banks) they wear a cap of it, as the ground's hedges do
  const snowy = word === 'snow' || !!(outside && outside.snowBanks);
  const c = ramp(word === 'leaves' ? '#7f7a3c' : '#3f8a45', 0.07);
  b.rect(0, 0, w, 1, c.lt);
  b.rect(0, 1, w, 1, c.base);
  for (let xx = 1 + (variant % 3); xx < w - 1; xx += 3) b.set(xx, 0, snowy ? '#f4f8fb' : c.hi);
  for (const bush of yardBushes(w, yard, variant)) {
    b.ellipse(bush.x + 11, bush.y + 13, 11, 3, 'rgba(28,36,52,0.25)');
    b.ellipse(bush.x + 11, bush.y + 8, 11, 7, c.dd);
    b.ellipse(bush.x + 11, bush.y + 7, 10, 6, c.base);
    b.ellipse(bush.x + 8, bush.y + 5, 5, 3, c.lt);
    if (snowy) {
      b.ellipse(bush.x + 11, bush.y + 3, 9, 2, '#f4f8fb');
      b.ellipse(bush.x + 10, bush.y + 4, 6, 1, '#dfe9f0');
    }
  }
}

/**
 * The bushes of a back yard, 22 by 16 each, 0 to 2 by seed and none where the yard is shallower than 30 rows. Pure.
 * @param {number} w @param {number} yard @param {number} variant
 * @returns {{ x: number, y: number, w: number, h: number }[]}
 */
export function yardBushes(w, yard, variant) {
  if (yard < 30) return [];
  const rng = mulberry32(hash32(`yard|${variant}|${w}`) >>> 0);
  const n = Math.floor(rng() * 3);
  const out = [];
  for (let i = 0; i < n; i++) {
    const x = 40 + Math.floor(rng() * (w - 80));
    const y = 6 + Math.floor(rng() * (yard - 6 - 18));
    out.push({ x, y, w: 22, h: 16 });
  }
  return out;
}

/**
 * The picture of a building's facade over its footprint, `w · m` by `464 · m`: painted at 1:1 and halved down to the mip `m` (CITY-WORLD, 3.6, R3-M4). The look
 * follows the seed as `facadeSpec` does; the ground storey is 112 rows with the door at `entranceX`, then `n` storeys of 84 rows with a window in each 64 px bay, a
 * cornice of 16 rows and the roof band over a back yard; `lit` is the list of
 * bays that are lit (every storey's window of the bay), and `dress` is a calendar id (not an object, so that a Worker job can carry it) whose city dress's facade hook is drawn last;
 * `entranceX` is the door's left edge in local px of the picture (238 by default; the world's door is `footprint.x + 238`). `x` and `y` are the footprint's world origin: the
 * back yard's lawn is painted at it so that it continues the ground's (0 when they are not given). The picture is opaque.
 * `kinds` (the gallery's) names the ground storey's and the cornice's kind instead of the variant's.
 * @param {{ w: number, seed: number, floors: number, lit?: readonly number[], entranceX?: number, m?: number, dress?: string | null, x?: number, y?: number, kinds?: { ground: number, cornice: number } }} spec
 * @returns {PixelBuf}
 */
export function paintBuildingFacade(spec) {
  const w = spec.w;
  const g = facadeMetrics(w, spec.floors, spec.entranceX ?? BUILDING.doorX);
  const variant = (spec.seed >>> 0) % FACADE_VARIANTS;
  const st = FACADE_STYLES[variant % FACADE_STYLES.length];
  const kinds = spec.kinds ?? kindsOf(variant);
  const lit = new Set(spec.lit || []);
  const rng = mulberry32(((variant + 1) * 0x9e3779b1) >>> 0);
  const roofRng = mulberry32(hash32(`roof|${variant}`) >>> 0);
  const full = new PixelBuf(w, BUILDING.h);
  const wallTop = g.cornice + BUILDING.cornice;
  const city = spec.dress ? dressOfId(spec.dress) : null;
  // the top: the back yard and the roof band, then the units
  if (g.yard > 0) paintYard(full, w, g.yard, spec.x ?? 0, spec.y ?? 0, (city && city.art && city.art.outside) || null, variant);
  if (g.membrane) paintRoofBand(full, st, g, roofRng);
  const units = roofUnits(w, g, st, variant);
  for (const u of units) paintUnit(full, u);
  paintWall(full, st, 0, wallTop, w, g.ground - wallTop, rng);
  full.rect(0, wallTop, 4, g.ground - wallTop, st.trim[0]);
  full.rect(w - 4, wallTop, 4, g.ground - wallTop, st.trim[0]);
  full.rect(0, wallTop, 1, g.ground - wallTop, st.trim[1]);
  g.storeys.forEach((y, k) => {
    full.rect(0, y + BUILDING.storey - 4, w, 1, tone(st.wall[0], -0.12));
    full.rect(0, y + BUILDING.storey - 3, w, 3, st.pattern === 'glass' ? st.trim[0] : tone(st.wall[0], -0.06));
    for (let bay = 0; bay < g.bays; bay++) paintBayWindow(full, st, bay * BUILDING.bay + 18, y + 20, lit.has(bay), (variant * 31 + bay + k * 5) % 7);
  });
  paintGroundStorey(full, st, g, lit, kinds.ground);
  paintCornice(full, st, g.cornice, w, kinds.cornice);
  paintCorniceShadow(full, st, g.cornice, w);
  // the sides: the last six columns a little darker, the first two lighter (F8)
  full.rect(w - 6, wallTop, 6, BUILDING.h - wallTop, 'rgba(28,36,52,0.12)');
  full.rect(0, wallTop, 2, BUILDING.h - wallTop, 'rgba(255,255,255,0.08)');
  const decor = city && city.city && city.city.facade;
  if (decor) decor(full, { side: 'front', variant, style: variant % FACADE_STYLES.length, drawn: g.n, height: BUILDING.h, litLevel: lit.size ? 8 : 0, lit: [...lit], w, g, units });
  return spriteMip(full, spec.m ?? 1);
}
