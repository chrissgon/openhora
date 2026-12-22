// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/city/layout.ts (`sidewalkDecor`, `lotDecor`, `plazaDecor`, `blockDecor`). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: per-block composition with features and a placer; park and garden templates, the square's wings, dress slots and tree rows are new; Habblaud's `blockDecor` (layout.ts:418) is a different function of the same name. In this first step (CITY-LOOK CL1) the composition is today's: sidewalk rows by the 96 px slot rule, the plaza, the garden cells and the built lot, every piece through one placer per block that keeps every keep-out and every other piece clear (the placer, the dress slots by kind of place and the invariant are new); the features, the templates and the slices come with the later steps.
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

// The city's decor, composed one block at a time (CITY-LOOK 3): the sidewalks, the plaza, the garden cells and the built lots of a block, each piece asked of one
// placer in a fixed order (keep-outs, structure, dress items, furniture, trees, hedges and edge beds, low fill) that keeps every piece clear of every keep-out
// and of every piece already placed. Pure: no page, no clock, no random source (every draw is a `mulberry32` of a hashed text); the same plan and dress give the
// same list. Units are world px (art px at 1:1); TILE is 16.
import { TILE } from "../art/api.js";
import { mulberry32 } from "../art/core/rng.js";
import { fnv1a32 } from "../hash.js";
import { CELL, COL_PX, LOT, PATIO_NEED, SIDEWALK, SIGN_DX, cellGate, cellKind, cellSeed } from "./plan.js";
import { DRESS_ITEMS, DRESS_VARIANTS, YARD_STEP, sizeOf } from "./sizes.js";

/** @typedef {import("./plan.js").CityPlan} CityPlan */
/** @typedef {import("./plan.js").PlanBuilding} PlanBuilding */
/** @typedef {import("./plan.js").DecorItem} DecorItem */
/** @typedef {{ x: number, y: number, w: number, h: number }} Rect */
/**
 * A keep-out: a rect no item may meet (its sprite rect grown by 2), except the item that owns it. `owner` is `<class>:<name>`: the class (`building`, `approach`,
 * `path`, `bed`, `deck`, `treebed`, `pond`, `fountain`, `patio`) is what a row's `on` list names; `water` (a pond's parts) is what a `rim` kind keeps clear of.
 * @typedef {{ rect: Rect, owner: string, water?: Rect[] }} Keepout
 */
/** @typedef {{ alternatives?: { x: number, y: number }[], owner?: string, ground?: boolean, keepout?: string, quiet?: boolean }} PlaceOptions */
/** A request's options: the placer's, and the pool it belongs to (`k` of the pool's requests stand at most). @typedef {PlaceOptions & { pool?: { id: string, k: number } }} RequestOptions */

/** A sidewalk slot keeps this far from a door's x, and from a path's mouth. */
export const DOOR_CLEAR = 48;
export const MOUTH_CLEAR = 24;
/** The door approach: the keep-out of the entrance path spans the door's x ± this much. */
export const APPROACH = 20;
/** The distance between two sidewalk slots. */
export const SLOT = 96;
/** Every piece's rect is grown by this much before it is checked against the keep-outs and the pieces already placed. */
export const GAP = 2;
/** Two trees may overlap up to this part of the smaller sprite, if their bases keep this far apart and their feet differ by this much in y. */
const TREE_OVERLAP = 0.4;
const TREE_BASE_GAP = 4;
const TREE_FEET = 8;
/** The base rect of a piece is this high, centred on the foot. */
const BASE_H = 6;
/** The width of a column of the placer's index. */
const COLUMN = 64;
const TREES = new Set(["tree", "pine"]);

/** The order the placer is asked in (3.6): the layer of each request. */
const LAYER = Object.freeze({ structure: 2, dress: 3, furniture: 4, trees: 5, hedges: 6, fill: 7 });

/** @param {Rect} r @param {number} n @returns {Rect} */
const grow = (r, n) => ({ x: r.x - n, y: r.y - n, w: r.w + 2 * n, h: r.h + 2 * n });
/** Half-open rects: `[x, x + w)`. @param {Rect} a @param {Rect} b */
export const meets = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
/** @param {Rect} a @param {Rect} b */
const overlapArea = (a, b) => Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
/** The gap between two rects: the larger of the two axes' gaps (negative while they overlap on both). @param {Rect} a @param {Rect} b */
const gapOf = (a, b) => Math.max(a.x - (b.x + b.w), b.x - (a.x + a.w), a.y - (b.y + b.h), b.y - (a.y + a.h));

/**
 * The sprite rect of an item: its row's box with the foot at the item's (x, y).
 * @param {{ x: number, y: number }} it @param {import("./sizes.js").SizeRow} row @returns {Rect}
 */
export const spriteRect = (it, row) => ({ x: it.x - row.ax, y: it.y - row.ay, w: row.w, h: row.h });
/** The base rect of an item: `bw` wide and 6 high, centred on the foot. @param {{ x: number, y: number }} it @param {import("./sizes.js").SizeRow} row @returns {Rect} */
export const baseRect = (it, row) => ({ x: it.x - row.bw / 2, y: it.y - BASE_H / 2, w: row.bw, h: BASE_H });

/**
 * The placer of one block (3.6). `place(item, options)` puts an item where it is asked, or on its first `alternatives` spot that fits, or drops it; it returns
 * whether the item stands. An item is placed only when all three rules hold:
 *   1. its sprite rect grown by 2 meets no keep-out, except one it owns (`options.owner` equals the keep-out's owner) or one its row's `on` list names by class;
 *      a `rim` kind may meet a pond's rect but not the water of any of its parts;
 *   2. its sprite rect grown by 2 meets no placed item's sprite rect, except two trees (round or pine) whose bases are 4 apart or more, whose feet differ by
 *      8 or more in y and whose sprites overlap by 40 % of the smaller or less;
 *   3. its foot is inside `bounds` (the block and its sidewalk ring), never in the street.
 * `options.ground` marks a pavement or a deck (the entrance path, the patio): it takes the rules 1 and 3 and the other items are not kept off it by rule 2 (they
 * are by the keep-out that `options.keepout` names, which the pavement leaves behind). The items placed are in `items` in the order they were placed, the
 * ones that did not fit in `dropped` (`options.quiet` leaves a refusal out of it: a pool's slot that is refused may be made up by the next one).
 * @param {{ keepouts?: readonly Keepout[], bounds?: Rect | null }} [setup]
 */
export function createPlacer(setup = {}) {
  /** @type {Keepout[]} */
  const outs = (setup.keepouts || []).map((k) => ({ ...k }));
  const bounds = setup.bounds || null;
  /** @typedef {{ item: DecorItem, rect: Rect, base: Rect, tree: boolean }} Placed */
  /** The pieces placed, in columns of `COLUMN` px of x (a piece is in every column its sprite rect reaches), so a check meets only its neighbours. @type {Map<number, Placed[]>} */
  const placed = new Map();
  /** @type {DecorItem[]} */
  const items = [];
  /** @type {DecorItem[]} */
  const dropped = [];

  /** @param {DecorItem} it @param {import("./sizes.js").SizeRow} row @param {PlaceOptions} options */
  function fits(it, row, options) {
    if (bounds && !(it.x >= bounds.x && it.x < bounds.x + bounds.w && it.y >= bounds.y && it.y < bounds.y + bounds.h)) return false;
    const rect = spriteRect(it, row);
    const near = grow(rect, GAP);
    for (const k of outs) {
      if (options.owner !== undefined && k.owner === options.owner) continue;
      const cls = k.owner.split(":")[0];
      if (row.on && row.on.includes(cls)) continue;
      if (row.rim && cls === "pond" && k.water) {
        if (k.water.some((w) => meets(near, w))) return false;
        continue;
      }
      if (meets(near, k.rect)) return false;
    }
    const base = baseRect(it, row);
    const tree = TREES.has(it.kind);
    const last = Math.floor((near.x + near.w - 1) / COLUMN);
    for (let c = Math.floor(near.x / COLUMN); c <= last; c++) for (const e of placed.get(c) || []) {
      if (!meets(near, e.rect)) continue;
      if (tree && e.tree && gapOf(base, e.base) >= TREE_BASE_GAP && Math.abs(it.y - e.item.y) >= TREE_FEET && overlapArea(rect, e.rect) <= TREE_OVERLAP * Math.min(rect.w * rect.h, e.rect.w * e.rect.h)) continue;
      return false;
    }
    return true;
  }

  return {
    items,
    dropped,
    /** @param {Keepout} k */
    addKeepout(k) {
      outs.push({ ...k });
    },
    /**
     * @param {DecorItem} item @param {PlaceOptions} [options]
     * @returns {boolean}
     */
    place(item, options = {}) {
      const row = sizeOf(item.kind, item.variant);
      const spots = [{ x: item.x, y: item.y }, ...(options.alternatives || [])];
      for (const s of spots) {
        const it = { kind: item.kind, variant: item.variant, x: Math.round(s.x), y: Math.round(s.y), seed: item.seed >>> 0 };
        if (!row || !fits(it, row, options)) continue;
        const rect = spriteRect(it, row);
        if (!options.ground) {
          const entry = { item: it, rect, base: baseRect(it, row), tree: TREES.has(it.kind) };
          for (let c = Math.floor(rect.x / COLUMN); c <= Math.floor((rect.x + rect.w - 1) / COLUMN); c++) {
            const list = placed.get(c);
            if (list) list.push(entry);
            else placed.set(c, [entry]);
          }
        }
        if (options.keepout) outs.push({ rect, owner: options.keepout });
        items.push(it);
        return true;
      }
      if (!options.quiet) dropped.push({ kind: item.kind, variant: item.variant, x: Math.round(item.x), y: Math.round(item.y), seed: item.seed >>> 0 });
      return false;
    },
  };
}

/** @typedef {{ layer: number, item: DecorItem, options: RequestOptions }} Request */

/**
 * The requests of a block, collected by the passes below and placed in layer order (the order they were asked in breaks ties).
 * @param {Request[]} out
 */
const asker = (out) =>
  /** @param {number} layer @param {string} kind @param {string | null} variant @param {number} x @param {number} y @param {number} seed @param {RequestOptions} [options] */
  (layer, kind, variant, x, y, seed, options = {}) => {
    out.push({ layer, item: { kind, variant, x, y, seed: seed >>> 0 }, options });
  };

/**
 * The sidewalks of a block (3.2): on the north and south sides a slot every 96 px from x = 48, a lamp where `k mod 4 = 2` and a street tree elsewhere, one bench a
 * side with chance 0.7 in the tree gap nearest the block's middle; on the west and east sides trees every 96 px from y = 48 and a lamp at the middle slot. A
 * side's trees are all round, or all pines when the side's seed is a multiple of 5. No slot is within 48 of a door or 24 of a path's mouth.
 * @param {ReturnType<typeof asker>} ask @param {Rect & { b: { x: number, y: number } }} blk @param {number[]} doors @param {(kind: string) => string | null} dressed
 */
function sidewalkRequests(ask, blk, doors, dressed) {
  const at = `${blk.b.x},${blk.b.y}`;
  const clear = (/** @type {number} */ x) => doors.every((d) => Math.abs(x - d) >= DOOR_CLEAR && (x < d - 18 - MOUTH_CLEAR || x > d + 18 + MOUTH_CLEAR));
  const across = Math.floor(blk.w / SLOT);
  for (const side of /** @type {const} */ (["n", "s"])) {
    const pines = fnv1a32(`side:${at}:${side}`) % 5 === 0;
    const treeY = side === "n" ? blk.y - 4 : blk.y + blk.h + 28;
    const lampY = side === "n" ? blk.y - 6 : blk.y + blk.h + 26;
    for (let k = 0; k < across; k++) {
      const x = blk.x + 48 + SLOT * k;
      if (!clear(x)) continue;
      const seed = fnv1a32(`street:${at}:${side}:${k}`);
      if (k % 4 === 2) ask(LAYER.structure, "lamp", dressed("lamp"), x, lampY, seed);
      else ask(LAYER.trees, pines ? "pine" : "tree", null, x, treeY, seed);
    }
    const draw = mulberry32(fnv1a32(`bench:${at}:${side}`))();
    if (draw < 0.7) {
      const middle = blk.x + blk.w / 2;
      const gaps = Array.from({ length: across - 1 }, (_, k) => blk.x + SLOT * (k + 1)).filter(clear).sort((p, q) => Math.abs(p - middle) - Math.abs(q - middle) || p - q);
      if (gaps.length) ask(LAYER.furniture, "bench", null, gaps[0], side === "n" ? blk.y - 10 : blk.y + blk.h + 10, fnv1a32(`bench:${at}:${side}:seed`));
    }
  }
  const down = Math.floor((blk.h - 48) / SLOT) + 1;
  for (const side of /** @type {const} */ (["w", "e"])) {
    const pines = fnv1a32(`side:${at}:${side}`) % 5 === 0;
    const x = side === "w" ? blk.x - 16 : blk.x + blk.w + 16;
    for (let j = 0; j < down; j++) {
      const y = blk.y + 48 + SLOT * j;
      const seed = fnv1a32(`street:${at}:${side}:${j}`);
      if (j === Math.floor(down / 2)) ask(LAYER.structure, "lamp", dressed("lamp"), x, y, seed);
      else ask(LAYER.trees, pines ? "pine" : "tree", null, x, y, seed);
    }
  }
}

/**
 * The plaza lot: the fountain centred, benches around it, a tree, pine, flower bed and bushes in each corner, and a lamp in each (the source's `plazaDecor`, cut to
 * one lot); the fountain's rect is the keep-out the others keep off.
 * @param {ReturnType<typeof asker>} ask @param {import("./plan.js").PlanLot} lot @param {(kind: string) => string | null} dressed
 */
function plazaRequests(ask, lot, dressed) {
  const X = (/** @type {number} */ t) => lot.x + t * TILE;
  const Y = (/** @type {number} */ t) => lot.y + t * TILE;
  const cx = lot.x + LOT.w / 2;
  const cy = lot.y + LOT.h / 2;
  ask(LAYER.structure, "fountain", null, cx, cy - 40 + 78, 1, { keepout: "fountain:plaza" });
  for (const dx of [-96, 96]) {
    ask(LAYER.furniture, "bench", null, cx + dx, cy - 44, 3 + dx);
    ask(LAYER.furniture, "bench", null, cx + dx, cy + 74, 4 + dx);
  }
  /** @type {[number, number][]} */
  const corners = [[6, 8], [66, 8], [6, 33], [66, 33]];
  corners.forEach(([tx, ty], i) => {
    ask(LAYER.trees, i % 2 ? "pine" : "tree", null, X(tx - 1.5), Y(ty), 100 + i * 7);
    ask(LAYER.trees, "tree", null, X(tx + 1.5), Y(ty + 0.4), 200 + i * 11);
    ask(LAYER.hedges, "flowers", null, X(tx), Y(ty + 1.6), 300 + i);
    ask(LAYER.fill, "bush", null, X(tx - 3), Y(ty + 1.4), 400 + i);
    ask(LAYER.fill, "bush", null, X(tx + 3), Y(ty + 1.2), 500 + i);
  });
  /** @type {[number, number][]} */
  const lamps = [[12, 4], [60, 4], [12, 32], [60, 32]];
  for (const [tx, ty] of lamps) ask(LAYER.structure, "lamp", dressed("lamp"), X(tx) + 8, Y(ty) + 10, tx * 3 + ty);
}

/**
 * A garden lot: 15 cells, each with its own kind and seed. A cell has the low decor of the source's empty-lot rule (beds, benches, umbrellas, bushes, rocks and
 * planters) with its edge hedge on the sidewalk side (a hedge every 36 px, a bed in every third slot, a gap at the gate), and the lot holds its tall decor (round
 * trees and pines) only on the interior cell corners where `(i + j + lotSeed)` is even.
 * @param {ReturnType<typeof asker>} ask @param {import("./plan.js").PlanLot} lot
 */
function gardenRequests(ask, lot) {
  for (let cell = 0; cell < CELL.cols * CELL.rows; cell++) {
    const col = cell % CELL.cols;
    const row = Math.floor(cell / CELL.cols);
    const seed = cellSeed(lot.seed, cell);
    const kind = cellKind(lot.seed, cell);
    const gate = cellGate(cell);
    const rng = mulberry32((seed ^ 0x5bd1e995) >>> 0);
    const s = () => Math.floor(rng() * 1e9);
    const ox = lot.x + col * CELL.w;
    const oy = lot.y + row * CELL.h;
    const X = (/** @type {number} */ t) => ox + t * TILE;
    const Y = (/** @type {number} */ t) => oy + t * TILE;
    if (gate) {
      const edgeY = gate === "n" ? oy + 18 : oy + CELL.h - 12;
      for (let k = 0; k < 6; k++) {
        const x = ox + 18 + 36 * k;
        if (x + 17 > ox + 80 && x - 17 < ox + 144) continue; // the gate's opening
        ask(LAYER.hedges, k % 3 === 1 ? "flowers" : "hedge", null, x, edgeY, seed + k * 3);
      }
    }
    const cxT = 7;
    const cyT = 6;
    switch (kind) {
      case "park":
        ask(LAYER.fill, "bush", null, X(3.5), Y(gate === "n" ? 9.2 : 8.4), s());
        ask(LAYER.hedges, "flowers", null, X(cxT), Y(cyT + 0.6), s());
        ask(LAYER.furniture, "bench", null, X(cxT), Y(cyT - 1.2), s());
        break;
      case "pond":
        ask(LAYER.fill, "rock", null, X(3.2), Y(cyT + 2.2), s());
        ask(LAYER.fill, "rock", null, X(10.4), Y(cyT - 1.8), s());
        ask(LAYER.fill, "bush", null, X(4.6), Y(cyT - 2.6), s());
        ask(LAYER.fill, "bush", null, X(9.5), Y(cyT + 2.8), s());
        break;
      case "cafe":
        ask(LAYER.furniture, "table", null, X(4), Y(cyT + 0.5), s());
        ask(LAYER.furniture, "table", null, X(10), Y(cyT + 0.5), s());
        ask(LAYER.furniture, "planter", null, X(cxT), Y(cyT - 2.5), s());
        break;
      default:
        break; // the orchard has trees only, and they stand on the lot's corners
    }
  }
  for (let i = 1; i < CELL.cols; i++) {
    for (let j = 1; j < CELL.rows; j++) {
      if ((i + j + lot.seed) % 2 !== 0) continue;
      ask(LAYER.trees, ((lot.seed >>> 3) + i) % 4 === 0 ? "pine" : "tree", null, lot.x + CELL.w * i, lot.y + CELL.h * j, lot.seed + i * 7 + j * 13);
    }
  }
}

/**
 * A built lot (3.4): a hedge row along the back yard, the entrance path and the sign (at the door + 60) in the front yard, hedges and beds along the front, the
 * patio east of the building when the free width is at least 290, and the dress's items by kind of place (`sizes.js`): lanterns by the door, items in the yard
 * slots, hooks on the patio. The building's door is 256 px from its west edge.
 * @param {ReturnType<typeof asker>} ask @param {PlanBuilding} f @param {CityPlan} plan @param {string | null} dress @param {(kind: string) => string | null} dressed
 */
function builtRequests(ask, f, plan, dress, dressed) {
  const lot = indexOf(plan).lots.get(`${f.b.x},${f.b.y},${f.i}`);
  if (!lot) return;
  const spanW = f.span * LOT.w;
  const seed = lot.seed;
  const bottom = f.y + f.h;
  const door = f.x + COL_PX;
  const owner = `approach:${f.id}`;
  ask(LAYER.structure, "path", null, door, bottom + 90, seed, { owner, ground: true });
  ask(LAYER.structure, "sign", dressed("sign"), door + SIGN_DX, bottom + 40, seed + 1);
  const free = lot.x + spanW - (f.x + f.w);
  const patio = free >= PATIO_NEED ? f.x + f.w + 30 : null;
  if (patio !== null) ask(LAYER.structure, "patio", null, patio + 130, bottom - 3, seed + 2, { ground: true, keepout: `patio:${f.id}` });
  const places = dress ? DRESS_ITEMS[dress] : null;
  if (places) {
    for (const it of places.door) ask(LAYER.dress, it.kind, it.variant, door + it.dx, bottom + it.dy, seed + door + it.dx + it.dy);
    if (places.yard) yardRequests(ask, f, places.yard, door, bottom, seed);
    if (patio !== null) {
      for (const it of places.patio) {
        const x = patio + it.dx;
        ask(LAYER.dress, it.kind, it.variant, x, bottom + it.dy, seed + x, { alternatives: [-40, 40, -80, 80].map((d) => ({ x: x + d, y: bottom + it.dy })) });
      }
    }
  }
  if (patio !== null) {
    ask(LAYER.furniture, "parasol", null, patio + 60, bottom - 42, seed + 3);
    ask(LAYER.furniture, "parasol", null, patio + 190, bottom - 42, seed + 4);
  }
  for (let x = 18; x <= spanW - 18; x += 36) ask(LAYER.hedges, "hedge", null, lot.x + x, lot.y + 28, seed + x);
  for (let x = f.x + 21; x <= f.x + f.w - 40; x += 38) {
    if (Math.abs(x - door) < 54) continue;
    ask(LAYER.hedges, "hedge", null, x, bottom + 30, seed + x * 3);
  }
  for (const x of [f.x + 135, f.x + f.w - 125]) ask(LAYER.hedges, "flowers", null, x, bottom + 60, seed + x);
}

/**
 * The yard slots of a building (3.6, `yard`): one every 64 px from `f.x + 32` to `f.x + f.w - 32`, leaving out `[door - 64, door + 96)`, taken from the door
 * outwards, west before east. One request is made for each slot and they share a `pool`: `blockDecor` takes requests of a pool in order until `k` stand, so a slot
 * the placer refuses is skipped and the next one is tried.
 * @param {ReturnType<typeof asker>} ask @param {PlanBuilding} f @param {import("./sizes.js").YardItems} yard @param {number} door @param {number} bottom @param {number} seed
 */
function yardRequests(ask, f, yard, door, bottom, seed) {
  /** @type {number[]} */
  const slots = [];
  for (let x = f.x + 32; x <= f.x + f.w - 32; x += YARD_STEP) if (x < door - 64 || x >= door + 96) slots.push(x);
  slots.sort((p, q) => Math.abs(p - door) - Math.abs(q - door) || p - q);
  for (const x of slots) ask(LAYER.dress, yard.kind, yard.variant, x, bottom + yard.dy, seed + x, { pool: { id: `yard:${f.id}`, k: yard.k } });
}

/**
 * The buildings and lots of a plan indexed by block (and the lots by building), made once per plan: `cityDecor` asks block after block, and a scan of every
 * building and lot for each one grows with the square of the plan.
 * @type {WeakMap<CityPlan, { buildings: Map<string, PlanBuilding[]>, lotsOf: Map<string, import("./plan.js").PlanLot[]>, lots: Map<string, import("./plan.js").PlanLot> }>}
 */
const INDEX = new WeakMap();
/** @param {CityPlan} plan */
function indexOf(plan) {
  let ix = INDEX.get(plan);
  if (ix) return ix;
  ix = { buildings: new Map(), lotsOf: new Map(), lots: new Map() };
  for (const f of plan.buildings) {
    const key = `${f.b.x},${f.b.y}`;
    const list = ix.buildings.get(key);
    if (list) list.push(f);
    else ix.buildings.set(key, [f]);
  }
  for (const l of plan.lots) {
    const key = `${l.b.x},${l.b.y}`;
    const list = ix.lotsOf.get(key);
    if (list) list.push(l);
    else ix.lotsOf.set(key, [l]);
    if (!ix.lots.has(`${key},${l.i}`)) ix.lots.set(`${key},${l.i}`, l);
  }
  INDEX.set(plan, ix);
  return ix;
}

/**
 * The decor of one block for a dress (a calendar row's id, or null): the pieces of its sidewalks, its plaza or its garden lots and its built lots, composed by
 * the placer. `features` is empty until the features of the later steps exist.
 * @param {CityPlan} plan @param {Rect & { b: { x: number, y: number } }} blk @param {string | null} dress
 * @returns {{ features: never[], items: DecorItem[], dropped: DecorItem[] }}
 */
export function blockDecor(plan, blk, dress) {
  const id = typeof dress === "string" && Object.prototype.hasOwnProperty.call(DRESS_ITEMS, dress) ? dress : null;
  const variants = id ? DRESS_VARIANTS[id] || {} : {};
  const dressed = (/** @type {string} */ kind) => (variants[kind] && sizeOf(kind, variants[kind]) ? variants[kind] : null);
  const index = indexOf(plan);
  const here = index.buildings.get(`${blk.b.x},${blk.b.y}`) || [];
  /** @type {Keepout[]} */
  const keepouts = [];
  for (const f of here) {
    keepouts.push({ rect: { x: f.x, y: f.y, w: f.w, h: f.h }, owner: `building:${f.id}` });
    const door = f.x + COL_PX;
    const bottom = f.y + f.h;
    keepouts.push({ rect: { x: door - APPROACH, y: bottom, w: 2 * APPROACH, h: blk.y + blk.h + SIDEWALK - bottom }, owner: `approach:${f.id}` });
  }
  /** @type {Request[]} */
  const requests = [];
  const ask = asker(requests);
  sidewalkRequests(ask, blk, here.map((f) => f.x + COL_PX), dressed);
  for (const lot of index.lotsOf.get(`${blk.b.x},${blk.b.y}`) || []) {
    if (lot.plaza) plazaRequests(ask, lot, dressed);
    else if (lot.garden) gardenRequests(ask, lot);
  }
  for (const f of here) builtRequests(ask, f, plan, id, dressed);
  const placer = createPlacer({ keepouts, bounds: { x: blk.x - SIDEWALK, y: blk.y - SIDEWALK, w: blk.w + 2 * SIDEWALK, h: blk.h + 2 * SIDEWALK } });
  /** @type {Map<string, number>} */
  const taken = new Map();
  /** @type {Map<string, { k: number, refused: DecorItem[] }>} */
  const pools = new Map();
  requests
    .map((r, i) => ({ r, i }))
    .sort((a, b) => a.r.layer - b.r.layer || a.i - b.i)
    .forEach(({ r }) => {
      const { pool, ...options } = r.options;
      if (pool && (taken.get(pool.id) || 0) >= pool.k) return;
      if (!pool) {
        placer.place(r.item, options);
        return;
      }
      if (placer.place(r.item, { ...options, quiet: true })) taken.set(pool.id, (taken.get(pool.id) || 0) + 1);
      else {
        const p = pools.get(pool.id) || { k: pool.k, refused: [] };
        p.refused.push(r.item);
        pools.set(pool.id, p);
      }
    });
  // a pool's refusals count as dropped only for the places it did not fill in the end (3.6)
  for (const [id, p] of pools) {
    for (const it of p.refused.slice(0, Math.max(0, p.k - (taken.get(id) || 0)))) placer.dropped.push({ kind: it.kind, variant: it.variant, x: Math.round(it.x), y: Math.round(it.y), seed: it.seed >>> 0 });
  }
  return { features: [], items: placer.items, dropped: placer.dropped };
}

/**
 * The decor of the whole plan, for a dress: `blockDecor` over the plan's blocks, in the blocks' order (tests and boards; the page asks for what it paints).
 * @param {CityPlan} plan @param {string | null} dress
 * @returns {DecorItem[]}
 */
export function cityDecor(plan, dress) {
  /** @type {DecorItem[]} */
  const out = [];
  for (const blk of plan.blocks) for (const it of blockDecor(plan, blk, dress).items) out.push(it);
  return out;
}
