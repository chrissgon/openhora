// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/city/layout.ts (`sidewalkDecor`, `lotDecor`, `plazaDecor`, `blockDecor`). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: per-block composition with features and a placer; park and garden templates, the square's wings, dress slots and tree rows are new; Habblaud's `blockDecor` (layout.ts:418) is a different function of the same name. In CITY-LOOK CL1 the placer, the dress slots by kind of place and the invariant are new; in CL2a `blockDecor` reads a slice of the plan (one block, its lots and buildings; memoised as plain data), the built parcel, the side gardens (`sideLawn`, `strip`, plain lawns) and the park blocks have perimeter tree rows and edge hedges, and a building has its shadow feature; the park and garden templates, the wings' beds and the ponds come with CL2b.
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

// The city's decor, composed one block at a time (CITY-LOOK 3): the sidewalks, the plaza, the park lawns, the side gardens and the built parcel of a block, each piece asked of one
// placer in a fixed order (keep-outs, structure, dress items, furniture, trees, hedges and edge beds, low fill) that keeps every piece clear of every keep-out
// and of every piece already placed. Pure: no page, no clock, no random source (every draw is a `mulberry32` of a hashed text); the same plan and dress give the
// same list. Units are world px (art px at 1:1); TILE is 16.
import { TILE } from "../art/api.js";
import { mulberry32 } from "../art/core/rng.js";
import { fnv1a32 } from "../hash.js";
import { COL_PX, LOT, PATIO_NEED, REACH, SIDEWALK, SIGN_DX, partsOf } from "./plan.js";
import { DRESS_ITEMS, DRESS_VARIANTS, YARD_STEP, buildingBox, sizeOf } from "./sizes.js";
import { VERGE, WALK } from "./templates.js";

/** @typedef {import("./plan.js").CityPlan} CityPlan */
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
export function rectMeetsEllipse(r, [cx, cy, rx, ry], m = 0) {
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
 * The edge of a lawn: a hedge every 36 px along its north row (foot y 28, block-local, level with the parcel's back hedge) and its south row (foot y 568), a flower bed in every third slot.
 * @param {ReturnType<typeof asker>} ask @param {{ x: number, y: number, w: number, seed: number }} lot `y` is the block's north edge
 */
function edgeRequests(ask, lot) {
  for (const dy of [28, 568]) {
    for (let k = 0, x = lot.x + 18; x <= lot.x + lot.w - 18; k++, x += 36) ask(LAYER.hedges, k % 3 === 1 ? "flowers" : "hedge", null, x, lot.y + dy, lot.seed + k * 5 + dy);
  }
}

/**
 * The tree rows of a lawn (the perimeter rows of 3.3 and 3.4): a tree every 72 px at foot y 96 and 540, one in four a pine by the seed.
 * @param {ReturnType<typeof asker>} ask @param {{ x: number, y: number, w: number, seed: number }} lot
 */
function treeRows(ask, lot) {
  for (const dy of [96, 540]) {
    for (let k = 0, x = lot.x + 36; x <= lot.x + lot.w - 18; k++, x += 72) {
      const seed = fnv1a32(`row:${lot.seed}:${dy}:${k}`);
      ask(LAYER.trees, seed % 4 === 0 ? "pine" : "tree", null, x, lot.y + dy, seed);
    }
  }
}

/**
 * Low fill for a lawn: bushes and rocks on a jittered grid of 288 by 148 px between the tree rows, each kept with chance 0.35 (the placer keeps them clear of everything).
 * @param {ReturnType<typeof asker>} ask @param {{ x: number, y: number, w: number, seed: number }} lot
 */
function lawnFill(ask, lot) {
  const rng = mulberry32((lot.seed ^ 0x2545f491) >>> 0);
  for (let gy = 140; gy + 148 <= 500; gy += 148) {
    for (let gx = 0; gx < lot.w - 100; gx += 288) {
      const keep = rng();
      const kind = rng() < 0.7 ? "bush" : "rock";
      const jx = Math.floor(rng() * 200);
      const jy = Math.floor(rng() * 100);
      const x = lot.x + gx + 40 + jx;
      if (keep < 0.35 && x < lot.x + lot.w - 40) ask(LAYER.fill, kind, null, x, lot.y + gy + 20 + jy, Math.floor(rng() * 1e9));
    }
  }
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
 * A plain lawn (a park block, a wide side garden, a wing): the edge hedges, the perimeter tree rows, a little low fill and two lawn spots with the dress's lawn items.
 * Block-local spots are given as `[x, y, w, h]` from the lawn's west edge.
 * @param {ReturnType<typeof asker>} ask @param {{ x: number, y: number, w: number, seed: number }} lot @param {string | null} dress @param {[number, number, number, number][]} spots
 */
function lawnRequests(ask, lot, dress, spots) {
  edgeRequests(ask, lot);
  treeRows(ask, lot);
  lawnFill(ask, lot);
  spots.forEach(([x, y, w, h], i) => spotRequests(ask, dress, { x: lot.x + x, y: lot.y + y, w, h }, lot.seed + i * 31));
}

/**
 * A side garden between 256 and 640 px wide (3.4, `sideLawn`): the tree rows, 2 flower beds, a bench and a lawn spot at `(W/2 - 64, 260, 128, 72)`. A narrower one
 * (`strip`) is a lawn with its edge hedges only.
 * @param {ReturnType<typeof asker>} ask @param {import("./plan.js").PlanLot} lot @param {string | null} dress
 */
function sideGardenRequests(ask, lot, dress) {
  const W = lot.w;
  if (W < 256) {
    edgeRequests(ask, lot);
    return;
  }
  if (W >= 640) {
    lawnRequests(ask, lot, dress, [[48, 212, 128, 60], [W - 176, 212, 128, 60]]);
    return;
  }
  edgeRequests(ask, lot);
  treeRows(ask, lot);
  ask(LAYER.hedges, "flowers", null, lot.x + 56, lot.y + 316, lot.seed + 1);
  ask(LAYER.hedges, "flowers", null, lot.x + W - 56, lot.y + 316, lot.seed + 2);
  ask(LAYER.furniture, "bench", null, lot.x + W / 2, lot.y + 232, lot.seed + 3);
  spotRequests(ask, dress, { x: lot.x + W / 2 - 64, y: lot.y + 260, w: 128, h: 72 }, lot.seed);
}

/**
 * The built parcel (3.4): the entrance path and the sign (at the door + 60) in the front yard, the patio east of the building when the east garden is at least 320
 * wide, the dress's items by kind of place (`sizes.js`): lanterns by the door, items in the yard slots, hooks on the patio; a hedge row along the back (foot 28: the footprint's keep-out starts at 32 and a hedge's rect reaches 2 below its foot), hedges and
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
  for (let x = 18; x <= parcel.w - 18; x += 36) ask(LAYER.hedges, "hedge", null, parcel.x + x, parcel.y + 28, seed + x);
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
export const COMPOSE_VERSION = 1;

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
 * Composes one block from the slice (no cache).
 * @param {import("./plan.js").PlanSlice | CityPlan} slice @param {{ x: number, y: number }} at @param {string | null} dress
 * @returns {Composed | null} null when the slice does not hold the block
 */
function compose(slice, at, dress) {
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
  sidewalkRequests(ask, blk, here.map((f) => f.x + COL_PX), dressed);
  const east = lots.find((l) => l.kind === "garden" && l.side === 1);
  const patio = east && east.w >= PATIO_NEED ? east.x : null;
  for (const lot of lots) {
    if (lot.kind === "plaza") plazaRequests(ask, lot, dressed);
    else if (lot.kind === "wing") lawnRequests(ask, lot, id, [[320, 264, 128, 64], [704, 264, 128, 64]]);
    else if (lot.kind === "park") lawnRequests(ask, lot, id, [[496, 100, 160, 96], [2800, 420, 160, 96]]);
    else if (lot.kind === "garden") sideGardenRequests(ask, lot, id);
    else if (lot.kind === "built") {
      const f = here.find((g) => g.id === lot.project);
      if (f) builtRequests(ask, f, lot, patio, id, dressed);
    }
  }
  const placer = createPlacer({ keepouts, bounds: { x: blk.x - SIDEWALK, y: blk.y - SIDEWALK, w: blk.w + 2 * SIDEWALK, h: blk.h + 2 * SIDEWALK } });
  /** @type {Map<string, number>} */
  const taken = new Map();
  /** @type {Map<string, { k: number, refused: DecorItem[] }>} */
  const pools = new Map();
  requests
    .map((r, k) => ({ r, k }))
    .sort((a, b) => a.r.layer - b.r.layer || a.k - b.k)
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
  for (const [pid, p] of pools) {
    for (const it of p.refused.slice(0, Math.max(0, p.k - (taken.get(pid) || 0)))) placer.dropped.push({ kind: it.kind, variant: it.variant, x: Math.round(it.x), y: Math.round(it.y), seed: it.seed >>> 0 });
  }
  return { features: featuresOf(here), items: placer.items, dropped: placer.dropped };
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
