// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/city/ground.ts (paintStreets, paintSidewalkRing, paintLotsGround, cellCanvas, plazaCanvas, gardenCanvas, fountainCanvas, planterCanvas). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: canvas-2D calls re-expressed on PixelBuf (aliased; dashes and clip by hand); the cell is the plan's one-row block (3 lots, 216 by 37 tiles) and the plaza is its middle lot, cut to one lot; the fountain is one still frame of the water and no clock; the grass's saturation blend is a pull toward the pixel's grey; every picture is a list of operations (surface.js) so one list paints a 1:1 tile and a low tile; gardenPicture takes gate: 'north' | 'south' | false (false draws no gate path); the lot and cell dimensions are the plan's, not the source's; the compass rose and the dashed mosaic are kept; Habblaud's own-language comments are translated.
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

// The city's paving and water: the cell of a block (its streets with their dashes and crossings, its sidewalk ring with its kerbs, the lots' lawn inside a low stone
// wall), the plaza lot (stone paving, a marble ring round the fountain, the lawn beds in its corners, the paths in a cross), the floor of a garden cell (the path from
// its gate, the park's round bed, the pond, the orchard's rows, the cafe's deck), the fountain and the planter. Each is written as a list of operations in world px
// (surface.js) so the same list paints a ground tile at 1:1 and a low tile at any mip; the pictures are those lists painted on a buffer of their own.
import { mulberry32 } from '../core/rng.js';
import { PixelBuf } from '../core/pixbuf.js';
import { ellipseOp, ringOp, inEllipse, paintOps } from './surface.js';

/** @typedef {import('./surface.js').Op} Op */
/** @typedef {{ x: number, y: number, w: number, h: number }} Rect */
/** @typedef {'park' | 'pond' | 'orchard' | 'cafe'} GardenKind */
/** @typedef {'north' | 'south' | false} Gate */

const T = (/** @type {number} */ n) => n * 16;
/** The sidewalk ring and the street of the source's cell, in world px (2 and 5 tiles). */
export const RING = T(2);
export const STREET_W = T(5);

/**
 * A kerb along one edge of the sidewalk ring: the light edge of the pavement and the dark face towards the road.
 * @param {number} x @param {number} y @param {number} w @param {number} h @param {'n' | 's' | 'w' | 'e'} side
 * @returns {Op[]}
 */
function curb(x, y, w, h, side) {
  const light = '#e2dfd6';
  const face = '#8d8a82';
  const dark = '#5f5c56';
  const shadow = 'rgba(40,40,40,0.35)';
  if (side === 's') return [{ t: 'rect', x, y: y + h - 3, w, h: 1, c: light }, { t: 'rect', x, y: y + h - 2, w, h: 2, c: face }, { t: 'rect', x, y: y + h, w, h: 1, c: dark }];
  if (side === 'n') return [{ t: 'rect', x, y, w, h: 1, c: dark }, { t: 'rect', x, y: y + 1, w, h: 1, c: light }];
  if (side === 'e') return [{ t: 'rect', x: x + w - 2, y, w: 1, h, c: light }, { t: 'rect', x: x + w - 1, y, w: 1, h, c: face }, { t: 'rect', x: x + w, y, w: 1, h, c: shadow }];
  return [{ t: 'rect', x: x - 1, y, w: 1, h, c: shadow }, { t: 'rect', x, y, w: 1, h, c: face }, { t: 'rect', x: x + 1, y, w: 1, h, c: light }];
}

/**
 * The road of a block's cell: the street to its east and the one to its south, the gutters along the kerbs, the dashed middle lines, the crossings, the stop lines
 * and the drains and the cover.
 * @param {number} ox @param {number} oy the cell's north west corner @param {number} ow @param {number} oh the sidewalk ring's outer size @param {number} seed
 * @returns {Op[]}
 */
function streetOps(ox, oy, ow, oh, seed) {
  const S = RING;
  /** @type {Op[]} */
  const ops = [
    { t: 'floor', kind: 'street', x: ox + ow, y: oy, w: STREET_W, h: oh, seed: 13 },
    { t: 'floor', kind: 'street', x: ox, y: oy + oh, w: ow, h: STREET_W, seed: 13 },
    { t: 'floor', kind: 'street', x: ox + ow, y: oy + oh, w: STREET_W, h: STREET_W, seed: 13 },
    { t: 'rect', x: ox + ow, y: oy, w: 3, h: oh, c: 'rgba(20,22,28,0.18)' },
    { t: 'rect', x: ox, y: oy + oh, w: ow, h: 3, c: 'rgba(20,22,28,0.18)' },
  ];
  const mid = STREET_W / 2;
  const dash = 'rgba(255,226,140,0.85)';
  for (let x = ox + S + 16; x < ox + ow - S - 16 - 8; x += 24) ops.push({ t: 'rect', x, y: oy + oh + mid - 1, w: 12, h: 2, c: dash });
  for (let y = oy + S + 16; y < oy + oh - S - 16 - 8; y += 24) ops.push({ t: 'rect', x: ox + ow + mid - 1, y, w: 2, h: 12, c: dash });
  const bar = 'rgba(244,244,236,0.9)';
  for (const [rx, ry, rw, rh, across] of /** @type {const} */ ([[ox, oy + oh, S, STREET_W, 'ns'], [ox + ow - S, oy + oh, S, STREET_W, 'ns'], [ox + ow, oy, STREET_W, S, 'we'], [ox + ow, oy + oh - S, STREET_W, S, 'we']])) {
    if (across === 'ns') for (let y = ry + 4; y < ry + rh - 3; y += 6) ops.push({ t: 'rect', x: rx + 3, y, w: rw - 6, h: 3, c: bar });
    else for (let x = rx + 4; x < rx + rw - 3; x += 6) ops.push({ t: 'rect', x, y: ry + 3, w: 3, h: rh - 6, c: bar });
  }
  ops.push({ t: 'rect', x: ox + ow - 2, y: oy + oh + 2, w: 2, h: T(2) - 2, c: 'rgba(244,244,236,0.75)' });
  ops.push({ t: 'rect', x: ox + ow + T(3), y: oy + oh - 2, w: T(2) - 2, h: 2, c: 'rgba(244,244,236,0.75)' });
  const rng = mulberry32(seed);
  for (let i = 0; i < 3; i++) {
    const x = ox + T(4 + Math.floor(rng() * Math.max(1, ow / 16 - 8)));
    ops.push({ t: 'rect', x, y: oy + oh + 4, w: 10, h: 3, c: '#3a3d44' });
    for (let k = 1; k < 10; k += 2) ops.push({ t: 'rect', x: x + k, y: oy + oh + 4, w: 1, h: 3, c: '#2a2c31' });
  }
  const mx = ox + ow + T(2) + 2;
  const my = oy + T(8 + Math.floor(rng() * 10));
  ops.push(ellipseOp(mx + 6, my + 5, 6, 4.5, '#3f4249'), { t: 'rect', x: mx + 2, y: my + 4, w: 8, h: 1, c: '#585c64' }, { t: 'rect', x: mx + 3, y: my + 6, w: 6, h: 1, c: '#585c64' });
  return ops;
}

/**
 * The cell of a block: the streets east and south of it, the sidewalk ring with its kerbs, and the lots' lawn inside a low stone wall, with a gap in the wall at each
 * gate. `lots` are the block's lots (their dividers are a slightly darker line of lawn).
 * @param {Rect} blk the block, without its sidewalk
 * @param {{ lots: Rect[], gaps?: { n?: [number, number][], s?: [number, number][] }, seed?: number }} o
 * @returns {Op[]}
 */
export function cellOps(blk, o) {
  const ox = blk.x - RING;
  const oy = blk.y - RING;
  const ow = blk.w + 2 * RING;
  const oh = blk.h + 2 * RING;
  const gaps = o.gaps || {};
  /** @type {Op[]} */
  const ops = [...streetOps(ox, oy, ow, oh, o.seed ?? 77)];
  ops.push({ t: 'floor', kind: 'sidewalk', x: ox, y: oy, w: ow, h: oh, seed: 12 });
  ops.push(...curb(ox, oy, ow, 2, 'n'), ...curb(ox, oy + oh - 3, ow, 3, 's'), ...curb(ox, oy, 2, oh, 'w'), ...curb(ox + ow - 3, oy, 3, oh, 'e'));
  ops.push({ t: 'floor', kind: 'grass', x: blk.x, y: blk.y, w: blk.w, h: blk.h, seed: 11, desat: 0.16 });
  for (const r of o.lots) {
    ops.push({ t: 'rect', x: r.x + r.w - 1, y: r.y, w: 1, h: r.h, c: 'rgba(40,70,40,0.18)' });
    ops.push({ t: 'rect', x: r.x, y: r.y + r.h - 1, w: r.w, h: 1, c: 'rgba(40,70,40,0.18)' });
  }
  const { x, y, w, h } = blk;
  for (const c of ['#9a968c', '#c9c5bb']) {
    const thick = c === '#9a968c' ? 2 : 1;
    ops.push({ t: 'rect', x, y, w, h: thick, c }, { t: 'rect', x, y: y + h - 2, w, h: thick, c }, { t: 'rect', x, y, w: thick, h, c }, { t: 'rect', x: x + w - 2, y, w: thick, h, c });
  }
  for (const [g0, g1] of gaps.n || []) ops.push({ t: 'floor', kind: 'sidewalk', x: g0, y, w: g1 - g0, h: 2, seed: 12 });
  for (const [g0, g1] of gaps.s || []) ops.push({ t: 'floor', kind: 'sidewalk', x: g0, y: y + h - 2, w: g1 - g0, h: 2, seed: 12 });
  return ops;
}

/**
 * The plaza lot: stone paving a little warmer than the sidewalk with a dark band inside its edge, paths of light stone in a cross to the fountain's ring, lawn beds
 * with a stone edge in the four corners, a marble ring round the fountain with its mosaic, and a compass rose of stone on the south side.
 * @param {Rect} lot
 * @returns {Op[]}
 */
export function plazaOps(lot) {
  const { x: bx, y: by, w: bw, h: bh } = lot;
  /** @type {Op[]} */
  const ops = [{ t: 'floor', kind: 'sidewalk', x: bx, y: by, w: bw, h: bh, seed: 23 }, { t: 'rect', x: bx, y: by, w: bw, h: bh, c: 'rgba(196,150,96,0.10)' }];
  const band = '#9a8f80';
  ops.push({ t: 'rect', x: bx + T(1), y: by + T(1), w: bw - T(2), h: 3, c: band }, { t: 'rect', x: bx + T(1), y: by + bh - T(1) - 3, w: bw - T(2), h: 3, c: band });
  ops.push({ t: 'rect', x: bx + T(1), y: by + T(1), w: 3, h: bh - T(2), c: band }, { t: 'rect', x: bx + bw - T(1) - 3, y: by + T(1), w: 3, h: bh - T(2), c: band });
  ops.push({ t: 'rect', x: bx + T(1), y: by + T(1), w: bw - T(2), h: 1, c: 'rgba(255,248,232,0.5)' });
  const fcx = bx + bw / 2;
  const fcy = by + bh / 2 + 4;
  ops.push({ t: 'rect', x: fcx - T(1.5), y: by + T(1) + 3, w: T(3), h: bh - T(2) - 6, c: 'rgba(236,226,206,0.55)' });
  ops.push({ t: 'rect', x: bx + T(1) + 3, y: fcy - T(1.5), w: bw - T(2) - 6, h: T(3), c: 'rgba(236,226,206,0.55)' });
  for (const d of [-1, 1]) {
    ops.push({ t: 'rect', x: fcx + d * T(1.5) - (d > 0 ? 1 : 0), y: by + T(1) + 3, w: 1, h: bh - T(2) - 6, c: 'rgba(140,128,110,0.45)' });
    ops.push({ t: 'rect', x: bx + T(1) + 3, y: fcy + d * T(1.5) - (d > 0 ? 1 : 0), w: bw - T(2) - 6, h: 1, c: 'rgba(140,128,110,0.45)' });
  }
  for (const [tx, ty, tw, th] of [[2, 2, 10, 6], [bw / 16 - 12, 2, 10, 6], [2, bh / 16 - 8, 10, 6], [bw / 16 - 12, bh / 16 - 8, 10, 6]]) {
    const px = bx + T(tx);
    const py = by + T(ty);
    ops.push({ t: 'rect', x: px - 2, y: py - 2, w: T(tw) + 4, h: T(th) + 4, c: '#8d8a82' }, { t: 'rect', x: px - 2, y: py - 2, w: T(tw) + 4, h: 1, c: '#d8d4ca' });
    ops.push({ t: 'floor', kind: 'grass', x: px, y: py, w: T(tw), h: T(th), seed: 31, desat: 0.16 });
  }
  ops.push({ t: 'floorIn', kind: 'marble', x: fcx - T(7), y: fcy - T(5.2), w: T(14), h: T(10.4), seed: 41, test: inEllipse(fcx, fcy, T(7), T(5.2)) });
  ops.push(ringOp(fcx, fcy, T(7) - 1, T(5.2) - 1, 3, '#8f8676'));
  ops.push(ringOp(fcx, fcy + 4, T(4.8), T(3.4), 2, 'rgba(63,127,216,0.35)', { dash: 4 }));
  ops.push(ringOp(fcx, fcy - 1, T(7) - 2, T(5.2) - 2, 1, 'rgba(255,255,255,0.5)', { arc: 'top' }));
  const sx = bx + bw / 2 + 8;
  const sy = by + bh - T(6) + 8;
  const rose = '#b9b2a4';
  /** @type {(a: number, b: number, c: number, d: number) => (wx: number, wy: number) => boolean} */
  const diamond = (hw, hh, cx, cy) => (wx, wy) => Math.abs(wx - cx) / hw + Math.abs(wy - cy) / hh <= 1;
  ops.push({ t: 'shape', x: sx - 4, y: sy - 12, w: 8, h: 24, c: rose, test: diamond(4, 12, sx, sy) });
  ops.push({ t: 'shape', x: sx - 12, y: sy - 4, w: 24, h: 8, c: rose, test: diamond(12, 4, sx, sy) });
  ops.push({ t: 'rect', x: sx - 1, y: sy - 11, w: 2, h: 6, c: '#f2a33a' });
  return ops;
}

/**
 * The floor of one garden cell (14 by 12 tiles) over the lawn: the path from the gate (`gate` is `north` or `south`; `false` draws none, as a middle row has no
 * gate), and the park's round bed and cross path, the pond with its lilies, the orchard's soil rows or the cafe's deck. Cell-local px, (0, 0) the cell's corner.
 * @param {GardenKind} kind @param {Gate} gate @param {number} seed @param {number} [ox] @param {number} [oy] where the cell stands, added to every operation
 * @returns {Op[]}
 */
export function gardenOps(kind, gate, seed, ox = 0, oy = 0) {
  const north = gate === 'north';
  const gx = T(6);
  const midY = T(6);
  const H = T(12);
  /** @type {Op[]} */
  const ops = [];
  /** @param {number} x @param {number} y @param {number} w @param {number} h */
  const path = (x, y, w, h) => {
    ops.push({ t: 'rect', x: ox + x - 1, y: oy + y - 1, w: w + 2, h: h + 2, c: '#9a968c' });
    ops.push({ t: 'floor', kind: 'sidewalk', x: ox + x, y: oy + y, w, h, seed: 12 + (seed % 3) });
  };
  // everything that varies from one cell of a kind to the next is drawn from the cell's seed
  const rnd = mulberry32(((seed >>> 0) ^ 0x5bd1e995) >>> 0);
  const pick = (/** @type {number} */ n) => Math.floor(rnd() * n);
  if (kind === 'park') {
    if (gate) {
      if (north) path(gx, 0, T(2), midY + 8);
      else path(gx, midY - 8, T(2), H - midY + 8);
    }
    path(T(2), midY - 8, T(10), T(1));
    const bx = ox + T(7) + pick(9) - 4;
    ops.push(ellipseOp(bx, oy + midY + 14, 18, 7, '#6a4b35'), ringOp(bx, oy + midY + 14, 18, 7, 2, '#b9b5aa'));
    const colours = [['#f07ab8', '#f2c14e', '#ffffff'], ['#e5423f', '#f2c14e', '#f28a2e'], ['#7b5be0', '#f07ab8', '#ffffff'], ['#3d7be0', '#ffffff', '#f2c14e']][pick(4)];
    for (let i = 0; i < 9; i++) ops.push({ t: 'rect', x: bx - 14 + pick(28), y: oy + midY + 10 + pick(8), w: 2, h: 2, c: colours[i % 3] });
  } else if (kind === 'pond') {
    if (gate) path(gx, north ? 0 : H - T(2), T(2), T(2));
    // (the pond's rocks and bushes are decor of the plan, placed on the ring of the unjittered pond: the centre moves a few px only)
    const cx = ox + T(7) + pick(9) - 4;
    const cy = oy + midY + (gate ? (north ? 4 : -4) : 0) + pick(9) - 4;
    const rx = Math.round(T(4.6) * (0.95 + rnd() * 0.1));
    const ry = Math.round(T(2.8) * (0.95 + rnd() * 0.1));
    ops.push(ellipseOp(cx, cy, rx, ry, '#8d8a82'), ellipseOp(cx, cy, rx - 3, ry - 3, '#3f7fa8'), ellipseOp(cx - 6, cy - 6, Math.round(rx * 0.65), Math.round(ry * 0.5), '#5aa0c8'));
    for (const [x, y] of [[cx - 30, cy - 4], [cx + 12, cy + 6], [cx + 28, cy - 8]]) ops.push({ t: 'rect', x, y, w: 5, h: 1, c: 'rgba(255,255,255,0.55)' });
    const lilies = 1 + pick(4);
    for (let i = 0; i < lilies; i++) {
      const lx = cx + Math.round((rnd() * 1.4 - 0.7) * (rx - 10));
      const ly = cy + Math.round((rnd() * 1.4 - 0.7) * (ry - 8));
      ops.push(ellipseOp(lx, ly, 4, 2.5, '#4b8a45'));
      if (i === 0) ops.push({ t: 'rect', x: lx - 1, y: ly - 1, w: 2, h: 1, c: '#f28fb0' });
    }
  } else if (kind === 'orchard') {
    for (let j = 0; j < 2; j++) {
      const ry = oy + T((north ? 3.4 : 2.4) + j * 4.4);
      ops.push({ t: 'rect', x: ox + T(1), y: ry, w: T(12), h: 6, c: 'rgba(106,75,53,0.55)' });
      // the rows are planted with low fruit bushes, a gap where the seed leaves one
      const gap = pick(6);
      for (let i = 0; i < 6; i++) {
        if (i === gap) continue;
        const px = ox + T(1) + 14 + i * 32;
        ops.push(ellipseOp(px, ry - 1, 11, 7, '#2e6b3a'), ellipseOp(px - 2, ry - 3, 8, 4, '#3f8a49'));
        for (const [dx, dy] of [[-5, -2], [3, -4], [6, 1]]) ops.push({ t: 'rect', x: px + dx, y: ry - 1 + dy, w: 2, h: 2, c: rnd() < 0.5 ? '#e5423f' : '#f2a33a' });
      }
    }
    if (gate) {
      if (north) path(gx, 0, T(2), T(1.4));
      else path(gx, H - T(1.4), T(2), T(1.4));
    }
  } else {
    const tiles = 10; // the plan's tables and parasols stand on a deck of ten tiles
    const deckSeed = 8 + pick(3);
    ops.push({ t: 'rect', x: ox + T(7 - tiles / 2) - 2, y: oy + midY - T(2) - 2, w: T(tiles) + 4, h: T(4) + 4, c: '#8d8a82' });
    ops.push({ t: 'floor', kind: 'wood', x: ox + T(7 - tiles / 2), y: oy + midY - T(2), w: T(tiles), h: T(4), seed: deckSeed });
    if (gate) {
      if (north) path(gx, 0, T(2), midY - T(2));
      else path(gx, midY + T(2), T(2), H - midY - T(2));
    }
  }
  return ops;
}

/**
 * The picture of a garden cell, 224 by 192, transparent where the lawn shows through.
 * @param {GardenKind} kind @param {Gate} gate @param {number} seed
 * @returns {PixelBuf}
 */
export function gardenPicture(kind, gate, seed) {
  const b = new PixelBuf(T(14), T(12));
  paintOps(b, gardenOps(kind, gate, seed), { x: 0, y: 0, s: 1 });
  return b;
}

/**
 * The picture of a block's cell inside `win` (world px; the whole cell when it is not given).
 * @param {Rect} blk @param {Parameters<typeof cellOps>[1]} o @param {Rect} [win]
 * @returns {PixelBuf}
 */
export function cellPicture(blk, o, win) {
  const w = win || { x: blk.x - RING, y: blk.y - RING, w: blk.w + 2 * RING + STREET_W, h: blk.h + 2 * RING + STREET_W };
  const b = new PixelBuf(w.w, w.h);
  paintOps(b, cellOps(blk, o), { x: w.x, y: w.y, s: 1 });
  return b;
}

/**
 * The picture of the plaza lot inside `win` (the whole lot when it is not given), without the fountain, which is its own picture.
 * @param {Rect} lot @param {Rect} [win]
 * @returns {PixelBuf}
 */
export function plazaPicture(lot, win) {
  const w = win || lot;
  const b = new PixelBuf(w.w, w.h);
  paintOps(b, plazaOps(lot), { x: w.x, y: w.y, s: 1 });
  return b;
}

/**
 * A filled polygon, by testing each pixel's centre.
 * @param {PixelBuf} b @param {[number, number][]} pts @param {string} c
 */
function fillPoly(b, pts, c) {
  const ys = pts.map((p) => p[1]);
  const xs = pts.map((p) => p[0]);
  for (let y = Math.floor(Math.min(...ys)); y <= Math.ceil(Math.max(...ys)); y++) {
    for (let x = Math.floor(Math.min(...xs)); x <= Math.ceil(Math.max(...xs)); x++) {
      let inside = false;
      for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
        const [xi, yi] = pts[i];
        const [xj, yj] = pts[j];
        if (yi > y + 0.5 !== yj > y + 0.5 && x + 0.5 < ((xj - xi) * (y + 0.5 - yi)) / (yj - yi) + xi) inside = !inside;
      }
      if (inside) b.set(x, y, c);
    }
  }
}

/** The octagon of the source's basin: eight points on an ellipse, the first turned by an eighth of a half turn. @param {number} ox @param {number} oy @param {number} ax @param {number} ay @returns {[number, number][]} */
const octagon = (ox, oy, ax, ay) => Array.from({ length: 8 }, (_, i) => /** @type {[number, number]} */ ([ox + Math.cos(Math.PI / 8 + (i * Math.PI) / 4) * ax, oy + Math.sin(Math.PI / 8 + (i * Math.PI) / 4) * ay]));

/**
 * The plaza's fountain, 96 by 80, foot (48, 78): an octagonal stone basin with its low wall showing, the water, and the two-bowl fountain in the middle. One still frame
 * of the water (the source animates the jet and the ripples; this does not).
 * @returns {PixelBuf}
 */
export function fountainPicture() {
  const b = new PixelBuf(T(6), T(5));
  const w = T(6);
  const h = T(5);
  const cx = w / 2;
  const base = h - 2;
  const rx = T(2.9);
  const ry = T(1.75);
  const wall = 7;
  const cy = base - wall - ry;
  fillPoly(b, octagon(cx + 4, cy + wall + 3, rx + 2, ry + 1), 'rgba(28,36,52,0.22)');
  fillPoly(b, octagon(cx, cy + wall, rx, ry), '#6f6a62');
  b.rect(Math.round(cx - rx * 0.92), cy, Math.round(rx * 1.84), wall, '#6f6a62');
  b.rect(Math.round(cx - rx * 0.92), cy + 1, Math.round(rx * 1.84), wall - 3, '#9a948a');
  for (let x = Math.round(cx - rx * 0.9); x < cx + rx * 0.9; x += 9) b.rect(x, cy + 2, 1, wall - 4, 'rgba(255,255,255,0.18)');
  fillPoly(b, octagon(cx, cy, rx, ry), '#c9c3b6');
  fillPoly(b, octagon(cx, cy - 1, rx - 2, ry - 1.5), '#e4dfd4');
  fillPoly(b, octagon(cx, cy + 1, rx - 6, ry - 5), '#2f75a8');
  fillPoly(b, octagon(cx, cy, rx - 8, ry - 7), '#3f8bc2');
  b.ellipse(cx - rx * 0.35, cy - ry * 0.3, rx * 0.32, ry * 0.18, 'rgba(160,214,245,0.55)');
  const p1 = cy - 3;
  b.rect(cx - 4, p1 - 10, 8, 12, '#7d776d');
  b.rect(cx - 4, p1 - 10, 3, 12, '#c9c3b6');
  /** @param {number} y @param {number} r */
  const bowl = (y, r) => {
    b.ellipse(cx, y + 2, r, r * 0.34, '#6f6a62');
    b.ellipse(cx, y, r, r * 0.32, '#d8d2c6');
    b.ellipse(cx, y, r - 3, r * 0.32 - 2, '#4b9ad0');
  };
  bowl(p1 - 11, 15);
  b.rect(cx - 2, p1 - 24, 4, 13, '#7d776d');
  b.rect(cx - 2, p1 - 24, 2, 13, '#c9c3b6');
  bowl(p1 - 25, 8);
  b.rect(cx - 1, p1 - 30, 3, 5, '#d8d2c6');
  b.rect(cx, p1 - 32, 1, 2, '#f2a33a');
  return b;
}

/**
 * A stone planter with flowers, 24 by 16, foot (12, 14).
 * @param {number} seed
 * @returns {PixelBuf}
 */
export function planterPicture(seed) {
  const b = new PixelBuf(24, 16);
  const rng = mulberry32(seed);
  b.rect(3, 13, 20, 2, 'rgba(28,36,52,0.2)');
  b.rect(2, 7, 20, 7, '#7d7a73');
  b.rect(2, 7, 20, 2, '#b9b5aa');
  b.rect(3, 6, 18, 2, '#5b3c25');
  const cols = ['#e8574a', '#f2c94c', '#f08bb0', '#ffffff', '#9b7be0'];
  for (let i = 0; i < 14; i++) {
    const x = 3 + Math.floor(rng() * 18);
    const y = 1 + Math.floor(rng() * 6);
    b.set(x, y + 1, '#3f8550');
    b.set(x, y + 2, '#3f8550');
    b.set(x, y, cols[Math.floor(rng() * cols.length)]);
  }
  return b;
}
