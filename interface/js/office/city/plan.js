// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, shared/world/city.ts and client/src/world/city/layout.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; coordinates are world px (the source's tiles times 16); the plan is v2 (CITY-LOOK 2): a block is 3456 by 592 (216 by 37 tiles) and holds one project, its building centred, with a built parcel and a garden each side (a lot is a variable-width parcel of a block, the source's lot grid is not kept); the projects' blocks come in pairs of rows (rows 4k + 2 and 4k + 3) ordered by a weighted ring (`projectOrder`), and the plan adds park blocks around them (`FILL`) and a square in block (0, 0); `blocksIn` and `sliceOf` cut the plan for a painter; the seeds hash `block:` and `lot:` texts (the source's Portuguese words); the walk grid, the doors for walkers, the teleport helpers and the chunks are not ported (nobody walks the streets); the decor is composed by `compose.js` since CITY-LOOK CL1 and the garden cells of the source are gone (the parks and gardens are composed whole); the sign's offset is `SIGN_DX`, door + 60.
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
// The city's plan v2 (CITY-LOOK 2): where each project's building stands (one project to a block, in row pairs), the blocks, the lots of each block, the extent the
// camera is bound to, and the slices of the plan that a painter reads (`blocksIn`, `sliceOf`). Pure: no page, no clock, no random source; the same input gives the
// same output. Units are world px (art px at 1:1); TILE is 16. The decor is `compose.js`'s.
import { TILE } from "../art/api.js";
import { fnv1a32 } from "../hash.js";

/** @typedef {{ x: number, y: number }} Point */
/** @typedef {{ x: number, y: number, w: number, h: number }} Rect */
/** A lot of the plan: a parcel of a block. `b` the block, `side` 0 (west) or 1 (east) of a side garden, `project` the id of the building a built parcel holds, `patio` the id of the building whose patio stands in a garden (at its west edge). @typedef {{ b: Point, side?: 0 | 1, patio?: string, x: number, y: number, w: number, h: number, seed: number, project?: string, kind: "built" | "garden" | "park" | "plaza" | "wing" }} PlanLot */
/** A building: its footprint, the block it stands in, whether it is a wide project and its floors (1 to 4). @typedef {{ id: string, x: number, y: number, w: number, h: number, b: Point, wide: boolean, floors: number }} PlanBuilding */
/** @typedef {Rect & { b: Point, kind: "project" | "park" | "square" }} PlanBlock */
/** @typedef {{ lots: PlanLot[], buildings: PlanBuilding[], blocks: PlanBlock[], home: Rect, extent: Rect, range: { bx0: number, bx1: number, by0: number, by1: number }, index: Map<string, number>, key: string }} CityPlan */
/** The part of a plan a painter reads: the blocks that meet a window, with their lots and buildings. `key` is the plan's, the same for every slice of it. @typedef {{ key: string, range: CityPlan["range"], index: Map<string, number>, blocks: PlanBlock[], lots: PlanLot[], buildings: PlanBuilding[] }} PlanSlice */
/** A decor item (composed by `compose.js`): its foot is at (x, y). @typedef {{ kind: string, variant: string | null, x: number, y: number, seed: number }} DecorItem */

export const SIDEWALK = 2 * TILE;
export const STREET = 5 * TILE;
/** A block, without its sidewalk: 3456 by 592. */
export const BLOCK_SIZE = Object.freeze({ w: 216 * TILE, h: 37 * TILE });
/** The distance between the origins of two neighbouring blocks: 3600 by 736. */
export const BLOCK_STRIDE = Object.freeze({ x: BLOCK_SIZE.w + 2 * SIDEWALK + STREET, y: BLOCK_SIZE.h + 2 * SIDEWALK + STREET });
/** A third of the square's block: the plaza lot (its middle third) and the wings (the two others). */
export const LOT = Object.freeze({ w: 72 * TILE, h: 37 * TILE });
/** The weight of a block's column against its row in the order of the pairs (A = 1.5). */
export const RING_A = 1.5;
/** A building's footprint: its columns are 256 px wide, it is 464 px high and it stands 32 px below its block's north edge. */
export const COL_PX = 256;
export const BUILDING_H = 464;
export const FOOT_Y = 32;
/** A wide project's footprint is clamped to this width. */
export const WIDE_MAX_W = 3328;
/** The first count of columns that is wide (more than 24 areas). */
export const WIDE_COLS = 14;
/** The fewest columns a building has (the core's 2 and one area), and what a project whose columns are unknown counts as. */
export const MIN_COLS = 3;
/** The built parcel runs this far either side of the footprint. */
export const PARCEL_MARGIN = 64;
/** A garden east of the building that is at least this wide holds the patio (260 px and the 30 before it, and the garden's own edge). */
export const PATIO_NEED = 320;
/** The sign's distance east of the door (3.4): clear of the door approach (door ± 20) and of the Halloween lanterns (door + 35). */
export const SIGN_DX = 60;
/** The blocks the plan adds around the project blocks and the square: 1 block east and west, 4 rows north and south. */
export const FILL = Object.freeze({ x: 1, y: 4 });
/** An item of a block stands inside the block grown by `SIDEWALK + REACH`: two such rects never meet (40 + 40 is the street). */
export const REACH = 40;
/** How far a block's ground is painted past its edge: the ring and the item reach before it, the ring and the street after (the cell of `cellOps`). */
const PAINT_BEFORE = SIDEWALK + REACH;
const PAINT_AFTER = SIDEWALK + STREET;

/** Whether a project of `cols` columns is wide. @param {number} cols */
export const isWide = (cols) => cols >= WIDE_COLS;
/** How many 1152 px thirds of a block a project of `cols` columns spans; kept for the readers that count by width. @param {number} cols */
export function spanOf(cols) {
  let n = 1;
  while (cols * COL_PX > n * LOT.w - 128 && n < 3) n++;
  return n;
}

/** The visual seed of a lot: `part` is `w`, `e`, `built`, `0`, `1` or `2`. @param {number} bx @param {number} by @param {string} part */
export const lotSeed = (bx, by, part) => fnv1a32(`lot:${bx},${by}:${part}`);

/** @param {Point} b */
const blockOrigin = (b) => ({ x: b.x * BLOCK_STRIDE.x, y: b.y * BLOCK_STRIDE.y });

// ------------------------------------------------------------------ where the projects go

/** The weight of a pair of rows `(bx, k)`: the larger of its two terms, then their hypot. @param {number} bx @param {number} k @returns {[number, number]} */
function pairWeight(bx, k) {
  const a = (Math.abs(bx) * BLOCK_STRIDE.x) / RING_A;
  const c = Math.abs((4 * k + 2.5) * BLOCK_STRIDE.y);
  return [Math.max(a, c), Math.hypot(a, c)];
}

/** @type {Point[]} */
let ordered = [];
let orderedR = 1;

/**
 * The project blocks in order (W2-58): the rows `by` with `by mod 4` in {2, 3} come in pairs `(bx, k)` (rows `4k + 2` and `4k + 3`), ordered by the pair's weight,
 * then its hypot, then `bx`, then `k`; within a pair the row nearer the square comes first. The first `n` blocks. No project stands in block (0, 0).
 * @param {number} n
 * @returns {Point[]}
 */
export function projectOrder(n) {
  if (ordered.length >= n) return ordered.slice(0, n);
  for (let R = Math.max(2, orderedR * 2); ; R *= 2) {
    const limit = (R * BLOCK_STRIDE.x) / RING_A;
    const K = Math.ceil(limit / (4 * BLOCK_STRIDE.y)) + 2;
    /** @type {{ bx: number, k: number, w: number, d: number }[]} */
    const pairs = [];
    for (let bx = -R; bx <= R; bx++) {
      for (let k = -K; k <= K; k++) {
        const [w, d] = pairWeight(bx, k);
        if (w <= limit) pairs.push({ bx, k, w, d });
      }
    }
    pairs.sort((p, q) => p.w - q.w || p.d - q.d || p.bx - q.bx || p.k - q.k);
    /** @type {Point[]} */
    const out = [];
    for (const p of pairs) {
      const rows = p.k < 0 ? [4 * p.k + 3, 4 * p.k + 2] : [4 * p.k + 2, 4 * p.k + 3];
      for (const y of rows) out.push({ x: p.bx, y });
    }
    orderedR = R;
    if (out.length >= n) {
      ordered = out;
      return ordered.slice(0, n);
    }
  }
}

// ------------------------------------------------------------------ the plan

/** @param {Rect} a @param {Rect} b */
const meets = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

/**
 * The rect a block paints into (its ground cell and its items' reach): the block grown by the ring and the reach before, and by the ring and the street after.
 * @param {Rect} blk @returns {Rect}
 */
export const paintReachOf = (blk) => ({ x: blk.x - PAINT_BEFORE, y: blk.y - PAINT_BEFORE, w: blk.w + PAINT_BEFORE + PAINT_AFTER, h: blk.h + PAINT_BEFORE + PAINT_AFTER });

/**
 * The city's plan for the projects, in the list's order: project `i` stands in block `projectOrder(n)[i]`, centred, with a built parcel and a garden each side.
 * @param {{ id: string, cols?: number, floors?: number }[]} projects
 * @returns {CityPlan}
 */
export function cityPlan(projects) {
  const list = Array.isArray(projects) ? projects : [];
  const order = projectOrder(list.length);
  /** @type {PlanBuilding[]} */
  const buildings = list.map((p, i) => {
    const read = Math.floor(Number(p.cols));
    const cols = Math.max(MIN_COLS, Number.isFinite(read) ? read : MIN_COLS);
    const f = Math.floor(Number(p.floors));
    const floors = Math.max(1, Math.min(4, Number.isFinite(f) ? f : 1));
    const w = Math.min(WIDE_MAX_W, cols * COL_PX);
    const b = order[i];
    const o = blockOrigin(b);
    return { id: String(p.id), x: o.x + BLOCK_SIZE.w / 2 - w / 2, y: o.y + FOOT_Y, w, h: BUILDING_H, b: { x: b.x, y: b.y }, wide: isWide(cols), floors };
  });
  const places = [{ x: 0, y: 0 }, ...order];
  const bx0 = Math.min(...places.map((b) => b.x)) - FILL.x;
  const bx1 = Math.max(...places.map((b) => b.x)) + FILL.x;
  const by0 = Math.min(...places.map((b) => b.y)) - FILL.y;
  const by1 = Math.max(...places.map((b) => b.y)) + FILL.y;
  const range = { bx0, bx1, by0, by1 };
  const owner = new Map(buildings.map((f) => [`${f.b.x},${f.b.y}`, f]));
  /** @type {PlanBlock[]} */
  const blocks = [];
  /** @type {PlanLot[]} */
  const lots = [];
  /** @type {Map<string, number>} */
  const index = new Map();
  for (let by = by0; by <= by1; by++) {
    for (let bx = bx0; bx <= bx1; bx++) {
      const o = blockOrigin({ x: bx, y: by });
      const f = owner.get(`${bx},${by}`);
      const kind = bx === 0 && by === 0 ? "square" : f ? "project" : "park";
      index.set(`${bx},${by}`, blocks.length);
      blocks.push({ b: { x: bx, y: by }, x: o.x, y: o.y, w: BLOCK_SIZE.w, h: BLOCK_SIZE.h, kind });
      /** @param {{ part: string, kind: PlanLot["kind"], x: number, w: number, side?: 0 | 1, project?: string, patio?: string }} l */
      const lot = (l) => lots.push({ b: { x: bx, y: by }, ...(l.side !== undefined ? { side: l.side } : {}), x: l.x, y: o.y, w: l.w, h: BLOCK_SIZE.h, seed: lotSeed(bx, by, l.part), ...(l.project !== undefined ? { project: l.project } : {}), ...(l.patio !== undefined ? { patio: l.patio } : {}), kind: l.kind });
      if (kind === "square") {
        lot({ part: "0", kind: "wing", x: o.x, w: LOT.w });
        lot({ part: "1", kind: "plaza", x: o.x + LOT.w, w: LOT.w });
        lot({ part: "2", kind: "wing", x: o.x + 2 * LOT.w, w: LOT.w });
      } else if (f) {
        const side = (BLOCK_SIZE.w - f.w - 2 * PARCEL_MARGIN) / 2;
        if (side > 0) lot({ part: "w", kind: "garden", side: 0, x: o.x, w: side });
        lot({ part: "built", kind: "built", project: f.id, x: f.x - PARCEL_MARGIN, w: f.w + 2 * PARCEL_MARGIN });
        if (side > 0) lot({ part: "e", kind: "garden", side: 1, x: f.x + f.w + PARCEL_MARGIN, w: side, ...(side >= PATIO_NEED ? { patio: f.id } : {}) });
      } else {
        lot({ part: "0", kind: "park", x: o.x, w: BLOCK_SIZE.w });
      }
    }
  }
  const first = buildings.slice(0, 2);
  /** @type {Rect} */
  let home;
  if (first.length) {
    const x0 = Math.min(...first.map((f) => f.x));
    const y0 = Math.min(...first.map((f) => f.y));
    home = { x: x0, y: y0, w: Math.max(...first.map((f) => f.x + f.w)) - x0, h: Math.max(...first.map((f) => f.y + f.h)) - y0 };
  } else home = { x: 0, y: 0, w: BLOCK_SIZE.w, h: BLOCK_SIZE.h };
  const nw = blocks[0];
  const se = blocks[blocks.length - 1];
  const extent = { x: nw.x - SIDEWALK, y: nw.y - SIDEWALK, w: se.x + se.w + SIDEWALK - (nw.x - SIDEWALK), h: se.y + se.h + SIDEWALK - (nw.y - SIDEWALK) };
  const text = `${buildings.map((f) => `${f.id}@${f.x},${f.y},${f.w},${f.floors}`).join(";")}|${lots.map((l) => `${l.x},${l.y},${l.w},${l.kind}`).join(";")}|${blocks.map((b) => b.kind[0]).join("")}`;
  return { lots, buildings, blocks, home, extent, range, index, key: fnv1a32(text).toString(16).padStart(8, "0") };
}

// ------------------------------------------------------------------ slices

/** The lots and buildings of each block of a plan or a slice, made once for the object. @type {WeakMap<object, Map<string, { lots: PlanLot[], buildings: PlanBuilding[] }>>} */
const PARTS = new WeakMap();

/**
 * The lots and buildings of a block of a plan or a slice.
 * @param {CityPlan | PlanSlice} p @param {Point} b
 * @returns {{ lots: PlanLot[], buildings: PlanBuilding[] }}
 */
export function partsOf(p, b) {
  let m = PARTS.get(p);
  if (!m) {
    m = new Map();
    for (const l of p.lots) {
      const k = `${l.b.x},${l.b.y}`;
      const e = m.get(k);
      if (e) e.lots.push(l);
      else m.set(k, { lots: [l], buildings: [] });
    }
    for (const f of p.buildings) {
      const k = `${f.b.x},${f.b.y}`;
      const e = m.get(k);
      if (e) e.buildings.push(f);
      else m.set(k, { lots: [], buildings: [f] });
    }
    PARTS.set(p, m);
  }
  return m.get(`${b.x},${b.y}`) || { lots: [], buildings: [] };
}

/**
 * The blocks of a plan or a slice whose reach rect (`paintReachOf`) meets `rect`, by arithmetic on `range` and `index`: the cost is the blocks met, not the plan.
 * @param {CityPlan | PlanSlice} p @param {Rect} rect
 * @returns {PlanBlock[]}
 */
export function blocksIn(p, rect) {
  const r = p.range;
  /** @type {PlanBlock[]} */
  const out = [];
  if (!r || !(rect.w > 0) || !(rect.h > 0)) return out;
  const ax = Math.max(r.bx0, Math.floor((rect.x - BLOCK_SIZE.w - PAINT_AFTER) / BLOCK_STRIDE.x));
  const bx = Math.min(r.bx1, Math.ceil((rect.x + rect.w + PAINT_BEFORE) / BLOCK_STRIDE.x));
  const ay = Math.max(r.by0, Math.floor((rect.y - BLOCK_SIZE.h - PAINT_AFTER) / BLOCK_STRIDE.y));
  const by = Math.min(r.by1, Math.ceil((rect.y + rect.h + PAINT_BEFORE) / BLOCK_STRIDE.y));
  for (let y = ay; y <= by; y++) {
    for (let x = ax; x <= bx; x++) {
      const i = p.index.get(`${x},${y}`);
      if (i === undefined) continue;
      const blk = p.blocks[i];
      if (meets(paintReachOf(blk), rect)) out.push(blk);
    }
  }
  return out;
}

/**
 * The slice of a plan that a painter of `rect` reads: the blocks of `blocksIn` with their lots and buildings. Its `index` and `range` cover the slice only, and its
 * `key` is the plan's.
 * @param {CityPlan | PlanSlice} plan @param {Rect} rect
 * @returns {PlanSlice}
 */
export function sliceOf(plan, rect) {
  const blocks = blocksIn(plan, rect);
  /** @type {PlanLot[]} */
  const lots = [];
  /** @type {PlanBuilding[]} */
  const buildings = [];
  /** @type {Map<string, number>} */
  const index = new Map();
  let bx0 = Infinity;
  let bx1 = -Infinity;
  let by0 = Infinity;
  let by1 = -Infinity;
  blocks.forEach((blk, i) => {
    index.set(`${blk.b.x},${blk.b.y}`, i);
    bx0 = Math.min(bx0, blk.b.x);
    bx1 = Math.max(bx1, blk.b.x);
    by0 = Math.min(by0, blk.b.y);
    by1 = Math.max(by1, blk.b.y);
    const parts = partsOf(plan, blk.b);
    lots.push(...parts.lots);
    buildings.push(...parts.buildings);
  });
  return { key: plan.key, range: blocks.length ? { bx0, bx1, by0, by1 } : { bx0: 0, bx1: -1, by0: 0, by1: -1 }, index, blocks, lots, buildings };
}
