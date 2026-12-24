// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/city/layout.ts (`sidewalkDecor`, `lotDecor`, `plazaDecor`, `blockDecor`). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: per-block composition with features and a placer; park and garden templates, the square's wings, dress slots and tree rows are new; Habblaud's `blockDecor` (layout.ts:418) is a different function of the same name. In CITY-LOOK CL1 the placer, the dress slots by kind of place and the invariant are new; in CL2a `blockDecor` reads a slice of the plan (one block, its lots and buildings; memoised as plain data), the built parcel, the gardens (CC: the patio's lawn, the small lawns and the four templates) and the park blocks have perimeter tree rows and edge hedges, and a building has its shadow feature. In CL2b the parks, gardens, wings and the square are stamped from the templates of `templates.js` (new, not ported): ground features, lakes, copses, clusters and rows. In CL2c the patio is furnished (the terrace of `templates.js`), a path leads from its opening to the sidewalk, and the small lawns have three looks, chosen by block and, since CC, by the place in the row.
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

// The city's decor, composed one block at a time (CITY-LOOK 3): the sidewalks, the plaza, the park lawns, the gardens and the built parcel of a block, each piece asked of one
// placer in a fixed order (keep-outs, structure, dress items, furniture, trees, hedges and edge beds, low fill) that keeps every piece clear of every keep-out
// and of every piece already placed. Pure: no page, no clock, no random source (every draw is a `mulberry32` of a hashed text); the same plan and dress give the
// same list. Units are world px (art px at 1:1); TILE is 16.
import { TILE } from "../art/api.js";
import { mulberry32 } from "../art/core/rng.js";
import { fnv1a32 } from "../hash.js";
import { BLOCK_STRIDE, COL_PX, LOT, PATIO_PART, REACH, SIDEWALK, SIGN_DX, partsOf } from "./plan.js";
import { DRESS_ITEMS, DRESS_VARIANTS, YARD_STEP, buildingBox, sizeOf } from "./sizes.js";
import { CLUSTER, GARDENS, LAKE_SIZE, PARKS, PATIO_LAMPS, PATIO_LAWN, PATIO_WAY, PLAZA, SIDE_LAWN, TERRACE, VERGE, WALK, WING, copseLattice, eastLawn, gardenTemplate, islandOf, lakeShape, lakeSig, lawnLook, parkTemplate } from "./templates.js";

/** @typedef {import("./plan.js").CityPlan} CityPlan */
/** @typedef {import("./plan.js").PlanLot} PlanLot */
/** @typedef {import("./templates.js").Template} Template */
/** @typedef {import("./templates.js").Four} Four */
/** @typedef {import("./plan.js").PlanBuilding} PlanBuilding */
/** @typedef {import("./plan.js").DecorItem} DecorItem */
/** @typedef {{ x: number, y: number, w: number, h: number }} Rect */
/**
 * A keep-out: a rect no item may meet (its sprite rect grown by 2), except the item that owns it. `owner` is `<class>:<name>`: the class (`building`, `approach`,
 * `path`, `bed`, `deck`, `treebed`, `pond`, `fountain`, `patio`) is what a row's `on` list names. A keep-out that is not a rectangle gives `parts`: a piece meets
 * it when its grown rect meets `rect` and any of the ellipses `parts` grown by `margin` (0 for a `rim` kind), and does not lie whole in one ellipse of `cut`
 * (a lake's island, the verge inside its walk).
 * @typedef {{ rect: Rect, owner: string, parts?: Ellipse[], cut?: Ellipse[], margin?: number }} Keepout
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
 * Whether a rect meets an ellipse whose radii are grown by `m` (the nearest point of the rect to the centre lies inside it).
 * @param {Rect} r @param {Ellipse} e @param {number} [m]
 */
function rectMeetsEllipse(r, [cx, cy, rx, ry], m = 0) {
  const x = Math.max(r.x, Math.min(cx, r.x + r.w));
  const y = Math.max(r.y, Math.min(cy, r.y + r.h));
  return ((x - cx) / (rx + m)) ** 2 + ((y - cy) / (ry + m)) ** 2 < 1;
}
/** Whether a rect lies whole in an ellipse (its four corners do). @param {Rect} r @param {Ellipse} e */
const rectInEllipse = (r, [cx, cy, rx, ry]) => [r.x, r.x + r.w].every((x) => [r.y, r.y + r.h].every((y) => ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 < 1));

/**
 * The placer of one block (3.6). `place(item, options)` puts an item where it is asked, or on its first `alternatives` spot that fits, or drops it; it returns
 * whether the item stands. An item is placed only when all three rules hold:
 *   1. its sprite rect grown by 2 meets no keep-out, except one it owns (`options.owner` equals the keep-out's owner) or one its row's `on` list names by class;
 *      a `rim` kind is kept off a keep-out's ellipses themselves, without their margin, so reeds and rocks stand at the water's edge;
 *   2. its sprite rect grown by 2 meets no placed item's sprite rect, except two trees (round or pine) whose bases are 4 apart or more, whose feet differ by
 *      8 or more in y and whose sprites overlap by 40 % of the smaller or less;
 *   3. its foot is inside `bounds` (the block and its sidewalk ring), never in the street.
 * `options.ground` marks a pavement or a deck (the entrance path, the patio): it takes the rules 1 and 3 and the other items are not kept off it by rule 2 (they
 * are by the keep-out that `options.keepout` names, which the pavement leaves behind). The items placed are in `items` in the order they were placed, the
 * ones that did not fit in `dropped` (`options.quiet` leaves a refusal out of it: a pool's slot that is refused may be made up by the next one).
 * `placeGroup(list, min)` places a list (a copse, a cluster) quietly and keeps none of it when fewer than `min` stand.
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
      if (!meets(near, k.rect)) continue;
      if (k.parts) {
        const margin = row.rim ? 0 : k.margin || 0;
        if (!k.parts.some((e) => rectMeetsEllipse(near, e, margin))) continue;
        if (k.cut && k.cut.some((e) => rectInEllipse(near, e))) continue;
      }
      return false;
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

  /**
   * @param {DecorItem} item @param {PlaceOptions} [options]
   * @returns {boolean}
   */
  function place(item, options = {}) {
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
  }

  return {
    items,
    dropped,
    /** @param {Keepout} k */
    addKeepout(k) {
      outs.push({ ...k });
    },
    place,
    /**
     * @param {readonly DecorItem[]} list @param {number} min
     * @returns {number} how many stand: none when fewer than `min` would
     */
    placeGroup(list, min) {
      const from = items.length;
      for (const item of list) place(item, { quiet: true });
      const n = items.length - from;
      if (n >= min) return n;
      // the group's pieces are the last of every column they are in
      const gone = new Set(items.splice(from));
      for (const col of placed.values()) while (col.length && gone.has(col[col.length - 1].item)) col.pop();
      return 0;
    },
  };
}

/**
 * How far along the ray (ux, uy) from (cx, cy) the union of ellipses ends.
 * @param {readonly Ellipse[]} parts @param {number} cx @param {number} cy @param {number} ux @param {number} uy
 */
function shoreAt(parts, cx, cy, ux, uy) {
  let t = 0;
  for (const [x, y, rx, ry] of parts) {
    const px = (cx - x) / rx;
    const py = (cy - y) / ry;
    const dx = ux / rx;
    const dy = uy / ry;
    const A = dx * dx + dy * dy;
    const B = px * dx + py * dy;
    const D = B * B - A * (px * px + py * py - 1);
    if (D > 0) t = Math.max(t, (-B + Math.sqrt(D)) / A);
  }
  return t;
}

/**
 * The keep-outs of a lake and of its walk. `(cx, cy)` is the middle of the water's box and `(rx, ry)` its half sizes; `parts` and `island` are the ellipses in world
 * px. Only a `rim` kind comes to the water's edge (others keep 6 more), an island's pieces stand whole on it, and a piece stands on the verge when it lies whole in it.
 * @param {string} id @param {{ cx: number, cy: number, rx: number, ry: number }} box @param {Ellipse[]} parts @param {Ellipse[]} island
 * @returns {Keepout[]} the water's, then the walk's
 */
export function lakeKeepouts(id, { cx, cy, rx, ry }, parts, island) {
  /** @param {number} n */
  const around = (n) => ({ x: cx - rx - n - 2, y: cy - ry - n - 2, w: 2 * (rx + n + 2), h: 2 * (ry + n + 2) });
  /** @param {number} n @returns {Ellipse[]} */
  const grown = (n) => parts.map(([x, y, a, b]) => [x, y, a + n, b + n]);
  return [
    { rect: around(8), owner: `pond:${id}`, parts, cut: island, margin: 6 },
    { rect: around(VERGE + WALK), owner: `path:${id}:walk`, parts: grown(VERGE + WALK), cut: grown(VERGE) },
  ];
}

/** One piece asked for, or a group that stands only when `min` of it do. @typedef {{ layer: number, item: DecorItem, options: RequestOptions } | { layer: number, group: DecorItem[], min: number }} Request */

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
 * side's trees are all round, or all pines when the side's seed is a multiple of 5. No slot is within 48 of a door or 24 of a path's mouth. A way in to a patio
 * (`ways`, the west and east edge of each on the south side) takes no slot away: a piece that would stand on one steps aside, to the nearer side that is free.
 * @param {ReturnType<typeof asker>} ask @param {Rect & { b: { x: number, y: number } }} blk @param {number[]} doors @param {readonly Feature[]} features the block's
 * ground features, of which the gravel paths that reach an edge of the block make its mouths @param {(kind: string) => string | null} dressed
 * @param {[number, number][]} [ways]
 */
export function sidewalkRequests(ask, blk, doors, features, dressed, ways = []) {
  const at = `${blk.b.x},${blk.b.y}`;
  const paths = features.flatMap((f) => (f.f === "paths" ? f.rects : []));
  /** The spans of the mouths on a side of the block, along it. @param {"n" | "s" | "w" | "e"} side @returns {[number, number][]} */
  const mouthsOf = (side) => paths
    .filter(([x, y, w, h]) => (side === "n" ? y === blk.y : side === "s" ? y + h === blk.y + blk.h : side === "w" ? x === blk.x : x + w === blk.x + blk.w))
    .map(([x, y, w, h]) => (side === "n" || side === "s" ? [x, x + w] : [y, y + h]));
  const past = (/** @type {number} */ v, /** @type {[number, number][]} */ mouths) => mouths.every(([a, b]) => v < a - MOUTH_CLEAR || v > b + MOUTH_CLEAR);
  const clear = (/** @type {number} */ x) => doors.every((d) => Math.abs(x - d) >= DOOR_CLEAR && (x < d - 18 - MOUTH_CLEAR || x > d + 18 + MOUTH_CLEAR));
  /** Where a south piece at `x` goes when a way takes its place: clear of the stone by the placer's gap, the nearer side first. @param {string} kind @param {string | null} variant @param {number} x @param {number} y */
  const aside = (kind, variant, x, y) => {
    const r = sizeOf(kind, variant);
    // two ways are a whole building apart, so a piece meets one at most
    const way = r && ways.find(([west, east]) => x - r.ax - GAP < east && x - r.ax + r.w + GAP > west);
    if (!way || !r) return [];
    return [way[0] - GAP - r.w + r.ax, way[1] + GAP + r.ax].sort((p, q) => Math.abs(p - x) - Math.abs(q - x)).map((to) => ({ x: to, y }));
  };
  const across = Math.floor(blk.w / SLOT);
  for (const side of /** @type {const} */ (["n", "s"])) {
    const pines = fnv1a32(`side:${at}:${side}`) % 5 === 0;
    const treeY = side === "n" ? blk.y - 4 : blk.y + blk.h + 28;
    const lampY = side === "n" ? blk.y - 6 : blk.y + blk.h + 26;
    const mouths = mouthsOf(side);
    /** Where each tree of the side stands in the end: a tree a way displaces stands at its first aside place. @type {number[]} */
    const trees = [];
    for (let k = 0; k < across; k++) {
      const x = blk.x + 48 + SLOT * k;
      if (!clear(x) || !past(x, mouths)) continue;
      const seed = fnv1a32(`street:${at}:${side}:${k}`);
      const [layer, kind, variant, y] = k % 4 === 2 ? [LAYER.structure, "lamp", dressed("lamp"), lampY] : [LAYER.trees, pines ? "pine" : "tree", null, treeY];
      const alternatives = side === "s" ? aside(kind, variant, x, y) : [];
      if (layer === LAYER.trees) trees.push(alternatives.length ? alternatives[0].x : x);
      ask(layer, kind, variant, x, y, seed, { alternatives });
    }
    const draw = mulberry32(fnv1a32(`bench:${at}:${side}`))();
    if (draw < 0.7) {
      const middle = blk.x + blk.w / 2;
      const gaps = Array.from({ length: across - 1 }, (_, k) => blk.x + SLOT * (k + 1)).filter((x) => clear(x) && past(x, mouths)).sort((p, q) => Math.abs(p - middle) - Math.abs(q - middle) || p - q);
      const y = side === "n" ? blk.y - 10 : blk.y + blk.h + 10;
      // a mouth of a path may take the middle gap: the next four are tried
      // (the furniture is placed before the trees, so a bench that stepped into a tree's room would take the tree's place: such a step is not offered)
      const bench = sizeOf("bench", null), tree = sizeOf(pines ? "pine" : "tree", null);
      const roomy = (/** @type {{ x: number }} */ to) => !bench || !tree || trees.every((t) => to.x - bench.ax >= t - tree.ax + tree.w + GAP || to.x - bench.ax + bench.w + GAP <= t - tree.ax);
      const step = (/** @type {number} */ x) => (side === "s" ? aside("bench", null, x, y).filter(roomy) : []);
      if (gaps.length) ask(LAYER.furniture, "bench", null, gaps[0], y, fnv1a32(`bench:${at}:${side}:seed`), { alternatives: [...step(gaps[0]), ...gaps.slice(1, 5).flatMap((x) => [{ x, y }, ...step(x)])] });
    }
  }
  const down = Math.floor((blk.h - 48) / SLOT) + 1;
  for (const side of /** @type {const} */ (["w", "e"])) {
    const pines = fnv1a32(`side:${at}:${side}`) % 5 === 0;
    const x = side === "w" ? blk.x - 16 : blk.x + blk.w + 16;
    for (let j = 0; j < down; j++) {
      const y = blk.y + 48 + SLOT * j;
      const seed = fnv1a32(`street:${at}:${side}:${j}`);
      // the middle lamp steps 36 south when a path's mouth is where it would stand
      if (j === Math.floor(down / 2)) ask(LAYER.structure, "lamp", dressed("lamp"), x, y, seed, { alternatives: [{ x, y: y + 36 }] });
      else if (past(y, mouthsOf(side))) ask(LAYER.trees, pines ? "pine" : "tree", null, x, y, seed);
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
  const corners = [[6, 6], [66, 6], [6, 33], [66, 33]];
  corners.forEach(([tx, ty], i) => {
    ask(LAYER.trees, i % 2 ? "pine" : "tree", null, X(tx - 1.5), Y(ty), 100 + i * 7);
    ask(LAYER.trees, "tree", null, X(tx + 1.5), Y(ty + 0.4), 200 + i * 11);
    ask(LAYER.hedges, "flowers", null, X(tx), Y(ty + 1.6), 300 + i);
    ask(LAYER.fill, "bush", null, X(tx - 3), Y(ty + 1.4), 400 + i);
  });
  /** @type {[number, number][]} */
  const lamps = [[12, 4], [60, 4], [12, 32], [60, 32]];
  for (const [tx, ty] of lamps) ask(LAYER.structure, "lamp", dressed("lamp"), X(tx) + 8, Y(ty) + 10, tx * 3 + ty);
}

/**
 * What stands on a lawn spot for the dress (3.6, `lawn`): each item of the dress's `lawn` list at its offset from the spot's centre, a tombstone's kind from its seed
 * and a snow bank on the spot's north edge. `spot` is block-absolute.
 * @param {ReturnType<typeof asker>} ask @param {string | null} dress @param {{ x: number, y: number, w: number, h: number }} spot @param {number} seed
 */
function spotRequests(ask, dress, spot, seed) {
  const places = dress ? DRESS_ITEMS[dress] : null;
  if (!places) return;
  places.lawn.forEach((it, i) => {
    const row = sizeOf(it.kind, it.variant);
    if (!row) return;
    const cx = spot.x + spot.w / 2;
    const cy = it.kind === "snowBank" ? spot.y + row.h : spot.y + spot.h / 2;
    ask(LAYER.dress, it.kind, it.variant, cx + it.dx, cy + it.dy, seed + i * 7 + 1);
  });
}

/**
 * The starts of a run of slots `step` apart, centred in [x0, x1), for pieces `w` wide.
 * @param {number} x0 @param {number} x1 @param {number} step @param {number} w
 * @returns {number[]}
 */
function runOf(x0, x1, step, w) {
  const n = Math.max(0, Math.floor((x1 - x0 - w) / step) + 1);
  const from = x0 + (x1 - x0 - (n - 1) * step) / 2;
  return Array.from({ length: n }, (_, k) => Math.round(from + k * step));
}

/**
 * The free spans of a row of a lot `w` wide: 8 px clear of its ends and of every mouth `[a, b]`.
 * @param {number} w @param {[number, number][]} cuts
 * @returns {[number, number][]}
 */
function spansOf(w, cuts) {
  /** @type {[number, number][]} */
  const out = [];
  let at = 8;
  for (const [a, b] of cuts.slice().sort((p, q) => p[0] - q[0])) {
    if (a - 8 > at) out.push([at, a - 8]);
    at = Math.max(at, b + 8);
  }
  if (at < w - 8) out.push([at, w - 8]);
  return out;
}

/**
 * What a template is stamped into: the block's requests, keep-outs and features.
 * @typedef {{ ask: ReturnType<typeof asker>, group: (layer: number, list: DecorItem[], min: number) => void, keepouts: Keepout[], features: Feature[],
 *   blk: Rect & { b: { x: number, y: number } }, dressed: (kind: string) => string | null, last: number, ways: PathsFeature[] }} Stamping
 */
/** The mouths a lot's paths make in the north and south sidewalks, as lot-local spans of x. @typedef {{ n: [number, number][], s: [number, number][] }} Mouths */

/** The pieces on an edge run: a flower bed in every fifth slot. @param {number} k */
const edgeKind = (k) => (k % 5 === 2 ? "flowers" : "hedge");
/** A tree of a row or a copse: one in `pine` is a pine, by its seed. @param {number} h @param {number} [pine] */
const treeKind = (h, pine = 5) => (h % pine === 0 ? "pine" : "tree");

/**
 * A lake of a template: its walk and water, their keep-outs, the reeds and rocks on the verge and, on a large broad lake, the island's pieces. The shape comes from
 * the block's signature, so lakes near each other differ.
 * @param {Stamping} ctx @param {PlanLot} lot @param {NonNullable<Template["lake"]>} lake @param {string} id
 */
function stampLake(ctx, lot, lake, id) {
  const { ask, keepouts, features } = ctx;
  const seed = lot.seed;
  const sig = lakeSig(lot.b);
  const rng = mulberry32(fnv1a32(`lake:${lot.b.x},${lot.b.y}`));
  const [bx, sx, by, sy] = LAKE_SIZE[lake.size];
  const rx = bx + Math.floor(rng() * sx);
  const ry = by + Math.floor(rng() * sy);
  const cx = Math.round(lot.x + lake.x);
  const cy = lot.y + lake.y;
  /** @type {Ellipse[]} */
  const parts = lakeShape(sig).map(([x, y, a, b]) => [Math.round(cx + x * rx), Math.round(cy + y * ry), Math.round(a * rx), Math.round(b * ry)]);
  /** @type {Ellipse[]} */
  const island = islandOf(sig) && lake.size === "large" ? [[cx + 10, cy - 4, 64, 40]] : [];
  const [water, walk] = lakeKeepouts(id, { cx, cy, rx, ry }, parts, island);
  keepouts.push(water, walk);
  features.push({ f: "walk", outer: /** @type {Ellipse[]} */ (walk.parts), inner: /** @type {Ellipse[]} */ (walk.cut), seed });
  features.push({ f: "pond", parts, island, sig, seed: (seed ^ sig) >>> 0 });
  if (ctx.last <= LAYER.structure) return;
  // reeds and rocks round the water, each stepped outwards or inwards until the placer takes it
  const n = lake.size === "large" ? 22 : 12;
  for (let i = 0; i < n; i++) {
    const a = ((i + 0.7 * rng()) / n) * 2 * Math.PI;
    const ux = Math.cos(a);
    const uy = Math.sin(a);
    const kind = rng() < 0.65 ? "bush" : "rock";
    const s1 = Math.floor(rng() * 1e9);
    if (rng() < 0.25) continue;
    const t = shoreAt(parts, cx, cy, ux, uy);
    const at = (/** @type {number} */ d) => ({ x: Math.round(cx + ux * (t + d)), y: Math.round(cy + uy * (t + d)) + 6 });
    ask(LAYER.fill, kind, null, at(13).x, at(13).y, s1, { quiet: true, alternatives: [15, 11, 17].map(at) });
  }
  if (island.length) {
    ask(LAYER.trees, "pine", null, cx + 4, cy + 14, seed + 5);
    ask(LAYER.fill, "bush", null, cx + 38, cy + 6, seed + 6);
    ask(LAYER.fill, "rock", null, cx - 24, cy + 14, seed + 7);
  }
}

/**
 * The ground of a template: its features in paint order (paving, lawns, stripes, meadows, paths, the lake's walk and water, decks, beds, tree beds) and the
 * keep-outs of what stands on the ground. A path that reaches the block's edge is a mouth: its keep-out runs over the sidewalk.
 * @param {Stamping} ctx @param {PlanLot} lot @param {Template} tpl @param {string} id
 * @returns {Mouths}
 */
function stampGround(ctx, lot, tpl, id) {
  const { keepouts, features, blk } = ctx;
  const { x: ox, y: oy, seed } = lot;
  /** @param {Four} r @returns {Rect} */
  const abs = ([x, y, w, h]) => ({ x: Math.round(ox + x), y: oy + y, w: Math.round(w), h });
  /** @param {Four[] | undefined} list @param {"paving" | "lawn" | "stripes" | "deck" | "bed" | "treebed"} f @param {string | null} cls the keep-out's class, when it is one */
  const solid = (list, f, cls) => (list || []).map(abs).forEach((r, i) => {
    features.push({ f, ...r, seed: (seed + i * 13) >>> 0 });
    if (cls) keepouts.push({ rect: r, owner: `${cls}:${id}:${i}` });
  });
  solid(tpl.paving, "paving", lot.kind === "wing" ? null : "path");
  solid(tpl.lawns, "lawn", null);
  solid(tpl.stripes, "stripes", null);
  for (const [i, parts] of (tpl.meadows || []).entries()) features.push({ f: "meadow", parts: parts.map(([x, y, rx, ry]) => [ox + x, oy + y, rx, ry]), seed: (seed + i * 17) >>> 0 });
  const paths = (tpl.paths || []).map(abs);
  /** @type {Ellipse[]} */
  const rounds = (tpl.rounds || []).map(([x, y, rx, ry]) => [Math.round(ox + x), oy + y, rx, ry]);
  if (paths.length || rounds.length) features.push({ f: "paths", rects: paths.map((r) => [r.x, r.y, r.w, r.h]), rounds, seed });
  if (tpl.lake) stampLake(ctx, lot, tpl.lake, id);
  for (const e of rounds) keepouts.push({ rect: { x: e[0] - e[2], y: e[1] - e[3], w: 2 * e[2], h: 2 * e[3] }, owner: `path:${id}:round`, parts: [e] });
  /** @type {Mouths} */
  const mouths = { n: [], s: [] };
  for (const [i, r] of paths.entries()) {
    const k = { ...r };
    if (r.y === blk.y) {
      k.y -= SIDEWALK;
      k.h += SIDEWALK;
      mouths.n.push([r.x - ox, r.x + r.w - ox]);
    }
    if (r.y + r.h === blk.y + blk.h) {
      k.h += SIDEWALK;
      mouths.s.push([r.x - ox, r.x + r.w - ox]);
    }
    if (r.x === blk.x) {
      k.x -= SIDEWALK;
      k.w += SIDEWALK;
    }
    if (r.x + r.w === blk.x + blk.w) k.w += SIDEWALK;
    keepouts.push({ rect: k, owner: `path:${id}:${i}` });
  }
  solid(tpl.decks, "deck", "deck");
  solid(tpl.beds, "bed", "bed");
  solid((tpl.treebeds || []).map(([x, y]) => [x - 24, y - 24, 48, 48]), "treebed", "treebed");
  return mouths;
}

/**
 * Stamps a template on a lot: its ground, then what stands on it, asked in the order the placer takes it within a layer. Every seed comes from the block or the lot.
 * A gathering of trees (a copse, a cluster) stands as a group of 3 or more; a perimeter row is broken at every mouth of its side.
 * @param {Stamping} ctx @param {PlanLot} lot `lot.y` is the block's north edge @param {Template} tpl @param {string | null} dress
 */
function stamp(ctx, lot, tpl, dress) {
  const { ask, group } = ctx;
  const { x: ox, y: oy, seed } = lot;
  const id = `${lot.b.x},${lot.b.y}:${lot.seed}`;
  const mouths = stampGround(ctx, lot, tpl, id);
  for (const [kind, x, y] of tpl.items || []) {
    ask(kind === "lamp" ? LAYER.structure : LAYER.furniture, kind, kind === "lamp" ? ctx.dressed("lamp") : null, ox + x, oy + y, fnv1a32(`item:${id}:${kind}:${x}:${y}`));
  }
  // all below is of a layer after the structure's: a lamps-only pass stops here
  if (ctx.last <= LAYER.structure) return;
  if (lot.kind !== "wing" && lot.kind !== "plaza") {
    for (const [dy, cuts] of /** @type {[number, [number, number][]][]} */ ([[28, mouths.n], [568, mouths.s]])) {
      for (const [a, b] of spansOf(lot.w, cuts)) runOf(a, b, 36, 34).forEach((x, k) => ask(LAYER.hedges, edgeKind(k), null, ox + x, oy + dy, seed + k * 5 + dy));
    }
  }
  for (const [a, b, y] of tpl.hedges || []) runOf(a, b, 36, 34).forEach((x, k) => ask(LAYER.hedges, "hedge", null, ox + x, oy + y, seed + k * 3 + y));
  for (const [x, y] of tpl.treebeds || []) ask(LAYER.trees, "tree", null, ox + x, oy + y + 6, seed + x);
  for (const [kind, x, y] of tpl.singles || []) ask(LAYER.trees, kind, null, ox + x, oy + y, seed + x);
  for (const [i, [cx, cy, rx, ry]] of (tpl.copses || []).entries()) {
    if (rx < 24) continue;
    /** @type {DecorItem[]} */
    const list = [];
    const rng = mulberry32(fnv1a32(`copse:${id}:${i}`));
    const pines = rng() < 0.3 ? 2 : 6;
    for (const p of copseLattice(rx, ry)) {
      // every place draws, so the ellipse's edge does not shift the draws
      const jx = Math.floor(rng() * 9) - 4;
      const h = Math.floor(rng() * 1e9);
      const leave = rng() < 0.08;
      if (!leave && p.inside) list.push({ kind: treeKind(h, pines), variant: null, x: ox + cx + p.x + jx, y: oy + cy + p.y + 22, seed: h >>> 0 });
    }
    group(LAYER.trees, list, 3);
  }
  for (const [i, [cx, cy, n]] of (tpl.clusters || []).entries()) {
    const h = fnv1a32(`cluster:${id}:${i}`);
    const m = h & 1 ? -1 : 1;
    group(LAYER.trees, CLUSTER.slice(0, n).map(([dx, dy], k) => ({ kind: (h >>> (k + 1)) % 4 === 0 ? "pine" : "tree", variant: null, x: ox + cx + m * dx + (((h >>> (3 * k)) % 9) - 4), y: oy + cy + dy, seed: (h + k * 7) >>> 0 })), 3);
  }
  // a perimeter row stops at every mouth of its side; the runs of one row are centred between the mouths
  for (const [a, b, y, step = 72] of tpl.rows || []) {
    const cuts = y < 110 ? mouths.n : y > 530 ? mouths.s : [];
    const runs = cuts.length ? spansOf(lot.w, cuts).map(([p, q]) => [Math.max(a, p), Math.min(b, q)]).filter(([p, q]) => q - p >= 36) : [[a, b]];
    for (const [p, q] of runs) {
      runOf(p, q, step, 36).forEach((x, k) => {
        const h = fnv1a32(`row:${id}:${y}:${p}:${k}`);
        ask(LAYER.trees, treeKind(h), null, ox + x, oy + y, h);
      });
    }
  }
  for (const [kind, x, y] of tpl.fill || []) ask(LAYER.fill, kind, null, ox + x, oy + y, seed + x);
  tpl.spots.forEach(([x, y, w, h], i) => spotRequests(ask, dress, { x: ox + x, y: oy + y, w, h }, seed + i * 31));
}

/**
 * A park's template mirrored in x over a width.
 * @param {Template} t @param {number} W
 * @returns {Template}
 */
export function mirrored(t, W) {
  /** @param {Four[] | undefined} list @returns {Four[] | undefined} */
  const rects = (list) => list && list.map(([x, y, w, h]) => [W - x - w, y, w, h]);
  /** A list whose entries start with a centre x. @template {number[]} E @param {E[] | undefined} list @returns {E[] | undefined} */
  const centres = (list) => list && list.map((e) => /** @type {E} */ ([W - e[0], ...e.slice(1)]));
  /** @param {[string, number, number][] | undefined} list @returns {[string, number, number][] | undefined} */
  const pieces = (list) => list && list.map(([k, x, y]) => [k, W - x, y]);
  return {
    ...t,
    paths: rects(t.paths), paving: rects(t.paving), stripes: rects(t.stripes), decks: rects(t.decks), beds: rects(t.beds), lawns: rects(t.lawns), spots: /** @type {Four[]} */ (rects(t.spots)),
    rounds: centres(t.rounds), copses: centres(t.copses), clusters: centres(t.clusters), treebeds: centres(t.treebeds), meadows: t.meadows && t.meadows.map((m) => /** @type {Four[]} */ (centres(m))),
    lake: t.lake && { ...t.lake, x: W - t.lake.x }, rows: t.rows && t.rows.map(([a, b, y, step]) => [W - b, W - a, y, step]), hedges: t.hedges && t.hedges.map(([a, b, y]) => [W - b, W - a, y]),
    items: pieces(t.items), singles: pieces(t.singles), fill: pieces(t.fill),
  };
}

/**
 * The edge hedges and the two tree rows over `[a, b)` of a lot: the part of a garden the patio stands in.
 * @param {Stamping} ctx @param {PlanLot} lot @param {number} a @param {number} b
 */
function patioSide(ctx, lot, a, b) {
  for (const y of [28, 568]) runOf(a, b, 36, 34).forEach((x, k) => ctx.ask(LAYER.hedges, edgeKind(k), null, lot.x + x, lot.y + y, lot.seed + k * 5 + y));
  for (const y of [96, 544]) runOf(a, b, 72, 36).forEach((x, k) => ctx.ask(LAYER.trees, "tree", null, lot.x + x, lot.y + y, lot.seed + k * 11 + y));
}

/** The owner of a way's keep-out: the patio of the building `id`, which the way reaches, is placed by the same name. @param {string} id */
const wayId = (id) => `patio:${id}`;

/**
 * The west edge of a patio of a block, or null when it has none: the plan names, on a garden wide enough for one, the building whose patio stands in it (`patio`).
 * @param {{ lots: PlanLot[] }} parts a block's lots (`partsOf`) @param {string} [id] the building; without it, any patio of the block
 */
function patioWest({ lots }, id) {
  const garden = lots.find((l) => l.patio !== undefined && (id === undefined || l.patio === id));
  return garden ? garden.x : null;
}

/**
 * A garden (3.4, CC). One under 640 px holds a patio (the plan leaves no other so narrow) and is a lawn behind and beside it; a wider one with a patio keeps the
 * patio's `PATIO_PART` px for it and stamps the rest, as a small lawn when under 640 px are left and else as one of the four templates, about an axis on the
 * sidewalk's 96 px grid so that its mouth falls between street trees. A patio's lot also gets the way in (`PATIO_WAY`), a walk like a garden's: its keep-out leaves
 * a mouth in the south hedge and tree row, and the pieces beside the mouth stay where they are (a row is not centred again). The way is noted in `ctx.ways`. A lot
 * that names a building in `patio` holds that building's patio at its west edge.
 * @param {Stamping} ctx @param {PlanLot} lot @param {string | null} dress
 */
function gardenRequests(ctx, lot, dress) {
  const W = lot.w;
  const nth = /** @type {number} */ (lot.nth);
  const patio = lot.patio !== undefined;
  /** @param {PlanLot} l */
  const axis = (l) => Math.round((l.x + l.w / 2 - ctx.blk.x) / 96) * 96 + ctx.blk.x - l.x;
  if (lot.patio !== undefined) {
    stampGround(ctx, lot, { paths: [PATIO_WAY], spots: [] }, wayId(lot.patio));
    ctx.ways.push(/** @type {PathsFeature} */ (ctx.features[ctx.features.length - 1]));   // the way's ground is that one feature
  }
  if (W < 640) return stamp(ctx, lot, PATIO_LAWN(W, eastLawn(lot.b, nth)), dress);
  const cut = patio ? PATIO_PART : 0;
  if (cut) patioSide(ctx, lot, 0, cut);
  const rest = { ...lot, x: lot.x + cut, w: W - cut };
  if (rest.w < 640) return stamp(ctx, rest, SIDE_LAWN(rest.w, axis(rest), lawnLook(lot.b, nth)), dress);
  // the garden at the street is the last of its block; every garden's walk opens on that side, the east
  stamp(ctx, rest, GARDENS[gardenTemplate(lot.b, lot.x + lot.w === ctx.blk.x + ctx.blk.w)](rest.w, axis(rest)), dress);
}

/**
 * The built parcel (3.4): the entrance path and the sign (at the door + 60) in the front yard, the patio east of the building when its east garden is at least 320
 * wide, with its two lamp posts (`PATIO_LAMPS`), the dress's items by kind of place (`sizes.js`): lanterns by the door, items in the yard slots, hooks on the patio; a hedge row along the back (foot 28: the footprint's keep-out starts at 32 and a hedge's rect reaches 2 below its foot), hedges and
 * beds along the front. The building's door is 256 px from its west edge.
 * @param {ReturnType<typeof asker>} ask @param {PlanBuilding} f @param {import("./plan.js").PlanLot} parcel @param {number | null} patio the patio's west edge, or null @param {string | null} dress @param {(kind: string) => string | null} dressed
 */
function builtRequests(ask, f, parcel, patio, dress, dressed) {
  const seed = parcel.seed;
  const bottom = f.y + f.h;
  const door = f.x + COL_PX;
  const owner = `approach:${f.id}`;
  ask(LAYER.structure, "path", null, door, bottom + 90, seed, { owner, ground: true });
  ask(LAYER.structure, "sign", dressed("sign"), door + SIGN_DX, bottom + 40, seed + 1);
  if (patio !== null) {
    ask(LAYER.structure, "patio", null, patio + 130, bottom - 3, seed + 2, { ground: true, owner: `path:${wayId(f.id)}:0`, keepout: `patio:${f.id}` });
    // in the structure layer, so that `lightsOf` finds them and the night lights them (CW7)
    for (const [x, y] of PATIO_LAMPS) ask(LAYER.structure, "lamp", dressed("lamp"), patio + x, bottom - 172 + y, seed + x);
  }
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
    // the tables of one patio share a palette (`seed % 3`): one cafe, and the next project's may differ
    TERRACE.forEach(([kind, x, y], i) => ask(LAYER.furniture, kind, null, patio + x, bottom - 172 + y, kind === "table" ? seed : seed + 3 + i));
  }
  // at its block's west edge the run starts past the sidewalk's corner tree, which reaches 2 px into the block
  const first = parcel.x === parcel.b.x * BLOCK_STRIDE.x ? 22 : 18;
  for (let x = first; x <= parcel.w - 18; x += 36) ask(LAYER.hedges, "hedge", null, parcel.x + x, parcel.y + 28, seed + x);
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

/** The version of the composition: raised when a template changes, so a cache of its output is dropped (3.1). */
// a test pins a hash of a small city's decor to this number (test_interface_office_city_compose.py)
export const COMPOSE_VERSION = 5;

/** An ellipse in lot or world px: its centre and radii. @typedef {[number, number, number, number]} Ellipse */
/**
 * One ground feature of a block (5.3), plain data in world px; `art/city/ground.js` turns each into paint.
 * @typedef {{ f: "shadow", x: number, y: number, w: number, h: number, a?: number }
 *   | { f: "paving" | "lawn" | "stripes" | "deck" | "bed" | "treebed", x: number, y: number, w: number, h: number, seed: number }
 *   | { f: "paths", rects: [number, number, number, number][], rounds: Ellipse[], seed: number }
 *   | { f: "walk", outer: Ellipse[], inner: Ellipse[], seed: number }
 *   | { f: "pond", parts: Ellipse[], island: Ellipse[], sig: number, seed: number }
 *   | { f: "meadow", parts: Ellipse[], seed: number }} Feature
 */
/** @typedef {Extract<Feature, { f: "paths" }>} PathsFeature */
/** The decor of a block: the ground features and the items placed, and the items the placer refused. @typedef {{ features: Feature[], items: DecorItem[], dropped: DecorItem[] }} Composed */

/**
 * The features of a block (5.3): the shadow of each building, 6 wide along the footprint's east edge over the building's box (8.2) and 3 rows under its south edge.
 * @param {PlanBuilding[]} here
 */
function featuresOf(here) {
  /** @type {Feature[]} */
  const out = [];
  for (const f of here) {
    const box = buildingBox(f, f.floors);
    out.push({ f: "shadow", x: f.x + f.w, y: box.y, w: 6, h: box.h, a: 0.22 }, { f: "shadow", x: f.x, y: f.y + f.h, w: f.w + 6, h: 3, a: 0.22 });
  }
  return out;
}

/**
 * What a block asks for, before anything is placed: its features, its keep-outs and its requests. Both the composer and the lamps-only pass read this one list.
 * @param {import("./plan.js").PlanSlice | CityPlan} slice @param {{ x: number, y: number }} at @param {string | null} dress
 * @param {number} last the last layer the caller will place: a template's requests of later layers are not collected when it is the structure's
 * @returns {{ blk: Rect, features: Feature[], keepouts: Keepout[], requests: Request[] } | null} null when the slice does not hold the block
 */
export function requestsOf(slice, at, dress, last) {
  const i = slice.index.get(`${at.x},${at.y}`);
  const blk = i === undefined ? null : slice.blocks[i];
  if (!blk) return null;
  const id = typeof dress === "string" && Object.prototype.hasOwnProperty.call(DRESS_ITEMS, dress) ? dress : null;
  const variants = id ? DRESS_VARIANTS[id] || {} : {};
  const dressed = (/** @type {string} */ kind) => (variants[kind] && sizeOf(kind, variants[kind]) ? variants[kind] : null);
  const { lots, buildings: here } = partsOf(slice, blk.b);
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
  const features = featuresOf(here);
  /** @type {Stamping} */
  const ctx = { ask, group: (layer, list, min) => requests.push({ layer, group: list, min }), keepouts, features, blk, dressed, last, ways: [] };
  for (const lot of lots) {
    if (lot.kind === "plaza") {
      plazaRequests(ask, lot, dressed);
      stamp(ctx, lot, PLAZA, id);
    } else if (lot.kind === "wing") stamp(ctx, lot, WING, id);
    else if (lot.kind === "park") {
      // a seed bit mirrors the park, so two of one template differ
      const template = PARKS[parkTemplate(lot.b)];
      stamp(ctx, lot, lot.seed & 64 ? mirrored(template, lot.w) : template, id);
    } else if (lot.kind === "garden") gardenRequests(ctx, lot, id);
    else if (lot.kind === "built") {
      const f = here.find((g) => g.id === lot.project);
      if (f) builtRequests(ask, f, lot, patioWest({ lots }, f.id), id, dressed);
    }
  }
  // the sidewalks come first in the order of the requests, and are asked last, when the mouths of the paths are known
  /** @type {Request[]} */
  const streets = [];
  // a way in to a patio is not one of the mouths: the sidewalk keeps its pieces, which step aside
  sidewalkRequests(asker(streets), blk, here.map((f) => f.x + COL_PX), features.filter((g) => !ctx.ways.includes(/** @type {PathsFeature} */ (g))), dressed, ctx.ways.map(({ rects: [[x, , w]] }) => [x, x + w]));
  requests.unshift(...streets);
  return { blk, features, keepouts, requests };
}

/**
 * Places a block's requests up to the layer `last`, in layer order (the order they were asked in breaks ties). A layer is never moved by a later one, so a pass that
 * stops early places what the whole pass places up to there.
 * @param {NonNullable<ReturnType<typeof requestsOf>>} asked @param {number} last
 */
export function placeRequests({ blk, keepouts, requests }, last) {
  const placer = createPlacer({ keepouts, bounds: { x: blk.x - SIDEWALK, y: blk.y - SIDEWALK, w: blk.w + 2 * SIDEWALK, h: blk.h + 2 * SIDEWALK } });
  /** @type {Map<string, number>} */
  const taken = new Map();
  /** @type {Map<string, { k: number, refused: DecorItem[] }>} */
  const pools = new Map();
  requests
    .filter((r) => r.layer <= last)
    .map((r, k) => ({ r, k }))
    .sort((a, b) => a.r.layer - b.r.layer || a.k - b.k)
    .forEach(({ r }) => {
      if ("group" in r) {
        placer.placeGroup(r.group, r.min);
        return;
      }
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
  for (const [pid, p] of pools) {
    for (const it of p.refused.slice(0, Math.max(0, p.k - (taken.get(pid) || 0)))) placer.dropped.push({ kind: it.kind, variant: it.variant, x: Math.round(it.x), y: Math.round(it.y), seed: it.seed >>> 0 });
  }
  return placer;
}

let composed = 0;
/** How many blocks this realm has composed (a test reads it: a light tile composes none). */
export const composedBlocks = () => composed;

/**
 * Composes one block from the slice (no cache).
 * @param {import("./plan.js").PlanSlice | CityPlan} slice @param {{ x: number, y: number }} at @param {string | null} dress
 * @returns {Composed | null} null when the slice does not hold the block
 */
function compose(slice, at, dress) {
  const asked = requestsOf(slice, at, dress, LAYER.fill);
  if (!asked) return null;
  composed++;
  const placer = placeRequests(asked, LAYER.fill);
  return { features: asked.features, items: placer.items, dropped: placer.dropped };
}

let carried = 0;
/** How many times `lightsOf` has placed past the structure layer in this realm (a test reads it: only a block that can have a bonfire is). */
export const carriedPlacings = () => carried;

/**
 * The feet of a block's lights, and as little else placed as they need: what a light tile needs, at a small part of a composition's time. The lamps are asked in the
 * placer's first layer; a bonfire is a dress item on a patio, so only under a dress with one (June) and only in a block with a patio is the placing carried on to
 * that layer. Both lists are `blockDecor`'s pieces, in its order. Not memoised (the painter keeps them).
 * @param {import("./plan.js").PlanSlice | CityPlan} slice @param {{ x: number, y: number }} at @param {string | null} dress
 * @returns {{ lamps: { x: number, y: number }[], fires: { x: number, y: number }[] }}
 */
export function lightsOf(slice, at, dress) {
  const places = dress && Object.prototype.hasOwnProperty.call(DRESS_ITEMS, dress) ? DRESS_ITEMS[dress] : null;
  const fire = places !== null && places.patio.some((it) => it.kind === "bonfire") && patioWest(partsOf(slice, at)) !== null;
  const last = fire ? LAYER.dress : LAYER.structure;
  const asked = requestsOf(slice, at, dress, last);
  if (!asked) return { lamps: [], fires: [] };
  if (last > LAYER.structure) carried++;
  const { items } = placeRequests(asked, last);
  const feet = (/** @type {string} */ kind) => items.filter((it) => it.kind === kind).map((it) => ({ x: it.x, y: it.y }));
  return { lamps: feet("lamp"), fires: feet("bonfire") };
}

/** The most bytes of composed blocks kept per realm (the main thread and each Worker hold one memo; estimated as the length of their JSON, a lower bound of the heap): the least recently used go first (6.5). */
const MEMO_BYTES = 2 * 1024 * 1024;
/** The composed blocks, plain data only (never a picture buffer), by `"<slice key>|<bx>,<by>|<dress>|<version>"`; emptied when a slice of another plan comes. @type {Map<string, { out: Composed, bytes: number }>} */
const MEMO = new Map();
let memoKey = "";
let memoBytes = 0;

/**
 * The decor of one block for a dress (a calendar row's id, or null): a pure function of the block, its lots and buildings in the slice and the dress, so a slice of the
 * plan that holds the block gives the block's share of `cityDecor`. `at` is the block's `{ x, y }` (a block record is read by its `b`). The answer is shared: callers
 * never change it.
 * @param {import("./plan.js").PlanSlice | CityPlan} slice @param {{ x: number, y: number, b?: { x: number, y: number } }} at @param {string | null} dress
 * @returns {Composed}
 */
export function blockDecor(slice, at, dress) {
  const p = at.b || at;
  if (slice.key !== memoKey) {
    MEMO.clear();
    memoBytes = 0;
    memoKey = slice.key;
  }
  const key = `${slice.key}|${p.x},${p.y}|${typeof dress === "string" ? dress : ""}|${COMPOSE_VERSION}`;
  const kept = MEMO.get(key);
  if (kept) {
    MEMO.delete(key);
    MEMO.set(key, kept);
    return kept.out;
  }
  const out = compose(slice, p, dress);
  // a block the slice does not hold answers empty and is never kept: a later slice that holds it would be given the miss for the life of the plan key
  if (!out) return { features: [], items: [], dropped: [] };
  const bytes = JSON.stringify(out).length;
  MEMO.set(key, { out, bytes });
  memoBytes += bytes;
  while (memoBytes > MEMO_BYTES && MEMO.size > 1) {
    const [oldest, e] = /** @type {[string, { out: Composed, bytes: number }]} */ (MEMO.entries().next().value);
    MEMO.delete(oldest);
    memoBytes -= e.bytes;
  }
  return out;
}

/**
 * The decor of the whole plan, for a dress: `blockDecor` over the plan's blocks, in the blocks' order (tests and boards; the page asks for the blocks it paints).
 * @param {CityPlan} plan @param {string | null} dress
 * @returns {DecorItem[]}
 */
export function cityDecor(plan, dress) {
  /** @type {DecorItem[]} */
  const out = [];
  for (const blk of plan.blocks) for (const it of blockDecor(plan, blk.b, dress).items) out.push(it);
  return out;
}

export { REACH };
