// @ts-check
// The city's ground as a list of operations (CITY-WORLD, 3.1 and 3.7): a block's streets, its sidewalk ring and its lots, the plaza and the garden cells are
// written once, in world px, as data (rects, floors, ellipses and shapes), and one executor paints that list on a PixelBuf at any mip. At mip 1 a floor is the
// textured floor of the interface's art; below it a floor is its mean colour and every shape is weighted by the area it covers, so a thin kerb or a dashed
// line becomes a tint, as a halved picture would show it. New code, not ported. Pure: no DOM, no clock, no random.
import { drawFloor } from '../surfaces/draw.js';
import { parseColor } from '../core/color.js';
import { PixelBuf } from '../core/pixbuf.js';

/** @typedef {import('../api.js').FloorKind} FloorKind */
/** An ellipse in world px: its centre and radii. @typedef {[number, number, number, number]} Ellipse */
/**
 * One operation. `rect`: a filled rectangle in colour `c` (alpha allowed). `floor`: the interface's floor `kind` over a rectangle, optionally desaturated by
 * `desat`. `shape`: the pixels of the box `x, y, w, h` for which `test(wx, wy)` holds, in colour `c`. `floorIn`: the floor, kept only where `test` holds.
 * `blob`: the union of the ellipses `parts` less the union of `cut`, in colour `c`, or as the floor `kind` (with `seed` and `desat`). `dots`: small flowers on a
 * jittered grid of `step` over the box, a share of `p` in 100 of its cells, in the colours of `palette` (one colour a row of the grid when `rows`), kept inside
 * `parts` when given. Both are plain data.
 * @typedef {{ t: 'rect', x: number, y: number, w: number, h: number, c: string }
 *   | { t: 'floor', kind: FloorKind, x: number, y: number, w: number, h: number, seed: number, desat?: number }
 *   | { t: 'shape', x: number, y: number, w: number, h: number, c: string, test: (wx: number, wy: number) => boolean }
 *   | { t: 'floorIn', kind: FloorKind, x: number, y: number, w: number, h: number, seed: number, test: (wx: number, wy: number) => boolean }
 *   | BlobOp | DotsOp} Op
 */
/** @typedef {{ t: 'blob', parts: Ellipse[], cut?: Ellipse[], c?: string, kind?: FloorKind, seed?: number, desat?: number }} BlobOp */
/** @typedef {{ t: 'dots', x: number, y: number, w: number, h: number, step: number, p: number, seed: number, palette: readonly string[], rows?: number, parts?: Ellipse[] }} DotsOp */
/** The window an operation list is painted into: the world point at the buffer's top left corner, and the scale (1, 1/2, 1/4, 1/8 or 1/16). */
/** @typedef {{ x: number, y: number, s: number }} View */

/** The sub-samples along one axis of a destination pixel that a shape below mip 1 is weighed by. */
const SUB = 4;
/** The green pixel row under a flower of `dots`. */
const LEAF = '#3f7a3c';

/** @type {Map<string, [number, number, number]>} */
const means = new Map();

/**
 * The mean colour of a floor (the colour it has below mip 1): a 512 by 512 sample of the floor (the grass has blobs that a 64 by 64 sample misses), desaturated as asked, averaged. Deterministic, so it is kept.
 * @param {FloorKind} kind @param {number} seed @param {number} desat
 * @returns {[number, number, number]}
 */
export function floorMean(kind, seed, desat) {
  const key = `${kind}|${seed}|${desat}`;
  const kept = means.get(key);
  if (kept) return kept;
  const probe = new PixelBuf(512, 512);
  paintOps(probe, [{ t: 'floor', kind, x: 0, y: 0, w: 512, h: 512, seed, desat }], { x: 0, y: 0, s: 1 });
  let r = 0;
  let g = 0;
  let b = 0;
  const d = probe.data;
  for (let i = 0; i < d.length; i += 4) {
    r += d[i];
    g += d[i + 1];
    b += d[i + 2];
  }
  const n = d.length / 4;
  /** @type {[number, number, number]} */
  const mean = [Math.round(r / n), Math.round(g / n), Math.round(b / n)];
  means.set(key, mean);
  return mean;
}

/**
 * The destination pixels a world rectangle meets, as a half-open range clipped to the buffer.
 * @param {PixelBuf} b @param {View} v @param {number} x @param {number} y @param {number} w @param {number} h
 */
function span(b, v, x, y, w, h) {
  const x0 = Math.max(0, Math.floor((x - v.x) * v.s));
  const y0 = Math.max(0, Math.floor((y - v.y) * v.s));
  const x1 = Math.min(b.w, Math.ceil((x + w - v.x) * v.s));
  const y1 = Math.min(b.h, Math.ceil((y + h - v.y) * v.s));
  return { x0, y0, x1, y1 };
}

/** The share of [a0, a1) that lies in [b0, b1). @param {number} a0 @param {number} a1 @param {number} b0 @param {number} b1 */
const overlap = (a0, a1, b0, b1) => Math.max(0, Math.min(a1, b1) - Math.max(a0, b0));

/**
 * A rectangle in a colour, each destination pixel weighted by the part of it the rectangle covers.
 * @param {PixelBuf} b @param {View} v @param {number} x @param {number} y @param {number} w @param {number} h @param {readonly number[]} rgba
 */
function fillRect(b, v, x, y, w, h, rgba) {
  const { x0, y0, x1, y1 } = span(b, v, x, y, w, h);
  const [r, g, bl, a] = rgba;
  const px = 1 / v.s;
  for (let j = y0; j < y1; j++) {
    const fy = overlap(v.y + j * px, v.y + (j + 1) * px, y, y + h) * v.s;
    if (fy <= 0) continue;
    for (let i = x0; i < x1; i++) {
      const f = fy * overlap(v.x + i * px, v.x + (i + 1) * px, x, x + w) * v.s;
      if (f > 0) b.blend(i, j, r, g, bl, a * Math.min(1, f));
    }
  }
}

/**
 * A shape: the pixels of its box for which `test` holds. At mip 1 a pixel is tested at its centre; below it, on a grid of SUB by SUB points, and weighted by
 * the share that holds.
 * @param {PixelBuf} b @param {View} v @param {number} x @param {number} y @param {number} w @param {number} h @param {readonly number[]} rgba
 * @param {(wx: number, wy: number) => boolean} test
 */
function fillShape(b, v, x, y, w, h, rgba, test) {
  const { x0, y0, x1, y1 } = span(b, v, x, y, w, h);
  const [r, g, bl, a] = rgba;
  const px = 1 / v.s;
  const n = v.s === 1 ? 1 : SUB;
  for (let j = y0; j < y1; j++) {
    for (let i = x0; i < x1; i++) {
      let hit = 0;
      for (let sj = 0; sj < n; sj++) for (let si = 0; si < n; si++) if (test(v.x + (i + (si + 0.5) / n) * px, v.y + (j + (sj + 0.5) / n) * px)) hit++;
      if (hit) b.blend(i, j, r, g, bl, a * (hit / (n * n)));
    }
  }
}

/**
 * The interface's floor over a rectangle, at mip 1, with the buffer's drawing origin moved so that world px are buffer px; the floor is cut to the buffer first.
 * @param {PixelBuf} b @param {View} v @param {FloorKind} kind @param {number} x @param {number} y @param {number} w @param {number} h @param {number} seed
 */
function texturedFloor(b, v, kind, x, y, w, h, seed) {
  const { x0, y0, x1, y1 } = span(b, v, x, y, w, h);
  if (x1 <= x0 || y1 <= y0) return;
  const ox = b.ox;
  const oy = b.oy;
  b.ox = -v.x;
  b.oy = -v.y;
  drawFloor(b, kind, v.x + x0, v.y + y0, x1 - x0, y1 - y0, { seed });
  b.ox = ox;
  b.oy = oy;
}

/**
 * Pixels of a rectangle of the buffer moved toward their own grey by `k` (the canvas's saturation blend with a mid grey).
 * @param {PixelBuf} b @param {number} x0 @param {number} y0 @param {number} x1 @param {number} y1 @param {number} k
 */
function desaturate(b, x0, y0, x1, y1, k) {
  const d = b.data;
  for (let j = y0; j < y1; j++) {
    for (let i = x0; i < x1; i++) {
      const o = (j * b.w + i) * 4;
      if (!d[o + 3]) continue;
      const lum = 0.299 * d[o] + 0.587 * d[o + 1] + 0.114 * d[o + 2];
      d[o] = d[o] + (lum - d[o]) * k;
      d[o + 1] = d[o + 1] + (lum - d[o + 1]) * k;
      d[o + 2] = d[o + 2] + (lum - d[o + 2]) * k;
    }
  }
}

/**
 * Paints a list of operations on a buffer, in order.
 * @param {PixelBuf} b @param {readonly Op[]} ops @param {View} view
 */
export function paintOps(b, ops, view) {
  for (const op of ops) {
    if (op.t === 'blob') {
      paintBlob(b, view, op);
    } else if (op.t === 'dots') {
      paintDots(b, view, op);
    } else if (op.t === 'rect') {
      fillRect(b, view, op.x, op.y, op.w, op.h, parseColor(op.c));
    } else if (op.t === 'shape') {
      fillShape(b, view, op.x, op.y, op.w, op.h, parseColor(op.c), op.test);
    } else if (op.t === 'floor') {
      if (view.s === 1) {
        texturedFloor(b, view, op.kind, op.x, op.y, op.w, op.h, op.seed);
        if (op.desat) {
          const { x0, y0, x1, y1 } = span(b, view, op.x, op.y, op.w, op.h);
          desaturate(b, x0, y0, x1, y1, op.desat);
        }
      } else {
        const [r, g, bl] = floorMean(op.kind, op.seed, op.desat || 0);
        fillRect(b, view, op.x, op.y, op.w, op.h, [r, g, bl, 255]);
      }
    } else if (view.s === 1) {
      // floorIn at mip 1: the floor painted in a scratch buffer of the box, kept where the test holds
      const { x0, y0, x1, y1 } = span(b, view, op.x, op.y, op.w, op.h);
      if (x1 <= x0 || y1 <= y0) continue;
      const scratch = new PixelBuf(x1 - x0, y1 - y0);
      texturedFloor(scratch, { x: view.x + x0, y: view.y + y0, s: 1 }, op.kind, view.x + x0, view.y + y0, x1 - x0, y1 - y0, op.seed);
      for (let j = y0; j < y1; j++) {
        for (let i = x0; i < x1; i++) {
          if (!op.test(view.x + i + 0.5, view.y + j + 0.5)) continue;
          const o = ((j - y0) * scratch.w + (i - x0)) * 4;
          b.blend(i, j, scratch.data[o], scratch.data[o + 1], scratch.data[o + 2], scratch.data[o + 3]);
        }
      }
    } else {
      const [r, g, bl] = floorMean(op.kind, op.seed, 0);
      fillShape(b, view, op.x, op.y, op.w, op.h, [r, g, bl, 255], op.test);
    }
  }
}

/**
 * Whether a point lies in any of the ellipses.
 * @param {readonly Ellipse[]} parts @param {number} x @param {number} y
 */
const inAny = (parts, x, y) => parts.some(([cx, cy, rx, ry]) => ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1);

/**
 * The bounding box of ellipses, as whole px: `[x0, y0, x1, y1]`.
 * @param {readonly Ellipse[]} parts
 * @returns {[number, number, number, number]}
 */
export function boxOf(parts) {
  return [Math.floor(Math.min(...parts.map((p) => p[0] - p[2]))), Math.floor(Math.min(...parts.map((p) => p[1] - p[3]))), Math.ceil(Math.max(...parts.map((p) => p[0] + p[2]))), Math.ceil(Math.max(...parts.map((p) => p[1] + p[3])))];
}

/**
 * A 32-bit hash of a grid cell under a seed.
 * @param {number} seed @param {number} i @param {number} j
 */
function cellHash(seed, i, j) {
  let h = Math.imul(seed ^ Math.imul(i, 0x9e3779b1) ^ Math.imul(j, 0x85ebca6b), 0xc2b2ae35);
  h ^= h >>> 15;
  h = Math.imul(h, 0x27d4eb2f);
  return (h ^ (h >>> 13)) >>> 0;
}

/**
 * Small flowers on a jittered grid, each a 3 by 2 head over a green pixel row; only the cells the buffer's view can see are visited, and a cell is the same in
 * every view (its hash is of its own place in the box).
 * @param {PixelBuf} b @param {View} v @param {DotsOp} op
 */
function paintDots(b, v, op) {
  const pal = op.palette.map((c) => parseColor(c));
  const leaf = parseColor(LEAF);
  const s = op.step;
  const x0 = Math.max(0, Math.floor((v.x - op.x) / s) - 1);
  const y0 = Math.max(0, Math.floor((v.y - op.y) / s) - 1);
  const x1 = Math.min(Math.floor(op.w / s), Math.ceil((v.x + b.w / v.s - op.x) / s) + 1);
  const y1 = Math.min(Math.floor(op.h / s), Math.ceil((v.y + b.h / v.s - op.y) / s) + 1);
  for (let j = y0; j < y1; j++) {
    for (let i = x0; i < x1; i++) {
      const h = cellHash(op.seed, i, j);
      if (h % 100 >= op.p) continue;
      const x = op.x + i * s + 1 + ((h >>> 8) % Math.max(1, s - 3));
      const y = op.y + j * s + ((h >>> 12) % Math.max(1, s - 3));
      if (op.parts && !inAny(op.parts, x, y)) continue;
      fillRect(b, v, x, y + 2, 2, 1, leaf);
      fillRect(b, v, x, y, 3, 2, pal[(op.rows ? j : h >>> 17) % pal.length]);
    }
  }
}

/**
 * The spans of the world row `wy` that lie inside any of the ellipses, merged, west to east.
 * @param {readonly Ellipse[]} parts @param {number} wy
 * @returns {[number, number][]}
 */
function spansAt(parts, wy) {
  /** @type {[number, number][]} */
  const out = [];
  for (const [cx, cy, rx, ry] of parts) {
    const t = 1 - ((wy - cy) / ry) ** 2;
    if (rx > 0 && ry > 0 && t > 0) {
      const d = rx * Math.sqrt(t);
      out.push([cx - d, cx + d]);
    }
  }
  if (out.length < 2) return out;
  out.sort((a, b) => a[0] - b[0]);
  const merged = [out[0]];
  for (const s of out.slice(1)) {
    const last = merged[merged.length - 1];
    if (s[0] <= last[1]) last[1] = Math.max(last[1], s[1]);
    else merged.push(s);
  }
  return merged;
}

/**
 * A union of ellipses less the union of `cut`, painted by row spans (a test per pixel costs ten times as much): at mip 1 a pixel is in when its centre is; below it
 * a pixel is weighed by the part covered on SUB rows.
 * @param {PixelBuf} b @param {View} v @param {BlobOp} op
 */
function paintBlob(b, v, op) {
  const [bx0, by0, bx1, by1] = boxOf(op.parts);
  const { x0, y0, x1, y1 } = span(b, v, bx0, by0, bx1 - bx0, by1 - by0);
  if (x1 <= x0 || y1 <= y0) return;
  const one = v.s === 1;
  const n = one ? 1 : SUB;
  const px = 1 / v.s;
  const cov = new Float32Array(x1 - x0);
  /** @type {PixelBuf | null} */
  let floor = null;
  /** @type {readonly number[]} */
  let flat = [0, 0, 0, 0];
  if (!op.kind) {
    flat = parseColor(/** @type {string} */ (op.c));
  } else if (one) {
    floor = new PixelBuf(x1 - x0, y1 - y0);
    texturedFloor(floor, { x: v.x + x0, y: v.y + y0, s: 1 }, op.kind, v.x + x0, v.y + y0, x1 - x0, y1 - y0, op.seed || 0);
    if (op.desat) desaturate(floor, 0, 0, floor.w, floor.h, op.desat);
  } else {
    flat = [...floorMean(op.kind, op.seed || 0, op.desat || 0), 255];
  }
  /** @param {number} a the world span's west edge @param {number} c its east edge @param {number} w the weight of this row */
  const add = (a, c, w) => {
    const p = (a - v.x) * v.s - x0;
    const q = (c - v.x) * v.s - x0;
    if (one) {
      for (let i = Math.max(0, Math.ceil(p - 0.5)); i < Math.min(cov.length, Math.ceil(q - 0.5)); i++) cov[i] += w;
      return;
    }
    for (let i = Math.max(0, Math.floor(p)); i < Math.min(cov.length, Math.ceil(q)); i++) cov[i] += w * overlap(i, i + 1, p, q);
  };
  for (let j = y0; j < y1; j++) {
    cov.fill(0);
    for (let k = 0; k < n; k++) {
      const wy = v.y + (j + (k + 0.5) / n) * px;
      const cut = op.cut && op.cut.length ? spansAt(op.cut, wy) : [];
      for (const [a, c] of spansAt(op.parts, wy)) {
        add(a, c, 1 / n);
        for (const [e, f] of cut) {
          const l = Math.max(a, e);
          const r = Math.min(c, f);
          if (r > l) add(l, r, -1 / n);
        }
      }
    }
    for (let i = 0; i < cov.length; i++) {
      if (cov[i] <= 0.001) continue;
      if (floor) {
        const o = ((j - y0) * floor.w + i) * 4;
        b.blend(x0 + i, j, floor.data[o], floor.data[o + 1], floor.data[o + 2], floor.data[o + 3]);
      } else {
        b.blend(x0 + i, j, flat[0], flat[1], flat[2], flat[3] * Math.min(1, cov[i]));
      }
    }
  }
}

/**
 * The ellipse test of a centre and radii, as the pixel buffer's own `ellipse` reads it.
 * @param {number} cx @param {number} cy @param {number} rx @param {number} ry
 * @returns {(wx: number, wy: number) => boolean}
 */
export const inEllipse = (cx, cy, rx, ry) => (wx, wy) => ((wx - cx) / rx) ** 2 + ((wy - cy) / ry) ** 2 <= 1;

/**
 * A filled ellipse as an operation.
 * @param {number} cx @param {number} cy @param {number} rx @param {number} ry @param {string} c
 * @returns {Op}
 */
export const ellipseOp = (cx, cy, rx, ry, c) => ({ t: 'shape', x: cx - rx, y: cy - ry, w: 2 * rx, h: 2 * ry, c, test: inEllipse(cx, cy, rx, ry) });

/**
 * An elliptic ring (a stroke of width `lw` along the ellipse), optionally dashed along its angle, and optionally only its upper (`arc` = "top") or lower half.
 * @param {number} cx @param {number} cy @param {number} rx @param {number} ry @param {number} lw @param {string} c
 * @param {{ dash?: number, arc?: 'top' | 'bottom' }} [o]
 * @returns {Op}
 */
export function ringOp(cx, cy, rx, ry, lw, c, o = {}) {
  const dash = o.dash || 0;
  return {
    t: 'shape', x: cx - rx - lw, y: cy - ry - lw, w: 2 * (rx + lw), h: 2 * (ry + lw), c,
    test: (wx, wy) => {
      const d = Math.hypot((wx - cx) / rx, (wy - cy) / ry);
      const inner = 1 - lw / (2 * Math.min(rx, ry));
      const outer = 1 + lw / (2 * Math.min(rx, ry));
      if (d < inner || d > outer) return false;
      if (o.arc === 'top' && wy > cy) return false;
      if (o.arc === 'bottom' && wy < cy) return false;
      if (!dash) return true;
      return Math.floor((Math.atan2((wy - cy) / ry, (wx - cx) / rx) + Math.PI) * (rx + ry) / 2 / dash) % 2 === 0;
    },
  };
}
