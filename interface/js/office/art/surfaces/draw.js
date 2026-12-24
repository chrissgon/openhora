// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/art/index.ts (the floors, rugs and walls part, lines 154-307). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; the functions draw on a PixelBuf instead of a canvas context (drawImage of a cached canvas becomes PixelBuf.draw of a crop, fillRect becomes PixelBuf.rect), and the caches (floorCache, rugCache, tileCache) are module Maps of PixelBufs filled on first use.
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

// Floors, rugs and walls drawn onto a PixelBuf. The world coordinates are unchanged: the caller gives a buffer whose (0, 0) is world pixel
// (0, 0), or translates the coordinates itself.
import { TILE } from '../api.js';
/** @typedef {import('../api.js').FloorKind} FloorKind */
/** @typedef {import('../api.js').WallStyle} WallStyle */
/** @typedef {import('../api.js').Doorway} Doorway */
import { shade } from '../core/color.js';
/** @typedef {import('../core/pixbuf.js').PixelBuf} PixelBuf */
import { CHUNK_PX, floorChunk } from './floor.js';
import { renderRug } from './rug.js';
import { WALL_CAP_H, WALL_FACE_H, capColor, southWallTile, wallFaceTile } from './walls.js';

/** @typedef {import('./floor.js').FloorOpts} FloorOpts */

/** @type {Map<string, PixelBuf>} */
const floorCache = new Map();
/** @type {Map<string, PixelBuf>} */
const rugCache = new Map();
/** @type {Map<string, PixelBuf>} */
const tileCache = new Map();

/**
 * The cached value of a key, made on first use.
 * @param {Map<string, PixelBuf>} cache
 * @param {string} key
 * @param {() => PixelBuf} make
 * @returns {PixelBuf}
 */
function cached(cache, key, make) {
  let v = cache.get(key);
  if (!v) {
    v = make();
    cache.set(key, v);
  }
  return v;
}

// ------------------------------------------------------------------ floors, rugs and walls

export function tileHash(/** @type {number} */ seed, /** @type {number} */ tx, /** @type {number} */ ty) {
  let h = Math.imul(tx | 0, 0x9e3779b1) ^ Math.imul(ty | 0, 0x85ebca77) ^ Math.imul(seed | 0, 0xc2b2ae3d);
  h ^= h >>> 15;
  h = Math.imul(h, 0x2c1b3c6d);
  h ^= h >>> 12;
  return h >>> 0;
}

export function drawFloor(
  /** @type {PixelBuf} */ dst,
  /** @type {FloorKind} */ kind,
  /** @type {number} */ x,
  /** @type {number} */ y,
  /** @type {number} */ w,
  /** @type {number} */ h,
  /** @type {FloorOpts} */ opts,
) {
  // Blocks of 8x8 tiles aligned to the world's grid, cut to the requested area.
  const cx0 = Math.floor(x / CHUNK_PX);
  const cy0 = Math.floor(y / CHUNK_PX);
  const cx1 = Math.ceil((x + w) / CHUNK_PX);
  const cy1 = Math.ceil((y + h) / CHUNK_PX);
  for (let cy = cy0; cy < cy1; cy++) {
    for (let cx = cx0; cx < cx1; cx++) {
      const key = `f|${kind}|${opts.seed}|${opts.tint ?? ''}|${opts.tint2 ?? ''}|${cx}|${cy}`;
      const chunk = cached(floorCache, key, () => floorChunk(kind, cx, cy, opts));
      const px = cx * CHUNK_PX;
      const py = cy * CHUNK_PX;
      const sx = Math.max(0, x - px);
      const sy = Math.max(0, y - py);
      const ex = Math.min(CHUNK_PX, x + w - px);
      const ey = Math.min(CHUNK_PX, y + h - py);
      if (ex <= sx || ey <= sy) continue;
      dst.draw(chunk.crop(sx, sy, ex - sx, ey - sy), px + sx, py + sy);
    }
  }
}

export function drawRug(
  /** @type {PixelBuf} */ dst,
  /** @type {number} */ x,
  /** @type {number} */ y,
  /** @type {number} */ w,
  /** @type {number} */ h,
  /** @type {string} */ color,
  /** @type {number} */ seed,
) {
  const rw = Math.max(4, Math.round(w));
  const rh = Math.max(4, Math.round(h));
  const key = `${rw}|${rh}|${color}|${seed}`;
  const c = cached(rugCache, key, () => renderRug(rw, rh, color, seed));
  dst.draw(c, Math.round(x), Math.round(y));
}

function styleKey(/** @type {WallStyle} */ s) {
  return `${s.base}|${s.trim ?? ''}|${s.pattern ?? 'plain'}|${s.exterior ? 1 : 0}`;
}

/**
 * Stretches [x0, x1) of the wall that are not in doorways.
 * @param {number} x
 * @param {number} w
 * @param {readonly Doorway[] | undefined} doorways
 * @returns {[number, number][]}
 */
function solidSegments(x, w, doorways) {
  /** @type {[number, number][]} */
  let segs = [[x, x + w]];
  for (const d of doorways ?? []) {
    /** @type {[number, number][]} */
    const next = [];
    for (const [a, b] of segs) {
      const da = d.x;
      const db = d.x + d.w;
      if (db <= a || da >= b) {
        next.push([a, b]);
        continue;
      }
      if (da > a) next.push([a, da]);
      if (db < b) next.push([db, b]);
    }
    segs = next;
  }
  return segs;
}

function drawTiled(
  /** @type {PixelBuf} */ dst,
  /** @type {number} */ x0,
  /** @type {number} */ x1,
  /** @type {number} */ y,
  /** @type {number} */ h,
  /** @type {(tx: number) => PixelBuf} */ tileFor,
) {
  for (let tx = Math.floor(x0 / TILE); tx * TILE < x1; tx++) {
    const px = tx * TILE;
    const sx = Math.max(0, x0 - px);
    const ex = Math.min(TILE, x1 - px);
    if (ex <= sx) continue;
    dst.draw(tileFor(tx).crop(sx, 0, ex - sx, h), px + sx, y);
  }
}

export function drawWallFace(
  /** @type {PixelBuf} */ dst,
  /** @type {number} */ x,
  /** @type {number} */ y,
  /** @type {number} */ w,
  /** @type {WallStyle} */ style,
  /** @type {{ doorways?: Doorway[] }} */ opts = {},
) {
  const sk = styleKey(style);
  const tileFor = (/** @type {number} */ tx) => {
    const variant = tileHash(7, tx, 0) % 4;
    const col = tx & 1;
    return cached(tileCache, `w|${sk}|${variant}|${col}`, () => wallFaceTile(style, variant, col));
  };
  const segs = solidSegments(x, w, opts.doorways);
  const jamb = shade(style.base, -0.14);
  const jambLight = shade(style.base, 0.04);
  const cap = capColor(style);
  for (const [a, b] of segs) {
    drawTiled(dst, a, b, y, WALL_FACE_H, tileFor);
    // Shaded jambs on the edges that touch a doorway.
    if (b < x + w) {
      dst.rect(b - 2, y + WALL_CAP_H, 2, WALL_FACE_H - WALL_CAP_H, jamb);
      dst.rect(b - 1, y, 1, WALL_CAP_H, shade(cap, -0.08));
    }
    if (a > x) {
      dst.rect(a, y + WALL_CAP_H, 1, WALL_FACE_H - WALL_CAP_H, jambLight);
      dst.rect(a + 1, y + WALL_CAP_H, 1, WALL_FACE_H - WALL_CAP_H, jamb);
      dst.rect(a, y, 1, WALL_CAP_H, shade(cap, 0.06));
    }
  }
}

export function drawWallTop(
  /** @type {PixelBuf} */ dst,
  /** @type {number} */ x,
  /** @type {number} */ y,
  /** @type {number} */ w,
  /** @type {number} */ h,
  /** @type {WallStyle} */ style,
) {
  const cap = capColor(style);
  dst.rect(x, y, w, h, cap);
  const light = shade(cap, 0.08);
  dst.rect(x, y, w, 1, light);
  if (w > 2) dst.rect(x, y, 1, h, light);
  const dark = shade(cap, -0.06);
  if (h > 2) dst.rect(x, y + h - 1, w, 1, dark);
  if (w > 2) dst.rect(x + w - 1, y, 1, h, dark);
}

export function drawSouthWall(
  /** @type {PixelBuf} */ dst,
  /** @type {number} */ x,
  /** @type {number} */ y,
  /** @type {number} */ w,
  /** @type {WallStyle} */ style,
  /** @type {{ doorways?: Doorway[] }} */ opts = {},
) {
  const sk = styleKey(style);
  const tileFor = (/** @type {number} */ tx) => {
    const col = tx & 3;
    return cached(tileCache, `s|${sk}|${col}`, () => southWallTile(style, col));
  };
  const cap = capColor(style);
  for (const [a, b] of solidSegments(x, w, opts.doorways)) {
    drawTiled(dst, a, b, y, TILE, tileFor);
    if (b < x + w) dst.rect(b - 1, y, 1, TILE, shade(cap, -0.08));
    if (a > x) dst.rect(a, y, 1, TILE, shade(cap, 0.08));
  }
}
