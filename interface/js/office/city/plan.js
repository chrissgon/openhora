// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, shared/world/city.ts and client/src/world/city/layout.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; coordinates are world px (the source's tiles times 16); a lot is 72 by 37 tiles (the source's 14 by 12) and a block is 3 by 1 lots (the source's 3 by 2, because every interior's door is on its south wall), so the stride is 225 by 46 tiles; the plaza is the middle lot of block (0, 0), not the whole block; blocks are taken in weighted rings (the source's square spiral is the tie-break), and `cityPlan` gives each project its lots by span, with a garden for every other lot; the seeds hash `block:` and `lot:` texts (the source's Portuguese words); the walk grid, the doors for walkers, the teleport helpers and the chunks are not ported (nobody walks the streets); the decor (the source's `sidewalkDecor`, `lotDecor` and `plazaDecor`) is composed by `compose.js` since CITY-LOOK CL1, so `plan.js` keeps only what the ground art and the composer read of a garden lot (5 by 3 cells of 14 by 12 tiles, each with its own kind, seed and gate) and the sign's offset (`SIGN_DX`, door + 60).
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

// The city's plan: where each project's building stands, and the cells of its garden lots (CITY-WORLD, 2.2 and 2.3; the decor is `compose.js`'s). Pure: no page, no clock,
// no random source; the same input gives the same output. Units are world px (art px at 1:1); TILE is 16.
import { TILE } from "../art/api.js";
import { fnv1a32 } from "../hash.js";

/** @typedef {{ x: number, y: number }} Point */
/** @typedef {{ x: number, y: number, w: number, h: number }} Rect */
/** A lot of the plan: `b` the block, `i` the lot's place in it (0 to 2), `x` and `y` its north west corner, `seed` its visual seed. */
/** @typedef {{ b: Point, i: number, x: number, y: number, seed: number, project: string | null, garden: boolean, plaza: boolean }} PlanLot */
/** A building: its footprint, the block and lot where it starts, the lots it takes, and whether it is a wide project (a block of its own). */
/** @typedef {{ id: string, x: number, y: number, w: number, h: number, b: Point, i: number, span: number, wide: boolean }} PlanBuilding */
/** @typedef {{ lots: PlanLot[], buildings: PlanBuilding[], blocks: (Rect & { b: Point })[], extent: Rect, key: string }} CityPlan */
/** A decor item (composed by `compose.js`): its foot is at (x, y). @typedef {{ kind: string, variant: string | null, x: number, y: number, seed: number }} DecorItem */

/** A lot is 72 by 37 tiles: a four-column building plus 64 px side yards (its depth: 32 px of back yard, 464 of building and 96 of front yard). */
export const LOT = Object.freeze({ w: 72 * TILE, h: 37 * TILE });
/** A block is 3 lots wide and 1 deep. */
export const BLOCK = Object.freeze({ w: 3, h: 1 });
export const SIDEWALK = 2 * TILE;
export const STREET = 5 * TILE;
/** The distance between the origins of two neighbouring blocks: 225 by 46 tiles. */
export const BLOCK_STRIDE = Object.freeze({ x: BLOCK.w * LOT.w + 2 * SIDEWALK + STREET, y: BLOCK.h * LOT.h + 2 * SIDEWALK + STREET });
/** A block, without its sidewalk. */
export const BLOCK_SIZE = Object.freeze({ w: BLOCK.w * LOT.w, h: BLOCK.h * LOT.h });
/** The plaza is the middle lot of block (0, 0). */
export const PLAZA = Object.freeze({ b: Object.freeze({ x: 0, y: 0 }), i: 1 });
/** The weight of a block's column against its row in the ring order (A = 1.5). */
export const RING_A = 1.5;
/** A building's footprint: its columns are 256 px wide, it is 464 px high, and it stands 64 px from the lot's west edge and 32 from its north edge. */
export const COL_PX = 256;
export const BUILDING_H = 464;
export const FOOT_OFFSET = Object.freeze({ x: 64, y: 32 });
/** A wide project is a block of its own, its footprint clamped to this width. */
export const WIDE_MAX_W = 3328;
/** The first count of columns that is wide (more than 24 areas). */
export const WIDE_COLS = 14;
/** Free width east of a building that makes a patio: the patio's 260 and the 30 before it. */
export const PATIO_NEED = 290;
// ------------------------------------------------------------------ the blocks' order

/**
 * The blocks in a square spiral from (0, 0): east, south, west, north, with steps 1, 1, 2, 2, 3, 3... (the source's `blockSpiral`, as a list of `count` blocks).
 * @param {number} count
 * @returns {Point[]}
 */
function spiral(count) {
  let x = 0;
  let y = 0;
  /** @type {Point[]} */
  const out = [{ x, y }];
  const dirs = [[1, 0], [0, 1], [-1, 0], [0, -1]];
  for (let len = 1, d = 0; out.length < count; len++) {
    for (let turn = 0; turn < 2 && out.length < count; turn++, d++) {
      const dir = dirs[d % 4];
      for (let i = 0; i < len && out.length < count; i++) {
        x += dir[0];
        y += dir[1];
        out.push({ x, y });
      }
    }
  }
  return out;
}

/** @type {Point[]} */
let ordered = [];

/**
 * The first `n` blocks in order: by `max(|bx| * 3600 / A, |by| * 736)`, then by the distance in px, then by the spiral's index. The weighted ring of weight
 * `736 * R` lies inside the spiral's square of side `2R + 1`, so the order is exact for every block of that weight or less; the radius doubles until `n`
 * blocks are exact.
 * @param {number} n
 * @returns {Point[]}
 */
export function blockOrder(n) {
  if (ordered.length >= n) return ordered.slice(0, n);
  const weight = (/** @type {Point} */ b) => Math.max((Math.abs(b.x) * BLOCK_STRIDE.x) / RING_A, Math.abs(b.y) * BLOCK_STRIDE.y);
  const dist = (/** @type {Point} */ b) => Math.hypot(b.x * BLOCK_STRIDE.x, b.y * BLOCK_STRIDE.y);
  for (let radius = 4; ; radius *= 2) {
    const side = 2 * radius + 1;
    ordered = spiral(side * side)
      .map((b, index) => ({ b, index }))
      .sort((p, q) => weight(p.b) - weight(q.b) || dist(p.b) - dist(q.b) || p.index - q.index)
      .filter((e) => weight(e.b) <= BLOCK_STRIDE.y * radius)
      .map((e) => e.b);
    if (ordered.length >= n) return ordered.slice(0, n);
  }
}

/** The visual seed of a block. @param {Point} b */
export const blockSeed = (b) => fnv1a32(`block:${b.x},${b.y}`);
/** The visual seed of a lot, from its place in the lot grid (3 lots a block, 1 row). @param {Point} b @param {number} i */
export const lotSeed = (b, i) => fnv1a32(`lot:${b.x * BLOCK.w + i},${b.y}`);

/** @param {Point} b */
const blockOrigin = (b) => ({ x: b.x * BLOCK_STRIDE.x, y: b.y * BLOCK_STRIDE.y });

// ------------------------------------------------------------------ the plan

/**
 * How many lots a project of `cols` columns takes: the smallest n with `cols * 256 <= n * 1152 - 128`. 1 up to 4 columns, 2 up to 8, 3 up to 13.
 * @param {number} cols
 */
export function spanOf(cols) {
  let n = 1;
  while (cols * COL_PX > n * LOT.w - 2 * FOOT_OFFSET.x && n < BLOCK.w) n++;
  return n;
}

/** The fewest columns a building has (the core's 2 and one area), and what a project whose columns are unknown counts as. */
export const MIN_COLS = 3;

/** The sign's distance east of the door (CITY-LOOK 3.4): clear of the door approach (door ± 20) and of the Halloween lanterns (door + 35). */
export const SIGN_DX = 60;

/** Whether a project of `cols` columns is wide: a block of its own. @param {number} cols */
export const isWide = (cols) => cols >= WIDE_COLS;

/**
 * The city's plan for the projects, in the list's order.
 * - Blocks come in ring order; a project takes `span` consecutive lots in one block, never across the plaza; what is left of a block that is too short is
 *   garden, and the project goes to the next block's first lot.
 * - A wide project takes a whole block of its own (never block (0, 0), which holds the plaza), its footprint clamped to 3328 by 464.
 * - The city is every block up to the one that holds the last project's last lot (block (0, 0) when there is none); every lot with no project is a garden, but
 *   the plaza.
 * @param {{ id: string, cols?: number }[]} projects
 * @returns {CityPlan}
 */
export function cityPlan(projects) {
  const list = Array.isArray(projects) ? projects : [];
  const wanted = list.map((p) => {
    const read = Math.floor(Number(p.cols));
    const cols = Math.max(MIN_COLS, Number.isFinite(read) ? read : MIN_COLS);
    const wide = isWide(cols);
    return { id: String(p.id), cols, wide, span: wide ? BLOCK.w : spanOf(cols) };
  });
  /** @type {Map<string, { id: string, i: number, span: number, wide: boolean, cols: number }[]>} */
  const placed = new Map();
  let blockIdx = 0;
  let next = 0;
  for (const p of wanted) {
    for (;;) {
      const b = blockOrder(blockIdx + 1)[blockIdx];
      const plaza = b.x === PLAZA.b.x && b.y === PLAZA.b.y;
      let start = next;
      while (start < BLOCK.w && plaza && start === PLAZA.i) start++;
      let fits = !p.wide || (!plaza && next === 0);
      for (let k = start; fits && k < start + p.span; k++) if (k >= BLOCK.w || (plaza && k === PLAZA.i)) fits = false;
      if (!fits) {
        blockIdx++;
        next = 0;
        continue;
      }
      const key = `${b.x},${b.y}`;
      placed.set(key, [...(placed.get(key) || []), { id: p.id, i: start, span: p.span, wide: p.wide, cols: p.cols }]);
      next = start + p.span;
      break;
    }
  }
  /** @type {PlanLot[]} */
  const lots = [];
  /** @type {PlanBuilding[]} */
  const buildings = [];
  /** @type {(Rect & { b: Point })[]} */
  const blocks = [];
  for (const b of blockOrder(blockIdx + 1)) {
    const o = blockOrigin(b);
    blocks.push({ b, x: o.x, y: o.y, w: BLOCK_SIZE.w, h: BLOCK_SIZE.h });
    const here = placed.get(`${b.x},${b.y}`) || [];
    for (let i = 0; i < BLOCK.w; i++) {
      const plaza = b.x === PLAZA.b.x && b.y === PLAZA.b.y && i === PLAZA.i;
      const owner = here.find((e) => i >= e.i && i < e.i + e.span);
      lots.push({ b, i, x: o.x + i * LOT.w, y: o.y, seed: lotSeed(b, i), project: owner ? owner.id : null, garden: !plaza && !owner, plaza });
    }
    for (const e of here) {
      const w = e.wide ? Math.min(WIDE_MAX_W, e.cols * COL_PX) : e.cols * COL_PX;
      buildings.push({ id: e.id, x: o.x + e.i * LOT.w + FOOT_OFFSET.x, y: o.y + FOOT_OFFSET.y, w, h: BUILDING_H, b, i: e.i, span: e.span, wide: e.wide });
    }
  }
  const x0 = Math.min(...blocks.map((r) => r.x)) - SIDEWALK;
  const y0 = Math.min(...blocks.map((r) => r.y)) - SIDEWALK;
  const x1 = Math.max(...blocks.map((r) => r.x + r.w)) + SIDEWALK;
  const y1 = Math.max(...blocks.map((r) => r.y + r.h)) + SIDEWALK;
  const extent = { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
  const text = `${buildings.map((f) => `${f.id}@${f.x},${f.y},${f.w}`).join(";")}|${lots.map((l) => `${l.x},${l.y}${l.plaza ? "p" : l.garden ? "g" : ""}`).join(";")}`;
  return { lots, buildings, blocks, extent, key: fnv1a32(text).toString(16).padStart(8, "0") };
}

// ------------------------------------------------------------------ the garden lots' cells

/** The kinds of a garden cell (the source's GARDEN_KINDS). */
export const GARDEN_KINDS = Object.freeze(["park", "pond", "orchard", "cafe"]);
/** A garden lot is tiled by 5 by 3 cells of 14 by 12 tiles (224 by 192 px); 2 by 1 tiles are left over as lawn. */
export const CELL = Object.freeze({ w: 14 * TILE, h: 12 * TILE, cols: 5, rows: 3 });

/**
 * The seed of a garden cell: `lotSeed * 16 + cell` (the cells are numbered row by row, 0 to 14).
 * @param {number} lotSeed @param {number} cell
 */
export const cellSeed = (lotSeed, cell) => lotSeed * 16 + cell;

/**
 * The kind of a garden cell: `GARDEN_KINDS[(fnv1a32("cell:<cellSeed>:<cell>") >>> 13) % 4]`, so the lots differ from one another (the hash's low two bits
 * depend only on the low two bits of each character, so they are not used).
 * @param {number} lotSeed @param {number} cell
 */
export const cellKind = (lotSeed, cell) => GARDEN_KINDS[(fnv1a32(`cell:${cellSeed(lotSeed, cell)}:${cell}`) >>> 13) % GARDEN_KINDS.length];

/**
 * The gate a garden cell's picture has: a top-row cell faces north, a bottom-row cell faces south, a middle-row cell has none.
 * @param {number} cell
 * @returns {"n" | "s" | null}
 */
export const cellGate = (cell) => {
  const row = Math.floor(cell / CELL.cols);
  return row === 0 ? "n" : row === CELL.rows - 1 ? "s" : null;
};
