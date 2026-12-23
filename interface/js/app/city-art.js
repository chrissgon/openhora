// @ts-check
// The city's painter (SCREEN-2): what the city screen is given to draw its ground and its buildings. It paints the office's art of the city
// (office/art/city/) once for each (building, floors, side, dress, lit) and each (layout, lot count, dress) and keeps the pictures, so nothing is painted
// per frame. It holds no colour literal: the art's own modules do (the app modules' rule, stated beside dress.js's accessories).
import { FACADE_STYLES, FACADE_VARIANTS, facadeHeight, facadeSpec, paintFacade } from "../office/art/city/facade.js";
import { CITY, GROUND_LOTS_MAX, lotOf, paintGround } from "../office/art/city/ground.js";
import { cityDressOf } from "../office/art/city/dresses.js";
import { rowOf } from "../office/dress/calendar.js";
import { hash32 } from "../office/art/core/rng.js";
import { fnv1a32 } from "../office/hash.js";
import { lawnColourOf } from "../office/art/city/ground.js";
import { floorMean } from "../office/art/city/surface.js";
import { COMPOSE_VERSION, lampsOf } from "../office/city/compose.js";
import { blocksIn, sliceOf as planSlice } from "../office/city/plan.js";
import { yardRows } from "../office/city/sizes.js";

/**
 * @typedef {import("../screens/city_view.js").CityPainter} CityPainter
 * @typedef {import("../screens/city_view.js").Pixels} Pixels
 * @typedef {import("../screens/city_view.js").CityProject} CityProject
 */

/** The building pictures kept at most (the oldest goes first). */
const BUILDINGS_KEPT = 48;
/** The ground pictures kept at most (the oldest goes first). */
const GROUNDS_KEPT = 2;

/** @type {Map<string, Pixels>} */
const buildings = new Map();
/** @type {Map<string, Pixels>} */
const grounds = new Map();

/** The calendar row's art for a dress id, or null (an unknown id paints the plain city). @param {string | null} dress */
function artOf(dress) {
  const row = dress ? rowOf(dress) : null;
  return row ? row.art : null;
}

/** @param {string | null} dress */
function outsideOf(dress) {
  return (artOf(dress) || {}).outside || {};
}

/** @param {string | null} dress */
function decorOf(dress) {
  return (cityDressOf(artOf(dress)) || {}).facade || null;
}

/** Keeps a value, letting the oldest one go past `limit`. @template V @param {Map<string, V>} map @param {string} key @param {V} value @param {number} limit */
function keep(map, key, value, limit) {
  if (map.size >= limit) map.delete(/** @type {string} */ (map.keys().next().value));
  map.set(key, value);
}

/** Empties both caches (for tests). */
export function clearCityArt() {
  buildings.clear();
  grounds.clear();
}

/**
 * The painter of a layout: the scale it draws at, the box of each lot in CSS px, and the pictures of a building and of the ground.
 * @param {"desk" | "phone"} layout
 * @returns {CityPainter}
 */
export function cityPainter(layout) {
  const scale = CITY[layout].scale;
  return {
    scale,
    lot(i, project) {
      const l = lotOf(layout, i, project.floors || 1);
      return { x: l.x * scale, y: l.y * scale, w: l.w * scale, h: l.h * scale };
    },
    building(i, project, dress, lit = 0) {
      const floors = project.floors || 1;
      const side = i % 2 === 0 ? "front" : "back";
      const key = `${dress || "plain"}|${project.id}|${facadeHeight(floors)}|${side}|${lit}`;
      let pixels = buildings.get(key);
      if (!pixels) {
        pixels = /** @type {Pixels} */ (paintFacade(facadeSpec({ floors, lit }, side, hash32(project.id)), decorOf(dress)));
        keep(buildings, key, pixels, BUILDINGS_KEPT);
      }
      return pixels;
    },
    ground(count, dress) {
      const key = `${dress || "plain"}|${layout}|${Math.min(count, GROUND_LOTS_MAX)}`;
      let pixels = grounds.get(key);
      if (!pixels) {
        pixels = /** @type {Pixels} */ (paintGround(layout, count, outsideOf(dress), cityDressOf(artOf(dress))));
        keep(grounds, key, pixels, GROUNDS_KEPT);
      }
      return pixels;
    },
  };
}

// ------------------------------------------------------------------ the world's painter (CITY-WORLD, 4 and 8.3)
// `worldPainter(service)` is what the city world asks for pictures: the job builders (plain data for the paint service's Worker, one per kind of job) and the
// main-thread caches of 8.3. It holds no `document`: a cache keeps whatever the screen puts in it (a canvas) and frees it with the `free` the screen gives.
// `cityPainter` above stays until CW6 removes it.

/** @typedef {import("../office/city/plan.js").CityPlan} CityPlan */
/** @typedef {import("../office/city/plan.js").DecorItem} DecorItem */
/** @typedef {import("../office/city/plan.js").PlanSlice} PlanSlice */
/** @typedef {Pick<ReturnType<typeof import("./paint-service.js").createPaintService>, "paint" | "cancel">} PaintLike the part of the paint service the painter uses */

/** The side of a ground or light tile, in world px (at mip 1). */
export const TILE = 512;

/**
 * A cache of the pictures the screen made (canvases), keyed by strings. `keep(wanted, margin)` is the end of a frame's work: what is not in `wanted` and is past
 * `margin` entries is evicted, the least recently used first, and freed (m15). Pure bookkeeping: it never makes a picture.
 * @template V
 * @param {{ free?: (value: V) => void }} [options]
 */
export function createPictureCache({ free } = {}) {
  /** @type {Map<string, V>} */
  const map = new Map();
  return {
    /** @param {string} key @returns {V | undefined} */
    get(key) {
      const v = map.get(key);
      if (v !== undefined) {
        map.delete(key);
        map.set(key, v);
      }
      return v;
    },
    /** @param {string} key @param {V} value */
    set(key, value) {
      const old = map.get(key);
      if (old !== undefined && old !== value && free) free(old);
      map.delete(key);
      map.set(key, value);
    },
    /** @param {string} key */
    has(key) {
      return map.has(key);
    },
    /**
     * Evicts what the view does not hold: the entries not in `wanted`, the oldest first, while there are more than `wanted.size + margin`.
     * @param {ReadonlySet<string>} wanted @param {number} margin
     * @returns {number} how many were evicted
     */
    keep(wanted, margin) {
      let evicted = 0;
      for (const [key, v] of [...map]) {
        if (map.size <= wanted.size + margin) break;
        if (wanted.has(key)) continue;
        map.delete(key);
        if (free) free(v);
        evicted++;
      }
      return evicted;
    },
    /** Frees everything. */
    clear() {
      for (const v of map.values()) if (free) free(v);
      map.clear();
    },
    get size() {
      return map.size;
    },
    keys() {
      return [...map.keys()];
    },
  };
}

/**
 * What a ground job needs of the city: the blocks the window meets, with their lots and buildings, as plain data (R2-M2: the job carries what the tile reads, not the
 * whole city, and no decor: the Worker composes each block's decor from the slice, 6.5). `paintGroundTile` reads exactly these, so the picture is the full plan's picture.
 * @param {CityPlan | PlanSlice} plan @param {{ x: number, y: number, w: number, h: number }} win
 * @returns {PlanSlice}
 */
export function sliceOf(plan, win) {
  return planSlice(plan, win);
}

/**
 * The world window of a tile at the mip `m`: a tile is 512 px of picture, so it covers `512 / m` world px, and `(tx, ty)` are in units of that side (CW1's `chunksOf`).
 * @param {number} tx @param {number} ty @param {number} m
 */
export function windowOf(tx, ty, m) {
  const side = TILE / m;
  return { x: tx * side, y: ty * side, w: side, h: side };
}

/** @type {WeakMap<object, Map<string, string>>} */
const tileKeys = new WeakMap();

/** The flat colours shown where a picture is not painted yet (8.3): the screen holds no art, so the painter gives them. */
export const fallbacks = Object.freeze({
  /** The lawn under a ground tile that is not painted. @param {string | null} dress */
  lawn: (dress) => lawnColourOf(dress),
  /** The back yard of a facade that is not painted: the mean of the grass the yard is painted with, in every dress. */
  yard: () => { const [r, g, b] = floorMean('grass', 11, 0.16); return `rgb(${r},${g},${b})`; },
  /** The wall of a facade that is not painted, from the building's seed. @param {number} seed */
  wall: (seed) => FACADE_STYLES[((seed >>> 0) % FACADE_VARIANTS) % FACADE_STYLES.length].wall[0],
});

/**
 * The blocks whose lamps a painter keeps (positions only, a few hundred bytes a block). The largest listed case, the phone at 1/4 and dpr 1, has 44 and 52 blocks
 * under two neighbouring light tiles: 192 for two views. 512 leaves room for an overview that shows a whole large city.
 */
export const LAMPS_KEPT = 512;

/**
 * The painter of the world: the job builders and the caches. Every picture job goes to the paint service and resolves with its `{ w, h, data }` (null when it was
 * cancelled).
 * @param {PaintLike} service
 */
export function worldPainter(service) {
  /** The job of a ground tile: a slice and no plan. @param {{ plan: CityPlan | PlanSlice, dress?: string | null, tx: number, ty: number, m?: 1 | 0.5 }} spec */
  const groundJob = (spec) => {
    const m = spec.m ?? 1;
    if (m !== 1 && m !== 0.5) throw new Error(`a ground tile is painted at the mip 1 or 1/2, not ${m}: below that it is a low tile`);
    const slice = sliceOf(spec.plan, windowOf(spec.tx, spec.ty, m));
    return { kind: "ground", tx: spec.tx, ty: spec.ty, m, slice, dress: spec.dress ?? null };
  };
  const caches = {
    /** Ground tiles (canvases): attached plus one ring (8.3). */
    tiles: createPictureCache(),
    /** Light tiles: attached plus one ring. */
    light: createPictureCache(),
    /** Facade canvases: the buildings in view plus 12. */
    facades: createPictureCache(),
    /** Interior pictures: mounted plus hidden (at most 12 on the desk, 7 on the phone). */
    interiors: createPictureCache(),
  };
  /** The lamps of the blocks asked, by `"<slice key>|<bx>,<by>|<dress>"`, the least recently used first. @type {Map<string, { x: number, y: number }[]>} */
  const lampsKept = new Map();
  /** @param {CityPlan | PlanSlice} plan @param {{ x: number, y: number }} b @param {string | null} dress */
  const blockLamps = (plan, b, dress) => {
    const key = `${plan.key}|${b.x},${b.y}|${dress || ""}`;
    let list = lampsKept.get(key);
    if (list) lampsKept.delete(key);
    else list = lampsOf(plan, b, dress);
    keep(lampsKept, key, list, LAMPS_KEPT);
    return list;
  };
  return {
    /** The paint service, for the caller's `cancel`. */
    service,
    caches,
    fallbacks,
    keys: {
      /**
       * A ground or low tile's key: the hash of the blocks (kind and place), lots and buildings (with their floors) of the tile's slice (6.5), `COMPOSE_VERSION`, the dress,
       * the tile and the mip. `plan` is the plan or a slice of it; memoised for it (the tile is read every frame it is attached). A block outside the slice never moves it.
       * @param {CityPlan | PlanSlice} plan @param {string | null} dress @param {number} tx @param {number} ty @param {number} [m]
       */
      tile(plan, dress, tx, ty, m = 1) {
        let memo = tileKeys.get(plan);
        if (!memo) tileKeys.set(plan, (memo = new Map()));
        const at = `${dress || "plain"}|${tx},${ty}|${m}`;
        let key = memo.get(at);
        if (!key) {
          const cut = sliceOf(plan, windowOf(tx, ty, m));
          const read = { blocks: cut.blocks.map((b) => [b.b.x, b.b.y, b.kind]), lots: cut.lots, buildings: cut.buildings, v: COMPOSE_VERSION };
          key = `${fnv1a32(JSON.stringify(read)).toString(16).padStart(8, "0")}|${at}`;
          memo.set(at, key);
        }
        return key;
      },
      /** A light tile's key. @param {number} step the ambient step @param {string} lit a hash of the lit set @param {number} tx @param {number} ty */
      light(step, lit, tx, ty) {
        return `${step}|${lit}|${tx},${ty}`;
      },
      /**
       * A facade's key: dress, id, seed, entrance, lit bays (sorted), width, floors and mip, and the footprint's world origin when the facade has a back yard (A2: its
       * lawn is painted at that origin, so a building that a replan moves is painted again).
       * @param {{ dress?: string | null, id: string, seed?: number, entranceX?: number, lit?: readonly number[], w: number, floors: number, m?: number, x?: number, y?: number }} spec
       */
      facade(spec) {
        const at = yardRows(spec.floors) > 0 ? `|${spec.x ?? 0},${spec.y ?? 0}` : "";
        return `${spec.dress || "plain"}|${spec.id}|${spec.seed ?? ""}|${spec.entranceX ?? ""}|${[...(spec.lit || [])].sort((a, b) => a - b).join(",")}|${spec.w}|${spec.floors}|${spec.m ?? 1}${at}`;
      },
      /** An interior picture's key, as `paintPlan.interior` keys it. @param {string | null} dress @param {{ key: string }} plan */
      interior(dress, plan) {
        return `${dress || "plain"}|${plan.key}`;
      },
    },
    /**
     * The facade of a building over its footprint, already halved to the mip `m`. `spec` is `paintBuildingFacade`'s (a dress is its id).
     * @param {{ w: number, seed: number, floors: number, lit?: readonly number[], entranceX?: number, m?: number, dress?: string | null, x?: number, y?: number }} spec @param {number} [priority]
     */
    facade(spec, priority = 0) {
      return service.paint({ kind: "facade", w: spec.w, seed: spec.seed, floors: spec.floors, lit: [...(spec.lit || [])], entranceX: spec.entranceX, m: spec.m ?? 1, dress: spec.dress ?? null, x: spec.x, y: spec.y }, priority);
    },
    /**
     * A ground tile at the mip 1 (512 world px) or 1/2 (1024 world px, made by halving the 1:1 tiles): the job carries only what the tile reads (`sliceOf`).
     * @param {{ plan: CityPlan | PlanSlice, dress?: string | null, tx: number, ty: number, m?: 1 | 0.5 }} spec @param {number} [priority]
     */
    ground(spec, priority = 0) {
      return service.paint(groundJob(spec), priority);
    },
    /**
     * The job of a ground tile (what `ground` sends): a slice and no plan. The world's test hook builds the harness's job with it.
     * @param {{ plan: CityPlan | PlanSlice, dress?: string | null, tx: number, ty: number, m?: 1 | 0.5 }} spec
     */
    groundJob,
    /**
     * The low tile `(tx, ty)` at the mip `m` (1/4 in the world): the key and the job read the same window (`windowOf`).
     * @param {{ plan: CityPlan | PlanSlice, dress?: string | null, tx: number, ty: number, m: number }} spec @param {number} [priority]
     */
    low(spec, priority = 0) {
      const rect = windowOf(spec.tx, spec.ty, spec.m);
      const slice = sliceOf(spec.plan, rect);
      return service.paint({ kind: "low", slice, dress: spec.dress ?? null, m: spec.m, rect }, priority);
    },
    /**
     * The street lamps (feet, world px) of the blocks that meet `rect`, for the light tiles (6.5): a lamps-only pass on the main thread, never the blocks' composition,
     * with its own memo of positions.
     * @param {CityPlan | PlanSlice} plan @param {string | null} dress @param {{ x: number, y: number, w: number, h: number }} rect
     * @returns {{ x: number, y: number }[]}
     */
    lamps(plan, dress, rect) {
      /** @type {{ x: number, y: number }[]} */
      const out = [];
      // a lamp's halo reaches 60 px sideways and 42 above, and its head glows: the blocks are asked for the rect grown by 64, so no lamp whose halo meets it is missed
      const grown = { x: rect.x - 64, y: rect.y - 64, w: rect.w + 128, h: rect.h + 128 };
      for (const blk of blocksIn(plan, grown)) for (const l of blockLamps(plan, blk.b, dress)) out.push(l);
      return out;
    },
    /** A building's interior, footprint-sized. @param {string | null} dress @param {import("../office/building/plan.js").Plan} plan @param {number} [priority] */
    interior(dress, plan, priority = 0) {
      return service.paint({ kind: "interior", dress, plan }, priority);
    },
    /** The floor pieces a figure stands behind. @param {string | null} dress @param {import("../office/building/plan.js").Plan} plan @param {number} [priority] */
    occluders(dress, plan, priority = 0) {
      return service.paint({ kind: "occluders", dress, plan }, priority);
    },
    /** Frees every cache (the page's end, or a test). */
    clear() {
      for (const c of Object.values(caches)) c.clear();
      lampsKept.clear();
    },
  };
}
